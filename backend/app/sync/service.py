from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from threading import Lock
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import httpx
from fastapi import HTTPException, status
from sqlalchemy import inspect
from sqlalchemy.orm import Session

from app.audit.service import record_audit_log
from app.config import get_settings
from app.models.account_daily_report import AccountDailyReport
from app.models.account_daily_dimension_report import AccountDailyDimensionReport
from app.models.account_hourly_report import AccountHourlyReport
from app.models.link_daily_report import LinkDailyReport
from app.models.managed_account import ManagedAccount
from app.models.managed_link import ManagedLink
from app.models.managed_node import ManagedNode
from app.models.managed_site import ManagedSite
from app.models.site_daily_report import SiteDailyReport
from app.models.site_daily_dimension_report import SiteDailyDimensionReport
from app.models.site_hourly_report import SiteHourlyReport
from app.models.sync_job import SyncJob
from app.models.sync_job_item import SyncJobItem
from app.models.user import User


_authoritative_daily_locks_guard = Lock()
_authoritative_daily_locks: dict[tuple[int, date], Lock] = {}


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def list_sync_jobs(db: Session) -> list[SyncJob]:
    return db.query(SyncJob).order_by(SyncJob.id.desc()).all()


def get_sync_job_or_404(db: Session, *, job_id: int) -> SyncJob:
    job = db.query(SyncJob).filter(SyncJob.id == job_id).first()
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="sync job not found")
    return job


def list_sync_job_items(db: Session, *, job_id: int) -> list[SyncJobItem]:
    return (
        db.query(SyncJobItem)
        .filter(SyncJobItem.sync_job_id == job_id)
        .order_by(SyncJobItem.id.asc())
        .all()
    )


def _fetch_json(path: str, *, params: dict[str, str] | None = None) -> dict[str, object]:
    settings = get_settings()
    operator_token = settings.mid_platform_operator_token.get_secret_value().strip()
    if not operator_token:
        raise RuntimeError("MID_PLATFORM_OPERATOR_TOKEN is not configured")
    for attempt in range(3):
        try:
            response = httpx.get(
                f"{settings.mid_platform_base_url}{path}",
                params=params,
                headers={"X-ADX-Operator-Token": operator_token},
                timeout=30,
            )
            response.raise_for_status()
            break
        except httpx.HTTPStatusError as exc:
            raise RuntimeError(f"mid-platform request failed with HTTP {exc.response.status_code}") from None
        except httpx.RequestError:
            if attempt == 2:
                raise RuntimeError("mid-platform request failed") from None
    return response.json()


@dataclass(frozen=True)
class DimensionPageResult:
    items: list[dict[str, object]]
    dimension_data_available: bool
    available_from: date | None
    empty_node_keys: frozenset[str] = frozenset()


def _finalized_report_rows(rows: list[dict[str, object]]) -> list[dict[str, object]]:
    if not getattr(get_settings(), "report_daily_require_finalized", True):
        return [{**row, "is_finalized": True} for row in rows]
    return [row for row in rows if row.get("is_finalized") is True]


def _fetch_paginated_dimension_rows(path: str, *, params: dict[str, str]) -> DimensionPageResult:
    items: list[dict[str, object]] = []
    page = 1
    available = True
    available_from: date | None = None
    while True:
        payload = _fetch_json(path, params={**params, "page": str(page), "page_size": "250"})
        available = bool(payload.get("dimension_data_available", True))
        raw_available_from = payload.get("available_from")
        if raw_available_from:
            available_from = date.fromisoformat(str(raw_available_from))
        page_items = list(payload.get("items", []))
        items.extend(page_items)
        total = int(payload.get("total", len(items)))
        response_page_size = max(1, int(payload.get("page_size", 500)))
        if page * response_page_size >= total or not page_items:
            break
        page += 1
    return DimensionPageResult(
        items=items,
        dimension_data_available=available,
        available_from=available_from,
    )


def _iter_dates(start_date: date, end_date: date) -> Iterable[date]:
    current = start_date
    while current <= end_date:
        yield current
        current += timedelta(days=1)


def _parse_utc_datetime(value: object) -> datetime:
    raw = str(value)
    normalized = raw.replace("Z", "+00:00")
    parsed = datetime.fromisoformat(normalized)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _normalize_dimension(value: object | None) -> str:
    return "" if value is None else str(value)


def _safe_requests(row: dict[str, object]) -> int:
    """Return requests count. Falls back to responses_served for daily reports
    where the mid-platform does not include the requests field."""
    val = row.get("requests")
    if val is not None and int(val) > 0:
        return int(val)
    return int(row.get("responses_served") or 0)


def _hourly_snapshot_bounds(report_date: date, source_timezone: str) -> tuple[datetime, datetime]:
    tz = ZoneInfo(source_timezone or "UTC")
    start_local = datetime.combine(report_date, datetime.min.time(), tzinfo=tz)
    end_local = start_local + timedelta(days=1)
    return start_local.astimezone(timezone.utc), end_local.astimezone(timezone.utc)


def _replace_account_hourly_snapshot(
    db: Session,
    *,
    account_id: int,
    report_date: date,
    source_timezone: str,
) -> None:
    window_start, window_end = _hourly_snapshot_bounds(report_date, source_timezone)
    (
        db.query(AccountHourlyReport)
        .filter(
            AccountHourlyReport.account_id == account_id,
            AccountHourlyReport.report_time_utc >= window_start,
            AccountHourlyReport.report_time_utc < window_end,
        )
        .delete(synchronize_session=False)
    )


