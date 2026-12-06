import math
import re
from typing import Any, Dict, List, Optional
import uuid

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import or_
from sqlalchemy.orm import Session, joinedload

from app.core.config import settings
from app.core.deps import get_current_user
from app.core.exceptions import NotFoundError
from app.db.session import get_db
from app.models.professional import Professional, ProfessionalEmbedding, ProfessionalInterest, ProfessionalSkill
from app.models.system import SavedSearch
from app.models.user import User
from app.modules.integrations.ai_provider import llm_provider
from app.modules.matching.service import compute_match_scores

router = APIRouter(prefix="/professionals", tags=["professionals"])


class StructuredSearchFilters(BaseModel):
    q: Optional[str] = None
    name: Optional[str] = None
    company: Optional[str] = None
    university: Optional[str] = None
    role: Optional[str] = None
    industry: Optional[str] = None
    location: Optional[str] = None
    skills: List[str] = Field(default_factory=list)
    interests: List[str] = Field(default_factory=list)
    min_experience: Optional[int] = Field(default=None, ge=0, le=60)
    max_experience: Optional[int] = Field(default=None, ge=0, le=60)


class NaturalSearchRequest(BaseModel):
    query: str = Field(min_length=2, max_length=500)


class SaveSearchRequest(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    query_text: str = ""
    filters: Dict[str, Any] = Field(default_factory=dict)


def serialize_professional(prof: Professional, match_info: Optional[Dict[str, Any]] = None) -> dict:
    return {
        "id": str(prof.id),
        "full_name": prof.full_name,
        "photo_url": prof.photo_url,
        "role": prof.role,
        "company": prof.company,
        "industry": prof.industry,
        "university": prof.university,
        "degree": prof.degree,
        "graduation_year": prof.graduation_year,
        "location": prof.location,
        "hometown": prof.hometown,
        "experience_years": prof.experience_years,
        "experience_summary": prof.experience_summary,
        "extracurriculars": prof.extracurriculars or [],
        "biography": prof.biography,
        "public_profile_url": prof.public_profile_url,
        "authorized_email": prof.authorized_email,
        "source_label": prof.source_label,
        "is_synthetic": prof.is_synthetic,
        "verification_status": prof.verification_status,
        "skills": [s.skill_name for s in prof.skills],
        "interests": [i.interest_name for i in prof.interests],
        "relevance_score": match_info["relevance_score"] if match_info else None,
        "compatibility_score": match_info["compatibility_score"] if match_info else None,
        "reasons": match_info["reasons"] if match_info else [],
        "factor_breakdown": match_info["factor_breakdown"] if match_info else None,
    }


def _apply_filters(query, filters: StructuredSearchFilters):
    query = query.filter(Professional.is_active == True, Professional.verification_status != "removed")  # noqa: E712
    if filters.q:
        like = f"%{filters.q.strip()}%"
        query = query.filter(
            or_(
                Professional.full_name.ilike(like),
                Professional.role.ilike(like),
                Professional.company.ilike(like),
                Professional.industry.ilike(like),
                Professional.university.ilike(like),
                Professional.location.ilike(like),
                Professional.biography.ilike(like),
            )
        )
    if filters.name:
        query = query.filter(Professional.full_name.ilike(f"%{filters.name.strip()}%"))
    if filters.company:
        query = query.filter(Professional.company.ilike(f"%{filters.company.strip()}%"))
    if filters.university:
        query = query.filter(Professional.university.ilike(f"%{filters.university.strip()}%"))
    if filters.role:
        query = query.filter(Professional.role.ilike(f"%{filters.role.strip()}%"))
    if filters.industry:
        query = query.filter(Professional.industry.ilike(f"%{filters.industry.strip()}%"))
    if filters.location:
        query = query.filter(Professional.location.ilike(f"%{filters.location.strip()}%"))
    if filters.min_experience is not None:
        query = query.filter(Professional.experience_years >= filters.min_experience)
    if filters.max_experience is not None:
        query = query.filter(Professional.experience_years <= filters.max_experience)
    for sk in filters.skills:
        if sk.strip():
            query = query.filter(Professional.skills.any(ProfessionalSkill.skill_name.ilike(f"%{sk.strip()}%")))
    for intr in filters.interests:
        if intr.strip():
            query = query.filter(Professional.interests.any(ProfessionalInterest.interest_name.ilike(f"%{intr.strip()}%")))
    return query


@router.get("/search")
def search_professionals(
    q: Optional[str] = None,
    name: Optional[str] = None,
    company: Optional[str] = None,
    university: Optional[str] = None,
    role: Optional[str] = None,
    industry: Optional[str] = None,
    location: Optional[str] = None,
    skill: Optional[str] = None,
    interest: Optional[str] = None,
    min_experience: Optional[int] = Query(default=None, ge=0, le=60),
    max_experience: Optional[int] = Query(default=None, ge=0, le=60),
    min_compatibility: Optional[float] = Query(default=None, ge=0, le=100),
    min_relevance: Optional[float] = Query(default=None, ge=0, le=100),
    sort_by: str = Query(default="compatibility", pattern="^(compatibility|relevance|experience|name)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    filters = StructuredSearchFilters(
        q=q,
        name=name,
        company=company,
        university=university,
        role=role,
        industry=industry,
        location=location,
        skills=[s.strip() for s in skill.split(",")] if skill else [],
        interests=[i.strip() for i in interest.split(",")] if interest else [],
        min_experience=min_experience,
        max_experience=max_experience,
    )

    base_query = db.query(Professional).options(
        joinedload(Professional.skills),
        joinedload(Professional.interests),
        joinedload(Professional.embedding_row),
    )
    filtered = _apply_filters(base_query, filters)

    if sort_by in ("experience", "name") and min_compatibility is None and min_relevance is None:
        total = filtered.count()
        order_col = Professional.experience_years.desc() if sort_by == "experience" else Professional.full_name.asc()
        rows = filtered.order_by(order_col).offset((page - 1) * page_size).limit(page_size).all()
        items = [serialize_professional(p, compute_match_scores(db, user, p, persist=False)) for p in rows]
    else:
        # When on PostgreSQL + pgvector with user embedding, pre-order candidate window by vector cosine distance
        candidate_q = filtered
        if settings.is_postgres and user.profile and user.profile.embedding:
            candidate_q = candidate_q.outerjoin(
                ProfessionalEmbedding, ProfessionalEmbedding.professional_id == Professional.id
            ).order_by(ProfessionalEmbedding.embedding.cosine_distance(user.profile.embedding))
        candidates = candidate_q.limit(400).all()
        scored = []
        for p in candidates:
            m = compute_match_scores(db, user, p, persist=False)
            if min_compatibility is not None and m["compatibility_score"] < min_compatibility:
                continue
            if min_relevance is not None and m["relevance_score"] < min_relevance:
                continue
            scored.append((p, m))
        key_fn = (
            (lambda pair: pair[1]["relevance_score"])
            if sort_by == "relevance"
            else (lambda pair: pair[1]["compatibility_score"])
        )
        scored.sort(key=key_fn, reverse=True)
        total = len(scored)
        window = scored[(page - 1) * page_size : page * page_size]
        items = [serialize_professional(p, m) for p, m in window]

    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": max(1, math.ceil(total / page_size)),
    }


@router.post("/natural-search")
def natural_language_search(
    payload: NaturalSearchRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Converts natural language into validated Pydantic StructuredSearchFilters (never SQL)."""
    system_prompt = (
        "Extract structured professional search filters as JSON ONLY. "
        "Allowed keys: q, name, company, university, role, industry, location, "
        "skills (array of strings), interests (array of strings), min_experience (int or null), max_experience (int or null). "
        "Never output SQL."
    )
    llm_parsed = llm_provider.chat_json(
        system_prompt=system_prompt,
        user_prompt=f"Query: {payload.query}",
        operation="nl_search",
        db=db,
        user_id=user.id,
    )
    if llm_parsed and isinstance(llm_parsed, dict):
        filters = StructuredSearchFilters(**{k: v for k, v in llm_parsed.items() if k in StructuredSearchFilters.model_fields})
    else:
        filters = _deterministic_nl_parse(payload.query)
        llm_provider.log_local_ai_op(db, "nl_search", user.id, len(payload.query), 5)

    db.commit()

    base_query = db.query(Professional).options(
        joinedload(Professional.skills),
        joinedload(Professional.interests),
        joinedload(Professional.embedding_row),
    )
    candidates = _apply_filters(base_query, filters).limit(200).all()
    scored = [(p, compute_match_scores(db, user, p, persist=False)) for p in candidates]
    scored.sort(key=lambda pair: (pair[1]["compatibility_score"] + pair[1]["relevance_score"]) / 2, reverse=True)

    return {
        "parsed_filters": filters.model_dump(),
        "items": [serialize_professional(p, m) for p, m in scored[:30]],
        "total": len(scored),
    }


def _deterministic_nl_parse(query: str) -> StructuredSearchFilters:
    text = query.strip()
    lower = text.lower()
    companies = ["stripe", "anthropic", "linear", "notion", "databricks", "figma", "vercel", "openai", "ramp", "scale ai", "plaid", "retool", "brex", "supabase", "modal"]
    universities = ["stanford", "berkeley", "mit", "carnegie mellon", "waterloo", "georgia tech", "michigan", "harvard", "columbia", "iit", "washington", "ut austin"]
    locations = ["san francisco", "new york", "seattle", "austin", "boston", "toronto", "london", "bengaluru"]
    roles = ["engineer", "product manager", "data scientist", "research", "architect", "designer", "manager", "founder", "associate"]
    industries = ["fintech", "artificial intelligence", "developer tools", "cloud", "saas", "design"]
    skills = ["python", "typescript", "react", "fastapi", "postgresql", "machine learning", "llms", "pytorch", "rust", "go", "docker"]

    company = next((c.title() for c in companies if c in lower), None)
    university = next((u.title() for u in universities if u in lower), None)
    location = next((loc.title() for loc in locations if loc in lower), None)
    role = next((r.title() for r in roles if r in lower), None)
    industry = next((ind.title() for ind in industries if ind in lower), None)
    found_skills = [s.title() if s not in ("llms", "fastapi", "postgresql") else s for s in skills if s in lower]

    exp_match = re.search(r"(\d+)\+?\s*(?:years|yrs)", lower)
    min_exp = int(exp_match.group(1)) if exp_match else None

    q_fallback = None
    if not any([company, university, location, role, industry, found_skills]):
        q_fallback = text

    return StructuredSearchFilters(
        q=q_fallback,
        company=company,
        university=university,
        location=location,
        role=role,
        industry=industry,
        skills=found_skills,
        min_experience=min_exp,
    )


@router.get("/saved-searches")
def list_saved_searches(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    items = db.query(SavedSearch).filter(SavedSearch.user_id == user.id).order_by(SavedSearch.created_at.desc()).all()
    return [
        {"id": str(s.id), "name": s.name, "query_text": s.query_text, "filters": s.filters, "created_at": s.created_at.isoformat()}
        for s in items
    ]


@router.post("/saved-searches")
def create_saved_search(payload: SaveSearchRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    item = SavedSearch(user_id=user.id, name=payload.name, query_text=payload.query_text, filters=payload.filters)
    db.add(item)
    db.commit()
    db.refresh(item)
    return {"id": str(item.id), "name": item.name, "query_text": item.query_text, "filters": item.filters, "created_at": item.created_at.isoformat()}


@router.delete("/saved-searches/{search_id}")
def delete_saved_search(search_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    item = db.query(SavedSearch).filter(SavedSearch.id == search_id, SavedSearch.user_id == user.id).first()
    if not item:
        raise NotFoundError("Saved search")
    db.delete(item)
    db.commit()
    return {"deleted": True}


@router.get("/{professional_id}")
def get_professional(professional_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    prof = (
        db.query(Professional)
        .options(joinedload(Professional.skills), joinedload(Professional.interests), joinedload(Professional.embedding_row))
        .filter(Professional.id == professional_id, Professional.is_active == True)  # noqa: E712
        .first()
    )
    if not prof:
        raise NotFoundError("Professional")
    match_info = compute_match_scores(db, user, prof, persist=True)
    db.commit()
    return serialize_professional(prof, match_info)
