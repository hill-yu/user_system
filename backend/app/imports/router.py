from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import InvalidOperation
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.auth.dependencies import require_roles
from app.database import get_db
from app.config import get_settings
from app.models.import_batch import ImportBatch
from app.models.managed_site import ManagedSite
from app.models.sync_job import SyncJob
from app.models.user import User
from app.permissions.service import get_effective_site_permissions

from . import schemas, service
from .nowmobi import NowmobiClient, preview_nowmobi_range
from .tag_ad import TagAdClient, auto_sync_tag_ad_today, preview_tag_ad_range
from .datamanager_magikgames import (
    DataManagerClient,
    auto_sync_datamanager_today,
    backfill_datamanager_range,
)


router = APIRouter(prefix="/api/v1/imports", tags=["imports"])


def _datamanager_client():
    settings = get_settings()
    if not settings.datamanager_magikgames_auto_sync_enabled:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="DataManager automatic import is disabled",
        )
    api_key = settings.datamanager_magikgames_api_key.get_secret_value()
    if not api_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="DataManager integration is not configured",
        )
    return DataManagerClient(
        base_url=settings.datamanager_magikgames_api_base_url,
        api_key=api_key,
    )


@router.post(
    "/datamanager-magikgames/auto-sync",
    response_model=schemas.DataManagerSyncResponse,
)
def auto_sync_datamanager_magikgames(
    current_user: User = Depends(require_roles("super_user")),
    db: Session = Depends(get_db),
) -> schemas.DataManagerSyncResponse:
    client = _datamanager_client()
    job = SyncJob(
        triggered_by_user_id=current_user.id,
        sync_type="datamanager_magikgames_auto_import",
        status="running",
        started_at=datetime.now(timezone.utc),
    )
    db.add(job)
    db.commit()
    try:
        result = auto_sync_datamanager_today(
            db, actor_user_id=current_user.id, client=client
        )
    except (RuntimeError, ValueError, KeyError, TypeError, AttributeError, InvalidOperation) as exc:
        db.rollback()
        job.status = "failed"
        job.error_message = "DataManager automatic import failed"
        job.finished_at = datetime.now(timezone.utc)
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="DataManager automatic import failed",
        ) from exc
    job.status = "success"
    job.start_date = job.end_date = date.fromisoformat(result.report_date)
    job.finished_at = datetime.now(timezone.utc)
    db.commit()
    return schemas.DataManagerSyncResponse(
        status=result.status,
        report_date=date.fromisoformat(result.report_date),
        batch_id=result.batch_id,
        row_count=result.row_count,
    )


@router.post(
    "/datamanager-magikgames/backfill",
    response_model=schemas.DataManagerBackfillResponse,
)
def backfill_datamanager_magikgames(
    payload: schemas.DataManagerBackfillRequest,
    current_user: User = Depends(require_roles("super_user")),
    db: Session = Depends(get_db),
) -> schemas.DataManagerBackfillResponse:
    delta = (payload.end_date - payload.start_date).days
    if delta < 0 or delta > 6:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="date range must be between one and seven days",
        )
    client = _datamanager_client()
    job = SyncJob(
        triggered_by_user_id=current_user.id,
        sync_type="datamanager_magikgames_backfill",
        start_date=payload.start_date,
        end_date=payload.end_date,
        status="running",
        started_at=datetime.now(timezone.utc),
    )
    db.add(job)
    db.commit()
    try:
        results = backfill_datamanager_range(
            db,
            actor_user_id=current_user.id,
            client=client,
            start_date=payload.start_date.isoformat(),
            end_date=payload.end_date.isoformat(),
        )
    except (RuntimeError, ValueError, KeyError, TypeError, AttributeError, InvalidOperation) as exc:
        db.rollback()
        job.status = "failed"
        job.error_message = "DataManager backfill failed"
        job.finished_at = datetime.now(timezone.utc)
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="DataManager backfill failed",
        ) from exc
    job.status = "success"
    job.finished_at = datetime.now(timezone.utc)
    db.commit()
    return schemas.DataManagerBackfillResponse(items=[
        schemas.DataManagerSyncResponse(
            status=item.status,
            report_date=date.fromisoformat(item.report_date),
            batch_id=item.batch_id,
            row_count=item.row_count,
        )
        for item in results
    ])


