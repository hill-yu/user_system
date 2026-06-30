# App Package Reports Implementation Plan

> **面向 AI 代理的工作者：** 必须使用 `superpowers:subagent-driven-development`（推荐）或 `superpowers:executing-plans` 逐任务实现此计划。步骤使用复选框（`- [ ]`）语法来跟踪进度。

**目标：** 为 user_system 增加基于“按天生效的 site 归属历史”的 `app包` 管理、权限分配与每日收益报表能力。

**架构：** 后端新增 `app_packages`、`app_package_site_bindings`、`user_app_package_permissions` 三类数据模型；报表按指定日期解析 site 的生效归属后，再从现有 site 报表数据做聚合；前端新增 app 包管理页、app 包收益页，并在权限页扩展 app 包可见性配置。

**技术栈：** FastAPI、SQLAlchemy、Alembic、Pytest、React、TypeScript、Vite。

---

## 文件结构

### 后端新增文件

- `backend/app/models/app_package.py`
  - app 包主表模型
- `backend/app/models/app_package_site_binding.py`
  - site 归属历史表模型
- `backend/app/models/user_app_package_permission.py`
  - 用户 app 包权限模型
- `backend/app/app_packages/router.py`
  - app 包管理与绑定历史接口
- `backend/app/app_packages/service.py`
  - app 包 CRUD、绑定历史校验、状态处理
- `backend/alembic/versions/<new_revision>_add_app_package_models.py`
  - 新表与索引迁移
- `backend/tests/test_app_package_router.py`
  - app 包路由测试
- `backend/tests/test_app_package_report_service.py`
  - app 包收益聚合与权限过滤测试

### 后端修改文件

- `backend/app/models/__init__.py`
  - 导出新模型
- `backend/app/main.py`
  - 注册 app 包路由
- `backend/app/resources/router.py`
  - 扩展 site 资源返回当前生效 app 包信息
- `backend/app/permissions/schemas.py`
  - 扩展权限 payload，加入 `app_package_permissions`
- `backend/app/permissions/service.py`
  - 读取和保存 app 包权限
- `backend/app/reports/router.py`
  - 新增 `app-package-daily` 报表路由
- `backend/app/reports/schemas.py`
  - 新增 app 包日报 schema
- `backend/app/reports/service.py`
  - 新增 app 包日报聚合逻辑
- `backend/tests/conftest.py`
  - 增加 app 包与绑定历史相关 fixture
- `backend/tests/test_models.py`
  - 新模型约束测试
- `backend/tests/test_permission_router.py`
  - 权限接口覆盖 app 包权限
- `backend/tests/test_resource_router.py`
  - 资源接口返回 app 包字段

### 前端新增文件

- `frontend/src/pages/AppPackagesPage.tsx`
  - super_user 的 app 包管理页
- `frontend/src/pages/AppPackageReportsPage.tsx`
  - app 包收益页
- `frontend/src/__tests__/appPackageApi.test.ts`
  - app 包接口 URL 与 payload 测试
- `frontend/src/__tests__/appPackagePermissions.test.ts`
  - 权限 payload 测试
- `frontend/src/__tests__/appPackageReportsPage.test.tsx`
  - app 包收益页渲染测试

### 前端修改文件

- `frontend/src/router.tsx`
  - 注册新页面路由
- `frontend/src/components/layout/AppShell.tsx`
  - 导航增加 App Packages / App Package Reports
- `frontend/src/types/api.ts`
  - 新增 app 包、绑定历史、报表、权限类型
- `frontend/src/lib/api.ts`
  - 新增 app 包 CRUD、绑定历史、app 包日报 API
- `frontend/src/pages/PermissionsPage.tsx`
  - 新增 app 包权限配置区块
- `frontend/src/styles.css`
  - 为新页面与权限区块补样式

## 任务 1：后端数据模型与迁移

**文件：**

- 创建：`backend/app/models/app_package.py`
- 创建：`backend/app/models/app_package_site_binding.py`
- 创建：`backend/app/models/user_app_package_permission.py`
- 修改：`backend/app/models/__init__.py`
- 创建：`backend/alembic/versions/<new_revision>_add_app_package_models.py`
- 测试：`backend/tests/test_models.py`

- [ ] **步骤 1：编写失败的模型测试**

