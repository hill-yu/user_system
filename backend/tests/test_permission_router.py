from __future__ import annotations

from fastapi.testclient import TestClient


def test_super_user_can_update_link_permissions(
    client: TestClient,
    super_headers: dict[str, str],
    seeded_viewer_user,
    seeded_resources: dict[str, object],
    seeded_admin_scope,
) -> None:
    response = client.put(
        f"/api/v1/users/{seeded_viewer_user.id}/permissions",
        headers=super_headers,
        json={
            "link_permissions": [
                {
                    "link_id": seeded_resources["link_a"].id,
                    "can_view": True,
                    "settlement_ratio": "0.8500",
                    "revenue_share_ratio": "0.6000",
                }
            ]
        },
    )

    assert response.status_code == 200
    assert response.json()["link_permissions"][0]["settlement_ratio"] == "0.8500"


def test_super_user_can_update_site_permissions_with_ratios(
    client: TestClient,
    super_headers: dict[str, str],
    seeded_viewer_user,
    seeded_resources: dict[str, object],
    seeded_admin_site_permission,
) -> None:
    response = client.put(
        f"/api/v1/users/{seeded_viewer_user.id}/permissions",
        headers=super_headers,
        json={
            "site_permissions": [
                {
                    "site_id": seeded_resources["site"].id,
                    "can_view": True,
                    "settlement_ratio": "0.8500",
                    "revenue_share_ratio": "0.6000",
                }
            ]
        },
    )

    assert response.status_code == 200
    assert response.json()["site_permissions"] == [seeded_resources["site"].id]
    assert response.json()["site_permission_rows"][0]["site_id"] == seeded_resources["site"].id
    assert response.json()["site_permission_rows"][0]["settlement_ratio"] == "0.8500"
    assert response.json()["site_permission_rows"][0]["revenue_share_ratio"] == "0.6000"


def test_super_user_can_update_app_package_permissions(
    client: TestClient,
    super_headers: dict[str, str],
    seeded_viewer_user,
    seeded_admin_app_package_permission,
    seeded_app_packages: dict[str, object],
) -> None:
    response = client.put(
        f"/api/v1/users/{seeded_viewer_user.id}/permissions",
        headers=super_headers,
        json={
            "app_package_permissions": [
                {
                    "app_package_id": seeded_app_packages["package_a"].id,
                }
            ]
        },
    )

    assert response.status_code == 200
    assert response.json()["app_package_permissions"] == [seeded_app_packages["package_a"].id]


def test_admin_cannot_assign_link_outside_scope(
    client: TestClient,
    admin_headers: dict[str, str],
    seeded_viewer_user,
    seeded_resources: dict[str, object],
    seeded_admin_scope,
) -> None:
    response = client.put(
        f"/api/v1/users/{seeded_viewer_user.id}/permissions",
        headers=admin_headers,
        json={
            "link_permissions": [
                {
                    "link_id": seeded_resources["link_b"].id,
                    "can_view": True,
                    "settlement_ratio": "1.0000",
                    "revenue_share_ratio": "1.0000",
                }
            ]
        },
    )

    assert response.status_code == 403


def test_admin_cannot_assign_app_package_outside_scope(
    client: TestClient,
    admin_headers: dict[str, str],
    seeded_viewer_user,
    seeded_app_packages: dict[str, object],
) -> None:
    response = client.put(
        f"/api/v1/users/{seeded_viewer_user.id}/permissions",
        headers=admin_headers,
        json={
            "app_package_permissions": [
                {"app_package_id": seeded_app_packages["package_a"].id},
            ]
        },
    )

    assert response.status_code == 403


def test_invalid_ratios_are_rejected(
    client: TestClient,
    super_headers: dict[str, str],
    seeded_viewer_user,
    seeded_resources: dict[str, object],
) -> None:
    response = client.put(
        f"/api/v1/users/{seeded_viewer_user.id}/permissions",
        headers=super_headers,
        json={
            "link_permissions": [
                {
                    "link_id": seeded_resources["link_a"].id,
                    "can_view": True,
                    "settlement_ratio": "0.0000",
                    "revenue_share_ratio": "-1.0000",
                }
            ]
        },
    )

    assert response.status_code == 422