def _replace_site_hourly_snapshot(
    db: Session,
    *,
    site_id: int,
    report_date: date,
    source_timezone: str,
) -> None:
    window_start, window_end = _hourly_snapshot_bounds(report_date, source_timezone)
    (
        db.query(SiteHourlyReport)
        .filter(
            SiteHourlyReport.site_id == site_id,
            SiteHourlyReport.report_time_utc >= window_start,
            SiteHourlyReport.report_time_utc < window_end,
        )
        .delete(synchronize_session=False)
    )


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


def _upsert_managed_account(db: Session, row: dict[str, object]) -> ManagedAccount:
    external_account_key = str(row["external_account_key"])
    network_code = str(row["network_code"]) if row.get("network_code") is not None else None
    account = db.query(ManagedAccount).filter(ManagedAccount.external_account_key == external_account_key).first()
    if account is None and network_code:
        network_matches = db.query(ManagedAccount).filter(ManagedAccount.network_code == network_code).all()
        if len(network_matches) > 1:
            raise RuntimeError(f"multiple managed accounts use network code {network_code}")
        if network_matches:
            account = network_matches[0]
            account.external_account_key = external_account_key
    if account is None:
        account = ManagedAccount(
            external_account_key=external_account_key,
            account_name=str(row["account_name"]),
            network_code=network_code,
            status=str(row.get("status") or "active"),
            currency=str(row.get("currency") or "USD").upper(),
            display_currency=str(row.get("currency") or "USD").upper(),
            default_display_timezone=str(row.get("default_display_timezone") or "UTC"),
        )
        db.add(account)
        db.flush()
    else:
        account.account_name = str(row["account_name"])
        account.network_code = network_code
        account.status = str(row.get("status") or "active")
        account.default_display_timezone = str(row.get("default_display_timezone") or account.default_display_timezone or "UTC")
    return account


def _upsert_managed_node(db: Session, *, account: ManagedAccount, row: dict[str, object]) -> ManagedNode:
    node = (
        db.query(ManagedNode)
        .filter(ManagedNode.account_id == account.id, ManagedNode.node_account_key == str(row["node_account_key"]))
        .first()
    )
    if node is None:
        node = ManagedNode(
            account_id=account.id,
            node_name=str(row["instance_name"]),
            report_base_url=str(row["node_base_url"]),
            node_account_key=str(row["node_account_key"]),
            status=str(row.get("status") or "active"),
        )
        db.add(node)
        db.flush()
    else:
        node.node_name = str(row["instance_name"])
        node.report_base_url = str(row["node_base_url"])
        node.status = str(row.get("status") or "active")
    return node


def _upsert_managed_site(db: Session, *, account: ManagedAccount, node: ManagedNode, row: dict[str, object]) -> ManagedSite:
    site = (
        db.query(ManagedSite)
        .filter(ManagedSite.node_id == node.id, ManagedSite.site_name == str(row["site_name"]))
        .first()
    )
    if site is None:
        site = ManagedSite(
            account_id=account.id,
            node_id=node.id,
            site_name=str(row["site_name"]),
            status=str(row.get("status") or "active"),
        )
        db.add(site)
        db.flush()
    else:
        site.status = str(row.get("status") or "active")
    return site


def _ensure_site_for_report_row(
    db: Session,
    *,
    account: ManagedAccount,
    node: ManagedNode,
    sites_by_key: dict[tuple[str, str], ManagedSite],
    row: dict[str, object],
) -> ManagedSite:
    key = (node.node_account_key, str(row["site_name"]))
    site = sites_by_key.get(key)
    if site is not None:
        return site

    site = _upsert_managed_site(
        db,
        account=account,
        node=node,
        row={
            "site_name": row["site_name"],
            "status": row.get("status") or "active",
        },
    )
    sites_by_key[key] = site
    return site


def _upsert_managed_link(
    db: Session, *, account: ManagedAccount, node: ManagedNode, site: ManagedSite, row: dict[str, object]
) -> ManagedLink:
    link = (
        db.query(ManagedLink)
        .filter(ManagedLink.node_id == node.id, ManagedLink.link_key == str(row["link_key"]))
        .first()
    )
    if link is None:
        link = ManagedLink(
            account_id=account.id,
            node_id=node.id,
            site_id=site.id,
            link_key=str(row["link_key"]),
            link_name=str(row.get("link_name") or row["link_key"]),
            destination_url=str(row["destination_url"]) if row.get("destination_url") else None,
            status=str(row.get("status") or "active"),
        )
        db.add(link)
        db.flush()
    else:
        link.site_id = site.id
        link.link_name = str(row.get("link_name") or row["link_key"])
        link.destination_url = str(row["destination_url"]) if row.get("destination_url") else None
        link.status = str(row.get("status") or "active")
    return link


def _ensure_link_for_report_row(
    db: Session,
    *,
    account: ManagedAccount,
    node: ManagedNode,
    site: ManagedSite,
    links_by_key: dict[tuple[str, str], ManagedLink],
    row: dict[str, object],
) -> ManagedLink:
    key = (node.node_account_key, str(row["link_key"]))
    link = links_by_key.get(key)
    if link is not None:
        return link

    link = _upsert_managed_link(
        db,
        account=account,
        node=node,
        site=site,
        row={
            "link_key": row["link_key"],
            "link_name": row.get("link_name") or row["link_key"],
            "destination_url": row.get("destination_url"),
            "status": row.get("status") or "active",
        },
    )
    links_by_key[key] = link
    return link


