from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user, require_roles
from app.database import get_db
from app.models.user import User

from . import schemas, service


router = APIRouter(prefix="/api/v1/users", tags=["users"])


@router.get("", response_model=schemas.UserListResponse)
def list_users(
    current_user: User = Depends(require_roles("super_user", "admin", "viewer")),
    db: Session = Depends(get_db),
) -> schemas.UserListResponse:
    return schemas.UserListResponse(items=service.list_users(db, actor=current_user))


@router.get("/{user_id}", response_model=schemas.UserResponse)
def get_user(
    user_id: int,
    current_user: User = Depends(require_roles("super_user", "admin", "viewer")),
    db: Session = Depends(get_db),
) -> schemas.UserResponse:
    return service.get_user_or_404(db, actor=current_user, user_id=user_id)


@router.post("", response_model=schemas.UserResponse, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: schemas.UserCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> schemas.UserResponse:
    return service.create_user(db, actor=current_user, payload=payload)


@router.put("/{user_id}", response_model=schemas.UserResponse)
def update_user(
    user_id: int,
    payload: schemas.UserUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> schemas.UserResponse:
    return service.update_user(db, actor=current_user, user_id=user_id, payload=payload)


@router.patch("/{user_id}/status", response_model=schemas.UserResponse)
def update_user_status(
    user_id: int,
    payload: schemas.UserStatusUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> schemas.UserResponse:
    return service.update_user_status(db, actor=current_user, user_id=user_id, payload=payload)


@router.patch("/{user_id}/role", response_model=schemas.UserResponse)
def update_user_role(
    user_id: int,
    payload: schemas.UserRoleUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> schemas.UserResponse:
    return service.update_user_role(db, actor=current_user, user_id=user_id, payload=payload)


@router.post("/{user_id}/reset-password", response_model=schemas.ActionStatusResponse)
def reset_user_password(
    user_id: int,
    payload: schemas.UserResetPasswordRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> schemas.ActionStatusResponse:
    service.reset_user_password(db, actor=current_user, user_id=user_id, payload=payload)
    return schemas.ActionStatusResponse(status="ok")
