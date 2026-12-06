from datetime import datetime, timezone
import uuid

from app.db.session import SessionLocal
from app.models.crm import FollowupTask, OutreachContact
from app.models.outreach import EmailAccount, OutreachDraft
from app.models.system import BackgroundJob
from app.models.user import Resume, User
from app.modules.outreach.router import execute_draft_send
from app.modules.profiles.service import refresh_user_embedding
from app.modules.resumes.service import extract_pdf_text, parse_resume_with_ai
from app.workers.celery_app import celery_app


def _record_job(db, task_name: str, task_id: str, status: str, payload: dict, error: str = None):
    job = BackgroundJob(
        task_name=task_name,
        celery_task_id=task_id,
        status=status,
        payload=payload,
        error_message=error,
        completed_at=datetime.now(timezone.utc) if status in ("completed", "failed") else None,
    )
    db.add(job)
    db.commit()


@celery_app.task(bind=True, max_retries=3, default_retry_delay=60)
def send_scheduled_email_task(self, draft_id_str: str):
    """Sends a scheduled draft only after verifying approval, schedule, cancellation, and connected account."""
    db = SessionLocal()
    try:
        draft_id = uuid.UUID(draft_id_str)
        draft = db.query(OutreachDraft).filter(OutreachDraft.id == draft_id).first()
        if not draft:
            return {"skipped": "draft_not_found"}
        if draft.status != "scheduled" or not draft.is_approved:
            return {"skipped": f"invalid_state:{draft.status}:approved={draft.is_approved}"}
        if draft.provider_message_id:
            return {"skipped": "already_sent"}

        acct = db.query(EmailAccount).filter(
            EmailAccount.user_id == draft.user_id,
            EmailAccount.status == "connected",
        ).first()
        if not acct:
            draft.status = "failed"
            draft.last_error = "Connected email account no longer available"
            db.commit()
            return {"failed": "no_connected_account"}

        user = db.query(User).filter(User.id == draft.user_id).first()
        if not user:
            return {"skipped": "user_not_found"}

        execute_draft_send(db, draft, user)
        _record_job(db, "send_scheduled_email_task", str(self.request.id), "completed", {"draft_id": draft_id_str})
        return {"sent": True, "draft_id": draft_id_str}
    except Exception as exc:
        _record_job(db, "send_scheduled_email_task", str(self.request.id), "failed", {"draft_id": draft_id_str}, str(exc))
        raise
    finally:
        db.close()


@celery_app.task(bind=True)
def process_resume_task(self, resume_id_str: str):
    db = SessionLocal()
    try:
        resume = db.query(Resume).filter(Resume.id == uuid.UUID(resume_id_str)).first()
        if not resume:
            return {"skipped": "not_found"}
        text = extract_pdf_text(resume.storage_path)
        parsed = parse_resume_with_ai(text, db=db, user_id=resume.user_id)
        resume.extracted_text = text
        resume.parsed_data = parsed
        resume.parse_status = "parsed"
        _record_job(db, "process_resume_task", str(self.request.id), "completed", {"resume_id": resume_id_str})
        return {"parsed": True}
    except Exception as exc:
        _record_job(db, "process_resume_task", str(self.request.id), "failed", {"resume_id": resume_id_str}, str(exc))
        raise
    finally:
        db.close()


@celery_app.task(bind=True)
def generate_user_embedding_task(self, user_id_str: str):
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.id == uuid.UUID(user_id_str)).first()
        if user:
            refresh_user_embedding(db, user)
            db.commit()
        _record_job(db, "generate_user_embedding_task", str(self.request.id), "completed", {"user_id": user_id_str})
        return {"ok": True}
    finally:
        db.close()


@celery_app.task(bind=True)
def scan_due_followups_task(self):
    db = SessionLocal()
    try:
        now = datetime.now(timezone.utc)
        due = db.query(FollowupTask).filter(FollowupTask.status == "pending", FollowupTask.due_at <= now).all()
        stopped = 0
        for task in due:
            contact = db.query(OutreachContact).filter(OutreachContact.id == task.contact_id).first()
            if not contact or contact.reply_recorded or contact.stage == "Archived":
                task.status = "stopped"
                task.stop_reason = "auto_stopped"
                stopped += 1
        db.commit()
        _record_job(db, "scan_due_followups_task", str(self.request.id), "completed", {"due": len(due), "stopped": stopped})
        return {"due": len(due), "stopped": stopped}
    finally:
        db.close()
