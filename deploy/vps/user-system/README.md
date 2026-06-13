# User System VPS Deployment

## Overview

`user_system` 是独立于中台主后台的用户报表系统：

- 前端：React 静态站点
- 后端：FastAPI 服务
- 数据库：本地 SQLite
- 数据来源：中台导出的报表接口

它的职责不是采集原始数据，而是：

- 同步中台整理后的 account / site / link 报表
- 提供用户、角色、权限、报表查询
- 根据角色裁剪可见资源范围

## Actual Production Topology

当前线上实际生效环境：

- 域名：[`https://alldata.xin/user-system/`](https://alldata.xin/user-system/)
- VPS：`97.64.83.22`
- backend 监听：`127.0.0.1:8001`
- systemd 服务名：`adx-user-system`

当前线上目录：

- 后端目录：`/srv/adx-account-isolated-collector/user_system/backend`
- 前端目录：`/srv/adx-account-isolated-collector/user_system/frontend`
- 前端构建目录：`/srv/adx-account-isolated-collector/user_system/frontend/dist`
- env 文件：`/srv/adx-account-isolated-collector/deploy/vps/env/adx-user-system.env`
- 数据库：`/srv/adx-account-isolated-collector/user_system/backend/user_system.db`

Nginx 实际位置：

- 主配置：`/www/server/panel/vhost/nginx/alldata.xin.conf`
- 扩展配置：`/www/server/panel/vhost/nginx/extension/alldata.xin/user-system.conf`

## Architecture

```text
Browser -> Nginx (/user-system/) -> React frontend (static files)
Browser -> Nginx (/user-system/api/) -> User System Backend (FastAPI :8001)
User System Backend -> Mid-Platform export APIs
User System Backend -> SQLite (local)
```

## Important Reality Check

仓库里一些历史文档仍然写着 `api.wangmengmeng.fun`。那是旧信息。

当前 user_system 真正上线入口是：

- [`https://alldata.xin/user-system/`](https://alldata.xin/user-system/)

如果文档、nginx 样例、环境说明和线上不一致，优先以服务器实际配置为准。

## Quick Start (VPS)

### 1. Backend setup

```bash
mkdir -p /srv/adx-account-isolated-collector/user_system/backend
cd /srv/adx-account-isolated-collector/user_system/backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

配置环境变量：

```bash
cp /srv/adx-account-isolated-collector/deploy/vps/env/adx-user-system.env.example /srv/adx-account-isolated-collector/deploy/vps/env/adx-user-system.env
```

然后手动编辑：

- `SECRET_KEY`
- `MID_PLATFORM_BASE_URL`

当前线上 env 文件在：

- `/srv/adx-account-isolated-collector/deploy/vps/env/adx-user-system.env`

### 2. Run migrations

```bash
cd /srv/adx-account-isolated-collector/user_system/backend
source .venv/bin/activate
alembic upgrade head
```

注意：

- 最近一次线上修复依赖 `managed_accounts.currency`
- 对应迁移是 `20260611_0003_add_account_currency`
- 如果代码更新后报 schema 错，先查 alembic head

### 3. Create initial super_user

```bash
source .venv/bin/activate
python -c "
from app.database import SessionLocal
from app.models.user import User
from app.auth.security import hash_password
db = SessionLocal()
user = User(username='root', password_hash=hash_password('changeme'), role='super_user', status='active')
db.add(user)
db.commit()
print('Super user created')
"
```

### 4. Systemd service

```bash
sudo cp /srv/adx-account-isolated-collector/deploy/vps/systemd/adx-user-system.service /etc/systemd/system/adx-user-system.service
sudo systemctl daemon-reload
sudo systemctl enable adx-user-system
sudo systemctl restart adx-user-system
sudo systemctl status adx-user-system --no-pager
curl http://127.0.0.1:8001/health
```

说明：

- backend 根路径 `/` 返回 404 是正常现象
- 健康检查请看 `/health`

### 5. Frontend

```bash
cd /srv/adx-account-isolated-collector/user_system/frontend
npm install
npm run build
```

构建结果应在：

- `/srv/adx-account-isolated-collector/user_system/frontend/dist`

### 6. Nginx

Baota 面板当前实际站点是 `alldata.xin`，不是旧文档里的 `api.wangmengmeng.fun`。

配置变更后建议执行：

```bash
sudo /www/server/nginx/sbin/nginx -t
sudo /www/server/nginx/sbin/nginx -s reload
```

## Verification

### Backend

```bash
curl http://127.0.0.1:8001/health
sudo systemctl status adx-user-system --no-pager
```

### Frontend

浏览器打开：

- [`https://alldata.xin/user-system/`](https://alldata.xin/user-system/)

### Functional smoke checks

super_user 登录后至少检查：

1. 登录是否成功
2. Users 页面是否正常
3. Permissions 页面是否能分配 account / site
4. Sync Jobs 是否能触发同步
5. Account Reports / Site Reports 是否可打开

viewer 登录后至少检查：

1. `/api/v1/resources` 是否不再返回 403
2. 是否能看到被授权的 account / site
3. 报表页是否仍出现 `Forbidden`

## Known Production Notes

### Currency behavior

当前币种语义是：

- `managed_accounts.currency` = 账号源币种
- `display_currency` = 报表展示币种

报表查询时会做源币种到展示币种换算。

已知限制：

- 现在使用的是当前汇率表
- 不是按报表日期回放历史汇率

### Sync behavior

如果出现“sync 成功但报表无数据”，不要立刻怀疑 user_system 写库失败。

先检查：

1. user_system 本地 SQLite 有没有对应行
2. 中台导出接口返回的是不是本来就为空

2026-06-13 的 `loshiny` 问题已经确认属于这一类：

- sync job 成功
- user_system 同步到的是中台返回的空/零数据

## Operational Safety

生产库位置：

- `/srv/adx-account-isolated-collector/user_system/backend/user_system.db`

建议每次部署前先备份：

```bash
cp /srv/adx-account-isolated-collector/user_system/backend/user_system.db /srv/adx-account-isolated-collector/user_system/backend/user_system.db.bak-$(date +%Y%m%d-%H%M%S)
```

最近一次已知备份：

- `/srv/adx-account-isolated-collector/user_system/backend/user_system.db.bak-20260613-040520`
