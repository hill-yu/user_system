from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class UserCreateRequest(BaseModel):
    username: str
    role: str
    password: str
    parent_user_id: int | None = None


class UserUpdateRequest(BaseModel):
    username: str
    parent_user_id: int | None = None


class UserStatusUpdateRequest(BaseModel):
    status: str


class UserRoleUpdateRequest(BaseModel):
    role: str


class UserResetPasswordRequest(BaseModel):
    new_password: str


class ActionStatusResponse(BaseModel):
    status: str


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    role: str
    status: str
    parent_user_id: int | None
    created_at: datetime
    updated_at: datetime


class UserListResponse(BaseModel):
    items: list[UserResponse]
