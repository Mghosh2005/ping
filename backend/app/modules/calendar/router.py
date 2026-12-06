from datetime import datetime, timedelta, timezone
from typing import List, Optional
import uuid

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.audit import record_audit_log
from app.core.deps import get_current_user
from app.core.exceptions import BadRequestError, ForbiddenError, NotFoundError
from app.core.security import decrypt_token
from app.db.session import get_db
from app.models.crm import CalendarEvent, FollowupTask, MeetingNote, OutreachContact
from app.models.outreach import EmailAccount
from app.models.professional import Professional
from app.models.user import User
from app.modules.integrations.calendar_provider import google_calendar_provider
from app.modules.integrations.gmail_provider import gmail_provider

router = APIRouter(prefix="/calendar", tags=["calendar"])

MEETING_STATES = {"Proposed", "Confirmed", "Completed", "Cancelled"}


class CreateEventRequest(BaseModel):
    professional_id: Optional[uuid.UUID] = None
    title: str = Field(min_length=1, max_length=255)
    description: str = ""
    start_time: datetime
    duration_minutes: int = Field(default=20, ge=5, le=240)
    timezone: str = "UTC"
    location_or_link: str = ""
    status: str = "Proposed"
    sync_to_google: bool = False


class UpdateEventRequest(BaseModel):
    title: Optional[str] = Field(default=None, max_length=255)
    description: Optional[str] = None
    start_time: Optional[datetime] = None
    duration_minutes: Optional[int] = Field(default=None, ge=5, le=240)
    status: Optional[str] = None
    outcome: Optional[str] = Field(default=None, max_length=300)
    location_or_link: Optional[str] = None


class CreateMeetingNoteRequest(BaseModel):
    notes: str = Field(min_length=1, max_length=5000)
    action_items: List[str] = Field(default_factory=list)


def _serialize_event(db: Session, ev: CalendarEvent, prof: Optional[Professional]) -> dict:
    notes = (
        db.query(MeetingNote)
        .filter(MeetingNote.calendar_event_id == ev.id)
        .order_by(MeetingNote.created_at.desc())
        .all()
    )
    return {
        "id": str(ev.id),
        "professional_id": str(ev.professional_id) if ev.professional_id else None,
        "professional_name": prof.full_name if prof else None,
        "professional_company": prof.company if prof else None,
        "contact_id": str(ev.contact_id) if ev.contact_id else None,
        "title": ev.title,
        "description": ev.description,
        "start_time": ev.start_time.isoformat(),
        "duration_minutes": ev.duration_minutes,
        "timezone": ev.timezone,
        "location_or_link": ev.location_or_link,
        "status": ev.status,
        "outcome": ev.outcome,
        "external_event_id": ev.external_event_id,
        "provider": ev.provider,
        "notes": [
            {
                "id": str(n.id),
                "notes": n.notes,
                "action_items": n.action_items or [],
                "created_at": n.created_at.isoformat(),
            }
            for n in notes
        ],
    }


