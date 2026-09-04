from __future__ import annotations

from fastapi.testclient import TestClient
from app.models.user_account_permission import UserAccountPermission
from app.models.user_node_permission import UserNodePermission
from app.models.user_site_permission import UserSitePermission


def test_super_user_sees_raw_account_daily_totals(
    client: TestClient, super_headers: dict[str, str], seeded_report_rows, seeded_resources: dict[str, object]
) -> None:
    response = client.get(
        "/api/v1/reports/account-daily?start_date=2026-05-14&end_date=2026-05-14",
        headers=super_headers,
    )

    assert response.status_code == 200
    item = response.json()["items"][0]
    assert item["account_id"] == seeded_resources["account"].id
    assert item["revenue"] == "150.000000"
    assert item["share_revenue"] == "150.000000"
    assert item["currency"] == "USD"


def test_super_user_account_daily_converts_from_source_currency_to_display_currency(
    client: TestClient,
    super_headers: dict[str, str],
    seeded_report_rows,
    seeded_resources: dict[str, object],
    db_session,
) -> None:
    seeded_resources["account"].currency = "HKD"
    db_session.add(seeded_resources["account"])
    db_session.commit()

    response = client.get(
        "/api/v1/reports/account-daily?start_date=2026-05-14&end_date=2026-05-14&display_currency=USD",
        headers=super_headers,
    )

    assert response.status_code == 200
    item = response.json()["items"][0]
    assert item["revenue"] == "19.120459"
    assert item["share_revenue"] == "19.120459"
    assert item["ecpm"] == "12.746973"
    assert item["currency"] == "USD"


def test_viewer_sees_ratio_adjusted_account_rollup(
    client: TestClient,
    viewer_headers: dict[str, str],
    seeded_report_rows,
    seeded_viewer_site_permission,
    seeded_resources: dict[str, object],
) -> None:
    response = client.get(
        "/api/v1/reports/account-daily?start_date=2026-05-14&end_date=2026-05-14",
        headers=viewer_headers,
    )

    assert response.status_code == 200
    item = response.json()["items"][0]
    assert item["account_id"] == seeded_resources["account"].id
    assert item["responses_served"] == 150
    assert item["impressions"] == 1500
    assert item["clicks"] == 15
    assert item["revenue"] == "127.500000"
    assert item["share_revenue"] == "76.500000"
    assert item["ecpm"] == "85.000000"
    assert item["currency"] == "USD"


def test_viewer_account_daily_converts_adjusted_values_from_source_currency_to_display_currency(
    client: TestClient,
    viewer_headers: dict[str, str],
    seeded_report_rows,
    seeded_viewer_site_permission,
    seeded_resources: dict[str, object],
    db_session,
) -> None:
    seeded_resources["account"].currency = "HKD"
    db_session.add(seeded_resources["account"])
    db_session.commit()

    response = client.get(
        "/api/v1/reports/account-daily?start_date=2026-05-14&end_date=2026-05-14&display_currency=USD",
        headers=viewer_headers,
    )

    assert response.status_code == 200
    item = response.json()["items"][0]
    assert item["revenue"] == "16.252390"
    assert item["share_revenue"] == "9.751434"
    assert item["ecpm"] == "10.834927"
    assert item["currency"] == "USD"


def test_viewer_link_daily_hides_unassigned_links(
    client: TestClient,
    viewer_headers: dict[str, str],
    seeded_report_rows,
    seeded_viewer_site_permission,
) -> None:
    response = client.get(
        "/api/v1/reports/link-daily?start_date=2026-05-14&end_date=2026-05-14",
        headers=viewer_headers,
    )

    assert response.status_code == 200
    items = response.json()["items"]
    assert len(items) == 2
    assert {item["link_key"] for item in items} == {"link-a", "link-b"}


