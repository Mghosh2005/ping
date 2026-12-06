from typing import Any, Dict, List, Optional
import uuid

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.audit import record_audit_log
from app.core.deps import get_current_user
from app.core.exceptions import BadRequestError, ForbiddenError, NotFoundError
from app.db.session import get_db
from app.models.user import CareerPreference, User, UserProfile
from app.modules.profiles.service import (
    refresh_user_embedding,
    serialize_profile,
    sync_user_interests,
    sync_user_skills,
)

router = APIRouter(prefix="/profile", tags=["profile"])


class ProfileUpdateRequest(BaseModel):
    full_name: Optional[str] = Field(default=None, max_length=200)
    photo_url: Optional[str] = Field(default=None, max_length=500)
    headline: Optional[str] = Field(default=None, max_length=300)
    current_company: Optional[str] = Field(default=None, max_length=200)
    designation: Optional[str] = Field(default=None, max_length=200)
    university: Optional[str] = Field(default=None, max_length=200)
    degree: Optional[str] = Field(default=None, max_length=200)
    graduation_year: Optional[int] = Field(default=None, ge=1950, le=2040)
    hometown: Optional[str] = Field(default=None, max_length=200)
    current_location: Optional[str] = Field(default=None, max_length=200)
    high_school: Optional[str] = Field(default=None, max_length=200)
    extracurriculars: Optional[List[str]] = None
    education_history: Optional[List[Dict[str, Any]]] = None
    experience_history: Optional[List[Dict[str, Any]]] = None
    internships: Optional[List[Dict[str, Any]]] = None
    projects: Optional[List[Dict[str, Any]]] = None
    certifications: Optional[List[str]] = None
    achievements: Optional[List[str]] = None
    career_objectives: Optional[str] = None
    public_profile_url: Optional[str] = Field(default=None, max_length=255)
    visibility: Optional[str] = Field(default=None, pattern="^(public|connections|private)$")
    skills: Optional[List[str]] = None
    interests: Optional[List[str]] = None
    onboarding_completed: Optional[bool] = None


class PreferencesUpdateRequest(BaseModel):
    target_companies: Optional[List[str]] = None
    target_roles: Optional[List[str]] = None
    target_industries: Optional[List[str]] = None
    career_goals: Optional[str] = None
    preferred_connection_types: Optional[List[str]] = None
    matching_weights: Optional[Dict[str, float]] = None


class OnboardingRequest(ProfileUpdateRequest, PreferencesUpdateRequest):
    pass


