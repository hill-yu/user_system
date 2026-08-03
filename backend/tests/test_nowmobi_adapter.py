from __future__ import annotations

import httpx
import pytest
from sqlalchemy.orm import Session

from app.imports.nowmobi import NowmobiClient, adapt_nowmobi_rows
from app.imports.nowmobi import preview_nowmobi_day, preview_nowmobi_range
from app.config import Settings


def test_adapt_nowmobi_rows_uses_shanghai_business_day_and_domain_key() -> None:
    rows = adapt_nowmobi_rows(
        [
            {
                "dt": "2026-08-02 13:00:00",
                "domain": "publisher.example",
                "link": "https://publisher.example/a",
                "req": 100,
                "req_ref": 90,
                "imp": 80,
                "click": 7,
                "income": "12.34",
            }
        ],
        source_currency="USD",
    )

    assert rows == [
        {
            "external_site_key": "publisher.example",
            "report_date": "2026-08-02",
            "requests": 100,
            "responses_served": 90,
            "impressions": 80,
            "clicks": 7,
            "revenue": "12.34",
            "source_currency": "USD",
            "source_timezone": "Asia/Shanghai",
        }
    ]


def test_adapt_nowmobi_rows_merges_duplicate_domain_and_date() -> None:
    rows = adapt_nowmobi_rows(
        [
            {"dt": "2026-08-02", "domain": "same.example", "req": 2, "req_ref": 1, "imp": 1, "click": 0, "income": "1"},
            {"dt": "2026-08-02", "domain": "same.example", "req": 3, "req_ref": 2, "imp": 4, "click": 1, "income": "2"},
        ],
        source_currency="USD",
    )

    assert rows[0]["requests"] == 5
    assert rows[0]["revenue"] == "3"
    assert len(rows) == 1


def test_nowmobi_client_collects_all_pages_without_exposing_api_key() -> None:
    calls: list[dict[str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(dict(request.url.params))
        page = request.url.params["page"]
        payload = {"list": [{"dt": "2026-08-02", "domain": f"site-{page}"}]}
        if page == "2":
            payload = {"list": []}
        return httpx.Response(200, json=payload)

    client = NowmobiClient(
        base_url="https://nowmobi.test",
        api_key="secret-key",
        uid="42",
        transport=httpx.MockTransport(handler),
    )

    rows = client.fetch_day("2026-08-02")

    assert [row["domain"] for row in rows] == ["site-1"]
    assert calls == [
        {"apikey": "secret-key", "uid": "42", "date": "2026-08-02", "page": "1", "limit": "500", "groupby": "domain"},
        {"apikey": "secret-key", "uid": "42", "date": "2026-08-02", "page": "2", "limit": "500", "groupby": "domain"},
    ]


def test_nowmobi_client_http_failure_does_not_include_api_key() -> None:
    client = NowmobiClient(
        base_url="https://nowmobi.test", api_key="secret-key", uid="42",
        transport=httpx.MockTransport(lambda request: httpx.Response(401, text="bad credential")),
    )

    with pytest.raises(RuntimeError, match="Nowmobi request failed") as exc_info:
        client.fetch_day("2026-08-02")

    assert "secret-key" not in str(exc_info.value)


def test_preview_nowmobi_day_reuses_import_staging_for_unmapped_domain(
    db_session: Session,
) -> None:
    client = NowmobiClient(
        base_url="https://nowmobi.test",
        api_key="secret-key",
        uid="42",
        transport=httpx.MockTransport(
            lambda request: httpx.Response(
                200,
                json={"list": []} if request.url.params["page"] == "2" else {"list": [{
                    "dt": "2026-08-02", "domain": "unmapped.example", "req": 1,
                    "req_ref": 1, "imp": 1, "click": 0, "income": "1",
                }]},
            )
        ),
    )

    batch, rows = preview_nowmobi_day(
        db_session, actor_user_id=None, client=client, report_date="2026-08-02", source_currency="USD"
    )

    assert batch.source_type == "external_api"
    assert batch.source_key == "nowmobi:42"
    assert rows[0].mapping_status == "unmatched"


def test_preview_nowmobi_day_is_idempotent_for_same_content(db_session: Session) -> None:
    transport = httpx.MockTransport(
        lambda request: httpx.Response(200, json={"list": []} if request.url.params["page"] == "2" else {"list": [{
            "dt": "2026-08-02", "domain": "same.example", "req": 1, "req_ref": 1,
            "imp": 1, "click": 0, "income": "1",
        }]})
    )
    client = NowmobiClient(base_url="https://nowmobi.test", api_key="secret-key", uid="42", transport=transport)

    first, _ = preview_nowmobi_day(db_session, actor_user_id=None, client=client, report_date="2026-08-02", source_currency="USD")
    second, _ = preview_nowmobi_day(db_session, actor_user_id=None, client=client, report_date="2026-08-02", source_currency="USD")

    assert second.id == first.id


def test_preview_nowmobi_range_creates_one_batch_per_business_date(db_session: Session) -> None:
    client = NowmobiClient(
        base_url="https://nowmobi.test", api_key="secret-key", uid="42",
        transport=httpx.MockTransport(
            lambda request: httpx.Response(
                200,
                json={"list": []} if request.url.params["page"] == "2" else {"list": [{
                    "dt": request.url.params["date"], "domain": request.url.params["date"],
                    "req": 0, "req_ref": 0, "imp": 0, "click": 0, "income": "0",
                }]},
            )
        ),
    )

    results = preview_nowmobi_range(
        db_session, actor_user_id=None, client=client,
        start_date="2026-08-01", end_date="2026-08-02", source_currency="USD",
    )

    assert [batch.source_key for batch, _ in results] == ["nowmobi:42", "nowmobi:42"]


def test_nowmobi_configuration_keeps_api_key_secret() -> None:
    settings = Settings(nowmobi_api_key="secret-key", nowmobi_uid="42")

    assert settings.nowmobi_api_key.get_secret_value() == "secret-key"
    assert str(settings.nowmobi_api_key) == "**********"
    assert settings.nowmobi_uid == "42"
