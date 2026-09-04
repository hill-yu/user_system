from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

import httpx
from sqlalchemy.orm import Session
from zoneinfo import ZoneInfo

from app.models.external_resource_mapping import ExternalResourceMapping
from app.models.managed_account import ManagedAccount
from app.models.managed_node import ManagedNode
from app.models.managed_site import ManagedSite
from app.models.import_batch import ImportBatch
from app.models.import_staging_row import ImportStagingRow
from app.models.imported_site_report import ImportedSiteReport

from .service import confirm_batch, preview_site_rows_with_created


_COLUMNS = {
    "Dimension.DATE",
    "Dimension.SITE_NAME",
    "Column.AD_EXCHANGE_LINE_ITEM_LEVEL_IMPRESSIONS",
    "Column.AD_EXCHANGE_LINE_ITEM_LEVEL_CLICKS",
    "Column.AD_EXCHANGE_TOTAL_REQUESTS",
    "Column.AD_EXCHANGE_MATCH_RATE",
    "Column.AD_EXCHANGE_LINE_ITEM_LEVEL_REVENUE",
}
_DNS_LABEL = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")


@dataclass(frozen=True)
class TagAdAutoSyncResult:
    status: str
    report_date: str
    batch_id: int
    row_count: int


class TagAdClient:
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

    def fetch_day(self, report_date: str) -> bytes:
        day = date.fromisoformat(report_date).isoformat()
        with httpx.Client(timeout=30, transport=self._transport) as client:
            try:
                response = client.post(
                    f"{self._base_url}/v1/report/getReport",
                    headers={"Authorization": f"Bearer {self._api_key}"},
                    json={"fromDate": f"{day} 00:00", "toDate": f"{day} 23:59", "timeZone": "Asia/Shanghai"},
                )
                response.raise_for_status()
                report_url = response.json()["reportUrl"]
                if not isinstance(report_url, str) or not report_url:
                    raise ValueError("missing report URL")
            except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
                raise RuntimeError("Tag.ad report generation failed") from exc
            try:
                report = client.get(report_url)
                report.raise_for_status()
                return report.content
            except httpx.HTTPError as exc:
                raise RuntimeError("Tag.ad report download failed") from exc


def _integer(value: str, field: str) -> int:
    try:
        parsed = int(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"invalid {field}") from exc
    if parsed < 0:
        raise ValueError(f"invalid {field}")
    return parsed


def _decimal(value: str, field: str) -> Decimal:
    try:
        parsed = Decimal(value)
    except (InvalidOperation, TypeError) as exc:
        raise ValueError(f"invalid {field}") from exc
    if parsed < 0:
        raise ValueError(f"invalid {field}")
    return parsed


def adapt_tag_ad_csv(content: bytes | str, *, report_date: str) -> list[dict[str, object]]:
    expected_date = date.fromisoformat(report_date).isoformat()
    text = content.decode("utf-8-sig") if isinstance(content, bytes) else content
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames or not _COLUMNS.issubset(reader.fieldnames):
        raise ValueError("Tag.ad CSV is missing required columns")
    merged: dict[tuple[str, str], dict[str, object]] = {}
    for raw in reader:
        row_date = date.fromisoformat(raw["Dimension.DATE"]).isoformat()
        if row_date != expected_date:
            continue
        site = raw["Dimension.SITE_NAME"].strip().lower()
        if not site:
            raise ValueError("Tag.ad site is required")
        requests = _integer(raw["Column.AD_EXCHANGE_TOTAL_REQUESTS"], "requests")
        match_rate = _decimal(raw["Column.AD_EXCHANGE_MATCH_RATE"], "match rate")
        if match_rate > 1:
            raise ValueError("invalid match rate")
        item = merged.setdefault((row_date, site), {
            "external_site_key": site,
            "report_date": row_date,
            "requests": 0,
            "responses_served": 0,
            "impressions": 0,
            "clicks": 0,
            "revenue": Decimal("0"),
            "source_currency": "USD",
            "source_timezone": "Asia/Shanghai",
        })
        item["requests"] = int(item["requests"]) + requests
        item["responses_served"] = int(item["responses_served"]) + int(
            (Decimal(requests) * match_rate).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        )
        item["impressions"] = int(item["impressions"]) + _integer(
            raw["Column.AD_EXCHANGE_LINE_ITEM_LEVEL_IMPRESSIONS"], "impressions"
        )
        item["clicks"] = int(item["clicks"]) + _integer(
            raw["Column.AD_EXCHANGE_LINE_ITEM_LEVEL_CLICKS"], "clicks"
        )
        item["revenue"] = Decimal(str(item["revenue"])) + (
            _decimal(raw["Column.AD_EXCHANGE_LINE_ITEM_LEVEL_REVENUE"], "revenue") / Decimal("1000000")
        )
    if not merged:
        raise ValueError("Tag.ad requested UTC day is missing")
    return [merged[key] for key in sorted(merged)]


