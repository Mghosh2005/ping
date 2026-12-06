from datetime import datetime, timedelta, timezone
from typing import Optional
import uuid

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.orm import Session, joinedload

from app.core.audit import create_notification, record_audit_log
from app.core.config import settings
from app.core.deps import get_current_user
from app.core.exceptions import BadRequestError, ConflictError, ForbiddenError, NotFoundError
from app.core.security import decrypt_token
from app.db.session import get_db
from app.models.crm import FollowupTask, OutreachContact
from app.models.outreach import EmailAccount, EmailEvent, OutreachDraft
from app.models.professional import Professional
from app.models.user import User
from app.modules.integrations.gmail_provider import gmail_provider
from app.modules.integrations.outlook_provider import outlook_provider
from app.modules.matching.service import compute_match_scores
from app.modules.outreach.service import generate_grounded_draft, transform_email_text

router = APIRouter(prefix="/outreach", tags=["outreach"])


class GenerateOutreachRequest(BaseModel):
    professional_id: uuid.UUID
    style: str = "professional"
    cta: str = Field(default="15-minute coffee chat", max_length=255)
    custom_note: str = Field(default="", max_length=1000)


class Top10GenerateRequest(BaseModel):
    style: str = "professional"
    cta: str = Field(default="15-minute coffee chat", max_length=255)
    limit: int = Field(default=10, ge=1, le=10)


class UpdateDraftRequest(BaseModel):
    subject: Optional[str] = Field(default=None, min_length=1, max_length=300)
    body: Optional[str] = Field(default=None, min_length=1)
    recipient_email: Optional[EmailStr] = None
    style: Optional[str] = None
    cta: Optional[str] = None
    email_account_id: Optional[uuid.UUID] = None


class TransformDraftRequest(BaseModel):
    action: str = Field(pattern="^(regenerate|shorten|expand|more_formal|more_conversational|change_cta|rewrite_selection)$")
    new_cta: Optional[str] = None
    selected_text: Optional[str] = None
    instruction: Optional[str] = None


class SendDraftRequest(BaseModel):
    email_account_id: Optional[uuid.UUID] = None
    recipient_email: Optional[EmailStr] = None


class ScheduleDraftRequest(BaseModel):
    scheduled_at: datetime
    user_timezone: str = "UTC"
    email_account_id: Optional[uuid.UUID] = None
    recipient_email: Optional[EmailStr] = None


def _serialize_draft(d: OutreachDraft, prof: Optional[Professional] = None) -> dict:
    return {
        "id": str(d.id),
        "professional_id": str(d.professional_id),
        "professional_name": prof.full_name if prof else None,
        "professional_role": prof.role if prof else None,
        "professional_company": prof.company if prof else None,
        "email_account_id": str(d.email_account_id) if d.email_account_id else None,
        "recipient_email": d.recipient_email,
        "style": d.style,
        "cta": d.cta,
        "subject": d.subject,
        "body": d.body,
        "personalization_explanation": d.personalization_explanation,
        "supporting_data": d.supporting_data or [],
        "missing_info_warnings": d.missing_info_warnings or [],
        "sequence_step": d.sequence_step,
        "status": d.status,
        "is_approved": d.is_approved,
        "approved_at": d.approved_at.isoformat() if d.approved_at else None,
        "scheduled_at": d.scheduled_at.isoformat() if d.scheduled_at else None,
        "user_timezone": d.user_timezone,
        "provider_message_id": d.provider_message_id,
        "sent_at": d.sent_at.isoformat() if d.sent_at else None,
        "last_error": d.last_error,
        "created_at": d.created_at.isoformat(),
        "updated_at": d.updated_at.isoformat(),
    }


def _ensure_crm_contact(db: Session, user_id: uuid.UUID, prof_id: uuid.UUID, target_stage: str) -> OutreachContact:
    contact = db.query(OutreachContact).filter(
        OutreachContact.user_id == user_id,
        OutreachContact.professional_id == prof_id,
    ).first()
    if not contact:
        contact = OutreachContact(user_id=user_id, professional_id=prof_id, stage=target_stage)
        db.add(contact)
        db.flush()
    else:
        stage_order = [
            "Discovered", "Saved", "Drafted", "Scheduled", "Contacted",
            "Replied", "Interested", "Meeting Booked", "Meeting Completed", "Follow-up Needed", "Archived",
        ]
        if contact.stage in stage_order and target_stage in stage_order:
            if stage_order.index(target_stage) > stage_order.index(contact.stage):
                contact.stage = target_stage
    return contact


