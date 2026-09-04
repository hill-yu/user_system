from __future__ import annotations

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.audit.service import record_audit_log
from app.auth.security import hash_password
from app.models.user import User

from . import schemas


VALID_ROLES = {"super_user", "admin", "viewer"}
VALID_STATUSES = {"active", "disabled"}


def _ensure_actor_can_manage_target(actor: User, target_user: User) -> None:
    if actor.role == "super_user":
        return
    if actor.role == "admin" and target_user.role == "viewer" and target_user.parent_user_id == actor.id:
        return
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="forbidden")


def _ensure_parent_exists(db: Session, parent_user_id: int | None) -> User | None:
    if parent_user_id is None:
        return None
    parent = db.query(User).filter(User.id == parent_user_id).first()
    if parent is None:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="parent user not found")
    return parent


def create_user(db: Session, *, actor: User, payload: schemas.UserCreateRequest) -> User:
    if payload.role not in VALID_ROLES:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="invalid role")

    if actor.role == "viewer":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="viewer cannot create users")

    if actor.role == "admin":
        if payload.role != "viewer":
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="admin can only create viewer users")
        if payload.parent_user_id != actor.id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="admin can only attach viewers to itself")

    if db.query(User).filter(User.username == payload.username).first() is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="username already exists")

    parent_user_id = payload.parent_user_id
    if payload.role == "super_user":
        parent_user_id = None
    elif actor.role == "super_user" and payload.role == "viewer" and parent_user_id is None:
        parent_user_id = actor.id

    user = User(
        username=payload.username,
        password_hash=hash_password(payload.password),
        role=payload.role,
        status="active",
        parent_user_id=parent_user_id,
    )
    db.add(user)
    db.flush()
    record_audit_log(
        db,
        actor_user_id=actor.id,
        action_type="user.create",
        target_type="user",
        target_id=str(user.id),
        payload={"username": user.username, "role": user.role, "parent_user_id": user.parent_user_id},
    )
    db.commit()
    db.refresh(user)
    return user


def list_users(db: Session, *, actor: User) -> list[User]:
    query = db.query(User).order_by(User.id.asc())
    if actor.role == "super_user":
        return query.all()
    if actor.role == "admin":
        return query.filter((User.id == actor.id) | (User.parent_user_id == actor.id)).all()
    return [actor]


def get_user_or_404(db: Session, *, actor: User, user_id: int) -> User:
    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="user not found")
    if actor.role == "super_user":
        return user
    if actor.role == "admin" and (user.id == actor.id or user.parent_user_id == actor.id):
        return user
    if actor.id == user.id:
        return user
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="forbidden")


def update_user(db: Session, *, actor: User, user_id: int, payload: schemas.UserUpdateRequest) -> User:
    user = get_user_or_404(db, actor=actor, user_id=user_id)
    _ensure_actor_can_manage_target(actor, user)

    existing = db.query(User).filter(User.username == payload.username, User.id != user.id).first()
    if existing is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="username already exists")

    parent_user = _ensure_parent_exists(db, payload.parent_user_id)
    if user.role == "super_user":
        payload_parent_user_id = None
    else:
        payload_parent_user_id = payload.parent_user_id

    if actor.role == "admin" and payload_parent_user_id != actor.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="admin can only attach viewers to itself")
    if parent_user is not None and actor.role == "super_user" and user.role == "admin" and parent_user.role != "super_user":
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="admin parent must be super_user")

    user.username = payload.username
    user.parent_user_id = payload_parent_user_id
    db.add(user)
    record_audit_log(
        db,
        actor_user_id=actor.id,
        action_type="user.update",
        target_type="user",
        target_id=str(user.id),
        payload={"username": user.username, "parent_user_id": user.parent_user_id},
    )
    db.commit()
    db.refresh(user)
    return user


def update_user_status(db: Session, *, actor: User, user_id: int, payload: schemas.UserStatusUpdateRequest) -> User:
    user = get_user_or_404(db, actor=actor, user_id=user_id)
    _ensure_actor_can_manage_target(actor, user)

    if payload.status not in VALID_STATUSES:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="invalid status")

    user.status = payload.status
    db.add(user)
    record_audit_log(
        db,
        actor_user_id=actor.id,
        action_type="user.status",
        target_type="user",
        target_id=str(user.id),
        payload={"status": user.status},
    )
    db.commit()
    db.refresh(user)
    return user


def update_user_role(db: Session, *, actor: User, user_id: int, payload: schemas.UserRoleUpdateRequest) -> User:
    user = get_user_or_404(db, actor=actor, user_id=user_id)
    if actor.role != "super_user":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="forbidden")
    if payload.role not in VALID_ROLES:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="invalid role")

    user.role = payload.role
    if payload.role == "super_user":
        user.parent_user_id = None
    elif payload.role == "admin":
        user.parent_user_id = actor.id
    elif user.parent_user_id is None:
        user.parent_user_id = actor.id

    db.add(user)
    record_audit_log(
        db,
        actor_user_id=actor.id,
        action_type="user.role",
        target_type="user",
        target_id=str(user.id),
        payload={"role": user.role, "parent_user_id": user.parent_user_id},
    )
    db.commit()
    db.refresh(user)
    return user


def reset_user_password(
    db: Session, *, actor: User, user_id: int, payload: schemas.UserResetPasswordRequest
) -> None:
    user = get_user_or_404(db, actor=actor, user_id=user_id)
    _ensure_actor_can_manage_target(actor, user)

    user.password_hash = hash_password(payload.new_password)
    db.add(user)
    record_audit_log(
        db,
        actor_user_id=actor.id,
        action_type="user.reset_password",
        target_type="user",
        target_id=str(user.id),
        payload={"user_id": user.id},
    )
    db.commit()
