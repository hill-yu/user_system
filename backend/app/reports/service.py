from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import HTTPException, status
from sqlalchemy import inspect
from sqlalchemy.orm import Session

from app.config import get_settings
from app.exchange_rates import convert_currency
from app.models.app_package import AppPackage
from app.models.app_package_site_binding import AppPackageSiteBinding
from app.models.account_daily_report import AccountDailyReport
from app.models.account_hourly_report import AccountHourlyReport
from app.models.link_daily_report import LinkDailyReport
from app.models.managed_account import ManagedAccount
from app.models.managed_link import ManagedLink
from app.models.managed_node import ManagedNode
from app.models.managed_site import ManagedSite
from app.models.site_daily_report import SiteDailyReport
from app.models.site_hourly_report import SiteHourlyReport
from app.models.user import User
from app.reports.effective_reports import effective_site_daily_reports
from app.app_packages.service import get_effective_app_package_ids
from app.permissions.service import get_effective_site_permissions

from . import schemas


def _quantize(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.000001"))


MID_PLATFORM_DAILY_SAFETY_DELTA = timedelta(0)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)



def _display_requests(row_requests: int, row_responses: int) -> int:
    """Return requests count for display. If requests is 0 but responses exist
    (daily fallback without requests field), use responses as a proxy."""
    if row_requests > 0:
        return row_requests
    return row_responses


def _ecpm_for(revenue: Decimal, impressions: int) -> Decimal:
    if impressions <= 0:
        return Decimal("0.000000")
    return _quantize((revenue * Decimal("1000")) / Decimal(impressions))


def _display_currency(display_currency: str | None, *, account: ManagedAccount | None = None) -> str:
    if display_currency:
        return display_currency.upper()
    if account is not None and account.display_currency:
        return account.display_currency.upper()
    return "USD"


def _zoneinfo_or_422(timezone_name: str | None) -> ZoneInfo:
    resolved_name = timezone_name or "UTC"
    try:
        return ZoneInfo(resolved_name)
    except ZoneInfoNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"invalid timezone: {resolved_name}",
        ) from exc


def _resolve_report_timezone(
    db: Session,
    *,
    requested_timezone: str | None,
    account_id: int | None = None,
    site_id: int | None = None,
) -> str:
    if requested_timezone:
        _zoneinfo_or_422(requested_timezone)
        return requested_timezone

    effective_account_id = account_id
    if effective_account_id is None and site_id is not None:
        site = db.query(ManagedSite).filter(ManagedSite.id == site_id).first()
        effective_account_id = site.account_id if site is not None else None

    if effective_account_id is None:
        return "UTC"

    account = db.query(ManagedAccount).filter(ManagedAccount.id == effective_account_id).first()
    if account is None:
        return "UTC"

    timezone_name = account.default_display_timezone or "UTC"
    _zoneinfo_or_422(timezone_name)
    return timezone_name


def _utc_window_for_local_dates(start_date: date, end_date: date, timezone_name: str) -> tuple[datetime, datetime]:
    tzinfo = _zoneinfo_or_422(timezone_name)
    start_local = datetime.combine(start_date, time.min, tzinfo=tzinfo)
    end_local = datetime.combine(end_date + timedelta(days=1), time.min, tzinfo=tzinfo)
    return start_local.astimezone(timezone.utc), end_local.astimezone(timezone.utc)


def _local_report_date(report_time_utc: datetime, timezone_name: str) -> date:
    utc_value = report_time_utc if report_time_utc.tzinfo is not None else report_time_utc.replace(tzinfo=timezone.utc)
    return utc_value.astimezone(_zoneinfo_or_422(timezone_name)).date()


def _authoritative_daily_ready_at(report_date: date, timezone_name: str) -> datetime:
    tzinfo = _zoneinfo_or_422(timezone_name)
    next_midnight_local = datetime.combine(report_date + timedelta(days=1), time.min, tzinfo=tzinfo)
    return next_midnight_local.astimezone(timezone.utc) + MID_PLATFORM_DAILY_SAFETY_DELTA


def _should_use_authoritative_daily(
    report_date: date,
    timezone_name: str,
    *,
    now: datetime | None = None,
) -> bool:
    effective_now = now or _utcnow()
    if effective_now.tzinfo is None:
        effective_now = effective_now.replace(tzinfo=timezone.utc)
    else:
        effective_now = effective_now.astimezone(timezone.utc)
    return effective_now >= _authoritative_daily_ready_at(report_date, timezone_name)


def _account_default_timezone(account: ManagedAccount | None) -> str:
    timezone_name = account.default_display_timezone if account is not None else None
    return timezone_name or "UTC"


def _should_prefer_daily_for_account(
    report_date: date,
    *,
    account: ManagedAccount | None,
    effective_timezone: str,
    now: datetime | None = None,
) -> bool:
    gray_node_keys = {
        key.strip()
        for key in get_settings().report_gray_node_keys.split(",")
        if key.strip()
    }
    if gray_node_keys and (account is None or account.external_account_key not in gray_node_keys):
        return False
    default_timezone = _account_default_timezone(account)
    requested_window = _utc_window_for_local_dates(report_date, report_date, effective_timezone)
    authoritative_window = _utc_window_for_local_dates(report_date, report_date, default_timezone)
    if requested_window != authoritative_window:
        return False
    return _should_use_authoritative_daily(report_date, default_timezone, now=now)


def _is_complete_daily_candidate(
    *,
    data_source: str,
    report_date: date,
    account: ManagedAccount | None,
    effective_timezone: str,
    now: datetime,
) -> bool:
    """Whether a daily candidate represents the complete requested business day."""
    if data_source != "mid_platform":
        return True
    return _should_prefer_daily_for_account(
        report_date,
        account=account,
        effective_timezone=effective_timezone,
        now=now,
    )


