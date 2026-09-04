from __future__ import annotations

from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.app_packages.service import assign_app_package_permissions, get_effective_app_package_ids
from app.audit.service import record_audit_log
from app.models.managed_account import ManagedAccount
from app.models.managed_link import ManagedLink
from app.models.managed_node import ManagedNode
from app.models.managed_site import ManagedSite
from app.models.user import User
from app.models.user_account_permission import UserAccountPermission
from app.models.user_app_package_permission import UserAppPackagePermission
from app.models.user_link_permission import UserLinkPermission
from app.models.user_node_permission import UserNodePermission
from app.models.user_site_permission import UserSitePermission
from app.users import service as users_service

from . import schemas


FULL_ACCESS_RATIO = (Decimal("1.000000"), Decimal("1.000000"))


def _get_user_scope_sets(db: Session, *, user_id: int) -> tuple[set[int], set[int], set[int]]:
    account_ids = {
        row.account_id
        for row in db.query(UserAccountPermission).filter(UserAccountPermission.user_id == user_id).all()
    }
    node_ids = {
        row.node_id
        for row in db.query(UserNodePermission).filter(UserNodePermission.user_id == user_id).all()
    }
    site_ids = {
        row.site_id
        for row in db.query(UserSitePermission).filter(UserSitePermission.user_id == user_id).all()
    }
    return account_ids, node_ids, site_ids


def _link_matches_scope(
    link: ManagedLink,
    *,
    account_ids: set[int],
    node_ids: set[int],
    site_ids: set[int],
) -> bool:
    if account_ids and link.account_id not in account_ids:
        return False
    if node_ids and link.node_id not in node_ids:
        return False
    if site_ids and link.site_id not in site_ids:
        return False
    return True


def _get_links_by_ids(db: Session, *, link_ids: set[int]) -> dict[int, ManagedLink]:
    if not link_ids:
        return {}
    return {
        row.id: row
        for row in db.query(ManagedLink)
        .filter(ManagedLink.id.in_(sorted(link_ids)))
        .all()
    }


def _get_sites_by_ids(db: Session, *, site_ids: set[int]) -> dict[int, ManagedSite]:
    if not site_ids:
        return {}
    return {
        row.id: row
        for row in db.query(ManagedSite)
        .filter(ManagedSite.id.in_(sorted(site_ids)))
        .all()
    }


def _site_matches_scope(
    site: ManagedSite,
    *,
    account_ids: set[int],
    node_ids: set[int],
    site_ids: set[int],
) -> bool:
    if account_ids and site.account_id not in account_ids:
        return False
    if node_ids and site.node_id not in node_ids:
        return False
    if site_ids and site.id not in site_ids:
        return False
    return True


def _get_effective_site_ratio_limit(
    db: Session,
    *,
    user: User,
    site: ManagedSite,
) -> tuple[Decimal, Decimal] | None:
    if user.role == "super_user":
        return FULL_ACCESS_RATIO

    allowed_account_ids, allowed_node_ids, allowed_site_ids = _get_effective_scope_sets_for_user(db, user=user)
    if not _site_matches_scope(
        site,
        account_ids=allowed_account_ids,
        node_ids=allowed_node_ids,
        site_ids=allowed_site_ids,
    ):
        return None

    own_row = (
        db.query(UserSitePermission)
        .filter(
            UserSitePermission.user_id == user.id,
            UserSitePermission.site_id == site.id,
            UserSitePermission.can_view.is_(True),
            UserSitePermission.settlement_ratio > 0,
        )
        .first()
    )
    own_limit = (
        (own_row.settlement_ratio, own_row.revenue_share_ratio)
        if own_row is not None
        else FULL_ACCESS_RATIO
    )

    if user.parent_user_id is None:
        return own_limit

    parent = db.query(User).filter(User.id == user.parent_user_id).first()
    if parent is None:
        return None

    parent_limit = _get_effective_site_ratio_limit(db, user=parent, site=site)
    if parent_limit is None:
        return None

    return (
        min(own_limit[0], parent_limit[0]),
        min(own_limit[1], parent_limit[1]),
    )


