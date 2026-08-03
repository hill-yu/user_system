from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Event, Lock

import httpx
import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy.orm import Session

from app.models.account_hourly_report import AccountHourlyReport
from app.models.account_daily_report import AccountDailyReport
from app.models.audit_log import AuditLog
from app.models.link_daily_report import LinkDailyReport
from app.models.managed_account import ManagedAccount
from app.models.managed_link import ManagedLink
from app.models.managed_node import ManagedNode
from app.models.managed_site import ManagedSite
from app.models.site_daily_report import SiteDailyReport
from app.models.site_hourly_report import SiteHourlyReport
from app.models.sync_job import SyncJob
from app.sync import schemas as sync_schemas
from app.sync import service as sync_service


@pytest.fixture(autouse=True)
def configured_test_gray_nodes(monkeypatch) -> None:
    monkeypatch.setattr(
        sync_service,
        "get_settings",
        lambda: type(
            "Settings",
            (),
            {
                "mid_platform_base_url": "https://mid.example.test",
                "mid_platform_operator_token": SecretStr("test-operator-token"),
            },
        )(),
    )
    monkeypatch.setattr(
        sync_service,
        "_configured_gray_node_keys",
        lambda: {
            "a1",
            "caians",
            "daily-a1",
            "fallback-a1",
            "fallback-stale-a1",
            "outside",
            "pick-a1",
            "pick-a2",
            "preserve-hourly-a1",
            "replace-a1",
            "stones-a1",
        },
    )


def test_fetch_json_sends_operator_token_header(monkeypatch) -> None:
    captured: dict[str, object] = {}

    class DummyResponse:
        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict[str, object]:
            return {"items": []}

    def fake_get(
        url: str,
        *,
        params: dict[str, str] | None = None,
        headers: dict[str, str] | None = None,
        timeout: int = 30,
    ) -> DummyResponse:
        captured.update(url=url, params=params, headers=headers, timeout=timeout)
        return DummyResponse()

    monkeypatch.setattr(
        sync_service,
        "get_settings",
        lambda: type(
            "Settings",
            (),
            {
                "mid_platform_base_url": "https://mid.example.test",
                "mid_platform_operator_token": SecretStr("operator-secret"),
            },
        )(),
    )
    monkeypatch.setattr(sync_service.httpx, "get", fake_get)

    assert sync_service._fetch_json("/resources/accounts") == {"items": []}
    assert captured["headers"] == {"X-ADX-Operator-Token": "operator-secret"}


def test_fetch_json_rejects_missing_operator_token_without_network_call(monkeypatch) -> None:
    network_called = False

    def fake_get(*args, **kwargs):
        nonlocal network_called
        network_called = True
        raise AssertionError("network must not be called without an operator token")

    monkeypatch.setattr(
        sync_service,
        "get_settings",
        lambda: type(
            "Settings",
            (),
            {
                "mid_platform_base_url": "https://mid.example.test",
                "mid_platform_operator_token": SecretStr("   "),
            },
        )(),
    )
    monkeypatch.setattr(sync_service.httpx, "get", fake_get)

    with pytest.raises(RuntimeError, match="MID_PLATFORM_OPERATOR_TOKEN is not configured"):
        sync_service._fetch_json("/resources/accounts")

    assert not network_called


def test_fetch_json_redacts_operator_token_from_http_status_errors(monkeypatch) -> None:
    operator_token = "unique-status-error-secret"
    monkeypatch.setattr(
        sync_service,
        "get_settings",
        lambda: type(
            "Settings",
            (),
            {
                "mid_platform_base_url": "https://mid.example.test",
                "mid_platform_operator_token": SecretStr(operator_token),
            },
        )(),
    )

    def fake_get(url: str, **kwargs) -> httpx.Response:
        request = httpx.Request("GET", url, headers=kwargs["headers"])
        return httpx.Response(401, request=request)

    monkeypatch.setattr(sync_service.httpx, "get", fake_get)

    with pytest.raises(RuntimeError, match=r"^mid-platform request failed with HTTP 401$") as exc_info:
        sync_service._fetch_json("/resources/accounts")

    assert operator_token not in str(exc_info.value)


def test_fetch_json_redacts_operator_token_from_network_errors(monkeypatch) -> None:
    operator_token = "unique-network-error-secret"
    monkeypatch.setattr(
        sync_service,
        "get_settings",
        lambda: type(
            "Settings",
            (),
            {
                "mid_platform_base_url": "https://mid.example.test",
                "mid_platform_operator_token": SecretStr(operator_token),
            },
        )(),
    )

    def fake_get(url: str, **kwargs):
        request = httpx.Request("GET", url, headers=kwargs["headers"])
        raise httpx.ConnectError(f"connection failed: {operator_token}", request=request)

    monkeypatch.setattr(sync_service.httpx, "get", fake_get)

    with pytest.raises(RuntimeError, match=r"^mid-platform request failed$") as exc_info:
        sync_service._fetch_json("/resources/accounts")

    assert operator_token not in str(exc_info.value)


def test_failed_sync_job_and_audit_log_do_not_store_operator_token(
    db_session: Session,
    seeded_super_user,
    seeded_resources: dict[str, object],
    monkeypatch,
) -> None:
    operator_token = "unique-job-error-secret"
    monkeypatch.setattr(
        sync_service,
        "get_settings",
        lambda: type(
            "Settings",
            (),
            {
                "mid_platform_base_url": "https://mid.example.test",
                "mid_platform_operator_token": SecretStr(operator_token),
            },
        )(),
    )

    def fake_get(url: str, **kwargs) -> httpx.Response:
        request = httpx.Request("GET", url, headers=kwargs["headers"])
        return httpx.Response(401, request=request)

    monkeypatch.setattr(sync_service.httpx, "get", fake_get)

    with pytest.raises(RuntimeError, match=r"^mid-platform request failed with HTTP 401$"):
        sync_service.run_sync(
            db_session,
            actor=seeded_super_user,
            start_date=date(2026, 8, 1),
            end_date=date(2026, 8, 1),
            sync_mode="single_day",
            sync_resources=True,
            sync_reports=False,
            node_ids=[seeded_resources["node"].id],
            report_scope="hourly",
        )

    job = db_session.query(SyncJob).order_by(SyncJob.id.desc()).first()
    audit_log = db_session.query(AuditLog).order_by(AuditLog.id.desc()).first()
    assert job is not None
    assert job.status == "failed"
    assert job.error_message == "mid-platform request failed with HTTP 401"
    assert operator_token not in job.error_message
    assert audit_log is not None
    assert operator_token not in (audit_log.payload_json or "")


