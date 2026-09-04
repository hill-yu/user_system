from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from app.auth.dependencies import require_roles
from app.database import get_db
from app.models.user import User

from .service import list_audit_logs


router = APIRouter(tags=["audit"])


class AuditLogRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    actor_user_id: int | None
    action_type: str
    target_type: str
    target_id: str
    payload_json: str | None
    created_at: datetime


class AuditLogListResponse(BaseModel):
    items: list[AuditLogRead]


@router.get("/api/v1/audit-logs", response_model=AuditLogListResponse)
def get_audit_logs(
    current_user: User = Depends(require_roles("super_user", "admin")),
    db: Session = Depends(get_db),
) -> AuditLogListResponse:
    return AuditLogListResponse(items=list_audit_logs(db, actor=current_user))
