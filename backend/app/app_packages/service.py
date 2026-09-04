from __future__ import annotations

from datetime import date, timedelta

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.audit.service import record_audit_log
from app.models.app_package import AppPackage
from app.models.app_package_site_binding import AppPackageSiteBinding
from app.models.managed_site import ManagedSite
from app.models.user import User
from app.models.user_app_package_permission import UserAppPackagePermission
from app.users import service as users_service

from . import schemas


def _get_app_package_or_404(db: Session, *, app_package_id: int) -> AppPackage:
    app_package = db.query(AppPackage).filter(AppPackage.id == app_package_id).first()
    if app_package is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="app package not found")
    return app_package


def _get_binding_or_404(db: Session, *, binding_id: int) -> AppPackageSiteBinding:
    binding = db.query(AppPackageSiteBinding).filter(AppPackageSiteBinding.id == binding_id).first()
    if binding is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="binding not found")
    return binding


def _get_site_or_404(db: Session, *, site_id: int) -> ManagedSite:
    site = db.query(ManagedSite).filter(ManagedSite.id == site_id).first()
    if site is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="site not found")
    return site


def get_effective_app_package_ids(db: Session, *, user: User) -> set[int]:
    if user.role == "super_user":
        return {row.id for row in db.query(AppPackage.id).all()}

    own_ids = {
        row.app_package_id
        for row in db.query(UserAppPackagePermission)
        .filter(UserAppPackagePermission.user_id == user.id)
        .all()
    }
    if user.parent_user_id is None:
        return own_ids

    parent = db.query(User).filter(User.id == user.parent_user_id).first()
    if parent is None:
        return set()
    return own_ids.intersection(get_effective_app_package_ids(db, user=parent))


def list_app_packages(db: Session) -> list[AppPackage]:
    return db.query(AppPackage).order_by(AppPackage.package_name.asc(), AppPackage.id.asc()).all()


def list_app_packages_for_user(db: Session, *, user: User) -> list[AppPackage]:
    if user.role == "super_user":
        return list_app_packages(db)
    app_package_ids = get_effective_app_package_ids(db, user=user)
    if not app_package_ids:
        return []
    return (
        db.query(AppPackage)
        .filter(AppPackage.id.in_(sorted(app_package_ids)))
        .order_by(AppPackage.package_name.asc(), AppPackage.id.asc())
        .all()
    )


def create_app_package(db: Session, *, actor: User, payload: schemas.AppPackageCreateRequest) -> AppPackage:
    if actor.role != "super_user":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="forbidden")

    app_package = AppPackage(
        package_name=payload.package_name.strip(),
        package_code=payload.package_code.strip(),
        status=payload.status,
        is_active=payload.is_active,
        notes=payload.notes,
    )
    db.add(app_package)
    record_audit_log(
        db,
        actor_user_id=actor.id,
        action_type="app_package.create",
        target_type="app_package",
        target_id="new",
        payload=payload.model_dump(mode="json"),
    )
    db.commit()
    db.refresh(app_package)
    return app_package


def update_app_package(
    db: Session,
    *,
    actor: User,
    app_package_id: int,
    payload: schemas.AppPackageUpdateRequest,
) -> AppPackage:
    if actor.role != "super_user":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="forbidden")

    app_package = _get_app_package_or_404(db, app_package_id=app_package_id)
    app_package.package_name = payload.package_name.strip()
    app_package.package_code = payload.package_code.strip()
    app_package.status = payload.status
    app_package.is_active = payload.is_active
    app_package.notes = payload.notes
    db.add(app_package)
    record_audit_log(
        db,
        actor_user_id=actor.id,
        action_type="app_package.update",
        target_type="app_package",
        target_id=str(app_package.id),
        payload=payload.model_dump(mode="json"),
    )
    db.commit()
    db.refresh(app_package)
    return app_package


def list_bindings(
    db: Session,
    *,
    user: User,
    app_package_id: int | None = None,
    site_id: int | None = None,
) -> list[AppPackageSiteBinding]:
    query = db.query(AppPackageSiteBinding)
    if user.role != "super_user":
        app_package_ids = get_effective_app_package_ids(db, user=user)
        if not app_package_ids:
            return []
        query = query.filter(AppPackageSiteBinding.app_package_id.in_(sorted(app_package_ids)))
    if app_package_id is not None:
        query = query.filter(AppPackageSiteBinding.app_package_id == app_package_id)
    if site_id is not None:
        query = query.filter(AppPackageSiteBinding.site_id == site_id)
    return query.order_by(
        AppPackageSiteBinding.site_id.asc(),
        AppPackageSiteBinding.effective_start_date.desc(),
        AppPackageSiteBinding.id.desc(),
    ).all()


def _ranges_overlap(
    start_a: date,
    end_a: date | None,
    start_b: date,
    end_b: date | None,
) -> bool:
    effective_end_a = end_a or date.max
    effective_end_b = end_b or date.max
    return start_a <= effective_end_b and start_b <= effective_end_a


def _validate_binding_overlap(
    db: Session,
    *,
    site_id: int,
    start_date: date,
    end_date: date | None,
    exclude_binding_id: int | None = None,
) -> None:
    existing_rows = (
        db.query(AppPackageSiteBinding)
        .filter(AppPackageSiteBinding.site_id == site_id)
        .order_by(AppPackageSiteBinding.effective_start_date.asc(), AppPackageSiteBinding.id.asc())
        .all()
    )
    for row in existing_rows:
        if exclude_binding_id is not None and row.id == exclude_binding_id:
            continue
        if _ranges_overlap(start_date, end_date, row.effective_start_date, row.effective_end_date):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="site binding date range overlaps existing binding",
            )


