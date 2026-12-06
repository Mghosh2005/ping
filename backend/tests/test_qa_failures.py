from datetime import datetime, timedelta, timezone
import io
import uuid

from app.core.security import create_access_token, encrypt_token, generate_signed_state, verify_signed_state
from app.db.session import SessionLocal
from app.models.outreach import EmailAccount
from app.models.user import User
from app.workers.tasks import send_scheduled_email_task


def _register(client, email: str, name: str = "QA Tester"):
    res = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "StrongPassword123!", "full_name": name},
    )
    assert res.status_code == 200
    return res.json()["access_token"], res.json()["user"]["id"]


def test_duplicate_email_and_expired_or_tampered_jwt(client):
    tok, uid = _register(client, "dup_qa@example.com")
    # Duplicate registration
    dup = client.post(
        "/api/v1/auth/register",
        json={"email": "DUP_QA@example.com", "password": "StrongPassword123!"},
    )
    assert dup.status_code == 409

    # Expired JWT
    expired = create_access_token(subject=uid, expires_delta=timedelta(seconds=-10))
    assert client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {expired}"}).status_code == 401

    # Tampered JWT (with fresh uncookied client)
    from fastapi.testclient import TestClient
    from app.main import app

    with TestClient(app) as anon_client:
        assert anon_client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {tok}tampered"}).status_code == 401
        assert anon_client.get("/api/v1/pipeline").status_code == 401

    # Logout clears cookie on authenticated client
    client.post("/api/v1/auth/logout")
    assert client.get("/api/v1/pipeline").status_code == 401


def test_invalid_resume_uploads_rejected(client):
    tok, _ = _register(client, "resume_qa@example.com")
    h = {"Authorization": f"Bearer {tok}"}

    # 1. Wrong file extension
    r1 = client.post(
        "/api/v1/resumes/upload",
        headers=h,
        files={"file": ("notes.txt", io.BytesIO(b"hello"), "text/plain")},
    )
    assert r1.status_code == 400

    # 2. Fake PDF without %PDF header
    r2 = client.post(
        "/api/v1/resumes/upload",
        headers=h,
        files={"file": ("fake.pdf", io.BytesIO(b"NOT_A_PDF_HEADER"), "application/pdf")},
    )
    assert r2.status_code == 400

    # 3. Empty 0-byte PDF
    r3 = client.post(
        "/api/v1/resumes/upload",
        headers=h,
        files={"file": ("empty.pdf", io.BytesIO(b""), "application/pdf")},
    )
    assert r3.status_code == 400

    # 4. Oversized >5MB PDF
    big_pdf = b"%PDF-1.4\n" + (b"0" * (5 * 1024 * 1024 + 10))
    r4 = client.post(
        "/api/v1/resumes/upload",
        headers=h,
        files={"file": ("huge.pdf", io.BytesIO(big_pdf), "application/pdf")},
    )
    assert r4.status_code == 400


