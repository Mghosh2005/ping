import uuid
from datetime import datetime, timezone
from typing import List, Optional

from sqlalchemy import (
    Boolean,
    DateTime,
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


class ProfessionalSource(Base):
    __tablename__ = "professional_sources"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(200), unique=True, nullable=False)
    source_type: Mapped[str] = mapped_column(String(64), default="synthetic_demo", nullable=False)  # synthetic_demo | authorized_csv | partner_api
    permitted_use: Mapped[str] = mapped_column(String(200), default="Authorized networking & discovery", nullable=False)
    collection_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class Professional(Base):
    __tablename__ = "professionals"
    __table_args__ = (
        Index("ix_prof_company_role", "company", "role"),
        Index("ix_prof_industry_loc", "industry", "location"),
        Index("ix_prof_university", "university"),
    )

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    source_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("professional_sources.id", ondelete="SET NULL"), nullable=True)
    full_name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    photo_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    role: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    company: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    industry: Mapped[str] = mapped_column(String(120), default="", nullable=False, index=True)
    university: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    degree: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    graduation_year: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    location: Mapped[str] = mapped_column(String(200), default="", nullable=False, index=True)
    hometown: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    experience_years: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    experience_summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    extracurriculars: Mapped[list] = mapped_column(JSONType(), default=list, nullable=False)
    biography: Mapped[str] = mapped_column(Text, default="", nullable=False)
    public_profile_url: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    authorized_email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True, unique=True)
    source_label: Mapped[str] = mapped_column(String(120), default="synthetic_demo", nullable=False)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    verification_status: Mapped[str] = mapped_column(String(32), default="verified", nullable=False)  # verified | pending | unverified | removed
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    likes_back_probability: Mapped[float] = mapped_column(default=0.45, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    skills: Mapped[List["ProfessionalSkill"]] = relationship("ProfessionalSkill", back_populates="professional", cascade="all, delete-orphan")
    interests: Mapped[List["ProfessionalInterest"]] = relationship("ProfessionalInterest", back_populates="professional", cascade="all, delete-orphan")
    embedding_row: Mapped[Optional["ProfessionalEmbedding"]] = relationship("ProfessionalEmbedding", back_populates="professional", uselist=False, cascade="all, delete-orphan")


class ProfessionalSkill(Base):
    __tablename__ = "professional_skills"
    __table_args__ = (UniqueConstraint("professional_id", "skill_name", name="uq_prof_skill"),)

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    professional_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("professionals.id", ondelete="CASCADE"), nullable=False, index=True)
    skill_name: Mapped[str] = mapped_column(String(120), nullable=False, index=True)

    professional: Mapped["Professional"] = relationship("Professional", back_populates="skills")


class ProfessionalInterest(Base):
    __tablename__ = "professional_interests"
    __table_args__ = (UniqueConstraint("professional_id", "interest_name", name="uq_prof_interest"),)

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    professional_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("professionals.id", ondelete="CASCADE"), nullable=False, index=True)
    interest_name: Mapped[str] = mapped_column(String(120), nullable=False, index=True)

    professional: Mapped["Professional"] = relationship("Professional", back_populates="interests")


class ProfessionalEmbedding(Base):
    __tablename__ = "professional_embeddings"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    professional_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("professionals.id", ondelete="CASCADE"), unique=True, nullable=False)
    model_name: Mapped[str] = mapped_column(String(120), default="BAAI/bge-small-en-v1.5", nullable=False)
    embedding: Mapped[list] = mapped_column(EmbeddingVector(384), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    professional: Mapped["Professional"] = relationship("Professional", back_populates="embedding_row")
