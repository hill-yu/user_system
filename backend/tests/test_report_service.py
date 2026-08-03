from __future__ import annotations

from datetime import date, datetime, timezone

from fastapi.testclient import TestClient
from app.models.site_daily_report import SiteDailyReport
from app.models.site_hourly_report import SiteHourlyReport
from app.models.import_batch import ImportBatch
from app.models.imported_site_report import ImportedSiteReport
from app.models.user_account_permission import UserAccountPermission
from app.models.user_node_permission import UserNodePermission
from app.models.user_site_permission import UserSitePermission
from app.reports import service as report_service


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
    assert item["requests"] == 180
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
    assert item["requests"] == 180
    assert item["revenue"] == "19.120459"
    assert item["share_revenue"] == "19.120459"
    assert item["ecpm"] == "12.746973"
    assert item["currency"] == "USD"


def test_account_daily_uses_account_default_display_currency_when_not_provided(
    client: TestClient,
    super_headers: dict[str, str],
    seeded_report_rows,
    seeded_resources: dict[str, object],
    db_session,
) -> None:
    seeded_resources["account"].currency = "USD"
    seeded_resources["account"].display_currency = "HKD"
    db_session.add(seeded_resources["account"])
    db_session.commit()

    response = client.get(
        f"/api/v1/reports/account-daily?start_date=2026-05-14&end_date=2026-05-14&account_id={seeded_resources['account'].id}",
        headers=super_headers,
    )

    assert response.status_code == 200
    item = response.json()["items"][0]
    assert item["currency"] == "HKD"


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
    assert item["requests"] == 180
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
    assert item["requests"] == 180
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
    assert payload["requests"] == 180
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
    assert payload["requests"] == 180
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
    assert overview.json()["requests"] == 96
    assert overview.json()["responses_served"] == 80
    assert overview.json()["revenue"] == "88.000000"

    assert account_daily.status_code == 200
    assert len(account_daily.json()["items"]) == 1
    assert account_daily.json()["items"][0]["account_id"] == seeded_linkless_resources["account"].id
    assert account_daily.json()["items"][0]["requests"] == 96
    assert account_daily.json()["items"][0]["revenue"] == "88.000000"
    assert account_daily.json()["items"][0]["currency"] == "USD"

    assert site_daily.status_code == 200
    assert len(site_daily.json()["items"]) == 1
    assert site_daily.json()["items"][0]["site_id"] == seeded_linkless_resources["site"].id
    assert site_daily.json()["items"][0]["requests"] == 96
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


