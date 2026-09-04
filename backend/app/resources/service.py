from __future__ import annotations

from datetime import date

from app.app_packages.service import get_current_site_binding_map, list_app_packages_for_user
from app.models.app_package import AppPackage
from sqlalchemy.orm import Session

from app.models.managed_account import ManagedAccount
from app.models.managed_link import ManagedLink
from app.models.managed_node import ManagedNode
from app.models.managed_site import ManagedSite
from app.models.user import User
from app.permissions.service import (
    get_effective_link_permissions,
    get_effective_scope_sets,
    get_effective_site_permissions,
)


def list_accounts(db: Session) -> list[ManagedAccount]:
    return db.query(ManagedAccount).order_by(ManagedAccount.id.asc()).all()


def list_nodes(db: Session) -> list[ManagedNode]:
    return db.query(ManagedNode).order_by(ManagedNode.id.asc()).all()


def list_sites(db: Session) -> list[ManagedSite]:
    return db.query(ManagedSite).order_by(ManagedSite.id.asc()).all()


def list_links(db: Session) -> list[ManagedLink]:
    return db.query(ManagedLink).order_by(ManagedLink.id.asc()).all()


def list_app_packages(db: Session) -> list[AppPackage]:
    return db.query(AppPackage).order_by(AppPackage.package_name.asc(), AppPackage.id.asc()).all()


def list_accounts_for_user(db: Session, *, user: User) -> list[ManagedAccount]:
    if user.role == "super_user":
        return list_accounts(db)
    if user.role == "viewer":
        site_ids = set(get_effective_site_permissions(db, user=user).keys())
        link_ids = set(get_effective_link_permissions(db, user=user).keys())
        account_ids: set[int] = set()
        if site_ids:
            account_ids.update(
                row.account_id
                for row in db.query(ManagedSite.account_id).filter(ManagedSite.id.in_(sorted(site_ids))).all()
            )
        if link_ids:
            account_ids.update(
                row.account_id
                for row in db.query(ManagedLink.account_id).filter(ManagedLink.id.in_(sorted(link_ids))).all()
            )
        if not account_ids:
            return []
        return (
            db.query(ManagedAccount)
            .filter(ManagedAccount.id.in_(sorted(account_ids)))
            .order_by(ManagedAccount.id.asc())
            .all()
        )
    account_ids, node_ids, site_ids = get_effective_scope_sets(db, user=user)
    if node_ids:
        account_ids.update(
            row.account_id
            for row in db.query(ManagedNode.account_id).filter(ManagedNode.id.in_(sorted(node_ids))).all()
        )
    if site_ids:
        account_ids.update(
            row.account_id
            for row in db.query(ManagedSite.account_id).filter(ManagedSite.id.in_(sorted(site_ids))).all()
        )
    if not account_ids:
        return []
    return (
        db.query(ManagedAccount)
        .filter(ManagedAccount.id.in_(sorted(account_ids)))
        .order_by(ManagedAccount.id.asc())
        .all()
    )


def list_nodes_for_user(db: Session, *, user: User) -> list[ManagedNode]:
    if user.role == "super_user":
        return list_nodes(db)
    if user.role == "viewer":
        site_ids = set(get_effective_site_permissions(db, user=user).keys())
        link_ids = set(get_effective_link_permissions(db, user=user).keys())
        node_ids: set[int] = set()
        if site_ids:
            node_ids.update(
                row.node_id
                for row in db.query(ManagedSite.node_id).filter(ManagedSite.id.in_(sorted(site_ids))).all()
            )
        if link_ids:
            node_ids.update(
                row.node_id
                for row in db.query(ManagedLink.node_id).filter(ManagedLink.id.in_(sorted(link_ids))).all()
            )
        if not node_ids:
            return []
        return (
            db.query(ManagedNode)
            .filter(ManagedNode.id.in_(sorted(node_ids)))
            .order_by(ManagedNode.id.asc())
            .all()
        )
    account_ids, node_ids, site_ids = get_effective_scope_sets(db, user=user)
    if account_ids:
        node_ids.update(
            row.id
            for row in db.query(ManagedNode.id).filter(ManagedNode.account_id.in_(sorted(account_ids))).all()
        )
    if site_ids:
        node_ids.update(
            row.node_id
            for row in db.query(ManagedSite.node_id).filter(ManagedSite.id.in_(sorted(site_ids))).all()
        )
    if not node_ids:
        return []
    return (
        db.query(ManagedNode)
        .filter(ManagedNode.id.in_(sorted(node_ids)))
        .order_by(ManagedNode.id.asc())
        .all()
    )


def list_sites_for_user(db: Session, *, user: User) -> list[ManagedSite]:
    if user.role == "super_user":
        return list_sites(db)
    if user.role == "viewer":
        site_ids = set(get_effective_site_permissions(db, user=user).keys())
        if not site_ids:
            return []
        return (
            db.query(ManagedSite)
            .filter(ManagedSite.id.in_(sorted(site_ids)))
            .order_by(ManagedSite.id.asc())
            .all()
        )
    _, _, site_ids = get_effective_scope_sets(db, user=user)
    if not site_ids:
        return []
    return (
        db.query(ManagedSite)
        .filter(ManagedSite.id.in_(sorted(site_ids)))
        .order_by(ManagedSite.id.asc())
        .all()
    )


def list_links_for_user(db: Session, *, user: User) -> list[ManagedLink]:
    if user.role == "super_user":
        return list_links(db)
    if user.role == "viewer":
        link_ids = set(get_effective_link_permissions(db, user=user).keys())
        if not link_ids:
            return []
        return (
            db.query(ManagedLink)
            .filter(ManagedLink.id.in_(sorted(link_ids)))
            .order_by(ManagedLink.id.asc())
            .all()
        )
    account_ids, node_ids, site_ids = get_effective_scope_sets(db, user=user)
    link_ids = set(get_effective_link_permissions(db, user=user).keys())
    if account_ids or node_ids or site_ids:
        query = db.query(ManagedLink)
        if account_ids:
            query = query.filter(ManagedLink.account_id.in_(sorted(account_ids)))
        if node_ids:
            query = query.filter(ManagedLink.node_id.in_(sorted(node_ids)))
        if site_ids:
            query = query.filter(ManagedLink.site_id.in_(sorted(site_ids)))
        link_ids.update(row.id for row in query.all())
    if not link_ids:
        return []
    return (
        db.query(ManagedLink)
        .filter(ManagedLink.id.in_(sorted(link_ids)))
        .order_by(ManagedLink.id.asc())
        .all()
    )


def list_app_packages_for_resource_user(db: Session, *, user: User) -> list[AppPackage]:
    return list_app_packages_for_user(db, user=user)


def get_current_app_package_by_site_id(db: Session, *, on_date: date | None = None) -> dict[int, AppPackage]:
    effective_date = on_date or date.today()
    binding_map = get_current_site_binding_map(db, on_date=effective_date)
    app_package_ids = {binding.app_package_id for binding in binding_map.values()}
    if not app_package_ids:
        return {}
    packages = {
        row.id: row
        for row in db.query(AppPackage)
        .filter(AppPackage.id.in_(sorted(app_package_ids)))
        .all()
    }
    return {
        site_id: packages[binding.app_package_id]
        for site_id, binding in binding_map.items()
        if binding.app_package_id in packages
    }
