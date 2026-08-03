# 小时与权威日报维度查询完整实现计划

> **面向 AI 代理的工作者：** 必须使用 `superpowers-zh:subagent-driven-development`（推荐）或 `superpowers-zh:executing-plans` 按任务执行本计划，并在每个任务完成后独立审阅。

**目标：** 在同一个 Dimension Reports 工作台完整提供 Account/Site × Hourly/Authoritative Daily 四种查询组合，并保持权限、时区、结算比例和数据来源语义正确。

**架构：** 小时维度继续复用 `account_hourly_reports`、`site_hourly_reports`；权威日报维度继续使用两张 daily dimension 表，不新增重复数据表。后端增加权限过滤的小时维度查询接口和共享分页响应；前端以“数据来源 + 查询层级”两个分段控件切换四种模式。小时按 `report_time_utc` 查询并按选择时区显示，日报按账户源时区业务日展示。

**技术栈：** FastAPI、SQLAlchemy、Pydantic、SQLite、React、TypeScript、Vitest、Alembic、systemd。

---

## 一、验收口径

四种模式必须全部可查询：

| 数据来源 | Account | Site |
| --- | --- | --- |
| Hourly Realtime | 查询账户小时维度 | 查询站点小时维度 |
| Authoritative Daily | 查询账户权威日报维度 | 查询站点权威日报维度 |

共同维度：国家代码/名称、广告单元 ID/名称。

共同指标：Requests、Responses、Impressions、Clicks、Revenue、eCPM、Coverage Rate、CTR、Impression Rate。

小时模式额外返回：`report_time_utc`、转换后的显示时间、`source_timezone`。日报模式额外返回：`report_date`、`coverage_hours`、`expected_hours`、`is_complete`，并明确标记 `Authoritative Daily`。

权限规则：

- `super_user` 可查询所有授权范围内的原始账户/站点维度。
- `admin/viewer` 的 Site 模式只返回有效站点权限内数据。
- `admin/viewer` 的 Account 模式由有权限的 Site 小时/日报维度聚合，禁止直接读取账户表造成越权。
- 流量指标保持原值；展示 Revenue 仅应用 `settlement_ratio`；`revenue_share_ratio` 不叠加到 Revenue。
- 聚合后重新计算 eCPM、Coverage、CTR、Impression Rate，不平均上游比例。

时区规则：

- 小时表以 `report_time_utc` 为唯一查询边界。
- 前端 `Report Timezone` 只控制日期窗口解释和显示，不改写原始时间。
- API 使用所选时区把 `start_date 00:00` 和 `end_date + 1 day 00:00` 转成 UTC 半开区间。
- 每行同时显示转换时间和 `source_timezone`，不把源小时直接冒充北京时间。
- 权威日报 `report_date` 始终是账户源时区业务日；日报模式不按任意展示时区重切日报。

性能规则：

- 小时模式单次最多 7 个日历日；日报模式最多 31 天。
- API 使用服务端分页，`page >= 1`，`1 <= page_size <= 200`，默认 50。
- 页面默认查询今天小时数据；日报默认查询最近一个已结束业务日。
- 不允许前端一次加载全部灰度节点数万条维度小时行。

## 二、文件职责

**后端修改：**

- `backend/app/dimension_reports/schemas.py`：增加小时行和统一分页响应 Schema。
- `backend/app/dimension_reports/service.py`：增加小时查询、UTC 窗口、权限聚合、分页与指标重算。
- `backend/app/dimension_reports/router.py`：增加账户/站点小时维度路由，补充分页和时区参数。
- `backend/tests/test_dimension_report_router.py`：覆盖四种模式、权限、时区、比例、分页和非法参数。

**前端修改：**

- `frontend/src/types/api.ts`：增加小时维度行、分页响应和查询参数类型。
- `frontend/src/lib/api.ts`：增加两个小时维度 API 方法，为四个接口统一分页参数。
- `frontend/src/pages/DimensionReportsPage.tsx`：实现四模式工作台、服务端分页和条件化列。
- `frontend/src/pages/DimensionReportsPage.css`：完善密集报表布局、表格横向滚动和响应式筛选。
- `frontend/src/__tests__/api.test.ts`：验证四接口参数和 URL 编码。
- `frontend/src/__tests__/dimensionReportsPage.test.tsx`：验证模式切换、条件字段、分页和空状态。

**文档修改：**

- `docs/问题记录.md`：记录前端只接日报维度的背景、修复措施和影响范围。
- `deploy/vps/user-system/README.md`：补充四模式验收和部署后检查项。

本阶段不创建数据库迁移；小时维度字段已经存在于现有小时表。

## 三、接口设计

新增用户系统内部读取接口：

```http
GET /api/v1/reports/account-hourly-dimensions
GET /api/v1/reports/site-hourly-dimensions
```

小时接口参数：

```text
start_date=YYYY-MM-DD
end_date=YYYY-MM-DD
report_timezone=Asia/Shanghai
account_id=<optional>
site_id=<site endpoint optional>
ad_country_code=<optional>
ad_slot_id=<optional>
page=1
page_size=50
```

