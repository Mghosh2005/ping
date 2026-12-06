from typing import Any, Dict, Optional
import uuid

from sqlalchemy.orm import Session

from app.models.system import AuditLog, Notification


def record_audit_log(
    db: Session,
    action: str,
    resource_type: str,
    resource_id: str = "",
    user_id: Optional[uuid.UUID] = None,
    details: Optional[Dict[str, Any]] = None,
    ip_address: Optional[str] = None,
) -> AuditLog:
    entry = AuditLog(
        user_id=user_id,
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id),
        details=details or {},
        ip_address=ip_address,
    )
    db.add(entry)
    return entry


def create_notification(
    db: Session,
    user_id: uuid.UUID,
    kind: str,
    title: str,
    body: str = "",
    link: str = "",
) -> Notification:
    note = Notification(
        user_id=user_id,
        kind=kind,
        title=title,
        body=body,
        link=link,
    )
    db.add(note)
    return note
