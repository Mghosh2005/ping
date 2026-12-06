from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session, joinedload

from app.core.deps import get_current_user
from app.db.session import get_db
from app.models.discovery import SavedProfessional, Swipe
from app.models.professional import Professional
from app.models.user import User
from app.modules.matching.service import compute_match_scores
from app.modules.professionals.router import serialize_professional

router = APIRouter(prefix="/discovery", tags=["discovery"])


@router.get("/feed")
def get_discovery_feed(
    limit: int = Query(default=20, ge=1, le=50),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    swiped_ids = {row[0] for row in db.query(Swipe.professional_id).filter(Swipe.user_id == user.id).all()}
    saved_ids = {row[0] for row in db.query(SavedProfessional.professional_id).filter(SavedProfessional.user_id == user.id).all()}

    query = (
        db.query(Professional)
        .options(
            joinedload(Professional.skills),
            joinedload(Professional.interests),
            joinedload(Professional.embedding_row),
        )
        .filter(Professional.is_active == True, Professional.verification_status != "removed")  # noqa: E712
    )
    if swiped_ids:
        query = query.filter(~Professional.id.in_(swiped_ids))

    candidates = query.limit(150).all()
    scored = []
    for prof in candidates:
        m = compute_match_scores(db, user, prof, persist=False)
        card = serialize_professional(prof, m)
        card["is_saved"] = prof.id in saved_ids
        card["why_recommended"] = (
            m["reasons"][0]
            if m["reasons"]
            else f"{prof.role} in {prof.industry} at {prof.company}"
        )
        scored.append((card, (m["compatibility_score"] * 0.6 + m["relevance_score"] * 0.4)))

    scored.sort(key=lambda pair: pair[1], reverse=True)
    return {
        "cards": [c for c, _ in scored[:limit]],
        "remaining_estimate": max(0, len(candidates) - limit),
    }
