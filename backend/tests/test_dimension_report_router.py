from __future__ import annotations

from datetime import date
from decimal import Decimal

from app.models.account_daily_dimension_report import AccountDailyDimensionReport
from app.models.site_daily_dimension_report import SiteDailyDimensionReport
from app.models.user_site_permission import UserSitePermission


def _dimension_values() -> dict[str, object]:
    return {
        "report_date": date(2026, 8, 2),
        "ad_country_code": "US",
        "ad_country_name": "United States",
        "ad_slot_id": "slot-1",
        "ad_slot_name": "Top Banner",
        "source_kind": "authoritative_daily",
        "requests": 100,
        "responses_served": 80,
        "impressions": 40,
        "clicks": 4,
        "revenue": Decimal("8.000000"),
        "ecpm": Decimal("200.000000"),
        "coverage_rate": Decimal("0.8"),
        "click_through_rate": Decimal("0.1"),
        "impression_rate": Decimal("0.5"),
        "coverage_hours": 24,
        "expected_hours": 24,
        "is_complete": True,
    }


def test_super_user_reads_account_daily_dimensions(
    client,
    super_headers,
    seeded_resources,
    db_session,
) -> None:
    account = seeded_resources["account"]
    db_session.add(AccountDailyDimensionReport(account_id=account.id, **_dimension_values()))
    db_session.commit()

    response = client.get(
        "/api/v1/reports/account-daily-dimensions?start_date=2026-08-02&end_date=2026-08-02",
        headers=super_headers,
    )

    assert response.status_code == 200
    row = response.json()["items"][0]
    assert row["account_id"] == account.id
    assert row["ad_country_code"] == "US"
    assert row["coverage_rate"] == "0.800000000"
    assert row["data_source"] == "authoritative_daily"


def test_viewer_site_dimensions_preserve_traffic_and_apply_settlement_revenue(
    client,
    viewer_headers,
    seeded_viewer_user,
    seeded_admin_user,
    seeded_resources,
    seeded_secondary_resources,
    db_session,
) -> None:
    site = seeded_resources["site"]
    other_site = seeded_secondary_resources["site"]
    db_session.add(
        UserSitePermission(
            user_id=seeded_admin_user.id,
            site_id=site.id,
            can_view=True,
            settlement_ratio=Decimal("1.000000"),
            revenue_share_ratio=Decimal("1.000000"),
        )
    )
    db_session.add(
        UserSitePermission(
            user_id=seeded_viewer_user.id,
            site_id=site.id,
            can_view=True,
            settlement_ratio=Decimal("0.500000"),
            revenue_share_ratio=Decimal("0.500000"),
        )
    )
    db_session.add(
        SiteDailyDimensionReport(
            account_id=site.account_id,
            node_id=site.node_id,
            site_id=site.id,
            **_dimension_values(),
        )
    )
    db_session.add(
        SiteDailyDimensionReport(
            account_id=other_site.account_id,
            node_id=other_site.node_id,
            site_id=other_site.id,
            **_dimension_values(),
        )
    )
    db_session.commit()

    response = client.get(
        "/api/v1/reports/site-daily-dimensions?start_date=2026-08-02&end_date=2026-08-02",
        headers=viewer_headers,
    )

    assert response.status_code == 200
    rows = response.json()["items"]
    assert len(rows) == 1
    assert rows[0]["site_id"] == site.id
    assert rows[0]["requests"] == 100
    assert rows[0]["responses_served"] == 80
    assert rows[0]["impressions"] == 40
    assert rows[0]["clicks"] == 4
    assert rows[0]["revenue"] == "4.000000"
    assert rows[0]["ecpm"] == "100.000000"
    assert rows[0]["coverage_rate"] == "0.800000000"


def test_dimension_date_range_is_limited_to_31_days(client, super_headers) -> None:
    response = client.get(
        "/api/v1/reports/account-daily-dimensions?start_date=2026-08-01&end_date=2026-09-01",
        headers=super_headers,
    )

    assert response.status_code == 422