```python
def test_app_package_site_bindings_reject_overlapping_ranges(db_session: Session):
    package_a = AppPackage(name="Pkg A", status="active")
    package_b = AppPackage(name="Pkg B", status="active")
    site = ManagedSite(...)
    db_session.add_all([package_a, package_b, site])
    db_session.commit()

    first = AppPackageSiteBinding(
        app_package_id=package_a.id,
        site_id=site.id,
        effective_start_date=date(2026, 6, 1),
        effective_end_date=date(2026, 6, 10),
    )
    second = AppPackageSiteBinding(
        app_package_id=package_b.id,
        site_id=site.id,
        effective_start_date=date(2026, 6, 5),
        effective_end_date=None,
    )

    db_session.add(first)
    db_session.commit()
    db_session.add(second)

    with pytest.raises(ValueError, match="overlap"):
        validate_site_binding_ranges(db_session, second)
```

- [ ] **步骤 2：运行模型测试并确认失败**

运行：`cd backend && python -m pytest tests/test_models.py -q`

预期：失败，提示模型或校验函数缺失。

- [ ] **步骤 3：实现最小模型与校验代码**

```python
class AppPackage(Base):
    __tablename__ = "app_packages"
    __table_args__ = (UniqueConstraint("name", name="uq_app_packages_name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="active")
    note: Mapped[str | None] = mapped_column(String(2000), nullable=True)


class AppPackageSiteBinding(Base):
    __tablename__ = "app_package_site_bindings"

    id: Mapped[int] = mapped_column(primary_key=True)
    app_package_id: Mapped[int] = mapped_column(ForeignKey("app_packages.id"), nullable=False, index=True)
    site_id: Mapped[int] = mapped_column(ForeignKey("managed_sites.id"), nullable=False, index=True)
    effective_start_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    effective_end_date: Mapped[date | None] = mapped_column(Date, nullable=True, index=True)


def validate_site_binding_ranges(db: Session, binding: AppPackageSiteBinding) -> None:
    if binding.effective_end_date is not None and binding.effective_end_date < binding.effective_start_date:
        raise ValueError("effective_end_date must be greater than or equal to effective_start_date")
    ...
```

- [ ] **步骤 4：补迁移脚本**

```python
def upgrade() -> None:
    op.create_table(
        "app_packages",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="active"),
        sa.Column("note", sa.String(length=2000), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("name", name="uq_app_packages_name"),
    )
    ...
```

- [ ] **步骤 5：运行模型测试确认通过**

运行：`cd backend && python -m pytest tests/test_models.py -q`

预期：通过。

- [ ] **步骤 6：提交此阶段**

```bash
git add backend/app/models backend/alembic/versions backend/tests/test_models.py
git commit -m "feat: add app package data models"
```

## 任务 2：app 包服务与路由

**文件：**

- 创建：`backend/app/app_packages/service.py`
- 创建：`backend/app/app_packages/router.py`
- 修改：`backend/app/main.py`
- 测试：`backend/tests/test_app_package_router.py`

- [ ] **步骤 1：编写失败的路由测试**

```python
def test_super_user_can_create_app_package(client: TestClient, super_headers: dict[str, str]):
    response = client.post(
        "/api/v1/app-packages",
        headers=super_headers,
        json={"name": "Pkg A", "status": "active", "note": "seed"},
    )
    assert response.status_code == 201
    assert response.json()["name"] == "Pkg A"
```

```python
def test_create_binding_rejects_overlap(client: TestClient, super_headers: dict[str, str], seeded_app_package_binding_data):
    response = client.post(
        f"/api/v1/app-packages/{seeded_app_package_binding_data['package_b'].id}/bindings",
        headers=super_headers,
        json={
            "site_id": seeded_app_package_binding_data["site"].id,
            "effective_start_date": "2026-06-05",
        },
    )
    assert response.status_code == 422
    assert "overlap" in response.json()["detail"]
```

- [ ] **步骤 2：运行路由测试并确认失败**

运行：`cd backend && python -m pytest tests/test_app_package_router.py -q`

预期：失败，提示模块或路由不存在。

- [ ] **步骤 3：实现最小 service 与 router**

```python
@router.post("", status_code=status.HTTP_201_CREATED, response_model=schemas.AppPackageRead)
def create_app_package(...):
    return service.create_app_package(db, actor=current_user, payload=payload)


@router.post("/{app_package_id}/bindings", response_model=schemas.AppPackageSiteBindingRead)
def create_binding(...):
    return service.create_binding(db, actor=current_user, app_package_id=app_package_id, payload=payload)
```

```python
def move_site_binding(db: Session, *, actor: User, site_id: int, target_app_package_id: int, effective_start_date: date):
    active = find_binding_for_site_on_date(db, site_id=site_id, target_date=effective_start_date)
    if active is not None:
        active.effective_end_date = effective_start_date - timedelta(days=1)
    new_binding = AppPackageSiteBinding(
        app_package_id=target_app_package_id,
        site_id=site_id,
        effective_start_date=effective_start_date,
        effective_end_date=None,
    )
    validate_site_binding_ranges(db, new_binding)
    db.add(new_binding)
```