def create_binding(
    db: Session,
    *,
    actor: User,
    app_package_id: int,
    payload: schemas.AppPackageSiteBindingCreateRequest,
) -> AppPackageSiteBinding:
    if actor.role != "super_user":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="forbidden")

    _get_app_package_or_404(db, app_package_id=app_package_id)
    _get_site_or_404(db, site_id=payload.site_id)

    overlapping_open_row = (
        db.query(AppPackageSiteBinding)
        .filter(
            AppPackageSiteBinding.site_id == payload.site_id,
            AppPackageSiteBinding.effective_start_date < payload.effective_start_date,
        )
        .order_by(AppPackageSiteBinding.effective_start_date.desc(), AppPackageSiteBinding.id.desc())
        .first()
    )
    if (
        overlapping_open_row is not None
        and _ranges_overlap(
            payload.effective_start_date,
            payload.effective_end_date,
            overlapping_open_row.effective_start_date,
            overlapping_open_row.effective_end_date,
        )
    ):
        overlapping_open_row.effective_end_date = payload.effective_start_date - timedelta(days=1)
        db.add(overlapping_open_row)

    _validate_binding_overlap(
        db,
        site_id=payload.site_id,
        start_date=payload.effective_start_date,
        end_date=payload.effective_end_date,
    )

    binding = AppPackageSiteBinding(
        app_package_id=app_package_id,
        site_id=payload.site_id,
        effective_start_date=payload.effective_start_date,
        effective_end_date=payload.effective_end_date,
        status=payload.status,
    )
    db.add(binding)
    record_audit_log(
        db,
        actor_user_id=actor.id,
        action_type="app_package.binding.create",
        target_type="app_package",
        target_id=str(app_package_id),
        payload=payload.model_dump(mode="json"),
    )
    db.commit()
    db.refresh(binding)
    return binding


def update_binding(
    db: Session,
    *,
    actor: User,
    binding_id: int,
    payload: schemas.AppPackageSiteBindingUpdateRequest,
) -> AppPackageSiteBinding:
    if actor.role != "super_user":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="forbidden")

    binding = _get_binding_or_404(db, binding_id=binding_id)
    _validate_binding_overlap(
        db,
        site_id=binding.site_id,
        start_date=payload.effective_start_date,
        end_date=payload.effective_end_date,
        exclude_binding_id=binding.id,
    )
    binding.effective_start_date = payload.effective_start_date
    binding.effective_end_date = payload.effective_end_date
    binding.status = payload.status
    db.add(binding)
    record_audit_log(
        db,
        actor_user_id=actor.id,
        action_type="app_package.binding.update",
        target_type="binding",
        target_id=str(binding.id),
        payload=payload.model_dump(mode="json"),
    )
    db.commit()
    db.refresh(binding)
    return binding


def delete_binding(db: Session, *, actor: User, binding_id: int) -> None:
    if actor.role != "super_user":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="forbidden")

    binding = _get_binding_or_404(db, binding_id=binding_id)
    record_audit_log(
        db,
        actor_user_id=actor.id,
        action_type="app_package.binding.delete",
        target_type="binding",
        target_id=str(binding.id),
        payload={
            "app_package_id": binding.app_package_id,
            "site_id": binding.site_id,
            "effective_start_date": binding.effective_start_date.isoformat(),
            "effective_end_date": binding.effective_end_date.isoformat() if binding.effective_end_date else None,
        },
    )
    db.delete(binding)
    db.commit()


def get_current_site_binding_map(db: Session, *, on_date: date) -> dict[int, AppPackageSiteBinding]:
    rows = (
        db.query(AppPackageSiteBinding)
        .filter(
            AppPackageSiteBinding.effective_start_date <= on_date,
            (AppPackageSiteBinding.effective_end_date.is_(None) | (AppPackageSiteBinding.effective_end_date >= on_date)),
        )
        .order_by(AppPackageSiteBinding.site_id.asc(), AppPackageSiteBinding.effective_start_date.desc(), AppPackageSiteBinding.id.desc())
        .all()
    )
    binding_map: dict[int, AppPackageSiteBinding] = {}
    for row in rows:
        binding_map.setdefault(row.site_id, row)
    return binding_map


def assign_app_package_permissions(
    db: Session,
    *,
    actor: User,
    target_user_id: int,
    app_package_ids: list[int],
) -> list[int]:
    target_user = users_service.get_user_or_404(db, actor=actor, user_id=target_user_id)
    if actor.role != "super_user":
        if actor.role != "admin" or target_user.role != "viewer" or target_user.parent_user_id != actor.id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="forbidden")
        allowed_ids = get_effective_app_package_ids(db, user=actor)
        if not set(app_package_ids).issubset(allowed_ids):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="app package outside admin scope")

    if target_user.parent_user_id is not None:
        parent = db.query(User).filter(User.id == target_user.parent_user_id).first()
        if parent is None:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="parent user not found")
        parent_ids = get_effective_app_package_ids(db, user=parent)
        if not set(app_package_ids).issubset(parent_ids):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="app package outside parent scope")

    db.query(UserAppPackagePermission).filter(UserAppPackagePermission.user_id == target_user.id).delete()
    db.add_all(
        [UserAppPackagePermission(user_id=target_user.id, app_package_id=app_package_id) for app_package_id in app_package_ids]
    )
    return app_package_ids
