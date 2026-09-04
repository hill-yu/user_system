from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.account_daily_dimension_report import AccountDailyDimensionReport
from app.models.account_hourly_report import AccountHourlyReport
from app.models.managed_account import ManagedAccount
from app.models.managed_site import ManagedSite
from app.models.site_daily_dimension_report import SiteDailyDimensionReport
from app.models.site_hourly_report import SiteHourlyReport
from app.models.user import User
from app.permissions.service import FULL_ACCESS_RATIO, get_effective_site_permissions


AVAILABLE_FROM = date(2026, 8, 2)
ZERO = Decimal("0")
MONEY_QUANTUM = Decimal("0.000001")
RATE_QUANTUM = Decimal("0.000000001")


def _validate_range(start_date: date, end_date: date) -> None:
    if start_date > end_date or end_date - start_date > timedelta(days=30):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="dimension report range must contain between 1 and 31 days",
        )


def _validate_hourly_range(start_date: date, end_date: date, timezone_name: str) -> ZoneInfo:
    if start_date > end_date or end_date - start_date > timedelta(days=6):
        raise HTTPException(status_code=422, detail="hourly dimension range must contain between 1 and 7 days")
    try:
        return ZoneInfo(timezone_name)
    except ZoneInfoNotFoundError as exc:
        raise HTTPException(status_code=422, detail="invalid report timezone") from exc


def _page(items: list[dict[str, object]], page: int, page_size: int) -> dict[str, object]:
    start = (page - 1) * page_size
    return {"items": items[start:start + page_size], "page": page, "page_size": page_size, "total": len(items)}


def _utc_window(start_date: date, end_date: date, tz: ZoneInfo) -> tuple[datetime, datetime]:
    return (
        datetime.combine(start_date, time.min, tzinfo=tz).astimezone(timezone.utc),
        datetime.combine(end_date + timedelta(days=1), time.min, tzinfo=tz).astimezone(timezone.utc),
    )


def _as_utc(value: datetime) -> datetime:
    return (value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value).astimezone(timezone.utc)


def _rate(numerator: int, denominator: int) -> Decimal:
    if denominator <= 0:
        return ZERO.quantize(RATE_QUANTUM)
    return (Decimal(numerator) / Decimal(denominator)).quantize(RATE_QUANTUM)


def _ecpm(revenue: Decimal, impressions: int) -> Decimal:
    if impressions <= 0:
        return ZERO.quantize(MONEY_QUANTUM)
    return (revenue * Decimal("1000") / Decimal(impressions)).quantize(MONEY_QUANTUM)


def _row_payload(
    row: AccountDailyDimensionReport | SiteDailyDimensionReport,
    *,
    account: ManagedAccount,
    site: ManagedSite | None,
    settlement_ratio: Decimal = Decimal("1"),
) -> dict[str, object]:
    requests = row.requests
    responses = row.responses_served
    impressions = row.impressions
    clicks = row.clicks
    revenue = (row.revenue * settlement_ratio).quantize(MONEY_QUANTUM)
    return {
        "account_id": account.id,
        "account_name": account.account_name,
        "site_id": site.id if site is not None else None,
        "site_name": site.site_name if site is not None else None,
        "report_date": row.report_date,
        "ad_country_code": row.ad_country_code,
        "ad_country_name": row.ad_country_name,
        "ad_slot_id": row.ad_slot_id,
        "ad_slot_name": row.ad_slot_name,
        "requests": requests,
        "responses_served": responses,
        "impressions": impressions,
        "clicks": clicks,
        "revenue": revenue,
        "ecpm": _ecpm(revenue, impressions),
        "coverage_rate": _rate(responses, requests),
        "click_through_rate": _rate(clicks, impressions),
        "impression_rate": _rate(impressions, responses),
        "coverage_hours": row.coverage_hours,
        "expected_hours": row.expected_hours,
        "is_complete": row.is_complete,
        "currency": (account.currency or "USD").upper(),
        "data_source": row.source_kind,
    }