def test_super_user_can_run_single_day_sync(
    client: TestClient, super_headers: dict[str, str], monkeypatch
) -> None:
    def fake_get(
        url: str,
        params: dict[str, str] | None = None,
        headers: dict[str, str] | None = None,
        timeout: int = 30,
    ):
        class DummyResponse:
            def __init__(self, payload: dict[str, object]) -> None:
                self._payload = payload
                self.status_code = 200

            def raise_for_status(self) -> None:
                return None

            def json(self) -> dict[str, object]:
                return self._payload

        if url.endswith("/resources/accounts"):
            return DummyResponse(
                {
                    "items": [
                        {
                            "account_id": 101,
                            "account_name": "Remote Account",
                            "external_account_key": "a1",
                            "network_code": "12345",
                            "status": "active",
                            "currency": "USD",
                            "default_display_timezone": "America/Los_Angeles",
                        }
                    ]
                }
            )
        if url.endswith("/resources/nodes"):
            return DummyResponse(
                {
                    "items": [
                        {
                            "account_id": 101,
                            "account_name": "Remote Account",
                            "instance_id": 201,
                            "instance_name": "node-a1",
                            "node_base_url": "https://api.example.com",
                            "node_account_key": "a1",
                            "status": "active",
                        }
                    ]
                }
            )
        if url.endswith("/resources/sites"):
            return DummyResponse(
                {
                    "items": [
                        {
                            "account_id": 101,
                            "account_name": "Remote Account",
                            "instance_id": 201,
                            "instance_name": "node-a1",
                            "node_base_url": "https://api.example.com",
                            "node_account_key": "a1",
                            "site_name": "alpha.example.com",
                            "status": "active",
                        }
                    ]
                }
            )
        if url.endswith("/resources/links"):
            return DummyResponse(
                {
                    "items": [
                        {
                            "account_id": 101,
                            "account_name": "Remote Account",
                            "instance_id": 201,
                            "instance_name": "node-a1",
                            "node_base_url": "https://api.example.com",
                            "node_account_key": "a1",
                            "site_name": "alpha.example.com",
                            "link_key": "url-1",
                            "link_name": "Link 1",
                            "destination_url": "https://alpha.example.com/a",
                            "status": "active",
                        }
                    ]
                }
            )
        if url.endswith("/reports/account-hourly"):
            return DummyResponse(
                {
                    "items": [
                        {
                            "account_id": 101,
                            "account_name": "Remote Account",
                            "instance_id": 201,
                            "instance_name": "node-a1",
                            "node_base_url": "https://api.example.com",
                            "node_account_key": "a1",
                            "report_time_utc": "2026-05-14T00:00:00Z",
                            "source_timezone": "UTC",
                            "currency": "USD",
                            "ad_country_code": "US",
                            "ad_country_name": "United States",
                            "ad_slot_id": "slot-1",
                            "ad_slot_name": "Slot 1",
                            "requests": 120,
                            "responses_served": 100,
                            "impressions": 80,
                            "clicks": 5,
                            "revenue": 10.5,
                            "ecpm": 131.25,
                            "source_run_id": 501,
                        }
                    ]
                }
            )
        if url.endswith("/reports/site-hourly"):
            return DummyResponse(
                {
                    "items": [
                        {
                            "account_id": 101,
                            "account_name": "Remote Account",
                            "instance_id": 201,
                            "instance_name": "node-a1",
                            "node_base_url": "https://api.example.com",
                            "node_account_key": "a1",
                            "report_time_utc": "2026-05-14T00:00:00Z",
                            "source_timezone": "UTC",
                            "currency": "USD",
                            "ad_country_code": "US",
                            "ad_country_name": "United States",
                            "ad_slot_id": "slot-1",
                            "ad_slot_name": "Slot 1",
                            "site_name": "alpha.example.com",
                            "requests": 120,
                            "responses_served": 100,
                            "impressions": 80,
                            "clicks": 5,
                            "revenue": 10.5,
                            "ecpm": 131.25,
                            "source_run_id": 501,
                        }
                    ]
                }
            )
        if url.endswith("/reports/link-daily"):
            return DummyResponse(
                {
                    "items": [
                        {
                            "account_id": 101,
                            "account_name": "Remote Account",
                            "instance_id": 201,
                            "instance_name": "node-a1",
                            "node_base_url": "https://api.example.com",
                            "node_account_key": "a1",
                            "report_date": "2026-05-14",
                            "site_name": "alpha.example.com",
                            "link_key": "url-1",
                            "responses_served": 100,
                            "impressions": 80,
                            "clicks": 5,
                            "revenue": 10.5,
                            "ecpm": 131.25,
                            "source_run_id": 501,
                        }
                    ]
                }
            )
        if url.endswith("/reports/account-daily") or url.endswith("/reports/site-daily"):
            return DummyResponse({"items": []})
        raise AssertionError(f"unexpected url {url}")

    monkeypatch.setattr(sync_service.httpx, "get", fake_get)

    response = client.post(
        "/api/v1/sync/run",
        headers=super_headers,
        json={"sync_mode": "single_day", "start_date": "2026-05-14", "end_date": "2026-05-14"},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "success"


def test_non_super_user_cannot_trigger_sync(client: TestClient, admin_headers: dict[str, str]) -> None:
    response = client.post(
        "/api/v1/sync/run",
        headers=admin_headers,
        json={"sync_mode": "single_day", "start_date": "2026-05-14", "end_date": "2026-05-14"},
    )

    assert response.status_code == 403


def test_generic_sync_request_only_allows_hourly_reports(
    client: TestClient,
    super_headers: dict[str, str],
) -> None:
    request = sync_schemas.SyncRunRequest(
        sync_mode="single_day",
        start_date=date(2026, 5, 14),
        end_date=date(2026, 5, 14),
    )

    assert request.report_scope == "hourly"

    response = client.post(
        "/api/v1/sync/run",
        headers=super_headers,
        json={
            "sync_mode": "single_day",
            "start_date": "2026-05-14",
            "end_date": "2026-05-14",
            "report_scope": "daily",
        },
    )

    assert response.status_code == 422


def test_super_user_can_get_sync_job_detail(
    client: TestClient, super_headers: dict[str, str], monkeypatch
) -> None:
    def fake_get(
        url: str,
        params: dict[str, str] | None = None,
        headers: dict[str, str] | None = None,
        timeout: int = 30,
    ):
        class DummyResponse:
            def __init__(self, payload: dict[str, object]) -> None:
                self._payload = payload
                self.status_code = 200

            def raise_for_status(self) -> None:
                return None

            def json(self) -> dict[str, object]:
                return self._payload

        payloads = {
            "/resources/accounts": {
                "items": [
                    {
                        "account_id": 101,
                        "account_name": "Remote Account",
                        "external_account_key": "a1",
                        "network_code": "12345",
                        "status": "active",
                        "currency": "USD",
                        "default_display_timezone": "America/Los_Angeles",
                    }
                ]
            },
            "/resources/nodes": {
                "items": [
                    {
                        "account_id": 101,
                        "account_name": "Remote Account",
                        "instance_id": 201,
                        "instance_name": "node-a1",
                        "node_base_url": "https://api.example.com",
                        "node_account_key": "a1",
                        "status": "active",
                    }
                ]
            },
            "/resources/sites": {
                "items": [
                    {
                        "account_id": 101,
                        "account_name": "Remote Account",
                        "instance_id": 201,
                        "instance_name": "node-a1",
                        "node_base_url": "https://api.example.com",
                        "node_account_key": "a1",
                        "site_name": "alpha.example.com",
                        "status": "active",
                    }
                ]
            },
            "/resources/links": {
                "items": [
                    {
                        "account_id": 101,
                        "account_name": "Remote Account",
                        "instance_id": 201,
                        "instance_name": "node-a1",
                        "node_base_url": "https://api.example.com",
                        "node_account_key": "a1",
                        "site_name": "alpha.example.com",
                        "link_key": "url-1",
                        "link_name": "Link 1",
                        "destination_url": "https://alpha.example.com/a",
                        "status": "active",
                    }
                ]
            },
            "/reports/account-hourly": {
                "items": [
                    {
                        "account_id": 101,
                        "account_name": "Remote Account",
                        "instance_id": 201,
                        "instance_name": "node-a1",
                        "node_base_url": "https://api.example.com",
                        "node_account_key": "a1",
                        "report_time_utc": "2026-05-14T00:00:00Z",
                        "source_timezone": "UTC",
                        "currency": "USD",
                        "ad_country_code": "US",
                        "ad_country_name": "United States",
                        "ad_slot_id": "slot-1",
                        "ad_slot_name": "Slot 1",
                        "responses_served": 100,
                        "impressions": 80,
                        "clicks": 5,
                        "revenue": 10.5,
                        "ecpm": 131.25,
                        "source_run_id": 501,
                    }
                ]
            },
            "/reports/site-hourly": {
                "items": [
                    {
                        "account_id": 101,
                        "account_name": "Remote Account",
                        "instance_id": 201,
                        "instance_name": "node-a1",
                        "node_base_url": "https://api.example.com",
                        "node_account_key": "a1",
                        "report_time_utc": "2026-05-14T00:00:00Z",
                        "source_timezone": "UTC",
                        "currency": "USD",
                        "ad_country_code": "US",
                        "ad_country_name": "United States",
                        "ad_slot_id": "slot-1",
                        "ad_slot_name": "Slot 1",
                        "site_name": "alpha.example.com",
                        "responses_served": 100,
                        "impressions": 80,
                        "clicks": 5,
                        "revenue": 10.5,
                        "ecpm": 131.25,
                        "source_run_id": 501,
                    }
                ]
            },
            "/reports/link-daily": {
                "items": [
                    {
                        "account_id": 101,
                        "account_name": "Remote Account",
                        "instance_id": 201,
                        "instance_name": "node-a1",
                        "node_base_url": "https://api.example.com",
                        "node_account_key": "a1",
                        "report_date": "2026-05-14",
                        "site_name": "alpha.example.com",
                        "link_key": "url-1",
                        "responses_served": 100,
                        "impressions": 80,
                        "clicks": 5,
                        "revenue": 10.5,
                        "ecpm": 131.25,
                        "source_run_id": 501,
                    }
                ]
            },
            "/reports/account-daily": {"items": []},
            "/reports/site-daily": {"items": []},
        }
        for suffix, payload in payloads.items():
            if url.endswith(suffix):
                return DummyResponse(payload)
        raise AssertionError(f"unexpected url {url}")

    monkeypatch.setattr(sync_service.httpx, "get", fake_get)

    run_response = client.post(
        "/api/v1/sync/run",
        headers=super_headers,
        json={"sync_mode": "single_day", "start_date": "2026-05-14", "end_date": "2026-05-14"},
    )

    assert run_response.status_code == 200
    job_id = run_response.json()["id"]

    detail_response = client.get(f"/api/v1/sync/jobs/{job_id}", headers=super_headers)

    assert detail_response.status_code == 200
    payload = detail_response.json()
    assert payload["id"] == job_id
    assert payload["status"] == "success"
    assert len(payload["items"]) == 6
    assert payload["items"][0]["resource_type"] == "accounts"
    assert {item["resource_type"] for item in payload["items"]}.isdisjoint({"account_daily", "site_daily", "link_daily"})


def test_sync_upserts_link_daily_rows(db_session: Session, seeded_super_user, monkeypatch) -> None:
    def fake_get(
        url: str,
        params: dict[str, str] | None = None,
        headers: dict[str, str] | None = None,
        timeout: int = 30,
    ):
        class DummyResponse:
            def __init__(self, payload: dict[str, object]) -> None:
                self._payload = payload
                self.status_code = 200

            def raise_for_status(self) -> None:
                return None

            def json(self) -> dict[str, object]:
                return self._payload

        payloads = {
            "/resources/accounts": {
                "items": [
                    {
                        "account_id": 101,
                        "account_name": "Remote Account",
                        "external_account_key": "a1",
                        "network_code": "12345",
                        "status": "active",
                        "currency": "USD",
                        "default_display_timezone": "America/Los_Angeles",
                    }
                ]
            },
            "/resources/nodes": {
                "items": [
                    {
                        "account_id": 101,
                        "account_name": "Remote Account",
                        "instance_id": 201,
                        "instance_name": "node-a1",
                        "node_base_url": "https://api.example.com",
                        "node_account_key": "a1",
                        "status": "active",
                    }
                ]
            },
            "/resources/sites": {
                "items": [
                    {
                        "account_id": 101,
                        "account_name": "Remote Account",
                        "instance_id": 201,
                        "instance_name": "node-a1",
                        "node_base_url": "https://api.example.com",
                        "node_account_key": "a1",
                        "site_name": "alpha.example.com",
                        "status": "active",
                    }
                ]
            },
            "/resources/links": {
                "items": [
                    {
                        "account_id": 101,
                        "account_name": "Remote Account",
                        "instance_id": 201,
                        "instance_name": "node-a1",
                        "node_base_url": "https://api.example.com",
                        "node_account_key": "a1",
                        "site_name": "alpha.example.com",
                        "link_key": "url-1",
                        "link_name": "Link 1",
                        "destination_url": "https://alpha.example.com/a",
                        "status": "active",
                    },
                    {
                        "account_id": 101,
                        "account_name": "Remote Account",
                        "instance_id": 201,
                        "instance_name": "node-a1",
                        "node_base_url": "https://api.example.com",
                        "node_account_key": "a1",
                        "site_name": "alpha.example.com",
                        "link_key": "url-2",
                        "link_name": "Link 2",
                        "destination_url": "https://alpha.example.com/b",
                        "status": "active",
                    },
                ]
            },
            "/reports/account-hourly": {
                "items": [
                    {
                        "account_id": 101,
                        "account_name": "Remote Account",
                        "instance_id": 201,
                        "instance_name": "node-a1",
                        "node_base_url": "https://api.example.com",
                        "node_account_key": "a1",
                        "report_time_utc": "2026-05-14T00:00:00Z",
                        "source_timezone": "UTC",
                        "currency": "USD",
                        "ad_country_code": "US",
                        "ad_country_name": "United States",
                        "ad_slot_id": "slot-1",
                        "ad_slot_name": "Slot 1",
                        "requests": 120,
                        "responses_served": 150,
                        "impressions": 120,
                        "clicks": 7,
                        "revenue": 15.0,
                        "ecpm": 125.0,
                        "source_run_id": 600,
                    }
                ]
            },
            "/reports/site-hourly": {
                "items": [
                    {
                        "account_id": 101,
                        "account_name": "Remote Account",
                        "instance_id": 201,
                        "instance_name": "node-a1",
                        "node_base_url": "https://api.example.com",
                        "node_account_key": "a1",
                        "report_time_utc": "2026-05-14T00:00:00Z",
                        "source_timezone": "UTC",
                        "currency": "USD",
                        "ad_country_code": "US",
                        "ad_country_name": "United States",
                        "ad_slot_id": "slot-1",
                        "ad_slot_name": "Slot 1",
                        "site_name": "alpha.example.com",
                        "requests": 120,
                        "responses_served": 150,
                        "impressions": 120,
                        "clicks": 7,
                        "revenue": 15.0,
                        "ecpm": 125.0,
                        "source_run_id": 600,
                    }
                ]
            },
            "/reports/link-daily": {
                "items": [
                    {
                        "account_id": 101,
                        "account_name": "Remote Account",
                        "instance_id": 201,
                        "instance_name": "node-a1",
                        "node_base_url": "https://api.example.com",
                        "node_account_key": "a1",
                        "report_date": "2026-05-14",
                        "site_name": "alpha.example.com",
                        "link_key": "url-1",
                        "responses_served": 100,
                        "impressions": 80,
                        "clicks": 5,
                        "revenue": 10.5,
                        "ecpm": 131.25,
                        "source_run_id": 600,
                    },
                    {
                        "account_id": 101,
                        "account_name": "Remote Account",
                        "instance_id": 201,
                        "instance_name": "node-a1",
                        "node_base_url": "https://api.example.com",
                        "node_account_key": "a1",
                        "report_date": "2026-05-14",
                        "site_name": "alpha.example.com",
                        "link_key": "url-2",
                        "responses_served": 50,
                        "impressions": 40,
                        "clicks": 2,
                        "revenue": 4.5,
                        "ecpm": 112.5,
                        "source_run_id": 600,
                    },
                ]
            },
            "/reports/account-daily": {"items": []},
            "/reports/site-daily": {"items": []},
        }
        for suffix, payload in payloads.items():
            if url.endswith(suffix):
                return DummyResponse(payload)
        raise AssertionError(f"unexpected url {url}")

    monkeypatch.setattr(sync_service.httpx, "get", fake_get)

    job = sync_service.run_sync(
        db_session,
        actor=seeded_super_user,
        start_date=date(2026, 5, 14),
        end_date=date(2026, 5, 14),
        sync_mode="single_day",
    )

    assert isinstance(job, SyncJob)
    assert job.status == "success"
    assert db_session.query(AccountHourlyReport).count() == 1
    assert db_session.query(SiteHourlyReport).count() == 1
    assert db_session.query(LinkDailyReport).count() == 2
    assert db_session.query(AccountHourlyReport).one().requests == 120
    assert db_session.query(SiteHourlyReport).one().requests == 120
    revenue_values = sorted(row.revenue for row in db_session.query(LinkDailyReport).all())
    assert revenue_values == [Decimal("4.500000"), Decimal("10.500000")]


def test_sync_backfills_missing_site_and_link_from_report_rows(
    db_session: Session,
    seeded_super_user,
    monkeypatch,
) -> None:
    def fake_get(
        url: str,
        params: dict[str, str] | None = None,
        headers: dict[str, str] | None = None,
        timeout: int = 30,
    ):
        class DummyResponse:
            def __init__(self, payload: dict[str, object]) -> None:
                self._payload = payload
                self.status_code = 200

            def raise_for_status(self) -> None:
                return None

            def json(self) -> dict[str, object]:
                return self._payload

        payloads = {
            "/resources/accounts": {
                "items": [
                    {
                        "account_id": 101,
                        "account_name": "Remote Account",
                        "external_account_key": "stones-a1",
                        "network_code": "12345",
                        "status": "active",
                        "currency": "USD",
                        "default_display_timezone": "America/Los_Angeles",
                    }
                ]
            },
            "/resources/nodes": {
                "items": [
                    {
                        "account_id": 101,
                        "account_name": "Remote Account",
                        "instance_id": 201,
                        "instance_name": "stones-node-1",
                        "node_base_url": "https://api.example.com",
                        "node_account_key": "stones-a1",
                        "status": "active",
                    }
                ]
            },
            "/resources/sites": {
                "items": []
            },
            "/resources/links": {
                "items": []
            },
            "/reports/account-hourly": {
                "items": [
                    {
                        "account_id": 101,
                        "account_name": "Remote Account",
                        "instance_id": 201,
                        "instance_name": "stones-node-1",
                        "node_base_url": "https://api.example.com",
                        "node_account_key": "stones-a1",
                        "report_time_utc": "2026-04-01T00:00:00Z",
                        "source_timezone": "UTC",
                        "currency": "USD",
                        "ad_country_code": "US",
                        "ad_country_name": "United States",
                        "ad_slot_id": "slot-1",
                        "ad_slot_name": "Slot 1",
                        "responses_served": 10,
                        "impressions": 8,
                        "clicks": 1,
                        "revenue": 1.5,
                        "ecpm": 187.5,
                        "source_run_id": 700,
                    }
                ]
            },
            "/reports/site-hourly": {
                "items": [
                    {
                        "account_id": 101,
                        "account_name": "Remote Account",
                        "instance_id": 201,
                        "instance_name": "stones-node-1",
                        "node_base_url": "https://api.example.com",
                        "node_account_key": "stones-a1",
                        "report_time_utc": "2026-04-01T00:00:00Z",
                        "source_timezone": "UTC",
                        "currency": "USD",
                        "ad_country_code": "US",
                        "ad_country_name": "United States",
                        "ad_slot_id": "slot-1",
                        "ad_slot_name": "Slot 1",
                        "site_name": "nose.stonesgame.com",
                        "responses_served": 10,
                        "impressions": 8,
                        "clicks": 1,
                        "revenue": 1.5,
                        "ecpm": 187.5,
                        "source_run_id": 700,
                    }
                ]
            },
            "/reports/link-daily": {
                "items": [
                    {
                        "account_id": 101,
                        "account_name": "Remote Account",
                        "instance_id": 201,
                        "instance_name": "stones-node-1",
                        "node_base_url": "https://api.example.com",
                        "node_account_key": "stones-a1",
                        "report_date": "2026-04-01",
                        "site_name": "nose.stonesgame.com",
                        "link_key": "nose-link-1",
                        "responses_served": 10,
                        "impressions": 8,
                        "clicks": 1,
                        "revenue": 1.5,
                        "ecpm": 187.5,
                        "source_run_id": 700,
                    }
                ]
            },
            "/reports/account-daily": {"items": []},
            "/reports/site-daily": {"items": []},
        }
        for suffix, payload in payloads.items():
            if url.endswith(suffix):
                return DummyResponse(payload)
        raise AssertionError(f"unexpected url {url}")

    monkeypatch.setattr(sync_service.httpx, "get", fake_get)

    job = sync_service.run_sync(
        db_session,
        actor=seeded_super_user,
        start_date=date(2026, 4, 1),
        end_date=date(2026, 4, 1),
        sync_mode="single_day",
    )

    assert isinstance(job, SyncJob)
    assert job.status == "success"

    site_rows = db_session.query(sync_service.ManagedSite).all()
    link_rows = db_session.query(sync_service.ManagedLink).all()
    assert len(site_rows) == 1
    assert site_rows[0].site_name == "nose.stonesgame.com"
    assert len(link_rows) == 1
    assert link_rows[0].link_key == "nose-link-1"
    assert db_session.query(LinkDailyReport).count() == 1


def test_sync_falls_back_to_daily_reports_when_hourly_is_empty(
    db_session: Session,
    seeded_super_user,
    monkeypatch,
) -> None:
    def fake_get(
        url: str,
        params: dict[str, str] | None = None,
        headers: dict[str, str] | None = None,
        timeout: int = 30,
    ):
        class DummyResponse:
            def __init__(self, payload: dict[str, object]) -> None:
                self._payload = payload
                self.status_code = 200

            def raise_for_status(self) -> None:
                return None

            def json(self) -> dict[str, object]:
                return self._payload

        payloads = {
            "/resources/accounts": {
                "items": [
                    {
                        "account_id": 101,
                        "account_name": "Remote Account",
                        "external_account_key": "fallback-a1",
                        "network_code": "12345",
                        "status": "active",
                        "currency": "USD",
                        "default_display_timezone": "America/Los_Angeles",
                    }
                ]
            },
            "/resources/nodes": {
                "items": [
                    {
                        "account_id": 101,
                        "account_name": "Remote Account",
                        "instance_id": 201,
                        "instance_name": "fallback-node-1",
                        "node_base_url": "https://api.example.com",
                        "node_account_key": "fallback-a1",
                        "status": "active",
                    }
                ]
            },
            "/resources/sites": {
                "items": [
                    {
                        "account_id": 101,
                        "account_name": "Remote Account",
                        "instance_id": 201,
                        "instance_name": "fallback-node-1",
                        "node_base_url": "https://api.example.com",
                        "node_account_key": "fallback-a1",
                        "site_name": "fallback.example.com",
                        "status": "active",
                    }
                ]
            },
            "/resources/links": {
                "items": [
                    {
                        "account_id": 101,
                        "account_name": "Remote Account",
                        "instance_id": 201,
                        "instance_name": "fallback-node-1",
                        "node_base_url": "https://api.example.com",
                        "node_account_key": "fallback-a1",
                        "site_name": "fallback.example.com",
                        "link_key": "fallback-link-1",
                        "link_name": "Fallback Link 1",
                        "destination_url": "https://fallback.example.com/a",
                        "status": "active",
                    }
                ]
            },
            "/reports/account-hourly": {"items": []},
            "/reports/site-hourly": {"items": []},
            "/reports/account-daily": {
                "items": [
                    {
                        "account_id": 101,
                        "account_name": "Remote Account",
                        "instance_id": 201,
                        "instance_name": "fallback-node-1",
                        "node_base_url": "https://api.example.com",
                        "node_account_key": "fallback-a1",
                        "report_date": "2026-05-14",
                        "site_count": 1,
                        "requests": 125,
                        "responses_served": 100,
                        "impressions": 80,
                        "clicks": 5,
                        "revenue": 10.5,
                        "ecpm": 131.25,
                        "source_run_id": 900,
                        "is_finalized": True,
                    }
                ]
            },
            "/reports/site-daily": {
                "items": [
                    {
                        "account_id": 101,
                        "account_name": "Remote Account",
                        "instance_id": 201,
                        "instance_name": "fallback-node-1",
                        "node_base_url": "https://api.example.com",
                        "node_account_key": "fallback-a1",
                        "report_date": "2026-05-14",
                        "site_name": "fallback.example.com",
                        "requests": 125,
                        "responses_served": 100,
                        "impressions": 80,
                        "clicks": 5,
                        "revenue": 10.5,
                        "ecpm": 131.25,
                        "source_run_id": 900,
                        "is_finalized": True,
                    }
                ]
            },
            "/reports/link-daily": {
                "items": [
                    {
                        "account_id": 101,
                        "account_name": "Remote Account",
                        "instance_id": 201,
                        "instance_name": "fallback-node-1",
                        "node_base_url": "https://api.example.com",
                        "node_account_key": "fallback-a1",
                        "report_date": "2026-05-14",
                        "site_name": "fallback.example.com",
                        "link_key": "fallback-link-1",
                        "responses_served": 100,
                        "impressions": 80,
                        "clicks": 5,
                        "revenue": 10.5,
                        "ecpm": 131.25,
                        "source_run_id": 900,
                        "is_finalized": True,
                    }
                ]
            },
        }
        for suffix, payload in payloads.items():
            if url.endswith(suffix):
                return DummyResponse(payload)
        raise AssertionError(f"unexpected url {url}")

    monkeypatch.setattr(sync_service.httpx, "get", fake_get)

    job = sync_service.run_sync(
        db_session,
        actor=seeded_super_user,
        start_date=date(2026, 5, 14),
        end_date=date(2026, 5, 14),
        sync_mode="single_day",
    )

    assert isinstance(job, SyncJob)
    assert job.status == "success"
    assert db_session.query(AccountHourlyReport).count() == 0
    assert db_session.query(SiteHourlyReport).count() == 0
    assert db_session.query(AccountDailyReport).count() == 1
    assert db_session.query(SiteDailyReport).count() == 1
    assert db_session.query(LinkDailyReport).count() == 1
    account_daily = db_session.query(AccountDailyReport).one()
    site_daily = db_session.query(SiteDailyReport).one()
    assert account_daily.requests == 125
    assert site_daily.requests == 125
    items = db_session.query(sync_service.SyncJobItem).filter(sync_service.SyncJobItem.sync_job_id == job.id).all()
    resource_types = [item.resource_type for item in items]
    assert "account_daily" in resource_types
    assert "site_daily" in resource_types


def test_sync_replaces_hourly_snapshot_for_source_report_day(
    db_session: Session,
    seeded_super_user,
    monkeypatch,
) -> None:
    account = ManagedAccount(
        external_account_key="replace-a1",
        account_name="Replace Account",
        network_code="12345",
        status="active",
        currency="USD",
        display_currency="USD",
        default_display_timezone="America/Los_Angeles",
    )
    db_session.add(account)
    db_session.flush()

    node = ManagedNode(
        account_id=account.id,
        node_name="replace-node-1",
        report_base_url="https://api.example.com",
        node_account_key="replace-a1",
        status="active",
    )
    db_session.add(node)
    db_session.flush()

    site = ManagedSite(
        account_id=account.id,
        node_id=node.id,
        site_name="replace.example.com",
        status="active",
    )
    db_session.add(site)
    db_session.flush()

    db_session.add(
        AccountHourlyReport(
            account_id=account.id,
            report_time_utc=datetime(2026, 6, 25, 7, 0, tzinfo=timezone.utc),
            source_timezone="America/Los_Angeles",
            currency="USD",
            ad_country_code="ALL",
            ad_country_name="ALL",
            ad_slot_id="ALL",
            ad_slot_name="ALL",
            requests=999,
            responses_served=999,
            impressions=999,
            clicks=99,
            revenue=Decimal("99.000000"),
            ecpm=Decimal("99.000000"),
            source_run_id=1,
        )
    )
    db_session.add(
        SiteHourlyReport(
            account_id=account.id,
            node_id=node.id,
            site_id=site.id,
            report_time_utc=datetime(2026, 6, 25, 7, 0, tzinfo=timezone.utc),
            source_timezone="America/Los_Angeles",
            currency="USD",
            ad_country_code="ALL",
            ad_country_name="ALL",
            ad_slot_id="ALL",
            ad_slot_name="ALL",
            requests=999,
            responses_served=999,
            impressions=999,
            clicks=99,
            revenue=Decimal("99.000000"),
            ecpm=Decimal("99.000000"),
            source_run_id=1,
        )
    )
    db_session.add(
        AccountHourlyReport(
            account_id=account.id,
            report_time_utc=datetime(2026, 6, 26, 7, 0, tzinfo=timezone.utc),
            source_timezone="America/Los_Angeles",
            currency="USD",
            ad_country_code="KEEP",
            ad_country_name="Keep",
            ad_slot_id="KEEP",
            ad_slot_name="Keep",
            requests=5,
            responses_served=5,
            impressions=5,
            clicks=1,
            revenue=Decimal("1.000000"),
            ecpm=Decimal("1.000000"),
            source_run_id=2,
        )
    )
    db_session.add(
        SiteHourlyReport(
            account_id=account.id,
            node_id=node.id,
            site_id=site.id,
            report_time_utc=datetime(2026, 6, 26, 7, 0, tzinfo=timezone.utc),
            source_timezone="America/Los_Angeles",
            currency="USD",
            ad_country_code="KEEP",
            ad_country_name="Keep",
            ad_slot_id="KEEP",
            ad_slot_name="Keep",
            requests=5,
            responses_served=5,
            impressions=5,
            clicks=1,
            revenue=Decimal("1.000000"),
            ecpm=Decimal("1.000000"),
            source_run_id=2,
        )
    )
    db_session.commit()

    def fake_get(
        url: str,
        params: dict[str, str] | None = None,
        headers: dict[str, str] | None = None,
        timeout: int = 30,
    ):
        class DummyResponse:
            def __init__(self, payload: dict[str, object]) -> None:
                self._payload = payload
                self.status_code = 200

            def raise_for_status(self) -> None:
                return None

            def json(self) -> dict[str, object]:
                return self._payload

        payloads = {
            "/resources/accounts": {
                "items": [
                    {
                        "account_id": 101,
                        "account_name": "Replace Account",
                        "external_account_key": "replace-a1",
                        "network_code": "12345",
                        "status": "active",
                        "currency": "USD",
                        "default_display_timezone": "America/Los_Angeles",
                    }
                ]
            },
            "/resources/nodes": {
                "items": [
                    {
                        "account_id": 101,
                        "account_name": "Replace Account",
                        "instance_id": 201,
                        "instance_name": "replace-node-1",
                        "node_base_url": "https://api.example.com",
                        "node_account_key": "replace-a1",
                        "status": "active",
                    }
                ]
            },
            "/resources/sites": {
                "items": [
                    {
                        "account_id": 101,
                        "account_name": "Replace Account",
                        "instance_id": 201,
                        "instance_name": "replace-node-1",
                        "node_base_url": "https://api.example.com",
                        "node_account_key": "replace-a1",
                        "site_name": "replace.example.com",
                        "status": "active",
                    }
                ]
            },
            "/resources/links": {"items": []},
            "/reports/account-hourly": {
                "items": [
                    {
                        "account_id": 101,
                        "account_name": "Replace Account",
                        "instance_id": 201,
                        "instance_name": "replace-node-1",
                        "node_base_url": "https://api.example.com",
                        "node_account_key": "replace-a1",
                        "report_time_utc": "2026-06-25T07:00:00Z",
                        "source_timezone": "America/Los_Angeles",
                        "currency": "USD",
                        "ad_country_code": "US",
                        "ad_country_name": "United States",
                        "ad_slot_id": "slot-1",
                        "ad_slot_name": "Slot 1",
                        "requests": 120,
                        "responses_served": 100,
                        "impressions": 80,
                        "clicks": 5,
                        "revenue": 10.5,
                        "ecpm": 131.25,
                        "source_run_id": 900,
                        "is_finalized": True,
                    }
                ]
            },
            "/reports/site-hourly": {
                "items": [
                    {
                        "account_id": 101,
                        "account_name": "Replace Account",
                        "instance_id": 201,
                        "instance_name": "replace-node-1",
                        "node_base_url": "https://api.example.com",
                        "node_account_key": "replace-a1",
                        "site_name": "replace.example.com",
                        "report_time_utc": "2026-06-25T07:00:00Z",
                        "source_timezone": "America/Los_Angeles",
                        "currency": "USD",
                        "ad_country_code": "US",
                        "ad_country_name": "United States",
                        "ad_slot_id": "slot-1",
                        "ad_slot_name": "Slot 1",
                        "requests": 120,
                        "responses_served": 100,
                        "impressions": 80,
                        "clicks": 5,
                        "revenue": 10.5,
                        "ecpm": 131.25,
                        "source_run_id": 900,
                        "is_finalized": True,
                    }
                ]
            },
            "/reports/link-daily": {"items": []},
            "/reports/account-daily": {"items": []},
            "/reports/site-daily": {"items": []},
        }
        for suffix, payload in payloads.items():
            if url.endswith(suffix):
                return DummyResponse(payload)
        raise AssertionError(f"unexpected url {url}")

    monkeypatch.setattr(sync_service.httpx, "get", fake_get)

    job = sync_service.run_sync(
        db_session,
        actor=seeded_super_user,
        start_date=date(2026, 6, 25),
        end_date=date(2026, 6, 25),
        sync_mode="single_day",
    )

    assert job.status == "success"

    account_rows = (
        db_session.query(AccountHourlyReport)
        .filter(AccountHourlyReport.account_id == account.id)
        .order_by(AccountHourlyReport.report_time_utc.asc(), AccountHourlyReport.ad_country_code.asc())
        .all()
    )
    site_rows = (
        db_session.query(SiteHourlyReport)
        .filter(SiteHourlyReport.site_id == site.id)
        .order_by(SiteHourlyReport.report_time_utc.asc(), SiteHourlyReport.ad_country_code.asc())
        .all()
    )

    assert len(account_rows) == 2
    assert len(site_rows) == 2
    assert {(row.ad_country_code, row.ad_slot_id) for row in account_rows} == {("US", "slot-1"), ("KEEP", "KEEP")}
    assert {(row.ad_country_code, row.ad_slot_id) for row in site_rows} == {("US", "slot-1"), ("KEEP", "KEEP")}
    assert all(row.ad_country_code != "ALL" for row in account_rows)
    assert all(row.ad_country_code != "ALL" for row in site_rows)


def test_daily_sync_writes_authoritative_rows_without_removing_existing_hourly_snapshot(
    db_session: Session,
    seeded_super_user,
    monkeypatch,
) -> None:
    account = ManagedAccount(
        external_account_key="fallback-stale-a1",
        account_name="Fallback Stale Account",
        network_code="12345",
        status="active",
        currency="USD",
        display_currency="USD",
        default_display_timezone="America/Los_Angeles",
    )
    db_session.add(account)
    db_session.flush()

    node = ManagedNode(
        account_id=account.id,
        node_name="fallback-stale-node-1",
        report_base_url="https://api.example.com",
        node_account_key="fallback-stale-a1",
        status="active",
    )
    db_session.add(node)
    db_session.flush()

    site = ManagedSite(
        account_id=account.id,
        node_id=node.id,
        site_name="fallback-stale.example.com",
        status="active",
    )
    db_session.add(site)
    db_session.flush()

    db_session.add(
        AccountHourlyReport(
            account_id=account.id,
            report_time_utc=datetime(2026, 5, 14, 7, 0, tzinfo=timezone.utc),
            source_timezone="America/Los_Angeles",
            currency="USD",
            ad_country_code="OLD",
            ad_country_name="Old",
            ad_slot_id="old-slot",
            ad_slot_name="Old Slot",
            requests=999,
            responses_served=999,
            impressions=999,
            clicks=99,
            revenue=Decimal("99.000000"),
            ecpm=Decimal("99.000000"),
            source_run_id=1,
        )
    )
    db_session.add(
        SiteHourlyReport(
            account_id=account.id,
            node_id=node.id,
            site_id=site.id,
            report_time_utc=datetime(2026, 5, 14, 7, 0, tzinfo=timezone.utc),
            source_timezone="America/Los_Angeles",
            currency="USD",
            ad_country_code="OLD",
            ad_country_name="Old",
            ad_slot_id="old-slot",
            ad_slot_name="Old Slot",
            requests=999,
            responses_served=999,
            impressions=999,
            clicks=99,
            revenue=Decimal("99.000000"),
            ecpm=Decimal("99.000000"),
            source_run_id=1,
        )
    )
    db_session.add(
        AccountHourlyReport(
            account_id=account.id,
            report_time_utc=datetime(2026, 5, 15, 7, 0, tzinfo=timezone.utc),
            source_timezone="America/Los_Angeles",
            currency="USD",
            ad_country_code="KEEP",
            ad_country_name="Keep",
            ad_slot_id="keep-slot",
            ad_slot_name="Keep Slot",
            requests=5,
            responses_served=5,
            impressions=5,
            clicks=1,
            revenue=Decimal("1.000000"),
            ecpm=Decimal("1.000000"),
            source_run_id=2,
        )
    )
    db_session.add(
        SiteHourlyReport(
            account_id=account.id,
            node_id=node.id,
            site_id=site.id,
            report_time_utc=datetime(2026, 5, 15, 7, 0, tzinfo=timezone.utc),
            source_timezone="America/Los_Angeles",
            currency="USD",
            ad_country_code="KEEP",
            ad_country_name="Keep",
            ad_slot_id="keep-slot",
            ad_slot_name="Keep Slot",
            requests=5,
            responses_served=5,
            impressions=5,
            clicks=1,
            revenue=Decimal("1.000000"),
            ecpm=Decimal("1.000000"),
            source_run_id=2,
        )
    )
    db_session.commit()

    def fake_get(
        url: str,
        params: dict[str, str] | None = None,
        headers: dict[str, str] | None = None,
        timeout: int = 30,
    ):
        class DummyResponse:
            def __init__(self, payload: dict[str, object]) -> None:
                self._payload = payload
                self.status_code = 200

            def raise_for_status(self) -> None:
                return None

            def json(self) -> dict[str, object]:
                return self._payload

        payloads = {
            "/resources/accounts": {
                "items": [
                    {
                        "account_id": 101,
                        "account_name": "Fallback Stale Account",
                        "external_account_key": "fallback-stale-a1",
                        "network_code": "12345",
                        "status": "active",
                        "currency": "USD",
                        "default_display_timezone": "America/Los_Angeles",
                    }
                ]
            },
            "/resources/nodes": {
                "items": [
                    {
                        "account_id": 101,
                        "account_name": "Fallback Stale Account",
                        "instance_id": 201,
                        "instance_name": "fallback-stale-node-1",
                        "node_base_url": "https://api.example.com",
                        "node_account_key": "fallback-stale-a1",
                        "status": "active",
                    }
                ]
            },
            "/resources/sites": {
                "items": [
                    {
                        "account_id": 101,
                        "account_name": "Fallback Stale Account",
                        "instance_id": 201,
                        "instance_name": "fallback-stale-node-1",
                        "node_base_url": "https://api.example.com",
                        "node_account_key": "fallback-stale-a1",
                        "site_name": "fallback-stale.example.com",
                        "status": "active",
                    }
                ]
            },
            "/resources/links": {"items": []},
            "/reports/account-hourly": {"items": []},
            "/reports/site-hourly": {"items": []},
            "/reports/account-daily": {
                "items": [
                    {
                        "account_id": 101,
                        "account_name": "Fallback Stale Account",
                        "instance_id": 201,
                        "instance_name": "fallback-stale-node-1",
                        "node_base_url": "https://api.example.com",
                            "node_account_key": "fallback-stale-a1",
                            "report_date": "2026-05-14",
                        "site_count": 1,
                        "requests": 125,
                        "responses_served": 100,
                        "impressions": 80,
                        "clicks": 5,
                        "revenue": 10.5,
                        "ecpm": 131.25,
                            "source_run_id": 900,
                            "is_finalized": True,
                    }
                ]
            },
            "/reports/site-daily": {
                "items": [
                    {
                        "account_id": 101,
                        "account_name": "Fallback Stale Account",
                        "instance_id": 201,
                        "instance_name": "fallback-stale-node-1",
                        "node_base_url": "https://api.example.com",
                            "node_account_key": "fallback-stale-a1",
                            "report_date": "2026-05-14",
                            "site_name": "fallback-stale.example.com",
                            "is_finalized": True,
                        "requests": 125,
                        "responses_served": 100,
                        "impressions": 80,
                        "clicks": 5,
                        "revenue": 10.5,
                        "ecpm": 131.25,
                        "source_run_id": 900,
                    }
                ]
            },
            "/reports/link-daily": {"items": []},
        }
        for suffix, payload in payloads.items():
            if url.endswith(suffix):
                return DummyResponse(payload)
        raise AssertionError(f"unexpected url {url}")

    monkeypatch.setattr(sync_service.httpx, "get", fake_get)

    job = sync_service.run_sync(
        db_session,
        actor=seeded_super_user,
        start_date=date(2026, 5, 14),
        end_date=date(2026, 5, 14),
        sync_mode="single_day",
        report_scope="daily",
    )

    assert job.status == "success"

    account_rows = (
        db_session.query(AccountHourlyReport)
        .filter(AccountHourlyReport.account_id == account.id)
        .order_by(AccountHourlyReport.report_time_utc.asc())
        .all()
    )
    site_rows = (
        db_session.query(SiteHourlyReport)
        .filter(SiteHourlyReport.site_id == site.id)
        .order_by(SiteHourlyReport.report_time_utc.asc())
        .all()
    )

    assert [(row.report_time_utc.date(), row.ad_country_code) for row in account_rows] == [
        (date(2026, 5, 14), "OLD"),
        (date(2026, 5, 15), "KEEP"),
    ]
    assert [(row.report_time_utc.date(), row.ad_country_code) for row in site_rows] == [
        (date(2026, 5, 14), "OLD"),
        (date(2026, 5, 15), "KEEP"),
    ]
    assert db_session.query(AccountDailyReport).count() == 1
    assert db_session.query(SiteDailyReport).count() == 1
    items = db_session.query(sync_service.SyncJobItem).filter(sync_service.SyncJobItem.sync_job_id == job.id).all()
    resource_types = [item.resource_type for item in items]
    assert "account_daily" in resource_types
    assert "site_daily" in resource_types
    assert "account_daily_fallback_skipped_existing_hourly" not in resource_types
    assert "site_daily_fallback_skipped_existing_hourly" not in resource_types


def test_sync_preserves_existing_hourly_snapshot_and_writes_daily_when_hourly_upstream_is_empty(
    db_session: Session,
    seeded_super_user,
    monkeypatch,
) -> None:
    account = ManagedAccount(
        external_account_key="preserve-hourly-a1",
        account_name="Preserve Hourly Account",
        network_code="12345",
        status="active",
        currency="USD",
        display_currency="USD",
        default_display_timezone="America/Los_Angeles",
    )
    db_session.add(account)
    db_session.flush()

    node = ManagedNode(
        account_id=account.id,
        node_name="preserve-hourly-node-1",
        report_base_url="https://api.example.com",
        node_account_key="preserve-hourly-a1",
        status="active",
    )
    db_session.add(node)
    db_session.flush()

    site = ManagedSite(
        account_id=account.id,
        node_id=node.id,
        site_name="preserve-hourly.example.com",
        status="active",
    )
    db_session.add(site)
    db_session.flush()

    db_session.add(
        AccountHourlyReport(
            account_id=account.id,
            report_time_utc=datetime(2026, 5, 14, 7, 0, tzinfo=timezone.utc),
            source_timezone="America/Los_Angeles",
            currency="USD",
            ad_country_code="US",
            ad_country_name="United States",
            ad_slot_id="slot-1",
            ad_slot_name="Slot 1",
            requests=120,
            responses_served=100,
            impressions=80,
            clicks=5,
            revenue=Decimal("10.500000"),
            ecpm=Decimal("131.250000"),
            source_run_id=1,
        )
    )
    db_session.add(
        SiteHourlyReport(
            account_id=account.id,
            node_id=node.id,
            site_id=site.id,
            report_time_utc=datetime(2026, 5, 14, 7, 0, tzinfo=timezone.utc),
            source_timezone="America/Los_Angeles",
            currency="USD",
            ad_country_code="US",
            ad_country_name="United States",
            ad_slot_id="slot-1",
            ad_slot_name="Slot 1",
            requests=120,
            responses_served=100,
            impressions=80,
            clicks=5,
            revenue=Decimal("10.500000"),
            ecpm=Decimal("131.250000"),
            source_run_id=1,
        )
    )
    db_session.commit()

    def fake_get(
        url: str,
        params: dict[str, str] | None = None,
        headers: dict[str, str] | None = None,
        timeout: int = 30,
    ):
        class DummyResponse:
            def __init__(self, payload: dict[str, object]) -> None:
                self._payload = payload
                self.status_code = 200

            def raise_for_status(self) -> None:
                return None

            def json(self) -> dict[str, object]:
                return self._payload

        payloads = {
            "/resources/accounts": {
                "items": [
                    {
                        "account_id": 101,
                        "account_name": "Preserve Hourly Account",
                        "external_account_key": "preserve-hourly-a1",
                        "network_code": "12345",
                        "status": "active",
                        "currency": "USD",
                        "default_display_timezone": "America/Los_Angeles",
                    }
                ]
            },
            "/resources/nodes": {
                "items": [
                    {
                        "account_id": 101,
                        "account_name": "Preserve Hourly Account",
                        "instance_id": 201,
                        "instance_name": "preserve-hourly-node-1",
                        "node_base_url": "https://api.example.com",
                        "node_account_key": "preserve-hourly-a1",
                        "status": "active",
                    }
                ]
            },
            "/resources/sites": {
                "items": [
                    {
                        "account_id": 101,
                        "account_name": "Preserve Hourly Account",
                        "instance_id": 201,
                        "instance_name": "preserve-hourly-node-1",
                        "node_base_url": "https://api.example.com",
                        "node_account_key": "preserve-hourly-a1",
                        "site_name": "preserve-hourly.example.com",
                        "status": "active",
                    }
                ]
            },
            "/resources/links": {"items": []},
            "/reports/account-hourly": {"items": []},
            "/reports/site-hourly": {"items": []},
            "/reports/account-daily": {
                "items": [
                    {
                        "account_id": 101,
                        "account_name": "Preserve Hourly Account",
                        "instance_id": 201,
                        "instance_name": "preserve-hourly-node-1",
                        "node_base_url": "https://api.example.com",
                            "node_account_key": "preserve-hourly-a1",
                            "report_date": "2026-05-14",
                            "site_count": 1,
                            "is_finalized": True,
                        "requests": 125,
                        "responses_served": 100,
                        "impressions": 80,
                        "clicks": 5,
                        "revenue": 10.5,
                        "ecpm": 131.25,
                        "source_run_id": 900,
                    }
                ]
            },
            "/reports/site-daily": {
                "items": [
                    {
                        "account_id": 101,
                        "account_name": "Preserve Hourly Account",
                        "instance_id": 201,
                        "instance_name": "preserve-hourly-node-1",
                        "node_base_url": "https://api.example.com",
                            "node_account_key": "preserve-hourly-a1",
                            "report_date": "2026-05-14",
                            "site_name": "preserve-hourly.example.com",
                            "is_finalized": True,
                        "requests": 125,
                        "responses_served": 100,
                        "impressions": 80,
                        "clicks": 5,
                        "revenue": 10.5,
                        "ecpm": 131.25,
                        "source_run_id": 900,
                    }
                ]
            },
            "/reports/link-daily": {"items": []},
        }
        for suffix, payload in payloads.items():
            if url.endswith(suffix):
                return DummyResponse(payload)
        raise AssertionError(f"unexpected url {url}")

    monkeypatch.setattr(sync_service.httpx, "get", fake_get)

    job = sync_service.run_sync(
        db_session,
        actor=seeded_super_user,
        start_date=date(2026, 5, 14),
        end_date=date(2026, 5, 14),
        sync_mode="single_day",
    )

    assert job.status == "success"
    assert db_session.query(AccountHourlyReport).count() == 1
    assert db_session.query(SiteHourlyReport).count() == 1
    assert db_session.query(AccountDailyReport).count() == 1
    assert db_session.query(SiteDailyReport).count() == 1
    items = db_session.query(sync_service.SyncJobItem).filter(sync_service.SyncJobItem.sync_job_id == job.id).all()
    resource_types = [item.resource_type for item in items]
    assert "account_daily" in resource_types
    assert "site_daily" in resource_types


def test_sync_preserves_manually_configured_account_currencies(
    db_session: Session,
    seeded_super_user,
    monkeypatch,
) -> None:
    existing = ManagedAccount(
        external_account_key="locked-a1",
        account_name="Locked Account",
        network_code="12345",
        status="active",
        currency="HKD",
        display_currency="CNY",
        default_display_timezone="UTC",
    )
    db_session.add(existing)
    db_session.commit()

    def fake_get(
        url: str,
        params: dict[str, str] | None = None,
        headers: dict[str, str] | None = None,
        timeout: int = 30,
    ):
        class DummyResponse:
            def __init__(self, payload: dict[str, object]) -> None:
                self._payload = payload
                self.status_code = 200

            def raise_for_status(self) -> None:
                return None

            def json(self) -> dict[str, object]:
                return self._payload

        if url.endswith("/resources/accounts"):
            return DummyResponse(
                {
                    "items": [
                        {
                            "account_id": 101,
                            "account_name": "Locked Account Renamed",
                            "external_account_key": "locked-a1",
                            "network_code": "99999",
                            "status": "active",
                            "currency": "USD",
                            "default_display_timezone": "America/Los_Angeles",
                        }
                    ]
                }
            )
        if url.endswith("/resources/nodes") or url.endswith("/resources/sites") or url.endswith("/resources/links"):
            return DummyResponse({"items": []})
        if url.endswith("/reports/account-hourly") or url.endswith("/reports/site-hourly") or url.endswith("/reports/link-daily"):
            return DummyResponse({"items": []})
        if url.endswith("/reports/account-daily") or url.endswith("/reports/site-daily"):
            return DummyResponse({"items": []})
        raise AssertionError(f"unexpected url {url}")

    monkeypatch.setattr(sync_service.httpx, "get", fake_get)

    job = sync_service.run_sync(
        db_session,
        actor=seeded_super_user,
        start_date=date(2026, 5, 14),
        end_date=date(2026, 5, 14),
        sync_mode="single_day",
    )

    assert job.status == "success"
    db_session.refresh(existing)
    assert existing.account_name == "Locked Account Renamed"
    assert existing.currency == "HKD"
    assert existing.display_currency == "CNY"


def test_sync_filters_resources_and_reports_by_selected_node_ids(
    db_session: Session,
    seeded_super_user,
    monkeypatch,
) -> None:
    selected_account = ManagedAccount(
        external_account_key="pick-a1",
        account_name="Pick A1",
        network_code="12345",
        status="active",
        currency="USD",
        display_currency="USD",
        default_display_timezone="UTC",
    )
    other_account = ManagedAccount(
        external_account_key="pick-a2",
        account_name="Pick A2",
        network_code="67890",
        status="active",
        currency="USD",
        display_currency="USD",
        default_display_timezone="UTC",
    )
    db_session.add_all([selected_account, other_account])
    db_session.flush()

    selected_node = ManagedNode(
        account_id=selected_account.id,
        node_name="pick-node-a1",
        report_base_url="https://api.example.com/a1",
        node_account_key="pick-a1",
        status="active",
    )
    other_node = ManagedNode(
        account_id=other_account.id,
        node_name="pick-node-a2",
        report_base_url="https://api.example.com/a2",
        node_account_key="pick-a2",
        status="active",
    )
    db_session.add_all([selected_node, other_node])
    db_session.commit()

    def fake_get(
        url: str,
        params: dict[str, str] | None = None,
        headers: dict[str, str] | None = None,
        timeout: int = 30,
    ):
        class DummyResponse:
            def __init__(self, payload: dict[str, object]) -> None:
                self._payload = payload
                self.status_code = 200

            def raise_for_status(self) -> None:
                return None

            def json(self) -> dict[str, object]:
                return self._payload

        payloads = {
            "/resources/accounts": {
                "items": [
                    {
                        "account_id": 101,
                        "account_name": "Pick A1",
                        "external_account_key": "pick-a1",
                        "network_code": "12345",
                        "status": "active",
                        "currency": "USD",
                        "default_display_timezone": "UTC",
                    },
                    {
                        "account_id": 102,
                        "account_name": "Pick A2",
                        "external_account_key": "pick-a2",
                        "network_code": "67890",
                        "status": "active",
                        "currency": "USD",
                        "default_display_timezone": "UTC",
                    },
                ]
            },
            "/resources/nodes": {
                "items": [
                    {
                        "account_id": 101,
                        "account_name": "Pick A1",
                        "instance_id": 201,
                        "instance_name": "pick-node-a1",
                        "node_base_url": "https://api.example.com/a1",
                        "node_account_key": "pick-a1",
                        "status": "active",
                    },
                    {
                        "account_id": 102,
                        "account_name": "Pick A2",
                        "instance_id": 202,
                        "instance_name": "pick-node-a2",
                        "node_base_url": "https://api.example.com/a2",
                        "node_account_key": "pick-a2",
                        "status": "active",
                    },
                ]
            },
            "/resources/sites": {
                "items": [
                    {
                        "account_id": 101,
                        "account_name": "Pick A1",
                        "instance_id": 201,
                        "instance_name": "pick-node-a1",
                        "node_base_url": "https://api.example.com/a1",
                        "node_account_key": "pick-a1",
                        "site_name": "pick-a1.example.com",
                        "status": "active",
                    },
                    {
                        "account_id": 102,
                        "account_name": "Pick A2",
                        "instance_id": 202,
                        "instance_name": "pick-node-a2",
                        "node_base_url": "https://api.example.com/a2",
                        "node_account_key": "pick-a2",
                        "site_name": "pick-a2.example.com",
                        "status": "active",
                    },
                ]
            },
            "/resources/links": {
                "items": [
                    {
                        "account_id": 101,
                        "account_name": "Pick A1",
                        "instance_id": 201,
                        "instance_name": "pick-node-a1",
                        "node_base_url": "https://api.example.com/a1",
                        "node_account_key": "pick-a1",
                        "site_name": "pick-a1.example.com",
                        "link_key": "pick-link-a1",
                        "link_name": "Pick Link A1",
                        "destination_url": "https://pick-a1.example.com",
                        "status": "active",
                    },
                    {
                        "account_id": 102,
                        "account_name": "Pick A2",
                        "instance_id": 202,
                        "instance_name": "pick-node-a2",
                        "node_base_url": "https://api.example.com/a2",
                        "node_account_key": "pick-a2",
                        "site_name": "pick-a2.example.com",
                        "link_key": "pick-link-a2",
                        "link_name": "Pick Link A2",
                        "destination_url": "https://pick-a2.example.com",
                        "status": "active",
                    },
                ]
            },
            "/reports/account-hourly": {
                "items": [
                    {
                        "account_id": 101,
                        "account_name": "Pick A1",
                        "instance_id": 201,
                        "instance_name": "pick-node-a1",
                        "node_base_url": "https://api.example.com/a1",
                        "node_account_key": "pick-a1",
                        "report_time_utc": "2026-05-14T00:00:00Z",
                        "source_timezone": "UTC",
                        "currency": "USD",
                        "ad_country_code": "US",
                        "ad_country_name": "United States",
                        "ad_slot_id": "slot-1",
                        "ad_slot_name": "Slot 1",
                        "requests": 10,
                        "responses_served": 9,
                        "impressions": 8,
                        "clicks": 1,
                        "revenue": 1.5,
                        "ecpm": 187.5,
                        "source_run_id": 900,
                    },
                    {
                        "account_id": 102,
                        "account_name": "Pick A2",
                        "instance_id": 202,
                        "instance_name": "pick-node-a2",
                        "node_base_url": "https://api.example.com/a2",
                        "node_account_key": "pick-a2",
                        "report_time_utc": "2026-05-14T00:00:00Z",
                        "source_timezone": "UTC",
                        "currency": "USD",
                        "ad_country_code": "US",
                        "ad_country_name": "United States",
                        "ad_slot_id": "slot-2",
                        "ad_slot_name": "Slot 2",
                        "requests": 20,
                        "responses_served": 18,
                        "impressions": 16,
                        "clicks": 2,
                        "revenue": 2.5,
                        "ecpm": 156.25,
                        "source_run_id": 901,
                    },
                ]
            },
            "/reports/site-hourly": {
                "items": [
                    {
                        "account_id": 101,
                        "account_name": "Pick A1",
                        "instance_id": 201,
                        "instance_name": "pick-node-a1",
                        "node_base_url": "https://api.example.com/a1",
                        "node_account_key": "pick-a1",
                        "report_time_utc": "2026-05-14T00:00:00Z",
                        "source_timezone": "UTC",
                        "currency": "USD",
                        "ad_country_code": "US",
                        "ad_country_name": "United States",
                        "ad_slot_id": "slot-1",
                        "ad_slot_name": "Slot 1",
                        "site_name": "pick-a1.example.com",
                        "requests": 10,
                        "responses_served": 9,
                        "impressions": 8,
                        "clicks": 1,
                        "revenue": 1.5,
                        "ecpm": 187.5,
                        "source_run_id": 900,
                    },
                    {
                        "account_id": 102,
                        "account_name": "Pick A2",
                        "instance_id": 202,
                        "instance_name": "pick-node-a2",
                        "node_base_url": "https://api.example.com/a2",
                        "node_account_key": "pick-a2",
                        "report_time_utc": "2026-05-14T00:00:00Z",
                        "source_timezone": "UTC",
                        "currency": "USD",
                        "ad_country_code": "US",
                        "ad_country_name": "United States",
                        "ad_slot_id": "slot-2",
                        "ad_slot_name": "Slot 2",
                        "site_name": "pick-a2.example.com",
                        "requests": 20,
                        "responses_served": 18,
                        "impressions": 16,
                        "clicks": 2,
                        "revenue": 2.5,
                        "ecpm": 156.25,
                        "source_run_id": 901,
                    },
                ]
            },
            "/reports/link-daily": {
                "items": [
                    {
                        "account_id": 101,
                        "account_name": "Pick A1",
                        "instance_id": 201,
                        "instance_name": "pick-node-a1",
                        "node_base_url": "https://api.example.com/a1",
                        "node_account_key": "pick-a1",
                        "report_date": "2026-05-14",
                        "site_name": "pick-a1.example.com",
                        "link_key": "pick-link-a1",
                        "responses_served": 9,
                        "impressions": 8,
                        "clicks": 1,
                        "revenue": 1.5,
                        "ecpm": 187.5,
                        "source_run_id": 900,
                    },
                    {
                        "account_id": 102,
                        "account_name": "Pick A2",
                        "instance_id": 202,
                        "instance_name": "pick-node-a2",
                        "node_base_url": "https://api.example.com/a2",
                        "node_account_key": "pick-a2",
                        "report_date": "2026-05-14",
                        "site_name": "pick-a2.example.com",
                        "link_key": "pick-link-a2",
                        "responses_served": 18,
                        "impressions": 16,
                        "clicks": 2,
                        "revenue": 2.5,
                        "ecpm": 156.25,
                        "source_run_id": 901,
                    },
                ]
            },
            "/reports/account-daily": {
                "items": [{
                    "node_account_key": "pick-a1", "report_date": "2026-05-14",
                    "requests": 99, "responses_served": 90, "impressions": 80,
                    "clicks": 7, "revenue": 12.5, "ecpm": 156.25, "source_run_id": 990,
                    "is_finalized": True,
                }]
            },
            "/reports/site-daily": {
                "items": [{
                    "node_account_key": "pick-a1", "site_name": "pick-a1.example.com",
                    "report_date": "2026-05-14", "requests": 99, "responses_served": 90,
                    "impressions": 80, "clicks": 7, "revenue": 12.5,
                    "ecpm": 156.25, "source_run_id": 990, "is_finalized": True,
                }]
            },
        }
        for suffix, payload in payloads.items():
            if url.endswith(suffix):
                return DummyResponse(payload)
        raise AssertionError(f"unexpected url {url}")

    monkeypatch.setattr(sync_service.httpx, "get", fake_get)
    monkeypatch.setattr(sync_service, "_configured_gray_node_keys", lambda: {"pick-a1"})

    job = sync_service.run_sync(
        db_session,
        actor=seeded_super_user,
        start_date=date(2026, 5, 14),
        end_date=date(2026, 5, 14),
        sync_mode="single_day",
        node_ids=[selected_node.id],
    )

    assert job.status == "success"
    assert db_session.query(ManagedSite).filter(ManagedSite.site_name == "pick-a1.example.com").count() == 1
    assert db_session.query(ManagedSite).filter(ManagedSite.site_name == "pick-a2.example.com").count() == 0
    assert db_session.query(ManagedLink).filter(ManagedLink.link_key == "pick-link-a1").count() == 1
    assert db_session.query(ManagedLink).filter(ManagedLink.link_key == "pick-link-a2").count() == 0
    assert db_session.query(AccountHourlyReport).filter(AccountHourlyReport.account_id == selected_account.id).count() == 1
    assert db_session.query(AccountHourlyReport).filter(AccountHourlyReport.account_id == other_account.id).count() == 0
    assert db_session.query(AccountDailyReport).filter(AccountDailyReport.account_id == selected_account.id).count() == 1
    assert db_session.query(SiteDailyReport).filter(SiteDailyReport.account_id == selected_account.id).count() == 1


def test_selected_node_keys_are_limited_to_gray_release(
    db_session: Session,
    monkeypatch,
) -> None:
    accounts = [
        ManagedAccount(external_account_key="caians", account_name="Gray", status="active"),
        ManagedAccount(external_account_key="outside", account_name="Outside", status="active"),
    ]
    db_session.add_all(accounts)
    db_session.flush()
    nodes = [
        ManagedNode(account_id=accounts[0].id, node_name="Gray", report_base_url="https://gray.example", node_account_key="caians", status="active"),
        ManagedNode(account_id=accounts[1].id, node_name="Outside", report_base_url="https://outside.example", node_account_key="outside", status="active"),
    ]
    db_session.add_all(nodes)
    db_session.commit()
    monkeypatch.setattr(sync_service, "_configured_gray_node_keys", lambda: {"caians"})

    assert sync_service._selected_node_keys(db_session, node_ids=None) == {"caians"}
    assert sync_service._selected_node_keys(db_session, node_ids=[node.id for node in nodes]) == {"caians"}


def test_selected_node_keys_fail_closed_when_gray_release_is_empty(
    db_session: Session,
    monkeypatch,
) -> None:
    account = ManagedAccount(external_account_key="outside", account_name="Outside", status="active")
    db_session.add(account)
    db_session.flush()
    node = ManagedNode(
        account_id=account.id,
        node_name="Outside",
        report_base_url="https://outside.example",
        node_account_key="outside",
        status="active",
    )
    db_session.add(node)
    db_session.commit()
    monkeypatch.setattr(sync_service, "_configured_gray_node_keys", lambda: set())

    assert sync_service._selected_node_keys(db_session, node_ids=None) == set()
    assert sync_service._selected_node_keys(db_session, node_ids=[node.id]) == set()


def test_sync_does_not_call_mid_platform_when_gray_release_is_empty(
    db_session: Session,
    seeded_super_user,
    monkeypatch,
) -> None:
    monkeypatch.setattr(sync_service, "_configured_gray_node_keys", lambda: set())
    monkeypatch.setattr(
        sync_service,
        "_fetch_json",
        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("mid-platform must not be called")),
    )

    job = sync_service.run_sync(
        db_session,
        actor=seeded_super_user,
        start_date=date(2026, 5, 14),
        end_date=date(2026, 5, 14),
        sync_mode="single_day",
    )

    assert job.status == "success"
    assert db_session.query(sync_service.SyncJobItem).count() == 0


