from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from sqlalchemy.orm import Session

from app.models.imported_site_report import ImportedSiteReport
from app.models.site_daily_report import SiteDailyReport


@dataclass(frozen=True)
class EffectiveSiteDailyReport:
    account_id: int
    node_id: int
    site_id: int
    report_date: date
    requests: int
    responses_served: int
    impressions: int
    clicks: int
    revenue: Decimal
    source_currency: str
    data_source: str
    import_batch_id: int | None = None


def effective_site_daily_reports(
    db: Session, *, start_date: date, end_date: date
) -> list[EffectiveSiteDailyReport]:
    """Return mid-platform daily rows, filling only keys absent from that table.

    Hourly reports retain their existing higher precedence in the caller, so imports
    are safe supplemental data rather than a means to overwrite sync results.
    """
    native_rows = (
        db.query(SiteDailyReport)
        .filter(
            SiteDailyReport.report_date >= start_date,
            SiteDailyReport.report_date <= end_date,
            SiteDailyReport.is_finalized.is_(True),
        )
        .all()
    )
    result = [
        EffectiveSiteDailyReport(
            account_id=row.account_id, node_id=row.node_id, site_id=row.site_id, report_date=row.report_date,
            requests=row.requests, responses_served=row.responses_served, impressions=row.impressions,
            clicks=row.clicks, revenue=Decimal(row.revenue), source_currency="", data_source="mid_platform",
        )
        for row in native_rows
    ]
    native_keys = {(row.site_id, row.report_date) for row in native_rows}
    imported_rows = (
        db.query(ImportedSiteReport)
        .filter(
            ImportedSiteReport.report_date >= start_date,
            ImportedSiteReport.report_date <= end_date,
            ImportedSiteReport.is_active.is_(True),
        )
        .all()
    )
    for row in imported_rows:
        if (row.site_id, row.report_date) in native_keys:
            continue
        result.append(
            EffectiveSiteDailyReport(
                account_id=row.account_id, node_id=row.node_id, site_id=row.site_id, report_date=row.report_date,
                requests=row.requests, responses_served=row.responses_served, impressions=row.impressions,
                clicks=row.clicks, revenue=Decimal(row.revenue), source_currency=row.source_currency,
                data_source=f"{row.source_type}:{row.source_key}", import_batch_id=row.import_batch_id,
            )
        )
    return result
