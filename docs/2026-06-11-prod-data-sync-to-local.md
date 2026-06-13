# 生产数据同步到本地

这份文档用于把线上已发布环境的数据拉回当前仓库，覆盖本地开发使用的数据库。

## 当前项目里要同步的生产数据

### 1. 中台主库

- 服务器：`97.64.83.11`
- 远端文件：`/srv/adx-account-isolated-collector/backend/control_plane.db`
- 本地目标：`backend/control_plane.db`
- 说明：这是当前中台业务主库，实际运行中使用的是 SQLite 文件。

### 2. 用户系统主库

- 服务器：`97.64.83.22`
- 远端文件：`/srv/adx-account-isolated-collector/user_system/backend/user_system.db`
- 本地目标：`user_system/backend/user_system.db`
- 说明：这是用户系统的本地业务库，同样是 SQLite 文件。

### 3. 节点侧 MySQL 数据

- 服务器：`97.64.83.11`
- 数据库：
  - `adx_data`
  - `adx_data_stones`
  - `adx_data_loshiny`
- 说明：这些库承载节点抓数结果。当前本地开发默认不会直接消费它们，但建议一起 dump 下来，便于排查节点侧问题或后续做本地还原。

## 已提供脚本

脚本路径：

- [scripts/sync_prod_data_to_local.py](D:/code/adx-account-isolated-collector/scripts/sync_prod_data_to_local.py)

功能：

- 先备份本地现有 SQLite 库
- 从生产服务器下载中台和用户系统 SQLite 数据库
- 覆盖本地开发库
- 同时导出节点侧 MySQL SQL dump
- 将所有产物写入 `tmp/prod-sync/<timestamp>/`

## 使用方式

在仓库根目录执行：

```bash
python scripts/sync_prod_data_to_local.py ^
  --mid-host 97.64.83.11 ^
  --mid-user root ^
  --mid-password YOUR_MID_PASSWORD ^
  --user-host 97.64.83.22 ^
  --user-user root ^
  --user-password YOUR_USER_PASSWORD
```

执行完成后会得到：

- `backend/control_plane.db` 已替换为生产快照
- `user_system/backend/user_system.db` 已替换为生产快照
- `tmp/prod-sync/<timestamp>/local-before/` 本地旧库备份
- `tmp/prod-sync/<timestamp>/downloads/` 远端 SQLite 原始副本
- `tmp/prod-sync/<timestamp>/mysql/*.sql` 节点侧 MySQL dump
- `tmp/prod-sync/<timestamp>/summary.json` 本次同步摘要

## 本地启动建议

同步完成后，建议按这个顺序启动本地环境：

1. 启动中台 backend
2. 启动 user_system backend
3. 启动 user_system frontend
4. 先验证登录、权限、报表页面，再开始改代码

## 注意事项

- 这个动作会覆盖本地开发库，所以脚本会先自动备份。
- `tmp/` 已加入 `.gitignore`，不会把生产导出物误提交进仓库。
- 节点侧 MySQL dump 当前只是下载保存；如果后面要在本地恢复 MySQL，我再给你补一套导入命令。
