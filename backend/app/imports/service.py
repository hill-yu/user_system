from __future__ import annotations

import hashlib
import json
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.audit.service import record_audit_log
from app.models.external_resource_mapping import ExternalResourceMapping
from app.models.import_batch import ImportBatch
from app.models.import_staging_row import ImportStagingRow
from app.models.imported_site_report import ImportedSiteReport
from app.models.managed_site import ManagedSite
from app.models.managed_account import ManagedAccount


_VALID_SOURCE_TYPES = {"manual", "external_api"}


def _bad_request(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=detail)


def _parse_date(value: object) -> date:
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value))
    except ValueError as exc:
        raise _bad_request("report_date must use YYYY-MM-DD") from exc


def _parse_int(value: object, field: str) -> int:
    try:
        parsed = int(value or 0)
    except (TypeError, ValueError) as exc:
        raise _bad_request(f"{field} must be an integer") from exc
    if parsed < 0:
        raise _bad_request(f"{field} must not be negative")
    return parsed


def _parse_revenue(value: object) -> Decimal:
    try:
        parsed = Decimal(str(value or "0"))
    except (InvalidOperation, ValueError) as exc:
        raise _bad_request("revenue must be a decimal") from exc
    if parsed < 0:
        raise _bad_request("revenue must not be negative")
    return parsed.quantize(Decimal("0.000001"))


def _mapping_for(db: Session, *, source_type: str, source_key: str, external_site_key: str) -> int | None:
    row = (
        db.query(ExternalResourceMapping)
        .filter(
            ExternalResourceMapping.source_type == source_type,
            ExternalResourceMapping.source_key == source_key,
            ExternalResourceMapping.external_site_key == external_site_key,
        )
        .first()
    )
    return row.site_id if row is not None else None


def preview_site_rows(
    db: Session,
    *,
    actor_user_id: int | None,
    source_type: str,
    source_key: str,
    rows: list[dict[str, object]],
    mappings: dict[str, int] | None = None,
    allowed_site_ids: set[int] | None = None,
) -> tuple[ImportBatch, list[ImportStagingRow]]:
    batch, staging_rows, _ = preview_site_rows_with_created(
        db, actor_user_id=actor_user_id, source_type=source_type, source_key=source_key,
        rows=rows, mappings=mappings, allowed_site_ids=allowed_site_ids,
    )
    return batch, staging_rows