- [ ] **步骤 4：注册路由**

```python
from app.app_packages.router import router as app_packages_router
...
application.include_router(app_packages_router)
```

- [ ] **步骤 5：运行路由测试确认通过**

运行：`cd backend && python -m pytest tests/test_app_package_router.py -q`

预期：通过。

- [ ] **步骤 6：提交此阶段**

```bash
git add backend/app/app_packages backend/app/main.py backend/tests/test_app_package_router.py
git commit -m "feat: add app package management APIs"
```

## 任务 3：权限模型与资源接口扩展

**文件：**

- 修改：`backend/app/permissions/schemas.py`
- 修改：`backend/app/permissions/service.py`
- 修改：`backend/app/resources/router.py`
- 修改：`backend/tests/conftest.py`
- 修改：`backend/tests/test_permission_router.py`
- 修改：`backend/tests/test_resource_router.py`

- [ ] **步骤 1：编写失败的权限与资源测试**

```python
def test_permissions_payload_includes_app_package_permissions(...):
    response = client.get(f"/api/v1/users/{seeded_viewer_user.id}/permissions", headers=admin_headers)
    assert response.status_code == 200
    assert "app_package_permissions" in response.json()
```

```python
def test_resource_bundle_includes_current_app_package_fields(...):
    response = client.get("/api/v1/resources", headers=super_headers)
    assert response.status_code == 200
    assert "app_package_id" in response.json()["sites"][0]
```

- [ ] **步骤 2：运行相关测试并确认失败**

运行：`cd backend && python -m pytest tests/test_permission_router.py tests/test_resource_router.py -q`

预期：失败，提示字段缺失。

- [ ] **步骤 3：扩展 schema 与 service**

```python
class PermissionUpdateRequest(BaseModel):
    account_permissions: list[AccountPermissionUpdate] | None = None
    node_permissions: list[NodePermissionUpdate] | None = None
    site_permissions: list[SitePermissionUpdate] | None = None
    link_permissions: list[LinkPermissionUpdate] | None = None
    app_package_permissions: list[int] | None = None
```

```python
class PermissionBundleResponse(BaseModel):
    account_permissions: list[int]
    node_permissions: list[int]
    site_permissions: list[int]
    site_permission_rows: list[SitePermissionResponse]
    link_permissions: list[LinkPermissionResponse]
    app_package_permissions: list[int]
```

- [ ] **步骤 4：扩展资源接口 site 返回字段**

```python
class ManagedSiteRead(BaseModel):
    ...
    app_package_id: int | None = None
    app_package_name: str | None = None
```

- [ ] **步骤 5：运行测试确认通过**

运行：`cd backend && python -m pytest tests/test_permission_router.py tests/test_resource_router.py -q`

预期：通过。

- [ ] **步骤 6：提交此阶段**

```bash
git add backend/app/permissions backend/app/resources/router.py backend/tests/conftest.py backend/tests/test_permission_router.py backend/tests/test_resource_router.py
git commit -m "feat: add app package permissions and resource fields"
```

## 任务 4：app 包日报聚合服务与接口

**文件：**

- 修改：`backend/app/reports/schemas.py`
- 修改：`backend/app/reports/service.py`
- 修改：`backend/app/reports/router.py`
- 创建：`backend/tests/test_app_package_report_service.py`

- [ ] **步骤 1：编写失败的 app 包报表测试**

```python
def test_app_package_daily_report_uses_effective_binding_date(db_session: Session, seeded_app_package_report_data):
    items = list_app_package_daily_reports(
        db_session,
        user=seeded_app_package_report_data["super_user"],
        start_date=date(2026, 6, 9),
        end_date=date(2026, 6, 11),
        timezone_name="UTC",
    )
    assert [item.report_date.isoformat() for item in items.items] == ["2026-06-11", "2026-06-10", "2026-06-09"]
    assert items.items[0].app_package_name == "Pkg B"
    assert items.items[-1].app_package_name == "Pkg A"
```

```python
def test_viewer_with_app_package_permission_can_see_report_without_link_permission(...):
    response = client.get("/api/v1/reports/app-package-daily?start_date=2026-06-10&end_date=2026-06-10", headers=viewer_headers)
    assert response.status_code == 200
    assert len(response.json()["items"]) == 1
```

- [ ] **步骤 2：运行报表测试并确认失败**

运行：`cd backend && python -m pytest tests/test_app_package_report_service.py -q`

预期：失败，提示 schema 或 service 缺失。