def _sync_resources(db: Session, *, job: SyncJob, selected_node_keys: set[str] | None = None) -> None:
    account_rows = _fetch_json("/api/v1/operator/mid-platform/resources/accounts")["items"]
    node_rows = _fetch_json("/api/v1/operator/mid-platform/resources/nodes")["items"]
    site_rows = _fetch_json("/api/v1/operator/mid-platform/resources/sites")["items"]
    link_rows = _fetch_json("/api/v1/operator/mid-platform/resources/links")["items"]

    accounts_by_key: dict[str, ManagedAccount] = {}
    for row in account_rows:
        account = _upsert_managed_account(db, row=row)
        accounts_by_key[account.external_account_key] = account
    db.add(SyncJobItem(sync_job_id=job.id, resource_type="accounts", status="success"))

    nodes_by_key: dict[str, ManagedNode] = {}
    for row in node_rows:
        if selected_node_keys is not None and str(row["node_account_key"]) not in selected_node_keys:
            continue
        account = accounts_by_key[str(row["node_account_key"])]
        node = _upsert_managed_node(db, account=account, row=row)
        nodes_by_key[node.node_account_key] = node
    db.add(SyncJobItem(sync_job_id=job.id, resource_type="nodes", status="success"))

    sites_by_key: dict[tuple[str, str], ManagedSite] = {}
    for row in site_rows:
        if selected_node_keys is not None and str(row["node_account_key"]) not in selected_node_keys:
            continue
        account = accounts_by_key[str(row["node_account_key"])]
        node = nodes_by_key[str(row["node_account_key"])]
        site = _upsert_managed_site(db, account=account, node=node, row=row)
        sites_by_key[(node.node_account_key, site.site_name)] = site
    db.add(SyncJobItem(sync_job_id=job.id, resource_type="sites", status="success"))

    for row in link_rows:
        if selected_node_keys is not None and str(row["node_account_key"]) not in selected_node_keys:
            continue
        account = accounts_by_key[str(row["node_account_key"])]
        node = nodes_by_key[str(row["node_account_key"])]
        site = sites_by_key[(node.node_account_key, str(row["site_name"]))]
        _upsert_managed_link(db, account=account, node=node, site=site, row=row)
    db.add(SyncJobItem(sync_job_id=job.id, resource_type="links", status="success"))


def _selected_node_keys(db: Session, *, node_ids: list[int] | None) -> set[str] | None:
    configured = _configured_gray_node_keys()
    if not node_ids:
        return configured
    rows = db.query(ManagedNode).filter(ManagedNode.id.in_(node_ids)).all()
    selected = {row.node_account_key for row in rows}
    return selected & configured


def _configured_gray_node_keys() -> set[str]:
    return {
        key.strip()
        for key in get_settings().report_gray_node_keys.split(",")
        if key.strip()
    }


def _fetch_report_rows(
    path: str,
    *,
    report_date: date,
    selected_node_keys: set[str] | None,
    scope_remote_nodes: bool = False,
) -> list[dict[str, object]]:
    params = {"report_date": report_date.isoformat()}
    if scope_remote_nodes and selected_node_keys:
        node_rows = _fetch_json("/api/v1/operator/mid-platform/resources/nodes").get("items", [])
        account_ids = sorted({
            int(row["account_id"])
            for row in node_rows
            if str(row["node_account_key"]) in selected_node_keys
        })
        rows: list[dict[str, object]] = []
        for account_id in account_ids:
            scoped_params = {**params, "account_id": str(account_id)}
            rows.extend(_fetch_json(path, params=scoped_params).get("items", []))
        return rows
    return _fetch_json(path, params=params).get("items", [])


DIMENSION_DATA_AVAILABLE_FROM = date(2026, 8, 2)


def _fetch_dimension_rows_for_nodes(
    path: str,
    *,
    report_date: date,
    selected_node_keys: set[str] | None,
) -> DimensionPageResult:
    node_rows = _fetch_json("/api/v1/operator/mid-platform/resources/nodes").get("items", [])
    account_nodes: dict[int, str] = {}
    for row in node_rows:
        node_key = str(row["node_account_key"])
        if selected_node_keys is not None and node_key not in selected_node_keys:
            continue
        account_nodes[int(row["account_id"])] = node_key

    all_items: list[dict[str, object]] = []
    empty_node_keys: set[str] = set()
    available = True
    available_from: date | None = None
    for account_id, node_key in sorted(account_nodes.items()):
        result = _fetch_paginated_dimension_rows(
            path,
            params={"report_date": report_date.isoformat(), "account_id": str(account_id)},
        )
        available = available and result.dimension_data_available
        available_from = result.available_from or available_from
        if result.dimension_data_available and not result.items:
            empty_node_keys.add(node_key)
        for raw_row in result.items:
            row = dict(raw_row)
            row.setdefault("node_account_key", node_key)
            all_items.append(row)
    return DimensionPageResult(
        all_items,
        available,
        available_from,
        empty_node_keys=frozenset(empty_node_keys),
    )


def _replace_empty_account_hourly_snapshots(
    db: Session,
    *,
    report_date: date,
    node_keys: set[str] | frozenset[str],
) -> None:
    if not node_keys:
        return
    nodes = db.query(ManagedNode).filter(ManagedNode.node_account_key.in_(node_keys)).all()
    account_ids = {node.account_id for node in nodes}
    accounts = db.query(ManagedAccount).filter(ManagedAccount.id.in_(account_ids)).all()
    for account in accounts:
        source_timezones = {
            value
            for (value,) in (
                db.query(AccountHourlyReport.source_timezone)
                .filter(AccountHourlyReport.account_id == account.id)
                .distinct()
                .all()
            )
            if value
        }
        for source_timezone in source_timezones:
            _replace_account_hourly_snapshot(
                db,
                account_id=account.id,
                report_date=report_date,
                source_timezone=source_timezone,
            )


