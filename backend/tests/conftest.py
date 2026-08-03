from __future__ import annotations

from collections.abc import Generator
from datetime import date, datetime, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app import models as _models  # noqa: F401
from app.database import Base, get_db
from app.models.app_package import AppPackage
from app.models.app_package_site_binding import AppPackageSiteBinding
from app.models.managed_account import ManagedAccount
from app.models.managed_link import ManagedLink
from app.models.managed_node import ManagedNode
from app.models.managed_site import ManagedSite
from app.main import create_app
from app.models.account_daily_report import AccountDailyReport
from app.models.account_hourly_report import AccountHourlyReport
from app.models.link_daily_report import LinkDailyReport
from app.models.site_daily_report import SiteDailyReport
from app.models.site_hourly_report import SiteHourlyReport
from app.models.user import User
from app.models.user_app_package_permission import UserAppPackagePermission
from app.models.user_link_permission import UserLinkPermission
from app.models.user_site_permission import UserSitePermission


@pytest.fixture()
def client(tmp_path: Path) -> Generator[TestClient, None, None]:
    database_path = tmp_path / "user-system.db"
    engine = create_engine(
        f"sqlite:///{database_path.as_posix()}",
        connect_args={"check_same_thread": False},
    )
    session_factory = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False, class_=Session)
    Base.metadata.create_all(engine)

    app = create_app()

    def override_get_db() -> Generator[Session, None, None]:
        session = session_factory()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()
    engine.dispose()


