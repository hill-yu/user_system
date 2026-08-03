#!/usr/bin/env bash
set -euo pipefail

: "${ADX_USER_SYSTEM_SYNC_USERNAME:?missing ADX_USER_SYSTEM_SYNC_USERNAME}"
: "${ADX_USER_SYSTEM_SYNC_PASSWORD:?missing ADX_USER_SYSTEM_SYNC_PASSWORD}"

BASE_URL="${ADX_USER_SYSTEM_SYNC_BASE_URL:-http://127.0.0.1:8001}"
NODE_KEYS="${ADX_USER_SYSTEM_SYNC_NODE_KEYS:-}"
export BASE_URL NODE_KEYS

python3 - <<'PY'
import json
import os
import fcntl
from datetime import datetime, time, timedelta, timezone
from urllib import error, request
from zoneinfo import ZoneInfo


base_url = os.environ["BASE_URL"].rstrip("/")
node_keys = {value.strip() for value in os.environ["NODE_KEYS"].split(",") if value.strip()}
if not node_keys:
    raise RuntimeError("ADX_USER_SYSTEM_SYNC_NODE_KEYS must contain the gray-release node keys")
lock_file = open("/tmp/adx-user-system-sync.lock", "w", encoding="utf-8")


def read_json(req: request.Request, timeout: int) -> dict[str, object]:
    with request.urlopen(req, timeout=timeout) as response:
        return json.loads(response.read().decode())


token = read_json(
    request.Request(
        f"{base_url}/api/v1/auth/login",
        data=json.dumps({
            "username": os.environ["ADX_USER_SYSTEM_SYNC_USERNAME"],
            "password": os.environ["ADX_USER_SYSTEM_SYNC_PASSWORD"],
        }).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    ),
    30,
)["access_token"]
auth_headers = {"Authorization": f"Bearer {token}"}
resources = read_json(
    request.Request(f"{base_url}/api/v1/resources", headers=auth_headers),
    30,
)

accounts_by_id = {account["id"]: account for account in resources["accounts"]}
nodes = [node for node in resources["nodes"] if node["node_account_key"] in node_keys]
resolved_keys = {node["node_account_key"] for node in nodes}
missing_keys = sorted(node_keys - resolved_keys)
results: list[dict[str, object]] = []
errors: list[dict[str, object]] = []
if missing_keys:
    errors.append({"reason": "gray_nodes_not_found", "node_keys": missing_keys})

now_utc = datetime.now(timezone.utc)
for node in nodes:
    account = accounts_by_id.get(node["account_id"])
    if account is None:
        errors.append({"reason": "account_not_found", "node_id": node["id"]})
        continue
    timezone_name = account.get("default_display_timezone") or "UTC"
    account_timezone = ZoneInfo(timezone_name)
    local_today = now_utc.astimezone(account_timezone).date()
    for offset in range(1, 4):
        report_date = local_today - timedelta(days=offset)
        ready_at = datetime.combine(
            report_date + timedelta(days=1),
            time(5, 0),
            tzinfo=account_timezone,
        ).astimezone(timezone.utc)
        if now_utc < ready_at:
            results.append({
                "node_id": node["id"],
                "report_date": report_date.isoformat(),
                "status": "skipped",
                "reason": "not_ready",
            })
            continue

        payload = json.dumps({
            "node_id": node["id"],
            "report_date": report_date.isoformat(),
        }).encode()
        req = request.Request(
            f"{base_url}/api/v1/sync/authoritative-daily/run",
            data=payload,
            headers={**auth_headers, "Content-Type": "application/json"},
            method="POST",
        )
        try:
            fcntl.flock(lock_file, fcntl.LOCK_EX)
            try:
                result = read_json(req, 600)
            finally:
                fcntl.flock(lock_file, fcntl.LOCK_UN)
            results.append({
                "node_id": node["id"],
                "report_date": report_date.isoformat(),
                **result,
            })
        except (error.HTTPError, error.URLError, TimeoutError) as exc:
            errors.append({
                "node_id": node["id"],
                "report_date": report_date.isoformat(),
                "reason": str(exc),
            })

print(json.dumps({"results": results, "errors": errors}, ensure_ascii=False))
if errors:
    raise SystemExit(1)
PY