def get_effective_site_permissions(db: Session, *, user: User) -> dict[int, tuple[Decimal, Decimal]]:
    if user.role == "super_user":
        return {row.id: FULL_ACCESS_RATIO for row in db.query(ManagedSite).all()}

    direct_rows = (
        db.query(UserSitePermission)
        .filter(
            UserSitePermission.user_id == user.id,
            UserSitePermission.can_view.is_(True),
            UserSitePermission.settlement_ratio > 0,
        )
        .all()
    )
    if not direct_rows:
        return {}

    sites = _get_sites_by_ids(db, site_ids={row.site_id for row in direct_rows})
    allowed_account_ids, allowed_node_ids, allowed_site_ids = _get_effective_scope_sets_for_user(db, user=user)

    own_map = {
        row.site_id: (row.settlement_ratio, row.revenue_share_ratio)
        for row in direct_rows
        if row.site_id in sites
        and _site_matches_scope(
            sites[row.site_id],
            account_ids=allowed_account_ids,
            node_ids=allowed_node_ids,
            site_ids=allowed_site_ids,
        )
    }
    if user.parent_user_id is None:
        return own_map

    parent = db.query(User).filter(User.id == user.parent_user_id).first()
    if parent is None:
        return {}

    parent_map = get_effective_site_permissions(db, user=parent)
    return {
        site_id: (
            min(ratios[0], parent_map[site_id][0]),
            min(ratios[1], parent_map[site_id][1]),
        )
        for site_id, ratios in own_map.items()
        if site_id in parent_map
    }


def get_effective_link_permissions(db: Session, *, user: User) -> dict[int, tuple[Decimal, Decimal]]:
    if user.role == "super_user":
        return {row.id: FULL_ACCESS_RATIO for row in db.query(ManagedLink).all()}

    account_ids, node_ids, site_ids = _get_user_scope_sets(db, user_id=user.id)
    direct_rows = (
        db.query(UserLinkPermission)
        .filter(
            UserLinkPermission.user_id == user.id,
            UserLinkPermission.can_view.is_(True),
            UserLinkPermission.settlement_ratio > 0,
        )
        .all()
    )
    if not direct_rows:
        return {}

    links = _get_links_by_ids(db, link_ids={permission.link_id for permission in direct_rows})
    own_map = {
        permission.link_id: (permission.settlement_ratio, permission.revenue_share_ratio)
        for permission in direct_rows
        if permission.link_id in links
        and _link_matches_scope(
            links[permission.link_id],
            account_ids=account_ids,
            node_ids=node_ids,
            site_ids=site_ids,
        )
    }
    if user.parent_user_id is None:
        return own_map

    parent = db.query(User).filter(User.id == user.parent_user_id).first()
    if parent is None:
        return {}

    parent_map = get_effective_link_permissions(db, user=parent)
    return {link_id: ratios for link_id, ratios in own_map.items() if link_id in parent_map}


def actor_has_effective_link(db: Session, *, user: User, link_id: int) -> bool:
    return link_id in get_effective_link_permissions(db, user=user)


def _ensure_actor_can_manage_user(actor: User, target_user: User) -> None:
    if actor.role == "super_user":
        return
    if actor.role != "admin" or target_user.role != "viewer" or target_user.parent_user_id != actor.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="forbidden")


def _replace_account_permissions(db: Session, *, target_user_id: int, account_ids: list[int]) -> list[UserAccountPermission]:
    db.query(UserAccountPermission).filter(UserAccountPermission.user_id == target_user_id).delete()
    permissions = [UserAccountPermission(user_id=target_user_id, account_id=account_id) for account_id in account_ids]
    db.add_all(permissions)
    return permissions


def _replace_node_permissions(db: Session, *, target_user_id: int, node_ids: list[int]) -> list[UserNodePermission]:
    db.query(UserNodePermission).filter(UserNodePermission.user_id == target_user_id).delete()
    permissions = [UserNodePermission(user_id=target_user_id, node_id=node_id) for node_id in node_ids]
    db.add_all(permissions)
    return permissions