def _seed_authoritative_daily_node(db_session: Session) -> tuple[ManagedAccount, ManagedNode]:
    account = ManagedAccount(
        external_account_key="daily-a1",
        account_name="Daily Account",
        status="active",
        default_display_timezone="America/Los_Angeles",
    )
    db_session.add(account)
    db_session.flush()
    node = ManagedNode(
        account_id=account.id,
        node_name="Daily Node",
        report_base_url="https://daily.example",
        node_account_key="daily-a1",
        status="active",
    )
    db_session.add(node)
    db_session.commit()
    return account, node


def test_authoritative_daily_sync_skips_before_account_local_0500(
    db_session: Session,
    seeded_super_user,
    monkeypatch,
) -> None:
    _, node = _seed_authoritative_daily_node(db_session)
    monkeypatch.setattr(sync_service, "_configured_gray_node_keys", lambda: {"daily-a1"})

    result = sync_service.run_authoritative_daily_sync(
        db_session,
        actor=seeded_super_user,
        node_id=node.id,
        report_date=date(2026, 5, 14),
        now=datetime(2026, 5, 15, 11, 59, tzinfo=timezone.utc),
    )

    assert result == {"status": "skipped", "reason": "not_ready", "job_id": None}
    assert db_session.query(SyncJob).count() == 0


