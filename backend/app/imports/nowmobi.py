from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

import httpx
from sqlalchemy.orm import Session

from app.models.import_batch import ImportBatch
from app.models.import_staging_row import ImportStagingRow

from .service import preview_site_rows, preview_site_rows_with_created


class NowmobiClient:
    def __init__(
        self,
        *,
        base_url: str,
        api_key: str,
        uid: str,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._api_key = api_key
        self._uid = uid
        self._transport = transport

    def fetch_day(self, report_date: str) -> list[dict[str, object]]:
        rows: list[dict[str, object]] = []
        with httpx.Client(timeout=20, transport=self._transport) as client:
            for page in range(1, 10_001):
                try:
                    response = client.get(
                        f"{self._base_url}/api/adxh5",
                        params={
                            "apikey": self._api_key,
                            "uid": self._uid,
                            "date": report_date,
                            "page": page,
                            "limit": 500,
                            "groupby": "domain",
                        },
                    )
                    response.raise_for_status()
                    payload = response.json()
                except (httpx.HTTPError, ValueError) as exc:
                    raise RuntimeError("Nowmobi request failed") from exc
                page_rows = payload.get("list", [])
                if not isinstance(page_rows, list):
                    raise ValueError("Nowmobi response list must be a list")
                if not page_rows:
                    return rows
                rows.extend(page_rows)
        raise ValueError("Nowmobi pagination exceeded limit")


def adapt_nowmobi_rows(rows: list[dict[str, object]], *, source_currency: str) -> list[dict[str, object]]:
    """Convert Nowmobi daily API rows into the existing import-row contract."""
    adapted: list[dict[str, object]] = []
    for row in rows:
        dt = str(row["dt"])
        adapted.append(
            {
                "external_site_key": str(row.get("domain") or row["link"]),
                "report_date": date.fromisoformat(dt[:10]).isoformat(),
                "requests": int(row.get("req") or 0),
                "responses_served": int(row.get("req_ref") or 0),
                "impressions": int(row.get("imp") or 0),
                "clicks": int(row.get("click") or 0),
                "revenue": str(Decimal(str(row.get("income") or "0"))),
                "source_currency": source_currency,
                "source_timezone": "Asia/Shanghai",
            }
        )
    merged: dict[tuple[str, str], dict[str, object]] = {}
    for row in adapted:
        key = (str(row["external_site_key"]), str(row["report_date"]))
        existing = merged.get(key)
        if existing is None:
            merged[key] = row
            continue
        for field in ("requests", "responses_served", "impressions", "clicks"):
            existing[field] = int(existing[field]) + int(row[field])
        existing["revenue"] = str(Decimal(str(existing["revenue"])) + Decimal(str(row["revenue"])))
    return list(merged.values())


def preview_nowmobi_day(
    db: Session,
    *,
    actor_user_id: int | None,
    client: NowmobiClient,
    report_date: str,
    source_currency: str,
) -> tuple[ImportBatch, list[ImportStagingRow]]:
    return preview_site_rows(
        db,
        actor_user_id=actor_user_id,
        source_type="external_api",
        source_key=f"nowmobi:{client._uid}",
        rows=adapt_nowmobi_rows(client.fetch_day(report_date), source_currency=source_currency),
    )


def preview_nowmobi_range(
    db: Session,
    *,
    actor_user_id: int | None,
    client: NowmobiClient,
    start_date: str,
    end_date: str,
    source_currency: str,
) -> list[tuple[ImportBatch, list[ImportStagingRow]]]:
    current = date.fromisoformat(start_date)
    end = date.fromisoformat(end_date)
    results: list[tuple[ImportBatch, list[ImportStagingRow]]] = []
    created_batch_ids: list[int] = []
    try:
        while current <= end:
            adapted_rows = adapt_nowmobi_rows(client.fetch_day(current.isoformat()), source_currency=source_currency)
            if not adapted_rows:
                current += timedelta(days=1)
                continue
            batch, rows, created = preview_site_rows_with_created(
                db, actor_user_id=actor_user_id, source_type="external_api", source_key=f"nowmobi:{client._uid}", rows=adapted_rows,
            )
            results.append((batch, rows))
            if created:
                created_batch_ids.append(batch.id)
            current += timedelta(days=1)
    except Exception:
        if created_batch_ids:
            db.query(ImportStagingRow).filter(ImportStagingRow.import_batch_id.in_(created_batch_ids)).delete(synchronize_session=False)
            db.query(ImportBatch).filter(ImportBatch.id.in_(created_batch_ids), ImportBatch.status == "preview").delete(synchronize_session=False)
            db.commit()
        raise
    return results