def _hourly_row_source_currency(row: AccountHourlyReport | SiteHourlyReport, accounts: dict[int, ManagedAccount]) -> str:
    account = accounts.get(row.account_id)
    if account is not None and account.currency:
        return account.currency.upper()
    if getattr(row, "currency", None):
        return str(row.currency).upper()
    return "USD"


def _table_has_columns(db: Session, table_name: str, required: set[str]) -> bool:
    inspector = inspect(db.bind)
    try:
        columns = {column["name"] for column in inspector.get_columns(table_name)}
    except Exception:
        return False
    return required.issubset(columns)


def _account_hourly_available(db: Session) -> bool:
    return _table_has_columns(
        db,
        "account_hourly_reports",
        {"report_time_utc", "ad_country_code", "ad_slot_id", "currency"},
    )


def _site_hourly_available(db: Session) -> bool:
    return _table_has_columns(
        db,
        "site_hourly_reports",
        {"report_time_utc", "ad_country_code", "ad_slot_id", "currency"},
    )


def _link_count_for_range(db: Session, *, start_date: date, end_date: date) -> int:
    rows = (
        db.query(LinkDailyReport.link_id)
        .filter(LinkDailyReport.report_date >= start_date, LinkDailyReport.report_date <= end_date)
        .distinct()
        .all()
    )
    return len(rows)


def get_overview_report(
    db: Session,
    *,
    user: User,
    start_date: date,
    end_date: date,
    display_currency: str | None = None,
    timezone_name: str | None = None,
) -> schemas.OverviewReportResponse:
    target_currency = _display_currency(display_currency)
    effective_timezone = _resolve_report_timezone(db, requested_timezone=timezone_name)
    site_report = list_site_daily_reports(
        db,
        user=user,
        start_date=start_date,
        end_date=end_date,
        display_currency=target_currency,
        timezone_name=effective_timezone,
    )
    account_ids = {row.account_id for row in site_report.items}
    site_ids = {row.site_id for row in site_report.items}
    requests = sum(row.requests for row in site_report.items)
    responses_served = sum(row.responses_served for row in site_report.items)
    impressions = sum(row.impressions for row in site_report.items)
    clicks = sum(row.clicks for row in site_report.items)
    revenue = _quantize(sum(row.revenue for row in site_report.items))
    share_revenue = _quantize(sum(row.share_revenue for row in site_report.items))
    sources = sorted({source for row in site_report.items for source in row.data_sources})
    batch_ids = sorted({batch_id for row in site_report.items for batch_id in row.import_batch_ids})
    link_count = 0
    if user.role == "super_user":
        link_count = _link_count_for_range(db, start_date=start_date, end_date=end_date)
    return schemas.OverviewReportResponse(
        account_count=len(account_ids),
        site_count=len(site_ids),
        link_count=link_count,
        requests=requests,
        responses_served=responses_served,
        impressions=impressions,
        clicks=clicks,
        revenue=revenue,
        ecpm=_ecpm_for(revenue, impressions),
        share_revenue=share_revenue,
        currency=target_currency,
        timezone=effective_timezone,
        data_sources=sources,
        import_batch_ids=batch_ids,
    )