def list_account_daily_dimensions(
    db: Session,
    *,
    user: User,
    start_date: date,
    end_date: date,
    account_id: int | None,
    ad_country_code: str | None,
    ad_slot_id: str | None,
    page: int = 1,
    page_size: int = 50,
) -> dict[str, object]:
    _validate_range(start_date, end_date)
    if end_date < AVAILABLE_FROM:
        return {**_page([], page, page_size), "dimension_data_available": False, "available_from": AVAILABLE_FROM}

    if user.role != "super_user":
        site_result = list_site_daily_dimensions(
            db,
            user=user,
            start_date=start_date,
            end_date=end_date,
            account_id=account_id,
            site_id=None,
            ad_country_code=ad_country_code,
            ad_slot_id=ad_slot_id,
            page=1,
            page_size=1_000_000_000,
        )
        grouped: dict[tuple[object, ...], dict[str, object]] = {}
        for row in site_result["items"]:
            key = (
                row["account_id"], row["report_date"], row["ad_country_code"], row["ad_slot_id"], row["data_source"]
            )
            if key not in grouped:
                grouped[key] = {**row, "site_id": None, "site_name": None}
                continue
            current = grouped[key]
            for metric in ("requests", "responses_served", "impressions", "clicks"):
                current[metric] = int(current[metric]) + int(row[metric])
            current["revenue"] = Decimal(str(current["revenue"])) + Decimal(str(row["revenue"]))
            current["coverage_hours"] = max(int(current["coverage_hours"]), int(row["coverage_hours"]))
            current["expected_hours"] = max(int(current["expected_hours"]), int(row["expected_hours"]))
        for current in grouped.values():
            current["revenue"] = Decimal(str(current["revenue"])).quantize(MONEY_QUANTUM)
            current["coverage_rate"] = _rate(int(current["responses_served"]), int(current["requests"]))
            current["click_through_rate"] = _rate(int(current["clicks"]), int(current["impressions"]))
            current["impression_rate"] = _rate(int(current["impressions"]), int(current["responses_served"]))
            current["ecpm"] = _ecpm(Decimal(str(current["revenue"])), int(current["impressions"]))
        result = _page(list(grouped.values()), page, page_size)
        return {**result, "dimension_data_available": site_result["dimension_data_available"], "available_from": AVAILABLE_FROM}

    query = db.query(AccountDailyDimensionReport).filter(
        AccountDailyDimensionReport.report_date >= start_date,
        AccountDailyDimensionReport.report_date <= end_date,
    )
    if account_id is not None:
        query = query.filter(AccountDailyDimensionReport.account_id == account_id)
    if ad_country_code:
        query = query.filter(AccountDailyDimensionReport.ad_country_code == ad_country_code)
    if ad_slot_id:
        query = query.filter(AccountDailyDimensionReport.ad_slot_id == ad_slot_id)
    rows = query.order_by(AccountDailyDimensionReport.report_date, AccountDailyDimensionReport.account_id).all()
    accounts = {row.id: row for row in db.query(ManagedAccount).filter(ManagedAccount.id.in_({r.account_id for r in rows})).all()}
    return {
        **_page([_row_payload(row, account=accounts[row.account_id], site=None) for row in rows], page, page_size),
        "dimension_data_available": end_date >= AVAILABLE_FROM,
        "available_from": AVAILABLE_FROM,
    }


