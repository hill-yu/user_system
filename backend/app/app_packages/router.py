from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user, require_roles
from app.database import get_db
from app.models.user import User

from . import schemas, service


router = APIRouter(prefix="/api/v1/app-packages", tags=["app-packages"])


@router.get("", response_model=schemas.AppPackageListResponse)
def list_app_packages(
    current_user: User = Depends(require_roles("super_user", "admin", "viewer")),
    db: Session = Depends(get_db),
) -> schemas.AppPackageListResponse:
    return schemas.AppPackageListResponse(items=service.list_app_packages_for_user(db, user=current_user))


@router.post("", response_model=schemas.AppPackageRead, status_code=status.HTTP_201_CREATED)
def create_app_package(
    payload: schemas.AppPackageCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> schemas.AppPackageRead:
    return service.create_app_package(db, actor=current_user, payload=payload)


@router.put("/{app_package_id}", response_model=schemas.AppPackageRead)
def update_app_package(
    app_package_id: int,
    payload: schemas.AppPackageUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> schemas.AppPackageRead:
    return service.update_app_package(db, actor=current_user, app_package_id=app_package_id, payload=payload)


@router.get("/bindings", response_model=schemas.AppPackageSiteBindingListResponse)
def list_bindings(
    app_package_id: int | None = Query(default=None),
    site_id: int | None = Query(default=None),
    current_user: User = Depends(require_roles("super_user", "admin", "viewer")),
    db: Session = Depends(get_db),
) -> schemas.AppPackageSiteBindingListResponse:
    return schemas.AppPackageSiteBindingListResponse(
        items=service.list_bindings(db, user=current_user, app_package_id=app_package_id, site_id=site_id)
    )


@router.post("/{app_package_id}/bindings", response_model=schemas.AppPackageSiteBindingRead, status_code=status.HTTP_201_CREATED)
def create_binding(
    app_package_id: int,
    payload: schemas.AppPackageSiteBindingCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> schemas.AppPackageSiteBindingRead:
    return service.create_binding(db, actor=current_user, app_package_id=app_package_id, payload=payload)


@router.put("/bindings/{binding_id}", response_model=schemas.AppPackageSiteBindingRead)
def update_binding(
    binding_id: int,
    payload: schemas.AppPackageSiteBindingUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> schemas.AppPackageSiteBindingRead:
    return service.update_binding(db, actor=current_user, binding_id=binding_id, payload=payload)


@router.delete("/bindings/{binding_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_binding(
    binding_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    service.delete_binding(db, actor=current_user, binding_id=binding_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
