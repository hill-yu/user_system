# User System Permissions And Sync Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a fully separate user system that syncs raw resources and reports from the mid-platform, stores them in its own database, and serves role-aware account/site/link reports with hierarchical permissions and link-level revenue ratios.

**Architecture:** Extend the existing mid-platform so it can export resource and link-level report data, then add a new `user_system` service stack with its own backend, frontend, and database. Keep mid-platform data immutable and compute permission-filtered, ratio-adjusted views only inside the user-system query path.

**Tech Stack:** Existing FastAPI + SQLAlchemy + Alembic patterns for backend services, React + TypeScript + Vite for frontend, SQLite/Postgres-compatible ORM design, httpx for sync pulls, pytest and vitest for verification.

---

## File Structure

### Existing Mid-Platform Files To Modify

- `D:/code/adx-account-isolated-collector/backend/app/collectors/schemas.py`
  - Add sync-source schemas for resources and link-daily reports.
- `D:/code/adx-account-isolated-collector/backend/app/collectors/service.py`
  - Add resource listing and link-daily report generation logic.
- `D:/code/adx-account-isolated-collector/backend/app/collectors/router.py`
  - Expose the new mid-platform sync-source endpoints.
- `D:/code/adx-account-isolated-collector/backend/app/models/account.py`
  - Add relationships if needed for link resources.
- `D:/code/adx-account-isolated-collector/backend/app/models/site_daily_report.py`
  - Reuse existing `url_id` semantics as the upstream link key.
- `D:/code/adx-account-isolated-collector/backend/tests/test_collector_router.py`
  - Add resource and link-daily API tests.

### New User-System Backend Files

- `D:/code/adx-account-isolated-collector/user_system/backend/app/main.py`
- `D:/code/adx-account-isolated-collector/user_system/backend/app/config.py`
- `D:/code/adx-account-isolated-collector/user_system/backend/app/database.py`
- `D:/code/adx-account-isolated-collector/user_system/backend/app/models/__init__.py`
- `D:/code/adx-account-isolated-collector/user_system/backend/app/models/user.py`
- `D:/code/adx-account-isolated-collector/user_system/backend/app/models/user_session.py`
- `D:/code/adx-account-isolated-collector/user_system/backend/app/models/managed_account.py`
- `D:/code/adx-account-isolated-collector/user_system/backend/app/models/managed_node.py`
- `D:/code/adx-account-isolated-collector/user_system/backend/app/models/managed_site.py`
- `D:/code/adx-account-isolated-collector/user_system/backend/app/models/managed_link.py`
- `D:/code/adx-account-isolated-collector/user_system/backend/app/models/user_account_permission.py`
- `D:/code/adx-account-isolated-collector/user_system/backend/app/models/user_node_permission.py`
- `D:/code/adx-account-isolated-collector/user_system/backend/app/models/user_site_permission.py`
- `D:/code/adx-account-isolated-collector/user_system/backend/app/models/user_link_permission.py`
- `D:/code/adx-account-isolated-collector/user_system/backend/app/models/account_daily_report.py`
- `D:/code/adx-account-isolated-collector/user_system/backend/app/models/site_daily_report.py`
- `D:/code/adx-account-isolated-collector/user_system/backend/app/models/link_daily_report.py`
- `D:/code/adx-account-isolated-collector/user_system/backend/app/models/sync_job.py`
- `D:/code/adx-account-isolated-collector/user_system/backend/app/models/sync_job_item.py`
- `D:/code/adx-account-isolated-collector/user_system/backend/app/models/audit_log.py`
- `D:/code/adx-account-isolated-collector/user_system/backend/app/auth/security.py`
- `D:/code/adx-account-isolated-collector/user_system/backend/app/auth/dependencies.py`
- `D:/code/adx-account-isolated-collector/user_system/backend/app/auth/router.py`
- `D:/code/adx-account-isolated-collector/user_system/backend/app/users/schemas.py`
- `D:/code/adx-account-isolated-collector/user_system/backend/app/users/service.py`
- `D:/code/adx-account-isolated-collector/user_system/backend/app/users/router.py`
- `D:/code/adx-account-isolated-collector/user_system/backend/app/permissions/schemas.py`
- `D:/code/adx-account-isolated-collector/user_system/backend/app/permissions/service.py`
- `D:/code/adx-account-isolated-collector/user_system/backend/app/permissions/router.py`
- `D:/code/adx-account-isolated-collector/user_system/backend/app/sync/schemas.py`
- `D:/code/adx-account-isolated-collector/user_system/backend/app/sync/service.py`
- `D:/code/adx-account-isolated-collector/user_system/backend/app/sync/router.py`
- `D:/code/adx-account-isolated-collector/user_system/backend/app/reports/schemas.py`
- `D:/code/adx-account-isolated-collector/user_system/backend/app/reports/service.py`
- `D:/code/adx-account-isolated-collector/user_system/backend/app/reports/router.py`
- `D:/code/adx-account-isolated-collector/user_system/backend/app/audit/router.py`
- `D:/code/adx-account-isolated-collector/user_system/backend/alembic.ini`
- `D:/code/adx-account-isolated-collector/user_system/backend/alembic/env.py`
- `D:/code/adx-account-isolated-collector/user_system/backend/alembic/versions/20260610_0001_initial_user_system_schema.py`
- `D:/code/adx-account-isolated-collector/user_system/backend/requirements.txt`

