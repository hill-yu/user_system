from __future__ import annotations

from datetime import date, datetime, timezone

from sqlalchemy.orm import Session

from app.models.account_daily_dimension_report import AccountDailyDimensionReport
from app.models.account_hourly_report import AccountHourlyReport
from app.models.site_daily_dimension_report import SiteDailyDimensionReport
from app.models.site_hourly_report import SiteHourlyReport
from app.sync import service as sync_service


def test_only_finalized_rows_are_consumable() -> None:
    rows = [
        {"account_id": 1, "is_finalized": True},
        {"account_id": 2, "is_finalized": False},
        {"account_id": 3},
    ]

    assert sync_service._finalized_report_rows(rows) == [rows[0]]


def test_fetch_paginated_dimension_rows_reads_every_page(monkeypatch) -> None:
    calls: list[dict[str, str]] = []

    def fake_fetch(path: str, *, params: dict[str, str]):
        calls.append(params)
        page = int(params["page"])
        return {
            "dimension_data_available": True,
            "page": page,
            "page_size": 2,
            "total": 3,
            "items": [{"id": 1}, {"id": 2}] if page == 1 else [{"id": 3}],
        }

    monkeypatch.setattr(sync_service, "_fetch_json", fake_fetch)

    result = sync_service._fetch_paginated_dimension_rows(
        "/reports/account-hourly-dimensions",
        params={"report_date": "2026-08-02", "account_id": "1"},
    )

    assert result.items == [{"id": 1}, {"id": 2}, {"id": 3}]
    assert result.dimension_data_available is True
    assert [call["page"] for call in calls] == ["1", "2"]
    assert all(call["page_size"] == "500" for call in calls)


def test_fetch_paginated_dimension_rows_preserves_historical_unavailable(monkeypatch) -> None:
    monkeypatch.setattr(
        sync_service,
        "_fetch_json",
        lambda *args, **kwargs: {
            "dimension_data_available": False,
            "available_from": "2026-08-02",
            "page": 1,
            "page_size": 500,
            "total": 0,
            "items": [],
        },
    )

    result = sync_service._fetch_paginated_dimension_rows("/dimensions", params={"report_date": "2026-08-01"})

    assert result.items == []
    assert result.dimension_data_available is False
    assert result.available_from == date(2026, 8, 2)


def test_account_empty_dimension_snapshot_does_not_clear_site_rows(
    db_session: Session,
    seeded_resources: dict[str, object],
) -> None:
    account = seeded_resources["account"]
    node = seeded_resources["node"]
    site = seeded_resources["site"]
    db_session.add(
        AccountHourlyReport(
            account_id=account.id,
            report_time_utc=datetime(2026, 8, 2, 8, tzinfo=timezone.utc),
            source_timezone="UTC",
        )
    )
    db_session.add(
        SiteHourlyReport(
            account_id=account.id,
            node_id=node.id,
            site_id=site.id,
            report_time_utc=datetime(2026, 8, 2, 8, tzinfo=timezone.utc),
            source_timezone="UTC",
        )
    )
    db_session.commit()

    sync_service._replace_empty_account_hourly_snapshots(
        db_session,
        report_date=date(2026, 8, 2),
        node_keys={node.node_account_key},
    )

    assert db_session.query(AccountHourlyReport).count() == 0
    assert db_session.query(SiteHourlyReport).count() == 1

    sync_service._replace_empty_site_hourly_snapshots(
        db_session,
        report_date=date(2026, 8, 2),
        node_keys={node.node_account_key},
    )
    assert db_session.query(SiteHourlyReport).count() == 0


def test_fetch_dimension_rows_tracks_empty_nodes_independently(monkeypatch) -> None:
    monkeypatch.setattr(
        sync_service,
        "_fetch_json",
        lambda path, **kwargs: {
            "items": [
                {"account_id": 1, "node_account_key": "node-a"},
                {"account_id": 2, "node_account_key": "node-b"},
            ]
        },
    )

    def fake_pages(path: str, *, params: dict[str, str]):
        account_id = int(params["account_id"])
        return sync_service.DimensionPageResult(
            items=[{"account_id": 1}] if account_id == 1 else [],
            dimension_data_available=True,
            available_from=date(2026, 8, 2),
        )

    monkeypatch.setattr(sync_service, "_fetch_paginated_dimension_rows", fake_pages)

    result = sync_service._fetch_dimension_rows_for_nodes(
        "/dimensions",
        report_date=date(2026, 8, 2),
        selected_node_keys={"node-a", "node-b"},
    )

    assert [row["node_account_key"] for row in result.items] == ["node-a"]
    assert result.empty_node_keys == frozenset({"node-b"})


def test_daily_dimension_models_keep_stable_unique_keys(
    db_session: Session,
    seeded_resources: dict[str, object],
) -> None:
    account = seeded_resources["account"]
    node = seeded_resources["node"]
    site = seeded_resources["site"]
    account_row = AccountDailyDimensionReport(
        account_id=account.id,
        report_date=date(2026, 8, 2),
        ad_country_code="US",
        ad_slot_id="slot-1",
        source_kind="authoritative_daily",
    )
    site_row = SiteDailyDimensionReport(
        account_id=account.id,
        node_id=node.id,
        site_id=site.id,
        report_date=date(2026, 8, 2),
        ad_country_code="US",
        ad_slot_id="slot-1",
        source_kind="authoritative_daily",
    )
    db_session.add_all([account_row, site_row])
    db_session.commit()

    assert account_row.id is not None
    assert site_row.id is not None