def preview_site_rows_with_created(
    db: Session,
    *,
    actor_user_id: int | None,
    source_type: str,
    source_key: str,
    rows: list[dict[str, object]],
    mappings: dict[str, int] | None = None,
    allowed_site_ids: set[int] | None = None,
) -> tuple[ImportBatch, list[ImportStagingRow], bool]:
    if source_type not in _VALID_SOURCE_TYPES:
        raise _bad_request("source_type must be manual or external_api")
    if not source_key.strip():
        raise _bad_request("source_key is required")
    if not rows:
        raise _bad_request("at least one row is required")

    mappings = mappings or {}
    seen_site_dates: set[tuple[str, date]] = set()
    content_hash = hashlib.sha256(json.dumps(rows, ensure_ascii=False, sort_keys=True, default=str).encode()).hexdigest()
    existing_batch = (
        db.query(ImportBatch)
        .filter(
            ImportBatch.source_type == source_type,
            ImportBatch.source_key == source_key.strip(),
            ImportBatch.content_hash == content_hash,
        )
        .order_by(ImportBatch.id.desc())
        .first()
    )
    if existing_batch is not None:
        if actor_user_id is not None and existing_batch.actor_user_id != actor_user_id:
            existing_batch = None
    if existing_batch is not None:
        existing_rows = (
            db.query(ImportStagingRow)
            .filter(ImportStagingRow.import_batch_id == existing_batch.id)
            .order_by(ImportStagingRow.row_number)
            .all()
        )
        if allowed_site_ids is not None and any(
            row.mapped_site_id is not None and row.mapped_site_id not in allowed_site_ids
            for row in existing_rows
        ):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="mapped site outside user scope")
        return existing_batch, existing_rows, False
    batch = ImportBatch(
        source_type=source_type,
        source_key=source_key.strip(),
        status="preview",
        actor_user_id=actor_user_id,
        content_hash=content_hash,
        summary_json=json.dumps({"row_count": len(rows)}, ensure_ascii=False),
    )
    db.add(batch)
    db.flush()

    staging_rows: list[ImportStagingRow] = []
    for number, raw_row in enumerate(rows, start=1):
        external_site_key = str(raw_row.get("external_site_key", "")).strip()
        if not external_site_key:
            raise _bad_request("external_site_key is required")
        report_date = _parse_date(raw_row.get("report_date"))
        duplicate_key = (external_site_key, report_date)
        if duplicate_key in seen_site_dates:
            raise _bad_request("duplicate external_site_key and report_date in one batch")
        seen_site_dates.add(duplicate_key)
        currency = str(raw_row.get("source_currency", "")).upper().strip()
        if not currency or len(currency) > 10:
            raise _bad_request("source_currency is required")
        timezone_name = str(raw_row.get("source_timezone", "")).strip()
        try:
            ZoneInfo(timezone_name)
        except ZoneInfoNotFoundError as exc:
            raise _bad_request("source_timezone must be an IANA timezone") from exc
        mapped_site_id = mappings.get(external_site_key) or _mapping_for(
            db, source_type=batch.source_type, source_key=batch.source_key, external_site_key=external_site_key
        )
        if mapped_site_id is not None and allowed_site_ids is not None and mapped_site_id not in allowed_site_ids:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="mapped site outside user scope")
        staging = ImportStagingRow(
            import_batch_id=batch.id,
            row_number=number,
            external_site_key=external_site_key,
            mapped_site_id=mapped_site_id,
            mapping_status="mapped" if mapped_site_id is not None else "unmatched",
            report_date=report_date,
            requests=_parse_int(raw_row.get("requests"), "requests"),
            responses_served=_parse_int(raw_row.get("responses_served"), "responses_served"),
            impressions=_parse_int(raw_row.get("impressions"), "impressions"),
            clicks=_parse_int(raw_row.get("clicks"), "clicks"),
            revenue=_parse_revenue(raw_row.get("revenue")),
            source_currency=currency,
            source_timezone=timezone_name,
            raw_payload_json=json.dumps(raw_row, ensure_ascii=False, sort_keys=True, default=str),
            is_valid=True,
        )
        db.add(staging)
        staging_rows.append(staging)
    db.commit()
    for row in staging_rows:
        db.refresh(row)
    db.refresh(batch)
    return batch, staging_rows, True


def _validate_site_mapping(db: Session, row: ImportStagingRow) -> ManagedSite:
    if row.mapped_site_id is None:
        raise _bad_request("all rows must be mapped before confirmation")
    site = db.query(ManagedSite).filter(ManagedSite.id == row.mapped_site_id).first()
    if site is None:
        raise _bad_request("mapped site not found")
    raw = json.loads(row.raw_payload_json)
    requested_account_id = raw.get("account_id")
    if requested_account_id is not None and int(requested_account_id) != site.account_id:
        raise _bad_request("mapped site does not match account_id")
    account = db.query(ManagedAccount).filter(ManagedAccount.id == site.account_id).one()
    if row.source_currency.upper() != account.currency.upper():
        raise _bad_request("source_currency must match the mapped account currency")
    if row.source_timezone != account.default_display_timezone:
        raise _bad_request("source_timezone must match the mapped account timezone")
    return site


