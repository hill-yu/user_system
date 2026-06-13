# User System 会话交接文档

更新时间：2026-06-13

这份文档只服务于 `user_system` 相关工作。目标不是介绍“某个单点问题”，而是让后来者一眼知道这个模块现在是什么、跑在哪里、最近改了什么、哪些地方已经确认、哪些地方仍然是上游问题。

## 1. 本会话的边界

只处理下面范围：

- `user_system/frontend`
- `user_system/backend`
- `user_system` 本地运行、登录、权限、报表、同步、UI、用户管理
- `user_system` 对中台数据的拉取与展示

不要主动扩展到下面范围，除非用户明确要求：

- 中台主 `backend` 的节点采集逻辑
- 节点 VPS 抓数部署
- `fetch.php` / `report.php`
- collector 多实例运行问题

## 2. 先读哪些文件

按这个顺序读：

1. [docs/session-handoff-user-system.md](D:/code/adx-account-isolated-collector/docs/session-handoff-user-system.md)
2. [docs/2026-06-11-prod-data-sync-to-local.md](D:/code/adx-account-isolated-collector/docs/2026-06-11-prod-data-sync-to-local.md)
3. [docs/2026-06-03-project-handover.md](D:/code/adx-account-isolated-collector/docs/2026-06-03-project-handover.md)
4. [user_system/backend/app/main.py](D:/code/adx-account-isolated-collector/user_system/backend/app/main.py)
5. [user_system/frontend/src/router.tsx](D:/code/adx-account-isolated-collector/user_system/frontend/src/router.tsx)

## 3. 项目模块怎么分

### 3.1 user_system/backend

这是一个独立 FastAPI 服务，核心职责是：

- 用户认证与登录
- super_user / admin / viewer 权限控制
- 账号、站点、链接等资源范围裁剪
- 从中台同步日报数据到本地 SQLite
- 基于本地库输出账号/站点报表

重点模块：

- `app/auth`
  - 登录、token、当前用户依赖
- `app/users`
  - 用户管理、角色、状态、权限分配
- `app/resources`
  - 给前端返回“当前用户可见”的 accounts / nodes / sites / links
- `app/reports`
  - 报表接口、权限校验、币种展示换算
- `app/sync`
  - 同步任务、同步状态、从中台拉数据
- `app/models`
  - SQLite 业务表模型
- `alembic`
  - user_system 自己的数据库迁移

### 3.2 user_system/frontend

这是一个 React 前端，挂在 `/user-system/` 路径下，核心职责是：

- 登录
- 用户与权限管理
- 手动触发 sync jobs
- 查看 account / site 报表
- 让不同角色只看到自己有权限的数据

重点页面：

- `LoginPage`
- `UsersPage`
- `PermissionsPage`
- `SyncJobsPage`
- `AccountReportsPage`
- `SiteReportsPage`

说明：

- `LinkReportsPage` 已移除，不要再把它当现有功能。
- 报表页当前最重要的是账号、站点维度。

### 3.3 数据关系

user_system 不是原始采集系统，它依赖中台：

1. 中台先产出报表导出接口数据
2. user_system 后端调用中台接口做 sync
3. sync 结果写入 `user_system/backend/user_system.db`
4. 前端只读 user_system 本地库，不直接读中台库

也就是说：

- sync 成功不等于“中台一定有真实数据”
- 前端无数据，可能是权限问题，也可能是 sync 过来的就是空结果

## 4. 本地开发现状

当前建议的本地地址：

- frontend: `http://127.0.0.1:4174`
- backend: `http://127.0.0.1:8001`

说明：

- 之前经常有旧前端占用 `4173`，现在统一按 `4174` 认。
- backend 根路径 `/` 返回 `{"detail":"Not Found"}` 是正常的，不是启动失败。
- backend 健康检查用 `/health`。

本地默认登录（此前已验证可用）：

- 用户名：`admin`
- 密码：`admin123`

## 5. 生产环境现状

### 5.1 线上地址与机器