### New User-System Backend Tests

- `D:/code/adx-account-isolated-collector/user_system/backend/tests/conftest.py`
- `D:/code/adx-account-isolated-collector/user_system/backend/tests/test_auth_router.py`
- `D:/code/adx-account-isolated-collector/user_system/backend/tests/test_user_router.py`
- `D:/code/adx-account-isolated-collector/user_system/backend/tests/test_permission_router.py`
- `D:/code/adx-account-isolated-collector/user_system/backend/tests/test_sync_service.py`
- `D:/code/adx-account-isolated-collector/user_system/backend/tests/test_report_service.py`
- `D:/code/adx-account-isolated-collector/user_system/backend/tests/test_audit_router.py`

### New User-System Frontend Files

- `D:/code/adx-account-isolated-collector/user_system/frontend/package.json`
- `D:/code/adx-account-isolated-collector/user_system/frontend/vite.config.ts`
- `D:/code/adx-account-isolated-collector/user_system/frontend/src/main.tsx`
- `D:/code/adx-account-isolated-collector/user_system/frontend/src/App.tsx`
- `D:/code/adx-account-isolated-collector/user_system/frontend/src/lib/api.ts`
- `D:/code/adx-account-isolated-collector/user_system/frontend/src/types/api.ts`
- `D:/code/adx-account-isolated-collector/user_system/frontend/src/components/layout/AppShell.tsx`
- `D:/code/adx-account-isolated-collector/user_system/frontend/src/pages/LoginPage.tsx`
- `D:/code/adx-account-isolated-collector/user_system/frontend/src/pages/DashboardPage.tsx`
- `D:/code/adx-account-isolated-collector/user_system/frontend/src/pages/UsersPage.tsx`
- `D:/code/adx-account-isolated-collector/user_system/frontend/src/pages/PermissionsPage.tsx`
- `D:/code/adx-account-isolated-collector/user_system/frontend/src/pages/SyncJobsPage.tsx`
- `D:/code/adx-account-isolated-collector/user_system/frontend/src/pages/AuditLogsPage.tsx`
- `D:/code/adx-account-isolated-collector/user_system/frontend/src/pages/AccountReportsPage.tsx`
- `D:/code/adx-account-isolated-collector/user_system/frontend/src/pages/SiteReportsPage.tsx`
- `D:/code/adx-account-isolated-collector/user_system/frontend/src/pages/LinkReportsPage.tsx`
- `D:/code/adx-account-isolated-collector/user_system/frontend/src/features/users/*.tsx`
- `D:/code/adx-account-isolated-collector/user_system/frontend/src/features/permissions/*.tsx`
- `D:/code/adx-account-isolated-collector/user_system/frontend/src/features/reports/*.tsx`
- `D:/code/adx-account-isolated-collector/user_system/frontend/src/features/sync/*.tsx`
- `D:/code/adx-account-isolated-collector/user_system/frontend/src/__tests__/*.test.tsx`

### Deployment And Docs

- `D:/code/adx-account-isolated-collector/deploy/user_system/docker-compose.yml`
- `D:/code/adx-account-isolated-collector/deploy/user_system/backend.Dockerfile`
- `D:/code/adx-account-isolated-collector/deploy/user_system/frontend.Dockerfile`
- `D:/code/adx-account-isolated-collector/deploy/user_system/README.md`
- `D:/code/adx-account-isolated-collector/docs/operator-notes.md`

---

### Task 1: Extend Mid-Platform Sync-Source APIs

**Files:**
- Modify: `D:/code/adx-account-isolated-collector/backend/app/collectors/schemas.py`
- Modify: `D:/code/adx-account-isolated-collector/backend/app/collectors/service.py`
- Modify: `D:/code/adx-account-isolated-collector/backend/app/collectors/router.py`
- Test: `D:/code/adx-account-isolated-collector/backend/tests/test_collector_router.py`