def _replace_site_permissions(
    db: Session,
    *,
    actor: User,
    target_user: User,
    site_permissions: list[schemas.SitePermissionUpdate],
    target_account_ids: set[int],
    target_node_ids: set[int],
    target_site_ids: set[int],
) -> list[UserSitePermission]:
    db.query(UserSitePermission).filter(UserSitePermission.user_id == target_user.id).delete()
    permissions = [
        _build_site_permission(
            db,
            actor=actor,
            target_user=target_user,
            item=item,
            target_account_ids=target_account_ids,
            target_node_ids=target_node_ids,
            target_site_ids=target_site_ids,
        )
        for item in site_permissions
    ]
    db.add_all(permissions)
    return permissions


def _get_effective_scope_sets_for_user(db: Session, *, user: User) -> tuple[set[int], set[int], set[int]]:
    if user.role == "super_user":
        return (
            {row.id for row in db.query(ManagedAccount.id).all()},
            {row.id for row in db.query(ManagedNode.id).all()},
            {row.id for row in db.query(ManagedSite.id).all()},
        )

    account_ids, node_ids, site_ids = _get_user_scope_sets(db, user_id=user.id)
    allowed_account_ids = set(account_ids)
    allowed_node_ids = set(node_ids)
    allowed_site_ids = set(site_ids)

    if account_ids:
        account_nodes = db.query(ManagedNode).filter(ManagedNode.account_id.in_(sorted(account_ids))).all()
        allowed_node_ids.update(node.id for node in account_nodes)
        allowed_site_ids.update(
            site.id
            for site in db.query(ManagedSite).filter(ManagedSite.account_id.in_(sorted(account_ids))).all()
        )

    if node_ids:
        allowed_site_ids.update(
            site.id
            for site in db.query(ManagedSite).filter(ManagedSite.node_id.in_(sorted(node_ids))).all()
        )

    effective_links = get_effective_link_permissions(db, user=user)
    if effective_links:
        links = (
            db.query(ManagedLink)
            .filter(ManagedLink.id.in_(list(effective_links.keys())))
            .all()
        )
        allowed_account_ids.update(link.account_id for link in links)
        allowed_node_ids.update(link.node_id for link in links)
        allowed_site_ids.update(link.site_id for link in links)

    return allowed_account_ids, allowed_node_ids, allowed_site_ids


def get_effective_scope_sets(db: Session, *, user: User) -> tuple[set[int], set[int], set[int]]:
    return _get_effective_scope_sets_for_user(db, user=user)


def _validate_scope_assignment_within_parent(
    db: Session,
    *,
    target_user: User,
    account_ids: set[int] | None = None,
    node_ids: set[int] | None = None,
    site_ids: set[int] | None = None,
) -> None:
    if target_user.parent_user_id is None:
        return

    parent = db.query(User).filter(User.id == target_user.parent_user_id).first()
    if parent is None:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="parent user not found")

    allowed_account_ids, allowed_node_ids, allowed_site_ids = _get_effective_scope_sets_for_user(db, user=parent)
    if account_ids is not None and not account_ids.issubset(allowed_account_ids):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="account outside parent scope")
    if node_ids is not None and not node_ids.issubset(allowed_node_ids):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="node outside parent scope")
    if site_ids is not None and not site_ids.issubset(allowed_site_ids):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="site outside parent scope")


def _replace_link_permissions(
    db: Session,
    *,
    actor: User,
    target_user: User,
    link_permissions: list[schemas.LinkPermissionUpdate],
    target_account_ids: set[int],
    target_node_ids: set[int],
    target_site_ids: set[int],
) -> list[UserLinkPermission]:
    db.query(UserLinkPermission).filter(UserLinkPermission.user_id == target_user.id).delete()
    permissions: list[UserLinkPermission] = []
    for item in link_permissions:
        permission = _build_link_permission(
            db,
            actor=actor,
            target_user=target_user,
            link_id=item.link_id,
            can_view=item.can_view,
            settlement_ratio=item.settlement_ratio,
            revenue_share_ratio=item.revenue_share_ratio,
            target_account_ids=target_account_ids,
            target_node_ids=target_node_ids,
            target_site_ids=target_site_ids,
        )
        db.add(permission)
        permissions.append(permission)
    return permissions