def confirm_batch(db: Session, *, batch_id: int, actor_user_id: int | None) -> ImportBatch:
    batch = db.query(ImportBatch).filter(ImportBatch.id == batch_id).first()
    if batch is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="import batch not found")
    if batch.status != "preview":
        raise _bad_request("only preview batches can be confirmed")
    rows = db.query(ImportStagingRow).filter(ImportStagingRow.import_batch_id == batch.id).all()
    if not rows:
        raise _bad_request("import batch has no rows")
    resolved = [(row, _validate_site_mapping(db, row)) for row in rows]
    keys = {(site.id, row.report_date) for row, site in resolved}
    if len(keys) != len(resolved):
        raise _bad_request("multiple rows map to the same site and report_date")
    for site_id, report_date in keys:
        (
            db.query(ImportedSiteReport)
            .filter(
                ImportedSiteReport.site_id == site_id,
                ImportedSiteReport.report_date == report_date,
                ImportedSiteReport.is_active.is_(True),
            )
            .update({ImportedSiteReport.is_active: False}, synchronize_session=False)
        )
    for row, site in resolved:
        db.add(
            ImportedSiteReport(
                import_batch_id=batch.id,
                account_id=site.account_id,
                node_id=site.node_id,
                site_id=site.id,
                report_date=row.report_date,
                source_type=batch.source_type,
                source_key=batch.source_key,
                requests=row.requests,
                responses_served=row.responses_served,
                impressions=row.impressions,
                clicks=row.clicks,
                revenue=row.revenue,
                source_currency=row.source_currency,
                source_timezone=row.source_timezone,
                is_active=True,
            )
        )
        mapping = (
            db.query(ExternalResourceMapping)
            .filter(
                ExternalResourceMapping.source_type == batch.source_type,
                ExternalResourceMapping.source_key == batch.source_key,
                ExternalResourceMapping.external_site_key == row.external_site_key,
            )
            .first()
        )
        if mapping is None:
            db.add(
                ExternalResourceMapping(
                    source_type=batch.source_type,
                    source_key=batch.source_key,
                    external_site_key=row.external_site_key,
                    site_id=site.id,
                    created_by=actor_user_id,
                )
            )
    batch.status = "confirmed"
    batch.confirmed_at = datetime.now(timezone.utc)
    record_audit_log(
        db, actor_user_id=actor_user_id, action_type="imports.confirm", target_type="import_batch", target_id=str(batch.id),
        payload={"source_type": batch.source_type, "source_key": batch.source_key, "row_count": len(rows)},
    )
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="another confirmation changed the active import for this site and date; retry the batch",
        ) from exc
    db.refresh(batch)
    return batch


def revert_batch(db: Session, *, batch_id: int, actor_user_id: int | None) -> ImportBatch:
    batch = db.query(ImportBatch).filter(ImportBatch.id == batch_id).first()
    if batch is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="import batch not found")
    if batch.status != "confirmed":
        raise _bad_request("only confirmed batches can be reverted")
    current_rows = db.query(ImportedSiteReport).filter(ImportedSiteReport.import_batch_id == batch.id).all()
    if not current_rows or any(not row.is_active for row in current_rows):
        raise _bad_request("only the current active batch can be reverted")
    # Flush the deactivation before restoring a prior row.  The database
    # enforces one active import per site/day, and ORM update ordering is not
    # otherwise guaranteed within a single flush.
    for current in current_rows:
        current.is_active = False
    db.flush()
    for current in current_rows:
        previous = (
            db.query(ImportedSiteReport)
            .filter(
                ImportedSiteReport.site_id == current.site_id,
                ImportedSiteReport.report_date == current.report_date,
                ImportedSiteReport.import_batch_id < batch.id,
            )
            .order_by(ImportedSiteReport.import_batch_id.desc())
            .first()
        )
        if previous is not None:
            previous.is_active = True
    batch.status = "reverted"
    record_audit_log(
        db, actor_user_id=actor_user_id, action_type="imports.revert", target_type="import_batch", target_id=str(batch.id), payload=None
    )
    db.commit()
    db.refresh(batch)
    return batch
