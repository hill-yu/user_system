from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.auth.dependencies import require_roles
from app.database import get_db
from app.models.user import User

from . import schemas, service


router = APIRouter(prefix="/api/v1/reports", tags=["reports"])


@router.get("/overview", response_model=schemas.PublicOverviewReportResponse)
def overview(
    start_date: date = Query(...),
    end_date: date = Query(...),
    display_currency: str | None = Query(default=None),
    timezone: str | None = Query(default=None),
    current_user: User = Depends(require_roles("super_user", "admin", "viewer")),
    db: Session = Depends(get_db),
) -> schemas.PublicOverviewReportResponse:
    return service.get_overview_report(
        db,
        user=current_user,
        start_date=start_date,
        end_date=end_date,
        display_currency=display_currency,
        timezone_name=timezone,
    )


@router.get("/account-daily", response_model=schemas.PublicAccountDailyReportListResponse)
def account_daily(
    start_date: date = Query(...),
    end_date: date = Query(...),
    account_id: int | None = Query(default=None),
    display_currency: str | None = Query(default=None),
    timezone: str | None = Query(default=None),
    current_user: User = Depends(require_roles("super_user", "admin", "viewer")),
    db: Session = Depends(get_db),
) -> schemas.PublicAccountDailyReportListResponse:
    return service.list_account_daily_reports(
        db,
        user=current_user,
        start_date=start_date,
        end_date=end_date,
        account_id=account_id,
        display_currency=display_currency,
        timezone_name=timezone,
    )


@router.get("/site-daily", response_model=schemas.PublicSiteDailyReportListResponse)
def site_daily(
    start_date: date = Query(...),
    end_date: date = Query(...),
    account_id: int | None = Query(default=None),
    site_id: int | None = Query(default=None),
    display_currency: str | None = Query(default=None),
    timezone: str | None = Query(default=None),
    current_user: User = Depends(require_roles("super_user", "admin", "viewer")),
    db: Session = Depends(get_db),
) -> schemas.PublicSiteDailyReportListResponse:
    return service.list_site_daily_reports(
        db,
        user=current_user,
        start_date=start_date,
        end_date=end_date,
        account_id=account_id,
        site_id=site_id,
        display_currency=display_currency,
        timezone_name=timezone,
    )


@router.get("/app-package-daily", response_model=schemas.PublicAppPackageDailyReportListResponse)
def app_package_daily(
    start_date: date = Query(...),
    end_date: date = Query(...),
    app_package_id: int | None = Query(default=None),
    display_currency: str | None = Query(default=None),
    timezone: str | None = Query(default=None),
    current_user: User = Depends(require_roles("super_user", "admin", "viewer")),
    db: Session = Depends(get_db),
) -> schemas.PublicAppPackageDailyReportListResponse:
    return service.list_app_package_daily_reports(
        db,
        user=current_user,
        start_date=start_date,
        end_date=end_date,
        app_package_id=app_package_id,
        display_currency=display_currency,
        timezone_name=timezone,
    )


@router.get("/link-daily", response_model=schemas.LinkDailyReportListResponse)
def link_daily(
    start_date: date = Query(...),
    end_date: date = Query(...),
    current_user: User = Depends(require_roles("super_user", "admin", "viewer")),
    db: Session = Depends(get_db),
) -> schemas.LinkDailyReportListResponse:
    return schemas.LinkDailyReportListResponse(
        items=service.list_link_daily_reports(db, user=current_user, start_date=start_date, end_date=end_date)
    )