@pytest.fixture()
def db_session(client: TestClient) -> Session:
    override = client.app.dependency_overrides[get_db]
    session = next(override())
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def seeded_super_user(db_session: Session) -> User:
    from app.auth.security import hash_password

    user = User(
        username="root",
        password_hash=hash_password("secret"),
        role="super_user",
        status="active",
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture()
def seeded_admin_user(db_session: Session, seeded_super_user: User) -> User:
    from app.auth.security import hash_password

    user = User(
        username="admin1",
        password_hash=hash_password("secret"),
        role="admin",
        status="active",
        parent_user_id=seeded_super_user.id,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture()
def seeded_viewer_user(db_session: Session, seeded_admin_user: User) -> User:
    from app.auth.security import hash_password

    user = User(
        username="viewer1",
        password_hash=hash_password("secret"),
        role="viewer",
        status="active",
        parent_user_id=seeded_admin_user.id,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


def _login_headers(client: TestClient, username: str, password: str) -> dict[str, str]:
    response = client.post("/api/v1/auth/login", json={"username": username, "password": password})
    assert response.status_code == 200
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def super_headers(client: TestClient, seeded_super_user: User) -> dict[str, str]:
    return _login_headers(client, "root", "secret")


@pytest.fixture()
def admin_headers(client: TestClient, seeded_admin_user: User) -> dict[str, str]:
    return _login_headers(client, "admin1", "secret")


@pytest.fixture()
def viewer_headers(client: TestClient, seeded_viewer_user: User) -> dict[str, str]:
    return _login_headers(client, "viewer1", "secret")


@pytest.fixture()
def seeded_resources(db_session: Session) -> dict[str, object]:
    account = ManagedAccount(external_account_key="a1", account_name="Account A1", network_code="12345", status="active")
    db_session.add(account)
    db_session.commit()
    db_session.refresh(account)

    node = ManagedNode(
        account_id=account.id,
        node_name="node-a1",
        report_base_url="https://api.example.com",
        node_account_key="a1",
        status="active",
    )
    db_session.add(node)
    db_session.commit()
    db_session.refresh(node)

    site = ManagedSite(account_id=account.id, node_id=node.id, site_name="site-a1.com", status="active")
    db_session.add(site)
    db_session.commit()
    db_session.refresh(site)

    link_a = ManagedLink(
        account_id=account.id,
        node_id=node.id,
        site_id=site.id,
        link_key="link-a",
        link_name="Link A",
        destination_url="https://site-a1.com/a",
        status="active",
    )
    link_b = ManagedLink(
        account_id=account.id,
        node_id=node.id,
        site_id=site.id,
        link_key="link-b",
        link_name="Link B",
        destination_url="https://site-a1.com/b",
        status="active",
    )
    db_session.add_all([link_a, link_b])
    db_session.commit()
    db_session.refresh(link_a)
    db_session.refresh(link_b)

    return {
        "account": account,
        "node": node,
        "site": site,
        "link_a": link_a,
        "link_b": link_b,
    }


@pytest.fixture()
def seeded_secondary_resources(db_session: Session) -> dict[str, object]:
    account = ManagedAccount(external_account_key="a2", account_name="Account A2", network_code="67890", status="active")
    db_session.add(account)
    db_session.commit()
    db_session.refresh(account)

    node = ManagedNode(
        account_id=account.id,
        node_name="node-a2",
        report_base_url="https://api-b.example.com",
        node_account_key="a2",
        status="active",
    )
    db_session.add(node)
    db_session.commit()
    db_session.refresh(node)

    site = ManagedSite(account_id=account.id, node_id=node.id, site_name="site-a2.com", status="active")
    db_session.add(site)
    db_session.commit()
    db_session.refresh(site)

    link = ManagedLink(
        account_id=account.id,
        node_id=node.id,
        site_id=site.id,
        link_key="link-c",
        link_name="Link C",
        destination_url="https://site-a2.com/c",
        status="active",
    )
    db_session.add(link)
    db_session.commit()
    db_session.refresh(link)

    return {
        "account": account,
        "node": node,
        "site": site,
        "link": link,
    }


@pytest.fixture()
def seeded_linkless_resources(db_session: Session) -> dict[str, object]:
    account = ManagedAccount(external_account_key="a3", account_name="Account A3", network_code="99999", status="active")
    db_session.add(account)
    db_session.commit()
    db_session.refresh(account)

    node = ManagedNode(
        account_id=account.id,
        node_name="node-a3",
        report_base_url="https://api-c.example.com",
        node_account_key="a3",
        status="active",
    )
    db_session.add(node)
    db_session.commit()
    db_session.refresh(node)

    site = ManagedSite(account_id=account.id, node_id=node.id, site_name="site-a3.com", status="active")
    db_session.add(site)
    db_session.commit()
    db_session.refresh(site)

    return {
        "account": account,
        "node": node,
        "site": site,
    }


@pytest.fixture()
def seeded_app_packages(
    db_session: Session,
    seeded_resources: dict[str, object],
    seeded_secondary_resources: dict[str, object],
) -> dict[str, object]:
    package_a = AppPackage(package_name="Package A", package_code="pkg-a", status="active", is_active=True)
    package_b = AppPackage(package_name="Package B", package_code="pkg-b", status="active", is_active=True)
    db_session.add_all([package_a, package_b])
    db_session.commit()
    db_session.refresh(package_a)
    db_session.refresh(package_b)

    binding_a = AppPackageSiteBinding(
        app_package_id=package_a.id,
        site_id=seeded_resources["site"].id,
        effective_start_date=date(2026, 5, 1),
        effective_end_date=None,
        status="active",
    )
    binding_b = AppPackageSiteBinding(
        app_package_id=package_b.id,
        site_id=seeded_secondary_resources["site"].id,
        effective_start_date=date(2026, 5, 1),
        effective_end_date=None,
        status="active",
    )
    db_session.add_all([binding_a, binding_b])
    db_session.commit()
    db_session.refresh(binding_a)
    db_session.refresh(binding_b)

    return {
        "package_a": package_a,
        "package_b": package_b,
        "binding_a": binding_a,
        "binding_b": binding_b,
    }


@pytest.fixture()
def seeded_admin_app_package_permission(
    db_session: Session,
    seeded_admin_user: User,
    seeded_app_packages: dict[str, object],
) -> UserAppPackagePermission:
    permission = UserAppPackagePermission(
        user_id=seeded_admin_user.id,
        app_package_id=seeded_app_packages["package_a"].id,
    )
    db_session.add(permission)
    db_session.commit()
    db_session.refresh(permission)
    return permission


@pytest.fixture()
def seeded_viewer_app_package_permission(
    db_session: Session,
    seeded_viewer_user: User,
    seeded_admin_app_package_permission: UserAppPackagePermission,
    seeded_app_packages: dict[str, object],
) -> UserAppPackagePermission:
    permission = UserAppPackagePermission(
        user_id=seeded_viewer_user.id,
        app_package_id=seeded_app_packages["package_a"].id,
    )
    db_session.add(permission)
    db_session.commit()
    db_session.refresh(permission)
    return permission


@pytest.fixture()
def seeded_admin_scope(db_session: Session, seeded_admin_user: User, seeded_resources: dict[str, object]) -> UserLinkPermission:
    permission = UserLinkPermission(
        user_id=seeded_admin_user.id,
        link_id=seeded_resources["link_a"].id,
        can_view=True,
        settlement_ratio="1.0000",
        revenue_share_ratio="1.0000",
        created_by=seeded_admin_user.id,
        updated_by=seeded_admin_user.id,
    )
    db_session.add(permission)
    db_session.commit()
    db_session.refresh(permission)
    return permission


@pytest.fixture()
def seeded_viewer_link_permission(
    db_session: Session, seeded_viewer_user: User, seeded_admin_scope: UserLinkPermission, seeded_resources: dict[str, object]
) -> UserLinkPermission:
    permission = UserLinkPermission(
        user_id=seeded_viewer_user.id,
        link_id=seeded_resources["link_a"].id,
        can_view=True,
        settlement_ratio="0.8500",
        revenue_share_ratio="0.6000",
        created_by=seeded_viewer_user.parent_user_id,
        updated_by=seeded_viewer_user.parent_user_id,
    )
    db_session.add(permission)
    db_session.commit()
    db_session.refresh(permission)
    return permission


@pytest.fixture()
def seeded_admin_site_permission(
    db_session: Session, seeded_admin_user: User, seeded_resources: dict[str, object]
) -> UserSitePermission:
    permission = UserSitePermission(
        user_id=seeded_admin_user.id,
        site_id=seeded_resources["site"].id,
        can_view=True,
        settlement_ratio="1.0000",
        revenue_share_ratio="1.0000",
    )
    db_session.add(permission)
    db_session.commit()
    db_session.refresh(permission)
    return permission


@pytest.fixture()
def seeded_viewer_site_permission(
    db_session: Session,
    seeded_viewer_user: User,
    seeded_admin_site_permission: UserSitePermission,
    seeded_resources: dict[str, object],
) -> UserSitePermission:
    permission = UserSitePermission(
        user_id=seeded_viewer_user.id,
        site_id=seeded_resources["site"].id,
        can_view=True,
        settlement_ratio="0.8500",
        revenue_share_ratio="0.6000",
    )
    db_session.add(permission)
    db_session.commit()
    db_session.refresh(permission)
    return permission


@pytest.fixture()
def seeded_report_rows(db_session: Session, seeded_resources: dict[str, object]) -> None:
    account = seeded_resources["account"]
    node = seeded_resources["node"]
    site = seeded_resources["site"]
    link_a = seeded_resources["link_a"]
    link_b = seeded_resources["link_b"]

    db_session.add(
        AccountDailyReport(
            account_id=account.id,
            report_date=date(2026, 5, 14),
            requests=180,
            responses_served=150,
            impressions=1500,
            clicks=15,
            revenue="150.000000",
            ecpm="100.000000",
            source_run_id=700,
        )
    )
    db_session.add(
        AccountHourlyReport(
            account_id=account.id,
            report_time_utc=datetime(2026, 5, 14, 0, 0, tzinfo=timezone.utc),
            source_timezone="UTC",
            currency="USD",
            ad_country_code="US",
            ad_country_name="United States",
            ad_slot_id="slot-a",
            ad_slot_name="Slot A",
            requests=180,
            responses_served=150,
            impressions=1500,
            clicks=15,
            revenue="150.000000",
            ecpm="100.000000",
            source_run_id=700,
        )
    )
    db_session.add(
        SiteDailyReport(
            is_finalized=True,
            account_id=account.id,
            node_id=node.id,
            site_id=site.id,
            report_date=date(2026, 5, 14),
            requests=180,
            responses_served=150,
            impressions=1500,
            clicks=15,
            revenue="150.000000",
            ecpm="100.000000",
            source_run_id=700,
        )
    )
    db_session.add(
        SiteHourlyReport(
            account_id=account.id,
            node_id=node.id,
            site_id=site.id,
            report_time_utc=datetime(2026, 5, 14, 0, 0, tzinfo=timezone.utc),
            source_timezone="UTC",
            currency="USD",
            ad_country_code="US",
            ad_country_name="United States",
            ad_slot_id="slot-a",
            ad_slot_name="Slot A",
            requests=180,
            responses_served=150,
            impressions=1500,
            clicks=15,
            revenue="150.000000",
            ecpm="100.000000",
            source_run_id=700,
        )
    )
    db_session.add_all(
        [
            LinkDailyReport(
                account_id=account.id,
                node_id=node.id,
                site_id=site.id,
                link_id=link_a.id,
                report_date=date(2026, 5, 14),
                responses_served=100,
                impressions=1000,
                clicks=10,
                revenue="100.000000",
                ecpm="100.000000",
                source_run_id=700,
            ),
            LinkDailyReport(
                account_id=account.id,
                node_id=node.id,
                site_id=site.id,
                link_id=link_b.id,
                report_date=date(2026, 5, 14),
                responses_served=50,
                impressions=500,
                clicks=5,
                revenue="50.000000",
                ecpm="100.000000",
                source_run_id=700,
            ),
        ]
    )
    db_session.commit()


@pytest.fixture()
def seeded_timezone_hourly_rows(db_session: Session, seeded_resources: dict[str, object]) -> None:
    account = seeded_resources["account"]
    node = seeded_resources["node"]
    site = seeded_resources["site"]
    account.default_display_timezone = "America/Los_Angeles"
    db_session.add(account)
    db_session.add_all(
        [
            AccountHourlyReport(
                account_id=account.id,
                report_time_utc=datetime(2026, 5, 13, 6, 0, tzinfo=timezone.utc),
                source_timezone="UTC",
                currency="USD",
                ad_country_code="US",
                ad_country_name="United States",
                ad_slot_id="slot-0",
                ad_slot_name="Slot 0",
                requests=0,
                responses_served=0,
                impressions=0,
                clicks=0,
                revenue="0.000000",
                ecpm="0.000000",
                source_run_id=799,
            ),
            AccountHourlyReport(
                account_id=account.id,
                report_time_utc=datetime(2026, 5, 14, 6, 0, tzinfo=timezone.utc),
                source_timezone="UTC",
                currency="USD",
                ad_country_code="US",
                ad_country_name="United States",
                ad_slot_id="slot-1",
                ad_slot_name="Slot 1",
                requests=12,
                responses_served=10,
                impressions=100,
                clicks=1,
                revenue="12.000000",
                ecpm="120.000000",
                source_run_id=800,
            ),
            AccountHourlyReport(
                account_id=account.id,
                report_time_utc=datetime(2026, 5, 14, 8, 0, tzinfo=timezone.utc),
                source_timezone="UTC",
                currency="USD",
                ad_country_code="US",
                ad_country_name="United States",
                ad_slot_id="slot-1",
                ad_slot_name="Slot 1",
                requests=24,
                responses_served=20,
                impressions=200,
                clicks=2,
                revenue="30.000000",
                ecpm="150.000000",
                source_run_id=800,
            ),
            AccountHourlyReport(
                account_id=account.id,
                report_time_utc=datetime(2026, 5, 15, 8, 0, tzinfo=timezone.utc),
                source_timezone="UTC",
                currency="USD",
                ad_country_code="US",
                ad_country_name="United States",
                ad_slot_id="slot-2",
                ad_slot_name="Slot 2",
                requests=0,
                responses_served=0,
                impressions=0,
                clicks=0,
                revenue="0.000000",
                ecpm="0.000000",
                source_run_id=801,
            ),
            SiteHourlyReport(
                account_id=account.id,
                node_id=node.id,
                site_id=site.id,
                report_time_utc=datetime(2026, 5, 13, 6, 0, tzinfo=timezone.utc),
                source_timezone="UTC",
                currency="USD",
                ad_country_code="US",
                ad_country_name="United States",
                ad_slot_id="slot-0",
                ad_slot_name="Slot 0",
                requests=0,
                responses_served=0,
                impressions=0,
                clicks=0,
                revenue="0.000000",
                ecpm="0.000000",
                source_run_id=799,
            ),
            SiteHourlyReport(
                account_id=account.id,
                node_id=node.id,
                site_id=site.id,
                report_time_utc=datetime(2026, 5, 14, 6, 0, tzinfo=timezone.utc),
                source_timezone="UTC",
                currency="USD",
                ad_country_code="US",
                ad_country_name="United States",
                ad_slot_id="slot-1",
                ad_slot_name="Slot 1",
                requests=12,
                responses_served=10,
                impressions=100,
                clicks=1,
                revenue="12.000000",
                ecpm="120.000000",
                source_run_id=800,
            ),
            SiteHourlyReport(
                account_id=account.id,
                node_id=node.id,
                site_id=site.id,
                report_time_utc=datetime(2026, 5, 14, 8, 0, tzinfo=timezone.utc),
                source_timezone="UTC",
                currency="USD",
                ad_country_code="US",
                ad_country_name="United States",
                ad_slot_id="slot-1",
                ad_slot_name="Slot 1",
                requests=24,
                responses_served=20,
                impressions=200,
                clicks=2,
                revenue="30.000000",
                ecpm="150.000000",
                source_run_id=800,
            ),
            SiteHourlyReport(
                account_id=account.id,
                node_id=node.id,
                site_id=site.id,
                report_time_utc=datetime(2026, 5, 15, 8, 0, tzinfo=timezone.utc),
                source_timezone="UTC",
                currency="USD",
                ad_country_code="US",
                ad_country_name="United States",
                ad_slot_id="slot-2",
                ad_slot_name="Slot 2",
                requests=0,
                responses_served=0,
                impressions=0,
                clicks=0,
                revenue="0.000000",
                ecpm="0.000000",
                source_run_id=801,
            ),
        ]
    )
    db_session.commit()


@pytest.fixture()
def seeded_scope_only_report_rows(db_session: Session, seeded_linkless_resources: dict[str, object]) -> None:
    account = seeded_linkless_resources["account"]
    node = seeded_linkless_resources["node"]
    site = seeded_linkless_resources["site"]

    db_session.add(
        AccountDailyReport(
            account_id=account.id,
            report_date=date(2026, 5, 15),
            requests=96,
            responses_served=80,
            impressions=800,
            clicks=8,
            revenue="88.000000",
            ecpm="110.000000",
            source_run_id=701,
        )
    )
    db_session.add(
        SiteDailyReport(
            is_finalized=True,
            account_id=account.id,
            node_id=node.id,
            site_id=site.id,
            report_date=date(2026, 5, 15),
            requests=96,
            responses_served=80,
            impressions=800,
            clicks=8,
            revenue="88.000000",
            ecpm="110.000000",
            source_run_id=701,
        )
    )
    db_session.commit()
