from __future__ import annotations

from datetime import date

import pytest
from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.imports.service import confirm_batch, preview_site_rows, revert_batch
from app.models.import_batch import ImportBatch
from app.models.imported_site_report import ImportedSiteReport
from app.reports.effective_reports import effective_site_daily_reports


def _row(*, external_site_key: str, report_date: str = "2026-05-20", revenue: str = "12.500000") -> dict[str, object]:
    return {
        "external_site_key": external_site_key,
        "report_date": report_date,
        "requests": 30,
        "responses_served": 25,
        "impressions": 250,
        "clicks": 3,
        "revenue": revenue,
        "source_currency": "USD",
        "source_timezone": "UTC",
    }


def test_preview_keeps_unmatched_rows_out_of_formal_reports(db_session: Session) -> None:
    batch, rows = preview_site_rows(
        db_session,
        actor_user_id=None,
        source_type="manual",
        source_key="manual-upload",
        rows=[_row(external_site_key="missing-site")],
    )

    assert batch.status == "preview"
    assert rows[0].mapping_status == "unmatched"
    assert db_session.query(ImportedSiteReport).count() == 0


def test_confirm_uses_existing_site_mapping_and_keeps_old_batch_traceable(
    db_session: Session, seeded_resources: dict[str, object]
) -> None:
    site = seeded_resources["site"]
    first_batch, _ = preview_site_rows(
        db_session,
        actor_user_id=None,
        source_type="manual",
        source_key="manual-upload",
        rows=[_row(external_site_key="source-site")],
        mappings={"source-site": site.id},
    )
    confirm_batch(db_session, batch_id=first_batch.id, actor_user_id=None)

    second_batch, _ = preview_site_rows(
        db_session,
        actor_user_id=None,
        source_type="manual",
        source_key="manual-upload",
        rows=[_row(external_site_key="source-site", revenue="20.000000")],
        mappings={"source-site": site.id},
    )
    confirm_batch(db_session, batch_id=second_batch.id, actor_user_id=None)

    reports = db_session.query(ImportedSiteReport).order_by(ImportedSiteReport.import_batch_id).all()
    assert len(reports) == 2
    assert reports[0].is_active is False
    assert reports[1].is_active is True
    assert reports[1].revenue == 20


def test_confirm_rejects_mapping_to_site_in_another_account(
    db_session: Session, seeded_resources: dict[str, object], seeded_secondary_resources: dict[str, object]
) -> None:
    first_site = seeded_resources["site"]
    other_site = seeded_secondary_resources["site"]
    batch, _ = preview_site_rows(
        db_session,
        actor_user_id=None,
        source_type="manual",
        source_key="manual-upload",
        rows=[{**_row(external_site_key="source-site"), "account_id": first_site.account_id}],
        mappings={"source-site": other_site.id},
    )

    with pytest.raises(HTTPException, match="mapped site does not match"):
        confirm_batch(db_session, batch_id=batch.id, actor_user_id=None)


def test_revert_restores_previous_active_batch(db_session: Session, seeded_resources: dict[str, object]) -> None:
    site = seeded_resources["site"]
    first_batch, _ = preview_site_rows(
        db_session, actor_user_id=None, source_type="manual", source_key="manual-upload",
        rows=[_row(external_site_key="source-site", revenue="12.000000")], mappings={"source-site": site.id},
    )
    confirm_batch(db_session, batch_id=first_batch.id, actor_user_id=None)
    second_batch, _ = preview_site_rows(
        db_session, actor_user_id=None, source_type="manual", source_key="manual-upload",
        rows=[_row(external_site_key="source-site", revenue="20.000000")], mappings={"source-site": site.id},
    )
    confirm_batch(db_session, batch_id=second_batch.id, actor_user_id=None)

    revert_batch(db_session, batch_id=second_batch.id, actor_user_id=None)

    active = db_session.query(ImportedSiteReport).filter(ImportedSiteReport.is_active.is_(True)).one()
    assert active.import_batch_id == first_batch.id
    assert active.report_date == date(2026, 5, 20)


def test_effective_daily_rows_use_active_import_only_when_mid_platform_row_is_missing(
    db_session: Session, seeded_resources: dict[str, object]
) -> None:
    site = seeded_resources["site"]
    batch, _ = preview_site_rows(
        db_session, actor_user_id=None, source_type="manual", source_key="manual-upload",
        rows=[_row(external_site_key="source-site")], mappings={"source-site": site.id},
    )
    confirm_batch(db_session, batch_id=batch.id, actor_user_id=None)

    rows = effective_site_daily_reports(db_session, start_date=date(2026, 5, 20), end_date=date(2026, 5, 20))
    assert len(rows) == 1
    assert rows[0].data_source == "manual:manual-upload"
    assert rows[0].source_currency == "USD"


def test_confirming_another_source_replaces_the_active_site_day(db_session: Session, seeded_resources: dict[str, object]) -> None:
    site = seeded_resources["site"]
    first, _ = preview_site_rows(
        db_session, actor_user_id=None, source_type="manual", source_key="manual-a",
        rows=[_row(external_site_key="source-site")], mappings={"source-site": site.id},
    )
    confirm_batch(db_session, batch_id=first.id, actor_user_id=None)
    second, _ = preview_site_rows(
        db_session, actor_user_id=None, source_type="external_api", source_key="api-a",
        rows=[_row(external_site_key="source-site", revenue="19")], mappings={"source-site": site.id},
    )
    confirm_batch(db_session, batch_id=second.id, actor_user_id=None)

    active = db_session.query(ImportedSiteReport).filter(ImportedSiteReport.is_active.is_(True)).all()
    assert len(active) == 1
    assert active[0].import_batch_id == second.id


def test_revert_rejects_a_batch_that_is_no_longer_current(db_session: Session, seeded_resources: dict[str, object]) -> None:
    site = seeded_resources["site"]
    first, _ = preview_site_rows(
        db_session, actor_user_id=None, source_type="manual", source_key="manual-a",
        rows=[_row(external_site_key="source-site")], mappings={"source-site": site.id},
    )
    confirm_batch(db_session, batch_id=first.id, actor_user_id=None)
    second, _ = preview_site_rows(
        db_session, actor_user_id=None, source_type="manual", source_key="manual-a",
        rows=[_row(external_site_key="source-site", revenue="19")], mappings={"source-site": site.id},
    )
    confirm_batch(db_session, batch_id=second.id, actor_user_id=None)

    with pytest.raises(HTTPException, match="current active"):
        revert_batch(db_session, batch_id=first.id, actor_user_id=None)