- [ ] **Step 1: Write the failing mid-platform tests**

```python
def test_operator_can_list_mid_platform_resource_links(client: TestClient) -> None:
    response = client.get("/api/v1/operator/mid-platform/resources/links")
    assert response.status_code == 200
    assert response.json()["items"][0]["link_key"] == "url-1"


def test_operator_can_generate_remote_link_daily_report(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    response = client.get(
        "/api/v1/operator/mid-platform/reports/link-daily",
        params={"report_date": "2026-05-14"},
    )
    assert response.status_code == 200
    assert response.json()["items"][0]["link_key"] == "url-1"
    assert response.json()["items"][0]["revenue"] == "12.500000"
```

- [ ] **Step 2: Run the target tests to verify they fail**

Run:

```bash
cd D:/code/adx-account-isolated-collector/backend
python -m pytest tests/test_collector_router.py -k "resource_links or link_daily" -q
```

Expected:

- `404 Not Found` for missing routes
- or schema/service import failures for missing types

- [ ] **Step 3: Add schemas and route contracts**

Add schemas like:

```python
class MidPlatformLinkResource(BaseModel):
    account_key: str
    node_account_key: str
    site_name: str
    link_key: str
    link_name: str
    destination_url: str | None = None
    status: str


class MidPlatformLinkDailyRow(BaseModel):
    account_key: str
    node_account_key: str
    site_name: str
    link_key: str
    report_date: date
    responses_served: int
    impressions: int
    clicks: int
    revenue: Decimal
    ecpm: Decimal
    source_run_id: int | None = None
```

- [ ] **Step 4: Implement minimal service methods**

In `backend/app/collectors/service.py`, add methods shaped like:

```python
def list_mid_platform_link_resources(db: Session) -> list[schemas.MidPlatformLinkResource]:
    rows = db.query(
        Account.key.label("account_key"),
        CollectorInstance.report_account_key.label("node_account_key"),
        SiteDailyReport.url.label("site_name"),
        SiteDailyReport.url_id.label("link_key"),
    ).join(Account, Account.id == SiteDailyReport.account_id).outerjoin(
        CollectorInstance, CollectorInstance.account_id == Account.id
    ).distinct().all()
    return [
        schemas.MidPlatformLinkResource(
            account_key=row.account_key,
            node_account_key=row.node_account_key or row.account_key,
            site_name=row.site_name or row.link_key,
            link_key=row.link_key,
            link_name=row.link_key,
            destination_url=None,
            status="active",
        )
        for row in rows
    ]
```

and

```python
def list_mid_platform_link_daily_report(
    db: Session,
    *,
    report_date: date,
    account_id: int | None = None,
) -> schemas.MidPlatformLinkDailyReportResponse:
    # reuse current stored raw rows and treat url_id as the upstream link key
```

- [ ] **Step 5: Add router endpoints**

Expose:

```python
@router.get("/operator/mid-platform/resources/links", response_model=schemas.MidPlatformLinkResourceListResponse)
def list_mid_platform_link_resources(...):
    ...


@router.get("/operator/mid-platform/reports/link-daily", response_model=schemas.MidPlatformLinkDailyReportResponse)
def list_mid_platform_link_daily_report(...):
    ...
```

- [ ] **Step 6: Run backend tests**

Run:

```bash
cd D:/code/adx-account-isolated-collector/backend
python -m pytest tests/test_collector_router.py -q
```

Expected:

- PASS for existing tests
- PASS for new resource and `link-daily` tests

- [ ] **Step 7: Commit**

```bash
git add backend/app/collectors/schemas.py backend/app/collectors/service.py backend/app/collectors/router.py backend/tests/test_collector_router.py
git commit -m "feat: add mid-platform link sync-source APIs"
```

### Task 2: Scaffold The Separate User-System Backend

**Files:**
- Create: `D:/code/adx-account-isolated-collector/user_system/backend/app/main.py`
- Create: `D:/code/adx-account-isolated-collector/user_system/backend/app/config.py`
- Create: `D:/code/adx-account-isolated-collector/user_system/backend/app/database.py`
- Create: `D:/code/adx-account-isolated-collector/user_system/backend/requirements.txt`
- Test: `D:/code/adx-account-isolated-collector/user_system/backend/tests/conftest.py`

- [ ] **Step 1: Write a failing backend health test**

```python
def test_health_endpoint(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
```

- [ ] **Step 2: Run the test to verify it fails**

Run:

```bash
cd D:/code/adx-account-isolated-collector/user_system/backend
python -m pytest tests/test_health.py -q
```

Expected:

