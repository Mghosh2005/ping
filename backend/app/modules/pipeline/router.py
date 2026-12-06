from datetime import datetime, timezone
from typing import List, Optional
import uuid

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session, joinedload

from app.core.audit import record_audit_log
from app.core.deps import get_current_user
from app.core.exceptions import BadRequestError, ForbiddenError, NotFoundError
from app.db.session import get_db
from app.models.crm import CalendarEvent, ContactNote, FollowupTask, OutreachContact
from app.models.outreach import EmailEvent, OutreachDraft
from app.models.professional import Professional
from app.models.user import User
from app.modules.matching.service import compute_match_scores
from app.modules.professionals.router import serialize_professional

router = APIRouter(prefix="/pipeline", tags=["pipeline"])

PIPELINE_STAGES = [
    "Discovered",
    "Saved",
    "Drafted",
    "Scheduled",
    "Contacted",
    "Replied",
    "Interested",
    "Meeting Booked",
    "Meeting Completed",
    "Follow-up Needed",
    "Archived",
]


class CreatePipelineContactRequest(BaseModel):
    professional_id: uuid.UUID
    stage: str = "Saved"
    tags: List[str] = Field(default_factory=list)
    next_action: str = Field(default="", max_length=300)


class UpdatePipelineContactRequest(BaseModel):
    stage: Optional[str] = None
    tags: Optional[List[str]] = None
    next_action: Optional[str] = Field(default=None, max_length=300)
    next_action_date: Optional[datetime] = None
    reply_recorded: Optional[bool] = None
    reply_sentiment: Optional[str] = Field(default=None, pattern="^(positive|neutral|negative)$")
    allow_followups_after_meeting: Optional[bool] = None


class AddContactNoteRequest(BaseModel):
    content: str = Field(min_length=1, max_length=3000)


def _stop_pending_followups(db: Session, contact: OutreachContact, reason: str) -> None:
    contact.followups_paused = True
    tasks = db.query(FollowupTask).filter(
        FollowupTask.contact_id == contact.id,
        FollowupTask.status == "pending",
    ).all()
    for t in tasks:
        t.status = "stopped"
        t.stop_reason = reason


def _serialize_contact(db: Session, user: User, contact: OutreachContact, prof: Optional[Professional]) -> dict:
    scores = compute_match_scores(db, user, prof, persist=False) if prof else None
    notes = (
        db.query(ContactNote)
        .filter(ContactNote.contact_id == contact.id)
        .order_by(ContactNote.created_at.desc())
        .all()
    )
    drafts = (
        db.query(OutreachDraft)
        .filter(OutreachDraft.user_id == user.id, OutreachDraft.professional_id == contact.professional_id)
        .order_by(OutreachDraft.created_at.desc())
        .all()
    )
    tasks = (
        db.query(FollowupTask)
        .filter(FollowupTask.contact_id == contact.id)
        .order_by(FollowupTask.day_offset.asc())
        .all()
    )
    meetings = (
        db.query(CalendarEvent)
        .filter(CalendarEvent.user_id == user.id, CalendarEvent.professional_id == contact.professional_id)
        .order_by(CalendarEvent.start_time.desc())
        .all()
    )
    return {
        "id": str(contact.id),
        "professional_id": str(contact.professional_id),
        "stage": contact.stage,
        "tags": contact.tags or [],
        "next_action": contact.next_action,
        "next_action_date": contact.next_action_date.isoformat() if contact.next_action_date else None,
        "reply_recorded": contact.reply_recorded,
        "reply_sentiment": contact.reply_sentiment,
        "reply_source": contact.reply_source,
        "reply_recorded_at": contact.reply_recorded_at.isoformat() if contact.reply_recorded_at else None,
        "followups_paused": contact.followups_paused,
        "allow_followups_after_meeting": contact.allow_followups_after_meeting,
        "last_contacted_at": contact.last_contacted_at.isoformat() if contact.last_contacted_at else None,
        "created_at": contact.created_at.isoformat(),
        "updated_at": contact.updated_at.isoformat(),
        "professional": serialize_professional(prof, scores) if prof else None,
        "notes": [{"id": str(n.id), "content": n.content, "created_at": n.created_at.isoformat()} for n in notes],
        "email_history": [
            {
                "id": str(d.id),
                "subject": d.subject,
                "status": d.status,
                "sequence_step": d.sequence_step,
                "sent_at": d.sent_at.isoformat() if d.sent_at else None,
                "created_at": d.created_at.isoformat(),
            }
            for d in drafts
        ],
        "followup_tasks": [
            {
                "id": str(t.id),
                "day_offset": t.day_offset,
                "due_at": t.due_at.isoformat(),
                "status": t.status,
                "stop_reason": t.stop_reason,
            }
            for t in tasks
        ],
        "meetings": [
            {
                "id": str(m.id),
                "title": m.title,
                "start_time": m.start_time.isoformat(),
                "status": m.status,
                "outcome": m.outcome,
            }
            for m in meetings
        ],
    }


@router.get("/stages")
def list_stages():
    return {"stages": PIPELINE_STAGES}


