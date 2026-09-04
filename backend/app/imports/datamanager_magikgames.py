from __future__ import annotations

from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from typing import Any

import httpx
import re
from dataclasses import dataclass
from sqlalchemy.orm import Session
from zoneinfo import ZoneInfo

from app.models.external_resource_mapping import ExternalResourceMapping
from app.models.import_batch import ImportBatch
from app.models.import_staging_row import ImportStagingRow
from app.models.imported_site_report import ImportedSiteReport
from app.models.managed_account import ManagedAccount
from app.models.managed_node import ManagedNode
from app.models.managed_site import ManagedSite

from .service import confirm_batch, preview_site_rows_with_created, revert_batch


_REQUIRED_FIELDS = {
    "Date",
    "AppID",
    "Requests",
    "MatchRequests",
    "Impressions",
    "Clicks",
    "Revenue",
    "Currency",
}
_DNS_LABEL = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")


@dataclass(frozen=True)
class DataManagerSyncResult:
    status: str
    report_date: str
    batch_id: int
    row_count: int


class DataManagerClient:
    def __init__(
        self,
        *,
        base_url: str,
        api_key: str,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._api_key = api_key
        self._transport = transport

    def fetch_range(self, start_date: str, end_date: str) -> list[dict[str, Any]]:
        start = date.fromisoformat(start_date).isoformat()
        end = date.fromisoformat(end_date).isoformat()
        if start > end:
            raise ValueError("start date must not exceed end date")
        records: list[dict[str, Any]] = []
        page = 1
        expected_total: int | None = None
        try:
            with httpx.Client(timeout=30, transport=self._transport) as client:
                while True:
                    response = client.get(
                        f"{self._base_url}/api/external/reports/all",
                        headers={"X-API-Key": self._api_key},
                        params={
                            "start_date": start,
                            "end_date": end,
                            "page": page,
                            "pageSize": 1000,
                        },
                    )
                    response.raise_for_status()
                    payload = response.json()
                    if not isinstance(payload, dict) or payload.get("code") != 0:
                        raise ValueError("invalid business response")
                    data = payload.get("data")
                    if not isinstance(data, dict):
                        raise ValueError("invalid response data")
                    items = data.get("list")
                    total = data.get("total")
                    response_page = data.get("page")
                    size = data.get("size")
                    if (
                        not isinstance(items, list)
                        or isinstance(total, bool)
                        or not isinstance(total, int)
                        or total < 0
                        or response_page != page
                        or isinstance(size, bool)
                        or not isinstance(size, int)
                        or size <= 0
                        or any(not isinstance(item, dict) for item in items)
                    ):
                        raise ValueError("invalid pagination response")
                    if expected_total is None:
                        expected_total = total
                    elif total != expected_total:
                        raise ValueError("pagination total changed")
                    records.extend(items)
                    if len(records) == expected_total:
                        return records
                    if not items or len(records) > expected_total:
                        raise ValueError("incomplete pagination response")
                    page += 1
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
            raise RuntimeError("DataManager report fetch failed") from exc


def _integer(record: dict[str, Any], field: str) -> int:
    value = record[field]
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"invalid {field}")
    return value


def _decimal(record: dict[str, Any], field: str) -> Decimal:
    try:
        value = Decimal(str(record[field]))
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise ValueError(f"invalid {field}") from exc
    if not value.is_finite() or value < 0:
        raise ValueError(f"invalid {field}")
    return value


def adapt_datamanager_rows(
    records: list[dict[str, Any]],
    *,
    start_date: str,
    end_date: str,
    strict_range: bool = False,
) -> list[dict[str, object]]:
    start = date.fromisoformat(start_date)
    end = date.fromisoformat(end_date)
    if start > end:
        raise ValueError("start date must not exceed end date")
    merged: dict[tuple[str, str], dict[str, object]] = {}
    for record in records:
        if not _REQUIRED_FIELDS.issubset(record):
            raise ValueError("DataManager record is missing required fields")
        try:
            reported_at = datetime.fromisoformat(str(record["Date"]))
        except ValueError as exc:
            raise ValueError("invalid Date") from exc
        if reported_at.utcoffset() != timedelta(hours=8):
            raise ValueError("DataManager date must use Asia/Shanghai offset")
        report_day = reported_at.date()
        if not start <= report_day <= end:
            if strict_range:
                raise ValueError("DataManager record is outside requested range")
            continue
        site = str(record["AppID"]).strip().lower()
        if not site:
            raise ValueError("DataManager AppID is required")
        currency = str(record["Currency"] or "").strip().upper()
        if currency and currency != "USD":
            raise ValueError("DataManager currency must be USD")
        requests = _integer(record, "Requests")
        responses = _integer(record, "MatchRequests")
        if responses > requests:
            raise ValueError("MatchRequests must not exceed Requests")
        key = (report_day.isoformat(), site)
        item = merged.setdefault(key, {
            "external_site_key": site,
            "report_date": report_day.isoformat(),
            "requests": 0,
            "responses_served": 0,
            "impressions": 0,
            "clicks": 0,
            "revenue": Decimal("0"),
            "source_currency": "USD",
            "source_timezone": "Asia/Shanghai",
        })
        item["requests"] = int(item["requests"]) + requests
        item["responses_served"] = int(item["responses_served"]) + responses
        item["impressions"] = int(item["impressions"]) + _integer(record, "Impressions")
        item["clicks"] = int(item["clicks"]) + _integer(record, "Clicks")
        item["revenue"] = Decimal(str(item["revenue"])) + _decimal(record, "Revenue")
    return [merged[key] for key in sorted(merged)]


