from __future__ import annotations

from datetime import date
from decimal import Decimal

from sqlalchemy.orm import Session

from app.models.account_daily_report import AccountDailyReport
from app.models.link_daily_report import LinkDailyReport
from app.models.managed_account import ManagedAccount
from app.models.managed_link import ManagedLink
from app.models.managed_node import ManagedNode
from app.models.managed_site import ManagedSite
from app.models.site_daily_report import SiteDailyReport
from app.models.user import User
from app.exchange_rates import convert_currency
from app.permissions.service import get_effective_site_permissions

from . import schemas


def _quantize(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.000001"))


def _ecpm_for(revenue: Decimal, impressions: int) -> Decimal:
    if impressions <= 0:
        return Decimal("0.000000")
    return _quantize((revenue * Decimal("1000")) / Decimal(impressions))

def _display_currency(display_currency: str | None) -> str:
    return (display_currency or "USD").upper()


def get_overview_report(
    db: Session,
    *,
    user: User,
    start_date: date,
    end_date: date,
    display_currency: str | None = None,
) -> schemas.OverviewReportRow:
    target_currency = _display_currency(display_currency)
    accounts = {row.id: row for row in db.query(ManagedAccount).all()}
    rows = (
        db.query(LinkDailyReport)
        .filter(LinkDailyReport.report_date >= start_date, LinkDailyReport.report_date <= end_date)
        .order_by(LinkDailyReport.report_date.desc(), LinkDailyReport.link_id.asc())
        .all()
    )

    if user.role == "super_user":
        account_ids = {row.account_id for row in rows}
        site_ids = {row.site_id for row in rows}
        link_ids = {row.link_id for row in rows}
        responses_served = sum(row.responses_served for row in rows)
        impressions = sum(row.impressions for row in rows)
        clicks = sum(row.clicks for row in rows)
        revenue = _quantize(
            sum(
                convert_currency(
                    Decimal(row.revenue),
                    accounts.get(row.account_id).currency if accounts.get(row.account_id) else "USD",
                    target_currency,
                )
                for row in rows
            )
        )
        return schemas.OverviewReportRow(
            account_count=len(account_ids),
            site_count=len(site_ids),
            link_count=len(link_ids),
            responses_served=responses_served,
            impressions=impressions,
            clicks=clicks,
            revenue=revenue,
            ecpm=_ecpm_for(revenue, impressions),
            share_revenue=revenue,
            currency=target_currency,
        )

    site_permissions = get_effective_site_permissions(db, user=user)
    account_ids: set[int] = set()
    site_ids: set[int] = set()
    responses_served = 0
    impressions = 0
    clicks = 0
    revenue = Decimal("0")
    share_revenue = Decimal("0")

    site_rows = (
        db.query(SiteDailyReport)
        .filter(SiteDailyReport.report_date >= start_date, SiteDailyReport.report_date <= end_date)
        .order_by(SiteDailyReport.report_date.desc(), SiteDailyReport.site_id.asc())
        .all()
    )
    for row in site_rows:
        ratios = site_permissions.get(row.site_id)
        if ratios is None:
            continue
        settlement_ratio, share_ratio = ratios
        adjusted_revenue = _quantize(Decimal(row.revenue) * settlement_ratio)
        adjusted_share_revenue = _quantize(adjusted_revenue * share_ratio)
        source_currency = accounts.get(row.account_id).currency if accounts.get(row.account_id) else "USD"
        account_ids.add(row.account_id)
        site_ids.add(row.site_id)
        responses_served += row.responses_served
        impressions += row.impressions
        clicks += row.clicks
        revenue += convert_currency(adjusted_revenue, source_currency, target_currency)
        share_revenue += convert_currency(adjusted_share_revenue, source_currency, target_currency)

    revenue = _quantize(revenue)
    share_revenue = _quantize(share_revenue)
    return schemas.OverviewReportRow(
        account_count=len(account_ids),
        site_count=len(site_ids),
        link_count=0,
        responses_served=responses_served,
        impressions=impressions,
        clicks=clicks,
        revenue=revenue,
        ecpm=_ecpm_for(revenue, impressions),
        share_revenue=share_revenue,
        currency=target_currency,
    )


def list_account_daily_reports(
    db: Session,
    *,
    user: User,
    start_date: date,
    end_date: date,
    account_id: int | None = None,
    display_currency: str | None = None,
) -> list[schemas.AccountDailyReportRow]:
    accounts = {row.id: row for row in db.query(ManagedAccount).all()}
    target_currency = _display_currency(display_currency)
    if user.role == "super_user":
        query = (
            db.query(AccountDailyReport)
            .filter(AccountDailyReport.report_date >= start_date, AccountDailyReport.report_date <= end_date)
        )
        if account_id is not None:
            query = query.filter(AccountDailyReport.account_id == account_id)
        rows = query.order_by(AccountDailyReport.report_date.desc(), AccountDailyReport.account_id.asc()).all()
        result = []
        for row in rows:
            acct = accounts[row.account_id]
            source_currency = acct.currency if acct else "USD"
            rev = convert_currency(_quantize(Decimal(row.revenue)), source_currency, target_currency)
            ecpm_val = convert_currency(_quantize(Decimal(row.ecpm)), source_currency, target_currency)
            share = convert_currency(_quantize(Decimal(row.revenue)), source_currency, target_currency)
            result.append(
                schemas.AccountDailyReportRow(
                    account_id=row.account_id,
                    external_account_key=acct.external_account_key,
                    account_name=acct.account_name,
                    report_date=row.report_date,
                    responses_served=row.responses_served,
                    impressions=row.impressions,
                    clicks=row.clicks,
                    revenue=rev,
                    ecpm=ecpm_val,
                    share_revenue=share,
                    currency=target_currency,
                )
            )
        return result

    site_permissions = get_effective_site_permissions(db, user=user)
    grouped: dict[tuple[int, date], dict[str, object]] = {}

    rows = (
        db.query(SiteDailyReport)
        .filter(SiteDailyReport.report_date >= start_date, SiteDailyReport.report_date <= end_date)
        .order_by(SiteDailyReport.report_date.desc(), SiteDailyReport.account_id.asc(), SiteDailyReport.site_id.asc())
        .all()
    )
    for row in rows:
        if account_id is not None and row.account_id != account_id:
            continue
        ratios = site_permissions.get(row.site_id)
        if ratios is None:
            continue
        settlement_ratio, share_ratio = ratios
        adjusted_revenue = _quantize(Decimal(row.revenue) * settlement_ratio)
        share_revenue = _quantize(adjusted_revenue * share_ratio)
        key = (row.account_id, row.report_date)
        if key not in grouped:
            grouped[key] = {
                "account_id": row.account_id,
                "report_date": row.report_date,
                "responses_served": 0,
                "impressions": 0,
                "clicks": 0,
                "revenue": Decimal("0"),
                "share_revenue": Decimal("0"),
            }
        grouped[key]["responses_served"] += row.responses_served
        grouped[key]["impressions"] += row.impressions
        grouped[key]["clicks"] += row.clicks
        grouped[key]["revenue"] += adjusted_revenue
        grouped[key]["share_revenue"] += share_revenue

    items: list[schemas.AccountDailyReportRow] = []
    for account_id, report_date in sorted(grouped.keys(), key=lambda item: (item[1], item[0]), reverse=True):
        payload = grouped[(account_id, report_date)]
        account = accounts[account_id]
        source_currency = account.currency if account else "USD"
        revenue = _quantize(payload["revenue"])
        impressions = int(payload["impressions"])
        display_rev = convert_currency(revenue, source_currency, target_currency)
        display_ecpm = convert_currency(_ecpm_for(revenue, impressions), source_currency, target_currency)
        display_share = convert_currency(_quantize(payload["share_revenue"]), source_currency, target_currency)
        items.append(
            schemas.AccountDailyReportRow(
                account_id=account_id,
                external_account_key=account.external_account_key,
                account_name=account.account_name,
                report_date=report_date,
                responses_served=int(payload["responses_served"]),
                impressions=impressions,
                clicks=int(payload["clicks"]),
                revenue=display_rev,
                ecpm=display_ecpm,
                share_revenue=display_share,
                currency=target_currency,
            )
        )
    return items


def list_site_daily_reports(
    db: Session,
    *,
    user: User,
    start_date: date,
    end_date: date,
    account_id: int | None = None,
    site_id: int | None = None,
    display_currency: str | None = None,
) -> list[schemas.SiteDailyReportRow]:
    accounts = {row.id: row for row in db.query(ManagedAccount).all()}
    nodes = {row.id: row for row in db.query(ManagedNode).all()}
    sites = {row.id: row for row in db.query(ManagedSite).all()}
    target_currency = _display_currency(display_currency)
    if user.role == "super_user":
        query = (
            db.query(SiteDailyReport)
            .filter(SiteDailyReport.report_date >= start_date, SiteDailyReport.report_date <= end_date)
        )
        if account_id is not None:
            query = query.filter(SiteDailyReport.account_id == account_id)
        if site_id is not None:
            query = query.filter(SiteDailyReport.site_id == site_id)
        rows = query.order_by(SiteDailyReport.report_date.desc(), SiteDailyReport.site_id.asc()).all()
        return [
            schemas.SiteDailyReportRow(
                account_id=row.account_id,
                node_id=row.node_id,
                site_id=row.site_id,
                external_account_key=accounts[row.account_id].external_account_key,
                node_account_key=nodes[row.node_id].node_account_key,
                site_name=sites[row.site_id].site_name,
                report_date=row.report_date,
                responses_served=row.responses_served,
                impressions=row.impressions,
                clicks=row.clicks,
                revenue=convert_currency(
                    _quantize(Decimal(row.revenue)),
                    accounts[row.account_id].currency if accounts.get(row.account_id) else "USD",
                    target_currency,
                ),
                ecpm=convert_currency(
                    _quantize(Decimal(row.ecpm)),
                    accounts[row.account_id].currency if accounts.get(row.account_id) else "USD",
                    target_currency,
                ),
                share_revenue=convert_currency(
                    _quantize(Decimal(row.revenue)),
                    accounts[row.account_id].currency if accounts.get(row.account_id) else "USD",
                    target_currency,
                ),
                currency=target_currency,
            )
            for row in rows
        ]

    site_permissions = get_effective_site_permissions(db, user=user)
    grouped: dict[tuple[int, date], dict[str, object]] = {}
    rows = (
        db.query(SiteDailyReport)
        .filter(SiteDailyReport.report_date >= start_date, SiteDailyReport.report_date <= end_date)
        .order_by(SiteDailyReport.report_date.desc(), SiteDailyReport.site_id.asc())
        .all()
    )
    for row in rows:
        if account_id is not None and row.account_id != account_id:
            continue
        if site_id is not None and row.site_id != site_id:
            continue
        ratios = site_permissions.get(row.site_id)
        if ratios is None:
            continue
        settlement_ratio, share_ratio = ratios
        adjusted_revenue = _quantize(Decimal(row.revenue) * settlement_ratio)
        share_revenue = _quantize(adjusted_revenue * share_ratio)
        key = (row.site_id, row.report_date)
        if key not in grouped:
            grouped[key] = {
                "account_id": row.account_id,
                "node_id": row.node_id,
                "site_id": row.site_id,
                "report_date": row.report_date,
                "responses_served": 0,
                "impressions": 0,
                "clicks": 0,
                "revenue": Decimal("0"),
                "share_revenue": Decimal("0"),
            }
        grouped[key]["responses_served"] += row.responses_served
        grouped[key]["impressions"] += row.impressions
        grouped[key]["clicks"] += row.clicks
        grouped[key]["revenue"] += adjusted_revenue
        grouped[key]["share_revenue"] += share_revenue

    items: list[schemas.SiteDailyReportRow] = []
    for site_id, report_date in sorted(grouped.keys(), key=lambda item: (item[1], item[0]), reverse=True):
        payload = grouped[(site_id, report_date)]
        site = sites[site_id]
        node = nodes[payload["node_id"]]
        account = accounts[payload["account_id"]]
        source_currency = account.currency if account else "USD"
        revenue = _quantize(payload["revenue"])
        impressions = int(payload["impressions"])
        items.append(
            schemas.SiteDailyReportRow(
                account_id=payload["account_id"],
                node_id=payload["node_id"],
                site_id=site_id,
                external_account_key=account.external_account_key,
                node_account_key=node.node_account_key,
                site_name=site.site_name,
                report_date=report_date,
                responses_served=int(payload["responses_served"]),
                impressions=impressions,
                clicks=int(payload["clicks"]),
                revenue=convert_currency(revenue, source_currency, target_currency),
                ecpm=convert_currency(_ecpm_for(revenue, impressions), source_currency, target_currency),
                share_revenue=convert_currency(_quantize(payload["share_revenue"]), source_currency, target_currency),
                currency=target_currency,
            )
        )
    return items


def list_link_daily_reports(
    db: Session,
    *,
    user: User,
    start_date: date,
    end_date: date,
) -> list[schemas.LinkDailyReportRow]:
    accounts = {row.id: row for row in db.query(ManagedAccount).all()}
    nodes = {row.id: row for row in db.query(ManagedNode).all()}
    sites = {row.id: row for row in db.query(ManagedSite).all()}
    links = {row.id: row for row in db.query(ManagedLink).all()}

    rows = (
        db.query(LinkDailyReport)
        .filter(LinkDailyReport.report_date >= start_date, LinkDailyReport.report_date <= end_date)
        .order_by(LinkDailyReport.report_date.desc(), LinkDailyReport.link_id.asc())
        .all()
    )
    if user.role == "super_user":
        return [
            schemas.LinkDailyReportRow(
                account_id=row.account_id,
                node_id=row.node_id,
                site_id=row.site_id,
                link_id=row.link_id,
                external_account_key=accounts[row.account_id].external_account_key,
                node_account_key=nodes[row.node_id].node_account_key,
                site_name=sites[row.site_id].site_name,
                link_key=links[row.link_id].link_key,
                link_name=links[row.link_id].link_name,
                report_date=row.report_date,
                responses_served=row.responses_served,
                impressions=row.impressions,
                clicks=row.clicks,
                revenue=_quantize(Decimal(row.revenue)),
                ecpm=_quantize(Decimal(row.ecpm)),
                share_revenue=_quantize(Decimal(row.revenue)),
            )
            for row in rows
        ]

    site_permissions = get_effective_site_permissions(db, user=user)
    items: list[schemas.LinkDailyReportRow] = []
    for row in rows:
        ratios = site_permissions.get(row.site_id)
        if ratios is None:
            continue
        settlement_ratio, share_ratio = ratios
        adjusted_revenue = _quantize(Decimal(row.revenue) * settlement_ratio)
        share_revenue = _quantize(adjusted_revenue * share_ratio)
        items.append(
            schemas.LinkDailyReportRow(
                account_id=row.account_id,
                node_id=row.node_id,
                site_id=row.site_id,
                link_id=row.link_id,
                external_account_key=accounts[row.account_id].external_account_key,
                node_account_key=nodes[row.node_id].node_account_key,
                site_name=sites[row.site_id].site_name,
                link_key=links[row.link_id].link_key,
                link_name=links[row.link_id].link_name,
                report_date=row.report_date,
                responses_served=row.responses_served,
                impressions=row.impressions,
                clicks=row.clicks,
                revenue=adjusted_revenue,
                ecpm=_ecpm_for(adjusted_revenue, row.impressions),
                share_revenue=share_revenue,
            )
        )
    return items
