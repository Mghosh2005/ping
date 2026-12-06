import csv
import io
from typing import Any, Dict, List, Optional
import uuid

from fastapi import APIRouter, Depends, File, Query, UploadFile
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.audit import record_audit_log
from app.core.config import settings
from app.core.deps import ADMIN_ROLES, get_current_user, require_admin
from app.core.exceptions import BadRequestError, NotFoundError
from app.db.session import get_db
from app.models.professional import (
    Professional,
    ProfessionalEmbedding,
    ProfessionalInterest,
    ProfessionalSkill,
    ProfessionalSource,
)
from app.models.system import AIUsageLog, AbuseReport, AuditLog, BackgroundJob, RemovalRequest
from app.models.user import User
from app.modules.integrations.ai_provider import embedding_provider
from app.modules.professionals.seed import ensure_demo_directory_seeded

router = APIRouter(tags=["admin-and-ethics"])


class UpdateAdminProfessionalRequest(BaseModel):
    verification_status: Optional[str] = Field(default=None, pattern="^(verified|pending|unverified|removed)$")
    is_active: Optional[bool] = None
    role: Optional[str] = None
    company: Optional[str] = None
    location: Optional[str] = None


class CreateRemovalRequest(BaseModel):
    professional_id: uuid.UUID
    requester_email: EmailStr
    reason: str = Field(default="", max_length=2000)


class CreateAbuseReportRequest(BaseModel):
    professional_id: Optional[uuid.UUID] = None
    category: str = Field(min_length=2, max_length=64)
    description: str = Field(min_length=5, max_length=2000)


class ResolveItemRequest(BaseModel):
    status: str


@router.post("/ethics/removal-requests")
def submit_removal_request(payload: CreateRemovalRequest, db: Session = Depends(get_db)):
    prof = db.query(Professional).filter(Professional.id == payload.professional_id).first()
    if not prof:
        raise NotFoundError("Professional")
    req = RemovalRequest(
        professional_id=prof.id,
        requester_email=str(payload.requester_email),
        reason=payload.reason,
        status="pending",
    )
    db.add(req)
    db.commit()
    db.refresh(req)
    return {"id": str(req.id), "status": req.status}


