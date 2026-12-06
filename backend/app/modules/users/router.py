import json
import os
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.audit import record_audit_log
from app.core.deps import get_current_user
from app.db.session import get_db
from app.models.crm import CalendarEvent, ContactNote, FollowupTask, MeetingNote, OutreachContact
from app.models.discovery import Match, MatchScore, SavedProfessional, Swipe
from app.models.outreach import EmailAccount, EmailEvent, OutreachDraft
from app.models.system import Notification, SavedSearch
from app.models.user import Resume, User

router = APIRouter(prefix="/users", tags=["users"])


class UpdateMeRequest(BaseModel):
    timezone: Optional[str] = Field(default=None, max_length=64)
    notification_preferences: Optional[Dict[str, Any]] = None
    email_preferences: Optional[Dict[str, Any]] = None
    onboarding_completed: Optional[bool] = None


@router.get("/me")
def get_me(user: User = Depends(get_current_user)):
    return {
        "id": str(user.id),
        "email": user.email,
        "role": user.role,
        "is_active": user.is_active,
        "is_verified": user.is_verified,
        "onboarding_completed": user.onboarding_completed,
        "timezone": user.timezone,
        "notification_preferences": user.notification_preferences or {},
        "email_preferences": user.email_preferences or {},
        "created_at": user.created_at.isoformat(),
        "profile": {
            "full_name": user.profile.full_name if user.profile else "",
            "headline": user.profile.headline if user.profile else "",
            "photo_url": user.profile.photo_url if user.profile else None,
            "university": user.profile.university if user.profile else "",
            "current_company": user.profile.current_company if user.profile else "",
            "designation": user.profile.designation if user.profile else "",
            "current_location": user.profile.current_location if user.profile else "",
            "visibility": user.profile.visibility if user.profile else "connections",
        },
    }


@router.patch("/me")
def update_me(payload: UpdateMeRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if payload.timezone is not None:
        user.timezone = payload.timezone
    if payload.notification_preferences is not None:
        user.notification_preferences = {**(user.notification_preferences or {}), **payload.notification_preferences}
    if payload.email_preferences is not None:
        user.email_preferences = {**(user.email_preferences or {}), **payload.email_preferences}
    if payload.onboarding_completed is not None:
        user.onboarding_completed = payload.onboarding_completed

    record_audit_log(db, action="user.updated", resource_type="user", resource_id=str(user.id), user_id=user.id)
    db.commit()
    db.refresh(user)
    return get_me(user)


@router.get("/me/export")
def export_my_data(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    profile = user.profile
    data = {
        "exported_at": user.updated_at.isoformat(),
        "user": {
            "id": str(user.id),
            "email": user.email,
            "role": user.role,
            "timezone": user.timezone,
            "created_at": user.created_at.isoformat(),
        },
        "profile": {
            "full_name": profile.full_name if profile else "",
            "headline": profile.headline if profile else "",
            "university": profile.university if profile else "",
            "degree": profile.degree if profile else "",
            "graduation_year": profile.graduation_year if profile else None,
            "hometown": profile.hometown if profile else "",
            "current_location": profile.current_location if profile else "",
            "high_school": profile.high_school if profile else "",
            "extracurriculars": profile.extracurriculars if profile else [],
            "education_history": profile.education_history if profile else [],
            "experience_history": profile.experience_history if profile else [],
            "projects": profile.projects if profile else [],
            "career_objectives": profile.career_objectives if profile else "",
        },
        "skills": [s.skill_name for s in user.skills],
        "interests": [i.interest_name for i in user.interests],
        "resumes": [
            {"id": str(r.id), "filename": r.original_filename, "parsed_data": r.parsed_data, "created_at": r.created_at.isoformat()}
            for r in user.resumes
        ],
        "swipes_count": db.query(Swipe).filter(Swipe.user_id == user.id).count(),
        "matches_count": db.query(Match).filter(Match.user_id == user.id).count(),
        "drafts": [
            {"id": str(d.id), "subject": d.subject, "status": d.status, "sent_at": d.sent_at.isoformat() if d.sent_at else None}
            for d in db.query(OutreachDraft).filter(OutreachDraft.user_id == user.id).all()
        ],
        "pipeline_contacts": [
            {"id": str(c.id), "stage": c.stage, "tags": c.tags, "next_action": c.next_action}
            for c in db.query(OutreachContact).filter(OutreachContact.user_id == user.id).all()
        ],
        "calendar_events": [
            {"id": str(e.id), "title": e.title, "start_time": e.start_time.isoformat(), "status": e.status}
            for e in db.query(CalendarEvent).filter(CalendarEvent.user_id == user.id).all()
        ],
    }
    record_audit_log(db, action="user.data_exported", resource_type="user", resource_id=str(user.id), user_id=user.id)
    db.commit()
    return Response(
        content=json.dumps(data, indent=2),
        media_type="application/json",
        headers={"Content-Disposition": 'attachment; filename="ping-data-export.json"'},
    )


@router.get("/me/notifications")
def list_notifications(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    items = (
        db.query(Notification)
        .filter(Notification.user_id == user.id)
        .order_by(Notification.created_at.desc())
        .limit(30)
        .all()
    )
    return [
        {
            "id": str(n.id),
            "kind": n.kind,
            "title": n.title,
            "body": n.body,
            "link": n.link,
            "is_read": n.is_read,
            "created_at": n.created_at.isoformat(),
        }
        for n in items
    ]


@router.post("/me/notifications/{notification_id}/read")
def mark_notification_read(notification_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    note = db.query(Notification).filter(Notification.id == notification_id, Notification.user_id == user.id).first()
    if note:
        note.is_read = True
        db.commit()
    return {"ok": True}


@router.delete("/me")
def delete_my_account(response: Response, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Securely deletes the authenticated user's account, stored resume files, tokens, and private records."""
    resumes = db.query(Resume).filter(Resume.user_id == user.id).all()
    for r in resumes:
        if r.storage_path and os.path.exists(r.storage_path):
            try:
                os.remove(r.storage_path)
            except OSError:
                pass

    # Clean up dependent records explicitly for dialect consistency
    for model in (
        MeetingNote,
        CalendarEvent,
        FollowupTask,
        ContactNote,
        OutreachContact,
        EmailEvent,
        OutreachDraft,
        EmailAccount,
        MatchScore,
        SavedProfessional,
        Match,
        Swipe,
        SavedSearch,
        Notification,
    ):
        db.query(model).filter(model.user_id == user.id).delete(synchronize_session=False)

    record_audit_log(db, action="user.account_deleted", resource_type="user", resource_id=str(user.id), user_id=None)
    db.delete(user)
    db.commit()
    response.delete_cookie("ping_access_token")
    return {"deleted": True}
