"""Import a CSV report into the local SQLite test database.

This utility is intentionally limited to a local CSV fixture. It creates or
reuses one account, node and site, then upserts the supplied daily figures into
the normal reporting tables so the existing hierarchy and report pages can be
tested without changing import-source production behaviour.
"""

from __future__ import annotations

import argparse
import csv
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR.parent))

from app.database import get_session_factory  # noqa: E402
from app.models.account_daily_report import AccountDailyReport  # noqa: E402
from app.models.managed_account import ManagedAccount  # noqa: E402
from app.models.managed_node import ManagedNode  # noqa: E402
from app.models.managed_site import ManagedSite  # noqa: E402
from app.models.site_daily_report import SiteDailyReport  # noqa: E402


REQUIRED_COLUMNS = {
    "Account",
    "External Key",
    "Date",
    "Requests",
    "Responses",
    "Impressions",
    "Clicks",
    "Revenue",
    "eCPM",
    "Currency",
}


def parse_rows(path: Path) -> list[dict[str, object]]:
    with path.open("r", encoding="utf-8-sig", newline="") as csv_file:
        reader = csv.DictReader(csv_file)
        if not reader.fieldnames or not REQUIRED_COLUMNS.issubset(reader.fieldnames):
            raise ValueError(f"CSV must contain columns: {', '.join(sorted(REQUIRED_COLUMNS))}")

        rows: list[dict[str, object]] = []
        for line_number, row in enumerate(reader, start=2):
            try:
                rows.append(
                    {
                        "account_name": row["Account"].strip(),
                        "external_key": row["External Key"].strip(),
                        "report_date": date.fromisoformat(row["Date"]),
                        "requests": int(row["Requests"]),
                        "responses_served": int(row["Responses"]),
                        "impressions": int(row["Impressions"]),
                        "clicks": int(row["Clicks"]),
                        "revenue": Decimal(row["Revenue"]),
                        "ecpm": Decimal(row["eCPM"]),
                        "currency": row["Currency"].strip().upper(),
                    }
                )
            except (KeyError, TypeError, ValueError) as exc:
                raise ValueError(f"Invalid row at CSV line {line_number}: {exc}") from exc
    if not rows:
        raise ValueError("CSV contains no report data")
    return rows


def upsert_report(model: type[AccountDailyReport] | type[SiteDailyReport], filters: dict[str, object], values: dict[str, object]) -> str:
    db = get_session_factory()()
    try:
        report = db.query(model).filter_by(**filters).one_or_none()
        if report is None:
            db.add(model(**filters, **values))
            db.commit()
            return "inserted"
        for field, value in values.items():
            setattr(report, field, value)
        db.commit()
        return "updated"
    finally:
        db.close()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv_file", type=Path)
    args = parser.parse_args()
    rows = parse_rows(args.csv_file)

    identity = {(row["account_name"], row["external_key"], row["currency"]) for row in rows}
    if len(identity) != 1:
        raise ValueError("The fixture must contain one Account / External Key / Currency combination")
    account_name, external_key, currency = identity.pop()

    db = get_session_factory()()
    try:
        account = db.query(ManagedAccount).filter_by(external_account_key=external_key).one_or_none()
        if account is None:
            account = ManagedAccount(
                external_account_key=external_key,
                account_name=account_name,
                network_code=external_key,
                currency=currency,
                display_currency=currency,
                default_display_timezone="UTC",
                status="active",
            )
            db.add(account)
            db.flush()

        node = db.query(ManagedNode).filter_by(account_id=account.id, node_account_key=external_key).one_or_none()
        if node is None:
            node = ManagedNode(
                account_id=account.id,
                node_name=external_key,
                node_account_key=external_key,
                report_base_url="http://local-csv-fixture.invalid",
                status="active",
            )
            db.add(node)
            db.flush()

        site = db.query(ManagedSite).filter_by(node_id=node.id, site_name=account_name).one_or_none()
        if site is None:
            site = ManagedSite(account_id=account.id, node_id=node.id, site_name=account_name, status="active")
            db.add(site)
            db.flush()
        db.commit()
        account_id, node_id, site_id = account.id, node.id, site.id
    finally:
        db.close()

    account_changes = {"inserted": 0, "updated": 0}
    site_changes = {"inserted": 0, "updated": 0}
    for row in rows:
        values = {
            key: row[key]
            for key in ("requests", "responses_served", "impressions", "clicks", "revenue", "ecpm")
        }
        account_changes[upsert_report(AccountDailyReport, {"account_id": account_id, "report_date": row["report_date"]}, values)] += 1
        site_values = {"account_id": account_id, "node_id": node_id, **values}
        site_changes[upsert_report(SiteDailyReport, {"site_id": site_id, "report_date": row["report_date"]}, site_values)] += 1

    print(
        f"Imported {len(rows)} daily rows for account={account_name!r} (id={account_id}), "
        f"node={external_key!r} (id={node_id}), site={account_name!r} (id={site_id}). "
        f"Account reports: {account_changes}; site reports: {site_changes}."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
