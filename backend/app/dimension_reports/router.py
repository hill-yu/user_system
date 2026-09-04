from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.auth.dependencies import require_roles
from app.database import get_db
from app.models.user import User

from . import schemas, service


router = APIRouter(prefix="/api/v1/reports", tags=["dimension-reports"])


@router.get("/account-daily-dimensions", response_model=schemas.DailyDimensionListResponse)
def account_daily_dimensions(
    start_date: date = Query(...),
    end_date: date = Query(...),
    account_id: int | None = Query(default=None),
    ad_country_code: str | None = Query(default=None),
    ad_slot_id: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    current_user: User = Depends(require_roles("super_user", "admin", "viewer")),
    db: Session = Depends(get_db),
) -> schemas.DailyDimensionListResponse:
    return schemas.DailyDimensionListResponse.model_validate(
        service.list_account_daily_dimensions(
            db,
            user=current_user,
            start_date=start_date,
            end_date=end_date,
            account_id=account_id,
            ad_country_code=ad_country_code,
            ad_slot_id=ad_slot_id,
            page=page,
            page_size=page_size,
        )
    )


@router.get("/site-daily-dimensions", response_model=schemas.DailyDimensionListResponse)
def site_daily_dimensions(
    start_date: date = Query(...),
    end_date: date = Query(...),
    account_id: int | None = Query(default=None),
    site_id: int | None = Query(default=None),
    ad_country_code: str | None = Query(default=None),
    ad_slot_id: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    current_user: User = Depends(require_roles("super_user", "admin", "viewer")),
    db: Session = Depends(get_db),
) -> schemas.DailyDimensionListResponse:
    return schemas.DailyDimensionListResponse.model_validate(
        service.list_site_daily_dimensions(
            db,
            user=current_user,
            start_date=start_date,
            end_date=end_date,
            account_id=account_id,
            site_id=site_id,
            ad_country_code=ad_country_code,
            ad_slot_id=ad_slot_id,
            page=page,
            page_size=page_size,
        )
    )


@router.get("/account-hourly-dimensions", response_model=schemas.HourlyDimensionListResponse)
def account_hourly_dimensions(
    start_date: date = Query(...),
    end_date: date = Query(...),
    report_timezone: str = Query(default="UTC"),
    account_id: int | None = Query(default=None),
    ad_country_code: str | None = Query(default=None),
    ad_slot_id: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    current_user: User = Depends(require_roles("super_user", "admin", "viewer")),
    db: Session = Depends(get_db),
) -> schemas.HourlyDimensionListResponse:
    return schemas.HourlyDimensionListResponse.model_validate(
        service.list_account_hourly_dimensions(
            db, user=current_user, start_date=start_date, end_date=end_date,
            report_timezone=report_timezone, account_id=account_id,
            ad_country_code=ad_country_code, ad_slot_id=ad_slot_id,
            page=page, page_size=page_size,
        )
    )


@router.get("/site-hourly-dimensions", response_model=schemas.HourlyDimensionListResponse)
def site_hourly_dimensions(
    start_date: date = Query(...),
    end_date: date = Query(...),
    report_timezone: str = Query(default="UTC"),
    account_id: int | None = Query(default=None),
    site_id: int | None = Query(default=None),
    ad_country_code: str | None = Query(default=None),
    ad_slot_id: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    current_user: User = Depends(require_roles("super_user", "admin", "viewer")),
    db: Session = Depends(get_db),
) -> schemas.HourlyDimensionListResponse:
    return schemas.HourlyDimensionListResponse.model_validate(
        service.list_site_hourly_dimensions(
            db, user=current_user, start_date=start_date, end_date=end_date,
            report_timezone=report_timezone, account_id=account_id, site_id=site_id,
            ad_country_code=ad_country_code, ad_slot_id=ad_slot_id,
            page=page, page_size=page_size,
        )
    )