def _build_link_permission(
    db: Session,
    *,
    actor: User,
    target_user: User,
    link_id: int,
    can_view: bool,
    settlement_ratio,
    revenue_share_ratio,
    target_account_ids: set[int],
    target_node_ids: set[int],
    target_site_ids: set[int],
) -> UserLinkPermission:
    link = db.query(ManagedLink).filter(ManagedLink.id == link_id).first()
    if link is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="link not found")
    if not _link_matches_scope(
        link,
        account_ids=target_account_ids,
        node_ids=target_node_ids,
        site_ids=target_site_ids,
    ):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="link outside selected scope")

    if target_user.parent_user_id is not None:
        parent = db.query(User).filter(User.id == target_user.parent_user_id).first()
        if parent is None:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="parent user not found")
        parent_effective_links = get_effective_link_permissions(db, user=parent)
        parent_ratios = parent_effective_links.get(link_id)
        if parent_ratios is None:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="link outside parent scope")
        parent_settlement_ratio, parent_share_ratio = parent_ratios
        if settlement_ratio > parent_settlement_ratio or revenue_share_ratio > parent_share_ratio:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="ratio exceeds parent scope")

    if actor.role != "super_user":
        effective_links = get_effective_link_permissions(db, user=actor)
        actor_ratios = effective_links.get(link_id)
        if actor_ratios is None:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="link outside admin scope")
        actor_settlement_ratio, actor_share_ratio = actor_ratios
        if settlement_ratio > actor_settlement_ratio or revenue_share_ratio > actor_share_ratio:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="ratio exceeds admin scope")

    existing = (
        db.query(UserLinkPermission)
        .filter(UserLinkPermission.user_id == target_user.id, UserLinkPermission.link_id == link_id)
        .first()
    )
    if existing is not None:
        existing.can_view = can_view
        existing.settlement_ratio = settlement_ratio
        existing.revenue_share_ratio = revenue_share_ratio
        existing.updated_by = actor.id
        return existing

    return UserLinkPermission(
        user_id=target_user.id,
        link_id=link_id,
        can_view=can_view,
        settlement_ratio=settlement_ratio,
        revenue_share_ratio=revenue_share_ratio,
        created_by=actor.id,
        updated_by=actor.id,
    )


def _build_site_permission(
    db: Session,
    *,
    actor: User,
    target_user: User,
    item: schemas.SitePermissionUpdate,
    target_account_ids: set[int],
    target_node_ids: set[int],
    target_site_ids: set[int],
) -> UserSitePermission:
    site = db.query(ManagedSite).filter(ManagedSite.id == item.site_id).first()
    if site is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="site not found")
    if not _site_matches_scope(
        site,
        account_ids=target_account_ids,
        node_ids=target_node_ids,
        site_ids=target_site_ids,
    ):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="site outside selected scope")

    if target_user.parent_user_id is not None:
        parent = db.query(User).filter(User.id == target_user.parent_user_id).first()
        if parent is None:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="parent user not found")
        parent_limit = _get_effective_site_ratio_limit(db, user=parent, site=site)
        if parent_limit is None:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="site outside parent scope")
        if item.settlement_ratio > parent_limit[0] or item.revenue_share_ratio > parent_limit[1]:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="ratio exceeds parent scope")

    if actor.role != "super_user":
        actor_limit = _get_effective_site_ratio_limit(db, user=actor, site=site)
        if actor_limit is None:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="site outside admin scope")
        if item.settlement_ratio > actor_limit[0] or item.revenue_share_ratio > actor_limit[1]:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="ratio exceeds admin scope")

    return UserSitePermission(
        user_id=target_user.id,
        site_id=item.site_id,
        can_view=item.can_view,
        settlement_ratio=item.settlement_ratio,
        revenue_share_ratio=item.revenue_share_ratio,
    )