def test_oauth_errors_missing_credentials_and_expired_refresh(client, monkeypatch):
    tok, uid = _register(client, "oauth_qa@example.com")
    h = {"Authorization": f"Bearer {tok}"}

    # Missing server OAuth credentials must report unconfigured & fail cleanly
    status_res = client.get("/api/v1/integrations/status", headers=h)
    assert status_res.status_code == 200
    assert status_res.json()["gmail_connected"] is False
    assert status_res.json()["google_oauth_configured"] is False

    assert client.get("/api/v1/integrations/google/authorize", headers=h).status_code == 400
    assert client.get("/api/v1/integrations/microsoft/authorize", headers=h).status_code == 400
    assert client.get("/api/v1/auth/google/login").status_code == 400

    # Invalid/tampered OAuth state rejected
    state = generate_signed_state("user1", "google")
    try:
        verify_signed_state(state + "x", expected_provider="google")
        assert False, "Should have rejected tampered state"
    except ValueError:
        pass
    try:
        verify_signed_state(state, expected_provider="microsoft")
        assert False, "Should have rejected provider mismatch"
    except ValueError:
        pass

    # Expired Gmail access token where refresh fails -> clean 400 & account marked error
    db = SessionLocal()
    try:
        acct = EmailAccount(
            user_id=uuid.UUID(uid),
            provider="gmail",
            email_address="oauth_qa@example.com",
            encrypted_access_token=encrypt_token("expired-access"),
            encrypted_refresh_token=encrypt_token("revoked-refresh"),
            scopes=["https://www.googleapis.com/auth/gmail.send"],
            token_expires_at=datetime.now(timezone.utc) - timedelta(hours=1),
            status="connected",
        )
        db.add(acct)
        db.commit()
    finally:
        db.close()

    prof = client.get("/api/v1/discovery/feed?limit=2", headers=h).json()["cards"][0]
    draft = client.post("/api/v1/outreach/generate", headers=h, json={"professional_id": prof["id"]}).json()
    client.post(f"/api/v1/outreach/drafts/{draft['id']}/approve", headers=h)

    from app.modules.integrations import gmail_provider as gp_mod

    def _fail_refresh(_tok):
        raise RuntimeError("invalid_grant: Token has been expired or revoked")

    monkeypatch.setattr(gp_mod.gmail_provider, "refresh_access_token", _fail_refresh)
    send_fail = client.post(f"/api/v1/outreach/drafts/{draft['id']}/send", headers=h)
    assert send_fail.status_code == 400

    # Integration status now accurately reflects error state
    st_after = client.get("/api/v1/integrations/status", headers=h).json()
    assert st_after["gmail_connected"] is False
    assert st_after["accounts"][0]["status"] == "error"


def test_background_task_safety_and_admin_role_matrix(client):
    tok_support, uid_support = _register(client, "support_admin@example.com")
    tok_data, uid_data = _register(client, "data_admin@example.com")

    db = SessionLocal()
    try:
        db.query(User).filter(User.id == uuid.UUID(uid_support)).first().role = "SUPPORT_ADMIN"
        db.query(User).filter(User.id == uuid.UUID(uid_data)).first().role = "DATA_ADMIN"
        db.commit()
    finally:
        db.close()

    h_sup = {"Authorization": f"Bearer {tok_support}"}
    h_dat = {"Authorization": f"Bearer {tok_data}"}

    # SUPPORT_ADMIN can inspect moderation queue, CANNOT import CSV
    assert client.get("/api/v1/admin/moderation", headers=h_sup).status_code == 200
    assert (
        client.post(
            "/api/v1/admin/professionals/import",
            headers=h_sup,
            files={"file": ("x.csv", io.BytesIO(b"full_name,role,company\n"), "text/csv")},
        ).status_code
        == 403
    )

    # DATA_ADMIN cannot approve invalid CSV missing required columns
    bad_csv = client.post(
        "/api/v1/admin/professionals/import",
        headers=h_dat,
        files={"file": ("bad.csv", io.BytesIO(b"name,org\nA,B\n"), "text/csv")},
    )
    assert bad_csv.status_code == 400

    # Dry run preview does not persist records, real import deduplicates
    csv_ok = b"full_name,role,company,authorized_email\nQA Person,Engineer,Linear,qa.person@synthetic.ping.example\n"
    dry = client.post(
        "/api/v1/admin/professionals/import?dry_run=true",
        headers=h_dat,
        files={"file": ("ok.csv", io.BytesIO(csv_ok), "text/csv")},
    )
    assert dry.status_code == 200
    assert dry.json()["dry_run"] is True
    assert dry.json()["imported_count"] == 1

    real1 = client.post(
        "/api/v1/admin/professionals/import?dry_run=false",
        headers=h_dat,
        files={"file": ("ok.csv", io.BytesIO(csv_ok), "text/csv")},
    )
    assert real1.status_code == 200
    assert real1.json()["imported_count"] == 1

    real2 = client.post(
        "/api/v1/admin/professionals/import?dry_run=false",
        headers=h_dat,
        files={"file": ("ok.csv", io.BytesIO(csv_ok), "text/csv")},
    )
    assert real2.status_code == 200
    assert real2.json()["duplicates_skipped"] == 1

    # Background task safety check on nonexistent / unapproved draft
    res_missing = send_scheduled_email_task.run(str(uuid.uuid4()))
    assert res_missing["skipped"] == "draft_not_found"
