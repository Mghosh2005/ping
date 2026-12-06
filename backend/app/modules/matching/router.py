import uuid
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.core.exceptions import NotFoundError
from app.db.session import get_db
from app.models.professional import Professional
from app.models.user import User
from app.modules.matching.service import compute_match_scores

router = APIRouter(prefix="/matching", tags=["matching"])


@router.get("/{professional_id}")
def get_matching_explanation(
    professional_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    prof = db.query(Professional).filter(Professional.id == professional_id, Professional.is_active == True).first()  # noqa: E712
    if not prof:
        raise NotFoundError("Professional")
    result = compute_match_scores(db, user, prof, persist=True)
    db.commit()
    return result
