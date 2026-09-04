from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models.user import User
from app.models.user_session import UserSession

from .dependencies import get_current_session, get_current_user
from .security import create_session_token, hash_password, hash_token, verify_password


router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


class LoginRequest(BaseModel):
    username: str
    password: str


class AuthUserResponse(BaseModel):
    id: int
    username: str
    role: str
    status: str
    parent_user_id: int | None
    access_token: str | None = None
    token_type: str | None = None


class LogoutResponse(BaseModel):
    status: str


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str


class PasswordResetRequest(BaseModel):
    username: str


def _create_user_session(*, user_id: int) -> tuple[str, UserSession]:
    settings = get_settings()
    token = create_session_token()
    session = UserSession(
        user_id=user_id,
        token_hash=hash_token(token),
        expires_at=datetime.now(timezone.utc) + timedelta(hours=settings.session_ttl_hours),
    )
    return token, session


@router.post("/login", response_model=AuthUserResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> AuthUserResponse:
    user = db.query(User).filter(User.username == payload.username).first()
    if user is None or user.status != "active" or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="invalid username or password")

    token, session = _create_user_session(user_id=user.id)
    db.add(session)
    db.commit()

    return AuthUserResponse(
        id=user.id,
        username=user.username,
        role=user.role,
        status=user.status,
        parent_user_id=user.parent_user_id,
        access_token=token,
        token_type="bearer",
    )


@router.get("/me", response_model=AuthUserResponse)
def me(current_user: User = Depends(get_current_user)) -> AuthUserResponse:
    return AuthUserResponse(
        id=current_user.id,
        username=current_user.username,
        role=current_user.role,
        status=current_user.status,
        parent_user_id=current_user.parent_user_id,
    )


@router.post("/logout", response_model=LogoutResponse)
def logout(
    current_session: UserSession = Depends(get_current_session),
    db: Session = Depends(get_db),
) -> LogoutResponse:
    db.delete(current_session)
    db.commit()
    return LogoutResponse(status="ok")


@router.post("/change-password", response_model=LogoutResponse)
def change_password(
    payload: ChangePasswordRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> LogoutResponse:
    if not verify_password(payload.current_password, current_user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="invalid current password")

    current_user.password_hash = hash_password(payload.new_password)
    db.add(current_user)
    db.query(UserSession).filter(UserSession.user_id == current_user.id).delete()
    db.commit()
    return LogoutResponse(status="ok")


@router.post("/request-password-reset", response_model=LogoutResponse)
def request_password_reset(payload: PasswordResetRequest, db: Session = Depends(get_db)) -> LogoutResponse:
    db.query(User).filter(User.username == payload.username).first()
    return LogoutResponse(status="ok")
