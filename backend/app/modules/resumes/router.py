import os
from typing import Any, Dict, List, Optional
import uuid

from fastapi import APIRouter, Depends, File, Query, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.audit import record_audit_log
from app.core.config import settings
from app.core.deps import get_current_user
from app.core.exceptions import BadRequestError, ForbiddenError, NotFoundError
from app.core.security import generate_signed_file_token, verify_signed_file_token
from app.db.session import get_db
from app.models.user import Resume, User, UserProfile
from app.modules.profiles.service import refresh_user_embedding, sync_user_interests, sync_user_skills
from app.modules.resumes.service import extract_pdf_text, parse_resume_with_ai

router = APIRouter(prefix="/resumes", tags=["resumes"])


class ConfirmResumeRequest(BaseModel):
    education: Optional[List[Dict[str, Any]]] = None
    skills: Optional[List[str]] = None
    experience: Optional[List[Dict[str, Any]]] = None
    internships: Optional[List[Dict[str, Any]]] = None
    projects: Optional[List[Dict[str, Any]]] = None
    certifications: Optional[List[str]] = None
    achievements: Optional[List[str]] = None
    interests: Optional[List[str]] = None
    apply_to_profile: bool = True


def _serialize_resume(r: Resume) -> dict:
    signed_token = generate_signed_file_token(str(r.id), str(r.user_id), ttl_seconds=600)
    return {
        "id": str(r.id),
        "original_filename": r.original_filename,
        "file_size_bytes": r.file_size_bytes,
        "parse_status": r.parse_status,
        "parse_error": r.parse_error,
        "is_confirmed": r.is_confirmed,
        "parsed_data": r.parsed_data or {},
        "extracted_text_preview": (r.extracted_text or "")[:1200],
        "signed_download_url": f"{settings.API_V1_PREFIX}/resumes/{r.id}/download?token={signed_token}",
        "created_at": r.created_at.isoformat(),
        "updated_at": r.updated_at.isoformat(),
    }