@router.get("/events")
def list_events(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = (
        db.query(CalendarEvent, Professional)
        .outerjoin(Professional, CalendarEvent.professional_id == Professional.id)
        .filter(CalendarEvent.user_id == user.id)
        .order_by(CalendarEvent.start_time.asc())
        .all()
    )
    google_connected = (
        db.query(EmailAccount)
        .filter(EmailAccount.user_id == user.id, EmailAccount.provider == "gmail", EmailAccount.status == "connected")
        .first()
    )
    has_cal_scope = bool(google_connected and any("calendar" in s for s in (google_connected.scopes or [])))
    return {
        "google_calendar_configured": google_calendar_provider.is_configured,
        "google_calendar_connected": has_cal_scope,
        "events": [_serialize_event(db, ev, prof) for ev, prof in rows],
    }


@router.post("/events")
def create_event(
    payload: CreateEventRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.status not in MEETING_STATES:
        raise BadRequestError(f"Invalid meeting status. Must be one of: {', '.join(sorted(MEETING_STATES))}")

    prof = None
    contact = None
    if payload.professional_id:
        prof = db.query(Professional).filter(Professional.id == payload.professional_id).first()
        if not prof:
            raise NotFoundError("Professional")
        contact = db.query(OutreachContact).filter(
            OutreachContact.user_id == user.id,
            OutreachContact.professional_id == prof.id,
        ).first()
        if not contact:
            contact = OutreachContact(user_id=user.id, professional_id=prof.id, stage="Meeting Booked")
            db.add(contact)
            db.flush()
        else:
            contact.stage = "Meeting Booked"
        if not contact.allow_followups_after_meeting:
            contact.followups_paused = True
            for t in db.query(FollowupTask).filter(FollowupTask.contact_id == contact.id, FollowupTask.status == "pending").all():
                t.status = "stopped"
                t.stop_reason = "meeting_booked"

    start = payload.start_time
    if start.tzinfo is None:
        start = start.replace(tzinfo=timezone.utc)

    external_id = None
    provider = "local"
    if payload.sync_to_google:
        acct = (
            db.query(EmailAccount)
            .filter(EmailAccount.user_id == user.id, EmailAccount.provider == "gmail", EmailAccount.status == "connected")
            .first()
        )
        if not acct or not any("calendar" in s for s in (acct.scopes or [])):
            raise BadRequestError("Google Calendar is not connected with calendar.events scope")
        token = decrypt_token(acct.encrypted_access_token)
        if acct.token_expires_at:
            exp = acct.token_expires_at if acct.token_expires_at.tzinfo else acct.token_expires_at.replace(tzinfo=timezone.utc)
            if exp <= datetime.now(timezone.utc) + timedelta(minutes=2) and acct.encrypted_refresh_token:
                refreshed = gmail_provider.refresh_access_token(acct.encrypted_refresh_token)
                token = refreshed["access_token"]
                acct.encrypted_access_token = refreshed["encrypted_access_token"]
                acct.token_expires_at = refreshed["token_expires_at"]
        g_ev = google_calendar_provider.create_event(
            access_token=token,
            title=payload.title,
            description=payload.description,
            start_time=start,
            duration_minutes=payload.duration_minutes,
            timezone_name=payload.timezone,
            attendee_email=prof.authorized_email if prof else None,
        )
        external_id = g_ev.get("id")
        provider = "google_calendar"

    ev = CalendarEvent(
        user_id=user.id,
        professional_id=prof.id if prof else None,
        contact_id=contact.id if contact else None,
        title=payload.title,
        description=payload.description,
        start_time=start,
        duration_minutes=payload.duration_minutes,
        timezone=payload.timezone,
        location_or_link=payload.location_or_link,
        status=payload.status,
        external_event_id=external_id,
        provider=provider,
    )
    db.add(ev)
    record_audit_log(db, action="calendar.event_created", resource_type="calendar_event", resource_id=str(ev.id), user_id=user.id)
    db.commit()
    db.refresh(ev)
    return _serialize_event(db, ev, prof)


@router.patch("/events/{event_id}")
def update_event(
    event_id: uuid.UUID,
    payload: UpdateEventRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ev = db.query(CalendarEvent).filter(CalendarEvent.id == event_id).first()
    if not ev:
        raise NotFoundError("Calendar event")
    if ev.user_id != user.id:
        raise ForbiddenError()

    if payload.title is not None:
        ev.title = payload.title
    if payload.description is not None:
        ev.description = payload.description
    if payload.start_time is not None:
        ev.start_time = payload.start_time if payload.start_time.tzinfo else payload.start_time.replace(tzinfo=timezone.utc)
    if payload.duration_minutes is not None:
        ev.duration_minutes = payload.duration_minutes
    if payload.location_or_link is not None:
        ev.location_or_link = payload.location_or_link
    if payload.outcome is not None:
        ev.outcome = payload.outcome
    if payload.status is not None:
        if payload.status not in MEETING_STATES:
            raise BadRequestError("Invalid meeting state")
        ev.status = payload.status
        if payload.status == "Completed" and ev.contact_id:
            contact = db.query(OutreachContact).filter(OutreachContact.id == ev.contact_id).first()
            if contact:
                contact.stage = "Meeting Completed"

    db.commit()
    db.refresh(ev)
    prof = db.query(Professional).filter(Professional.id == ev.professional_id).first() if ev.professional_id else None
    return _serialize_event(db, ev, prof)


@router.post("/events/{event_id}/notes")
def add_meeting_note(
    event_id: uuid.UUID,
    payload: CreateMeetingNoteRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ev = db.query(CalendarEvent).filter(CalendarEvent.id == event_id).first()
    if not ev:
        raise NotFoundError("Calendar event")
    if ev.user_id != user.id:
        raise ForbiddenError()

    note = MeetingNote(
        user_id=user.id,
        calendar_event_id=ev.id,
        notes=payload.notes.strip(),
        action_items=payload.action_items,
    )
    db.add(note)
    db.commit()
    db.refresh(note)
    return {
        "id": str(note.id),
        "calendar_event_id": str(ev.id),
        "notes": note.notes,
        "action_items": note.action_items,
        "created_at": note.created_at.isoformat(),
    }


@router.post("/sync")
def sync_google_calendar(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    acct = (
        db.query(EmailAccount)
        .filter(EmailAccount.user_id == user.id, EmailAccount.provider == "gmail", EmailAccount.status == "connected")
        .first()
    )
    if not acct or not any("calendar" in s for s in (acct.scopes or [])):
        raise BadRequestError("Google Calendar is not connected with calendar.events scope")

    try:
        token = decrypt_token(acct.encrypted_access_token)
        if acct.token_expires_at:
            exp = acct.token_expires_at if acct.token_expires_at.tzinfo else acct.token_expires_at.replace(tzinfo=timezone.utc)
            if exp <= datetime.now(timezone.utc) + timedelta(minutes=2) and acct.encrypted_refresh_token:
                refreshed = gmail_provider.refresh_access_token(acct.encrypted_refresh_token)
                token = refreshed["access_token"]
                acct.encrypted_access_token = refreshed["encrypted_access_token"]
                acct.token_expires_at = refreshed["token_expires_at"]
        items = google_calendar_provider.list_upcoming_events(token, datetime.now(timezone.utc))
    except Exception as exc:
        raise BadRequestError(f"Failed to sync Google Calendar: {str(exc)[:250]}") from exc

    imported = 0
    for item in items:
        ext_id = item.get("id")
        start_raw = (item.get("start") or {}).get("dateTime")
        if not ext_id or not start_raw:
            continue
        exists = db.query(CalendarEvent).filter(CalendarEvent.user_id == user.id, CalendarEvent.external_event_id == ext_id).first()
        if exists:
            continue
        db.add(
            CalendarEvent(
                user_id=user.id,
                title=(item.get("summary") or "Calendar Meeting")[:255],
                description=(item.get("description") or "")[:2000],
                start_time=datetime.fromisoformat(start_raw.replace("Z", "+00:00")),
                duration_minutes=30,
                status="Confirmed",
                external_event_id=ext_id,
                provider="google_calendar",
            )
        )
        imported += 1
    db.commit()
    return {"synced": True, "imported_count": imported}