@router.get("")
def list_pipeline(
    stage: Optional[str] = None,
    tag: Optional[str] = None,
    q: Optional[str] = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = (
        db.query(OutreachContact, Professional)
        .join(Professional, OutreachContact.professional_id == Professional.id)
        .options(joinedload(Professional.skills), joinedload(Professional.interests))
        .filter(OutreachContact.user_id == user.id)
    )
    if stage:
        query = query.filter(OutreachContact.stage == stage)
    rows = query.order_by(OutreachContact.updated_at.desc()).all()

    results = []
    for contact, prof in rows:
        if tag and tag.lower() not in [t.lower() for t in (contact.tags or [])]:
            continue
        if q:
            ql = q.lower()
            if not (
                ql in prof.full_name.lower()
                or ql in prof.company.lower()
                or ql in prof.role.lower()
                or ql in contact.next_action.lower()
            ):
                continue
        results.append(_serialize_contact(db, user, contact, prof))
    return {"stages": PIPELINE_STAGES, "contacts": results}


@router.post("")
def add_to_pipeline(
    payload: CreatePipelineContactRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.stage not in PIPELINE_STAGES:
        raise BadRequestError(f"Invalid stage. Must be one of: {', '.join(PIPELINE_STAGES)}")
    prof = db.query(Professional).filter(Professional.id == payload.professional_id).first()
    if not prof:
        raise NotFoundError("Professional")

    contact = db.query(OutreachContact).filter(
        OutreachContact.user_id == user.id,
        OutreachContact.professional_id == prof.id,
    ).first()
    if not contact:
        contact = OutreachContact(
            user_id=user.id,
            professional_id=prof.id,
            stage=payload.stage,
            tags=payload.tags,
            next_action=payload.next_action,
        )
        db.add(contact)
    else:
        contact.stage = payload.stage
        if payload.tags:
            contact.tags = payload.tags
        if payload.next_action:
            contact.next_action = payload.next_action

    db.commit()
    db.refresh(contact)
    return _serialize_contact(db, user, contact, prof)


@router.get("/{contact_id}")
def get_pipeline_contact(
    contact_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    contact = db.query(OutreachContact).filter(OutreachContact.id == contact_id).first()
    if not contact:
        raise NotFoundError("Pipeline contact")
    if contact.user_id != user.id:
        raise ForbiddenError()
    prof = db.query(Professional).filter(Professional.id == contact.professional_id).first()
    return _serialize_contact(db, user, contact, prof)


@router.patch("/{contact_id}")
def update_pipeline_contact(
    contact_id: uuid.UUID,
    payload: UpdatePipelineContactRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    contact = db.query(OutreachContact).filter(OutreachContact.id == contact_id).first()
    if not contact:
        raise NotFoundError("Pipeline contact")
    if contact.user_id != user.id:
        raise ForbiddenError()

    if payload.stage is not None:
        if payload.stage not in PIPELINE_STAGES:
            raise BadRequestError("Invalid pipeline stage")
        contact.stage = payload.stage
        if payload.stage == "Archived":
            _stop_pending_followups(db, contact, "contact_archived")
        elif payload.stage in ("Replied", "Interested"):
            contact.reply_recorded = True
            contact.reply_source = contact.reply_source or "manual"
            contact.reply_recorded_at = contact.reply_recorded_at or datetime.now(timezone.utc)
            _stop_pending_followups(db, contact, "reply_recorded")
        elif payload.stage == "Meeting Booked" and not (payload.allow_followups_after_meeting or contact.allow_followups_after_meeting):
            _stop_pending_followups(db, contact, "meeting_booked")

    if payload.tags is not None:
        contact.tags = payload.tags
    if payload.next_action is not None:
        contact.next_action = payload.next_action
    if payload.next_action_date is not None:
        contact.next_action_date = payload.next_action_date
    if payload.allow_followups_after_meeting is not None:
        contact.allow_followups_after_meeting = payload.allow_followups_after_meeting
    if payload.reply_recorded is not None:
        contact.reply_recorded = payload.reply_recorded
        if payload.reply_recorded:
            contact.reply_source = "manual"
            contact.reply_recorded_at = datetime.now(timezone.utc)
            if contact.stage in ("Contacted", "Drafted", "Scheduled"):
                contact.stage = "Replied"
            _stop_pending_followups(db, contact, "reply_recorded")
            db.add(
                EmailEvent(
                    user_id=user.id,
                    professional_id=contact.professional_id,
                    event_type="positive_reply_recorded" if payload.reply_sentiment == "positive" else "manual_reply_recorded",
                    source="manual_user_record",
                    metadata_json={"sentiment": payload.reply_sentiment or "neutral"},
                )
            )
    if payload.reply_sentiment is not None:
        contact.reply_sentiment = payload.reply_sentiment

    record_audit_log(db, action="pipeline.updated", resource_type="outreach_contact", resource_id=str(contact.id), user_id=user.id)
    db.commit()
    db.refresh(contact)
    prof = db.query(Professional).filter(Professional.id == contact.professional_id).first()
    return _serialize_contact(db, user, contact, prof)


@router.post("/{contact_id}/notes")
def add_contact_note(
    contact_id: uuid.UUID,
    payload: AddContactNoteRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    contact = db.query(OutreachContact).filter(OutreachContact.id == contact_id).first()
    if not contact:
        raise NotFoundError("Pipeline contact")
    if contact.user_id != user.id:
        raise ForbiddenError()

    note = ContactNote(user_id=user.id, contact_id=contact.id, content=payload.content.strip())
    db.add(note)
    db.commit()
    db.refresh(note)
    return {"id": str(note.id), "content": note.content, "created_at": note.created_at.isoformat()}
