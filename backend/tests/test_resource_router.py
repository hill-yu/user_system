from __future__ import annotations

from fastapi.testclient import TestClient


def test_super_user_can_list_resources(
    client: TestClient,
    super_headers: dict[str, str],
    seeded_resources: dict[str, object],
) -> None:
    response = client.get("/api/v1/resources", headers=super_headers)

    assert response.status_code == 200
    payload = response.json()
    assert payload["accounts"][0]["id"] == seeded_resources["account"].id
    assert payload["accounts"][0]["currency"] == "USD"
    assert payload["accounts"][0]["timezone"] == "America/Los_Angeles"
    assert payload["nodes"][0]["id"] == seeded_resources["node"].id
    assert payload["sites"][0]["id"] == seeded_resources["site"].id
    assert payload["links"][0]["id"] == seeded_resources["link_a"].id


def test_admin_can_list_resources(
    client: TestClient,
    admin_headers: dict[str, str],
    seeded_resources: dict[str, object],
    seeded_admin_site_permission,
) -> None:
    response = client.get("/api/v1/resources", headers=admin_headers)

    assert response.status_code == 200
    payload = response.json()
    assert len(payload["accounts"]) == 1
    assert len(payload["links"]) == 2


def test_viewer_can_list_only_scoped_resources(
    client: TestClient,
    viewer_headers: dict[str, str],
    seeded_resources: dict[str, object],
    seeded_viewer_site_permission,
) -> None:
    response = client.get("/api/v1/resources", headers=viewer_headers)

    assert response.status_code == 200
    payload = response.json()
    assert [account["id"] for account in payload["accounts"]] == [seeded_resources["account"].id]
    assert [node["id"] for node in payload["nodes"]] == [seeded_resources["node"].id]
    assert [site["id"] for site in payload["sites"]] == [seeded_resources["site"].id]
    assert payload["links"] == []


def test_super_user_can_patch_account_currency(
    client: TestClient,
    super_headers: dict[str, str],
    seeded_resources: dict[str, object],
) -> None:
    response = client.patch(
        f"/api/v1/resources/accounts/{seeded_resources['account'].id}/currency",
        headers=super_headers,
        json={"currency": "CNY"},
    )

    assert response.status_code == 200
    assert response.json()["currency"] == "CNY"


def test_super_user_can_patch_account_timezone(
    client: TestClient,
    super_headers: dict[str, str],
    seeded_resources: dict[str, object],
) -> None:
    response = client.patch(
        f"/api/v1/resources/accounts/{seeded_resources['account'].id}/timezone",
        headers=super_headers,
        json={"timezone": "Asia/Hong_Kong"},
    )

    assert response.status_code == 200
    assert response.json()["timezone"] == "Asia/Hong_Kong"