def list_account_daily_reports(
    db: Session,
    *,
    user: User,
    start_date: date,
    end_date: date,
    account_id: int | None = None,
    display_currency: str | None = None,
    timezone_name: str | None = None,
) -> schemas.AccountDailyReportListResponse:
    accounts = {row.id: row for row in db.query(ManagedAccount).all()}
    target_currency = _display_currency(
        display_currency,
        account=accounts.get(account_id) if account_id is not None else None,
    )
    effective_timezone = _resolve_report_timezone(
        db,
        requested_timezone=timezone_name,
        account_id=account_id,
    )
    utc_start, utc_end = _utc_window_for_local_dates(start_date, end_date, effective_timezone)
    now = _utcnow()

    account_hourly_rows: list[AccountHourlyReport] = []
    if _account_hourly_available(db):
        query = db.query(AccountHourlyReport).filter(
            AccountHourlyReport.report_time_utc >= utc_start,
            AccountHourlyReport.report_time_utc < utc_end,
        )
        if account_id is not None:
            query = query.filter(AccountHourlyReport.account_id == account_id)
        account_hourly_rows = query.order_by(AccountHourlyReport.report_time_utc.desc(), AccountHourlyReport.account_id.asc()).all()

    account_daily_rows = (
        db.query(AccountDailyReport)
        .filter(
            AccountDailyReport.report_date >= start_date,
            AccountDailyReport.report_date <= end_date,
            AccountDailyReport.is_finalized.is_(True),
        )
        .filter(AccountDailyReport.account_id == account_id if account_id is not None else True)
        .order_by(AccountDailyReport.report_date.desc(), AccountDailyReport.account_id.asc())
        .all()
    )

    grouped_hourly: dict[tuple[int, date], dict[str, object]] = defaultdict(
        lambda: {
            "requests": 0,
            "responses_served": 0,
            "impressions": 0,
            "clicks": 0,
            "revenue": Decimal("0"),
            "share_revenue": Decimal("0"), "sources": set(), "batches": set(),
            "share_revenue": Decimal("0"),
        }
    )
    for row in account_hourly_rows:
        local_date = _local_report_date(row.report_time_utc, effective_timezone)
        key = (row.account_id, local_date)
        grouped_hourly[key]["requests"] += row.requests
        grouped_hourly[key]["responses_served"] += row.responses_served
        grouped_hourly[key]["impressions"] += row.impressions
        grouped_hourly[key]["clicks"] += row.clicks
        converted_revenue = convert_currency(
            _quantize(Decimal(row.revenue)),
            _hourly_row_source_currency(row, accounts),
            target_currency,
        )
        grouped_hourly[key]["revenue"] += converted_revenue
        grouped_hourly[key]["share_revenue"] += converted_revenue

    grouped_daily: dict[tuple[int, date], AccountDailyReport] = {
        (row.account_id, row.report_date): row for row in account_daily_rows
    }

    # Imported reports only exist at site granularity. When selected site/day
    # rows are available, use the same source-selection path for super users
    # as for delegated users (with the super user's 1:1 ratios).
    if user.role == "super_user":
        selected_sites = list_site_daily_reports(
            db, user=user, start_date=start_date, end_date=end_date, account_id=account_id,
            display_currency=target_currency, timezone_name=effective_timezone,
        )
        if selected_sites.items:
            selected_accounts: dict[tuple[int, date], dict[str, object]] = defaultdict(
                lambda: {"requests": 0, "responses_served": 0, "impressions": 0, "clicks": 0,
                         "revenue": Decimal("0"), "share_revenue": Decimal("0"), "sources": set(), "batches": set()}
            )
            for row in selected_sites.items:
                payload = selected_accounts[(row.account_id, row.report_date)]
                for field in ("requests", "responses_served", "impressions", "clicks", "revenue", "share_revenue"):
                    payload[field] += getattr(row, field)
                payload["sources"].update(row.data_sources or ([row.data_source] if row.data_source else []))
                payload["batches"].update(row.import_batch_ids or ([row.import_batch_id] if row.import_batch_id is not None else []))
            items = []
            for (row_account_id, report_date), payload in sorted(selected_accounts.items(), key=lambda item: (item[0][1], item[0][0]), reverse=True):
                account = accounts[row_account_id]
                revenue = _quantize(payload["revenue"])
                sources = sorted(payload["sources"])
                items.append(schemas.AccountDailyReportRow(
                    account_id=row_account_id, external_account_key=account.external_account_key, account_name=account.account_name,
                    report_date=report_date, requests=_display_requests(int(payload["requests"]), int(payload["responses_served"])),
                    responses_served=int(payload["responses_served"]), impressions=int(payload["impressions"]), clicks=int(payload["clicks"]),
                    revenue=revenue, ecpm=_ecpm_for(revenue, int(payload["impressions"])), share_revenue=_quantize(payload["share_revenue"]),
                    currency=target_currency, data_source=sources[0] if len(sources) == 1 else "mixed",
                    data_sources=sources, import_batch_ids=sorted(payload["batches"]),
                ))
            return schemas.AccountDailyReportListResponse(items=items, timezone=effective_timezone)

    if user.role == "super_user":
        result_by_key: dict[tuple[int, date], schemas.AccountDailyReportRow] = {}
        for key, row in grouped_daily.items():
            acct = accounts[row.account_id]
            source_currency = acct.currency if acct else "USD"
            rev = convert_currency(_quantize(Decimal(row.revenue)), source_currency, target_currency)
            ecpm_val = convert_currency(_quantize(Decimal(row.ecpm)), source_currency, target_currency)
            share = convert_currency(_quantize(Decimal(row.revenue)), source_currency, target_currency)
            result_by_key[key] = schemas.AccountDailyReportRow(
                account_id=row.account_id,
                external_account_key=acct.external_account_key,
                account_name=acct.account_name,
                report_date=row.report_date,
                requests=row.requests if row.requests > 0 else row.responses_served,
                responses_served=row.responses_served,
                impressions=row.impressions,
                clicks=row.clicks,
                revenue=rev,
                ecpm=ecpm_val,
                share_revenue=share,
                currency=target_currency,
            )

        for key, payload in grouped_hourly.items():
            row_account_id, report_date = key
            account = accounts[row_account_id]
            # A daily candidate is a complete business-day value. Do not replace
            # it with a partial (or equally complete) hourly aggregation.
            if key in result_by_key and _is_complete_daily_candidate(
                data_source="mid_platform", report_date=report_date, account=account,
                effective_timezone=effective_timezone, now=now,
            ):
                continue
            revenue = _quantize(payload["revenue"])
            impressions = int(payload["impressions"])
            result_by_key[key] = schemas.AccountDailyReportRow(
                account_id=row_account_id,
                external_account_key=account.external_account_key,
                account_name=account.account_name,
                report_date=report_date,
                requests=_display_requests(int(payload["requests"]), int(payload["responses_served"])),
                responses_served=int(payload["responses_served"]),
                impressions=impressions,
                clicks=int(payload["clicks"]),
                revenue=revenue,
                ecpm=_ecpm_for(revenue, impressions),
                share_revenue=_quantize(payload["share_revenue"]),
                currency=target_currency,
            )

        items = [result_by_key[key] for key in sorted(result_by_key.keys(), key=lambda item: (item[1], item[0]), reverse=True)]
        return schemas.AccountDailyReportListResponse(items=items, timezone=effective_timezone)

    # Non-super account totals must aggregate the already selected site/day
    # results. Selecting sources after account aggregation loses mixed-source
    # sites on the same business date.
    selected_sites = list_site_daily_reports(
        db, user=user, start_date=start_date, end_date=end_date, account_id=account_id,
        display_currency=target_currency, timezone_name=effective_timezone,
    )
    selected_accounts: dict[tuple[int, date], dict[str, object]] = defaultdict(
        lambda: {"requests": 0, "responses_served": 0, "impressions": 0, "clicks": 0,
                 "revenue": Decimal("0"), "share_revenue": Decimal("0"), "sources": set(), "batches": set()}
    )
    for row in selected_sites.items:
        payload = selected_accounts[(row.account_id, row.report_date)]
        for field in ("requests", "responses_served", "impressions", "clicks", "revenue", "share_revenue"):
            payload[field] += getattr(row, field)
        payload["sources"].update(row.data_sources or ([row.data_source] if row.data_source else []))
        payload["batches"].update(
            row.import_batch_ids
            or ([row.import_batch_id] if row.import_batch_id is not None else [])
        )
    items = []
    for (row_account_id, report_date), payload in sorted(selected_accounts.items(), key=lambda item: (item[0][1], item[0][0]), reverse=True):
        account = accounts[row_account_id]
        revenue = _quantize(payload["revenue"])
        impressions = int(payload["impressions"])
        sources = sorted(payload["sources"])
        items.append(schemas.AccountDailyReportRow(
            account_id=row_account_id, external_account_key=account.external_account_key, account_name=account.account_name,
            report_date=report_date, requests=_display_requests(int(payload["requests"]), int(payload["responses_served"])),
            responses_served=int(payload["responses_served"]), impressions=impressions, clicks=int(payload["clicks"]),
            revenue=revenue, ecpm=_ecpm_for(revenue, impressions), share_revenue=_quantize(payload["share_revenue"]),
            currency=target_currency,
            data_source=sources[0] if len(sources) == 1 else "mixed",
            data_sources=sources,
            import_batch_ids=sorted(payload["batches"]),
        ))
    return schemas.AccountDailyReportListResponse(items=items, timezone=effective_timezone)

    site_permissions = get_effective_site_permissions(db, user=user)
    site_hourly_rows: list[SiteHourlyReport] = []
    if _site_hourly_available(db):
        site_hourly_rows = (
            db.query(SiteHourlyReport)
            .filter(SiteHourlyReport.report_time_utc >= utc_start, SiteHourlyReport.report_time_utc < utc_end)
            .order_by(SiteHourlyReport.report_time_utc.desc(), SiteHourlyReport.account_id.asc(), SiteHourlyReport.site_id.asc())
            .all()
        )

    grouped_viewer_hourly: dict[tuple[int, date], dict[str, object]] = defaultdict(
        lambda: {
            "requests": 0,
            "responses_served": 0,
            "impressions": 0,
            "clicks": 0,
            "revenue": Decimal("0"),
            "share_revenue": Decimal("0"), "sources": set(), "batches": set(),
            "share_revenue": Decimal("0"),
        }
    )
    for row in site_hourly_rows:
        if account_id is not None and row.account_id != account_id:
            continue
        ratios = site_permissions.get(row.site_id)
        if ratios is None:
            continue
        settlement_ratio, share_ratio = ratios
        local_date = _local_report_date(row.report_time_utc, effective_timezone)
        adjusted_revenue = _quantize(Decimal(row.revenue) * settlement_ratio)
        adjusted_share_revenue = _quantize(adjusted_revenue * share_ratio)
        key = (row.account_id, local_date)
        grouped_viewer_hourly[key]["requests"] += row.requests
        grouped_viewer_hourly[key]["responses_served"] += row.responses_served
        grouped_viewer_hourly[key]["impressions"] += row.impressions
        grouped_viewer_hourly[key]["clicks"] += row.clicks
        grouped_viewer_hourly[key]["revenue"] += convert_currency(
            adjusted_revenue,
            _hourly_row_source_currency(row, accounts),
            target_currency,
        )
        grouped_viewer_hourly[key]["share_revenue"] += convert_currency(
            adjusted_share_revenue,
            _hourly_row_source_currency(row, accounts),
            target_currency,
        )

    grouped: dict[tuple[int, date], dict[str, object]] = {}
    rows = effective_site_daily_reports(db, start_date=start_date, end_date=end_date)
    for row in rows:
        if account_id is not None and row.account_id != account_id:
            continue
        ratios = site_permissions.get(row.site_id)
        if ratios is None:
            continue
        settlement_ratio, share_ratio = ratios
        adjusted_revenue = _quantize(Decimal(row.revenue) * settlement_ratio)
        share_revenue = _quantize(adjusted_revenue * share_ratio)
        key = (row.account_id, row.report_date)
        if key not in grouped:
            grouped[key] = {
                "account_id": row.account_id,
                "report_date": row.report_date,
                "requests": 0,
                "responses_served": 0,
                "impressions": 0,
                "clicks": 0,
                "revenue": Decimal("0"),
                "share_revenue": Decimal("0"),
                "data_source": row.data_source,
            }
        grouped[key]["requests"] += row.requests
        grouped[key]["responses_served"] += row.responses_served
        grouped[key]["impressions"] += row.impressions
        grouped[key]["clicks"] += row.clicks
        grouped[key]["revenue"] += adjusted_revenue
        grouped[key]["share_revenue"] += share_revenue


    result_by_key: dict[tuple[int, date], schemas.AccountDailyReportRow] = {}
    for row_account_id, report_date in grouped.keys():
        payload = grouped[(row_account_id, report_date)]
        account = accounts[row_account_id]
        source_currency = account.currency if account else "USD"
        revenue = _quantize(payload["revenue"])
        impressions = int(payload["impressions"])
        display_rev = convert_currency(revenue, source_currency, target_currency)
        display_ecpm = convert_currency(_ecpm_for(revenue, impressions), source_currency, target_currency)
        display_share = convert_currency(_quantize(payload["share_revenue"]), source_currency, target_currency)
        result_by_key[(row_account_id, report_date)] = schemas.AccountDailyReportRow(
            account_id=row_account_id,
            external_account_key=account.external_account_key,
            account_name=account.account_name,
            report_date=report_date,
            requests=_display_requests(int(payload["requests"]), int(payload["responses_served"])),
            responses_served=int(payload["responses_served"]),
            impressions=impressions,
            clicks=int(payload["clicks"]),
            revenue=display_rev,
            ecpm=display_ecpm,
            share_revenue=display_share,
            currency=target_currency,
            data_source=str(payload["data_source"]),
        )

    for key, payload in grouped_viewer_hourly.items():
        row_account_id, report_date = key
        account = accounts[row_account_id]
        if key in result_by_key and _is_complete_daily_candidate(
            data_source=result_by_key[key].data_source, report_date=report_date, account=account,
            effective_timezone=effective_timezone, now=now,
        ):
            continue
        revenue = _quantize(payload["revenue"])
        share_revenue = _quantize(payload["share_revenue"])
        impressions = int(payload["impressions"])
        result_by_key[key] = schemas.AccountDailyReportRow(
            account_id=row_account_id,
            external_account_key=account.external_account_key,
            account_name=account.account_name,
            report_date=report_date,
            requests=_display_requests(int(payload["requests"]), int(payload["responses_served"])),
            responses_served=int(payload["responses_served"]),
            impressions=impressions,
            clicks=int(payload["clicks"]),
            revenue=revenue,
            ecpm=_ecpm_for(revenue, impressions),
            share_revenue=share_revenue,
            currency=target_currency,
        )

    items = [result_by_key[key] for key in sorted(result_by_key.keys(), key=lambda item: (item[1], item[0]), reverse=True)]
    return schemas.AccountDailyReportListResponse(items=items, timezone=effective_timezone)


