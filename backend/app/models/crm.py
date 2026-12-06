import uuid
from datetime import datetime, timezone
from typing import Optional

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
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.types import GUID, JSONType


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class OutreachContact(Base):
    __tablename__ = "outreach_contacts"
    __table_args__ = (
        UniqueConstraint("user_id", "professional_id", name="uq_user_crm_contact"),
        Index("ix_crm_user_stage", "user_id", "stage"),
    )

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    professional_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("professionals.id", ondelete="CASCADE"), nullable=False, index=True)
    stage: Mapped[str] = mapped_column(String(64), default="Discovered", nullable=False)
    tags: Mapped[list] = mapped_column(JSONType(), default=list, nullable=False)
    next_action: Mapped[str] = mapped_column(String(300), default="", nullable=False)
    next_action_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    reply_recorded: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    reply_sentiment: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)  # positive | neutral | negative
    reply_source: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)  # manual | provider
    reply_recorded_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    followups_paused: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    allow_followups_after_meeting: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    last_contacted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class ContactNote(Base):
    __tablename__ = "contact_notes"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    contact_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("outreach_contacts.id", ondelete="CASCADE"), nullable=False, index=True)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class FollowupTask(Base):
    __tablename__ = "followup_tasks"
    __table_args__ = (
        UniqueConstraint("user_id", "contact_id", "day_offset", name="uq_followup_contact_day"),
        Index("ix_followup_user_status", "user_id", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    contact_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("outreach_contacts.id", ondelete="CASCADE"), nullable=False, index=True)
    professional_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("professionals.id", ondelete="CASCADE"), nullable=False)
    draft_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("outreach_drafts.id", ondelete="SET NULL"), nullable=True)
    day_offset: Mapped[int] = mapped_column(Integer, nullable=False)  # 7, 14, 21
    due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)  # pending | drafted | sent | dismissed | stopped
    stop_reason: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class CalendarEvent(Base):
    __tablename__ = "calendar_events"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    professional_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("professionals.id", ondelete="SET NULL"), nullable=True)
    contact_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("outreach_contacts.id", ondelete="SET NULL"), nullable=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    start_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    duration_minutes: Mapped[int] = mapped_column(Integer, default=20, nullable=False)
    timezone: Mapped[str] = mapped_column(String(64), default="UTC", nullable=False)
    location_or_link: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="Proposed", nullable=False)  # Proposed | Confirmed | Completed | Cancelled
    outcome: Mapped[str] = mapped_column(String(300), default="", nullable=False)
    external_event_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    provider: Mapped[str] = mapped_column(String(32), default="local", nullable=False)  # local | google_calendar
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class MeetingNote(Base):
    __tablename__ = "meeting_notes"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    calendar_event_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("calendar_events.id", ondelete="CASCADE"), nullable=False, index=True)
    notes: Mapped[str] = mapped_column(Text, nullable=False)
    action_items: Mapped[list] = mapped_column(JSONType(), default=list, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
