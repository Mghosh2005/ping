from datetime import datetime, timezone
from typing import Optional
import uuid

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.core.exceptions import BadRequestError, ConflictError, ForbiddenError, NotFoundError
from app.db.session import get_db
from app.models.crm import FollowupTask, OutreachContact
from app.models.outreach import OutreachDraft
from app.models.professional import Professional
from app.models.user import User

router = APIRouter(prefix="/followups", tags=["followups"])


class RescheduleFollowupRequest(BaseModel):
    due_at: datetime


@router.get("")
def list_followups(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = (
        db.query(FollowupTask, OutreachContact, Professional)
        .join(OutreachContact, FollowupTask.contact_id == OutreachContact.id)
        .join(Professional, FollowupTask.professional_id == Professional.id)
        .filter(FollowupTask.user_id == user.id)
    )
    if status_filter:
        q = q.filter(FollowupTask.status == status_filter)
    rows = q.order_by(FollowupTask.due_at.asc()).all()

    return [
        {
            "id": str(t.id),
            "contact_id": str(t.contact_id),
            "professional_id": str(t.professional_id),
            "professional_name": prof.full_name,
            "professional_role": prof.role,
            "professional_company": prof.company,
            "contact_stage": contact.stage,
            "day_offset": t.day_offset,
            "due_at": t.due_at.isoformat(),
            "status": t.status,
            "stop_reason": t.stop_reason,
            "draft_id": str(t.draft_id) if t.draft_id else None,
        }
        for t, contact, prof in rows
    ]


@router.post("/{task_id}/generate")
def generate_followup_draft(
    task_id: uuid.UUID,
    allow_if_meeting_booked: bool = Query(default=False),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    task = db.query(FollowupTask).filter(FollowupTask.id == task_id).first()
    if not task:
        raise NotFoundError("Follow-up task")
    if task.user_id != user.id:
        raise ForbiddenError()

    if task.draft_id is not None:
        raise ConflictError("A follow-up draft has already been generated for this step (duplicate prevented)")

    contact = db.query(OutreachContact).filter(OutreachContact.id == task.contact_id).first()
    prof = db.query(Professional).filter(Professional.id == task.professional_id).first()
    if not contact or not prof:
        raise NotFoundError("Contact")

    # Enforce Reachly stop rules
    if contact.reply_recorded:
        task.status = "stopped"
        task.stop_reason = "reply_recorded"
        db.commit()
        raise BadRequestError("Follow-up stopped because a reply was already recorded")
    if contact.stage == "Archived":
        task.status = "stopped"
        task.stop_reason = "contact_archived"
        db.commit()
        raise BadRequestError("Follow-up stopped because contact is archived")
    if contact.stage in ("Meeting Booked", "Meeting Completed") and not (allow_if_meeting_booked or contact.allow_followups_after_meeting):
        task.status = "stopped"
        task.stop_reason = "meeting_booked"
        db.commit()
        raise BadRequestError("Follow-up stopped because a meeting is already booked")

    prev_draft = (
        db.query(OutreachDraft)
        .filter(
            OutreachDraft.user_id == user.id,
            OutreachDraft.professional_id == prof.id,
            OutreachDraft.sequence_step == 0,
        )
        .order_by(OutreachDraft.created_at.desc())
        .first()
    )
    sender_name = (user.profile.full_name if user.profile and user.profile.full_name else user.email.split("@")[0])
    first_name = prof.full_name.split()[0]
    base_subject = prev_draft.subject if prev_draft else f"Connecting regarding {prof.company}"

    step_map = {7: 1, 14: 2, 21: 3}
    step_num = step_map.get(task.day_offset, 1)

    if task.day_offset == 7:
        body = (
            f"Hi {first_name},\n\n"
            f"Just floating my previous note back up in case it got buried during a busy week. "
            f"I'd still love a brief 15-minute chat to learn from your experience as {prof.role} at {prof.company}.\n\n"
            f"Best,\n{sender_name}"
        )
    elif task.day_offset == 14:
        body = (
            f"Hi {first_name},\n\n"
            f"Following up once more—I know schedules at {prof.company} move quickly. "
            f"If a quick call doesn't work right now, even a couple sentences via email on how you approached your path into {prof.industry} would mean a lot.\n\n"
            f"Warmly,\n{sender_name}"
        )
    else:
        body = (
            f"Hi {first_name},\n\n"
            f"This will be my final follow-up so I don't crowd your inbox. "
            f"If things ease up down the road and you're open to connecting, I'd be glad to chat anytime. Wishing you all the best!\n\n"
            f"Best regards,\n{sender_name}"
        )

    draft = OutreachDraft(
        user_id=user.id,
        professional_id=prof.id,
        recipient_email=prev_draft.recipient_email if prev_draft else prof.authorized_email,
        style="concise",
        cta="15-minute coffee chat",
        subject=f"Re: {base_subject}" if not base_subject.startswith("Re:") else base_subject,
        body=body,
        personalization_explanation=f"Reachly Day-{task.day_offset} follow-up draft requiring explicit approval before sending.",
        supporting_data=[f"Follow-up step: Day {task.day_offset}"],
        missing_info_warnings=[] if (prev_draft and prev_draft.recipient_email) or prof.authorized_email else ["Recipient email missing"],
        sequence_step=step_num,
        status="draft",
        is_approved=False,
    )
    db.add(draft)
    db.flush()

    task.draft_id = draft.id
    task.status = "drafted"
    db.commit()
    db.refresh(task)
    return {
        "task_id": str(task.id),
        "draft_id": str(draft.id),
        "day_offset": task.day_offset,
        "status": task.status,
        "subject": draft.subject,
        "body": draft.body,
        "is_approved": draft.is_approved,
    }


@router.patch("/{task_id}")
def reschedule_followup(
    task_id: uuid.UUID,
    payload: RescheduleFollowupRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    task = db.query(FollowupTask).filter(FollowupTask.id == task_id).first()
    if not task:
        raise NotFoundError("Follow-up task")
    if task.user_id != user.id:
        raise ForbiddenError()
    due = payload.due_at
    if due.tzinfo is None:
        due = due.replace(tzinfo=timezone.utc)
    task.due_at = due
    db.commit()
    return {"id": str(task.id), "due_at": task.due_at.isoformat()}


@router.post("/{task_id}/dismiss")
def dismiss_followup(
    task_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    task = db.query(FollowupTask).filter(FollowupTask.id == task_id).first()
    if not task:
        raise NotFoundError("Follow-up task")
    if task.user_id != user.id:
        raise ForbiddenError()
    task.status = "dismissed"
    task.stop_reason = "user_dismissed"
    db.commit()
    return {"id": str(task.id), "status": task.status}