def _schedule_reachly_followups(db: Session, user_id: uuid.UUID, contact: OutreachContact, sent_at: datetime) -> None:
    if contact.followups_paused or contact.reply_recorded or contact.stage == "Archived":
        return
    for day_offset in (7, 14, 21):
        exists = db.query(FollowupTask).filter(
            FollowupTask.user_id == user_id,
            FollowupTask.contact_id == contact.id,
            FollowupTask.day_offset == day_offset,
        ).first()
        if not exists:
            db.add(
                FollowupTask(
                    user_id=user_id,
                    contact_id=contact.id,
                    professional_id=contact.professional_id,
                    day_offset=day_offset,
                    due_at=sent_at + timedelta(days=day_offset),
                    status="pending",
                )
            )


def execute_draft_send(db: Session, draft: OutreachDraft, user: User) -> OutreachDraft:
    """Performs verified, idempotent, approval-gated email delivery via connected Gmail/Outlook provider."""
    if not draft.is_approved:
        raise BadRequestError("Draft must be explicitly approved by the user before sending")
    if draft.status == "sent" or draft.provider_message_id:
        raise ConflictError("This draft has already been sent (duplicate-send prevented)")
    if draft.status == "cancelled":
        raise BadRequestError("Cancelled drafts cannot be sent")

    recipient = draft.recipient_email
    if not recipient:
        prof = db.query(Professional).filter(Professional.id == draft.professional_id).first()
        recipient = prof.authorized_email if prof else None
    if not recipient:
        raise BadRequestError("Recipient email address is required")

    account_query = db.query(EmailAccount).filter(
        EmailAccount.user_id == user.id,
        EmailAccount.status == "connected",
    )
    if draft.email_account_id:
        account_query = account_query.filter(EmailAccount.id == draft.email_account_id)
    account = account_query.first()
    if not account:
        raise BadRequestError(
            "No connected Gmail or Outlook account found. Connect an email provider in Settings before sending."
        )

    # Decrypt and refresh token if expired or near expiry
    try:
        access_token = decrypt_token(account.encrypted_access_token)
        now = datetime.now(timezone.utc)
        if account.token_expires_at:
            exp = account.token_expires_at
            if exp.tzinfo is None:
                exp = exp.replace(tzinfo=timezone.utc)
            if exp <= now + timedelta(minutes=2) and account.encrypted_refresh_token:
                if account.provider == "gmail":
                    refreshed = gmail_provider.refresh_access_token(account.encrypted_refresh_token)
                else:
                    refreshed = outlook_provider.refresh_access_token(account.encrypted_refresh_token)
                access_token = refreshed["access_token"]
                account.encrypted_access_token = refreshed["encrypted_access_token"]
                account.token_expires_at = refreshed["token_expires_at"]
    except Exception as exc:
        account.status = "error"
        account.last_error = f"Token refresh failed: {str(exc)[:300]}"
        db.commit()
        raise BadRequestError(
            f"{account.provider.title()} token expired or could not be refreshed. Please reconnect in Settings."
        ) from exc

    draft.status = "sending"
    draft.idempotency_key = draft.idempotency_key or f"send-{draft.id}"
    db.flush()

    try:
        if account.provider == "gmail":
            msg_id = gmail_provider.send_email(
                access_token=access_token,
                sender_email=account.email_address,
                to_email=recipient,
                subject=draft.subject,
                body=draft.body,
            )
        elif account.provider == "outlook":
            msg_id = outlook_provider.send_email(
                access_token=access_token,
                to_email=recipient,
                subject=draft.subject,
                body=draft.body,
            )
        else:
            raise BadRequestError(f"Unsupported provider: {account.provider}")
    except Exception as exc:
        draft.status = "failed"
        draft.retry_count += 1
        draft.last_error = str(exc)[:500]
        db.add(
            EmailEvent(
                user_id=user.id,
                draft_id=draft.id,
                professional_id=draft.professional_id,
                provider=account.provider,
                event_type="send_failed",
                source="provider_confirmed",
                metadata_json={"error": draft.last_error},
            )
        )
        db.commit()
        raise BadRequestError(f"Provider email delivery failed: {draft.last_error}") from exc

    sent_at = datetime.now(timezone.utc)
    draft.status = "sent"
    draft.provider_message_id = msg_id
    draft.sent_at = sent_at
    draft.last_error = None
    draft.email_account_id = account.id

    db.add(
        EmailEvent(
            user_id=user.id,
            draft_id=draft.id,
            professional_id=draft.professional_id,
            provider=account.provider,
            event_type="sent",
            source="provider_confirmed",
            provider_message_id=msg_id,
            metadata_json={"to": recipient},
        )
    )
    contact = _ensure_crm_contact(db, user.id, draft.professional_id, "Contacted")
    contact.last_contacted_at = sent_at
    if draft.sequence_step == 0:
        _schedule_reachly_followups(db, user.id, contact, sent_at)

    record_audit_log(
        db,
        action="outreach.sent",
        resource_type="outreach_draft",
        resource_id=str(draft.id),
        user_id=user.id,
        details={"provider": account.provider, "provider_message_id": msg_id},
    )
    db.commit()
    db.refresh(draft)
    return draft