def list_site_daily_dimensions(
    db: Session,
    *,
    user: User,
    start_date: date,
    end_date: date,
    account_id: int | None,
    site_id: int | None,
    ad_country_code: str | None,
    ad_slot_id: str | None,
    page: int = 1,
    page_size: int = 50,
) -> dict[str, object]:
    _validate_range(start_date, end_date)
    if end_date < AVAILABLE_FROM:
        return {**_page([], page, page_size), "dimension_data_available": False, "available_from": AVAILABLE_FROM}
    permissions = (
        {row.id: FULL_ACCESS_RATIO for row in db.query(ManagedSite).all()}
        if user.role == "super_user"
        else get_effective_site_permissions(db, user=user)
    )
    if not permissions:
        return {**_page([], page, page_size), "dimension_data_available": True, "available_from": AVAILABLE_FROM}
    query = db.query(SiteDailyDimensionReport).filter(
        SiteDailyDimensionReport.site_id.in_(permissions),
        SiteDailyDimensionReport.report_date >= start_date,
        SiteDailyDimensionReport.report_date <= end_date,
    )
    if account_id is not None:
        query = query.filter(SiteDailyDimensionReport.account_id == account_id)
    if site_id is not None:
        query = query.filter(SiteDailyDimensionReport.site_id == site_id)
    if ad_country_code:
        query = query.filter(SiteDailyDimensionReport.ad_country_code == ad_country_code)
    if ad_slot_id:
        query = query.filter(SiteDailyDimensionReport.ad_slot_id == ad_slot_id)
    rows = query.order_by(SiteDailyDimensionReport.report_date, SiteDailyDimensionReport.site_id).all()
    account_ids = {row.account_id for row in rows}
    site_ids = {row.site_id for row in rows}
    accounts = {row.id: row for row in db.query(ManagedAccount).filter(ManagedAccount.id.in_(account_ids)).all()}
    sites = {row.id: row for row in db.query(ManagedSite).filter(ManagedSite.id.in_(site_ids)).all()}
    items = []
    for row in rows:
        settlement_ratio, _revenue_share_ratio = permissions[row.site_id]
        items.append(
            _row_payload(
                row,
                account=accounts[row.account_id],
                site=sites[row.site_id],
                settlement_ratio=settlement_ratio,
            )
        )
    return {**_page(items, page, page_size), "dimension_data_available": True, "available_from": AVAILABLE_FROM}


def _hourly_payload(
    row: AccountHourlyReport | SiteHourlyReport,
    *,
    account: ManagedAccount,
    site: ManagedSite | None,
    report_timezone: str,
    settlement_ratio: Decimal = Decimal("1"),
) -> dict[str, object]:
    report_time_utc = _as_utc(row.report_time_utc)
    revenue = (Decimal(row.revenue) * settlement_ratio).quantize(MONEY_QUANTUM)
    return {
        "account_id": account.id, "account_name": account.account_name,
        "site_id": site.id if site else None, "site_name": site.site_name if site else None,
        "report_time_utc": report_time_utc,
        "display_time": report_time_utc.astimezone(ZoneInfo(report_timezone)),
        "report_timezone": report_timezone, "source_timezone": row.source_timezone,
        "ad_country_code": row.ad_country_code, "ad_country_name": row.ad_country_name,
        "ad_slot_id": row.ad_slot_id, "ad_slot_name": row.ad_slot_name,
        "requests": row.requests, "responses_served": row.responses_served,
        "impressions": row.impressions, "clicks": row.clicks, "revenue": revenue,
        "ecpm": _ecpm(revenue, row.impressions),
        "coverage_rate": _rate(row.responses_served, row.requests),
        "click_through_rate": _rate(row.clicks, row.impressions),
        "impression_rate": _rate(row.impressions, row.responses_served),
        "currency": (account.currency or "USD").upper(), "data_source": "hourly",
    }


def list_site_hourly_dimensions(
    db: Session, *, user: User, start_date: date, end_date: date, report_timezone: str,
    account_id: int | None, site_id: int | None, ad_country_code: str | None,
    ad_slot_id: str | None, page: int = 1, page_size: int = 50,
) -> dict[str, object]:
    tz = _validate_hourly_range(start_date, end_date, report_timezone)
    window_start, window_end = _utc_window(start_date, end_date, tz)
    if end_date < AVAILABLE_FROM:
        return {**_page([], page, page_size), "dimension_data_available": False, "available_from": AVAILABLE_FROM}
    permissions = ({row.id: FULL_ACCESS_RATIO for row in db.query(ManagedSite).all()}
                   if user.role == "super_user" else get_effective_site_permissions(db, user=user))
    if not permissions:
        return {**_page([], page, page_size), "dimension_data_available": True, "available_from": AVAILABLE_FROM}
    query = db.query(SiteHourlyReport).filter(
        SiteHourlyReport.site_id.in_(permissions), SiteHourlyReport.report_time_utc >= window_start,
        SiteHourlyReport.report_time_utc < window_end,
    )
    if account_id is not None: query = query.filter(SiteHourlyReport.account_id == account_id)
    if site_id is not None: query = query.filter(SiteHourlyReport.site_id == site_id)
    if ad_country_code: query = query.filter(SiteHourlyReport.ad_country_code == ad_country_code)
    if ad_slot_id: query = query.filter(SiteHourlyReport.ad_slot_id == ad_slot_id)
    rows = query.order_by(SiteHourlyReport.report_time_utc, SiteHourlyReport.site_id, SiteHourlyReport.id).all()
    account_ids = {row.account_id for row in rows}; site_ids = {row.site_id for row in rows}
    accounts = {row.id: row for row in db.query(ManagedAccount).filter(ManagedAccount.id.in_(account_ids)).all()}
    sites = {row.id: row for row in db.query(ManagedSite).filter(ManagedSite.id.in_(site_ids)).all()}
    items = [_hourly_payload(row, account=accounts[row.account_id], site=sites[row.site_id],
              report_timezone=report_timezone, settlement_ratio=permissions[row.site_id][0]) for row in rows]
    return {**_page(items, page, page_size), "dimension_data_available": True, "available_from": AVAILABLE_FROM}