def _eligible_site(value: str) -> bool:
    return len(value) <= 253 and all(
        _DNS_LABEL.fullmatch(label) for label in value.split(".")
    )


def _validate_site_scope(rows: list[dict[str, object]]) -> None:
    if any(not _eligible_site(str(row["external_site_key"])) for row in rows):
        raise ValueError("DataManager AppID is not a valid DNS hostname")


def ensure_magikgames_resources(db: Session, site_names: list[str]) -> tuple[dict[str, int], int]:
    eligible_names = {
        name for raw_name in site_names
        if (name := raw_name.strip().lower()) and _eligible_site(name)
    }
    if not eligible_names:
        return {}, 0

    account = db.query(ManagedAccount).filter_by(external_account_key="datamanager:magikgames").first()
    if account is None:
        account = ManagedAccount(
            external_account_key="datamanager:magikgames",
            account_name="magikgames",
            network_code=None,
            status="active",
            currency="USD",
            display_currency="USD",
            default_display_timezone="Asia/Shanghai",
        )
        db.add(account)
        db.flush()
    elif (
        account.account_name != "magikgames"
        or account.currency != "USD"
        or account.display_currency != "USD"
        or account.default_display_timezone != "Asia/Shanghai"
    ):
        raise ValueError("incompatible magikgames account configuration")

    node = db.query(ManagedNode).filter_by(node_account_key="datamanager:magikgames").first()
    if node is None:
        node = ManagedNode(
            account_id=account.id,
            node_name="magikgames",
            report_base_url="https://datamanager.leiyanggame.com",
            node_account_key="datamanager:magikgames",
            status="active",
        )
        db.add(node)
        db.flush()
    elif node.account_id != account.id or node.node_name != "magikgames":
        raise ValueError("incompatible magikgames node configuration")

    mappings: dict[str, int] = {}
    created = 0
    for name in sorted(eligible_names):
        site = db.query(ManagedSite).filter_by(node_id=node.id, site_name=name).first()
        if site is None:
            site = ManagedSite(account_id=account.id, node_id=node.id, site_name=name, status="active")
            db.add(site)
            db.flush()
            created += 1
        mapping = db.query(ExternalResourceMapping).filter_by(
            source_type="external_api",
            source_key="datamanager_magikgames",
            external_site_key=name,
        ).first()
        if mapping is None:
            db.add(ExternalResourceMapping(
                source_type="external_api",
                source_key="datamanager_magikgames",
                external_site_key=name,
                site_id=site.id,
                created_by=None,
            ))
        elif mapping.site_id != site.id:
            raise ValueError("incompatible DataManager site mapping")
        mappings[name] = site.id
    db.flush()
    return mappings, created


def _sync_day_rows(
    db: Session,
    *,
    actor_user_id: int | None,
    report_date: str,
    rows: list[dict[str, object]],
    mappings: dict[str, int],
) -> DataManagerSyncResult:
    if not rows:
        raise ValueError("DataManager requested day is missing")
    batch, staging, created = preview_site_rows_with_created(
        db,
        actor_user_id=actor_user_id,
        source_type="external_api",
        source_key="datamanager_magikgames",
        rows=rows,
        mappings=mappings,
    )
    if not created and batch.status == "confirmed":
        return DataManagerSyncResult("skipped", report_date, batch.id, len(staging))
    if batch.status != "preview":
        raise ValueError("DataManager automatic import batch is not confirmable")
    if any(row.mapping_status != "mapped" for row in staging):
        raise ValueError("DataManager automatic import contains unmatched sites")
    confirm_batch(db, batch_id=batch.id, actor_user_id=actor_user_id)
    return DataManagerSyncResult("confirmed", report_date, batch.id, len(staging))