@router.get("")
def list_resumes(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    items = db.query(Resume).filter(Resume.user_id == user.id).order_by(Resume.created_at.desc()).all()
    return [_serialize_resume(r) for r in items]


@router.post("/upload")
async def upload_resume(
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    filename = file.filename or "resume.pdf"
    if not filename.lower().endswith(".pdf"):
        raise BadRequestError("Only PDF resumes are accepted (.pdf)")

    raw = await file.read()
    if len(raw) == 0:
        raise BadRequestError("Uploaded PDF file is empty")
    if len(raw) > settings.MAX_RESUME_SIZE_BYTES:
        raise BadRequestError("Resume exceeds maximum allowed size of 5 MB")
    if not raw.startswith(b"%PDF"):
        raise BadRequestError("Invalid PDF signature")

    user_dir = os.path.join(settings.UPLOAD_DIR, str(user.id))
    os.makedirs(user_dir, exist_ok=True)
    resume_id = uuid.uuid4()
    storage_path = os.path.abspath(os.path.join(user_dir, f"{resume_id}.pdf"))
    with open(storage_path, "wb") as fh:
        fh.write(raw)

    resume = Resume(
        id=resume_id,
        user_id=user.id,
        original_filename=os.path.basename(filename)[:255],
        storage_path=storage_path,
        content_type="application/pdf",
        file_size_bytes=len(raw),
        parse_status="pending",
    )
    db.add(resume)
    db.flush()

    try:
        extracted = extract_pdf_text(storage_path)
        parsed = parse_resume_with_ai(extracted, db=db, user_id=user.id)
        resume.extracted_text = extracted
        resume.parsed_data = parsed
        resume.parse_status = "parsed"
    except Exception as exc:
        resume.parse_status = "failed"
        resume.parse_error = str(exc)

    record_audit_log(db, action="resume.uploaded", resource_type="resume", resource_id=str(resume.id), user_id=user.id)
    db.commit()
    db.refresh(resume)
    return _serialize_resume(resume)


@router.get("/{resume_id}")
def get_resume(resume_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    resume = db.query(Resume).filter(Resume.id == resume_id).first()
    if not resume:
        raise NotFoundError("Resume")
    if resume.user_id != user.id:
        raise ForbiddenError()
    return _serialize_resume(resume)


@router.get("/{resume_id}/download")
def download_resume(resume_id: uuid.UUID, token: str = Query(...), db: Session = Depends(get_db)):
    try:
        claims = verify_signed_file_token(token)
        if claims["resume_id"] != str(resume_id):
            raise ValueError("Mismatch")
    except ValueError as exc:
        raise ForbiddenError("Invalid or expired download token") from exc

    resume = db.query(Resume).filter(Resume.id == resume_id).first()
    if not resume or not os.path.exists(resume.storage_path):
        raise NotFoundError("Resume file")
    return FileResponse(resume.storage_path, media_type="application/pdf", filename=resume.original_filename)


@router.post("/{resume_id}/reprocess")
def reprocess_resume(resume_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    resume = db.query(Resume).filter(Resume.id == resume_id).first()
    if not resume:
        raise NotFoundError("Resume")
    if resume.user_id != user.id:
        raise ForbiddenError()
    if not os.path.exists(resume.storage_path):
        raise NotFoundError("Stored resume file")

    try:
        extracted = extract_pdf_text(resume.storage_path)
        parsed = parse_resume_with_ai(extracted, db=db, user_id=user.id)
        resume.extracted_text = extracted
        resume.parsed_data = parsed
        resume.parse_status = "parsed"
        resume.parse_error = None
    except Exception as exc:
        resume.parse_status = "failed"
        resume.parse_error = str(exc)

    db.commit()
    db.refresh(resume)
    return _serialize_resume(resume)


@router.post("/{resume_id}/confirm")
def confirm_resume_data(
    resume_id: uuid.UUID,
    payload: ConfirmResumeRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    resume = db.query(Resume).filter(Resume.id == resume_id).first()
    if not resume:
        raise NotFoundError("Resume")
    if resume.user_id != user.id:
        raise ForbiddenError()

    merged = dict(resume.parsed_data or {})
    for key in ("education", "skills", "experience", "internships", "projects", "certifications", "achievements", "interests"):
        val = getattr(payload, key)
        if val is not None:
            merged[key] = val

    resume.parsed_data = merged
    resume.is_confirmed = True

    if payload.apply_to_profile:
        profile = user.profile or UserProfile(user_id=user.id)
        if not user.profile:
            db.add(profile)
        if merged.get("education"):
            profile.education_history = merged["education"]
            first_edu = merged["education"][0]
            if isinstance(first_edu, dict) and first_edu.get("institution") and not profile.university:
                profile.university = str(first_edu["institution"])[:200]
        if merged.get("experience"):
            profile.experience_history = merged["experience"]
        if merged.get("internships"):
            profile.internships = merged["internships"]
        if merged.get("projects"):
            profile.projects = merged["projects"]
        if merged.get("certifications"):
            profile.certifications = merged["certifications"]
        if merged.get("achievements"):
            profile.achievements = merged["achievements"]
        if merged.get("skills"):
            existing_skills = [s.skill_name for s in user.skills]
            sync_user_skills(db, user, existing_skills + merged["skills"], source="resume")
        if merged.get("interests"):
            existing_interests = [i.interest_name for i in user.interests]
            sync_user_interests(db, user, existing_interests + merged["interests"], source="resume")
        db.flush()
        db.refresh(user)
        refresh_user_embedding(db, user)

    record_audit_log(db, action="resume.confirmed", resource_type="resume", resource_id=str(resume.id), user_id=user.id)
    db.commit()
    db.refresh(resume)
    return _serialize_resume(resume)


@router.delete("/{resume_id}")
def delete_resume(resume_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    resume = db.query(Resume).filter(Resume.id == resume_id).first()
    if not resume:
        raise NotFoundError("Resume")
    if resume.user_id != user.id:
        raise ForbiddenError()

    if resume.storage_path and os.path.exists(resume.storage_path):
        try:
            os.remove(resume.storage_path)
        except OSError:
            pass
    db.delete(resume)
    record_audit_log(db, action="resume.deleted", resource_type="resume", resource_id=str(resume_id), user_id=user.id)
    db.commit()
    return {"deleted": True}
