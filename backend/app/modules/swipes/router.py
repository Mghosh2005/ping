import hashlib
import uuid
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.audit import create_notification, record_audit_log
from app.core.deps import get_current_user
from app.core.exceptions import ConflictError, NotFoundError
from app.db.session import get_db
from app.models.discovery import Match, SavedProfessional, Swipe
from app.models.professional import Professional
from app.models.user import User
from app.modules.matching.service import compute_match_scores
from app.modules.professionals.router import serialize_professional

router = APIRouter(tags=["swipes-and-saved"])


class SwipeRequest(BaseModel):
    professional_id: uuid.UUID
    action: str = Field(pattern="^(like|pass)$")


class SaveProfessionalRequest(BaseModel):
    professional_id: uuid.UUID
    note: str = Field(default="", max_length=500)


def _deterministic_mutual_like(user_id: uuid.UUID, prof: Professional) -> bool:
    """Determines synthetic mutual interest deterministically without ever sending an email."""
    digest = hashlib.sha256(f"{user_id}:{prof.id}".encode("utf-8")).digest()
    ratio = int.from_bytes(digest[:4], "big") / 0xFFFFFFFF
    return ratio <= float(prof.likes_back_probability or 0.5)


@router.post("/swipes")
def create_swipe(
    payload: SwipeRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    prof = db.query(Professional).filter(Professional.id == payload.professional_id, Professional.is_active == True).first()  # noqa: E712
    if not prof:
        raise NotFoundError("Professional")

    existing = db.query(Swipe).filter(Swipe.user_id == user.id, Swipe.professional_id == prof.id).first()
    if existing:
        raise ConflictError("You have already swiped on this professional")

    swipe = Swipe(user_id=user.id, professional_id=prof.id, action=payload.action)
    db.add(swipe)

    matched = False
    match_record = None
    if payload.action == "like":
        scores = compute_match_scores(db, user, prof, persist=True)
        if _deterministic_mutual_like(user.id, prof):
            matched = True
            match_record = Match(
                user_id=user.id,
                professional_id=prof.id,
                compatibility_score=scores["compatibility_score"],
                relevance_score=scores["relevance_score"],
                shared_reasons=scores["reasons"],
            )
            db.add(match_record)
            create_notification(
                db,
                user_id=user.id,
                kind="match",
                title=f"New match with {prof.full_name}",
                body=f"{prof.role} at {prof.company} ({scores['compatibility_score']}% compatibility)",
                link="/matches",
            )

    record_audit_log(
        db,
        action=f"swipe.{payload.action}",
        resource_type="professional",
        resource_id=str(prof.id),
        user_id=user.id,
        details={"matched": matched},
    )
    db.commit()

    return {
        "swipe_id": str(swipe.id),
        "professional_id": str(prof.id),
        "action": payload.action,
        "matched": matched,
        "match_id": str(match_record.id) if match_record else None,
        "email_sent": False,  # Swiping NEVER sends an email
    }


@router.delete("/swipes/{professional_id}")
def undo_swipe(
    professional_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    swipe = db.query(Swipe).filter(Swipe.user_id == user.id, Swipe.professional_id == professional_id).first()
    if not swipe:
        raise NotFoundError("Swipe")
    db.query(Match).filter(Match.user_id == user.id, Match.professional_id == professional_id).delete()
    db.delete(swipe)
    db.commit()
    return {"undone": True, "professional_id": str(professional_id)}


@router.get("/saved-professionals")
def list_saved_professionals(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = (
        db.query(SavedProfessional, Professional)
        .join(Professional, SavedProfessional.professional_id == Professional.id)
        .filter(SavedProfessional.user_id == user.id)
        .order_by(SavedProfessional.created_at.desc())
        .all()
    )
    results = []
    for saved, prof in rows:
        scores = compute_match_scores(db, user, prof, persist=False)
        data = serialize_professional(prof, scores)
        data["saved_at"] = saved.created_at.isoformat()
        data["note"] = saved.note
        results.append(data)
    return results


@router.post("/saved-professionals")
def save_professional(
    payload: SaveProfessionalRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    prof = db.query(Professional).filter(Professional.id == payload.professional_id, Professional.is_active == True).first()  # noqa: E712
    if not prof:
        raise NotFoundError("Professional")

    existing = db.query(SavedProfessional).filter(
        SavedProfessional.user_id == user.id,
        SavedProfessional.professional_id == prof.id,
    ).first()
    if existing:
        existing.note = payload.note
        db.commit()
        return {"saved": True, "id": str(existing.id), "professional_id": str(prof.id)}

    item = SavedProfessional(user_id=user.id, professional_id=prof.id, note=payload.note)
    db.add(item)
    db.commit()
    db.refresh(item)
    return {"saved": True, "id": str(item.id), "professional_id": str(prof.id)}


@router.delete("/saved-professionals/{professional_id}")
def unsave_professional(
    professional_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    item = db.query(SavedProfessional).filter(
        SavedProfessional.user_id == user.id,
        SavedProfessional.professional_id == professional_id,
    ).first()
    if not item:
        raise NotFoundError("Saved professional")
    db.delete(item)
    db.commit()
    return {"removed": True}
