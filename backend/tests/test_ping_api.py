from datetime import datetime, timedelta, timezone
import io
import fitz

from app.core.security import encrypt_token
from app.db.session import SessionLocal
from app.models.outreach import EmailAccount
from app.models.user import User


def _create_sample_pdf_bytes(text: str) -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), text)
    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


def _auth_headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def test_full_end_to_end_ping_workflow(client, monkeypatch):
    # 1. Register user
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "founder@stanford.edu",
            "password": "StrongPassword123!",
            "full_name": "Alex Rivera",
            "timezone": "America/Los_Angeles",
        },
    )
    assert reg.status_code == 200, reg.text
    reg_data = reg.json()
    token = reg_data["access_token"]
    headers = _auth_headers(token)
    user_id = reg_data["user"]["id"]

    # Verify email
    ver_tok = reg_data.get("dev_verification_token")
    assert ver_tok
    ver_res = client.post("/api/v1/auth/verify-email", json={"token": ver_tok})
    assert ver_res.status_code == 200
    assert ver_res.json()["verified"] is True

    # 2. Upload PDF resume & verify PyMuPDF extraction + review/confirm
    pdf_bytes = _create_sample_pdf_bytes(
        "Alex Rivera\n"
        "Education\nStanford University B.S. Computer Science 2025\n"
        "Experience\nSoftware Engineer Intern at Stripe\n"
        "Skills\nPython, TypeScript, React, FastAPI, PostgreSQL, Machine Learning, LLMs\n"
        "Projects\nPING AI Networking Engine\n"
        "Interests\nArtificial Intelligence, Fintech, Developer Tools\n"
    )
    up = client.post(
        "/api/v1/resumes/upload",
        headers=headers,
        files={"file": ("alex_resume.pdf", io.BytesIO(pdf_bytes), "application/pdf")},
    )
    assert up.status_code == 200, up.text
    resume_data = up.json()
    assert resume_data["parse_status"] == "parsed"
    assert "Python" in resume_data["parsed_data"]["skills"]
    assert "Stanford" in resume_data["extracted_text_preview"]

    # Confirm resume edits
    conf = client.post(
        f"/api/v1/resumes/{resume_data['id']}/confirm",
        headers=headers,
        json={"skills": ["Python", "TypeScript", "FastAPI", "LLMs"], "apply_to_profile": True},
    )
    assert conf.status_code == 200
    assert conf.json()["is_confirmed"] is True

    # 3. Complete onboarding profile & preferences
    onb = client.post(
        "/api/v1/profile/onboarding",
        headers=headers,
        json={
            "full_name": "Alex Rivera",
            "headline": "CS Senior building AI developer tools",
            "university": "Stanford University",
            "degree": "B.S. Computer Science",
            "graduation_year": 2025,
            "hometown": "Austin, TX",
            "current_location": "San Francisco, CA",
            "extracurriculars": ["Hackathons", "Robotics Club"],
            "skills": ["Python", "TypeScript", "FastAPI", "LLMs"],
            "interests": ["Artificial Intelligence", "Fintech", "Developer Tools"],
            "target_companies": ["Stripe", "Anthropic", "Linear"],
            "target_roles": ["Software Engineer", "AI Research Engineer"],
            "career_goals": "Build AI infrastructure and fintech products",
            "preferred_connection_types": ["Coffee Chat", "Mentorship"],
        },
    )
    assert onb.status_code == 200, onb.text
    assert onb.json()["onboarding_completed"] is True

    # 4. Discover feed & Swipe right (must NOT send email)
    feed = client.get("/api/v1/discovery/feed?limit=10", headers=headers)
    assert feed.status_code == 200
    cards = feed.json()["cards"]
    assert len(cards) >= 5
    target_prof = cards[0]
    prof_id = target_prof["id"]

    sw = client.post("/api/v1/swipes", headers=headers, json={"professional_id": prof_id, "action": "like"})
    assert sw.status_code == 200
    assert sw.json()["email_sent"] is False

    # Duplicate swipe rejected cleanly
    dup_sw = client.post("/api/v1/swipes", headers=headers, json={"professional_id": prof_id, "action": "like"})
    assert dup_sw.status_code == 409

    # 5. View explainable matching scores
    match_exp = client.get(f"/api/v1/matching/{prof_id}", headers=headers)
    assert match_exp.status_code == 200
    assert match_exp.json()["compatibility_score"] > 0
    assert match_exp.json()["relevance_score"] > 0

    # 6. Natural-language Explore search (non-SQL validated filters)
    nl = client.post(
        "/api/v1/professionals/natural-search",
        headers=headers,
        json={"query": "Engineers at Stripe from Stanford in San Francisco"},
    )
    assert nl.status_code == 200
    assert nl.json()["parsed_filters"]["company"] == "Stripe"

    # 7. Generate AI outreach draft (allowed even without mutual match!)
    second_prof = cards[1]
    draft_res = client.post(
        "/api/v1/outreach/generate",
        headers=headers,
        json={
            "professional_id": second_prof["id"],
            "style": "coffee_chat",
            "cta": "15-minute virtual coffee chat",
        },
    )
    assert draft_res.status_code == 200, draft_res.text
    draft = draft_res.json()
    assert draft["is_approved"] is False
    assert draft["status"] == "draft"
    assert len(draft["supporting_data"]) >= 1

    # Sending WITHOUT approval must fail
    unapproved_send = client.post(f"/api/v1/outreach/drafts/{draft['id']}/send", headers=headers)
    assert unapproved_send.status_code == 400

    # Edit & Transform draft
    tr = client.post(
        f"/api/v1/outreach/drafts/{draft['id']}/transform",
        headers=headers,
        json={"action": "more_formal"},
    )
    assert tr.status_code == 200
    assert tr.json()["is_approved"] is False

    # Approve draft
    appr = client.post(f"/api/v1/outreach/drafts/{draft['id']}/approve", headers=headers)
    assert appr.status_code == 200
    assert appr.json()["is_approved"] is True
    assert appr.json()["status"] == "approved"

    # Sending without connected Gmail account must fail cleanly (never fake!)
    no_acct_send = client.post(f"/api/v1/outreach/drafts/{draft['id']}/send", headers=headers)
    assert no_acct_send.status_code == 400

    # Attach an encrypted Gmail EmailAccount and mock Gmail API HTTP send
    db = SessionLocal()
    try:
        acct = EmailAccount(
            user_id=db.query(User).filter(User.email == "founder@stanford.edu").first().id,
            provider="gmail",
            email_address="founder@stanford.edu",
            encrypted_access_token=encrypt_token("fake-oauth-access-token"),
            encrypted_refresh_token=encrypt_token("fake-oauth-refresh-token"),
            scopes=["https://www.googleapis.com/auth/gmail.send"],
            token_expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
            status="connected",
        )
        db.add(acct)
        db.commit()
    finally:
        db.close()

    from app.modules.integrations import gmail_provider as gp_mod

    monkeypatch.setattr(gp_mod.gmail_provider, "send_email", lambda **_kw: "gmail-msg-12345")

    sent = client.post(f"/api/v1/outreach/drafts/{draft['id']}/send", headers=headers)
    assert sent.status_code == 200, sent.text
    assert sent.json()["status"] == "sent"
    assert sent.json()["provider_message_id"] == "gmail-msg-12345"

    # Duplicate send must be prevented
    dup_send = client.post(f"/api/v1/outreach/drafts/{draft['id']}/send", headers=headers)
    assert dup_send.status_code == 409

    # 8. Check CRM Pipeline & Follow-ups (Day 7/14/21 generated after initial send)
    pipe = client.get("/api/v1/pipeline", headers=headers)
    assert pipe.status_code == 200
    contacts = pipe.json()["contacts"]
    assert len(contacts) >= 1
    contact_id = contacts[0]["id"]
    assert contacts[0]["stage"] == "Contacted"

    note_res = client.post(
        f"/api/v1/pipeline/{contact_id}/notes",
        headers=headers,
        json={"content": "Shared interest in AI fintech tooling."},
    )
    assert note_res.status_code == 200

    fups = client.get("/api/v1/followups", headers=headers)
    assert fups.status_code == 200
    tasks = fups.json()
    assert len(tasks) == 3  # Day 7, 14, 21

    # Generate Day 7 follow-up draft (must require approval)
    gen_fup = client.post(f"/api/v1/followups/{tasks[0]['id']}/generate", headers=headers)
    assert gen_fup.status_code == 200
    assert gen_fup.json()["is_approved"] is False

    # Recording a reply must stop remaining pending follow-ups
    rep = client.patch(
        f"/api/v1/pipeline/{contact_id}",
        headers=headers,
        json={"reply_recorded": True, "reply_sentiment": "positive"},
    )
    assert rep.status_code == 200
    assert rep.json()["stage"] == "Replied"
    assert rep.json()["followups_paused"] is True

    # 9. Create coffee chat meeting & save meeting notes
    meet = client.post(
        "/api/v1/calendar/events",
        headers=headers,
        json={
            "professional_id": second_prof["id"],
            "title": f"Coffee chat with {second_prof['full_name']}",
            "start_time": (datetime.now(timezone.utc) + timedelta(days=2)).isoformat(),
            "duration_minutes": 20,
            "status": "Confirmed",
        },
    )
    assert meet.status_code == 200
    event_id = meet.json()["id"]

    mnote = client.post(
        f"/api/v1/calendar/events/{event_id}/notes",
        headers=headers,
        json={"notes": "Great chat about distributed ML infra.", "action_items": ["Send portfolio link"]},
    )
    assert mnote.status_code == 200

    # 10. View real Analytics
    ov = client.get("/api/v1/analytics/overview", headers=headers)
    assert ov.status_code == 200
    kpis = ov.json()["kpis"]
    assert kpis["sent_emails"] == 1
    assert kpis["recorded_replies"] == 1
    assert kpis["positive_replies"] == 1
    assert kpis["meetings_booked"] == 1

    tr_res = client.get("/api/v1/analytics/trends", headers=headers)
    assert tr_res.status_code == 200
    assert len(tr_res.json()["weekly_outreach"]) == 6

    # 11. Authorization check: non-admin cannot access /admin/overview
    adm_denied = client.get("/api/v1/admin/overview", headers=headers)
    assert adm_denied.status_code == 403

    # Grant SUPER_ADMIN and test CSV preview + import
    db = SessionLocal()
    try:
        u = db.query(User).filter(User.id == user_id).first()
        u.role = "SUPER_ADMIN"
        db.commit()
    finally:
        db.close()

    adm_ok = client.get("/api/v1/admin/overview", headers=headers)
    assert adm_ok.status_code == 200

    csv_content = (
        "full_name,role,company,industry,university,location,skills,interests,authorized_email\n"
        "Jordan Lin,Staff Engineer,Vercel,Cloud Infrastructure,MIT,San Francisco CA,TypeScript;Next.js,Developer Tools,jordan.lin@synthetic.ping.example\n"
    )
    imp = client.post(
        "/api/v1/admin/professionals/import?dry_run=false&is_synthetic=true",
        headers=headers,
        files={"file": ("profs.csv", io.BytesIO(csv_content.encode("utf-8")), "text/csv")},
    )
    assert imp.status_code == 200
    assert imp.json()["imported_count"] == 1

    # 12. Top-10 AI outreach recommendations
    top10 = client.post("/api/v1/outreach/top-10", headers=headers, json={"limit": 3, "style": "concise"})
    assert top10.status_code == 200
    assert top10.json()["generated_count"] == 3
    assert all(d["is_approved"] is False for d in top10.json()["drafts"])

    # 13. Data export & Account deletion
    exp = client.get("/api/v1/users/me/export", headers=headers)
    assert exp.status_code == 200
    assert "founder@stanford.edu" in exp.text

    del_acc = client.delete("/api/v1/users/me", headers=headers)
    assert del_acc.status_code == 200
    assert del_acc.json()["deleted"] is True

    # Token must now fail
    me_after = client.get("/api/v1/users/me", headers=headers)
    assert me_after.status_code == 401