@router.post("/tag-ad/auto-sync", response_model=schemas.TagAdAutoSyncResponse)
def auto_sync_tag_ad(
    current_user: User = Depends(require_roles("super_user")),
    db: Session = Depends(get_db),
) -> schemas.TagAdAutoSyncResponse:
    settings = get_settings()
    if not settings.tag_ad_auto_sync_enabled:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Tag.ad automatic import is disabled")
    api_key = settings.tag_ad_api_key.get_secret_value()
    if not api_key:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Tag.ad integration is not configured")
    job = SyncJob(
        triggered_by_user_id=current_user.id, sync_type="tag_ad_auto_import", status="running",
        started_at=datetime.now(timezone.utc),
    )
    db.add(job)
    db.commit()
    try:
        result = auto_sync_tag_ad_today(
            db, actor_user_id=current_user.id,
            client=TagAdClient(base_url=settings.tag_ad_api_base_url, api_key=api_key),
        )
    except (RuntimeError, ValueError, KeyError, TypeError, AttributeError, InvalidOperation) as exc:
        job.status, job.error_message, job.finished_at = (
            "failed", "Tag.ad automatic import failed", datetime.now(timezone.utc)
        )
        db.commit()
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Tag.ad automatic import failed") from exc
    job.status, job.finished_at = "success", datetime.now(timezone.utc)
    job.start_date = job.end_date = date.fromisoformat(result.report_date)
    db.commit()
    return schemas.TagAdAutoSyncResponse(
        status=result.status, report_date=result.report_date,
        batch_id=result.batch_id, row_count=result.row_count,
    )


@router.post("/tag-ad/pull", response_model=schemas.TagAdPullResponse)
def pull_tag_ad(
    payload: schemas.TagAdPullRequest,
    current_user: User = Depends(require_roles("super_user")),
    db: Session = Depends(get_db),
) -> schemas.TagAdPullResponse:
    if (payload.end_date - payload.start_date).days < 0 or (payload.end_date - payload.start_date).days > 6:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="date range must be between one and seven days")
    settings = get_settings()
    api_key = settings.tag_ad_api_key.get_secret_value()
    job = SyncJob(
        triggered_by_user_id=current_user.id, sync_type="tag_ad_import",
        start_date=payload.start_date, end_date=payload.end_date, status="running",
        started_at=datetime.now(timezone.utc),
    )
    db.add(job)
    db.commit()
    if not api_key:
        job.status, job.error_message, job.finished_at = (
            "failed", "Tag.ad integration is not configured", datetime.now(timezone.utc)
        )
        db.commit()
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Tag.ad integration is not configured")
    client = TagAdClient(base_url=settings.tag_ad_api_base_url, api_key=api_key)
    try:
        results = preview_tag_ad_range(
            db, actor_user_id=current_user.id, client=client,
            start_date=payload.start_date.isoformat(), end_date=payload.end_date.isoformat(),
        )
    except (RuntimeError, ValueError, KeyError, TypeError, AttributeError, InvalidOperation) as exc:
        job.status, job.error_message, job.finished_at = "failed", "Tag.ad request failed", datetime.now(timezone.utc)
        db.commit()
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Tag.ad request failed") from exc
    job.status, job.finished_at = "success", datetime.now(timezone.utc)
    db.commit()
    return schemas.TagAdPullResponse(
        items=[schemas.ImportPreviewResponse(batch=batch, rows=rows) for batch, rows in results]
    )


