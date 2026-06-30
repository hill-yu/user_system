from __future__ import annotations

from fastapi.testclient import TestClient


def test_super_user_can_list_resources(
    client: TestClient,
    super_headers: dict[str, str],
    seeded_resources: dict[str, object],
    seeded_app_packages: dict[str, object],
) -> None:
    response = client.get("/api/v1/resources", headers=super_headers)

    assert response.status_code == 200
    payload = response.json()
    assert payload["accounts"][0]["id"] == seeded_resources["account"].id
    assert payload["accounts"][0]["currency"] == "USD"
    assert payload["accounts"][0]["display_currency"] == "USD"
    assert payload["accounts"][0]["default_display_timezone"] == "UTC"
    assert payload["nodes"][0]["id"] == seeded_resources["node"].id
    assert payload["sites"][0]["id"] == seeded_resources["site"].id
    assert payload["sites"][0]["current_app_package_id"] == seeded_app_packages["package_a"].id
    assert payload["sites"][0]["current_app_package_name"] == seeded_app_packages["package_a"].package_name
    assert payload["links"][0]["id"] == seeded_resources["link_a"].id
    assert payload["app_packages"][0]["id"] == seeded_app_packages["package_a"].id


def test_admin_can_list_resources(
    client: TestClient,
    admin_headers: dict[str, str],
    seeded_resources: dict[str, object],
    seeded_admin_site_permission,
    seeded_app_packages: dict[str, object],
) -> None:
    response = client.get("/api/v1/resources", headers=admin_headers)

    assert response.status_code == 200
    payload = response.json()
    assert len(payload["accounts"]) == 1
    assert len(payload["links"]) == 2
    assert payload["app_packages"] == []


def test_viewer_can_list_only_scoped_resources(
    client: TestClient,
    viewer_headers: dict[str, str],
    seeded_resources: dict[str, object],
    seeded_viewer_site_permission,
    seeded_viewer_app_package_permission,
    seeded_app_packages: dict[str, object],
) -> None:
    response = client.get("/api/v1/resources", headers=viewer_headers)

    assert response.status_code == 200
    payload = response.json()
    assert [account["id"] for account in payload["accounts"]] == [seeded_resources["account"].id]
    assert [node["id"] for node in payload["nodes"]] == [seeded_resources["node"].id]
    assert [site["id"] for site in payload["sites"]] == [seeded_resources["site"].id]
    assert payload["links"] == []
    assert [item["id"] for item in payload["app_packages"]] == [seeded_app_packages["package_a"].id]


def test_super_user_can_patch_account_currency(
    client: TestClient,
    super_headers: dict[str, str],
    seeded_resources: dict[str, object],
) -> None:
    response = client.patch(
        f"/api/v1/resources/accounts/{seeded_resources['account'].id}/currency",
        headers=super_headers,
        json={"currency": "CNY", "display_currency": "HKD"},
    )

    assert response.status_code == 200
    assert response.json()["currency"] == "CNY"
    assert response.json()["display_currency"] == "HKD"