def list_site_daily_reports(
    db: Session,
    *,
    user: User,
    start_date: date,
    end_date: date,
    account_id: int | None = None,
    site_id: int | None = None,
    display_currency: str | None = None,
    timezone_name: str | None = None,
) -> schemas.SiteDailyReportListResponse:
    accounts = {row.id: row for row in db.query(ManagedAccount).all()}
    nodes = {row.id: row for row in db.query(ManagedNode).all()}
    sites = {row.id: row for row in db.query(ManagedSite).all()}
    effective_account = accounts.get(account_id) if account_id is not None else None
    if effective_account is None and site_id is not None:
        target_site = sites.get(site_id)
        if target_site is not None:
            effective_account = accounts.get(target_site.account_id)
    target_currency = _display_currency(display_currency, account=effective_account)
    effective_timezone = _resolve_report_timezone(
        db,
        requested_timezone=timezone_name,
        account_id=account_id,
        site_id=site_id,
    )
    utc_start, utc_end = _utc_window_for_local_dates(start_date, end_date, effective_timezone)
    now = _utcnow()

    hourly_rows: list[SiteHourlyReport] = []
    if _site_hourly_available(db):
        query = db.query(SiteHourlyReport).filter(
            SiteHourlyReport.report_time_utc >= utc_start,
            SiteHourlyReport.report_time_utc < utc_end,
        )
        if account_id is not None:
            query = query.filter(SiteHourlyReport.account_id == account_id)
        if site_id is not None:
            query = query.filter(SiteHourlyReport.site_id == site_id)
        hourly_rows = query.order_by(SiteHourlyReport.report_time_utc.desc(), SiteHourlyReport.site_id.asc()).all()

    grouped_hourly: dict[tuple[int, date], dict[str, object]] = defaultdict(
        lambda: {
            "account_id": 0,
            "node_id": 0,
            "site_id": 0,
            "requests": 0,
            "responses_served": 0,
            "impressions": 0,
            "clicks": 0,
            "revenue": Decimal("0"),
            "share_revenue": Decimal("0"),
        }
    )
    site_permissions = get_effective_site_permissions(db, user=user) if user.role != "super_user" else {}
    for row in hourly_rows:
        if user.role != "super_user":
            ratios = site_permissions.get(row.site_id)
            if ratios is None:
                continue
            settlement_ratio, share_ratio = ratios
        else:
            settlement_ratio, share_ratio = Decimal("1"), Decimal("1")

        local_date = _local_report_date(row.report_time_utc, effective_timezone)
        adjusted_revenue = _quantize(Decimal(row.revenue) * settlement_ratio)
        adjusted_share_revenue = _quantize(adjusted_revenue * share_ratio)
        key = (row.site_id, local_date)
        grouped_hourly[key]["account_id"] = row.account_id
        grouped_hourly[key]["node_id"] = row.node_id
        grouped_hourly[key]["site_id"] = row.site_id
        grouped_hourly[key]["requests"] += row.requests
        grouped_hourly[key]["responses_served"] += row.responses_served
        grouped_hourly[key]["impressions"] += row.impressions
        grouped_hourly[key]["clicks"] += row.clicks
        grouped_hourly[key]["revenue"] += convert_currency(
            adjusted_revenue,
            _hourly_row_source_currency(row, accounts),
            target_currency,
        )
        grouped_hourly[key]["share_revenue"] += convert_currency(
            adjusted_share_revenue,
            _hourly_row_source_currency(row, accounts),
            target_currency,
        )

    result_by_key: dict[tuple[int, date], schemas.SiteDailyReportRow] = {}

    if user.role == "super_user":
        rows = effective_site_daily_reports(db, start_date=start_date, end_date=end_date)
        for row in rows:
            if account_id is not None and row.account_id != account_id:
                continue
            if site_id is not None and row.site_id != site_id:
                continue
            source_currency = row.source_currency or (accounts[row.account_id].currency if accounts.get(row.account_id) else "USD")
            result_by_key[(row.site_id, row.report_date)] = schemas.SiteDailyReportRow(
                account_id=row.account_id,
                node_id=row.node_id,
                site_id=row.site_id,
                external_account_key=accounts[row.account_id].external_account_key,
                node_account_key=nodes[row.node_id].node_account_key,
                site_name=sites[row.site_id].site_name,
                report_date=row.report_date,
                requests=row.requests if row.requests > 0 else row.responses_served,
                responses_served=row.responses_served,
                impressions=row.impressions,
                clicks=row.clicks,
                revenue=convert_currency(
                    _quantize(Decimal(row.revenue)),
                    source_currency,
                    target_currency,
                ),
                ecpm=convert_currency(
                    _ecpm_for(Decimal(row.revenue), row.impressions),
                    source_currency,
                    target_currency,
                ),
                share_revenue=convert_currency(
                    _quantize(Decimal(row.revenue)),
                    source_currency,
                    target_currency,
                ),
                currency=target_currency,
                data_source=row.data_source,
                import_batch_id=row.import_batch_id,
                data_sources=[row.data_source] if row.data_source else [],
                import_batch_ids=[row.import_batch_id] if row.import_batch_id is not None else [],
            )
        for key, payload in grouped_hourly.items():
            row_site_id, report_date = key
            account = accounts[payload["account_id"]]
            if key in result_by_key and _is_complete_daily_candidate(
                data_source=result_by_key[key].data_source, report_date=report_date, account=account,
                effective_timezone=effective_timezone, now=now,
            ):
                continue
            site = sites[row_site_id]
            node = nodes[payload["node_id"]]
            revenue = _quantize(payload["revenue"])
            share_revenue = _quantize(payload["share_revenue"])
            impressions = int(payload["impressions"])
            result_by_key[key] = schemas.SiteDailyReportRow(
                account_id=payload["account_id"],
                node_id=payload["node_id"],
                site_id=row_site_id,
                external_account_key=account.external_account_key,
                node_account_key=node.node_account_key,
                site_name=site.site_name,
                report_date=report_date,
                requests=_display_requests(int(payload["requests"]), int(payload["responses_served"])),
                responses_served=int(payload["responses_served"]),
                impressions=impressions,
                clicks=int(payload["clicks"]),
                revenue=revenue,
                ecpm=_ecpm_for(revenue, impressions),
                share_revenue=share_revenue,
                currency=target_currency,
                data_source="mid_platform",
                data_sources=["mid_platform"],
            )
        items = [result_by_key[key] for key in sorted(result_by_key.keys(), key=lambda item: (item[1], item[0]), reverse=True)]
        return schemas.SiteDailyReportListResponse(items=items, timezone=effective_timezone)

    site_permissions = get_effective_site_permissions(db, user=user)
    grouped: dict[tuple[int, date], dict[str, object]] = {}
    rows = effective_site_daily_reports(db, start_date=start_date, end_date=end_date)
    for row in rows:
        if account_id is not None and row.account_id != account_id:
            continue
        if site_id is not None and row.site_id != site_id:
            continue
        ratios = site_permissions.get(row.site_id)
        if ratios is None:
            continue
        settlement_ratio, share_ratio = ratios
        adjusted_revenue = _quantize(Decimal(row.revenue) * settlement_ratio)
        share_revenue = _quantize(adjusted_revenue * share_ratio)
        key = (row.site_id, row.report_date)
        if key not in grouped:
            grouped[key] = {
                "account_id": row.account_id,
                "node_id": row.node_id,
                "site_id": row.site_id,
                "report_date": row.report_date,
                "requests": 0,
                "responses_served": 0,
                "impressions": 0,
                "clicks": 0,
                "revenue": Decimal("0"),
                "share_revenue": Decimal("0"),
                "data_source": row.data_source,
            }
        grouped[key]["requests"] += row.requests
        grouped[key]["responses_served"] += row.responses_served
        grouped[key]["impressions"] += row.impressions
        grouped[key]["clicks"] += row.clicks
        grouped[key]["revenue"] += adjusted_revenue
        grouped[key]["share_revenue"] += share_revenue

    for row_site_id, report_date in grouped.keys():
        payload = grouped[(row_site_id, report_date)]
        site = sites[row_site_id]
        node = nodes[payload["node_id"]]
        account = accounts[payload["account_id"]]
        source_currency = account.currency if account else "USD"
        revenue = _quantize(payload["revenue"])
        impressions = int(payload["impressions"])
        result_by_key[(row_site_id, report_date)] = schemas.SiteDailyReportRow(
            account_id=payload["account_id"],
            node_id=payload["node_id"],
            site_id=row_site_id,
            external_account_key=account.external_account_key,
            node_account_key=node.node_account_key,
            site_name=site.site_name,
            report_date=report_date,
            requests=_display_requests(int(payload["requests"]), int(payload["responses_served"])),
            responses_served=int(payload["responses_served"]),
            impressions=impressions,
            clicks=int(payload["clicks"]),
            revenue=convert_currency(revenue, source_currency, target_currency),
            ecpm=convert_currency(_ecpm_for(revenue, impressions), source_currency, target_currency),
            share_revenue=convert_currency(_quantize(payload["share_revenue"]), source_currency, target_currency),
            currency=target_currency,
            data_source=str(payload["data_source"]),
            data_sources=[str(payload["data_source"])],
        )
    for key, payload in grouped_hourly.items():
        row_site_id, report_date = key
        account = accounts[payload["account_id"]]
        if key in result_by_key and _is_complete_daily_candidate(
            data_source=result_by_key[key].data_source, report_date=report_date, account=account,
            effective_timezone=effective_timezone, now=now,
        ):
            continue
        site = sites[row_site_id]
        node = nodes[payload["node_id"]]
        revenue = _quantize(payload["revenue"])
        share_revenue = _quantize(payload["share_revenue"])
        impressions = int(payload["impressions"])
        result_by_key[key] = schemas.SiteDailyReportRow(
            account_id=payload["account_id"],
            node_id=payload["node_id"],
            site_id=row_site_id,
            external_account_key=account.external_account_key,
            node_account_key=node.node_account_key,
            site_name=site.site_name,
            report_date=report_date,
            requests=_display_requests(int(payload["requests"]), int(payload["responses_served"])),
            responses_served=int(payload["responses_served"]),
            impressions=impressions,
            clicks=int(payload["clicks"]),
            revenue=revenue,
            ecpm=_ecpm_for(revenue, impressions),
            share_revenue=share_revenue,
            currency=target_currency,
            data_source="mid_platform",
            data_sources=["mid_platform"],
        )
    items = [result_by_key[key] for key in sorted(result_by_key.keys(), key=lambda item: (item[1], item[0]), reverse=True)]
    return schemas.SiteDailyReportListResponse(items=items, timezone=effective_timezone)


