from __future__ import annotations

from collections.abc import Iterable
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

import httpx
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.audit.service import record_audit_log
from app.config import get_settings
from app.models.account_daily_report import AccountDailyReport
from app.models.link_daily_report import LinkDailyReport
from app.models.managed_account import ManagedAccount
from app.models.managed_link import ManagedLink
from app.models.managed_node import ManagedNode
from app.models.managed_site import ManagedSite
from app.models.site_daily_report import SiteDailyReport
from app.models.sync_job import SyncJob
from app.models.sync_job_item import SyncJobItem
from app.models.user import User


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def list_sync_jobs(db: Session) -> list[SyncJob]:
    return db.query(SyncJob).order_by(SyncJob.id.desc()).all()


def get_sync_job_or_404(db: Session, *, job_id: int) -> SyncJob:
    job = db.query(SyncJob).filter(SyncJob.id == job_id).first()
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="sync job not found")
    return job


def list_sync_job_items(db: Session, *, job_id: int) -> list[SyncJobItem]:
    return (
        db.query(SyncJobItem)
        .filter(SyncJobItem.sync_job_id == job_id)
        .order_by(SyncJobItem.id.asc())
        .all()
    )


def _fetch_json(path: str, *, params: dict[str, str] | None = None) -> dict[str, object]:
    settings = get_settings()
    response = httpx.get(f"{settings.mid_platform_base_url}{path}", params=params, timeout=30)
    response.raise_for_status()
    return response.json()


def _iter_dates(start_date: date, end_date: date) -> Iterable[date]:
    current = start_date
    while current <= end_date:
        yield current
        current += timedelta(days=1)


def _upsert_managed_account(db: Session, row: dict[str, object]) -> ManagedAccount:
    account = db.query(ManagedAccount).filter(ManagedAccount.external_account_key == str(row["external_account_key"])).first()
    if account is None:
        account = ManagedAccount(
            external_account_key=str(row["external_account_key"]),
            account_name=str(row["account_name"]),
            network_code=str(row["network_code"]) if row.get("network_code") is not None else None,
            status=str(row.get("status") or "active"),
        )
        db.add(account)
        db.flush()
    else:
        account.account_name = str(row["account_name"])
        account.network_code = str(row["network_code"]) if row.get("network_code") is not None else None
        account.status = str(row.get("status") or "active")
    return account


def _upsert_managed_node(db: Session, *, account: ManagedAccount, row: dict[str, object]) -> ManagedNode:
    node = (
        db.query(ManagedNode)
        .filter(ManagedNode.account_id == account.id, ManagedNode.node_account_key == str(row["node_account_key"]))
        .first()
    )
    if node is None:
        node = ManagedNode(
            account_id=account.id,
            node_name=str(row["instance_name"]),
            report_base_url=str(row["node_base_url"]),
            node_account_key=str(row["node_account_key"]),
            status=str(row.get("status") or "active"),
        )
        db.add(node)
        db.flush()
    else:
        node.node_name = str(row["instance_name"])
        node.report_base_url = str(row["node_base_url"])
        node.status = str(row.get("status") or "active")
    return node


def _upsert_managed_site(db: Session, *, account: ManagedAccount, node: ManagedNode, row: dict[str, object]) -> ManagedSite:
    site = (
        db.query(ManagedSite)
        .filter(ManagedSite.node_id == node.id, ManagedSite.site_name == str(row["site_name"]))
        .first()
    )
    if site is None:
        site = ManagedSite(
            account_id=account.id,
            node_id=node.id,
            site_name=str(row["site_name"]),
            status=str(row.get("status") or "active"),
        )
        db.add(site)
        db.flush()
    else:
        site.status = str(row.get("status") or "active")
    return site


