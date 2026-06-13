from __future__ import annotations

from fastapi.testclient import TestClient


def test_super_user_can_create_admin(client: TestClient, super_headers: dict[str, str], seeded_super_user) -> None:
    response = client.post(
        "/api/v1/users",
        headers=super_headers,
        json={
            "username": "admin2",
            "role": "admin",
            "password": "secret",
            "parent_user_id": seeded_super_user.id,
        },
    )

    assert response.status_code == 201
    assert response.json()["role"] == "admin"
    assert response.json()["username"] == "admin2"


def test_admin_can_create_viewer_for_itself(
    client: TestClient, admin_headers: dict[str, str], seeded_admin_user
) -> None:
    response = client.post(
        "/api/v1/users",
        headers=admin_headers,
        json={
            "username": "viewer2",
            "role": "viewer",
            "password": "secret",
            "parent_user_id": seeded_admin_user.id,
        },
    )

    assert response.status_code == 201
    assert response.json()["role"] == "viewer"
    assert response.json()["parent_user_id"] == seeded_admin_user.id


def test_admin_cannot_create_admin(client: TestClient, admin_headers: dict[str, str], seeded_admin_user) -> None:
    response = client.post(
        "/api/v1/users",
        headers=admin_headers,
        json={
            "username": "bad-admin",
            "role": "admin",
            "password": "secret",
            "parent_user_id": seeded_admin_user.id,
        },
    )

    assert response.status_code == 403


def test_super_user_can_update_user_profile(
    client: TestClient, super_headers: dict[str, str], seeded_admin_user
) -> None:
    response = client.put(
        f"/api/v1/users/{seeded_admin_user.id}",
        headers=super_headers,
        json={"username": "admin-renamed", "parent_user_id": None},
    )

    assert response.status_code == 200
    assert response.json()["username"] == "admin-renamed"
    assert response.json()["parent_user_id"] is None


def test_super_user_can_change_user_status(
    client: TestClient, super_headers: dict[str, str], seeded_viewer_user
) -> None:
    response = client.patch(
        f"/api/v1/users/{seeded_viewer_user.id}/status",
        headers=super_headers,
        json={"status": "disabled"},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "disabled"


def test_super_user_can_change_user_role(
    client: TestClient, super_headers: dict[str, str], seeded_viewer_user
) -> None:
    response = client.patch(
        f"/api/v1/users/{seeded_viewer_user.id}/role",
        headers=super_headers,
        json={"role": "admin"},
    )

    assert response.status_code == 200
    assert response.json()["role"] == "admin"


def test_admin_cannot_change_user_role(
    client: TestClient, admin_headers: dict[str, str], seeded_viewer_user
) -> None:
    response = client.patch(
        f"/api/v1/users/{seeded_viewer_user.id}/role",
        headers=admin_headers,
        json={"role": "admin"},
    )

    assert response.status_code == 403


def test_super_user_can_reset_password(
    client: TestClient, super_headers: dict[str, str], seeded_admin_user
) -> None:
    response = client.post(
        f"/api/v1/users/{seeded_admin_user.id}/reset-password",
        headers=super_headers,
        json={"new_password": "reset-secret"},
    )

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}

    login = client.post("/api/v1/auth/login", json={"username": "admin1", "password": "reset-secret"})
    assert login.status_code == 200