- import or file-not-found failure because the service does not exist yet

- [ ] **Step 3: Create the minimal backend app**

```python
# user_system/backend/app/main.py
from fastapi import FastAPI

app = FastAPI(title="ADX User System")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
```

```python
# user_system/backend/app/config.py
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    app_name: str = "adx-user-system"
    database_url: str = "sqlite:///./user_system.db"
    secret_key: str = "change-me"
    mid_platform_base_url: str = "http://127.0.0.1:8000"
```

- [ ] **Step 4: Add backend dependencies**

```text
fastapi>=0.111,<1.0
uvicorn>=0.30,<1.0
sqlalchemy>=2.0,<3.0
alembic>=1.13,<2.0
pydantic-settings>=2.3,<3.0
httpx>=0.27,<1.0
python-jose[cryptography]>=3.3,<4.0
passlib[bcrypt]>=1.7,<2.0
pytest>=8.0,<9.0
```

- [ ] **Step 5: Run the minimal backend tests**

Run:

```bash
cd D:/code/adx-account-isolated-collector/user_system/backend
python -m pytest tests -q
```

Expected:

- health test passes

- [ ] **Step 6: Commit**

```bash
git add user_system/backend
git commit -m "feat: scaffold user system backend"
```

### Task 3: Add User-System Database Models And Migration

**Files:**
- Create: `D:/code/adx-account-isolated-collector/user_system/backend/app/models/*.py`
- Create: `D:/code/adx-account-isolated-collector/user_system/backend/alembic/versions/20260610_0001_initial_user_system_schema.py`
- Test: `D:/code/adx-account-isolated-collector/user_system/backend/tests/test_models.py`

- [ ] **Step 1: Write failing model tests**

```python
def test_metadata_contains_required_tables() -> None:
    assert "users" in Base.metadata.tables
    assert "managed_links" in Base.metadata.tables
    assert "user_link_permissions" in Base.metadata.tables
    assert "link_daily_reports" in Base.metadata.tables
    assert "sync_jobs" in Base.metadata.tables
```

- [ ] **Step 2: Run the model test to verify it fails**

Run:

```bash
cd D:/code/adx-account-isolated-collector/user_system/backend
python -m pytest tests/test_models.py -q
```

Expected:

- failure because model modules do not exist yet

- [ ] **Step 3: Add the ORM models**

Use SQLAlchemy 2 style. Representative example:

```python
class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="active")
    parent_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
```

```python
class UserLinkPermission(Base):
    __tablename__ = "user_link_permissions"
    __table_args__ = (UniqueConstraint("user_id", "link_id", name="uq_user_link_permissions_user_link"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    link_id: Mapped[int] = mapped_column(ForeignKey("managed_links.id"), nullable=False)
    can_view: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    settlement_ratio: Mapped[Decimal] = mapped_column(Numeric(10, 4), nullable=False, default=Decimal("1.0000"))
    revenue_share_ratio: Mapped[Decimal] = mapped_column(Numeric(10, 4), nullable=False, default=Decimal("1.0000"))
```

- [ ] **Step 4: Create the initial migration**

The migration must create:

- users
- user_sessions
- managed_accounts
- managed_nodes
- managed_sites
- managed_links
- user_account_permissions
- user_node_permissions
- user_site_permissions
- user_link_permissions
- account_daily_reports
- site_daily_reports
- link_daily_reports
- sync_jobs
- sync_job_items
- audit_logs

- [ ] **Step 5: Run migration and model tests**

Run:

```bash
cd D:/code/adx-account-isolated-collector/user_system/backend
python -m pytest tests/test_models.py -q
```

Expected:

- model metadata test passes

- [ ] **Step 6: Commit**

```bash
git add user_system/backend/app/models user_system/backend/alembic user_system/backend/tests/test_models.py
git commit -m "feat: add user system schema models"
```

### Task 4: Implement Auth And Hierarchical User Management

**Files:**
- Create: `D:/code/adx-account-isolated-collector/user_system/backend/app/auth/security.py`
- Create: `D:/code/adx-account-isolated-collector/user_system/backend/app/auth/dependencies.py`
- Create: `D:/code/adx-account-isolated-collector/user_system/backend/app/auth/router.py`
- Create: `D:/code/adx-account-isolated-collector/user_system/backend/app/users/schemas.py`
- Create: `D:/code/adx-account-isolated-collector/user_system/backend/app/users/service.py`
- Create: `D:/code/adx-account-isolated-collector/user_system/backend/app/users/router.py`
- Test: `D:/code/adx-account-isolated-collector/user_system/backend/tests/test_auth_router.py`
- Test: `D:/code/adx-account-isolated-collector/user_system/backend/tests/test_user_router.py`