def _ensure_site_for_report_row(
    db: Session,
    *,
    account: ManagedAccount,
    node: ManagedNode,
    sites_by_key: dict[tuple[str, str], ManagedSite],
    row: dict[str, object],
) -> ManagedSite:
    key = (node.node_account_key, str(row["site_name"]))
    site = sites_by_key.get(key)
    if site is not None:
        return site

    site = _upsert_managed_site(
        db,
        account=account,
        node=node,
        row={
            "site_name": row["site_name"],
            "status": row.get("status") or "active",
        },
    )
    sites_by_key[key] = site
    return site


def _upsert_managed_link(
    db: Session, *, account: ManagedAccount, node: ManagedNode, site: ManagedSite, row: dict[str, object]
) -> ManagedLink:
    link = (
        db.query(ManagedLink)
        .filter(ManagedLink.node_id == node.id, ManagedLink.link_key == str(row["link_key"]))
        .first()
    )
    if link is None:
        link = ManagedLink(
            account_id=account.id,
            node_id=node.id,
            site_id=site.id,
            link_key=str(row["link_key"]),
            link_name=str(row.get("link_name") or row["link_key"]),
            destination_url=str(row["destination_url"]) if row.get("destination_url") else None,
            status=str(row.get("status") or "active"),
        )
        db.add(link)
        db.flush()
    else:
        link.site_id = site.id
        link.link_name = str(row.get("link_name") or row["link_key"])
        link.destination_url = str(row["destination_url"]) if row.get("destination_url") else None
        link.status = str(row.get("status") or "active")
    return link


def _ensure_link_for_report_row(
    db: Session,
    *,
    account: ManagedAccount,
    node: ManagedNode,
    site: ManagedSite,
    links_by_key: dict[tuple[str, str], ManagedLink],
    row: dict[str, object],
) -> ManagedLink:
    key = (node.node_account_key, str(row["link_key"]))
    link = links_by_key.get(key)
    if link is not None:
        return link

    link = _upsert_managed_link(
        db,
        account=account,
        node=node,
        site=site,
        row={
            "link_key": row["link_key"],
            "link_name": row.get("link_name") or row["link_key"],
            "destination_url": row.get("destination_url"),
            "status": row.get("status") or "active",
        },
    )
    links_by_key[key] = link
    return link


def _sync_resources(db: Session, *, job: SyncJob) -> None:
    account_rows = _fetch_json("/api/v1/operator/mid-platform/resources/accounts")["items"]
    node_rows = _fetch_json("/api/v1/operator/mid-platform/resources/nodes")["items"]
    site_rows = _fetch_json("/api/v1/operator/mid-platform/resources/sites")["items"]
    link_rows = _fetch_json("/api/v1/operator/mid-platform/resources/links")["items"]

    accounts_by_key: dict[str, ManagedAccount] = {}
    for row in account_rows:
        account = _upsert_managed_account(db, row=row)
        accounts_by_key[account.external_account_key] = account
    db.add(SyncJobItem(sync_job_id=job.id, resource_type="accounts", status="success"))

    nodes_by_key: dict[str, ManagedNode] = {}
    for row in node_rows:
        account = accounts_by_key[str(row["node_account_key"])]
        node = _upsert_managed_node(db, account=account, row=row)
        nodes_by_key[node.node_account_key] = node
    db.add(SyncJobItem(sync_job_id=job.id, resource_type="nodes", status="success"))

    sites_by_key: dict[tuple[str, str], ManagedSite] = {}
    for row in site_rows:
        account = accounts_by_key[str(row["node_account_key"])]
        node = nodes_by_key[str(row["node_account_key"])]
        site = _upsert_managed_site(db, account=account, node=node, row=row)
        sites_by_key[(node.node_account_key, site.site_name)] = site
    db.add(SyncJobItem(sync_job_id=job.id, resource_type="sites", status="success"))

    for row in link_rows:
        account = accounts_by_key[str(row["node_account_key"])]
        node = nodes_by_key[str(row["node_account_key"])]
        site = sites_by_key[(node.node_account_key, str(row["site_name"]))]
        _upsert_managed_link(db, account=account, node=node, site=site, row=row)
    db.add(SyncJobItem(sync_job_id=job.id, resource_type="links", status="success"))


