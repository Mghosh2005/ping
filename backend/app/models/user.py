import uuid
from datetime import datetime, timezone
from typing import List, Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.types import EmbeddingVector, GUID, JSONType


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    password_hash: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    supabase_uid: Mapped[Optional[str]] = mapped_column(String(255), unique=True, nullable=True, index=True)
    role: Mapped[str] = mapped_column(String(32), default="USER", nullable=False)  # USER, SUPER_ADMIN, DATA_ADMIN, SUPPORT_ADMIN
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    verification_token: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    reset_token: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    reset_token_expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    onboarding_completed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    timezone: Mapped[str] = mapped_column(String(64), default="UTC", nullable=False)
    notification_preferences: Mapped[dict] = mapped_column(JSONType(), default=dict, nullable=False)
    email_preferences: Mapped[dict] = mapped_column(JSONType(), default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    profile: Mapped[Optional["UserProfile"]] = relationship("UserProfile", back_populates="user", uselist=False, cascade="all, delete-orphan")
    resumes: Mapped[List["Resume"]] = relationship("Resume", back_populates="user", cascade="all, delete-orphan")
    skills: Mapped[List["UserSkill"]] = relationship("UserSkill", back_populates="user", cascade="all, delete-orphan")
    interests: Mapped[List["UserInterest"]] = relationship("UserInterest", back_populates="user", cascade="all, delete-orphan")
    career_preferences: Mapped[Optional["CareerPreference"]] = relationship("CareerPreference", back_populates="user", uselist=False, cascade="all, delete-orphan")


class UserProfile(Base):
    __tablename__ = "user_profiles"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    photo_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    headline: Mapped[str] = mapped_column(String(300), default="", nullable=False)
    current_company: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    designation: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    university: Mapped[str] = mapped_column(String(200), default="", nullable=False, index=True)
    degree: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    graduation_year: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    hometown: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    current_location: Mapped[str] = mapped_column(String(200), default="", nullable=False, index=True)
    high_school: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    extracurriculars: Mapped[list] = mapped_column(JSONType(), default=list, nullable=False)
    education_history: Mapped[list] = mapped_column(JSONType(), default=list, nullable=False)
    experience_history: Mapped[list] = mapped_column(JSONType(), default=list, nullable=False)
    internships: Mapped[list] = mapped_column(JSONType(), default=list, nullable=False)
    projects: Mapped[list] = mapped_column(JSONType(), default=list, nullable=False)
    certifications: Mapped[list] = mapped_column(JSONType(), default=list, nullable=False)
    achievements: Mapped[list] = mapped_column(JSONType(), default=list, nullable=False)
    career_objectives: Mapped[str] = mapped_column(Text, default="", nullable=False)
    public_profile_url: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    visibility: Mapped[str] = mapped_column(String(32), default="connections", nullable=False)  # public | connections | private
    embedding: Mapped[Optional[list]] = mapped_column(EmbeddingVector(384), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    user: Mapped["User"] = relationship("User", back_populates="profile")


class Resume(Base):
    __tablename__ = "resumes"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    storage_path: Mapped[str] = mapped_column(String(500), nullable=False)
    content_type: Mapped[str] = mapped_column(String(100), default="application/pdf", nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    extracted_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    parsed_data: Mapped[dict] = mapped_column(JSONType(), default=dict, nullable=False)
    parse_status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)  # pending | parsed | failed
    parse_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_confirmed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    user: Mapped["User"] = relationship("User", back_populates="resumes")


class UserSkill(Base):
    __tablename__ = "user_skills"
    __table_args__ = (UniqueConstraint("user_id", "skill_name", name="uq_user_skill"),)

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    skill_name: Mapped[str] = mapped_column(String(120), nullable=False)
    proficiency: Mapped[str] = mapped_column(String(40), default="intermediate", nullable=False)
    source: Mapped[str] = mapped_column(String(32), default="manual", nullable=False)

    user: Mapped["User"] = relationship("User", back_populates="skills")


class UserInterest(Base):
    __tablename__ = "user_interests"
    __table_args__ = (UniqueConstraint("user_id", "interest_name", name="uq_user_interest"),)

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    interest_name: Mapped[str] = mapped_column(String(120), nullable=False)
    source: Mapped[str] = mapped_column(String(32), default="manual", nullable=False)

    user: Mapped["User"] = relationship("User", back_populates="interests")


class CareerPreference(Base):
    __tablename__ = "career_preferences"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    target_companies: Mapped[list] = mapped_column(JSONType(), default=list, nullable=False)
    target_roles: Mapped[list] = mapped_column(JSONType(), default=list, nullable=False)
    target_industries: Mapped[list] = mapped_column(JSONType(), default=list, nullable=False)
    career_goals: Mapped[str] = mapped_column(Text, default="", nullable=False)
    preferred_connection_types: Mapped[list] = mapped_column(JSONType(), default=list, nullable=False)
    matching_weights: Mapped[dict] = mapped_column(
        JSONType(),
        default=lambda: {
            "career_goals": 0.30,
            "skills_interests": 0.20,
            "education": 0.15,
            "experience_industry": 0.15,
            "location_hometown": 0.10,
            "extracurriculars": 0.10,
        },
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    user: Mapped["User"] = relationship("User", back_populates="career_preferences")
