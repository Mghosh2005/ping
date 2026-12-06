from typing import List
from sqlalchemy.orm import Session

from app.models.user import CareerPreference, User, UserInterest, UserProfile, UserSkill
from app.modules.integrations.ai_provider import embedding_provider


def build_user_embedding_text(user: User) -> str:
    profile = user.profile
    prefs = user.career_preferences
    parts: List[str] = []
    if profile:
        parts.extend([
            profile.full_name,
            profile.headline,
            profile.designation,
            profile.current_company,
            profile.university,
            profile.degree,
            profile.current_location,
            profile.hometown,
            profile.career_objectives,
            " ".join(profile.extracurriculars or []),
        ])
    if prefs:
        parts.extend([
            prefs.career_goals,
            " ".join(prefs.target_companies or []),
            " ".join(prefs.target_roles or []),
            " ".join(prefs.target_industries or []),
        ])
    parts.extend([s.skill_name for s in user.skills])
    parts.extend([i.interest_name for i in user.interests])
    return " | ".join([p for p in parts if p])


def refresh_user_embedding(db: Session, user: User) -> None:
    if not user.profile:
        return
    text = build_user_embedding_text(user)
    if text.strip():
        user.profile.embedding = embedding_provider.embed_text(text, db=db, user_id=user.id)


def serialize_profile(user: User) -> dict:
    profile = user.profile
    prefs = user.career_preferences
    return {
        "user_id": str(user.id),
        "email": user.email,
        "onboarding_completed": user.onboarding_completed,
        "full_name": profile.full_name if profile else "",
        "photo_url": profile.photo_url if profile else None,
        "headline": profile.headline if profile else "",
        "current_company": profile.current_company if profile else "",
        "designation": profile.designation if profile else "",
        "university": profile.university if profile else "",
        "degree": profile.degree if profile else "",
        "graduation_year": profile.graduation_year if profile else None,
        "hometown": profile.hometown if profile else "",
        "current_location": profile.current_location if profile else "",
        "high_school": profile.high_school if profile else "",
        "extracurriculars": profile.extracurriculars if profile else [],
        "education_history": profile.education_history if profile else [],
        "experience_history": profile.experience_history if profile else [],
        "internships": profile.internships if profile else [],
        "projects": profile.projects if profile else [],
        "certifications": profile.certifications if profile else [],
        "achievements": profile.achievements if profile else [],
        "career_objectives": profile.career_objectives if profile else "",
        "public_profile_url": profile.public_profile_url if profile else "",
        "visibility": profile.visibility if profile else "connections",
        "skills": [s.skill_name for s in user.skills],
        "interests": [i.interest_name for i in user.interests],
        "preferences": {
            "target_companies": prefs.target_companies if prefs else [],
            "target_roles": prefs.target_roles if prefs else [],
            "target_industries": prefs.target_industries if prefs else [],
            "career_goals": prefs.career_goals if prefs else "",
            "preferred_connection_types": prefs.preferred_connection_types if prefs else [],
            "matching_weights": prefs.matching_weights if prefs else {
                "career_goals": 0.30,
                "skills_interests": 0.20,
                "education": 0.15,
                "experience_industry": 0.15,
                "location_hometown": 0.10,
                "extracurriculars": 0.10,
            },
        },
    }


def sync_user_skills(db: Session, user: User, skills: List[str], source: str = "manual") -> None:
    cleaned = []
    seen = set()
    for s in skills:
        val = s.strip()
        if val and val.lower() not in seen:
            seen.add(val.lower())
            cleaned.append(val)
    db.query(UserSkill).filter(UserSkill.user_id == user.id).delete()
    for val in cleaned:
        db.add(UserSkill(user_id=user.id, skill_name=val, source=source))


def sync_user_interests(db: Session, user: User, interests: List[str], source: str = "manual") -> None:
    cleaned = []
    seen = set()
    for item in interests:
        val = item.strip()
        if val and val.lower() not in seen:
            seen.add(val.lower())
            cleaned.append(val)
    db.query(UserInterest).filter(UserInterest.user_id == user.id).delete()
    for val in cleaned:
        db.add(UserInterest(user_id=user.id, interest_name=val, source=source))