def test_authoritative_daily_sync_runs_at_account_local_0500(
    db_session: Session,
    seeded_super_user,
    monkeypatch,
) -> None:
    _, node = _seed_authoritative_daily_node(db_session)
    monkeypatch.setattr(sync_service, "_configured_gray_node_keys", lambda: {"daily-a1"})
    captured: dict[str, object] = {}

    def fake_run_sync(db: Session, **kwargs):
        captured.update(kwargs)
        return type("CompletedJob", (), {"id": 42, "status": "success"})()

    monkeypatch.setattr(sync_service, "run_sync", fake_run_sync)

    result = sync_service.run_authoritative_daily_sync(
        db_session,
        actor=seeded_super_user,
        node_id=node.id,
        report_date=date(2026, 5, 14),
        now=datetime(2026, 5, 15, 12, 0, tzinfo=timezone.utc),
    )

    assert result == {"status": "success", "reason": None, "job_id": 42}
    assert captured["sync_mode"] == f"authoritative_daily:{node.id}"
    assert captured["node_ids"] == [node.id]
    assert captured["report_scope"] == "daily"
    assert captured["sync_resources"] is False


def test_authoritative_daily_sync_refreshes_existing_finalized_daily_and_skips_active_job(
    db_session: Session,
    seeded_super_user,
    monkeypatch,
) -> None:
    account, node = _seed_authoritative_daily_node(db_session)
    monkeypatch.setattr(sync_service, "_configured_gray_node_keys", lambda: {"daily-a1"})
    now = datetime(2026, 5, 15, 12, 0, tzinfo=timezone.utc)
    db_session.add(AccountDailyReport(account_id=account.id, report_date=date(2026, 5, 14), is_finalized=True))
    db_session.commit()

    calls: list[dict[str, object]] = []
    monkeypatch.setattr(
        sync_service,
        "run_sync",
        lambda db, **kwargs: calls.append(kwargs)
        or type("CompletedJob", (), {"id": 44, "status": "success"})(),
    )

    existing = sync_service.run_authoritative_daily_sync(
        db_session,
        actor=seeded_super_user,
        node_id=node.id,
        report_date=date(2026, 5, 14),
        now=now,
    )
    assert existing == {"status": "success", "reason": None, "job_id": 44}
    assert len(calls) == 1

    db_session.query(AccountDailyReport).delete()
    db_session.add(
        SyncJob(
            triggered_by_user_id=seeded_super_user.id,
            sync_type=f"authoritative_daily:{node.id}",
            start_date=date(2026, 5, 14),
            end_date=date(2026, 5, 14),
            status="running",
        )
    )
    db_session.commit()

    active = sync_service.run_authoritative_daily_sync(
        db_session,
        actor=seeded_super_user,
        node_id=node.id,
        report_date=date(2026, 5, 14),
        now=now,
    )
    assert active["reason"] == "active_job"