def _replace_empty_site_hourly_snapshots(
    db: Session,
    *,
    report_date: date,
    node_keys: set[str] | frozenset[str],
) -> None:
    if not node_keys:
        return
    nodes = db.query(ManagedNode).filter(ManagedNode.node_account_key.in_(node_keys)).all()
    node_ids = {node.id for node in nodes}
    sites = db.query(ManagedSite).filter(ManagedSite.node_id.in_(node_ids)).all()
    for site in sites:
        source_timezones = {
            value
            for (value,) in (
                db.query(SiteHourlyReport.source_timezone)
                .filter(SiteHourlyReport.site_id == site.id)
                .distinct()
                .all()
            )
            if value
        }
        for source_timezone in source_timezones:
            _replace_site_hourly_snapshot(
                db,
                site_id=site.id,
                report_date=report_date,
                source_timezone=source_timezone,
            )


def nodes_by_key_by_id(db: Session, node_id: int) -> ManagedNode:
    return db.query(ManagedNode).filter(ManagedNode.id == node_id).one()


def _upsert_account_hourly(db: Session, *, account: ManagedAccount, row: dict[str, object]) -> None:
    report_time_utc = _parse_utc_datetime(row["report_time_utc"])
    ad_country_code = _normalize_dimension(row.get("ad_country_code"))
    ad_slot_id = _normalize_dimension(row.get("ad_slot_id"))
    report = (
        db.query(AccountHourlyReport)
        .filter(
            AccountHourlyReport.account_id == account.id,
            AccountHourlyReport.report_time_utc == report_time_utc,
            AccountHourlyReport.ad_country_code == ad_country_code,
            AccountHourlyReport.ad_slot_id == ad_slot_id,
        )
        .first()
    )
    if report is None:
        report = AccountHourlyReport(
            account_id=account.id,
            report_time_utc=report_time_utc,
            ad_country_code=ad_country_code,
            ad_slot_id=ad_slot_id,
        )
        db.add(report)
    report.source_timezone = str(row.get("source_timezone") or "UTC")
    report.currency = str(row.get("currency") or account.currency or "USD").upper()
    report.ad_country_name = _normalize_dimension(row.get("ad_country_name"))
    report.ad_slot_name = _normalize_dimension(row.get("ad_slot_name"))
    report.requests = _safe_requests(row)
    report.responses_served = int(row["responses_served"])
    report.impressions = int(row["impressions"])
    report.clicks = int(row["clicks"])
    report.revenue = Decimal(str(row["revenue"])).quantize(Decimal("0.000001"))
    report.ecpm = Decimal(str(row["ecpm"])).quantize(Decimal("0.000001"))
    report.source_run_id = int(row["source_run_id"]) if row.get("source_run_id") is not None else None
    report.synced_at = utcnow()


def _upsert_account_daily(db: Session, *, account: ManagedAccount, row: dict[str, object]) -> None:
    report_date = date.fromisoformat(str(row["report_date"]))
    report = (
        db.query(AccountDailyReport)
        .filter(AccountDailyReport.account_id == account.id, AccountDailyReport.report_date == report_date)
        .first()
    )
    if report is None:
        report = AccountDailyReport(account_id=account.id, report_date=report_date)
        db.add(report)
    report.requests = _safe_requests(row)
    report.responses_served = int(row["responses_served"])
    report.impressions = int(row["impressions"])
    report.clicks = int(row["clicks"])
    report.revenue = Decimal(str(row["revenue"])).quantize(Decimal("0.000001"))
    report.ecpm = Decimal(str(row["ecpm"])).quantize(Decimal("0.000001"))
    report.source_run_id = int(row["source_run_id"]) if row.get("source_run_id") is not None else None
    report.is_finalized = row.get("is_finalized") is True
    report.synced_at = utcnow()


def _upsert_site_hourly(
    db: Session, *, account: ManagedAccount, node: ManagedNode, site: ManagedSite, row: dict[str, object]
) -> None:
    report_time_utc = _parse_utc_datetime(row["report_time_utc"])
    ad_country_code = _normalize_dimension(row.get("ad_country_code"))
    ad_slot_id = _normalize_dimension(row.get("ad_slot_id"))
    report = (
        db.query(SiteHourlyReport)
        .filter(
            SiteHourlyReport.site_id == site.id,
            SiteHourlyReport.report_time_utc == report_time_utc,
            SiteHourlyReport.ad_country_code == ad_country_code,
            SiteHourlyReport.ad_slot_id == ad_slot_id,
        )
        .first()
    )
    if report is None:
        report = SiteHourlyReport(
            account_id=account.id,
            node_id=node.id,
            site_id=site.id,
            report_time_utc=report_time_utc,
            ad_country_code=ad_country_code,
            ad_slot_id=ad_slot_id,
        )
        db.add(report)
    report.account_id = account.id
    report.node_id = node.id
    report.source_timezone = str(row.get("source_timezone") or "UTC")
    report.currency = str(row.get("currency") or account.currency or "USD").upper()
    report.ad_country_name = _normalize_dimension(row.get("ad_country_name"))
    report.ad_slot_name = _normalize_dimension(row.get("ad_slot_name"))
    report.requests = _safe_requests(row)
    report.responses_served = int(row["responses_served"])
    report.impressions = int(row["impressions"])
    report.clicks = int(row["clicks"])
    report.revenue = Decimal(str(row["revenue"])).quantize(Decimal("0.000001"))
    report.ecpm = Decimal(str(row["ecpm"])).quantize(Decimal("0.000001"))
    report.source_run_id = int(row["source_run_id"]) if row.get("source_run_id") is not None else None
    report.synced_at = utcnow()