def auto_sync_datamanager_today(
    db: Session,
    *,
    actor_user_id: int | None,
    client: DataManagerClient,
    now: datetime | None = None,
) -> DataManagerSyncResult:
    shanghai_now = (now or datetime.now().astimezone()).astimezone(ZoneInfo("Asia/Shanghai"))
    today = shanghai_now.date().isoformat()
    records = client.fetch_range(today, today)
    rows = adapt_datamanager_rows(records, start_date=today, end_date=today)
    _validate_site_scope(rows)
    mappings, _ = ensure_magikgames_resources(
        db, [str(row["external_site_key"]) for row in rows]
    )
    return _sync_day_rows(
        db,
        actor_user_id=actor_user_id,
        report_date=today,
        rows=rows,
        mappings=mappings,
    )


def backfill_datamanager_range(
    db: Session,
    *,
    actor_user_id: int | None,
    client: DataManagerClient,
    start_date: str,
    end_date: str,
) -> list[DataManagerSyncResult]:
    start = date.fromisoformat(start_date)
    end = date.fromisoformat(end_date)
    if end < start or (end - start).days > 6:
        raise ValueError("date range must be between one and seven days")
    records = client.fetch_range(start.isoformat(), end.isoformat())
    rows = adapt_datamanager_rows(
        records,
        start_date=start.isoformat(),
        end_date=end.isoformat(),
        strict_range=True,
    )
    _validate_site_scope(rows)
    original_account = db.query(ManagedAccount).filter_by(external_account_key="datamanager:magikgames").first()
    original_node = db.query(ManagedNode).filter_by(node_account_key="datamanager:magikgames").first()
    original_site_ids = (
        {row.id for row in db.query(ManagedSite).filter_by(node_id=original_node.id).all()}
        if original_node else set()
    )
    original_mapping_ids = {
        row.id for row in db.query(ExternalResourceMapping).filter_by(
            source_type="external_api", source_key="datamanager_magikgames"
        ).all()
    }
    original_batch_ids = {
        row.id for row in db.query(ImportBatch).filter_by(
            source_type="external_api", source_key="datamanager_magikgames"
        ).all()
    }
    results: list[DataManagerSyncResult] = []
    newly_confirmed: list[int] = []
    try:
        mappings, _ = ensure_magikgames_resources(
            db, [str(row["external_site_key"]) for row in rows]
        )
        current = start
        while current <= end:
            day = current.isoformat()
            day_rows = [row for row in rows if row["report_date"] == day]
            if day_rows:
                result = _sync_day_rows(
                    db,
                    actor_user_id=actor_user_id,
                    report_date=day,
                    rows=day_rows,
                    mappings=mappings,
                )
                results.append(result)
                if result.status == "confirmed":
                    newly_confirmed.append(result.batch_id)
            current += timedelta(days=1)
        return results
    except Exception:
        db.rollback()
        for batch_id in reversed(newly_confirmed):
            batch = db.query(ImportBatch).filter_by(id=batch_id, status="confirmed").first()
            if batch is not None:
                revert_batch(db, batch_id=batch.id, actor_user_id=actor_user_id)
        new_batch_ids = {
            row.id for row in db.query(ImportBatch).filter_by(
                source_type="external_api", source_key="datamanager_magikgames"
            ).all()
        } - original_batch_ids
        if new_batch_ids:
            db.query(ImportedSiteReport).filter(
                ImportedSiteReport.import_batch_id.in_(new_batch_ids)
            ).delete(synchronize_session=False)
            db.query(ImportStagingRow).filter(
                ImportStagingRow.import_batch_id.in_(new_batch_ids)
            ).delete(synchronize_session=False)
            db.query(ImportBatch).filter(ImportBatch.id.in_(new_batch_ids)).delete(synchronize_session=False)
        db.query(ExternalResourceMapping).filter(
            ExternalResourceMapping.source_type == "external_api",
            ExternalResourceMapping.source_key == "datamanager_magikgames",
            ~ExternalResourceMapping.id.in_(original_mapping_ids),
        ).delete(synchronize_session=False)
        node = db.query(ManagedNode).filter_by(node_account_key="datamanager:magikgames").first()
        if node is not None:
            db.query(ManagedSite).filter(
                ManagedSite.node_id == node.id,
                ~ManagedSite.id.in_(original_site_ids),
            ).delete(synchronize_session=False)
            if original_node is None:
                db.delete(node)
        if original_account is None:
            account = db.query(ManagedAccount).filter_by(external_account_key="datamanager:magikgames").first()
            if account is not None:
                db.delete(account)
        db.commit()
        raise