def test_authoritative_daily_sync_retries_after_failed_job_but_rejects_non_gray_node(
    db_session: Session,
    seeded_super_user,
    monkeypatch,
) -> None:
    _, node = _seed_authoritative_daily_node(db_session)
    now = datetime(2026, 5, 15, 12, 0, tzinfo=timezone.utc)
    monkeypatch.setattr(sync_service, "_configured_gray_node_keys", lambda: set())

    outside = sync_service.run_authoritative_daily_sync(
        db_session,
        actor=seeded_super_user,
        node_id=node.id,
        report_date=date(2026, 5, 14),
        now=now,
    )
    assert outside["reason"] == "not_in_gray_release"

    monkeypatch.setattr(sync_service, "_configured_gray_node_keys", lambda: {"daily-a1"})
    db_session.add(
        SyncJob(
            triggered_by_user_id=seeded_super_user.id,
            sync_type=f"authoritative_daily:{node.id}",
            start_date=date(2026, 5, 14),
            end_date=date(2026, 5, 14),
            status="failed",
        )
    )
    db_session.commit()
    monkeypatch.setattr(
        sync_service,
        "run_sync",
        lambda db, **kwargs: type("CompletedJob", (), {"id": 43, "status": "success"})(),
    )

    retry = sync_service.run_authoritative_daily_sync(
        db_session,
        actor=seeded_super_user,
        node_id=node.id,
        report_date=date(2026, 5, 14),
        now=now,
    )
    assert retry == {"status": "success", "reason": None, "job_id": 43}


