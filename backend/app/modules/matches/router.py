import uuid
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session, joinedload

from app.core.deps import get_current_user
from app.core.exceptions import NotFoundError
from app.db.session import get_db
from app.models.discovery import Match
from app.models.professional import Professional
from app.models.user import User
from app.modules.matching.service import compute_match_scores
from app.modules.professionals.router import serialize_professional

router = APIRouter(prefix="/matches", tags=["matches"])


@router.get("")
def list_matches(
    include_archived: bool = Query(default=False),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = (
        db.query(Match, Professional)
        .join(Professional, Match.professional_id == Professional.id)
        .options(joinedload(Professional.skills), joinedload(Professional.interests))
        .filter(Match.user_id == user.id)
    )
    if not include_archived:
        q = q.filter(Match.is_archived == False)  # noqa: E712
    rows = q.order_by(Match.matched_at.desc()).all()

    results = []
    for m, prof in rows:
        scores = compute_match_scores(db, user, prof, persist=False)
        results.append({
            "match_id": str(m.id),
            "matched_at": m.matched_at.isoformat(),
            "is_archived": m.is_archived,
            "compatibility_score": m.compatibility_score or scores["compatibility_score"],
            "relevance_score": m.relevance_score or scores["relevance_score"],
            "shared_reasons": m.shared_reasons or scores["reasons"],
            "professional": serialize_professional(prof, scores),
        })
    return results


@router.post("/{match_id}/archive")
def archive_match(
    match_id: uuid.UUID,
    archived: bool = True,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    m = db.query(Match).filter(Match.id == match_id, Match.user_id == user.id).first()
    if not m:
        raise NotFoundError("Match")
    m.is_archived = archived
    db.commit()
    return {"match_id": str(m.id), "is_archived": m.is_archived}