- [ ] **步骤 3：实现最小 schema 与 service**

```python
class AppPackageDailyReportRow(BaseModel):
    app_package_id: int
    app_package_name: str
    report_date: date
    requests: int
    responses_served: int
    impressions: int
    clicks: int
    revenue: Decimal
    ecpm: Decimal
    currency: str
```

```python
def _resolve_app_package_site_ids_for_date(db: Session, *, report_date: date, app_package_id: int | None = None) -> dict[int, set[int]]:
    ...


def list_app_package_daily_reports(...):
    site_ids_by_package = _resolve_app_package_site_ids_for_date(...)
    site_rows = list_site_daily_reports(...)
    ...
```

- [ ] **步骤 4：新增路由**

```python
@router.get("/app-package-daily", response_model=schemas.AppPackageDailyReportListResponse)
def app_package_daily(...):
    return service.list_app_package_daily_reports(...)
```

- [ ] **步骤 5：运行报表测试确认通过**

运行：`cd backend && python -m pytest tests/test_app_package_report_service.py -q`

预期：通过。

- [ ] **步骤 6：提交此阶段**

```bash
git add backend/app/reports backend/tests/test_app_package_report_service.py
git commit -m "feat: add app package daily reports"
```

## 任务 5：前端类型与 API 客户端

**文件：**

- 修改：`frontend/src/types/api.ts`
- 修改：`frontend/src/lib/api.ts`
- 创建：`frontend/src/__tests__/appPackageApi.test.ts`

- [ ] **步骤 1：编写失败的前端 API 测试**

```ts
it("builds correct URL for app package daily reports", async () => {
  await api.listAppPackageDailyReports("2026-06-10", "2026-06-12", 7, "USD", "UTC")
  expect(fetch).toHaveBeenCalledWith(
    expect.stringContaining("/api/v1/reports/app-package-daily?start_date=2026-06-10&end_date=2026-06-12&app_package_id=7&display_currency=USD&timezone=UTC"),
    expect.anything(),
  )
})
```

- [ ] **步骤 2：运行测试并确认失败**

运行：`cd frontend && npm run test -- appPackageApi.test.ts`

预期：失败，提示方法或类型不存在。

- [ ] **步骤 3：实现最小类型与 API 方法**

```ts
export interface AppPackageResource {
  id: number
  name: string
  status: string
  note: string | null
  created_at: string
  updated_at: string
}

export interface AppPackageDailyReportRow {
  app_package_id: number
  app_package_name: string
  report_date: string
  revenue: string
  currency: string
  requests: number
  responses_served: number
  impressions: number
  clicks: number
  ecpm: string
}
```

- [ ] **步骤 4：运行测试确认通过**

运行：`cd frontend && npm run test -- appPackageApi.test.ts`

预期：通过。

- [ ] **步骤 5：提交此阶段**

```bash
git add frontend/src/types/api.ts frontend/src/lib/api.ts frontend/src/__tests__/appPackageApi.test.ts
git commit -m "feat: add app package frontend API client"
```

## 任务 6：前端权限页扩展

**文件：**

- 修改：`frontend/src/pages/PermissionsPage.tsx`
- 创建：`frontend/src/__tests__/appPackagePermissions.test.ts`
- 修改：`frontend/src/styles.css`

- [ ] **步骤 1：编写失败的权限页测试**

```ts
it("includes app package permissions in save payload", () => {
  const payload = buildSavePayload(permissions, sites, appPackages)
  expect(payload.app_package_permissions).toEqual([3, 5])
})
```

- [ ] **步骤 2：运行测试并确认失败**

运行：`cd frontend && npm run test -- appPackagePermissions.test.ts`

预期：失败，提示 payload 未包含该字段。

- [ ] **步骤 3：实现最小 UI 与 payload 扩展**

```tsx
<section className="panel">
  <div className="panel-header">
    <h2>App Packages</h2>
    <p>Grant summary access to app package daily revenue.</p>
  </div>
  ...
</section>
```

- [ ] **步骤 4：运行测试确认通过**

运行：`cd frontend && npm run test -- appPackagePermissions.test.ts`

预期：通过。

- [ ] **步骤 5：提交此阶段**

```bash
git add frontend/src/pages/PermissionsPage.tsx frontend/src/__tests__/appPackagePermissions.test.ts frontend/src/styles.css
git commit -m "feat: extend permissions page for app packages"
```

## 任务 7：前端 app 包管理页

**文件：**

- 创建：`frontend/src/pages/AppPackagesPage.tsx`
- 修改：`frontend/src/router.tsx`
- 修改：`frontend/src/components/layout/AppShell.tsx`
- 修改：`frontend/src/styles.css`