def test_authoritative_daily_sync_serializes_same_node_and_date(
    db_session: Session,
    seeded_super_user,
    monkeypatch,
) -> None:
    account, node = _seed_authoritative_daily_node(db_session)
    monkeypatch.setattr(sync_service, "_configured_gray_node_keys", lambda: {"daily-a1"})
    first_started = Event()
    release_first = Event()
    calls_lock = Lock()
    call_count = 0

    def fake_run_sync(db: Session, **kwargs):
        nonlocal call_count
        with calls_lock:
            call_count += 1
            call_number = call_count
        if call_number == 1:
            first_started.set()
            assert release_first.wait(timeout=5)
            db.add(AccountDailyReport(account_id=account.id, report_date=date(2026, 5, 14), is_finalized=True))
            db.commit()
        return type("CompletedJob", (), {"id": 40 + call_number, "status": "success"})()

    monkeypatch.setattr(sync_service, "run_sync", fake_run_sync)

    def invoke() -> dict[str, object | None]:
        session = Session(bind=db_session.bind)
        try:
            return sync_service.run_authoritative_daily_sync(
                session,
                actor=seeded_super_user,
                node_id=node.id,
                report_date=date(2026, 5, 14),
                    now=datetime(2026, 5, 15, 12, 0, tzinfo=timezone.utc),
            )
        finally:
            session.close()

    with ThreadPoolExecutor(max_workers=2) as executor:
        first = executor.submit(invoke)
        assert first_started.wait(timeout=5)
        second = executor.submit(invoke)
        release_first.set()
        results = [first.result(timeout=5), second.result(timeout=5)]

    assert call_count == 2
    assert all(result["reason"] is None for result in results)