def _upsert_site_daily(
    db: Session, *, account: ManagedAccount, node: ManagedNode, site: ManagedSite, row: dict[str, object]
) -> None:
    report_date = date.fromisoformat(str(row["report_date"]))
    report = db.query(SiteDailyReport).filter(SiteDailyReport.site_id == site.id, SiteDailyReport.report_date == report_date).first()
    if report is None:
        report = SiteDailyReport(account_id=account.id, node_id=node.id, site_id=site.id, report_date=report_date)
        db.add(report)
    report.requests = _safe_requests(row)
    report.responses_served = int(row["responses_served"])
    report.impressions = int(row["impressions"])
    report.clicks = int(row["clicks"])
    report.revenue = Decimal(str(row["revenue"])).quantize(Decimal("0.000001"))
    report.ecpm = Decimal(str(row["ecpm"])).quantize(Decimal("0.000001"))
    report.source_run_id = int(row["source_run_id"]) if row.get("source_run_id") is not None else None
    report.is_finalized = row.get("is_finalized") is True
    report.synced_at = utcnow()


def _set_dimension_metrics(report: object, row: dict[str, object]) -> None:
    report.ad_country_name = _normalize_dimension(row.get("ad_country_name"))
    report.ad_slot_name = _normalize_dimension(row.get("ad_slot_name"))
    report.requests = int(row.get("requests") or 0)
    report.responses_served = int(row.get("responses_served") or 0)
    report.impressions = int(row.get("impressions") or 0)
    report.clicks = int(row.get("clicks") or 0)
    report.revenue = Decimal(str(row.get("revenue") or 0)).quantize(Decimal("0.000001"))
    report.ecpm = Decimal(str(row.get("ecpm") or 0)).quantize(Decimal("0.000001"))
    report.coverage_rate = Decimal(str(row.get("coverage_rate") or 0)).quantize(Decimal("0.000000001"))
    report.click_through_rate = Decimal(str(row.get("click_through_rate") or 0)).quantize(Decimal("0.000000001"))
    report.impression_rate = Decimal(str(row.get("impression_rate") or 0)).quantize(Decimal("0.000000001"))
    report.coverage_hours = int(row.get("coverage_hours") or 0)
    report.expected_hours = int(row.get("expected_hours") or 0)
    report.is_complete = bool(row.get("is_complete", False))
    report.synced_at = utcnow()


def _upsert_account_daily_dimension(
    db: Session,
    *,
    account: ManagedAccount,
    row: dict[str, object],
) -> None:
    report_date = date.fromisoformat(str(row["report_date"]))
    country_code = _normalize_dimension(row.get("ad_country_code"))
    slot_id = _normalize_dimension(row.get("ad_slot_id"))
    source_kind = str(row.get("source_kind") or "authoritative_daily")
    report = (
        db.query(AccountDailyDimensionReport)
        .filter(
            AccountDailyDimensionReport.account_id == account.id,
            AccountDailyDimensionReport.report_date == report_date,
            AccountDailyDimensionReport.ad_country_code == country_code,
            AccountDailyDimensionReport.ad_slot_id == slot_id,
            AccountDailyDimensionReport.source_kind == source_kind,
        )
        .first()
    )
    if report is None:
        report = AccountDailyDimensionReport(
            account_id=account.id,
            report_date=report_date,
            ad_country_code=country_code,
            ad_slot_id=slot_id,
            source_kind=source_kind,
        )
        db.add(report)
    _set_dimension_metrics(report, row)


def _upsert_site_daily_dimension(
    db: Session,
    *,
    account: ManagedAccount,
    node: ManagedNode,
    site: ManagedSite,
    row: dict[str, object],
) -> None:
    report_date = date.fromisoformat(str(row["report_date"]))
    country_code = _normalize_dimension(row.get("ad_country_code"))
    slot_id = _normalize_dimension(row.get("ad_slot_id"))
    source_kind = str(row.get("source_kind") or "authoritative_daily")
    report = (
        db.query(SiteDailyDimensionReport)
        .filter(
            SiteDailyDimensionReport.site_id == site.id,
            SiteDailyDimensionReport.report_date == report_date,
            SiteDailyDimensionReport.ad_country_code == country_code,
            SiteDailyDimensionReport.ad_slot_id == slot_id,
            SiteDailyDimensionReport.source_kind == source_kind,
        )
        .first()
    )
    if report is None:
        report = SiteDailyDimensionReport(
            account_id=account.id,
            node_id=node.id,
            site_id=site.id,
            report_date=report_date,
            ad_country_code=country_code,
            ad_slot_id=slot_id,
            source_kind=source_kind,
        )
        db.add(report)
    _set_dimension_metrics(report, row)


def _upsert_link_daily(
    db: Session,
    *,
    account: ManagedAccount,
    node: ManagedNode,
    site: ManagedSite,
    link: ManagedLink,
    row: dict[str, object],
) -> None:
    report_date = date.fromisoformat(str(row["report_date"]))
    report = db.query(LinkDailyReport).filter(LinkDailyReport.link_id == link.id, LinkDailyReport.report_date == report_date).first()
    if report is None:
        report = LinkDailyReport(
            account_id=account.id,
            node_id=node.id,
            site_id=site.id,
            link_id=link.id,
            report_date=report_date,
        )
        db.add(report)
    report.responses_served = int(row["responses_served"])
    report.impressions = int(row["impressions"])
    report.clicks = int(row["clicks"])
    report.revenue = Decimal(str(row["revenue"])).quantize(Decimal("0.000001"))
    report.ecpm = Decimal(str(row["ecpm"])).quantize(Decimal("0.000001"))
    report.source_run_id = int(row["source_run_id"]) if row.get("source_run_id") is not None else None
    report.synced_at = utcnow()