def get_permissions(db: Session, *, actor: User, user_id: int) -> schemas.PermissionBundleResponse:
    target_user = users_service.get_user_or_404(db, actor=actor, user_id=user_id)

    return schemas.PermissionBundleResponse(
        account_permissions=[
            row.account_id
            for row in db.query(UserAccountPermission).filter(UserAccountPermission.user_id == target_user.id).all()
        ],
        node_permissions=[
            row.node_id for row in db.query(UserNodePermission).filter(UserNodePermission.user_id == target_user.id).all()
        ],
        app_package_permissions=[
            row.app_package_id
            for row in db.query(UserAppPackagePermission).filter(UserAppPackagePermission.user_id == target_user.id).all()
        ],
        site_permissions=[
            row.site_id for row in db.query(UserSitePermission).filter(UserSitePermission.user_id == target_user.id).all()
        ],
        site_permission_rows=db.query(UserSitePermission).filter(UserSitePermission.user_id == target_user.id).all(),
        link_permissions=db.query(UserLinkPermission).filter(UserLinkPermission.user_id == target_user.id).all(),
    )


def update_permissions(
    db: Session,
    *,
    actor: User,
    user_id: int,
    payload: schemas.PermissionUpdateRequest,
) -> schemas.PermissionBundleResponse:
    target_user = users_service.get_user_or_404(db, actor=actor, user_id=user_id)
    _ensure_actor_can_manage_user(actor, target_user)

    if payload.account_permissions is not None:
        _validate_scope_assignment_within_parent(
            db,
            target_user=target_user,
            account_ids={item.account_id for item in payload.account_permissions},
        )
        _replace_account_permissions(
            db, target_user_id=target_user.id, account_ids=[item.account_id for item in payload.account_permissions]
        )
    if payload.node_permissions is not None:
        _validate_scope_assignment_within_parent(
            db,
            target_user=target_user,
            node_ids={item.node_id for item in payload.node_permissions},
        )
        _replace_node_permissions(
            db, target_user_id=target_user.id, node_ids=[item.node_id for item in payload.node_permissions]
        )
    if payload.app_package_permissions is not None:
        assign_app_package_permissions(
            db,
            actor=actor,
            target_user_id=target_user.id,
            app_package_ids=[item.app_package_id for item in payload.app_package_permissions],
        )
    if payload.site_permissions is not None:
        _validate_scope_assignment_within_parent(
            db,
            target_user=target_user,
            site_ids={item.site_id for item in payload.site_permissions},
        )
        current_account_ids = (
            {item.account_id for item in payload.account_permissions}
            if payload.account_permissions is not None
            else _get_user_scope_sets(db, user_id=target_user.id)[0]
        )
        current_node_ids = (
            {item.node_id for item in payload.node_permissions}
            if payload.node_permissions is not None
            else _get_user_scope_sets(db, user_id=target_user.id)[1]
        )
        current_site_ids = {item.site_id for item in payload.site_permissions}
        _replace_site_permissions(
            db,
            actor=actor,
            target_user=target_user,
            site_permissions=payload.site_permissions,
            target_account_ids=current_account_ids,
            target_node_ids=current_node_ids,
            target_site_ids=current_site_ids,
        )
    if payload.link_permissions is not None:
        current_account_ids, current_node_ids, current_site_ids = _get_user_scope_sets(db, user_id=target_user.id)
        _replace_link_permissions(
            db,
            actor=actor,
            target_user=target_user,
            link_permissions=payload.link_permissions,
            target_account_ids=(
                {item.account_id for item in payload.account_permissions}
                if payload.account_permissions is not None
                else current_account_ids
            ),
            target_node_ids=(
                {item.node_id for item in payload.node_permissions}
                if payload.node_permissions is not None
                else current_node_ids
            ),
            target_site_ids=(
                {item.site_id for item in payload.site_permissions}
                if payload.site_permissions is not None
                else current_site_ids
            ),
        )

    record_audit_log(
        db,
        actor_user_id=actor.id,
        action_type="permissions.update",
        target_type="user",
        target_id=str(target_user.id),
        payload=payload.model_dump(mode="json"),
    )
    db.commit()
    return get_permissions(db, actor=actor, user_id=target_user.id)