- [ ] **Step 1: Write failing auth and user tests**

```python
def test_super_user_can_login(client: TestClient, seeded_super_user: User) -> None:
    response = client.post("/api/v1/auth/login", json={"username": "root", "password": "secret"})
    assert response.status_code == 200
    assert response.json()["role"] == "super_user"


def test_admin_cannot_create_admin(client: TestClient, admin_headers: dict[str, str]) -> None:
    response = client.post(
        "/api/v1/users",
        headers=admin_headers,
        json={"username": "bad-admin", "role": "admin", "password": "secret"},
    )
    assert response.status_code == 403
```

- [ ] **Step 2: Run the tests to verify they fail**

Run:

```bash
cd D:/code/adx-account-isolated-collector/user_system/backend
python -m pytest tests/test_auth_router.py tests/test_user_router.py -q
```

Expected:

- route-not-found and import failures

- [ ] **Step 3: Add auth helpers**

Implement password and token helpers like:

```python
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    return pwd_context.verify(password, password_hash)
```

and JWT/session parsing helpers in `dependencies.py`.

- [ ] **Step 4: Implement auth endpoints**

Provide:

```python
@router.post("/api/v1/auth/login")
def login(...): ...


@router.get("/api/v1/auth/me")
def me(...): ...
```

Return at least:

```python
{"id": user.id, "username": user.username, "role": user.role, "status": user.status, "parent_user_id": user.parent_user_id}
```

- [ ] **Step 5: Implement user-management rules**

In `users/service.py`, enforce:

```python
if actor.role == "admin" and payload.role != "viewer":
    raise HTTPException(status_code=403, detail="admin can only create viewer users")
```

and:

```python
if actor.role == "admin" and payload.parent_user_id != actor.id:
    raise HTTPException(status_code=403, detail="admin can only attach viewers to itself")
```

- [ ] **Step 6: Run user/auth tests**

Run:

```bash
cd D:/code/adx-account-isolated-collector/user_system/backend
python -m pytest tests/test_auth_router.py tests/test_user_router.py -q
```

Expected:

- PASS for login
- PASS for `super_user` create rules
- PASS for `admin` restricted-management rules

- [ ] **Step 7: Commit**

```bash
git add user_system/backend/app/auth user_system/backend/app/users user_system/backend/tests/test_auth_router.py user_system/backend/tests/test_user_router.py
git commit -m "feat: add user auth and hierarchy management"
```

### Task 5: Implement Permission And Ratio Management

**Files:**
- Create: `D:/code/adx-account-isolated-collector/user_system/backend/app/permissions/schemas.py`
- Create: `D:/code/adx-account-isolated-collector/user_system/backend/app/permissions/service.py`
- Create: `D:/code/adx-account-isolated-collector/user_system/backend/app/permissions/router.py`
- Test: `D:/code/adx-account-isolated-collector/user_system/backend/tests/test_permission_router.py`

- [ ] **Step 1: Write failing permission tests**

```python
def test_super_user_can_update_link_permissions(client: TestClient, super_headers: dict[str, str]) -> None:
    response = client.put(
        "/api/v1/users/2/permissions",
        headers=super_headers,
        json={
            "link_permissions": [
                {"link_id": 10, "can_view": True, "settlement_ratio": "0.8500", "revenue_share_ratio": "0.6000"}
            ]
        },
    )
    assert response.status_code == 200


def test_admin_cannot_assign_link_outside_scope(client: TestClient, admin_headers: dict[str, str]) -> None:
    response = client.put(
        "/api/v1/users/3/permissions",
        headers=admin_headers,
        json={"link_permissions": [{"link_id": 99, "can_view": True, "settlement_ratio": "1.0000", "revenue_share_ratio": "1.0000"}]},
    )
    assert response.status_code == 403
```

- [ ] **Step 2: Run the tests to verify they fail**

Run:

```bash
cd D:/code/adx-account-isolated-collector/user_system/backend
python -m pytest tests/test_permission_router.py -q
```

Expected:

- route-not-found or service-not-found failure

- [ ] **Step 3: Define permission payloads**

Representative schema:

```python
class LinkPermissionUpdate(BaseModel):
    link_id: int
    can_view: bool = True
    settlement_ratio: Decimal
    revenue_share_ratio: Decimal
```

- [ ] **Step 4: Implement scope enforcement**

In `permissions/service.py`, compute:

