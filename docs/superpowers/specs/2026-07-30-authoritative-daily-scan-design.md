# 权威日报资格扫描设计

## 目标

用户系统每 10 分钟扫描灰度节点的权威日报资格。扫描只在账号本地时区次日 02:00 后、最近三个已结束业务日、本地账号日报缺失且没有同节点同日期活跃任务时，执行一次纯日报同步。

## 边界

- 小时同步继续由每小时 `HH:56` 的独立 timer 执行。
- 日报扫描不得调用小时接口，也不得删除或覆盖已有小时表。
- 对外报表 API 仍然只读，不能触发同步；日报扫描只调用受 `super_user` 保护的内部同步接口。
- 只处理 `REPORT_GRAY_NODE_KEYS` 中的节点。

## 后端流程

新增权威日报运行入口，接收 `node_id` 和 `report_date`。服务按以下顺序判断：

1. 节点属于灰度集合。
2. 根据账号 `default_display_timezone` 计算 `report_date + 1 天 02:00`；当前时间已到该时刻。
3. `account_daily_reports` 尚无该账号、该日期记录。
4. `sync_jobs` 中不存在相同 `authoritative_daily:<node_id>`、相同日期且状态为 `pending/running` 的任务。
5. 满足条件后复用现有同步服务，以 `report_scope=daily` 拉取并 upsert 账户日报和站点日报。

任务失败不会形成永久阻塞；失败状态不属于活跃任务，后续扫描可以重试。已有日报是最终幂等条件。

## 日报入库修复

`_sync_reports_for_date` 将小时和日报处理改成独立分支。只要中台日报接口返回数据，就直接 upsert 到 `account_daily_reports` 和 `site_daily_reports`，不再检查是否存在小时快照，也不清理小时快照。

## 调度

现有 `auto-sync.sh` 只负责小时同步。新增 `authoritative-daily-sync.sh`：读取灰度节点与账号时区，计算每个账号最近三个符合窗口的日期，并调用内部权威日报入口。新增 systemd service/timer，以 `OnUnitActiveSec=10min` 运行，并与小时任务共用文件锁避免重叠。

## 验收

- 本地 02:00 前返回 `not_ready`，不创建同步任务。
- 本地 02:00 后、日报缺失时只执行一次日报同步。
- 已有日报或活跃任务时跳过。
- 失败任务允许下一轮重试。
- 已有小时表时日报仍写入，小时表保持不变。
- 非灰度节点不能通过该入口新增报表。

