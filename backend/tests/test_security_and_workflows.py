from datetime import datetime, timedelta, timezone
import io
import fitz

from app.core.security import encrypt_token
from app.db.session import SessionLocal
from app.models.outreach import EmailAccount
from app.models.user import User


def _make_user(client, email: str, name: str):
    res = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "Password123!", "full_name": name},
    )
    assert res.status_code == 200
    data = res.json()
    return data["access_token"], data["user"]["id"]


def test_cross_user_ownership_isolation(client):
    tok_a, _ = _make_user(client, "user_a@example.com", "User A")
    tok_b, _ = _make_user(client, "user_b@example.com", "User B")
    h_a = {"Authorization": f"Bearer {tok_a}"}
    h_b = {"Authorization": f"Bearer {tok_b}"}

    # User A uploads resume
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "User A Resume Python FastAPI")
    pdf = doc.tobytes()
    doc.close()

    up = client.post(
        "/api/v1/resumes/upload",
        headers=h_a,
        files={"file": ("a.pdf", io.BytesIO(pdf), "application/pdf")},
    )
    assert up.status_code == 200
    resume_id = up.json()["id"]

    # User B cannot access or delete User A's resume
    assert client.get(f"/api/v1/resumes/{resume_id}", headers=h_b).status_code == 403
    assert client.delete(f"/api/v1/resumes/{resume_id}", headers=h_b).status_code == 403

    # Signed download works with token and fails with tampered token
    signed_url = up.json()["signed_download_url"]
    assert client.get(signed_url).status_code == 200
    assert client.get(signed_url + "tampered").status_code == 403

    # User A generates outreach draft; User B cannot view/edit/approve/send it
    feed = client.get("/api/v1/discovery/feed?limit=5", headers=h_a).json()["cards"]
    prof_id = feed[0]["id"]
    draft = client.post(
        "/api/v1/outreach/generate",
        headers=h_a,
        json={"professional_id": prof_id, "style": "concise"},
    ).json()
    assert client.patch(f"/api/v1/outreach/drafts/{draft['id']}", headers=h_b, json={"subject": "Hack"}).status_code == 403
    assert client.post(f"/api/v1/outreach/drafts/{draft['id']}/approve", headers=h_b).status_code == 403


def test_password_reset_and_scheduling_cancellation(client):
    tok, _ = _make_user(client, "sched_user@example.com", "Sched User")
    headers = {"Authorization": f"Bearer {tok}"}

    # Forgot & reset password flow
    fg = client.post("/api/v1/auth/forgot-password", json={"email": "sched_user@example.com"})
    assert fg.status_code == 200
    reset_tok = fg.json()["dev_reset_token"]
    rp = client.post("/api/v1/auth/reset-password", json={"token": reset_tok, "new_password": "NewStrongPassword123!"})
    assert rp.status_code == 200

    login_ok = client.post("/api/v1/auth/login", json={"email": "sched_user@example.com", "password": "NewStrongPassword123!"})
    assert login_ok.status_code == 200

    # Connect encrypted Gmail account to test schedule + cancel
    db = SessionLocal()
    try:
        uid = db.query(User).filter(User.email == "sched_user@example.com").first().id
        db.add(
            EmailAccount(
                user_id=uid,
                provider="gmail",
                email_address="sched_user@example.com",
                encrypted_access_token=encrypt_token("tok"),
                encrypted_refresh_token=encrypt_token("ref"),
                scopes=["https://www.googleapis.com/auth/gmail.send"],
                token_expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
                status="connected",
            )
        )
        db.commit()
    finally:
        db.close()

    prof = client.get("/api/v1/discovery/feed?limit=2", headers=headers).json()["cards"][0]
    draft = client.post("/api/v1/outreach/generate", headers=headers, json={"professional_id": prof["id"]}).json()

    # Must approve before scheduling
    sched_fail = client.post(
        f"/api/v1/outreach/drafts/{draft['id']}/schedule",
        headers=headers,
        json={"scheduled_at": (datetime.now(timezone.utc) + timedelta(hours=2)).isoformat(), "user_timezone": "UTC"},
    )
    assert sched_fail.status_code == 400

    client.post(f"/api/v1/outreach/drafts/{draft['id']}/approve", headers=headers)
    sched_ok = client.post(
        f"/api/v1/outreach/drafts/{draft['id']}/schedule",
        headers=headers,
        json={"scheduled_at": (datetime.now(timezone.utc) + timedelta(hours=2)).isoformat(), "user_timezone": "America/New_York"},
    )
    assert sched_ok.status_code == 200
    assert sched_ok.json()["status"] == "scheduled"

    cancel = client.delete(f"/api/v1/outreach/scheduled/{draft['id']}", headers=headers)
    assert cancel.status_code == 200
    assert cancel.json()["cancelled"] is True