```python
def ensure_actor_can_manage_link(actor: User, target_user: User, link_id: int, db: Session) -> None:
    if actor.role == "super_user":
        return
    if actor.role != "admin" or target_user.parent_user_id != actor.id:
        raise HTTPException(status_code=403, detail="forbidden")
    if not actor_has_effective_link(actor.id, link_id, db):
        raise HTTPException(status_code=403, detail="link outside admin scope")
```

- [ ] **Step 5: Implement endpoints**

Expose:

```python
@router.get("/api/v1/users/{user_id}/permissions")
def get_permissions(...): ...


@router.put("/api/v1/users/{user_id}/permissions")
def update_permissions(...): ...


@router.patch("/api/v1/users/{user_id}/link-permissions/{link_id}")
def patch_link_permission(...): ...
```

- [ ] **Step 6: Run permission tests**

Run:

```bash
cd D:/code/adx-account-isolated-collector/user_system/backend
python -m pytest tests/test_permission_router.py -q
```

Expected:

- PASS for super-user updates
- PASS for admin scope restriction
- PASS for invalid ratio rejection

- [ ] **Step 7: Commit**

```bash
git add user_system/backend/app/permissions user_system/backend/tests/test_permission_router.py
git commit -m "feat: add user permissions and link ratios"
```

### Task 6: Implement Sync Engine From Mid-Platform To User System

**Files:**
- Create: `D:/code/adx-account-isolated-collector/user_system/backend/app/sync/schemas.py`
- Create: `D:/code/adx-account-isolated-collector/user_system/backend/app/sync/service.py`
- Create: `D:/code/adx-account-isolated-collector/user_system/backend/app/sync/router.py`
- Test: `D:/code/adx-account-isolated-collector/user_system/backend/tests/test_sync_service.py`

- [ ] **Step 1: Write failing sync tests**

```python
def test_super_user_can_run_single_day_sync(client: TestClient, super_headers: dict[str, str], monkeypatch: pytest.MonkeyPatch) -> None:
    response = client.post(
        "/api/v1/sync/run",
        headers=super_headers,
        json={"sync_mode": "single_day", "start_date": "2026-05-14", "end_date": "2026-05-14"},
    )
    assert response.status_code == 200
    assert response.json()["status"] in {"pending", "running", "success"}


def test_sync_upserts_link_daily_rows(db_session: Session) -> None:
    job = run_sync(...)
    assert db_session.query(LinkDailyReport).count() == 2
```

- [ ] **Step 2: Run the sync tests to verify they fail**

Run:

```bash
cd D:/code/adx-account-isolated-collector/user_system/backend
python -m pytest tests/test_sync_service.py -q
```

Expected:

- failure due to missing service and routes

- [ ] **Step 3: Implement the HTTP pull client**

In `sync/service.py`, add methods like:

```python
def fetch_mid_platform_links(client: httpx.Client, settings: Settings) -> list[dict]:
    response = client.get(f"{settings.mid_platform_base_url}/api/v1/operator/mid-platform/resources/links")
    response.raise_for_status()
    return response.json()["items"]
```

Repeat for:

- accounts
- nodes
- sites
- account-daily
- site-daily
- link-daily

- [ ] **Step 4: Implement ordered upsert**

Implement ordered sync:

```python
def run_sync(db: Session, *, actor: User, start_date: date, end_date: date, sync_mode: str) -> SyncJob:
    job = SyncJob(...)
    sync_accounts(...)
    sync_nodes(...)
    sync_sites(...)
    sync_links(...)
    sync_account_daily(...)
    sync_site_daily(...)
    sync_link_daily(...)
    return job
```

- [ ] **Step 5: Expose sync endpoints**

Add:

```python
@router.post("/api/v1/sync/run")
def run_sync_endpoint(...): ...


@router.get("/api/v1/sync/jobs")
def list_sync_jobs(...): ...
```

and reject non-`super_user` callers.

- [ ] **Step 6: Run sync tests**

Run:

```bash
cd D:/code/adx-account-isolated-collector/user_system/backend
python -m pytest tests/test_sync_service.py -q
```

Expected:

- PASS for single-day sync
- PASS for ordered upsert
- PASS for forbidden non-super-user trigger

- [ ] **Step 7: Commit**

```bash
git add user_system/backend/app/sync user_system/backend/tests/test_sync_service.py
git commit -m "feat: add user system sync engine"
```

### Task 7: Implement Permission-Aware Report Queries

**Files:**
- Create: `D:/code/adx-account-isolated-collector/user_system/backend/app/reports/schemas.py`
- Create: `D:/code/adx-account-isolated-collector/user_system/backend/app/reports/service.py`
- Create: `D:/code/adx-account-isolated-collector/user_system/backend/app/reports/router.py`
- Test: `D:/code/adx-account-isolated-collector/user_system/backend/tests/test_report_service.py`

