from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user, require_roles
from app.database import get_db
from app.models.user import User

from . import schemas, service


router = APIRouter(tags=["permissions"])


@router.get("/api/v1/users/{user_id}/permissions", response_model=schemas.PermissionBundleResponse)
def get_permissions(
    user_id: int,
    current_user: User = Depends(require_roles("super_user", "admin", "viewer")),
    db: Session = Depends(get_db),
) -> schemas.PermissionBundleResponse:
    return service.get_permissions(db, actor=current_user, user_id=user_id)


@router.put("/api/v1/users/{user_id}/permissions", response_model=schemas.PermissionBundleResponse)
def update_permissions(
    user_id: int,
    payload: schemas.PermissionUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> schemas.PermissionBundleResponse:
    return service.update_permissions(db, actor=current_user, user_id=user_id, payload=payload)


@router.patch("/api/v1/users/{user_id}/link-permissions/{link_id}", response_model=schemas.PermissionBundleResponse)
def patch_link_permission(
    user_id: int,
    link_id: int,
    payload: schemas.LinkPermissionPatchRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> schemas.PermissionBundleResponse:
    return service.patch_link_permission(
        db,
        actor=current_user,
        user_id=user_id,
        link_id=link_id,
        payload=payload,
    )


@router.patch("/api/v1/users/{user_id}/site-permissions/{site_id}", response_model=schemas.PermissionBundleResponse)
def patch_site_permission(
    user_id: int,
    site_id: int,
    payload: schemas.SitePermissionPatchRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> schemas.PermissionBundleResponse:
    return service.patch_site_permission(
        db,
        actor=current_user,
        user_id=user_id,
        site_id=site_id,
        payload=payload,
    )