def patch_link_permission(
    db: Session,
    *,
    actor: User,
    user_id: int,
    link_id: int,
    payload: schemas.LinkPermissionPatchRequest,
) -> schemas.PermissionBundleResponse:
    target_user = users_service.get_user_or_404(db, actor=actor, user_id=user_id)
    _ensure_actor_can_manage_user(actor, target_user)

    permission = _build_link_permission(
        db,
        actor=actor,
        target_user=target_user,
        link_id=link_id,
        can_view=payload.can_view,
        settlement_ratio=payload.settlement_ratio,
        revenue_share_ratio=payload.revenue_share_ratio,
        target_account_ids=_get_user_scope_sets(db, user_id=target_user.id)[0],
        target_node_ids=_get_user_scope_sets(db, user_id=target_user.id)[1],
        target_site_ids=_get_user_scope_sets(db, user_id=target_user.id)[2],
    )
    db.add(permission)
    record_audit_log(
        db,
        actor_user_id=actor.id,
        action_type="permissions.patch_link",
        target_type="user",
        target_id=str(target_user.id),
        payload={
            "link_id": link_id,
            "can_view": payload.can_view,
            "settlement_ratio": str(payload.settlement_ratio),
            "revenue_share_ratio": str(payload.revenue_share_ratio),
        },
    )
    db.commit()
    return get_permissions(db, actor=actor, user_id=target_user.id)


def patch_site_permission(
    db: Session,
    *,
    actor: User,
    user_id: int,
    site_id: int,
    payload: schemas.SitePermissionPatchRequest,
) -> schemas.PermissionBundleResponse:
    target_user = users_service.get_user_or_404(db, actor=actor, user_id=user_id)
    _ensure_actor_can_manage_user(actor, target_user)

    site = db.query(ManagedSite).filter(ManagedSite.id == site_id).first()
    if site is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="site not found")

    target_account_ids, target_node_ids, target_site_ids = _get_user_scope_sets(db, user_id=target_user.id)
    if not _site_matches_scope(
        site,
        account_ids=target_account_ids,
        node_ids=target_node_ids,
        site_ids=target_site_ids,
    ):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="site outside selected scope")

    if target_user.parent_user_id is not None:
        parent = db.query(User).filter(User.id == target_user.parent_user_id).first()
        if parent is None:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="parent user not found")
        parent_limit = _get_effective_site_ratio_limit(db, user=parent, site=site)
        if parent_limit is None:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="site outside parent scope")
        if payload.settlement_ratio > parent_limit[0] or payload.revenue_share_ratio > parent_limit[1]:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="ratio exceeds parent scope")

    if actor.role != "super_user":
        actor_limit = _get_effective_site_ratio_limit(db, user=actor, site=site)
        if actor_limit is None:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="site outside admin scope")
        if payload.settlement_ratio > actor_limit[0] or payload.revenue_share_ratio > actor_limit[1]:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="ratio exceeds admin scope")

    permission = (
        db.query(UserSitePermission)
        .filter(UserSitePermission.user_id == target_user.id, UserSitePermission.site_id == site_id)
        .first()
    )
    if permission is None:
        permission = UserSitePermission(user_id=target_user.id, site_id=site_id)

    permission.can_view = payload.can_view
    permission.settlement_ratio = payload.settlement_ratio
    permission.revenue_share_ratio = payload.revenue_share_ratio
    db.add(permission)

    record_audit_log(
        db,
        actor_user_id=actor.id,
        action_type="permissions.patch_site",
        target_type="user",
        target_id=str(target_user.id),
        payload={
            "site_id": site_id,
            "can_view": payload.can_view,
            "settlement_ratio": str(payload.settlement_ratio),
            "revenue_share_ratio": str(payload.revenue_share_ratio),
        },
    )
    db.commit()
    return get_permissions(db, actor=actor, user_id=target_user.id)