- [ ] **Step 1: Write failing report tests**

```python
def test_super_user_sees_raw_account_daily_totals(client: TestClient, super_headers: dict[str, str]) -> None:
    response = client.get("/api/v1/reports/account-daily?start_date=2026-05-14&end_date=2026-05-14", headers=super_headers)
    assert response.status_code == 200
    assert response.json()["items"][0]["revenue"] == "100.000000"


def test_viewer_sees_ratio_adjusted_link_rollup(client: TestClient, viewer_headers: dict[str, str]) -> None:
    response = client.get("/api/v1/reports/account-daily?start_date=2026-05-14&end_date=2026-05-14", headers=viewer_headers)
    assert response.status_code == 200
    assert response.json()["items"][0]["revenue"] == "85.000000"
    assert response.json()["items"][0]["share_revenue"] == "51.000000"
```

- [ ] **Step 2: Run the report tests to verify they fail**

Run:

```bash
cd D:/code/adx-account-isolated-collector/user_system/backend
python -m pytest tests/test_report_service.py -q
```

Expected:

- route-not-found or not-implemented failures

- [ ] **Step 3: Implement effective link scope resolution**

In `reports/service.py`, add:

```python
def get_effective_link_ids(db: Session, user: User) -> set[int]:
    if user.role == "super_user":
        return set(row[0] for row in db.query(ManagedLink.id).all())
    # intersect user scope with parent scope
```

- [ ] **Step 4: Implement adjusted link query**

Build the non-super-user path from `link_daily_reports`:

```python
adjusted_revenue = LinkDailyReport.revenue * UserLinkPermission.settlement_ratio
share_revenue = adjusted_revenue * UserLinkPermission.revenue_share_ratio
```

Then group upward for:

- account daily
- site daily
- link daily

- [ ] **Step 5: Expose report endpoints**

Add:

```python
@router.get("/api/v1/reports/account-daily")
def account_daily(...): ...


@router.get("/api/v1/reports/site-daily")
def site_daily(...): ...


@router.get("/api/v1/reports/link-daily")
def link_daily(...): ...
```

- [ ] **Step 6: Run report tests**

Run:

```bash
cd D:/code/adx-account-isolated-collector/user_system/backend
python -m pytest tests/test_report_service.py -q
```

Expected:

- PASS for raw super-user view
- PASS for adjusted admin/viewer view
- PASS for hidden links when `settlement_ratio <= 0`

- [ ] **Step 7: Commit**

```bash
git add user_system/backend/app/reports user_system/backend/tests/test_report_service.py
git commit -m "feat: add permission-aware user reports"
```

### Task 8: Implement Audit Endpoints And Wire The Backend App

**Files:**
- Create: `D:/code/adx-account-isolated-collector/user_system/backend/app/audit/router.py`
- Modify: `D:/code/adx-account-isolated-collector/user_system/backend/app/main.py`
- Test: `D:/code/adx-account-isolated-collector/user_system/backend/tests/test_audit_router.py`

- [ ] **Step 1: Write a failing audit test**

```python
def test_super_user_can_list_audit_logs(client: TestClient, super_headers: dict[str, str]) -> None:
    response = client.get("/api/v1/audit-logs", headers=super_headers)
    assert response.status_code == 200
    assert "items" in response.json()
```

- [ ] **Step 2: Run the audit test to verify it fails**

Run:

```bash
cd D:/code/adx-account-isolated-collector/user_system/backend
python -m pytest tests/test_audit_router.py -q
```

Expected:

- route-not-found failure

- [ ] **Step 3: Add the audit router**

```python
@router.get("/api/v1/audit-logs")
def list_audit_logs(current_user: User = Depends(require_roles("super_user", "admin"))):
    ...
```

Restrict admin results to:

- their own actions
- actions involving users they manage

- [ ] **Step 4: Include all routers in `main.py`**

Mount:

- auth
- users
- permissions
- sync
- reports
- audit

- [ ] **Step 5: Run the full user-system backend suite**

Run:

```bash
cd D:/code/adx-account-isolated-collector/user_system/backend
python -m pytest tests -q
```

Expected:

- all backend tests pass

- [ ] **Step 6: Commit**

```bash
git add user_system/backend/app/main.py user_system/backend/app/audit user_system/backend/tests/test_audit_router.py
git commit -m "feat: add audit APIs and wire user backend"
```

### Task 9: Build The User-System Frontend

**Files:**
- Create: `D:/code/adx-account-isolated-collector/user_system/frontend/src/*`
- Test: `D:/code/adx-account-isolated-collector/user_system/frontend/src/__tests__/*.test.tsx`