- [ ] **步骤 1：编写失败的路由或导航测试**

```ts
it("shows App Packages nav item for super_user", () => {
  renderWithAuth(<AppShell />, { role: "super_user" })
  expect(screen.getByText("App Packages")).toBeInTheDocument()
})
```

- [ ] **步骤 2：运行测试并确认失败**

运行：`cd frontend && npm run test -- layoutScroll.test.ts`

预期：失败，提示导航项不存在。

- [ ] **步骤 3：实现最小管理页**

```tsx
export function AppPackagesPage() {
  const [packages, setPackages] = useState<AppPackageResource[]>([])
  const [selectedId, setSelectedId] = useState<number | null>(null)
  ...
}
```

- [ ] **步骤 4：注册路由与导航**

```tsx
{ path: "app-packages", element: <AppPackagesPage /> }
```

- [ ] **步骤 5：运行相关测试确认通过**

运行：`cd frontend && npm run test -- layoutScroll.test.ts`

预期：通过。

- [ ] **步骤 6：提交此阶段**

```bash
git add frontend/src/pages/AppPackagesPage.tsx frontend/src/router.tsx frontend/src/components/layout/AppShell.tsx frontend/src/styles.css
git commit -m "feat: add app package management page"
```

## 任务 8：前端 app 包收益页

**文件：**

- 创建：`frontend/src/pages/AppPackageReportsPage.tsx`
- 创建：`frontend/src/__tests__/appPackageReportsPage.test.tsx`
- 修改：`frontend/src/router.tsx`
- 修改：`frontend/src/components/layout/AppShell.tsx`

- [ ] **步骤 1：编写失败的收益页测试**

```tsx
it("renders app package daily revenue rows", async () => {
  render(<AppPackageReportsPage />)
  expect(await screen.findByText("Pkg A")).toBeInTheDocument()
  expect(screen.getByText("2026-06-10")).toBeInTheDocument()
})
```

- [ ] **步骤 2：运行测试并确认失败**

运行：`cd frontend && npm run test -- appPackageReportsPage.test.tsx`

预期：失败，提示页面不存在。

- [ ] **步骤 3：实现最小收益页**

```tsx
export function AppPackageReportsPage() {
  const [rows, setRows] = useState<AppPackageDailyReportRow[]>([])
  ...
  return <PaginatedTable ... />
}
```

- [ ] **步骤 4：注册路由与导航**

```tsx
{ path: "reports/app-package", element: <AppPackageReportsPage /> }
```

- [ ] **步骤 5：运行测试确认通过**

运行：`cd frontend && npm run test -- appPackageReportsPage.test.tsx`

预期：通过。

- [ ] **步骤 6：提交此阶段**

```bash
git add frontend/src/pages/AppPackageReportsPage.tsx frontend/src/__tests__/appPackageReportsPage.test.tsx frontend/src/router.tsx frontend/src/components/layout/AppShell.tsx
git commit -m "feat: add app package reports page"
```

## 任务 9：本地综合验证

**文件：**

- 修改：必要时回补上述文件

- [ ] **步骤 1：运行后端目标测试集**

运行：

```bash
cd backend
python -m pytest tests/test_models.py tests/test_app_package_router.py tests/test_app_package_report_service.py tests/test_permission_router.py tests/test_resource_router.py -q
```

预期：全部通过。

- [ ] **步骤 2：运行前端目标测试集**

运行：

```bash
cd frontend
npm run test -- appPackageApi.test.ts appPackagePermissions.test.ts appPackageReportsPage.test.tsx
```

预期：全部通过。

- [ ] **步骤 3：运行后端全量测试**

运行：

```bash
cd backend
python -m pytest -q
```

预期：全部通过。

- [ ] **步骤 4：运行前端现有关键测试**

运行：

```bash
cd frontend
npm run test -- api.test.ts permissionsPayload.test.ts layoutScroll.test.ts
```

预期：全部通过。

- [ ] **步骤 5：本地启动并手工验收**

运行：

```bash
cd backend
python -m uvicorn app.main:app --host 127.0.0.1 --port 8001
```

```bash
cd frontend
npm run dev -- --host 127.0.0.1 --port 5174
```

手工验收要点：

- super_user 能创建 app 包
- 能给 site 建立带生效日期的归属
- 能把 site 从 A 包改到 B 包
- 权限页能给用户分配 app 包可见性
- 没有 link 权限但有 app 包权限的用户能看到 app 包日报
- app 包日报按历史归属日期正确分配收益

- [ ] **步骤 6：提交收尾变更**

```bash
git add .
git commit -m "feat: implement app package reports"
```