def list_account_hourly_dimensions(
    db: Session, *, user: User, start_date: date, end_date: date, report_timezone: str,
    account_id: int | None, ad_country_code: str | None, ad_slot_id: str | None,
    page: int = 1, page_size: int = 50,
) -> dict[str, object]:
    tz = _validate_hourly_range(start_date, end_date, report_timezone)
    window_start, window_end = _utc_window(start_date, end_date, tz)
    if end_date < AVAILABLE_FROM:
        return {**_page([], page, page_size), "dimension_data_available": False, "available_from": AVAILABLE_FROM}
    if user.role != "super_user":
        site_result = list_site_hourly_dimensions(
            db, user=user, start_date=start_date, end_date=end_date, report_timezone=report_timezone,
            account_id=account_id, site_id=None, ad_country_code=ad_country_code, ad_slot_id=ad_slot_id,
            page=1, page_size=1_000_000_000,
        )
        grouped: dict[tuple[object, ...], dict[str, object]] = {}
        for row in site_result["items"]:
            key = (row["account_id"], row["report_time_utc"], row["ad_country_code"], row["ad_slot_id"])
            if key not in grouped:
                grouped[key] = {**row, "site_id": None, "site_name": None}
                continue
            current = grouped[key]
            for metric in ("requests", "responses_served", "impressions", "clicks"):
                current[metric] = int(current[metric]) + int(row[metric])
            current["revenue"] = Decimal(str(current["revenue"])) + Decimal(str(row["revenue"]))
        for current in grouped.values():
            current["revenue"] = Decimal(str(current["revenue"])).quantize(MONEY_QUANTUM)
            current["ecpm"] = _ecpm(current["revenue"], int(current["impressions"]))
            current["coverage_rate"] = _rate(int(current["responses_served"]), int(current["requests"]))
            current["click_through_rate"] = _rate(int(current["clicks"]), int(current["impressions"]))
            current["impression_rate"] = _rate(int(current["impressions"]), int(current["responses_served"]))
        return {**_page(list(grouped.values()), page, page_size), "dimension_data_available": True, "available_from": AVAILABLE_FROM}
    query = db.query(AccountHourlyReport).filter(
        AccountHourlyReport.report_time_utc >= window_start, AccountHourlyReport.report_time_utc < window_end)
    if account_id is not None: query = query.filter(AccountHourlyReport.account_id == account_id)
    if ad_country_code: query = query.filter(AccountHourlyReport.ad_country_code == ad_country_code)
    if ad_slot_id: query = query.filter(AccountHourlyReport.ad_slot_id == ad_slot_id)
    rows = query.order_by(AccountHourlyReport.report_time_utc, AccountHourlyReport.account_id, AccountHourlyReport.id).all()
    accounts = {row.id: row for row in db.query(ManagedAccount).filter(ManagedAccount.id.in_({r.account_id for r in rows})).all()}
    items = [_hourly_payload(row, account=accounts[row.account_id], site=None, report_timezone=report_timezone) for row in rows]
    return {**_page(items, page, page_size), "dimension_data_available": True, "available_from": AVAILABLE_FROM}