def _eligible_site(value: str) -> bool:
    if len(value) > 253 or any(not _DNS_LABEL.fullmatch(label) for label in value.split(".")):
        return False
    return value == "extravelink.com" or value.endswith(".extravelink.com")


def ensure_extravelink_resources(db: Session, site_names: list[str]) -> tuple[dict[str, int], int]:
    eligible_names = {
        raw_name.strip().lower() for raw_name in site_names
        if _eligible_site(raw_name.strip().lower())
    }
    if not eligible_names:
        return {}, 0

    account = db.query(ManagedAccount).filter_by(external_account_key="tag-ad:extravelink.com").first()
    if account is None:
        account = ManagedAccount(
            external_account_key="tag-ad:extravelink.com",
            account_name="extravelink.com",
            network_code=None,
            status="active",
            currency="USD",
            display_currency="USD",
            default_display_timezone="Asia/Shanghai",
        )
        db.add(account)
        db.flush()
    elif (account.currency, account.display_currency) != ("USD", "USD"):
        raise ValueError("incompatible extravelink.com account configuration")
    elif account.default_display_timezone == "UTC":
        has_confirmed = db.query(ImportBatch).filter_by(source_key="tag_ad", status="confirmed").first() is not None
        has_active = db.query(ImportedSiteReport).filter_by(
            source_type="external_api", source_key="tag_ad", is_active=True
        ).first() is not None
        if has_confirmed or has_active:
            raise ValueError("cannot migrate active Tag.ad account timezone")
        account.default_display_timezone = "Asia/Shanghai"
        db.flush()
    elif account.default_display_timezone != "Asia/Shanghai":
        raise ValueError("incompatible extravelink.com account configuration")

    node = db.query(ManagedNode).filter_by(node_account_key="tag-ad:extravelink.com").first()
    if node is None:
        node = ManagedNode(
            account_id=account.id,
            node_name="extravelink.com",
            report_base_url="https://api.tag.ad",
            node_account_key="tag-ad:extravelink.com",
            status="active",
        )
        db.add(node)
        db.flush()
    elif node.account_id != account.id or node.node_name != "extravelink.com":
        raise ValueError("incompatible extravelink.com node configuration")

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
            source_type="external_api", source_key="tag_ad", external_site_key=name
        ).first()
        if mapping is None:
            db.add(ExternalResourceMapping(
                source_type="external_api", source_key="tag_ad", external_site_key=name, site_id=site.id,
                created_by=None,
            ))
        elif mapping.site_id != site.id:
            raise ValueError("incompatible Tag.ad site mapping")
        mappings[name] = site.id
    db.flush()
    return mappings, created