def nodes_by_key_by_id(db: Session, node_id: int) -> ManagedNode:
    return db.query(ManagedNode).filter(ManagedNode.id == node_id).one()


def _upsert_account_daily(db: Session, *, account: ManagedAccount, row: dict[str, object]) -> None:
    report_date = date.fromisoformat(str(row["report_date"]))
    report = (
        db.query(AccountDailyReport)
        .filter(AccountDailyReport.account_id == account.id, AccountDailyReport.report_date == report_date)
        .first()
    )
    if report is None:
        report = AccountDailyReport(account_id=account.id, report_date=report_date)
        db.add(report)
    report.responses_served = int(row["responses_served"])
    report.impressions = int(row["impressions"])
    report.clicks = int(row["clicks"])
    report.revenue = Decimal(str(row["revenue"])).quantize(Decimal("0.000001"))
    report.ecpm = Decimal(str(row["ecpm"])).quantize(Decimal("0.000001"))
    report.source_run_id = int(row["source_run_id"]) if row.get("source_run_id") is not None else None
    report.synced_at = utcnow()


def _upsert_site_daily(
    db: Session, *, account: ManagedAccount, node: ManagedNode, site: ManagedSite, row: dict[str, object]
) -> None:
    report_date = date.fromisoformat(str(row["report_date"]))
    report = db.query(SiteDailyReport).filter(SiteDailyReport.site_id == site.id, SiteDailyReport.report_date == report_date).first()
    if report is None:
        report = SiteDailyReport(account_id=account.id, node_id=node.id, site_id=site.id, report_date=report_date)
        db.add(report)
    report.responses_served = int(row["responses_served"])
    report.impressions = int(row["impressions"])
    report.clicks = int(row["clicks"])
    report.revenue = Decimal(str(row["revenue"])).quantize(Decimal("0.000001"))
    report.ecpm = Decimal(str(row["ecpm"])).quantize(Decimal("0.000001"))
    report.source_run_id = int(row["source_run_id"]) if row.get("source_run_id") is not None else None
    report.synced_at = utcnow()


def _upsert_link_daily(
    db: Session,
    *,
    account: ManagedAccount,
    node: ManagedNode,
    site: ManagedSite,
    link: ManagedLink,
    row: dict[str, object],
) -> None:
    report_date = date.fromisoformat(str(row["report_date"]))
    report = db.query(LinkDailyReport).filter(LinkDailyReport.link_id == link.id, LinkDailyReport.report_date == report_date).first()
    if report is None:
        report = LinkDailyReport(
            account_id=account.id,
            node_id=node.id,
            site_id=site.id,
            link_id=link.id,
            report_date=report_date,
        )
        db.add(report)
    report.responses_served = int(row["responses_served"])
    report.impressions = int(row["impressions"])
    report.clicks = int(row["clicks"])
    report.revenue = Decimal(str(row["revenue"])).quantize(Decimal("0.000001"))
    report.ecpm = Decimal(str(row["ecpm"])).quantize(Decimal("0.000001"))
    report.source_run_id = int(row["source_run_id"]) if row.get("source_run_id") is not None else None
    report.synced_at = utcnow()