def test_admin_cannot_assign_ratio_above_own_scope(
    client: TestClient,
    admin_headers: dict[str, str],
    seeded_viewer_user,
    seeded_resources: dict[str, object],
    seeded_admin_scope,
    db_session,
) -> None:
    seeded_admin_scope.settlement_ratio = "0.8000"
    seeded_admin_scope.revenue_share_ratio = "0.5000"
    db_session.add(seeded_admin_scope)
    db_session.commit()

    response = client.put(
        f"/api/v1/users/{seeded_viewer_user.id}/permissions",
        headers=admin_headers,
        json={
            "link_permissions": [
                {
                    "link_id": seeded_resources["link_a"].id,
                    "can_view": True,
                    "settlement_ratio": "0.9000",
                    "revenue_share_ratio": "0.6000",
                }
            ]
        },
    )

    assert response.status_code == 403


def test_super_user_can_patch_single_link_permission(
    client: TestClient,
    super_headers: dict[str, str],
    seeded_viewer_user,
    seeded_resources: dict[str, object],
    seeded_admin_scope,
) -> None:
    response = client.patch(
        f"/api/v1/users/{seeded_viewer_user.id}/link-permissions/{seeded_resources['link_a'].id}",
        headers=super_headers,
        json={
            "can_view": True,
            "settlement_ratio": "0.9200",
            "revenue_share_ratio": "0.5500",
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["link_permissions"][0]["link_id"] == seeded_resources["link_a"].id
    assert payload["link_permissions"][0]["settlement_ratio"] == "0.9200"
    assert payload["link_permissions"][0]["revenue_share_ratio"] == "0.5500"


def test_super_user_can_patch_single_site_permission(
    client: TestClient,
    super_headers: dict[str, str],
    seeded_viewer_user,
    seeded_resources: dict[str, object],
    seeded_admin_site_permission,
) -> None:
    response = client.patch(
        f"/api/v1/users/{seeded_viewer_user.id}/site-permissions/{seeded_resources['site'].id}",
        headers=super_headers,
        json={
            "can_view": True,
            "settlement_ratio": "0.9200",
            "revenue_share_ratio": "0.5500",
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["site_permissions"] == [seeded_resources["site"].id]
    assert payload["site_permission_rows"][0]["site_id"] == seeded_resources["site"].id
    assert payload["site_permission_rows"][0]["settlement_ratio"] == "0.9200"
    assert payload["site_permission_rows"][0]["revenue_share_ratio"] == "0.5500"


def test_admin_cannot_patch_link_outside_scope(
    client: TestClient,
    admin_headers: dict[str, str],
    seeded_viewer_user,
    seeded_resources: dict[str, object],
    seeded_admin_scope,
) -> None:
    response = client.patch(
        f"/api/v1/users/{seeded_viewer_user.id}/link-permissions/{seeded_resources['link_b'].id}",
        headers=admin_headers,
        json={
            "can_view": True,
            "settlement_ratio": "1.0000",
            "revenue_share_ratio": "1.0000",
        },
    )

    assert response.status_code == 403


def test_admin_cannot_assign_account_permission_outside_effective_scope(
    client: TestClient,
    admin_headers: dict[str, str],
    seeded_viewer_user,
    seeded_admin_scope,
    seeded_secondary_resources: dict[str, object],
) -> None:
    response = client.put(
        f"/api/v1/users/{seeded_viewer_user.id}/permissions",
        headers=admin_headers,
        json={
            "account_permissions": [
                {"account_id": seeded_secondary_resources["account"].id},
            ]
        },
    )

    assert response.status_code == 403


def test_admin_cannot_assign_node_permission_outside_effective_scope(
    client: TestClient,
    admin_headers: dict[str, str],
    seeded_viewer_user,
    seeded_admin_scope,
    seeded_secondary_resources: dict[str, object],
) -> None:
    response = client.put(
        f"/api/v1/users/{seeded_viewer_user.id}/permissions",
        headers=admin_headers,
        json={
            "node_permissions": [
                {"node_id": seeded_secondary_resources["node"].id},
            ]
        },
    )

    assert response.status_code == 403


def test_admin_cannot_assign_site_permission_outside_effective_scope(
    client: TestClient,
    admin_headers: dict[str, str],
    seeded_viewer_user,
    seeded_admin_scope,
    seeded_secondary_resources: dict[str, object],
) -> None:
    response = client.put(
        f"/api/v1/users/{seeded_viewer_user.id}/permissions",
        headers=admin_headers,
        json={
            "site_permissions": [
                {"site_id": seeded_secondary_resources["site"].id},
            ]
        },
    )

    assert response.status_code == 403


def test_super_user_cannot_assign_link_outside_selected_scope(
    client: TestClient,
    super_headers: dict[str, str],
    seeded_admin_user,
    seeded_resources: dict[str, object],
    seeded_secondary_resources: dict[str, object],
) -> None:
    response = client.put(
        f"/api/v1/users/{seeded_admin_user.id}/permissions",
        headers=super_headers,
        json={
            "account_permissions": [
                {"account_id": seeded_resources["account"].id},
            ],
            "node_permissions": [
                {"node_id": seeded_resources["node"].id},
            ],
            "site_permissions": [
                {"site_id": seeded_resources["site"].id},
            ],
            "link_permissions": [
                {
                    "link_id": seeded_secondary_resources["link"].id,
                    "can_view": True,
                    "settlement_ratio": "1.0000",
                    "revenue_share_ratio": "1.0000",
                }
            ],
        },
    )

    assert response.status_code == 403
    assert response.json()["detail"] == "link outside selected scope"


def test_super_user_can_assign_account_permission_without_parent_link_scope(
    client: TestClient,
    super_headers: dict[str, str],
    seeded_admin_user,
    seeded_linkless_resources: dict[str, object],
) -> None:
    response = client.put(
        f"/api/v1/users/{seeded_admin_user.id}/permissions",
        headers=super_headers,
        json={
            "account_permissions": [
                {"account_id": seeded_linkless_resources["account"].id},
            ]
        },
    )

    assert response.status_code == 200
    assert response.json()["account_permissions"] == [seeded_linkless_resources["account"].id]


def test_super_user_can_assign_node_permission_without_parent_link_scope(
    client: TestClient,
    super_headers: dict[str, str],
    seeded_admin_user,
    seeded_linkless_resources: dict[str, object],
) -> None:
    response = client.put(
        f"/api/v1/users/{seeded_admin_user.id}/permissions",
        headers=super_headers,
        json={
            "node_permissions": [
                {"node_id": seeded_linkless_resources["node"].id},
            ]
        },
    )

    assert response.status_code == 200
    assert response.json()["node_permissions"] == [seeded_linkless_resources["node"].id]


def test_super_user_can_assign_site_permission_without_parent_link_scope(
    client: TestClient,
    super_headers: dict[str, str],
    seeded_admin_user,
    seeded_linkless_resources: dict[str, object],
) -> None:
    response = client.put(
        f"/api/v1/users/{seeded_admin_user.id}/permissions",
        headers=super_headers,
        json={
            "site_permissions": [
                {"site_id": seeded_linkless_resources["site"].id},
            ]
        },
    )

    assert response.status_code == 200
    assert response.json()["site_permissions"] == [seeded_linkless_resources["site"].id]


def test_admin_can_assign_account_permission_from_direct_scope_without_link_permissions(
    client: TestClient,
    admin_headers: dict[str, str],
    seeded_viewer_user,
    seeded_admin_user,
    seeded_linkless_resources: dict[str, object],
    db_session,
) -> None:
    from app.models.user_account_permission import UserAccountPermission

    db_session.add(
        UserAccountPermission(
            user_id=seeded_admin_user.id,
            account_id=seeded_linkless_resources["account"].id,
        )
    )
    db_session.commit()

    response = client.put(
        f"/api/v1/users/{seeded_viewer_user.id}/permissions",
        headers=admin_headers,
        json={
            "account_permissions": [
                {"account_id": seeded_linkless_resources["account"].id},
            ]
        },
    )

    assert response.status_code == 200
    assert response.json()["account_permissions"] == [seeded_linkless_resources["account"].id]


def test_admin_can_assign_node_permission_from_direct_scope_without_link_permissions(
    client: TestClient,
    admin_headers: dict[str, str],
    seeded_viewer_user,
    seeded_admin_user,
    seeded_linkless_resources: dict[str, object],
    db_session,
) -> None:
    from app.models.user_node_permission import UserNodePermission

    db_session.add(
        UserNodePermission(
            user_id=seeded_admin_user.id,
            node_id=seeded_linkless_resources["node"].id,
        )
    )
    db_session.commit()

    response = client.put(
        f"/api/v1/users/{seeded_viewer_user.id}/permissions",
        headers=admin_headers,
        json={
            "node_permissions": [
                {"node_id": seeded_linkless_resources["node"].id},
            ]
        },
    )

    assert response.status_code == 200
    assert response.json()["node_permissions"] == [seeded_linkless_resources["node"].id]


def test_admin_can_assign_site_permission_from_direct_scope_without_link_permissions(
    client: TestClient,
    admin_headers: dict[str, str],
    seeded_viewer_user,
    seeded_admin_user,
    seeded_linkless_resources: dict[str, object],
    db_session,
) -> None:
    from app.models.user_site_permission import UserSitePermission

    db_session.add(
        UserSitePermission(
            user_id=seeded_admin_user.id,
            site_id=seeded_linkless_resources["site"].id,
        )
    )
    db_session.commit()

    response = client.put(
        f"/api/v1/users/{seeded_viewer_user.id}/permissions",
        headers=admin_headers,
        json={
            "site_permissions": [
                {"site_id": seeded_linkless_resources["site"].id},
            ]
        },
    )

    assert response.status_code == 200
    assert response.json()["site_permissions"] == [seeded_linkless_resources["site"].id]


def test_admin_account_scope_allows_assigning_child_node_in_same_account(
    client: TestClient,
    admin_headers: dict[str, str],
    seeded_viewer_user,
    seeded_admin_user,
    seeded_resources: dict[str, object],
    db_session,
) -> None:
    from app.models.user_account_permission import UserAccountPermission

    db_session.add(
        UserAccountPermission(
            user_id=seeded_admin_user.id,
            account_id=seeded_resources["account"].id,
        )
    )
    db_session.commit()

    response = client.put(
        f"/api/v1/users/{seeded_viewer_user.id}/permissions",
        headers=admin_headers,
        json={
            "node_permissions": [
                {"node_id": seeded_resources["node"].id},
            ]
        },
    )

    assert response.status_code == 200
    assert response.json()["node_permissions"] == [seeded_resources["node"].id]


def test_admin_node_scope_allows_assigning_child_site_in_same_node(
    client: TestClient,
    admin_headers: dict[str, str],
    seeded_viewer_user,
    seeded_admin_user,
    seeded_resources: dict[str, object],
    db_session,
) -> None:
    from app.models.user_node_permission import UserNodePermission

    db_session.add(
        UserNodePermission(
            user_id=seeded_admin_user.id,
            node_id=seeded_resources["node"].id,
        )
    )
    db_session.commit()

    response = client.put(
        f"/api/v1/users/{seeded_viewer_user.id}/permissions",
        headers=admin_headers,
        json={
            "site_permissions": [
                {"site_id": seeded_resources["site"].id},
            ]
        },
    )

    assert response.status_code == 200
    assert response.json()["site_permissions"] == [seeded_resources["site"].id]