小时响应：

```json
{
  "items": [],
  "page": 1,
  "page_size": 50,
  "total": 0,
  "dimension_data_available": true,
  "available_from": "2026-08-02"
}
```

小时行至少包括：

```json
{
  "account_id": 1,
  "account_name": "example.com",
  "site_id": null,
  "site_name": null,
  "report_time_utc": "2026-08-03T01:00:00Z",
  "display_time": "2026-08-03T09:00:00+08:00",
  "report_timezone": "Asia/Shanghai",
  "source_timezone": "America/Los_Angeles",
  "ad_country_code": "US",
  "ad_country_name": "United States",
  "ad_slot_id": "slot-1",
  "ad_slot_name": "Top Banner",
  "requests": 100,
  "responses_served": 80,
  "impressions": 40,
  "clicks": 4,
  "revenue": "8.000000",
  "ecpm": "200.000000",
  "coverage_rate": "0.800000000",
  "click_through_rate": "0.100000000",
  "impression_rate": "0.500000000",
  "currency": "USD",
  "data_source": "hourly"
}
```

现有两个日报维度接口保留路径，补充相同的 `page/page_size/total` 结构。为避免一次破坏前端，后端和前端在同一提交中升级，不对外公开该内部响应变更。

## 四、实施任务

### 任务 1：锁定小时查询契约与时区边界

**文件：**

- 修改：`backend/app/dimension_reports/schemas.py`
- 测试：`backend/tests/test_dimension_report_router.py`

- [ ] 编写失败测试：小时账户接口返回 UTC、显示时间、源时区和维度指标。
- [ ] 编写失败测试：`Asia/Shanghai` 的单日窗口只包含 `[00:00, next 00:00)` 对应 UTC 行。
- [ ] 编写失败测试：非法 IANA 时区返回 422；8 天小时范围返回 422。
- [ ] 增加 `HourlyDimensionRow`、`DimensionPageResponse` 和分页字段。
- [ ] 运行：`python -m pytest -q backend/tests/test_dimension_report_router.py`，预期全部通过。
- [ ] 提交：`feat: define hourly dimension query contract`。

### 任务 2：实现 Site 小时维度权限查询

**文件：**

- 修改：`backend/app/dimension_reports/service.py`
- 修改：`backend/app/dimension_reports/router.py`
- 测试：`backend/tests/test_dimension_report_router.py`

- [ ] 编写失败测试：viewer 只能看到授权站点，未授权站点行不返回。
- [ ] 编写失败测试：请求、响应、曝光、点击保持原值，Revenue 只乘结算比例。
- [ ] 编写失败测试：分页 `total` 是权限过滤后的总数。
- [ ] 实现 `list_site_hourly_dimensions()`，使用 `SiteHourlyReport`、有效站点权限和 UTC 半开区间。
- [ ] 聚合或比例处理后调用共享函数重新计算四个派生指标。
- [ ] 增加 `/site-hourly-dimensions` 路由。
- [ ] 运行目标测试并确认通过。
- [ ] 提交：`feat: expose permission-filtered site hourly dimensions`。

### 任务 3：实现 Account 小时维度安全聚合

**文件：**

- 修改：`backend/app/dimension_reports/service.py`
- 修改：`backend/app/dimension_reports/router.py`
- 测试：`backend/tests/test_dimension_report_router.py`

- [ ] 编写失败测试：super_user 从 `AccountHourlyReport` 读取账户维度。
- [ ] 编写失败测试：admin/viewer 从授权 `SiteHourlyReport` 聚合账户维度，不泄漏未授权站点。
- [ ] 编写失败测试：相同账户、UTC 小时、国家、广告单元聚合为一行并重算比率。
- [ ] 实现 `list_account_hourly_dimensions()` 和 `/account-hourly-dimensions`。
- [ ] 确认 Account 与 Site 的筛选、分页、排序稳定一致。
- [ ] 运行目标测试并确认通过。
- [ ] 提交：`feat: expose secure account hourly dimensions`。

### 任务 4：为日报维度增加服务端分页

**文件：**

- 修改：`backend/app/dimension_reports/schemas.py`
- 修改：`backend/app/dimension_reports/service.py`
- 修改：`backend/app/dimension_reports/router.py`
- 测试：`backend/tests/test_dimension_report_router.py`

- [ ] 编写失败测试：日报返回 `page/page_size/total`，跨页无重复或遗漏。
- [ ] 编写失败测试：权限聚合后的账户日报分页基于最终聚合行，而不是原始站点行。
- [ ] 为两个日报服务方法加入稳定排序和服务端分页。
- [ ] 保留 `dimension_data_available/available_from` 语义。
- [ ] 运行完整维度路由测试并确认通过。
- [ ] 提交：`feat: paginate authoritative dimension reports`。

### 任务 5：扩展前端 API 与类型

**文件：**

- 修改：`frontend/src/types/api.ts`
- 修改：`frontend/src/lib/api.ts`
- 测试：`frontend/src/__tests__/api.test.ts`