def _sync_reports_for_date(
    db: Session,
    *,
    job: SyncJob,
    report_date: date,
    selected_node_keys: set[str] | None = None,
    report_scope: str = "both",
) -> None:
    params = {"report_date": report_date.isoformat()}
    account_hourly_dimension_result = DimensionPageResult([], True, None)
    site_hourly_dimension_result = DimensionPageResult([], True, None)
    if report_scope != "daily" and report_date >= DIMENSION_DATA_AVAILABLE_FROM:
        account_hourly_dimension_result = _fetch_dimension_rows_for_nodes(
            "/api/v1/operator/mid-platform/reports/account-hourly-dimensions",
            report_date=report_date,
            selected_node_keys=selected_node_keys,
        )
        site_hourly_dimension_result = _fetch_dimension_rows_for_nodes(
            "/api/v1/operator/mid-platform/reports/site-hourly-dimensions",
            report_date=report_date,
            selected_node_keys=selected_node_keys,
        )
        account_rows = account_hourly_dimension_result.items
        site_rows = site_hourly_dimension_result.items
    else:
        account_rows = _fetch_json("/api/v1/operator/mid-platform/reports/account-hourly", params=params).get("items", []) if report_scope != "daily" else []
        site_rows = _fetch_json("/api/v1/operator/mid-platform/reports/site-hourly", params=params).get("items", []) if report_scope != "daily" else []
    link_rows = _fetch_json("/api/v1/operator/mid-platform/reports/link-daily", params=params).get("items", []) if report_scope != "hourly" else []
    gray_release_enabled = bool(_configured_gray_node_keys())
    account_daily_requested = gray_release_enabled and report_scope != "hourly"
    site_daily_requested = gray_release_enabled and report_scope != "hourly"
    account_daily_rows = (
        _fetch_report_rows(
            "/api/v1/operator/mid-platform/reports/account-daily",
            report_date=report_date,
            selected_node_keys=selected_node_keys,
            scope_remote_nodes=True,
        )
        if gray_release_enabled and report_scope != "hourly"
        else []
    )
    site_daily_rows = (
        _fetch_report_rows(
            "/api/v1/operator/mid-platform/reports/site-daily",
            report_date=report_date,
            selected_node_keys=selected_node_keys,
            scope_remote_nodes=True,
        )
        if gray_release_enabled and report_scope != "hourly"
        else []
    )
    daily_dimension_node_keys = selected_node_keys or _configured_gray_node_keys()
    account_daily_dimension_result = DimensionPageResult([], True, None)
    site_daily_dimension_result = DimensionPageResult([], True, None)
    if report_scope != "hourly" and daily_dimension_node_keys and report_date >= DIMENSION_DATA_AVAILABLE_FROM:
        account_daily_dimension_result = _fetch_dimension_rows_for_nodes(
            "/api/v1/operator/mid-platform/reports/account-daily-dimensions",
            report_date=report_date,
            selected_node_keys=daily_dimension_node_keys,
        )
        site_daily_dimension_result = _fetch_dimension_rows_for_nodes(
            "/api/v1/operator/mid-platform/reports/site-daily-dimensions",
            report_date=report_date,
            selected_node_keys=daily_dimension_node_keys,
        )
    account_hourly_available = _account_hourly_available(db)
    site_hourly_available = _site_hourly_available(db)

    if selected_node_keys is not None:
        account_rows = [row for row in account_rows if str(row["node_account_key"]) in selected_node_keys]
        site_rows = [row for row in site_rows if str(row["node_account_key"]) in selected_node_keys]
        link_rows = [row for row in link_rows if str(row["node_account_key"]) in selected_node_keys]
        account_daily_rows = [row for row in account_daily_rows if str(row["node_account_key"]) in selected_node_keys]
        site_daily_rows = [row for row in site_daily_rows if str(row["node_account_key"]) in selected_node_keys]

    account_daily_rows = _finalized_report_rows(account_daily_rows)
    site_daily_rows = _finalized_report_rows(site_daily_rows)

    accounts_by_key = {row.external_account_key: row for row in db.query(ManagedAccount).all()}
    nodes_by_key = {row.node_account_key: row for row in db.query(ManagedNode).all()}
    sites_by_key = {(node.node_account_key, site.site_name): site for site in db.query(ManagedSite).all() for node in [nodes_by_key_by_id(db, site.node_id)]}
    links_by_key = {(node.node_account_key, link.link_key): link for link in db.query(ManagedLink).all() for node in [nodes_by_key_by_id(db, link.node_id)]}

    if account_hourly_dimension_result.empty_node_keys:
        _replace_empty_account_hourly_snapshots(
            db,
            report_date=report_date,
            node_keys=account_hourly_dimension_result.empty_node_keys,
        )
    if site_hourly_dimension_result.empty_node_keys:
        _replace_empty_site_hourly_snapshots(
            db,
            report_date=report_date,
            node_keys=site_hourly_dimension_result.empty_node_keys,
        )

    if account_rows and account_hourly_available:
        account_snapshots: set[tuple[int, str]] = set()
        for row in account_rows:
            account = accounts_by_key[str(row["node_account_key"])]
            account_snapshots.add((account.id, str(row.get("source_timezone") or "UTC")))
        for account_id, source_timezone in account_snapshots:
            _replace_account_hourly_snapshot(
                db,
                account_id=account_id,
                report_date=report_date,
                source_timezone=source_timezone,
            )
        for row in account_rows:
            account = accounts_by_key[str(row["node_account_key"])]
            _upsert_account_hourly(db, account=account, row=row)
        db.add(SyncJobItem(sync_job_id=job.id, resource_type="account_hourly", resource_date=report_date, status="success"))

    if report_scope != "hourly":
        if not gray_release_enabled and (report_scope == "daily" or not account_rows):
            account_daily_requested = True
            account_daily_rows = _fetch_json("/api/v1/operator/mid-platform/reports/account-daily", params=params).get("items", [])
            if selected_node_keys is not None:
                account_daily_rows = [row for row in account_daily_rows if str(row["node_account_key"]) in selected_node_keys]
            account_daily_rows = _finalized_report_rows(account_daily_rows)
        if account_daily_requested:
            for row in account_daily_rows:
                account = accounts_by_key[str(row["node_account_key"])]
                _upsert_account_daily(db, account=account, row=row)
            db.add(SyncJobItem(sync_job_id=job.id, resource_type="account_daily", resource_date=report_date, status="success"))

            if daily_dimension_node_keys and account_daily_dimension_result.dimension_data_available:
                finalized_account_ids = {
                    accounts_by_key[key].id for key in daily_dimension_node_keys if key in accounts_by_key
                }
                db.query(AccountDailyDimensionReport).filter(
                    AccountDailyDimensionReport.account_id.in_(finalized_account_ids),
                    AccountDailyDimensionReport.report_date == report_date,
                ).delete(synchronize_session=False)
                for row in account_daily_dimension_result.items:
                    account = accounts_by_key[str(row["node_account_key"])]
                    _upsert_account_daily_dimension(db, account=account, row=row)
                db.add(SyncJobItem(sync_job_id=job.id, resource_type="account_daily_dimensions", resource_date=report_date, status="success"))

    if site_rows and site_hourly_available:
        resolved_site_rows: list[tuple[ManagedAccount, ManagedNode, ManagedSite, dict[str, object]]] = []
        site_snapshots: set[tuple[int, str]] = set()
        for row in site_rows:
            account = accounts_by_key[str(row["node_account_key"])]
            node = nodes_by_key[str(row["node_account_key"])]
            site = _ensure_site_for_report_row(
                db,
                account=account,
                node=node,
                sites_by_key=sites_by_key,
                row=row,
            )
            resolved_site_rows.append((account, node, site, row))
            site_snapshots.add((site.id, str(row.get("source_timezone") or "UTC")))
        for site_id, source_timezone in site_snapshots:
            _replace_site_hourly_snapshot(
                db,
                site_id=site_id,
                report_date=report_date,
                source_timezone=source_timezone,
            )
        for account, node, site, row in resolved_site_rows:
            _upsert_site_hourly(db, account=account, node=node, site=site, row=row)
        db.add(SyncJobItem(sync_job_id=job.id, resource_type="site_hourly", resource_date=report_date, status="success"))

    if report_scope != "hourly":
        if not gray_release_enabled and (report_scope == "daily" or not site_rows):
            site_daily_requested = True
            site_daily_rows = _fetch_json("/api/v1/operator/mid-platform/reports/site-daily", params=params).get("items", [])
            if selected_node_keys is not None:
                site_daily_rows = [row for row in site_daily_rows if str(row["node_account_key"]) in selected_node_keys]
            site_daily_rows = _finalized_report_rows(site_daily_rows)
        if site_daily_requested:
            for row in site_daily_rows:
                account = accounts_by_key[str(row["node_account_key"])]
                node = nodes_by_key[str(row["node_account_key"])]
                site = _ensure_site_for_report_row(
                    db,
                    account=account,
                    node=node,
                    sites_by_key=sites_by_key,
                    row=row,
                )
                _upsert_site_daily(db, account=account, node=node, site=site, row=row)
            db.add(SyncJobItem(sync_job_id=job.id, resource_type="site_daily", resource_date=report_date, status="success"))

            if daily_dimension_node_keys and site_daily_dimension_result.dimension_data_available:
                finalized_account_ids = {
                    accounts_by_key[key].id for key in daily_dimension_node_keys if key in accounts_by_key
                }
                db.query(SiteDailyDimensionReport).filter(
                    SiteDailyDimensionReport.account_id.in_(finalized_account_ids),
                    SiteDailyDimensionReport.report_date == report_date,
                ).delete(synchronize_session=False)
                for row in site_daily_dimension_result.items:
                    account = accounts_by_key[str(row["node_account_key"])]
                    node = nodes_by_key[str(row["node_account_key"])]
                    site = _ensure_site_for_report_row(
                        db,
                        account=account,
                        node=node,
                        sites_by_key=sites_by_key,
                        row=row,
                    )
                    _upsert_site_daily_dimension(db, account=account, node=node, site=site, row=row)
                db.add(SyncJobItem(sync_job_id=job.id, resource_type="site_daily_dimensions", resource_date=report_date, status="success"))

    if report_scope != "hourly":
        for row in link_rows:
            account = accounts_by_key[str(row["node_account_key"])]
            node = nodes_by_key[str(row["node_account_key"])]
            site = _ensure_site_for_report_row(
                db,
                account=account,
                node=node,
                sites_by_key=sites_by_key,
                row=row,
            )
            link = _ensure_link_for_report_row(
                db,
                account=account,
                node=node,
                site=site,
                links_by_key=links_by_key,
                row=row,
            )
            _upsert_link_daily(db, account=account, node=node, site=site, link=link, row=row)
        db.add(SyncJobItem(sync_job_id=job.id, resource_type="link_daily", resource_date=report_date, status="success"))


