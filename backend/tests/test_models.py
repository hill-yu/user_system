from __future__ import annotations

from pathlib import Path
from datetime import date

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect
from sqlalchemy.orm import Session

from app.database import Base, get_db, get_engine, get_session_factory
from app.main import create_app
from app import models as _models  # noqa: F401
from app.models.app_package import AppPackage
from app.models.app_package_site_binding import AppPackageSiteBinding
from app.models.managed_account import ManagedAccount
from app.models.managed_node import ManagedNode
from app.models.managed_site import ManagedSite
from app.models.user import User
from app.models.user_app_package_permission import UserAppPackagePermission


EXPECTED_TABLES = {
    "app_package_site_bindings",
    "app_packages",
    "account_daily_reports",
    "account_daily_dimension_reports",
    "account_hourly_reports",
    "audit_logs",
    "external_resource_mappings",
    "import_batches",
    "import_staging_rows",
    "imported_site_reports",
    "link_daily_reports",
    "managed_accounts",
    "managed_links",
    "managed_nodes",
    "managed_sites",
    "site_daily_reports",
    "site_daily_dimension_reports",
    "site_hourly_reports",
    "sync_job_items",
    "sync_jobs",
    "user_account_permissions",
    "user_app_package_permissions",
    "user_link_permissions",
    "user_node_permissions",
    "user_sessions",
    "user_site_permissions",
    "users",
}


def test_metadata_exposes_phase1_tables() -> None:
    assert EXPECTED_TABLES == set(Base.metadata.tables)


def test_configured_sqlite_database_path_is_absolute() -> None:
    database_url = get_engine().url.render_as_string(hide_password=False)

    assert database_url.startswith("sqlite:///")
    sqlite_path = Path(database_url.removeprefix("sqlite:///"))
    assert sqlite_path.is_absolute()


def test_session_factory_returns_session_and_dependency_closes_it() -> None:
    session_factory = get_session_factory()
    session = session_factory()

    assert isinstance(session, Session)
    assert session.is_active

    dependency = get_db()
    yielded = next(dependency)
    assert isinstance(yielded, Session)

    yielded.close()
    try:
        next(dependency)
    except StopIteration:
        pass

    assert yielded.is_active


def test_create_all_creates_tables() -> None:
    engine = create_engine("sqlite:///:memory:")

    Base.metadata.create_all(engine)

    inspector = inspect(engine)
    assert EXPECTED_TABLES.issubset(set(inspector.get_table_names()))


def test_healthcheck_returns_ok() -> None:
    client = TestClient(create_app())
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_app_package_models_can_be_persisted() -> None:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    session = Session(engine)

    account = ManagedAccount(external_account_key="acct-1", account_name="Account 1", status="active")
    session.add(account)
    session.commit()
    session.refresh(account)

    node = ManagedNode(
        account_id=account.id,
        node_name="node-1",
        report_base_url="https://example.com",
        node_account_key="node-1",
        status="active",
    )
    session.add(node)
    session.commit()
    session.refresh(node)

    site = ManagedSite(account_id=account.id, node_id=node.id, site_name="site-1.com", status="active")
    user = User(username="viewer", password_hash="hashed", role="viewer", status="active")
    app_package = AppPackage(package_name="Package A", package_code="pkg-a", status="active")
    session.add_all([site, user, app_package])
    session.commit()
    session.refresh(site)
    session.refresh(user)
    session.refresh(app_package)

    binding = AppPackageSiteBinding(
        app_package_id=app_package.id,
        site_id=site.id,
        effective_start_date=date(2026, 6, 1),
        effective_end_date=date(2026, 6, 30),
        status="active",
    )
    permission = UserAppPackagePermission(user_id=user.id, app_package_id=app_package.id)
    session.add_all([binding, permission])
    session.commit()

    assert session.query(AppPackage).count() == 1
    assert session.query(AppPackageSiteBinding).count() == 1
    assert session.query(UserAppPackagePermission).count() == 1
