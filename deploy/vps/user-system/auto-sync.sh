#!/usr/bin/env bash
set -euo pipefail

LOCK_FILE="/tmp/adx-user-system-sync.lock"
exec 9>"${LOCK_FILE}"
flock 9

: "${ADX_USER_SYSTEM_SYNC_USERNAME:?missing ADX_USER_SYSTEM_SYNC_USERNAME}"
: "${ADX_USER_SYSTEM_SYNC_PASSWORD:?missing ADX_USER_SYSTEM_SYNC_PASSWORD}"

BASE_URL="${ADX_USER_SYSTEM_SYNC_BASE_URL:-http://127.0.0.1:8001}"
SYNC_MODE="${ADX_USER_SYSTEM_SYNC_DATE_MODE:-date_range}"
INCLUDE_RESOURCES="${ADX_USER_SYSTEM_SYNC_INCLUDE_RESOURCES:-true}"
INCLUDE_REPORTS="${ADX_USER_SYSTEM_SYNC_INCLUDE_REPORTS:-true}"
NODE_KEYS="${ADX_USER_SYSTEM_SYNC_NODE_KEYS:-}"

export BASE_URL SYNC_MODE INCLUDE_RESOURCES INCLUDE_REPORTS NODE_KEYS

python3 - <<'PY'
import json
import os
from datetime import datetime, timedelta, timezone
from urllib import request


def parse_bool(value: str) -> bool:
    return value.strip().lower() in {"1", "true", "yes", "on"}


username = os.environ["ADX_USER_SYSTEM_SYNC_USERNAME"]
password = os.environ["ADX_USER_SYSTEM_SYNC_PASSWORD"]
base_url = os.environ["BASE_URL"].rstrip("/")
sync_mode = os.environ["SYNC_MODE"]
include_resources = parse_bool(os.environ["INCLUDE_RESOURCES"])
include_reports = parse_bool(os.environ["INCLUDE_REPORTS"])
node_keys = {value.strip() for value in os.environ["NODE_KEYS"].split(",") if value.strip()}

login_payload = json.dumps({"username": username, "password": password}).encode()
login_req = request.Request(
    f"{base_url}/api/v1/auth/login",
    data=login_payload,
    headers={"Content-Type": "application/json"},
    method="POST",
)
with request.urlopen(login_req, timeout=30) as resp:
    token = json.loads(resp.read().decode())["access_token"]

if not node_keys:
    raise RuntimeError("ADX_USER_SYSTEM_SYNC_NODE_KEYS must contain the gray-release node keys")


def run_sync(payload: dict[str, object]) -> dict[str, object]:
    sync_req = request.Request(
        f"{base_url}/api/v1/sync/run",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {token}"},
        method="POST",
    )
    with request.urlopen(sync_req, timeout=600) as resp:
        return json.loads(resp.read().decode())


resource_result = None
if include_resources:
    resource_payload = {
        "sync_mode": "single_day",
        "start_date": datetime.now(timezone.utc).date().isoformat(),
        "end_date": datetime.now(timezone.utc).date().isoformat(),
        "sync_resources": True,
        "sync_reports": False,
        "report_scope": "hourly",
    }
    resource_result = run_sync(resource_payload)

resources_req = request.Request(
    f"{base_url}/api/v1/resources",
    headers={"Authorization": f"Bearer {token}"},
)
with request.urlopen(resources_req, timeout=30) as resp:
    resources = json.loads(resp.read().decode())

node_ids = [node["id"] for node in resources["nodes"] if node["node_account_key"] in node_keys]
resolved_keys = {node["node_account_key"] for node in resources["nodes"] if node["node_account_key"] in node_keys}
missing_keys = sorted(node_keys - resolved_keys)
if not node_ids:
    raise RuntimeError("no configured gray-release nodes exist in local resources")

utc_today = datetime.now(timezone.utc).date()
hourly_payload = {
    "sync_mode": sync_mode,
    "start_date": (utc_today - timedelta(days=1)).isoformat(),
    "end_date": utc_today.isoformat(),
    "sync_resources": False,
    "sync_reports": include_reports,
    "node_ids": node_ids,
    "report_scope": "hourly",
}

hourly_result = run_sync(hourly_payload) if include_reports else None
print(json.dumps({
    "resource_sync": resource_result,
    "hourly_sync": hourly_result,
    "missing_node_keys": missing_keys,
}, ensure_ascii=False))
PY