def test_super_user_sees_raw_overview_totals(
    client: TestClient, super_headers: dict[str, str], seeded_report_rows
) -> None:
    response = client.get(
        "/api/v1/reports/overview?start_date=2026-05-14&end_date=2026-05-14",
        headers=super_headers,
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["account_count"] == 1
    assert payload["site_count"] == 1
    assert payload["link_count"] == 2
    assert payload["responses_served"] == 150
    assert payload["impressions"] == 1500
    assert payload["clicks"] == 15
    assert payload["revenue"] == "150.000000"
    assert payload["share_revenue"] == "150.000000"
    assert payload["ecpm"] == "100.000000"
    assert payload["currency"] == "USD"


def test_viewer_sees_ratio_adjusted_overview_totals(
    client: TestClient,
    viewer_headers: dict[str, str],
    seeded_report_rows,
    seeded_viewer_site_permission,
) -> None:
    response = client.get(
        "/api/v1/reports/overview?start_date=2026-05-14&end_date=2026-05-14",
        headers=viewer_headers,
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["account_count"] == 1
    assert payload["site_count"] == 1
    assert payload["link_count"] == 0
    assert payload["responses_served"] == 150
    assert payload["impressions"] == 1500
    assert payload["clicks"] == 15
    assert payload["revenue"] == "127.500000"
    assert payload["share_revenue"] == "76.500000"
    assert payload["ecpm"] == "85.000000"
    assert payload["currency"] == "USD"


def test_viewer_with_mismatched_account_scope_sees_no_account_daily_rows(
    client: TestClient,
    viewer_headers: dict[str, str],
    seeded_report_rows,
    seeded_viewer_link_permission,
    seeded_viewer_user,
    seeded_secondary_resources: dict[str, object],
    db_session,
) -> None:
    db_session.add(
        UserAccountPermission(
            user_id=seeded_viewer_user.id,
            account_id=seeded_secondary_resources["account"].id,
        )
    )
    db_session.commit()

    response = client.get(
        "/api/v1/reports/account-daily?start_date=2026-05-14&end_date=2026-05-14",
        headers=viewer_headers,
    )

    assert response.status_code == 200
    assert response.json()["items"] == []


def test_viewer_with_scope_but_no_links_falls_back_to_scope_reports(
    client: TestClient,
    viewer_headers: dict[str, str],
    seeded_scope_only_report_rows,
    seeded_viewer_user,
    seeded_admin_user,
    seeded_linkless_resources: dict[str, object],
    db_session,
) -> None:
    db_session.add(
        UserAccountPermission(
            user_id=seeded_admin_user.id,
            account_id=seeded_linkless_resources["account"].id,
        )
    )
    db_session.add(
        UserNodePermission(
            user_id=seeded_admin_user.id,
            node_id=seeded_linkless_resources["node"].id,
        )
    )
    db_session.add(
        UserSitePermission(
            user_id=seeded_admin_user.id,
            site_id=seeded_linkless_resources["site"].id,
        )
    )
    db_session.add(
        UserAccountPermission(
            user_id=seeded_viewer_user.id,
            account_id=seeded_linkless_resources["account"].id,
        )
    )
    db_session.add(
        UserNodePermission(
            user_id=seeded_viewer_user.id,
            node_id=seeded_linkless_resources["node"].id,
        )
    )
    db_session.add(
        UserSitePermission(
            user_id=seeded_viewer_user.id,
            site_id=seeded_linkless_resources["site"].id,
        )
    )
    db_session.commit()

    overview = client.get(
        "/api/v1/reports/overview?start_date=2026-05-15&end_date=2026-05-15",
        headers=viewer_headers,
    )
    account_daily = client.get(
        "/api/v1/reports/account-daily?start_date=2026-05-15&end_date=2026-05-15",
        headers=viewer_headers,
    )
    site_daily = client.get(
        "/api/v1/reports/site-daily?start_date=2026-05-15&end_date=2026-05-15",
        headers=viewer_headers,
    )

    assert overview.status_code == 200
    assert overview.json()["account_count"] == 1
    assert overview.json()["site_count"] == 1
    assert overview.json()["link_count"] == 0
    assert overview.json()["responses_served"] == 80
    assert overview.json()["revenue"] == "88.000000"

    assert account_daily.status_code == 200
    assert len(account_daily.json()["items"]) == 1
    assert account_daily.json()["items"][0]["account_id"] == seeded_linkless_resources["account"].id
    assert account_daily.json()["items"][0]["revenue"] == "88.000000"
    assert account_daily.json()["items"][0]["currency"] == "USD"

    assert site_daily.status_code == 200
    assert len(site_daily.json()["items"]) == 1
    assert site_daily.json()["items"][0]["site_id"] == seeded_linkless_resources["site"].id
    assert site_daily.json()["items"][0]["revenue"] == "88.000000"
    assert site_daily.json()["items"][0]["currency"] == "USD"


def test_super_user_can_filter_account_daily_by_account_id(
    client: TestClient, super_headers: dict[str, str], seeded_report_rows, seeded_resources: dict[str, object]
) -> None:
    response = client.get(
        f"/api/v1/reports/account-daily?start_date=2026-05-14&end_date=2026-05-14&account_id={seeded_resources['account'].id}",
        headers=super_headers,
    )

    assert response.status_code == 200
    items = response.json()["items"]
    assert len(items) == 1
    assert items[0]["account_id"] == seeded_resources["account"].id


def test_super_user_can_filter_site_daily_by_account_and_site_id(
    client: TestClient, super_headers: dict[str, str], seeded_report_rows, seeded_resources: dict[str, object]
) -> None:
    response = client.get(
        (
            "/api/v1/reports/site-daily"
            f"?start_date=2026-05-14&end_date=2026-05-14&account_id={seeded_resources['account'].id}"
            f"&site_id={seeded_resources['site'].id}"
        ),
        headers=super_headers,
    )

    assert response.status_code == 200
    items = response.json()["items"]
    assert len(items) == 1
    assert items[0]["account_id"] == seeded_resources["account"].id
    assert items[0]["site_id"] == seeded_resources["site"].id


def test_super_user_account_daily_aggregates_hourly_rows_into_hkt_business_day(
    client: TestClient,
    super_headers: dict[str, str],
    seeded_hourly_report_rows,
    seeded_resources: dict[str, object],
) -> None:
    response = client.get(
        "/api/v1/reports/account-daily"
        "?start_date=2026-05-15&end_date=2026-05-15&timezone=Asia/Hong_Kong",
        headers=super_headers,
    )

    assert response.status_code == 200
    items = response.json()["items"]
    assert len(items) == 1
    assert items[0]["account_id"] == seeded_resources["account"].id
    assert items[0]["report_date"] == "2026-05-15"
    assert items[0]["responses_served"] == 30
    assert items[0]["impressions"] == 300
    assert items[0]["clicks"] == 3
    assert items[0]["revenue"] == "30.000000"
    assert items[0]["timezone"] == "Asia/Hong_Kong"


def test_viewer_site_daily_aggregates_hourly_rows_with_permission_ratios(
    client: TestClient,
    viewer_headers: dict[str, str],
    seeded_hourly_report_rows,
    seeded_viewer_site_permission,
    seeded_resources: dict[str, object],
) -> None:
    response = client.get(
        "/api/v1/reports/site-daily"
        "?start_date=2026-05-15&end_date=2026-05-15&timezone=Asia/Hong_Kong",
        headers=viewer_headers,
    )

    assert response.status_code == 200
    items = response.json()["items"]
    assert len(items) == 1
    assert items[0]["site_id"] == seeded_resources["site"].id
    assert items[0]["responses_served"] == 30
    assert items[0]["impressions"] == 300
    assert items[0]["clicks"] == 3
    assert items[0]["revenue"] == "25.500000"
    assert items[0]["share_revenue"] == "15.300000"
    assert items[0]["timezone"] == "Asia/Hong_Kong"


def test_reports_timezones_endpoint_lists_supported_timezones(
    client: TestClient,
    super_headers: dict[str, str],
) -> None:
    response = client.get("/api/v1/reports/timezones", headers=super_headers)

    assert response.status_code == 200
    payload = response.json()
    assert any(item["value"] == "Asia/Hong_Kong" for item in payload["items"])