def list_link_daily_reports(
    db: Session,
    *,
    user: User,
    start_date: date,
    end_date: date,
) -> list[schemas.LinkDailyReportRow]:
    accounts = {row.id: row for row in db.query(ManagedAccount).all()}
    nodes = {row.id: row for row in db.query(ManagedNode).all()}
    sites = {row.id: row for row in db.query(ManagedSite).all()}
    links = {row.id: row for row in db.query(ManagedLink).all()}

    rows = (
        db.query(LinkDailyReport)
        .filter(LinkDailyReport.report_date >= start_date, LinkDailyReport.report_date <= end_date)
        .order_by(LinkDailyReport.report_date.desc(), LinkDailyReport.link_id.asc())
        .all()
    )
    if user.role == "super_user":
        return [
            schemas.LinkDailyReportRow(
                account_id=row.account_id,
                node_id=row.node_id,
                site_id=row.site_id,
                link_id=row.link_id,
                external_account_key=accounts[row.account_id].external_account_key,
                node_account_key=nodes[row.node_id].node_account_key,
                site_name=sites[row.site_id].site_name,
                link_key=links[row.link_id].link_key,
                link_name=links[row.link_id].link_name,
                report_date=row.report_date,
                responses_served=row.responses_served,
                impressions=row.impressions,
                clicks=row.clicks,
                revenue=_quantize(Decimal(row.revenue)),
                ecpm=_quantize(Decimal(row.ecpm)),
                share_revenue=_quantize(Decimal(row.revenue)),
            )
            for row in rows
        ]

    site_permissions = get_effective_site_permissions(db, user=user)
    items: list[schemas.LinkDailyReportRow] = []
    for row in rows:
        ratios = site_permissions.get(row.site_id)
        if ratios is None:
            continue
        settlement_ratio, share_ratio = ratios
        adjusted_revenue = _quantize(Decimal(row.revenue) * settlement_ratio)
        share_revenue = _quantize(adjusted_revenue * share_ratio)
        items.append(
            schemas.LinkDailyReportRow(
                account_id=row.account_id,
                node_id=row.node_id,
                site_id=row.site_id,
                link_id=row.link_id,
                external_account_key=accounts[row.account_id].external_account_key,
                node_account_key=nodes[row.node_id].node_account_key,
                site_name=sites[row.site_id].site_name,
                link_key=links[row.link_id].link_key,
                link_name=links[row.link_id].link_name,
                report_date=row.report_date,
                responses_served=row.responses_served,
                impressions=row.impressions,
                clicks=row.clicks,
                revenue=adjusted_revenue,
                ecpm=_ecpm_for(adjusted_revenue, row.impressions),
                share_revenue=share_revenue,
            )
        )
    return items