- [ ] 编写失败测试：两个小时接口包含日期、时区、筛选和分页参数。
- [ ] 编写失败测试：空筛选参数不进入 URL，时区斜杠正确编码。
- [ ] 增加 `HourlyDimensionReportRow`、统一分页响应和查询参数类型。
- [ ] 实现 `listAccountHourlyDimensions()`、`listSiteHourlyDimensions()`。
- [ ] 更新两个日报方法接收 `page/page_size`。
- [ ] 运行：`npm test -- --run src/__tests__/api.test.ts`。
- [ ] 提交：`feat: add hourly dimension api client`。

### 任务 6：实现四模式 Dimension Reports 工作台

**文件：**

- 修改：`frontend/src/pages/DimensionReportsPage.tsx`
- 修改：`frontend/src/pages/DimensionReportsPage.css`
- 创建：`frontend/src/__tests__/dimensionReportsPage.test.tsx`

- [ ] 编写失败测试：数据来源分段控件含 `Hourly Realtime` 和 `Authoritative Daily`。
- [ ] 编写失败测试：层级分段控件含 Account 和 Site，组合后调用对应 API。
- [ ] 编写失败测试：小时模式显示 Report Timezone、UTC/Display Time/Source Timezone 列；日报模式显示 Date/Hours/Source 列。
- [ ] 编写失败测试：切换模式、筛选或页大小时页码重置为 1。
- [ ] 编写失败测试：小时历史不可用、日报待最终化、真正无匹配数据使用不同空状态。
- [ ] 用两个分段控件实现四模式；不要创建四个重复页面。
- [ ] 使用服务端分页控件，查询按钮保持布局稳定，加载期间不清空上一页导致跳动。
- [ ] 默认值：小时为当前展示时区今天，日报为昨天；Country 和 Ad Slot 为可选精确筛选。
- [ ] 表格保持专业密集布局并允许横向滚动；移动端筛选器换行，不允许文字重叠。
- [ ] 运行前端目标测试并确认通过。
- [ ] 提交：`feat: complete hourly and daily dimension workspace`。

### 任务 7：全链路一致性和回归验证

**文件：**

- 修改：`docs/问题记录.md`
- 修改：`deploy/vps/user-system/README.md`

- [ ] 在 `问题记录.md` 记录背景、修复措施、影响范围和回滚说明。
- [ ] 后端完整测试：`python -m pytest -q backend/tests`，预期 0 failures。
- [ ] 前端完整测试：`npm test -- --run`，预期 0 failures。
- [ ] 前端构建：`npm run build`，预期 exit 0。
- [ ] 运行 `git diff --check`，预期无格式错误。
- [ ] 扫描仓库，确认未提交生产 Token、密码、数据库、`.env` 或构建临时文件。
- [ ] 使用独立审阅检查权限越权、时区窗口、分页稳定性和空快照语义。
- [ ] 修复所有 Critical/Important 后再次运行全套验证。
- [ ] 提交：`docs: record complete dimension query rollout`。

### 任务 8：生产部署与验收

- [ ] 部署前核对 Git 提交、生产迁移版本、服务状态和磁盘空间。
- [ ] 使用 SQLite backup API 备份 `user_system.db`，同时备份后端代码和前端 `dist`；不复制或覆盖生产 `.env`。
- [ ] 上传后端和前端构建，运行 `PYTHONPATH=. .venv/bin/alembic upgrade head`。本计划预计无新迁移，但仍核对 head。
- [ ] 重启 `adx-user-system`，恢复小时和日报定时器。
- [ ] 检查 `/health`、OpenAPI 四个维度路由和公网静态资源。
- [ ] 使用 super_user 验证四种模式；使用 viewer 验证未授权账户/站点绝不返回。
- [ ] 手动触发一次灰度节点小时同步，确认小时页面出现国家和广告单元明细。
- [ ] 对同一节点、UTC 小时和筛选条件，将用户系统指标与中台小时维度接口逐项核对。
- [ ] 对已有终态维度日报日期核对日报页面；没有终态维度日报时必须显示待可用状态，不能使用小时汇总冒充。
- [ ] 查看部署后 10 分钟服务日志和两个 timer 状态，无 error 后完成验收。

## 五、明确不做

- 不新增小时维度表，不复制已有小时数据。
- 不允许前端直接调用中台 Operator API。
- 不允许外部读取 API 触发中台抓取或写入用户系统。
- 不用小时维度汇总生成“权威日报维度”。
- 不在本阶段修改 eCPM 历史算法、汇率历史回放或非维度报表页面结构。
- 不删除旧数据，不覆盖生产环境变量和加密信息。

## 六、完成定义

只有同时满足以下条件才算完成：四种组合均可查询；小时与日报来源标签清晰；权限和结算比例正确；小时 UTC/显示/源时区不混淆；服务端分页可用；空状态可区分历史不可用与日报未最终化；所有测试和构建通过；独立审阅无 Critical/Important；Git 已提交；生产备份、部署和四模式验收全部完成。