@router.post("/generate")
def generate_outreach(
    payload: GenerateOutreachRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    prof = (
        db.query(Professional)
        .options(joinedload(Professional.skills), joinedload(Professional.interests), joinedload(Professional.embedding_row))
        .filter(Professional.id == payload.professional_id, Professional.is_active == True)  # noqa: E712
        .first()
    )
    if not prof:
        raise NotFoundError("Professional")

    gen = generate_grounded_draft(
        db=db,
        user=user,
        prof=prof,
        style=payload.style,
        cta=payload.cta,
        custom_note=payload.custom_note,
    )
    draft = OutreachDraft(
        user_id=user.id,
        professional_id=prof.id,
        recipient_email=prof.authorized_email,
        style=payload.style,
        cta=payload.cta,
        subject=gen["subject"],
        body=gen["body"],
        personalization_explanation=gen["personalization_explanation"],
        supporting_data=gen["supporting_data"],
        missing_info_warnings=gen["missing_info_warnings"],
        status="draft",
        is_approved=False,
    )
    db.add(draft)
    _ensure_crm_contact(db, user.id, prof.id, "Drafted")
    db.commit()
    db.refresh(draft)
    return _serialize_draft(draft, prof)


@router.post("/top-10")
def generate_top_10_recommendations(
    payload: Top10GenerateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Ranks top professionals and generates individual drafts requiring approval before sending."""
    candidates = (
        db.query(Professional)
        .options(joinedload(Professional.skills), joinedload(Professional.interests), joinedload(Professional.embedding_row))
        .filter(Professional.is_active == True, Professional.verification_status != "removed")  # noqa: E712
        .limit(120)
        .all()
    )
    existing_prof_ids = {
        row[0] for row in db.query(OutreachDraft.professional_id).filter(OutreachDraft.user_id == user.id).all()
    }
    ranked = []
    for p in candidates:
        if p.id in existing_prof_ids:
            continue
        s = compute_match_scores(db, user, p, persist=False)
        ranked.append((p, s, s["compatibility_score"] * 0.55 + s["relevance_score"] * 0.45))
    ranked.sort(key=lambda x: x[2], reverse=True)
    top_n = ranked[: payload.limit]

    created_drafts = []
    for prof, scores, _ in top_n:
        gen = generate_grounded_draft(db=db, user=user, prof=prof, style=payload.style, cta=payload.cta)
        draft = OutreachDraft(
            user_id=user.id,
            professional_id=prof.id,
            recipient_email=prof.authorized_email,
            style=payload.style,
            cta=payload.cta,
            subject=gen["subject"],
            body=gen["body"],
            personalization_explanation=gen["personalization_explanation"],
            supporting_data=gen["supporting_data"],
            missing_info_warnings=gen["missing_info_warnings"],
            status="draft",
            is_approved=False,
        )
        db.add(draft)
        _ensure_crm_contact(db, user.id, prof.id, "Drafted")
        created_drafts.append((draft, prof, scores))

    db.commit()
    results = []
    for draft, prof, scores in created_drafts:
        db.refresh(draft)
        item = _serialize_draft(draft, prof)
        item["compatibility_score"] = scores["compatibility_score"]
        item["relevance_score"] = scores["relevance_score"]
        results.append(item)
    return {"generated_count": len(results), "drafts": results}


@router.get("/drafts")
def list_drafts(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = (
        db.query(OutreachDraft, Professional)
        .outerjoin(Professional, OutreachDraft.professional_id == Professional.id)
        .filter(OutreachDraft.user_id == user.id)
    )
    if status_filter:
        q = q.filter(OutreachDraft.status == status_filter)
    rows = q.order_by(OutreachDraft.updated_at.desc()).all()
    return [_serialize_draft(d, p) for d, p in rows]


@router.patch("/drafts/{draft_id}")
def update_draft(
    draft_id: uuid.UUID,
    payload: UpdateDraftRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    draft = db.query(OutreachDraft).filter(OutreachDraft.id == draft_id).first()
    if not draft:
        raise NotFoundError("Draft")
    if draft.user_id != user.id:
        raise ForbiddenError()
    if draft.status == "sent":
        raise BadRequestError("Sent drafts cannot be edited")

    if payload.subject is not None:
        draft.subject = payload.subject
        draft.is_approved = False  # Editing resets explicit approval
    if payload.body is not None:
        draft.body = payload.body
        draft.is_approved = False
    if payload.recipient_email is not None:
        draft.recipient_email = str(payload.recipient_email)
    if payload.style is not None:
        draft.style = payload.style
    if payload.cta is not None:
        draft.cta = payload.cta
    if payload.email_account_id is not None:
        draft.email_account_id = payload.email_account_id

    if draft.status == "approved" and not draft.is_approved:
        draft.status = "draft"

    db.commit()
    db.refresh(draft)
    prof = db.query(Professional).filter(Professional.id == draft.professional_id).first()
    return _serialize_draft(draft, prof)


@router.post("/drafts/{draft_id}/transform")
def transform_draft(
    draft_id: uuid.UUID,
    payload: TransformDraftRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    draft = db.query(OutreachDraft).filter(OutreachDraft.id == draft_id).first()
    if not draft:
        raise NotFoundError("Draft")
    if draft.user_id != user.id:
        raise ForbiddenError()
    if draft.status == "sent":
        raise BadRequestError("Sent drafts cannot be modified")

    prof = db.query(Professional).filter(Professional.id == draft.professional_id).first()
    if payload.action == "regenerate" and prof:
        gen = generate_grounded_draft(db=db, user=user, prof=prof, style=draft.style, cta=payload.new_cta or draft.cta)
        draft.subject = gen["subject"]
        draft.body = gen["body"]
        draft.personalization_explanation = gen["personalization_explanation"]
        draft.supporting_data = gen["supporting_data"]
        draft.missing_info_warnings = gen["missing_info_warnings"]
    else:
        edited = transform_email_text(
            db=db,
            user=user,
            subject=draft.subject,
            body=draft.body,
            action=payload.action,
            new_cta=payload.new_cta,
            selected_text=payload.selected_text,
            instruction=payload.instruction,
        )
        draft.subject = edited["subject"]
        draft.body = edited["body"]
        if payload.new_cta:
            draft.cta = payload.new_cta

    draft.is_approved = False
    if draft.status == "approved":
        draft.status = "draft"
    db.commit()
    db.refresh(draft)
    return _serialize_draft(draft, prof)


@router.post("/drafts/{draft_id}/approve")
def approve_draft(
    draft_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    draft = db.query(OutreachDraft).filter(OutreachDraft.id == draft_id).first()
    if not draft:
        raise NotFoundError("Draft")
    if draft.user_id != user.id:
        raise ForbiddenError()
    if draft.status == "sent":
        raise ConflictError("Draft already sent")

    draft.is_approved = True
    draft.approved_at = datetime.now(timezone.utc)
    if draft.status in ("draft", "failed"):
        draft.status = "approved"
    db.add(
        EmailEvent(
            user_id=user.id,
            draft_id=draft.id,
            professional_id=draft.professional_id,
            event_type="approved",
            source="system",
        )
    )
    db.commit()
    db.refresh(draft)
    prof = db.query(Professional).filter(Professional.id == draft.professional_id).first()
    return _serialize_draft(draft, prof)


@router.post("/drafts/{draft_id}/send")
def send_draft(
    draft_id: uuid.UUID,
    payload: Optional[SendDraftRequest] = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    draft = db.query(OutreachDraft).filter(OutreachDraft.id == draft_id).first()
    if not draft:
        raise NotFoundError("Draft")
    if draft.user_id != user.id:
        raise ForbiddenError()

    if payload:
        if payload.email_account_id is not None:
            draft.email_account_id = payload.email_account_id
        if payload.recipient_email is not None:
            draft.recipient_email = str(payload.recipient_email)

    sent_draft = execute_draft_send(db, draft, user)
    prof = db.query(Professional).filter(Professional.id == sent_draft.professional_id).first()
    return _serialize_draft(sent_draft, prof)


@router.post("/drafts/{draft_id}/schedule")
def schedule_draft(
    draft_id: uuid.UUID,
    payload: ScheduleDraftRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    draft = db.query(OutreachDraft).filter(OutreachDraft.id == draft_id).first()
    if not draft:
        raise NotFoundError("Draft")
    if draft.user_id != user.id:
        raise ForbiddenError()
    if not draft.is_approved:
        raise BadRequestError("Draft must be approved before scheduling")
    if draft.status == "sent":
        raise ConflictError("Draft already sent")

    account = db.query(EmailAccount).filter(EmailAccount.user_id == user.id, EmailAccount.status == "connected").first()
    if not account:
        raise BadRequestError("Connect a Gmail or Outlook account before scheduling sends")

    sched = payload.scheduled_at
    if sched.tzinfo is None:
        sched = sched.replace(tzinfo=timezone.utc)

    draft.scheduled_at = sched
    draft.user_timezone = payload.user_timezone or user.timezone
    draft.status = "scheduled"
    if payload.email_account_id:
        draft.email_account_id = payload.email_account_id
    if payload.recipient_email:
        draft.recipient_email = str(payload.recipient_email)

    db.add(
        EmailEvent(
            user_id=user.id,
            draft_id=draft.id,
            professional_id=draft.professional_id,
            provider=account.provider,
            event_type="scheduled",
            source="system",
            metadata_json={"scheduled_at": sched.isoformat(), "timezone": draft.user_timezone},
        )
    )
    _ensure_crm_contact(db, user.id, draft.professional_id, "Scheduled")
    db.commit()
    db.refresh(draft)

    # Enqueue Celery task when broker is configured
    if settings.celery_configured:
        try:
            from app.workers.tasks import send_scheduled_email_task
            send_scheduled_email_task.apply_async(args=[str(draft.id)], eta=sched)
        except Exception:
            pass

    prof = db.query(Professional).filter(Professional.id == draft.professional_id).first()
    return _serialize_draft(draft, prof)


@router.delete("/scheduled/{draft_id}")
def cancel_scheduled_draft(
    draft_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    draft = db.query(OutreachDraft).filter(OutreachDraft.id == draft_id).first()
    if not draft:
        raise NotFoundError("Draft")
    if draft.user_id != user.id:
        raise ForbiddenError()
    if draft.status == "sent":
        raise ConflictError("Cannot cancel an email that was already sent")

    draft.status = "cancelled"
    draft.scheduled_at = None
    db.add(
        EmailEvent(
            user_id=user.id,
            draft_id=draft.id,
            professional_id=draft.professional_id,
            event_type="cancelled",
            source="system",
        )
    )
    db.commit()
    return {"cancelled": True, "id": str(draft.id)}
