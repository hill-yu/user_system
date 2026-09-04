from __future__ import annotations

from fastapi.testclient import TestClient


def test_super_user_can_login(client: TestClient, seeded_super_user) -> None:
    response = client.post("/api/v1/auth/login", json={"username": "root", "password": "secret"})

    assert response.status_code == 200
    payload = response.json()
    assert payload["role"] == "super_user"
    assert payload["username"] == "root"
    assert payload["access_token"]


def test_me_returns_current_user(client: TestClient, super_headers: dict[str, str]) -> None:
    response = client.get("/api/v1/auth/me", headers=super_headers)

    assert response.status_code == 200
    assert response.json()["username"] == "root"
    assert response.json()["role"] == "super_user"


def test_logout_invalidates_current_session(client: TestClient, super_headers: dict[str, str]) -> None:
    response = client.post("/api/v1/auth/logout", headers=super_headers)

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}

    me_response = client.get("/api/v1/auth/me", headers=super_headers)
    assert me_response.status_code == 401


def test_change_password_replaces_login_password(client: TestClient, super_headers: dict[str, str]) -> None:
    response = client.post(
        "/api/v1/auth/change-password",
        headers=super_headers,
        json={"current_password": "secret", "new_password": "secret-2"},
    )

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}

    old_login = client.post("/api/v1/auth/login", json={"username": "root", "password": "secret"})
    assert old_login.status_code == 401

    new_login = client.post("/api/v1/auth/login", json={"username": "root", "password": "secret-2"})
    assert new_login.status_code == 200


def test_request_password_reset_always_returns_ok(client: TestClient, seeded_super_user) -> None:
    existing = client.post("/api/v1/auth/request-password-reset", json={"username": "root"})
    missing = client.post("/api/v1/auth/request-password-reset", json={"username": "missing"})

    assert existing.status_code == 200
    assert existing.json() == {"status": "ok"}
    assert missing.status_code == 200
    assert missing.json() == {"status": "ok"}