def _app_package_binding_for_site_on_date(
    binding_rows: dict[int, list[AppPackageSiteBinding]],
    *,
    site_id: int,
    report_date: date,
) -> AppPackageSiteBinding | None:
    rows = binding_rows.get(site_id, [])
    for row in rows:
        if row.effective_start_date <= report_date and (row.effective_end_date is None or row.effective_end_date >= report_date):
            return row
    return None


def list_app_package_daily_reports(
    db: Session,
    *,
    user: User,
    start_date: date,
    end_date: date,
    app_package_id: int | None = None,
    display_currency: str | None = None,
    timezone_name: str | None = None,
) -> schemas.AppPackageDailyReportListResponse:
    accounts = {row.id: row for row in db.query(ManagedAccount).all()}
    target_currency = _display_currency(display_currency)
    effective_timezone = _resolve_report_timezone(db, requested_timezone=timezone_name)
    utc_start, utc_end = _utc_window_for_local_dates(start_date, end_date, effective_timezone)
    app_packages = {row.id: row for row in db.query(AppPackage).all()}
    binding_rows_by_site: dict[int, list[AppPackageSiteBinding]] = defaultdict(list)
    binding_rows = (
        db.query(AppPackageSiteBinding)
        .filter(AppPackageSiteBinding.effective_start_date <= end_date)
        .order_by(AppPackageSiteBinding.site_id.asc(), AppPackageSiteBinding.effective_start_date.desc())
        .all()
    )
    for row in binding_rows:
        binding_rows_by_site[row.site_id].append(row)

    if user.role == "super_user":
        allowed_app_package_ids = set(app_packages)
        site_permissions = {}
    else:
        allowed_app_package_ids = get_effective_app_package_ids(db, user=user)
        site_permissions = get_effective_site_permissions(db, user=user)
    if app_package_id is not None:
        allowed_app_package_ids = allowed_app_package_ids.intersection({app_package_id})

    if not allowed_app_package_ids:
        return schemas.AppPackageDailyReportListResponse(items=[], timezone=effective_timezone)

    now = _utcnow()
    grouped: dict[tuple[int, date], dict[str, object]] = defaultdict(
        lambda: {
            "site_ids": set(),
            "requests": 0,
            "responses_served": 0,
            "impressions": 0,
            "clicks": 0,
            "revenue": Decimal("0"),
            "share_revenue": Decimal("0"), "sources": set(), "batches": set(),
        }
    )

    grouped_daily: dict[tuple[int, date], dict[str, object]] = defaultdict(
        lambda: {
            "site_ids": set(),
            "requests": 0,
            "responses_served": 0,
            "impressions": 0,
            "clicks": 0,
            "revenue": Decimal("0"),
            "share_revenue": Decimal("0"), "sources": set(), "batches": set(),
        }
    )
    site_rows = effective_site_daily_reports(db, start_date=start_date, end_date=end_date)
    daily_site_keys = {
        (row.site_id, row.report_date)
        for row in site_rows
        if _is_complete_daily_candidate(
            data_source=row.data_source,
            report_date=row.report_date,
            account=accounts.get(row.account_id),
            effective_timezone=effective_timezone,
            now=now,
        )
    }
    for row in site_rows:
        ratios = site_permissions.get(row.site_id, (Decimal("1"), Decimal("1"))) if user.role == "super_user" else site_permissions.get(row.site_id)
        if ratios is None:
            continue
        binding = _app_package_binding_for_site_on_date(binding_rows_by_site, site_id=row.site_id, report_date=row.report_date)
        if binding is None or binding.app_package_id not in allowed_app_package_ids:
            continue
        key = (binding.app_package_id, row.report_date)
        grouped_daily[key]["site_ids"].add(row.site_id)
        grouped_daily[key]["requests"] += row.requests
        grouped_daily[key]["responses_served"] += row.responses_served
        grouped_daily[key]["impressions"] += row.impressions
        grouped_daily[key]["clicks"] += row.clicks
        revenue = convert_currency(
            _quantize(Decimal(row.revenue) * ratios[0]),
            accounts.get(row.account_id).currency if accounts.get(row.account_id) else "USD",
            target_currency,
        )
        grouped_daily[key]["revenue"] += revenue
        grouped_daily[key]["share_revenue"] += _quantize(revenue * ratios[1])
        grouped_daily[key]["sources"].add(row.data_source)
        if row.import_batch_id is not None:
            grouped_daily[key]["batches"].add(row.import_batch_id)

    grouped_hourly: dict[tuple[int, date], dict[str, object]] = defaultdict(
        lambda: {
            "site_ids": set(),
            "requests": 0,
            "responses_served": 0,
            "impressions": 0,
            "clicks": 0,
            "revenue": Decimal("0"),
            "share_revenue": Decimal("0"), "sources": set(), "batches": set(),
        }
    )
    hourly_rows = (
        db.query(SiteHourlyReport)
        .filter(SiteHourlyReport.report_time_utc >= utc_start, SiteHourlyReport.report_time_utc < utc_end)
        .order_by(SiteHourlyReport.report_time_utc.desc(), SiteHourlyReport.site_id.asc())
        .all()
    )
    for row in hourly_rows:
        ratios = site_permissions.get(row.site_id, (Decimal("1"), Decimal("1"))) if user.role == "super_user" else site_permissions.get(row.site_id)
        if ratios is None:
            continue
        local_date = _local_report_date(row.report_time_utc, effective_timezone)
        binding = _app_package_binding_for_site_on_date(binding_rows_by_site, site_id=row.site_id, report_date=local_date)
        if binding is None or binding.app_package_id not in allowed_app_package_ids:
            continue
        account = accounts.get(row.account_id)
        key = (binding.app_package_id, local_date)
        # Select the most complete source per site/day before aggregating an
        # application package. A daily row (mid-platform or imported) is the
        # complete candidate for that site/day.
        if (row.site_id, local_date) in daily_site_keys:
            continue
        grouped_hourly[key]["site_ids"].add(row.site_id)
        grouped_hourly[key]["requests"] += row.requests
        grouped_hourly[key]["responses_served"] += row.responses_served
        grouped_hourly[key]["impressions"] += row.impressions
        grouped_hourly[key]["clicks"] += row.clicks
        revenue = convert_currency(
            _quantize(Decimal(row.revenue) * ratios[0]),
            _hourly_row_source_currency(row, accounts),
            target_currency,
        )
        grouped_hourly[key]["revenue"] += revenue
        grouped_hourly[key]["share_revenue"] += _quantize(revenue * ratios[1])
        grouped_hourly[key]["sources"].add("mid_platform")

    # Both inputs have already selected a unique source per site/day. Merge
    # their metrics so a package containing daily-backed and hourly-backed
    # sites retains both sets of sites instead of letting one dict overwrite
    # the other at the package/day aggregate key.
    for source_group in (grouped_daily, grouped_hourly):
        for key, payload in source_group.items():
            grouped[key]["site_ids"].update(payload["site_ids"])
            grouped[key]["requests"] += payload["requests"]
            grouped[key]["responses_served"] += payload["responses_served"]
            grouped[key]["impressions"] += payload["impressions"]
            grouped[key]["clicks"] += payload["clicks"]
            grouped[key]["revenue"] += payload["revenue"]
            grouped[key]["share_revenue"] += payload["share_revenue"]
            grouped[key]["sources"].update(payload["sources"])
            grouped[key]["batches"].update(payload["batches"])

    items: list[schemas.AppPackageDailyReportRow] = []
    for row_app_package_id, report_date in sorted(grouped.keys(), key=lambda item: (item[1], item[0]), reverse=True):
        payload = grouped[(row_app_package_id, report_date)]
        revenue = _quantize(payload["revenue"])
        impressions = int(payload["impressions"])
        package = app_packages[row_app_package_id]
        items.append(
            schemas.AppPackageDailyReportRow(
                app_package_id=row_app_package_id,
                app_package_name=package.package_name,
                app_package_code=package.package_code,
                report_date=report_date,
                site_count=len(payload["site_ids"]),
                requests=_display_requests(int(payload["requests"]), int(payload["responses_served"])),
                responses_served=int(payload["responses_served"]),
                impressions=impressions,
                clicks=int(payload["clicks"]),
                revenue=revenue,
                ecpm=_ecpm_for(revenue, impressions),
                share_revenue=_quantize(payload["share_revenue"]),
                currency=target_currency,
                data_source=(sorted(payload["sources"])[0] if len(payload["sources"]) == 1 else "mixed"),
                import_batch_id=(sorted(payload["batches"])[0] if len(payload["batches"]) == 1 else None),
                data_sources=sorted(payload["sources"]),
                import_batch_ids=sorted(payload["batches"]),
            )
        )
    return schemas.AppPackageDailyReportListResponse(items=items, timezone=effective_timezone)