@router.post("/nowmobi/pull", response_model=schemas.NowmobiPullResponse)
def pull_nowmobi(
    payload: schemas.NowmobiPullRequest,
    current_user: User = Depends(require_roles("super_user")),
    db: Session = Depends(get_db),
) -> schemas.NowmobiPullResponse:
    if (payload.end_date - payload.start_date).days < 0 or (payload.end_date - payload.start_date).days > 6:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="date range must be between one and seven days")
    settings = get_settings()
    api_key = settings.nowmobi_api_key.get_secret_value()
    job = SyncJob(triggered_by_user_id=current_user.id, sync_type="nowmobi_import", start_date=payload.start_date, end_date=payload.end_date, status="running", started_at=datetime.now(timezone.utc))
    db.add(job)
    db.commit()
    if not api_key or not settings.nowmobi_uid:
        job.status, job.error_message, job.finished_at = "failed", "Nowmobi integration is not configured", datetime.now(timezone.utc)
        db.commit()
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Nowmobi integration is not configured")
    client = NowmobiClient(base_url=settings.nowmobi_api_base_url, api_key=api_key, uid=settings.nowmobi_uid)
    try:
        results = preview_nowmobi_range(db, actor_user_id=current_user.id, client=client, start_date=payload.start_date.isoformat(), end_date=payload.end_date.isoformat(), source_currency=settings.nowmobi_source_currency)
    except (RuntimeError, ValueError, KeyError, TypeError, AttributeError, InvalidOperation) as exc:
        job.status, job.error_message, job.finished_at = "failed", "Nowmobi request failed", datetime.now(timezone.utc)
        db.commit()
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Nowmobi request failed") from exc
    job.status, job.finished_at = "success", datetime.now(timezone.utc)
    db.commit()
    return schemas.NowmobiPullResponse(
        items=[schemas.ImportPreviewResponse(batch=batch, rows=rows) for batch, rows in results]
    )


def _ensure_mapping_scope(db: Session, *, actor: User, mappings: dict[str, int]) -> None:
    if actor.role == "super_user":
        return
    permitted_site_ids = set(get_effective_site_permissions(db, user=actor))
    requested_site_ids = set(mappings.values())
    if not requested_site_ids.issubset(permitted_site_ids):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="mapped site outside user scope")


@router.post("/preview", response_model=schemas.ImportPreviewResponse)
def preview(
    payload: schemas.ImportPreviewRequest,
    current_user: User = Depends(require_roles("super_user", "admin")),
    db: Session = Depends(get_db),
) -> schemas.ImportPreviewResponse:
    _ensure_mapping_scope(db, actor=current_user, mappings=payload.mappings)
    allowed_site_ids = None if current_user.role == "super_user" else set(get_effective_site_permissions(db, user=current_user))
    batch, rows = service.preview_site_rows(
        db,
        actor_user_id=current_user.id,
        source_type=payload.source_type,
        source_key=payload.source_key,
        rows=[row.model_dump(mode="json") for row in payload.rows],
        mappings=payload.mappings,
        allowed_site_ids=allowed_site_ids,
    )
    return schemas.ImportPreviewResponse(batch=batch, rows=rows)


@router.post("/{batch_id}/confirm", response_model=schemas.ImportBatchRead)
def confirm(
    batch_id: int,
    current_user: User = Depends(require_roles("super_user")),
    db: Session = Depends(get_db),
) -> ImportBatch:
    return service.confirm_batch(db, batch_id=batch_id, actor_user_id=current_user.id)


@router.post("/{batch_id}/revert", response_model=schemas.ImportBatchRead)
def revert(
    batch_id: int,
    current_user: User = Depends(require_roles("super_user")),
    db: Session = Depends(get_db),
) -> ImportBatch:
    return service.revert_batch(db, batch_id=batch_id, actor_user_id=current_user.id)


@router.get("/history", response_model=schemas.ImportBatchListResponse)
def history(
    current_user: User = Depends(require_roles("super_user", "admin")),
    db: Session = Depends(get_db),
) -> schemas.ImportBatchListResponse:
    query = db.query(ImportBatch)
    if current_user.role != "super_user":
        query = query.filter(ImportBatch.actor_user_id == current_user.id)
    return schemas.ImportBatchListResponse(items=query.order_by(ImportBatch.id.desc()).all())