- `user_system` 当前线上域名：[`https://alldata.xin/user-system/`](https://alldata.xin/user-system/)
- VPS：`97.64.83.22`

### 5.2 线上服务位置

- 后端服务名：`adx-user-system`
- 后端目录：`/srv/adx-account-isolated-collector/user_system/backend`
- 前端静态目录：`/srv/adx-account-isolated-collector/user_system/frontend/dist/`
- 线上 env：`/srv/adx-account-isolated-collector/deploy/vps/env/adx-user-system.env`
- 线上数据库：`/srv/adx-account-isolated-collector/user_system/backend/user_system.db`

### 5.3 Nginx 实际配置位置

- 主站配置：`/www/server/panel/vhost/nginx/alldata.xin.conf`
- 扩展配置：`/www/server/panel/vhost/nginx/extension/alldata.xin/user-system.conf`

### 5.4 一个容易踩坑的事实

仓库里的部署文档有过期信息。尤其是：

- `deploy/vps/user-system/README.md`
- `deploy/vps/nginx/user-system.conf`

历史上写的是 `api.wangmengmeng.fun`，但当前 user_system 的实际线上域名是 `alldata.xin`。

## 6. 这次会话到底改了什么

### 6.1 币种功能语义被纠正了

最初的实现更像“直接改账号币种”，这会导致一个逻辑问题：

- 如果真实账号源数据是 `HKD`
- 但页面默认显示 `USD`
- 那么不能靠“把账号币种改成 USD”来解决

现在改成两层语义：

- `managed_accounts.currency`：账号原始币种 / 源币种
- `display_currency`：报表展示币种

后端会在返回报表前做：

- `source currency -> display currency` 的换算

涉及文件：

- [user_system/backend/app/exchange_rates.py](D:/code/adx-account-isolated-collector/user_system/backend/app/exchange_rates.py)
- [user_system/backend/app/reports/router.py](D:/code/adx-account-isolated-collector/user_system/backend/app/reports/router.py)
- [user_system/backend/app/reports/service.py](D:/code/adx-account-isolated-collector/user_system/backend/app/reports/service.py)
- [user_system/backend/app/models/managed_account.py](D:/code/adx-account-isolated-collector/user_system/backend/app/models/managed_account.py)
- [user_system/backend/alembic/versions/20260611_0003_add_account_currency.py](D:/code/adx-account-isolated-collector/user_system/backend/alembic/versions/20260611_0003_add_account_currency.py)
- [user_system/frontend/src/pages/AccountReportsPage.tsx](D:/code/adx-account-isolated-collector/user_system/frontend/src/pages/AccountReportsPage.tsx)
- [user_system/frontend/src/lib/api.ts](D:/code/adx-account-isolated-collector/user_system/frontend/src/lib/api.ts)
- [user_system/frontend/src/types/api.ts](D:/code/adx-account-isolated-collector/user_system/frontend/src/types/api.ts)

当前前端语义：

- `Account Source Currency`：设置账号原始币种
- `Display Currency`：控制报表显示币种

### 6.2 viewer 资源接口的权限问题修了

用户反馈场景：

- super_user 给 `DY` 分配了 1 个 account、5 个 site
- 但 `DY` 登录后报表页显示 `Forbidden`
- 没有 account/site 可选

根因不是“权限没写进去”，而是：

- 前端报表页先调用 `/api/v1/resources`
- 旧实现只允许 `super_user` / `admin`
- `viewer` 直接 403
- 所以前端看起来像“没有资源、没有权限”

修复后：

- `viewer` 允许访问 `/api/v1/resources`
- 返回值按 viewer 实际有效权限裁剪

涉及文件：

- [user_system/backend/app/resources/router.py](D:/code/adx-account-isolated-collector/user_system/backend/app/resources/router.py)
- [user_system/backend/app/resources/service.py](D:/code/adx-account-isolated-collector/user_system/backend/app/resources/service.py)
- [user_system/backend/tests/test_resource_router.py](D:/code/adx-account-isolated-collector/user_system/backend/tests/test_resource_router.py)

修复后的行为：

- `super_user`：可见全部资源
- `admin`：按自己 scope 派生资源
- `viewer`：
  - accounts：按有效 site/link 权限反推
  - nodes：按有效 site/link 权限反推
  - sites：仅返回自己有权限的 site
  - links：仅返回自己有权限的 link

在线上已验证服务层结果：

- `DY` 可见 account：`loshiny`
- `DY` 可见 node：`loshiny`
- `DY` 可见 5 个被分配的 site

注意：

- 我们没有 DY 的真实密码，所以没法做最终浏览器登录验收。
- 如果线上用户仍看到旧 `Forbidden`，先让对方退出登录、硬刷新、再重新登录。

### 6.3 线上数据库不是没了

曾经出现“部署后登录没有数据”的疑问，已确认：

- 线上原数据库没有被删
- 生产库仍在：`/srv/adx-account-isolated-collector/user_system/backend/user_system.db`

还额外做过备份：

- `/srv/adx-account-isolated-collector/user_system/backend/user_system.db.bak-20260613-040520`

### 6.4 线上部署时补过一次 migration

这次线上最关键的一次真实故障是：

- 新代码依赖 `managed_accounts.currency`
- 但线上当时缺少这列
- 导致生产代码和生产 schema 不匹配

后来已补齐并执行：

- model 更新
- migration 文件上传
- `alembic upgrade head`

线上当前 head：

- `20260611_0003_add_account_currency`

## 7. 目前已经确认的线上问题归因

### 7.1 2026-06-13 `loshiny.com` 报表无数据，不是 user_system 同步逻辑写坏了

用户反馈：

- 数据中台已经有 `loshiny.com` 2026-06-13 的数据
- user_system 执行 sync jobs 显示成功
- 但 Account Data 看 2026-06-13 仍无数据

线上排查结论：

- `sync_jobs` 状态是 `success`
- `sync_job_items` 中 `account_daily` / `site_daily` / `link_daily` 都是 `success`
- user_system 本地库里：
  - `account_daily_reports` 在 `2026-06-13` 有 2 行，但 revenue 等值为 0
  - `site_daily_reports` 在 `2026-06-13` 为 0 行
- 直接查中台导出接口，返回的也是空/零结果

具体结论：

- `account-daily` 返回 `row_count=2`，总收入 `0.0`
- `site-daily` 返回 `row_count=0`
- `loshiny` 节点对这一天是 `source_state = success`，但 `row_count = 0`

因此现在更准确的说法是：

- user_system sync 成功
- 但 sync 到的是中台导出接口给出的空结果
- 这个问题更像中台 export / snapshot 链路问题，不是 user_system 前后端自身问题

## 8. 当前已知限制

### 8.1 币种换算不是历史汇率

当前实现已经解决“源币种和展示币种语义错位”的问题，但仍有一个明确限制：

- 现在用的是当前汇率表换算
- 不是按报表日期取历史汇率快照

所以它适合运营展示，不适合严格财务结算口径。

### 8.2 仓库里仍有一部分部署文档是旧域名

如果后面继续整理部署文档，需要统一把：

- `api.wangmengmeng.fun`

替换为当前实际生效的：

- `alldata.xin`

同时校验 nginx 路径和前端入口路径是否一致。

## 9. 本地与线上怎么验证

### 9.1 本地

backend：

```powershell
cd D:\code\adx-account-isolated-collector\user_system\backend
python -m pytest tests/test_health.py tests/test_resource_router.py tests/test_report_service.py
```

frontend：

```powershell
cd D:\code\adx-account-isolated-collector\user_system\frontend
npm test
npm run build
```

已确认通过的内容：

- `tests/test_health.py`
- `tests/test_resource_router.py`
- `tests/test_report_service.py`
- frontend `npm test`
- frontend `npm run build`

### 9.2 线上

至少要验证这些：

1. `curl http://127.0.0.1:8001/health`
2. `systemctl status adx-user-system --no-pager`
3. 打开 [`https://alldata.xin/user-system/`](https://alldata.xin/user-system/)
4. super_user 登录后检查：
   - 用户管理
   - 权限分配
   - Sync Jobs
   - Account Reports
5. viewer 登录后检查：
   - 是否还能看到 `Forbidden`
   - 是否能看到被授权的 account / site

## 10. 这次会话已经做过的生产动作

已做过：

- 上传前后端相关修复代码到线上 VPS `97.64.83.22`
- 补传缺失 migration / model
- 执行 user_system alembic upgrade
- 重启 `adx-user-system`
- 修正 viewer 资源接口权限

代码/数据库备份痕迹：

- DB 备份：
  - `/srv/adx-account-isolated-collector/user_system/backend/user_system.db.bak-20260613-040520`
- 部署备份目录：
  - `/srv/adx-account-isolated-collector/tmp/deploy-backups/20260612-230457`
  - `/srv/adx-account-isolated-collector/tmp/deploy-backups/20260613-045102`
  - `/srv/adx-account-isolated-collector/tmp/deploy-backups/20260613-045405`

## 11. 给下一位接手者的建议

先判断问题属于哪一类，再动代码：

1. `viewer/admin 看不到资源`
   - 先查 `/api/v1/resources` 是否 403
   - 再查数据库里是否真有权限记录

2. `sync 成功但页面没数据`
   - 先查 user_system 本地库
   - 再直接查中台导出接口返回的 row_count
   - 不要先怀疑前端

3. `币种显示不对`
   - 先区分“账号源币种”与“报表展示币种”
   - 再判断是否涉及历史汇率问题

4. `线上和文档不一致`
   - 先以服务器实际配置为准
   - 仓库部署文档需要人工回填校正

## 12. 可直接发给新会话的提示词

```text
你只负责 user_system。先阅读：
1. docs/session-handoff-user-system.md
2. docs/2026-06-11-prod-data-sync-to-local.md
3. docs/2026-06-03-project-handover.md
4. user_system/backend/app/main.py
5. user_system/frontend/src/router.tsx

然后基于当前仓库和当前线上现状继续处理。优先处理 user_system 的前后端、权限、报表、同步、UI 问题。不要主动扩展到中台节点部署，除非我明确要求。动手前先核对仓库现状和线上实际配置，不要拿旧文档当事实。
```
