from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
import uuid

from sqlalchemy.orm import Session

from app.models.discovery import MatchScore
from app.models.professional import Professional
from app.models.user import CareerPreference, User
from app.modules.integrations.ai_provider import embedding_provider

DEFAULT_WEIGHTS = {
    "career_goals": 0.30,
    "skills_interests": 0.20,
    "education": 0.15,
    "experience_industry": 0.15,
    "location_hometown": 0.10,
    "extracurriculars": 0.10,
}


def _norm_set(values: Optional[List[str]]) -> set[str]:
    if not values:
        return set()
    return {str(v).strip().lower() for v in values if str(v).strip()}


def _token_overlap(a: str, b: str) -> float:
    ta = {t for t in a.lower().replace("/", " ").replace("-", " ").split() if len(t) > 2}
    tb = {t for t in b.lower().replace("/", " ").replace("-", " ").split() if len(t) > 2}
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / max(1, len(ta | tb))


def compute_match_scores(db: Session, user: User, prof: Professional, persist: bool = True) -> Dict[str, Any]:
    profile = user.profile
    prefs: Optional[CareerPreference] = user.career_preferences
    weights = dict(DEFAULT_WEIGHTS)
    if prefs and isinstance(prefs.matching_weights, dict) and prefs.matching_weights:
        weights.update({k: float(v) for k, v in prefs.matching_weights.items() if k in DEFAULT_WEIGHTS})
    w_sum = sum(weights.values()) or 1.0
    weights = {k: v / w_sum for k, v in weights.items()}

    user_skills = _norm_set([s.skill_name for s in user.skills])
    prof_skills = _norm_set([s.skill_name for s in prof.skills])
    shared_skills = sorted(user_skills & prof_skills)

    user_interests = _norm_set([i.interest_name for i in user.interests])
    prof_interests = _norm_set([i.interest_name for i in prof.interests])
    shared_interests = sorted(user_interests & prof_interests)

    # 1. Semantic similarity (via BGE-384 embeddings)
    user_emb = profile.embedding if profile else None
    prof_emb = prof.embedding_row.embedding if prof.embedding_row else None
    semantic_sim = embedding_provider.cosine_similarity(user_emb, prof_emb) if (user_emb and prof_emb) else 0.0

    # 2. Career goals & targets alignment (0..1)
    target_companies = _norm_set(prefs.target_companies if prefs else [])
    target_roles = _norm_set(prefs.target_roles if prefs else [])
    target_industries = _norm_set(prefs.target_industries if prefs else [])
    career_goals_text = (prefs.career_goals if prefs else "") or (profile.career_objectives if profile else "")

    company_hit = 1.0 if prof.company.lower() in target_companies else 0.0
    role_hit = 1.0 if any(r in prof.role.lower() for r in target_roles) else _token_overlap(" ".join(target_roles), prof.role)
    industry_hit = 1.0 if prof.industry.lower() in target_industries else _token_overlap(" ".join(target_industries), prof.industry)
    goals_text_overlap = _token_overlap(career_goals_text, f"{prof.role} {prof.industry} {prof.biography}")
    career_goals_score = min(1.0, max(semantic_sim, 0.35 * company_hit + 0.30 * role_hit + 0.20 * industry_hit + 0.35 * goals_text_overlap))

    # 3. Skills & interests (0..1)
    union_si = len(user_skills | prof_skills) + len(user_interests | prof_interests)
    shared_si = len(shared_skills) + len(shared_interests)
    skills_interests_score = min(1.0, (shared_si / max(1, min(6, union_si))) * 1.15) if union_si else 0.0

    # 4. Education (0..1)
    user_uni = (profile.university if profile else "").strip().lower()
    prof_uni = (prof.university or "").strip().lower()
    same_university = bool(user_uni and prof_uni and (user_uni == prof_uni or user_uni in prof_uni or prof_uni in user_uni))
    same_degree = bool(profile and profile.degree and prof.degree and _token_overlap(profile.degree, prof.degree) > 0.3)
    education_score = 1.0 if same_university else (0.45 if same_degree else 0.0)

    # 5. Experience & industry (0..1)
    exp_score = max(industry_hit, _token_overlap((profile.headline if profile else "") + " " + (profile.designation if profile else ""), f"{prof.role} {prof.experience_summary}"))
    experience_industry_score = min(1.0, exp_score + (0.25 if company_hit else 0.0))

    # 6. Location & hometown (0..1)
    user_loc = (profile.current_location if profile else "").strip().lower()
    user_home = (profile.hometown if profile else "").strip().lower()
    prof_loc = (prof.location or "").strip().lower()
    prof_home = (prof.hometown or "").strip().lower()
    same_location = bool(user_loc and prof_loc and (user_loc.split(",")[0] == prof_loc.split(",")[0]))
    same_hometown = bool(user_home and prof_home and (user_home.split(",")[0] == prof_home.split(",")[0]))
    location_hometown_score = 1.0 if (same_location and same_hometown) else (0.75 if same_location else (0.65 if same_hometown else 0.0))

    # 7. Extracurriculars (0..1)
    user_extra = _norm_set(profile.extracurriculars if profile else [])
    prof_extra = _norm_set(prof.extracurriculars or [])
    shared_extra = sorted(user_extra & prof_extra)
    extracurriculars_score = min(1.0, len(shared_extra) / 2.0) if (user_extra and prof_extra) else 0.0

    # Weighted Compatibility Score (0-100)
    compatibility_raw = (
        weights["career_goals"] * career_goals_score
        + weights["skills_interests"] * skills_interests_score
        + weights["education"] * education_score
        + weights["experience_industry"] * experience_industry_score
        + weights["location_hometown"] * location_hometown_score
        + weights["extracurriculars"] * extracurriculars_score
    )
    compatibility_score = round(min(99.0, max(5.0, compatibility_raw * 100.0)), 1)

    # Professional Relevance Score (0-100) - career/role/company/semantic alignment
    relevance_raw = (
        0.35 * max(company_hit, industry_hit)
        + 0.30 * max(role_hit, experience_industry_score)
        + 0.25 * max(semantic_sim, career_goals_score)
        + 0.10 * (len(shared_skills) / max(1, min(4, len(prof_skills) or 1)))
    )
    relevance_score = round(min(99.0, max(5.0, relevance_raw * 100.0)), 1)

    # Strictly grounded, explainable reasons (NO fabricated links!)
    reasons: List[str] = []
    if same_university:
        reasons.append(f"Same university: {prof.university}")
    if company_hit:
        reasons.append(f"Target company match: {prof.company}")
    if shared_skills:
        reasons.append(f"Shared technical skills: {', '.join(s.title() for s in shared_skills[:3])}")
    if shared_interests:
        reasons.append(f"Shared interests: {', '.join(i.title() for i in shared_interests[:3])}")
    if same_location:
        reasons.append(f"Same city: {prof.location}")
    if same_hometown:
        reasons.append(f"Same hometown: {prof.hometown}")
    if shared_extra:
        reasons.append(f"Shared extracurriculars: {', '.join(e.title() for e in shared_extra[:2])}")
    if role_hit >= 0.5 and not reasons:
        reasons.append(f"Aligned target role: {prof.role}")
    if not reasons and industry_hit >= 0.5:
        reasons.append(f"Target industry alignment: {prof.industry}")
    if not reasons and semantic_sim >= 0.25:
        reasons.append("Strong semantic alignment in career goals and background")

    factor_breakdown = {
        "career_goals": round(career_goals_score * 100, 1),
        "skills_interests": round(skills_interests_score * 100, 1),
        "education": round(education_score * 100, 1),
        "experience_industry": round(experience_industry_score * 100, 1),
        "location_hometown": round(location_hometown_score * 100, 1),
        "extracurriculars": round(extracurriculars_score * 100, 1),
        "semantic_similarity": round(semantic_sim * 100, 1),
        "shared_skills": shared_skills,
        "shared_interests": shared_interests,
        "shared_extracurriculars": shared_extra,
    }

    if persist:
        row = db.query(MatchScore).filter(MatchScore.user_id == user.id, MatchScore.professional_id == prof.id).first()
        if not row:
            row = MatchScore(user_id=user.id, professional_id=prof.id)
            db.add(row)
        row.relevance_score = relevance_score
        row.compatibility_score = compatibility_score
        row.semantic_similarity = round(semantic_sim, 4)
        row.factor_breakdown = factor_breakdown
        row.reasons = reasons
        row.computed_at = datetime.now(timezone.utc)

    return {
        "professional_id": str(prof.id),
        "relevance_score": relevance_score,
        "compatibility_score": compatibility_score,
        "semantic_similarity": round(semantic_sim, 4),
        "factor_breakdown": factor_breakdown,
        "reasons": reasons,
        "weights": weights,
    }