def _sync_reports_for_date(db: Session, *, job: SyncJob, report_date: date) -> None:
    params = {"report_date": report_date.isoformat()}
    account_rows = _fetch_json("/api/v1/operator/mid-platform/reports/account-daily", params=params).get("items", [])
    site_rows = _fetch_json("/api/v1/operator/mid-platform/reports/site-daily", params=params).get("items", [])
    link_rows = _fetch_json("/api/v1/operator/mid-platform/reports/link-daily", params=params).get("items", [])

    accounts_by_key = {row.external_account_key: row for row in db.query(ManagedAccount).all()}
    nodes_by_key = {row.node_account_key: row for row in db.query(ManagedNode).all()}
    sites_by_key = {(node.node_account_key, site.site_name): site for site in db.query(ManagedSite).all() for node in [nodes_by_key_by_id(db, site.node_id)]}
    links_by_key = {(node.node_account_key, link.link_key): link for link in db.query(ManagedLink).all() for node in [nodes_by_key_by_id(db, link.node_id)]}

    for row in account_rows:
        account = accounts_by_key[str(row["node_account_key"])]
        _upsert_account_daily(db, account=account, row=row)
    db.add(SyncJobItem(sync_job_id=job.id, resource_type="account_daily", resource_date=report_date, status="success"))

    for row in site_rows:
        account = accounts_by_key[str(row["node_account_key"])]
        node = nodes_by_key[str(row["node_account_key"])]
        site = _ensure_site_for_report_row(
            db,
            account=account,
            node=node,
            sites_by_key=sites_by_key,
            row=row,
        )
        _upsert_site_daily(db, account=account, node=node, site=site, row=row)
    db.add(SyncJobItem(sync_job_id=job.id, resource_type="site_daily", resource_date=report_date, status="success"))

    for row in link_rows:
        account = accounts_by_key[str(row["node_account_key"])]
        node = nodes_by_key[str(row["node_account_key"])]
        site = _ensure_site_for_report_row(
            db,
            account=account,
            node=node,
            sites_by_key=sites_by_key,
            row=row,
        )
        link = _ensure_link_for_report_row(
            db,
            account=account,
            node=node,
            site=site,
            links_by_key=links_by_key,
            row=row,
        )
        _upsert_link_daily(db, account=account, node=node, site=site, link=link, row=row)
    db.add(SyncJobItem(sync_job_id=job.id, resource_type="link_daily", resource_date=report_date, status="success"))


def run_sync(
    db: Session,
    *,
    actor: User,
    start_date: date,
    end_date: date,
    sync_mode: str,
    sync_resources: bool = True,
    sync_reports: bool = True,
) -> SyncJob:
    if actor.role != "super_user":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="only super_user can trigger sync")
    if start_date > end_date:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="start_date must be before end_date")

    job = SyncJob(
        triggered_by_user_id=actor.id,
        sync_type=sync_mode,
        start_date=start_date,
        end_date=end_date,
        status="running",
        started_at=utcnow(),
    )
    db.add(job)
    db.commit()
    db.refresh(job)

    try:
        if sync_resources:
            _sync_resources(db, job=job)
        if sync_reports:
            for report_date in _iter_dates(start_date, end_date):
                _sync_reports_for_date(db, job=job, report_date=report_date)
        job.status = "success"
        job.finished_at = utcnow()
        record_audit_log(
            db,
            actor_user_id=actor.id,
            action_type="sync.run",
            target_type="sync_job",
            target_id=str(job.id),
            payload={
                "sync_mode": sync_mode,
                "start_date": start_date.isoformat(),
                "end_date": end_date.isoformat(),
                "sync_resources": sync_resources,
                "sync_reports": sync_reports,
                "status": "success",
            },
        )
        db.commit()
        db.refresh(job)
        return job
    except Exception as exc:
        db.rollback()
        failed_job = db.query(SyncJob).filter(SyncJob.id == job.id).one()
        failed_job.status = "failed"
        failed_job.error_message = str(exc)
        failed_job.finished_at = utcnow()
        db.add(failed_job)
        record_audit_log(
            db,
            actor_user_id=actor.id,
            action_type="sync.run",
            target_type="sync_job",
            target_id=str(job.id),
            payload={
                "sync_mode": sync_mode,
                "start_date": start_date.isoformat(),
                "end_date": end_date.isoformat(),
                "sync_resources": sync_resources,
                "sync_reports": sync_reports,
                "status": "failed",
                "error_message": str(exc),
            },
        )
        db.commit()
        db.refresh(failed_job)
        raise
