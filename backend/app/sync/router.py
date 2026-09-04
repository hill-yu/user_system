from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth.dependencies import require_roles
from app.database import get_db
from app.models.user import User

from . import schemas, service


router = APIRouter(prefix="/api/v1/sync", tags=["sync"])


@router.post("/run", response_model=schemas.SyncJobResponse)
def run_sync(
    payload: schemas.SyncRunRequest,
    current_user: User = Depends(require_roles("super_user")),
    db: Session = Depends(get_db),
) -> schemas.SyncJobResponse:
    return service.run_sync(
        db,
        actor=current_user,
        start_date=payload.start_date,
        end_date=payload.end_date,
        sync_mode=payload.sync_mode,
        sync_resources=payload.sync_resources,
        sync_reports=payload.sync_reports,
        node_ids=payload.node_ids,
        report_scope=payload.report_scope,
    )


@router.post(
    "/authoritative-daily/run",
    response_model=schemas.AuthoritativeDailyRunResponse,
)
def run_authoritative_daily_sync(
    payload: schemas.AuthoritativeDailyRunRequest,
    current_user: User = Depends(require_roles("super_user")),
    db: Session = Depends(get_db),
) -> schemas.AuthoritativeDailyRunResponse:
    return schemas.AuthoritativeDailyRunResponse.model_validate(
        service.run_authoritative_daily_sync(
            db,
            actor=current_user,
            node_id=payload.node_id,
            report_date=payload.report_date,
            skip_existing=payload.skip_existing,
        )
    )


@router.get("/jobs", response_model=schemas.SyncJobListResponse)
def list_sync_jobs(
    current_user: User = Depends(require_roles("super_user")),
    db: Session = Depends(get_db),
) -> schemas.SyncJobListResponse:
    return schemas.SyncJobListResponse(items=service.list_sync_jobs(db))


@router.get("/jobs/{job_id}", response_model=schemas.SyncJobDetailResponse)
def get_sync_job(
    job_id: int,
    current_user: User = Depends(require_roles("super_user")),
    db: Session = Depends(get_db),
) -> schemas.SyncJobDetailResponse:
    job = service.get_sync_job_or_404(db, job_id=job_id)
    items = service.list_sync_job_items(db, job_id=job_id)
    return schemas.SyncJobDetailResponse.model_validate(
        {
            "id": job.id,
            "triggered_by_user_id": job.triggered_by_user_id,
            "sync_type": job.sync_type,
            "start_date": job.start_date,
            "end_date": job.end_date,
            "status": job.status,
            "error_message": job.error_message,
            "started_at": job.started_at,
            "finished_at": job.finished_at,
            "created_at": job.created_at,
            "items": items,
        }
    )
