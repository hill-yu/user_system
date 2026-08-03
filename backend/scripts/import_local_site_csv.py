"""Import a site-level CSV fixture into the local SQLite test database."""

from __future__ import annotations

import argparse
import csv
import sys
from collections import defaultdict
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
    "Account", "Node", "Site", "Date", "Requests", "Responses", "Impressions", "Clicks", "Revenue", "eCPM", "Currency"
}
METRIC_FIELDS = ("requests", "responses_served", "impressions", "clicks", "revenue")


def parse_rows(path: Path) -> list[dict[str, object]]:
    with path.open("r", encoding="utf-8-sig", newline="") as csv_file:
        reader = csv.DictReader(csv_file)
        if not reader.fieldnames or not REQUIRED_COLUMNS.issubset(reader.fieldnames):
            raise ValueError(f"CSV must contain columns: {', '.join(sorted(REQUIRED_COLUMNS))}")
        rows = []
        for line_number, source in enumerate(reader, start=2):
            try:
                rows.append({
                    "account": source["Account"].strip(),
                    "node": source["Node"].strip(),
                    "site": source["Site"].strip(),
                    "report_date": date.fromisoformat(source["Date"]),
                    "requests": int(source["Requests"]),
                    "responses_served": int(source["Responses"]),
                    "impressions": int(source["Impressions"]),
                    "clicks": int(source["Clicks"]),
                    "revenue": Decimal(source["Revenue"]),
                    "ecpm": Decimal(source["eCPM"]),
                    "currency": source["Currency"].strip().upper(),
                })
            except (KeyError, TypeError, ValueError) as exc:
                raise ValueError(f"Invalid row at CSV line {line_number}: {exc}") from exc
    if not rows:
        raise ValueError("CSV contains no report data")
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv_file", type=Path)
    rows = parse_rows(parser.parse_args().csv_file)

    identities = {(r["account"], r["node"], r["currency"]) for r in rows}
    if len(identities) != 1:
        raise ValueError("The fixture must contain one Account / Node / Currency combination")
    account_name, node_name, currency = identities.pop()

    db = get_session_factory()()
    try:
        account = db.query(ManagedAccount).filter_by(external_account_key=account_name).one_or_none()
        if account is None:
            account = ManagedAccount(
                external_account_key=account_name, account_name=account_name, network_code=account_name,
                currency=currency, display_currency=currency, default_display_timezone="UTC", status="active",
            )
            db.add(account)
            db.flush()
        node = db.query(ManagedNode).filter_by(account_id=account.id, node_account_key=node_name).one_or_none()
        if node is None:
            node = ManagedNode(
                account_id=account.id, node_name=node_name, node_account_key=node_name,
                report_base_url="http://local-csv-fixture.invalid", status="active",
            )
            db.add(node)
            db.flush()

        sites = {
            site.site_name: site
            for site in db.query(ManagedSite).filter_by(node_id=node.id).all()
        }
        for site_name in {row["site"] for row in rows}:
            if site_name not in sites:
                sites[site_name] = ManagedSite(account_id=account.id, node_id=node.id, site_name=site_name, status="active")
                db.add(sites[site_name])
        db.flush()

        changes = {"inserted": 0, "updated": 0}
        totals: dict[date, dict[str, int | Decimal]] = defaultdict(
            lambda: {"requests": 0, "responses_served": 0, "impressions": 0, "clicks": 0, "revenue": Decimal("0")}
        )
        for row in rows:
            values = {field: row[field] for field in METRIC_FIELDS}
            report = db.query(SiteDailyReport).filter_by(site_id=sites[row["site"]].id, report_date=row["report_date"]).one_or_none()
            if report is None:
                db.add(SiteDailyReport(account_id=account.id, node_id=node.id, site_id=sites[row["site"]].id, report_date=row["report_date"], ecpm=row["ecpm"], **values))
                changes["inserted"] += 1
            else:
                for field, value in values.items():
                    setattr(report, field, value)
                report.ecpm = row["ecpm"]
                changes["updated"] += 1
            for field, value in values.items():
                totals[row["report_date"]][field] += value

        account_changes = {"inserted": 0, "updated": 0}
        for report_date, values in totals.items():
            account_report = db.query(AccountDailyReport).filter_by(account_id=account.id, report_date=report_date).one_or_none()
            ecpm = (values["revenue"] * Decimal("1000") / values["impressions"]) if values["impressions"] else Decimal("0")
            if account_report is None:
                db.add(AccountDailyReport(account_id=account.id, report_date=report_date, ecpm=ecpm, **values))
                account_changes["inserted"] += 1
            else:
                for field, value in values.items():
                    setattr(account_report, field, value)
                account_report.ecpm = ecpm
                account_changes["updated"] += 1
        db.commit()
        print(
            f"Imported {len(rows)} site daily rows for account={account_name!r} (id={account.id}), "
            f"node={node_name!r} (id={node.id}), sites={len(sites)}. "
            f"Site reports: {changes}; account reports: {account_changes}."
        )
        return 0
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
