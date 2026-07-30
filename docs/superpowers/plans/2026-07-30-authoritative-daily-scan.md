# 权威日报资格扫描实现计划

> **面向 AI 代理的工作者：** 必需子技能：使用 superpowers:subagent-driven-development（推荐）或 superpowers:executing-plans 逐任务实现此计划。步骤使用复选框（`- [ ]`）语法来跟踪进度。

**目标：** 实现每 10 分钟扫描、按账号时区次日 02:00 判断、最近三天补偿、幂等执行的权威日报同步，并解除小时表对日报入库的阻塞。

**架构：** 后端新增单节点单日期的权威日报资格入口，复用 `sync_jobs` 和现有同步服务；部署层将小时同步和日报扫描拆成两个 systemd timer。日报与小时入库在同步服务中互相独立。

**技术栈：** FastAPI、SQLAlchemy、pytest、Bash、systemd

---

### 任务 1：锁定日报独立入库行为

**文件：**
- 修改：`backend/tests/test_sync_service.py`
- 修改：`backend/app/sync/service.py`

- [ ] 将旧 fallback 测试改为断言已有小时表时仍写入账户日报和站点日报，并保持小时行不变。
- [ ] 运行目标测试，确认因日报仍被跳过而失败。
- [ ] 将小时和日报写入改成两个独立 `if` 分支，删除日报路径中的小时快照存在判断与清理。
- [ ] 运行目标测试，确认通过。

### 任务 2：实现权威日报资格入口

**文件：**
- 修改：`backend/app/sync/schemas.py`
- 修改：`backend/app/sync/router.py`
- 修改：`backend/app/sync/service.py`
- 修改：`backend/tests/test_sync_service.py`

- [ ] 添加本地 02:00 前跳过、已有日报跳过、活跃任务跳过、失败任务可重试、非灰度节点跳过的失败测试。
- [ ] 运行目标测试，确认入口或服务函数尚不存在。
- [ ] 添加请求/响应模型和 `POST /api/v1/sync/authoritative-daily/run`。
- [ ] 使用 `authoritative_daily:<node_id>` 作为可查询的任务类型，并复用 `run_sync(..., report_scope="daily")`。
- [ ] 运行目标测试，确认全部通过。

### 任务 3：拆分部署调度

**文件：**
- 修改：`deploy/vps/user-system/auto-sync.sh`
- 创建：`deploy/vps/user-system/authoritative-daily-sync.sh`
- 创建：`deploy/vps/systemd/adx-user-system-daily-sync.service`
- 创建：`deploy/vps/systemd/adx-user-system-daily-sync.timer`
- 修改：`deploy/vps/user-system/README.md`

- [ ] 从小时脚本移除日报循环。
- [ ] 新脚本解析账号时区，计算最近三个已进入本地 02:00 窗口的业务日并调用内部入口。
- [ ] timer 设置 `OnUnitActiveSec=10min`，与小时脚本共用锁。
- [ ] 使用 `bash -n` 验证两个脚本语法。

### 任务 4：记录、验证和提交

**文件：**
- 修改：`docs/问题记录.md`

- [ ] 追加问题背景、修复措施、影响范围、验证方式和回滚注意事项。
- [ ] 运行后端完整测试。
- [ ] 检查 `git diff --check` 和最终差异。
- [ ] 只暂存本次相关文件并创建 Git 提交。