def test_account_daily_aggregates_hourly_rows_by_requested_timezone(
    client: TestClient,
    super_headers: dict[str, str],
    seeded_timezone_hourly_rows,
    seeded_resources: dict[str, object],
) -> None:
    response = client.get(
        (
            f"/api/v1/reports/account-daily?start_date=2026-05-13&end_date=2026-05-14"
            f"&account_id={seeded_resources['account'].id}&timezone=America/Los_Angeles"
        ),
        headers=super_headers,
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["timezone"] == "America/Los_Angeles"
    assert [item["report_date"] for item in payload["items"]] == ["2026-05-14", "2026-05-13"]
    assert [item["requests"] for item in payload["items"]] == [24, 12]
    assert payload["items"][0]["revenue"] == "30.000000"
    assert payload["items"][1]["revenue"] == "12.000000"


def test_site_daily_prefers_authoritative_daily_after_full_day_cutover(
    client: TestClient,
    super_headers: dict[str, str],
    seeded_timezone_hourly_rows,
    seeded_resources: dict[str, object],
    db_session,
    monkeypatch,
) -> None:
    db_session.add(
        SiteDailyReport(
            is_finalized=True,
            account_id=seeded_resources["account"].id,
            node_id=seeded_resources["node"].id,
            site_id=seeded_resources["site"].id,
            report_date=date(2026, 5, 14),
            requests=999,
            responses_served=888,
            impressions=777,
            clicks=66,
            revenue="55.000000",
            ecpm="70.785070",
            source_run_id=901,
        )
    )
    db_session.commit()

    monkeypatch.setattr(report_service, "_utcnow", lambda: datetime(2026, 5, 15, 10, 0, tzinfo=timezone.utc))

    response = client.get(
        (
            f"/api/v1/reports/site-daily?start_date=2026-05-14&end_date=2026-05-14"
            f"&site_id={seeded_resources['site'].id}&timezone=America/Los_Angeles"
        ),
        headers=super_headers,
    )

    assert response.status_code == 200
    item = response.json()["items"][0]
    assert item["requests"] == 999
    assert item["revenue"] == "55.000000"


def test_site_daily_keeps_hourly_rollup_for_non_default_timezone(
    client: TestClient,
    super_headers: dict[str, str],
    seeded_timezone_hourly_rows,
    seeded_resources: dict[str, object],
    db_session,
    monkeypatch,
) -> None:
    db_session.add(
        SiteDailyReport(
            is_finalized=True,
            account_id=seeded_resources["account"].id,
            node_id=seeded_resources["node"].id,
            site_id=seeded_resources["site"].id,
            report_date=date(2026, 5, 14),
            requests=999,
            responses_served=888,
            impressions=777,
            clicks=66,
            revenue="55.000000",
            ecpm="70.785070",
            source_run_id=901,
        )
    )
    db_session.commit()

    monkeypatch.setattr(report_service, "_utcnow", lambda: datetime(2026, 5, 15, 10, 0, tzinfo=timezone.utc))

    response = client.get(
        (
            f"/api/v1/reports/site-daily?start_date=2026-05-14&end_date=2026-05-14"
            f"&site_id={seeded_resources['site'].id}&timezone=UTC"
        ),
        headers=super_headers,
    )

    assert response.status_code == 200
    item = response.json()["items"][0]
    assert item["requests"] == 36
    assert item["responses_served"] == 30
    assert item["revenue"] == "42.000000"


def test_site_daily_uses_complete_import_when_mid_platform_hourly_is_partial(
    client: TestClient,
    super_headers: dict[str, str],
    seeded_resources: dict[str, object],
    db_session,
) -> None:
    account = seeded_resources["account"]
    node = seeded_resources["node"]
    site = seeded_resources["site"]
    batch = ImportBatch(source_type="manual", source_key="coverage-fixture", status="confirmed")
    db_session.add(batch)
    db_session.flush()
    db_session.add_all(
        [
            SiteHourlyReport(
                account_id=account.id, node_id=node.id, site_id=site.id,
                report_time_utc=datetime(2026, 5, 20, 0, 0, tzinfo=timezone.utc),
                source_timezone="UTC", currency="USD", ad_country_code="", ad_slot_id="",
                requests=10, responses_served=10, impressions=10, clicks=1, revenue="1", ecpm="100",
            ),
            ImportedSiteReport(
                import_batch_id=batch.id, account_id=account.id, node_id=node.id, site_id=site.id,
                report_date=date(2026, 5, 20), source_type="manual", source_key="coverage-fixture",
                requests=240, responses_served=240, impressions=2400, clicks=24, revenue="240", source_currency="USD",
                source_timezone="UTC", is_active=True,
            ),
        ]
    )
    db_session.commit()

    response = client.get(
        f"/api/v1/reports/site-daily?start_date=2026-05-20&end_date=2026-05-20&site_id={site.id}",
        headers=super_headers,
    )

    assert response.status_code == 200
    item = response.json()["items"][0]
    assert item["requests"] == 240
    assert item["revenue"] == "240.000000"
    assert "data_source" not in item


def test_viewer_account_daily_merges_daily_and_hourly_sites_without_losing_either(
    client: TestClient, viewer_headers: dict[str, str], seeded_resources: dict[str, object],
    seeded_viewer_site_permission, seeded_admin_site_permission, db_session,
) -> None:
    account = seeded_resources["account"]
    node = seeded_resources["node"]
    site_a = seeded_resources["site"]
    from app.models.managed_site import ManagedSite
    from app.models.user_site_permission import UserSitePermission
    site_b = ManagedSite(account_id=account.id, node_id=node.id, site_name="hourly-only.example.com", status="active")
    db_session.add(site_b)
    db_session.flush()
    db_session.add_all(
        [
            # A child cannot see a site its parent has not granted.  Give both
            # levels the new site so this test exercises report-source merging,
            # rather than hierarchy filtering.
            UserSitePermission(
                user_id=seeded_viewer_site_permission.user_id,
                site_id=site_b.id,
                can_view=True,
                settlement_ratio="1",
                revenue_share_ratio="1",
            ),
            UserSitePermission(
                user_id=seeded_admin_site_permission.user_id,
                site_id=site_b.id,
                can_view=True,
                settlement_ratio="1",
                revenue_share_ratio="1",
            ),
        ]
    )
    db_session.add(SiteDailyReport(account_id=account.id, node_id=node.id, site_id=site_a.id, report_date=date(2026, 5, 21), requests=100, responses_served=100, impressions=1000, clicks=10, revenue="100", ecpm="100", is_finalized=True))
    db_session.add(SiteHourlyReport(account_id=account.id, node_id=node.id, site_id=site_b.id, report_time_utc=datetime(2026, 5, 21, 0, tzinfo=timezone.utc), source_timezone="UTC", currency="USD", ad_country_code="", ad_slot_id="", requests=20, responses_served=20, impressions=200, clicks=2, revenue="20", ecpm="100"))
    db_session.commit()
    response = client.get(f"/api/v1/reports/account-daily?start_date=2026-05-21&end_date=2026-05-21&account_id={account.id}", headers=viewer_headers)
    assert response.status_code == 200
    assert response.json()["items"][0]["requests"] == 120
    # Requests remain raw, while the existing viewer settlement ratio applies
    # to site A only: 100 * 0.85 + 20 * 1.00.
    assert response.json()["items"][0]["revenue"] == "105.000000"
    assert "data_source" not in response.json()["items"][0]
    assert "import_batch_id" not in response.json()["items"][0]


def test_authoritative_daily_accepts_timezone_with_same_business_day_window(
    client: TestClient,
    super_headers: dict[str, str],
    seeded_timezone_hourly_rows,
    seeded_resources: dict[str, object],
    db_session,
    monkeypatch,
) -> None:
    account = seeded_resources["account"]
    account.default_display_timezone = "Asia/Hong_Kong"
    db_session.add(account)
    db_session.add(
        SiteDailyReport(
            is_finalized=True,
            account_id=account.id,
            node_id=seeded_resources["node"].id,
            site_id=seeded_resources["site"].id,
            report_date=date(2026, 5, 14),
            requests=999,
            responses_served=888,
            impressions=777,
            clicks=66,
            revenue="55.000000",
            ecpm="70.785070",
            source_run_id=902,
        )
    )
    db_session.commit()

    monkeypatch.setattr(report_service, "_utcnow", lambda: datetime(2026, 5, 15, 10, 0, tzinfo=timezone.utc))

    response = client.get(
        (
            f"/api/v1/reports/site-daily?start_date=2026-05-14&end_date=2026-05-14"
            f"&site_id={seeded_resources['site'].id}&timezone=Asia/Shanghai"
        ),
        headers=super_headers,
    )

    assert response.status_code == 200
    item = response.json()["items"][0]
    assert item["requests"] == 999
    assert item["revenue"] == "55.000000"


def test_non_gray_account_does_not_switch_to_daily(monkeypatch, seeded_resources) -> None:
    monkeypatch.setattr(
        report_service,
        "get_settings",
        lambda: type("Settings", (), {"report_gray_node_keys": "caians"})(),
    )

    assert not report_service._should_prefer_daily_for_account(
        date(2026, 5, 14),
        account=seeded_resources["account"],
        effective_timezone=seeded_resources["account"].default_display_timezone,
        now=datetime(2026, 5, 16, tzinfo=timezone.utc),
    )


def test_super_user_can_view_app_package_daily_reports(
    client: TestClient,
    super_headers: dict[str, str],
    seeded_report_rows,
    seeded_app_packages: dict[str, object],
) -> None:
    response = client.get(
        "/api/v1/reports/app-package-daily?start_date=2026-05-14&end_date=2026-05-14",
        headers=super_headers,
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["timezone"] == "UTC"
    assert payload["items"][0]["app_package_id"] == seeded_app_packages["package_a"].id
    assert payload["items"][0]["site_count"] == 1
    assert payload["items"][0]["requests"] == 180
    assert payload["items"][0]["revenue"] == "150.000000"


def test_viewer_app_package_daily_report_requires_site_permission_in_addition_to_package_permission(
    client: TestClient,
    viewer_headers: dict[str, str],
    seeded_report_rows,
    seeded_viewer_app_package_permission,
    seeded_app_packages: dict[str, object],
) -> None:
    response = client.get(
        "/api/v1/reports/app-package-daily?start_date=2026-05-14&end_date=2026-05-14",
        headers=viewer_headers,
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["items"] == []


def test_app_package_daily_report_respects_historical_binding_dates(
    client: TestClient,
    super_headers: dict[str, str],
    seeded_app_packages: dict[str, object],
    seeded_resources: dict[str, object],
    db_session,
) -> None:
    seeded_app_packages["binding_a"].effective_end_date = date(2026, 5, 13)
    db_session.add(seeded_app_packages["binding_a"])
    db_session.add(
        SiteHourlyReport(
            account_id=seeded_resources["account"].id,
            node_id=seeded_resources["node"].id,
            site_id=seeded_resources["site"].id,
            report_time_utc=datetime(2026, 5, 14, 0, 0, tzinfo=timezone.utc),
            source_timezone="UTC",
            currency="USD",
            ad_country_code="US",
            ad_country_name="United States",
            ad_slot_id="slot-z",
            ad_slot_name="Slot Z",
            requests=10,
            responses_served=8,
            impressions=80,
            clicks=1,
            revenue="9.000000",
            ecpm="112.500000",
            source_run_id=900,
        )
    )
    db_session.add(
        SiteDailyReport(
            is_finalized=True,
            account_id=seeded_resources["account"].id,
            node_id=seeded_resources["node"].id,
            site_id=seeded_resources["site"].id,
            report_date=date(2026, 5, 14),
            requests=10,
            responses_served=8,
            impressions=80,
            clicks=1,
            revenue="9.000000",
            ecpm="112.500000",
            source_run_id=900,
        )
    )
    db_session.commit()

    response = client.get(
        "/api/v1/reports/app-package-daily?start_date=2026-05-14&end_date=2026-05-14",
        headers=super_headers,
    )

    assert response.status_code == 200
    assert response.json()["items"] == []