def run_sync(
    db: Session,
    *,
    actor: User,
    start_date: date,
    end_date: date,
    sync_mode: str,
    sync_resources: bool = True,
    sync_reports: bool = True,
    node_ids: list[int] | None = None,
    report_scope: str = "both",
) -> SyncJob:
    if actor.role != "super_user":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="only super_user can trigger sync")
    if start_date > end_date:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="start_date must be before end_date")

    job = SyncJob(
        triggered_by_user_id=actor.id,
        sync_type=sync_mode,
        start_date=start_date,
        end_date=end_date,
        status="running",
        started_at=utcnow(),
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    selected_node_keys = _selected_node_keys(db, node_ids=node_ids)

    try:
        if sync_resources and selected_node_keys:
            _sync_resources(db, job=job, selected_node_keys=selected_node_keys)
        if sync_reports and selected_node_keys:
            for report_date in _iter_dates(start_date, end_date):
                _sync_reports_for_date(
                    db,
                    job=job,
                    report_date=report_date,
                    selected_node_keys=selected_node_keys,
                    report_scope=report_scope,
                )
        job.status = "success"
        job.finished_at = utcnow()
        record_audit_log(
            db,
            actor_user_id=actor.id,
            action_type="sync.run",
            target_type="sync_job",
            target_id=str(job.id),
            payload={
                "sync_mode": sync_mode,
                "start_date": start_date.isoformat(),
                "end_date": end_date.isoformat(),
                "sync_resources": sync_resources,
                "sync_reports": sync_reports,
                "node_ids": node_ids or [],
                "report_scope": report_scope,
                "status": "success",
            },
        )
        db.commit()
        db.refresh(job)
        return job
    except Exception as exc:
        db.rollback()
        failed_job = db.query(SyncJob).filter(SyncJob.id == job.id).one()
        failed_job.status = "failed"
        failed_job.error_message = str(exc)
        failed_job.finished_at = utcnow()
        db.add(failed_job)
        record_audit_log(
            db,
            actor_user_id=actor.id,
            action_type="sync.run",
            target_type="sync_job",
            target_id=str(job.id),
            payload={
                "sync_mode": sync_mode,
                "start_date": start_date.isoformat(),
                "end_date": end_date.isoformat(),
                "sync_resources": sync_resources,
                "sync_reports": sync_reports,
                "node_ids": node_ids or [],
                "status": "failed",
                "error_message": str(exc),
            },
        )
        db.commit()
        db.refresh(failed_job)
        raise


def _authoritative_daily_lock(node_id: int, report_date: date) -> Lock:
    key = (node_id, report_date)
    with _authoritative_daily_locks_guard:
        lock = _authoritative_daily_locks.get(key)
        if lock is None:
            lock = Lock()
            _authoritative_daily_locks[key] = lock
        return lock


def _run_authoritative_daily_sync_locked(
    db: Session,
    *,
    actor: User,
    node: ManagedNode,
    account: ManagedAccount,
    report_date: date,
    skip_existing: bool = False,
) -> dict[str, object | None]:
    if skip_existing:
        existing_daily = (
            db.query(AccountDailyReport.id)
            .filter(
                AccountDailyReport.account_id == account.id,
                AccountDailyReport.report_date == report_date,
            )
            .first()
        )
        if existing_daily is not None:
            return {"status": "skipped", "reason": "existing_daily", "job_id": None}

    sync_type = f"authoritative_daily:{node.id}"
    active_job = (
        db.query(SyncJob.id)
        .filter(
            SyncJob.sync_type == sync_type,
            SyncJob.start_date == report_date,
            SyncJob.end_date == report_date,
            SyncJob.status.in_({"pending", "running"}),
        )
        .first()
    )
    if active_job is not None:
        return {"status": "skipped", "reason": "active_job", "job_id": None}

    job = run_sync(
        db,
        actor=actor,
        start_date=report_date,
        end_date=report_date,
        sync_mode=sync_type,
        sync_resources=False,
        sync_reports=True,
        node_ids=[node.id],
        report_scope="daily",
    )
    return {"status": job.status, "reason": None, "job_id": job.id}


def run_authoritative_daily_sync(
    db: Session,
    *,
    actor: User,
    node_id: int,
    report_date: date,
    now: datetime | None = None,
    skip_existing: bool = False,
) -> dict[str, object | None]:
    if actor.role != "super_user":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="only super_user can trigger sync")

    node = db.query(ManagedNode).filter(ManagedNode.id == node_id).first()
    if node is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="managed node not found")
    if node.node_account_key not in _configured_gray_node_keys():
        return {"status": "skipped", "reason": "not_in_gray_release", "job_id": None}

    account = db.query(ManagedAccount).filter(ManagedAccount.id == node.account_id).one()
    timezone_name = account.default_display_timezone or "UTC"
    try:
        account_timezone = ZoneInfo(timezone_name)
    except ZoneInfoNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"invalid account timezone: {timezone_name}",
        ) from exc

    effective_now = now or utcnow()
    if effective_now.tzinfo is None:
        effective_now = effective_now.replace(tzinfo=timezone.utc)
    effective_now = effective_now.astimezone(timezone.utc)
    local_today = effective_now.astimezone(account_timezone).date()
    recent_business_days = {local_today - timedelta(days=offset) for offset in range(1, 4)}
    if report_date not in recent_business_days:
        return {"status": "skipped", "reason": "outside_scan_window", "job_id": None}

    ready_at = datetime.combine(
        report_date + timedelta(days=1),
        time(5, 0),
        tzinfo=account_timezone,
    ).astimezone(timezone.utc)
    if effective_now < ready_at:
        return {"status": "skipped", "reason": "not_ready", "job_id": None}

    with _authoritative_daily_lock(node.id, report_date):
        return _run_authoritative_daily_sync_locked(
            db,
            actor=actor,
            node=node,
            account=account,
            report_date=report_date,
            skip_existing=skip_existing,
        )
