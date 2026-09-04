from __future__ import annotations

from datetime import date
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.account_hourly_report import AccountHourlyReport
from app.models.link_daily_report import LinkDailyReport
from app.models.site_hourly_report import SiteHourlyReport
from app.models.sync_job import SyncJob
from app.sync import service as sync_service


def test_super_user_can_run_single_day_sync(
    client: TestClient, super_headers: dict[str, str], monkeypatch
) -> None:
    def fake_get(url: str, params: dict[str, str] | None = None, timeout: int = 30):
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
        if url.endswith("/reports/account-daily"):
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
                            "site_count": 1,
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
        if url.endswith("/reports/site-daily"):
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
                            "report_date": "2026-05-14",
                            "hour": 9,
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
                            "report_date": "2026-05-14",
                            "hour": 9,
                            "site_name": "alpha.example.com",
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


def test_super_user_can_get_sync_job_detail(
    client: TestClient, super_headers: dict[str, str], monkeypatch
) -> None:
    def fake_get(url: str, params: dict[str, str] | None = None, timeout: int = 30):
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
            "/reports/account-daily": {
                "items": [
                    {
                        "account_id": 101,
                        "account_name": "Remote Account",
                        "instance_id": 201,
                        "instance_name": "node-a1",
                        "node_base_url": "https://api.example.com",
                        "node_account_key": "a1",
                        "report_date": "2026-05-14",
                        "site_count": 1,
                        "responses_served": 100,
                        "impressions": 80,
                        "clicks": 5,
                        "revenue": 10.5,
                        "ecpm": 131.25,
                        "source_run_id": 501,
                    }
                ]
            },
            "/reports/site-daily": {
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
            "/reports/account-hourly": {
                "items": [
                    {
                        "account_id": 101,
                        "account_name": "Remote Account",
                        "instance_id": 201,
                        "instance_name": "node-a1",
                        "node_base_url": "https://api.example.com",
                        "node_account_key": "a1",
                        "report_date": "2026-05-14",
                        "hour": 9,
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
                        "report_date": "2026-05-14",
                        "hour": 9,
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
    assert len(payload["items"]) == 9
    assert payload["items"][0]["resource_type"] == "accounts"


def test_sync_upserts_link_daily_rows(db_session: Session, seeded_super_user, monkeypatch) -> None:
    def fake_get(url: str, params: dict[str, str] | None = None, timeout: int = 30):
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
            "/reports/account-daily": {
                "items": [
                    {
                        "account_id": 101,
                        "account_name": "Remote Account",
                        "instance_id": 201,
                        "instance_name": "node-a1",
                        "node_base_url": "https://api.example.com",
                        "node_account_key": "a1",
                        "report_date": "2026-05-14",
                        "site_count": 1,
                        "responses_served": 150,
                        "impressions": 120,
                        "clicks": 7,
                        "revenue": 15.0,
                        "ecpm": 125.0,
                        "source_run_id": 600,
                    }
                ]
            },
            "/reports/site-daily": {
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
            "/reports/account-hourly": {
                "items": [
                    {
                        "account_id": 101,
                        "account_name": "Remote Account",
                        "instance_id": 201,
                        "instance_name": "node-a1",
                        "node_base_url": "https://api.example.com",
                        "node_account_key": "a1",
                        "report_date": "2026-05-14",
                        "hour": 9,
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
                        "hour": 10,
                        "responses_served": 50,
                        "impressions": 40,
                        "clicks": 2,
                        "revenue": 4.5,
                        "ecpm": 112.5,
                        "source_run_id": 600,
                    },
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
                        "report_date": "2026-05-14",
                        "hour": 9,
                        "site_name": "alpha.example.com",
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
                        "hour": 10,
                        "site_name": "alpha.example.com",
                        "responses_served": 50,
                        "impressions": 40,
                        "clicks": 2,
                        "revenue": 4.5,
                        "ecpm": 112.5,
                        "source_run_id": 600,
                    },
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
    assert db_session.query(LinkDailyReport).count() == 2
    assert db_session.query(AccountHourlyReport).count() == 2
    assert db_session.query(SiteHourlyReport).count() == 2
    revenue_values = sorted(row.revenue for row in db_session.query(LinkDailyReport).all())
    assert revenue_values == [Decimal("4.500000"), Decimal("10.500000")]


def test_sync_backfills_missing_site_and_link_from_report_rows(
    db_session: Session,
    seeded_super_user,
    monkeypatch,
) -> None:
    def fake_get(url: str, params: dict[str, str] | None = None, timeout: int = 30):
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
            "/reports/account-daily": {
                "items": [
                    {
                        "account_id": 101,
                        "account_name": "Remote Account",
                        "instance_id": 201,
                        "instance_name": "stones-node-1",
                        "node_base_url": "https://api.example.com",
                        "node_account_key": "stones-a1",
                        "report_date": "2026-04-01",
                        "site_count": 1,
                        "responses_served": 10,
                        "impressions": 8,
                        "clicks": 1,
                        "revenue": 1.5,
                        "ecpm": 187.5,
                        "source_run_id": 700,
                    }
                ]
            },
            "/reports/site-daily": {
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
            "/reports/account-hourly": {
                "items": [
                    {
                        "account_id": 101,
                        "account_name": "Remote Account",
                        "instance_id": 201,
                        "instance_name": "stones-node-1",
                        "node_base_url": "https://api.example.com",
                        "node_account_key": "stones-a1",
                        "report_date": "2026-04-01",
                        "hour": 9,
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
                        "report_date": "2026-04-01",
                        "hour": 9,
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
    assert db_session.query(AccountHourlyReport).count() == 1
    assert db_session.query(SiteHourlyReport).count() == 1
