from __future__ import annotations

from fastapi.testclient import TestClient


def test_super_user_can_list_audit_logs(
    client: TestClient, super_headers: dict[str, str], seeded_super_user, seeded_admin_user
) -> None:
    create_response = client.post(
        "/api/v1/users",
        headers=super_headers,
        json={
            "username": "viewer-audit",
            "role": "viewer",
            "password": "secret",
            "parent_user_id": seeded_admin_user.id,
        },
    )
    assert create_response.status_code == 201

    response = client.get("/api/v1/audit-logs", headers=super_headers)

    assert response.status_code == 200
    assert response.json()["items"][0]["action_type"] == "user.create"
