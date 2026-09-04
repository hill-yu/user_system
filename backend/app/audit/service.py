from __future__ import annotations

import json
from collections.abc import Iterable

from sqlalchemy.orm import Session

from app.models.audit_log import AuditLog
from app.models.user import User


def record_audit_log(
    db: Session,
    *,
    actor_user_id: int | None,
    action_type: str,
    target_type: str,
    target_id: str,
    payload: dict | None = None,
) -> AuditLog:
    entry = AuditLog(
        actor_user_id=actor_user_id,
        action_type=action_type,
        target_type=target_type,
        target_id=target_id,
        payload_json=json.dumps(payload, ensure_ascii=False, sort_keys=True) if payload is not None else None,
    )
    db.add(entry)
    return entry


def list_audit_logs(db: Session, *, actor: User) -> list[AuditLog]:
    query = db.query(AuditLog).order_by(AuditLog.id.desc())
    if actor.role == "super_user":
        return query.all()
    if actor.role == "admin":
        managed_user_ids = [
            row[0] for row in db.query(User.id).filter((User.id == actor.id) | (User.parent_user_id == actor.id)).all()
        ]
        return query.filter(AuditLog.actor_user_id.in_(managed_user_ids)).all()
    return []