- [ ] **Step 1: Write a failing frontend smoke test**

```tsx
import { render, screen } from "@testing-library/react";
import App from "../App";

test("renders login page by default", () => {
  render(<App />);
  expect(screen.getByText(/login/i)).toBeInTheDocument();
});
```

- [ ] **Step 2: Run the frontend test to verify it fails**

Run:

```bash
cd D:/code/adx-account-isolated-collector/user_system/frontend
npm test
```

Expected:

- project bootstrap failure because frontend files do not exist yet

- [ ] **Step 3: Scaffold the frontend shell**

Create:

- router
- app shell
- api client
- auth context/store

Representative API client shape:

```ts
export async function login(payload: { username: string; password: string }) {
  return request<AuthUser>("/api/v1/auth/login", { method: "POST", body: JSON.stringify(payload) });
}
```

- [ ] **Step 4: Build the core pages**

Implement pages for:

- Login
- Dashboard
- Users
- Permissions
- Sync Jobs
- Audit Logs
- Account Reports
- Site Reports
- Link Reports

The permissions page must support editing:

```ts
type LinkPermissionInput = {
  link_id: number;
  can_view: boolean;
  settlement_ratio: string;
  revenue_share_ratio: string;
};
```

- [ ] **Step 5: Add frontend tests for critical paths**

Examples:

```tsx
test("users page hides admin creation button for admin role", async () => {
  ...
});

test("permissions page submits settlement and revenue share ratios", async () => {
  ...
});
```

- [ ] **Step 6: Run frontend verification**

Run:

```bash
cd D:/code/adx-account-isolated-collector/user_system/frontend
npm run build
npm test
```

Expected:

- build passes
- frontend tests pass

- [ ] **Step 7: Commit**

```bash
git add user_system/frontend
git commit -m "feat: add user system frontend"
```

### Task 10: Deployment, Docs, And End-To-End Verification

**Files:**
- Create: `D:/code/adx-account-isolated-collector/deploy/user_system/docker-compose.yml`
- Create: `D:/code/adx-account-isolated-collector/deploy/user_system/backend.Dockerfile`
- Create: `D:/code/adx-account-isolated-collector/deploy/user_system/frontend.Dockerfile`
- Create: `D:/code/adx-account-isolated-collector/deploy/user_system/README.md`
- Modify: `D:/code/adx-account-isolated-collector/docs/operator-notes.md`

- [ ] **Step 1: Write the deployment notes**

Document:

- user-system backend env vars
- user-system frontend env vars
- mid-platform base URL
- secret key/session settings
- how to run migrations
- how to create the first `super_user`

- [ ] **Step 2: Add deployment manifests**

Provide minimal service definitions for:

- user-system backend
- user-system frontend
- user-system database

- [ ] **Step 3: Run end-to-end verification**

Backend:

```bash
cd D:/code/adx-account-isolated-collector/user_system/backend
python -m pytest tests -q
```

Frontend:

```bash
cd D:/code/adx-account-isolated-collector/user_system/frontend
npm run build
npm test
```

Existing mid-platform:

```bash
cd D:/code/adx-account-isolated-collector/backend
python -m pytest tests/test_collector_router.py -q
```

Expected:

- all user-system backend tests pass
- all user-system frontend tests pass
- mid-platform sync-source API tests pass

- [ ] **Step 4: Commit**

```bash
git add deploy/user_system docs/operator-notes.md
git commit -m "docs: add user system deployment and verification notes"
```

---

## Self-Review

### Spec Coverage Check

- Separate user-system database: covered in Tasks 2 and 3.
- `super_user/admin/viewer`: covered in Tasks 3, 4, and 5.
- Hierarchical permission assignment: covered in Tasks 4 and 5.
- Link-level ratios: covered in Tasks 5 and 7.
- Mid-platform sync-source APIs: covered in Task 1.
- User-system sync engine: covered in Task 6.
- Account/site/link report queries: covered in Task 7.
- Frontend pages: covered in Task 9.
- Audit: covered in Tasks 3 and 8.
- Deployment/docs: covered in Task 10.

### Placeholder Scan

- No `TBD`, `TODO`, or "implement later" placeholders remain.
- Every task includes file paths, test targets, commands, and minimal code examples.

### Type Consistency Check

- `settlement_ratio` and `revenue_share_ratio` are consistently named across spec and tasks.
- `link_daily_reports` is consistently used as the raw source for non-`super_user` aggregation.
- `super_user`, `admin`, and `viewer` naming stays consistent across auth, permissions, reports, and frontend tasks.