def preview_tag_ad_range(
    db: Session,
    *,
    actor_user_id: int | None,
    client: TagAdClient,
    start_date: str,
    end_date: str,
) -> list[tuple[ImportBatch, list[ImportStagingRow]]]:
    current = date.fromisoformat(start_date)
    end = date.fromisoformat(end_date)
    downloaded: list[tuple[str, list[dict[str, object]]]] = []
    original_account = db.query(ManagedAccount).filter_by(external_account_key="tag-ad:extravelink.com").first()
    original_node = db.query(ManagedNode).filter_by(node_account_key="tag-ad:extravelink.com").first()
    original_site_ids = (
        {row.id for row in db.query(ManagedSite).filter_by(node_id=original_node.id).all()}
        if original_node else set()
    )
    original_mapping_ids = {
        row.id for row in db.query(ExternalResourceMapping).filter_by(
            source_type="external_api", source_key="tag_ad"
        ).all()
    }
    created_batch_ids: list[int] = []
    try:
        while current <= end:
            content = client.fetch_day(current.isoformat())
            rows = adapt_tag_ad_csv(content, report_date=current.isoformat()) if content.strip() else []
            downloaded.append((current.isoformat(), rows))
            current += timedelta(days=1)

        results: list[tuple[ImportBatch, list[ImportStagingRow]]] = []
        for _, rows in downloaded:
            if not rows:
                continue
            mappings, _ = ensure_extravelink_resources(
                db, [str(row["external_site_key"]) for row in rows]
            )
            batch, staging, created = preview_site_rows_with_created(
                db,
                actor_user_id=actor_user_id,
                source_type="external_api",
                source_key="tag_ad",
                rows=rows,
                mappings=mappings,
            )
            results.append((batch, staging))
            if created:
                created_batch_ids.append(batch.id)
        return results
    except Exception:
        db.rollback()
        if created_batch_ids:
            db.query(ImportStagingRow).filter(ImportStagingRow.import_batch_id.in_(created_batch_ids)).delete(
                synchronize_session=False
            )
            db.query(ImportBatch).filter(
                ImportBatch.id.in_(created_batch_ids), ImportBatch.status == "preview"
            ).delete(synchronize_session=False)
        db.query(ExternalResourceMapping).filter(
            ExternalResourceMapping.source_type == "external_api",
            ExternalResourceMapping.source_key == "tag_ad",
            ~ExternalResourceMapping.id.in_(original_mapping_ids),
        ).delete(synchronize_session=False)
        tag_node = db.query(ManagedNode).filter_by(node_account_key="tag-ad:extravelink.com").first()
        if tag_node:
            db.query(ManagedSite).filter(
                ManagedSite.node_id == tag_node.id, ~ManagedSite.id.in_(original_site_ids)
            ).delete(synchronize_session=False)
            if original_node is None:
                db.delete(tag_node)
        if original_account is None:
            tag_account = db.query(ManagedAccount).filter_by(
                external_account_key="tag-ad:extravelink.com"
            ).first()
            if tag_account:
                db.delete(tag_account)
        db.commit()
        raise


def auto_sync_tag_ad_today(
    db: Session,
    *,
    actor_user_id: int | None,
    client: TagAdClient,
    now: datetime | None = None,
) -> TagAdAutoSyncResult:
    shanghai_now = (now or datetime.now(timezone.utc)).astimezone(ZoneInfo("Asia/Shanghai"))
    today = shanghai_now.date().isoformat()
    content = client.fetch_day(today)
    rows = adapt_tag_ad_csv(content, report_date=today)
    mappings, _ = ensure_extravelink_resources(
        db, [str(row["external_site_key"]) for row in rows]
    )
    batch, staging, created = preview_site_rows_with_created(
        db,
        actor_user_id=actor_user_id,
        source_type="external_api",
        source_key="tag_ad",
        rows=rows,
        mappings=mappings,
    )
    if not created and batch.status == "confirmed":
        return TagAdAutoSyncResult("skipped", today, batch.id, len(staging))
    if batch.status != "preview":
        raise ValueError("Tag.ad automatic import batch is not confirmable")
    if any(row.mapping_status != "mapped" for row in staging):
        raise ValueError("Tag.ad automatic import contains unmatched sites")
    confirm_batch(db, batch_id=batch.id, actor_user_id=actor_user_id)
    return TagAdAutoSyncResult("confirmed", today, batch.id, len(staging))
