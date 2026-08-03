from __future__ import annotations

from app.models.sync_job import SyncJob


def _payload(site_id: int) -> dict[str, object]:
    return {
        "source_type": "manual",
        "source_key": "manual-upload",
        "mappings": {"source-site": site_id},
        "rows": [{
            "external_site_key": "source-site", "report_date": "2026-05-20", "requests": 3,
            "responses_served": 2, "impressions": 20, "clicks": 1, "revenue": "2.5",
            "source_currency": "USD", "source_timezone": "UTC",
        }],
    }


def test_super_user_can_preview_confirm_and_revert_import(
    client, super_headers, seeded_resources
) -> None:
    preview = client.post("/api/v1/imports/preview", headers=super_headers, json=_payload(seeded_resources["site"].id))
    assert preview.status_code == 200
    batch_id = preview.json()["batch"]["id"]
    assert preview.json()["rows"][0]["mapping_status"] == "mapped"

    assert client.post(f"/api/v1/imports/{batch_id}/confirm", headers=super_headers).status_code == 200
    assert client.post(f"/api/v1/imports/{batch_id}/revert", headers=super_headers).status_code == 200


def test_admin_cannot_preview_an_import_for_a_site_outside_scope(
    client, admin_headers, seeded_secondary_resources
) -> None:
    response = client.post(
        "/api/v1/imports/preview", headers=admin_headers, json=_payload(seeded_secondary_resources["site"].id)
    )
    assert response.status_code == 403


def test_viewer_cannot_preview_import(client, viewer_headers, seeded_resources) -> None:
    response = client.post("/api/v1/imports/preview", headers=viewer_headers, json=_payload(seeded_resources["site"].id))
    assert response.status_code == 403


def test_admin_cannot_pull_nowmobi_data(client, admin_headers) -> None:
    response = client.post(
        "/api/v1/imports/nowmobi/pull",
        headers=admin_headers,
        json={"start_date": "2026-08-02", "end_date": "2026-08-02"},
    )

    assert response.status_code == 403


def test_nowmobi_missing_configuration_records_desensitized_failed_job(client, super_headers, db_session) -> None:
    response = client.post(
        "/api/v1/imports/nowmobi/pull",
        headers=super_headers,
        json={"start_date": "2026-08-02", "end_date": "2026-08-02"},
    )

    assert response.status_code == 503
    job = db_session.query(SyncJob).filter(SyncJob.sync_type == "nowmobi_import").one()
    assert job.status == "failed"
    assert job.error_message == "Nowmobi integration is not configured"


def test_admin_cannot_reuse_an_out_of_scope_saved_mapping(
    client, admin_headers, super_headers, seeded_resources, seeded_secondary_resources
) -> None:
    seeded = client.post(
        "/api/v1/imports/preview", headers=super_headers, json=_payload(seeded_secondary_resources["site"].id)
    )
    assert seeded.status_code == 200
    assert client.post(f"/api/v1/imports/{seeded.json()['batch']['id']}/confirm", headers=super_headers).status_code == 200

    payload = _payload(seeded_resources["site"].id)
    payload["mappings"] = {}
    response = client.post("/api/v1/imports/preview", headers=admin_headers, json=payload)
    assert response.status_code == 403