def test_super_user_can_call_authoritative_daily_internal_endpoint(
    client: TestClient,
    super_headers: dict[str, str],
    seeded_resources: dict[str, object],
    monkeypatch,
) -> None:
    node = seeded_resources["node"]
    captured: dict[str, object] = {}

    def fake_run(db: Session, **kwargs):
        captured.update(kwargs)
        return {"status": "skipped", "reason": "existing_daily", "job_id": None}

    monkeypatch.setattr(sync_service, "run_authoritative_daily_sync", fake_run)

    response = client.post(
        "/api/v1/sync/authoritative-daily/run",
        headers=super_headers,
        json={"node_id": node.id, "report_date": "2026-05-14"},
    )

    assert response.status_code == 200
    assert response.json() == {"status": "skipped", "reason": "existing_daily", "job_id": None}
    assert captured["node_id"] == node.id
    assert captured["report_date"] == date(2026, 5, 14)


def test_hourly_sync_waits_for_shared_lock_instead_of_skipping() -> None:
    script = (Path(__file__).parents[2] / "deploy/vps/user-system/auto-sync.sh").read_text(encoding="utf-8")

    assert "flock -n 9" not in script
    assert "flock 9" in script


def test_daily_sync_holds_shared_lock_only_around_each_report_request() -> None:
    script = (
        Path(__file__).parents[2] / "deploy/vps/user-system/authoritative-daily-sync.sh"
    ).read_text(encoding="utf-8")

    assert "import fcntl" in script
    assert "fcntl.flock(lock_file, fcntl.LOCK_EX)" in script
    assert "fcntl.flock(lock_file, fcntl.LOCK_UN)" in script
    assert "time(5, 0)" in script


def test_hourly_sync_bootstraps_resources_before_resolving_node_ids() -> None:
    script = (Path(__file__).parents[2] / "deploy/vps/user-system/auto-sync.sh").read_text(encoding="utf-8")

    assert script.index("resource_payload =") < script.index("resources_req =")
    assert '"sync_reports": False' in script
    assert 'raise RuntimeError(f"gray-release nodes not found' not in script
    assert "if not node_ids:" in script
