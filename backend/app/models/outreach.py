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


class EmailAccount(Base):
    __tablename__ = "email_accounts"
    __table_args__ = (UniqueConstraint("user_id", "provider", "email_address", name="uq_user_provider_email"),)

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    provider: Mapped[str] = mapped_column(String(32), nullable=False)  # gmail | outlook
    email_address: Mapped[str] = mapped_column(String(255), nullable=False)
    encrypted_access_token: Mapped[str] = mapped_column(Text, default="", nullable=False)
    encrypted_refresh_token: Mapped[str] = mapped_column(Text, default="", nullable=False)
    scopes: Mapped[list] = mapped_column(JSONType(), default=list, nullable=False)
    token_expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="connected", nullable=False)  # connected | disconnected | error
    last_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class OutreachDraft(Base):
    __tablename__ = "outreach_drafts"
    __table_args__ = (
        Index("ix_draft_user_status", "user_id", "status"),
        Index("ix_draft_scheduled_at", "scheduled_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    professional_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("professionals.id", ondelete="CASCADE"), nullable=False, index=True)
    email_account_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("email_accounts.id", ondelete="SET NULL"), nullable=True)
    recipient_email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    style: Mapped[str] = mapped_column(String(64), default="professional", nullable=False)
    cta: Mapped[str] = mapped_column(String(255), default="15-minute coffee chat", nullable=False)
    subject: Mapped[str] = mapped_column(String(300), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    personalization_explanation: Mapped[str] = mapped_column(Text, default="", nullable=False)
    supporting_data: Mapped[list] = mapped_column(JSONType(), default=list, nullable=False)
    missing_info_warnings: Mapped[list] = mapped_column(JSONType(), default=list, nullable=False)
    sequence_step: Mapped[int] = mapped_column(Integer, default=0, nullable=False)  # 0=initial, 1=day7, 2=day14, 3=day21
    status: Mapped[str] = mapped_column(String(32), default="draft", nullable=False)  # draft | approved | scheduled | sending | sent | failed | cancelled
    is_approved: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    approved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    scheduled_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    user_timezone: Mapped[str] = mapped_column(String(64), default="UTC", nullable=False)
    idempotency_key: Mapped[Optional[str]] = mapped_column(String(128), unique=True, nullable=True)
    provider_message_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    sent_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    retry_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class EmailEvent(Base):
    __tablename__ = "email_events"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    draft_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("outreach_drafts.id", ondelete="SET NULL"), nullable=True, index=True)
    professional_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("professionals.id", ondelete="SET NULL"), nullable=True)
    provider: Mapped[str] = mapped_column(String(32), default="gmail", nullable=False)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)  # approved | scheduled | sent | send_failed | manual_reply_recorded | positive_reply_recorded | cancelled
    source: Mapped[str] = mapped_column(String(32), default="system", nullable=False)  # provider_confirmed | manual_user_record | system
    provider_message_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    metadata_json: Mapped[dict] = mapped_column(JSONType(), default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