@router.post("/ethics/abuse-reports")
def submit_abuse_report(
    payload: CreateAbuseReportRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    report = AbuseReport(
        reporter_user_id=user.id,
        professional_id=payload.professional_id,
        category=payload.category,
        description=payload.description,
        status="open",
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    return {"id": str(report.id), "status": report.status}


@router.get("/admin/overview")
def admin_overview(
    admin: User = Depends(require_admin(ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    total_profs = db.query(Professional).count()
    verified_profs = db.query(Professional).filter(Professional.verification_status == "verified").count()
    synthetic_profs = db.query(Professional).filter(Professional.is_synthetic == True).count()  # noqa: E712
    total_users = db.query(User).count()
    pending_removals = db.query(RemovalRequest).filter(RemovalRequest.status == "pending").count()
    open_abuse = db.query(AbuseReport).filter(AbuseReport.status == "open").count()
    ai_calls = db.query(AIUsageLog).count()
    ai_tokens = db.query(func.coalesce(func.sum(AIUsageLog.tokens_estimated), 0)).scalar() or 0

    sources = db.query(ProfessionalSource).order_by(ProfessionalSource.created_at.desc()).all()
    jobs = db.query(BackgroundJob).order_by(BackgroundJob.created_at.desc()).limit(20).all()
    recent_audits = db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(25).all()

    return {
        "admin_role": admin.role,
        "directory_stats": {
            "total_professionals": total_profs,
            "verified_professionals": verified_profs,
            "synthetic_demo_professionals": synthetic_profs,
            "total_users": total_users,
        },
        "moderation": {
            "pending_removal_requests": pending_removals,
            "open_abuse_reports": open_abuse,
        },
        "ai_monitoring": {
            "total_invocations": ai_calls,
            "estimated_tokens": int(ai_tokens),
        },
        "health": {
            "database": "connected",
            "database_dialect": "postgresql" if settings.is_postgres else "sqlite",
            "celery_configured": settings.celery_configured,
            "google_oauth_configured": settings.google_configured,
            "microsoft_oauth_configured": settings.microsoft_configured,
        },
        "sources": [
            {
                "id": str(s.id),
                "name": s.name,
                "source_type": s.source_type,
                "permitted_use": s.permitted_use,
                "collection_date": s.collection_date.isoformat(),
            }
            for s in sources
        ],
        "background_jobs": [
            {
                "id": str(j.id),
                "task_name": j.task_name,
                "status": j.status,
                "error_message": j.error_message,
                "created_at": j.created_at.isoformat(),
            }
            for j in jobs
        ],
        "recent_audits": [
            {
                "id": str(a.id),
                "action": a.action,
                "resource_type": a.resource_type,
                "resource_id": a.resource_id,
                "created_at": a.created_at.isoformat(),
            }
            for a in recent_audits
        ],
    }


@router.post("/admin/professionals/import")
async def import_professionals_csv(
    file: UploadFile = File(...),
    source_name: str = Query(default="Authorized CSV Import"),
    is_synthetic: bool = Query(default=False),
    dry_run: bool = Query(default=False),
    admin: User = Depends(require_admin({"SUPER_ADMIN", "DATA_ADMIN"})),
    db: Session = Depends(get_db),
):
    raw = await file.read()
    if not raw:
        raise BadRequestError("Uploaded CSV file is empty")
    text = raw.decode("utf-8-sig", errors="replace")
    reader = csv.DictReader(io.StringIO(text))
    required_cols = {"full_name", "role", "company"}
    if not reader.fieldnames or not required_cols.issubset({c.strip() for c in reader.fieldnames}):
        raise BadRequestError("CSV must contain columns: full_name, role, company")

    source = db.query(ProfessionalSource).filter(ProfessionalSource.name == source_name).first()
    if not source and not dry_run:
        source = ProfessionalSource(
            name=source_name,
            source_type="synthetic_demo" if is_synthetic else "authorized_csv",
            permitted_use="Authorized directory CSV import",
        )
        db.add(source)
        db.flush()

    preview_rows: List[Dict[str, Any]] = []
    errors: List[Dict[str, Any]] = []
    duplicates = 0
    imported = 0

    for row_num, row in enumerate(reader, start=2):
        full_name = (row.get("full_name") or "").strip()
        role = (row.get("role") or "").strip()
        company = (row.get("company") or "").strip()
        email = (row.get("authorized_email") or "").strip().lower() or None

        if not full_name or not role or not company:
            errors.append({"row": row_num, "error": "Missing full_name, role, or company"})
            continue

        dup_query = db.query(Professional)
        if email:
            is_dup = dup_query.filter(Professional.authorized_email == email).first() is not None
        else:
            is_dup = dup_query.filter(
                Professional.full_name == full_name,
                Professional.company == company,
            ).first() is not None

        if is_dup:
            duplicates += 1
            continue

        skills = [s.strip() for s in (row.get("skills") or "").split(";") if s.strip()]
        interests = [i.strip() for i in (row.get("interests") or "").split(";") if i.strip()]

        if len(preview_rows) < 15:
            preview_rows.append({
                "full_name": full_name,
                "role": role,
                "company": company,
                "industry": (row.get("industry") or "").strip(),
                "university": (row.get("university") or "").strip(),
                "location": (row.get("location") or "").strip(),
                "skills": skills,
            })

        if not dry_run:
            prof_id = uuid.uuid4()
            prof = Professional(
                id=prof_id,
                source_id=source.id if source else None,
                full_name=full_name,
                role=role,
                company=company,
                industry=(row.get("industry") or "").strip(),
                university=(row.get("university") or "").strip(),
                location=(row.get("location") or "").strip(),
                biography=(row.get("biography") or "").strip(),
                public_profile_url=(row.get("public_profile_url") or "").strip(),
                authorized_email=email,
                source_label=source_name,
                is_synthetic=is_synthetic,
                verification_status=(row.get("verification_status") or "verified").strip(),
            )
            db.add(prof)
            for sk in skills:
                db.add(ProfessionalSkill(professional_id=prof_id, skill_name=sk))
            for intr in interests:
                db.add(ProfessionalInterest(professional_id=prof_id, interest_name=intr))
            emb_vec = embedding_provider.embed_text(f"{full_name} {role} {company} {' '.join(skills)} {' '.join(interests)}")
            db.add(ProfessionalEmbedding(professional_id=prof_id, model_name=embedding_provider.model_name, embedding=emb_vec))
        imported += 1

    if not dry_run:
        record_audit_log(
            db,
            action="admin.csv_import",
            resource_type="professional_source",
            resource_id=source_name,
            user_id=admin.id,
            details={"imported": imported, "duplicates": duplicates, "errors": len(errors)},
        )
        db.commit()

    return {
        "dry_run": dry_run,
        "imported_count": imported,
        "duplicates_skipped": duplicates,
        "error_count": len(errors),
        "errors": errors[:20],
        "preview": preview_rows,
    }


@router.post("/admin/professionals/seed-demo")
def admin_seed_demo_directory(
    target_count: int = Query(default=500, ge=10, le=25000),
    admin: User = Depends(require_admin({"SUPER_ADMIN", "DATA_ADMIN"})),
    db: Session = Depends(get_db),
):
    created = ensure_demo_directory_seeded(db, count=target_count)
    record_audit_log(
        db,
        action="admin.seed_demo",
        resource_type="professional_source",
        resource_id="PING Synthetic Demo Directory",
        user_id=admin.id,
        details={"created": created, "target_count": target_count},
    )
    db.commit()
    return {"created": created, "total_professionals": db.query(Professional).count()}


@router.get("/admin/professionals")
def admin_list_professionals(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    verification_status: Optional[str] = None,
    q: Optional[str] = None,
    admin: User = Depends(require_admin(ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    query = db.query(Professional)
    if verification_status:
        query = query.filter(Professional.verification_status == verification_status)
    if q:
        query = query.filter(Professional.full_name.ilike(f"%{q}%") | Professional.company.ilike(f"%{q}%"))
    total = query.count()
    items = query.order_by(Professional.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [
            {
                "id": str(p.id),
                "full_name": p.full_name,
                "role": p.role,
                "company": p.company,
                "source_label": p.source_label,
                "is_synthetic": p.is_synthetic,
                "verification_status": p.verification_status,
                "is_active": p.is_active,
            }
            for p in items
        ],
    }


@router.patch("/admin/professionals/{professional_id}")
def admin_update_professional(
    professional_id: uuid.UUID,
    payload: UpdateAdminProfessionalRequest,
    admin: User = Depends(require_admin({"SUPER_ADMIN", "DATA_ADMIN"})),
    db: Session = Depends(get_db),
):
    prof = db.query(Professional).filter(Professional.id == professional_id).first()
    if not prof:
        raise NotFoundError("Professional")
    for field in ("verification_status", "is_active", "role", "company", "location"):
        val = getattr(payload, field)
        if val is not None:
            setattr(prof, field, val)
    record_audit_log(db, action="admin.professional_updated", resource_type="professional", resource_id=str(prof.id), user_id=admin.id)
    db.commit()
    return {"id": str(prof.id), "verification_status": prof.verification_status, "is_active": prof.is_active}


@router.delete("/admin/professionals/{professional_id}")
def admin_delete_professional(
    professional_id: uuid.UUID,
    admin: User = Depends(require_admin({"SUPER_ADMIN", "DATA_ADMIN"})),
    db: Session = Depends(get_db),
):
    prof = db.query(Professional).filter(Professional.id == professional_id).first()
    if not prof:
        raise NotFoundError("Professional")
    db.delete(prof)
    record_audit_log(db, action="admin.professional_deleted", resource_type="professional", resource_id=str(professional_id), user_id=admin.id)
    db.commit()
    return {"deleted": True}


@router.get("/admin/moderation")
def admin_moderation_queue(
    admin: User = Depends(require_admin({"SUPER_ADMIN", "SUPPORT_ADMIN"})),
    db: Session = Depends(get_db),
):
    removals = db.query(RemovalRequest).order_by(RemovalRequest.created_at.desc()).all()
    reports = db.query(AbuseReport).order_by(AbuseReport.created_at.desc()).all()
    return {
        "removal_requests": [
            {
                "id": str(r.id),
                "professional_id": str(r.professional_id),
                "requester_email": r.requester_email,
                "reason": r.reason,
                "status": r.status,
                "created_at": r.created_at.isoformat(),
            }
            for r in removals
        ],
        "abuse_reports": [
            {
                "id": str(a.id),
                "professional_id": str(a.professional_id) if a.professional_id else None,
                "category": a.category,
                "description": a.description,
                "status": a.status,
                "created_at": a.created_at.isoformat(),
            }
            for a in reports
        ],
    }


@router.patch("/admin/removal-requests/{req_id}")
def resolve_removal_request(
    req_id: uuid.UUID,
    payload: ResolveItemRequest,
    admin: User = Depends(require_admin({"SUPER_ADMIN", "SUPPORT_ADMIN"})),
    db: Session = Depends(get_db),
):
    req = db.query(RemovalRequest).filter(RemovalRequest.id == req_id).first()
    if not req:
        raise NotFoundError("Removal request")
    req.status = payload.status
    req.reviewed_by = admin.id
    if payload.status == "approved":
        prof = db.query(Professional).filter(Professional.id == req.professional_id).first()
        if prof:
            prof.verification_status = "removed"
            prof.is_active = False
    record_audit_log(db, action="admin.removal_resolved", resource_type="removal_request", resource_id=str(req.id), user_id=admin.id)
    db.commit()
    return {"id": str(req.id), "status": req.status}


@router.patch("/admin/abuse-reports/{report_id}")
def resolve_abuse_report(
    report_id: uuid.UUID,
    payload: ResolveItemRequest,
    admin: User = Depends(require_admin({"SUPER_ADMIN", "SUPPORT_ADMIN"})),
    db: Session = Depends(get_db),
):
    report = db.query(AbuseReport).filter(AbuseReport.id == report_id).first()
    if not report:
        raise NotFoundError("Abuse report")
    report.status = payload.status
    record_audit_log(db, action="admin.abuse_resolved", resource_type="abuse_report", resource_id=str(report.id), user_id=admin.id)
    db.commit()
    return {"id": str(report.id), "status": report.status}