@router.get("")
def get_profile(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not user.profile:
        db.add(UserProfile(user_id=user.id, public_profile_url=f"ping.app/p/{str(user.id)[:8]}"))
        db.commit()
        db.refresh(user)
    return serialize_profile(user)


@router.patch("")
def update_profile(payload: ProfileUpdateRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    profile = user.profile
    if not profile:
        profile = UserProfile(user_id=user.id, public_profile_url=f"ping.app/p/{str(user.id)[:8]}")
        db.add(profile)
        db.flush()

    scalar_fields = [
        "full_name", "photo_url", "headline", "current_company", "designation",
        "university", "degree", "graduation_year", "hometown", "current_location",
        "high_school", "extracurriculars", "education_history", "experience_history",
        "internships", "projects", "certifications", "achievements", "career_objectives",
        "public_profile_url", "visibility",
    ]
    for field in scalar_fields:
        val = getattr(payload, field)
        if val is not None:
            setattr(profile, field, val)

    if payload.skills is not None:
        sync_user_skills(db, user, payload.skills)
    if payload.interests is not None:
        sync_user_interests(db, user, payload.interests)
    if payload.onboarding_completed is not None:
        user.onboarding_completed = payload.onboarding_completed

    db.flush()
    db.refresh(user)
    refresh_user_embedding(db, user)
    record_audit_log(db, action="profile.updated", resource_type="user_profile", resource_id=str(profile.id), user_id=user.id)
    db.commit()
    db.refresh(user)
    return serialize_profile(user)


@router.patch("/preferences")
def update_preferences(payload: PreferencesUpdateRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    prefs = user.career_preferences
    if not prefs:
        prefs = CareerPreference(user_id=user.id)
        db.add(prefs)
        db.flush()

    if payload.target_companies is not None:
        prefs.target_companies = payload.target_companies
    if payload.target_roles is not None:
        prefs.target_roles = payload.target_roles
    if payload.target_industries is not None:
        prefs.target_industries = payload.target_industries
    if payload.career_goals is not None:
        prefs.career_goals = payload.career_goals
    if payload.preferred_connection_types is not None:
        prefs.preferred_connection_types = payload.preferred_connection_types
    if payload.matching_weights is not None:
        allowed_keys = {"career_goals", "skills_interests", "education", "experience_industry", "location_hometown", "extracurriculars"}
        cleaned = {k: max(0.0, float(v)) for k, v in payload.matching_weights.items() if k in allowed_keys}
        total = sum(cleaned.values())
        if total <= 0:
            raise BadRequestError("Matching weights must sum to a positive value")
        # Normalize weights so they sum to 1.0
        prefs.matching_weights = {k: round(v / total, 4) for k, v in cleaned.items()}

    db.flush()
    db.refresh(user)
    refresh_user_embedding(db, user)
    record_audit_log(db, action="profile.preferences_updated", resource_type="career_preference", resource_id=str(prefs.id), user_id=user.id)
    db.commit()
    db.refresh(user)
    return serialize_profile(user)


@router.post("/onboarding")
def complete_onboarding(payload: OnboardingRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    profile = user.profile or UserProfile(user_id=user.id, public_profile_url=f"ping.app/p/{str(user.id)[:8]}")
    if not user.profile:
        db.add(profile)
    prefs = user.career_preferences or CareerPreference(user_id=user.id)
    if not user.career_preferences:
        db.add(prefs)

    for field in [
        "full_name", "photo_url", "headline", "current_company", "designation",
        "university", "degree", "graduation_year", "hometown", "current_location",
        "high_school", "extracurriculars", "education_history", "experience_history",
        "internships", "projects", "certifications", "achievements", "career_objectives",
    ]:
        val = getattr(payload, field)
        if val is not None:
            setattr(profile, field, val)

    for field in ["target_companies", "target_roles", "target_industries", "career_goals", "preferred_connection_types"]:
        val = getattr(payload, field)
        if val is not None:
            setattr(prefs, field, val)

    if payload.skills is not None:
        sync_user_skills(db, user, payload.skills)
    if payload.interests is not None:
        sync_user_interests(db, user, payload.interests)

    user.onboarding_completed = True
    db.flush()
    db.refresh(user)
    refresh_user_embedding(db, user)
    record_audit_log(db, action="profile.onboarding_completed", resource_type="user", resource_id=str(user.id), user_id=user.id)
    db.commit()
    db.refresh(user)
    return serialize_profile(user)


@router.get("/public/{user_id_or_slug}")
def get_public_profile(user_id_or_slug: str, db: Session = Depends(get_db)):
    profile = None
    try:
        uid = uuid.UUID(user_id_or_slug)
        profile = db.query(UserProfile).filter(UserProfile.user_id == uid).first()
    except ValueError:
        profile = db.query(UserProfile).filter(UserProfile.public_profile_url.ilike(f"%{user_id_or_slug}%")).first()

    if not profile:
        raise NotFoundError("Profile")
    if profile.visibility == "private":
        raise ForbiddenError("This profile is private")
    user = profile.user
    return {
        "full_name": profile.full_name,
        "headline": profile.headline,
        "current_company": profile.current_company,
        "designation": profile.designation,
        "university": profile.university,
        "degree": profile.degree,
        "graduation_year": profile.graduation_year,
        "current_location": profile.current_location,
        "career_objectives": profile.career_objectives,
        "skills": [s.skill_name for s in user.skills] if user else [],
        "interests": [i.interest_name for i in user.interests] if user else [],
        "projects": profile.projects,
    }
