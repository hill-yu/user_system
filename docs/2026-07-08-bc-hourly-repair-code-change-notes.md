# BC 账号小时数据修复代码改动说明

## 背景

本次排查的直接现象是：

- `BC` 名下账号在账号报表、站点报表中缺少 `Requests` 指标。
- 线上 `sync_jobs` 明细显示，部分日期没有走 `account_hourly` / `site_hourly`，而是落到了 `account_daily_fallback` / `site_daily_fallback`。
- 中台 `account-hourly`、`site-hourly` 实际上在这些日期有数据，但本地库中的小时快照曾被错误覆盖或未补齐。

进一步核对代码与线上数据后，确认问题不是前端隐藏字段，而是同步层存在两个风险：

1. 当小时接口临时返回空数组时，同步逻辑会退回日报。
2. 退回日报之前，会先清掉本地该日已有的小时快照，再写入日报。

这会导致一种危险场景：

- 上游小时接口只是“暂时空”或“当次同步异常空”。
- 本地原本已经有正确的小时快照。
- 同步任务仍然把本地小时快照删掉，并写入 `requests=0` 的日报 fallback 数据。

因此，本次代码改动的目标不是单纯“补数据”，而是先补上保护逻辑，避免后续再次发生“正确小时数据被 fallback 覆盖”的破坏性行为。

## 本次实际改动的代码文件

- [backend/app/sync/service.py](/abs/path/D:/code/adx-user-system/backend/app/sync/service.py)
- [backend/tests/test_sync_service.py](/abs/path/D:/code/adx-user-system/backend/tests/test_sync_service.py)

说明：

- 本文只整理本次会话中围绕同步保护逻辑和回归测试的代码改动。
- 线上补跑、线上数据清理、线上库备份属于运维执行动作，不属于代码层改动，因此不在本文中作为“代码变更”描述。

## 改动原因

### 1. 为日报 fallback 增加“保护已有小时快照”的门槛

在旧逻辑里，只要某日小时接口返回空，代码就会进入 fallback 分支，并执行：

- 清理该日对应的本地小时快照
- 写入日报数据
- 记录 `account_daily_fallback` / `site_daily_fallback`

这在“小时接口真的没有数据”时还能接受，但在“小时接口临时空、同步过程异常、时序异常”时会造成数据倒退。

因此需要增加一层保护：

- 如果 fallback 目标日期在本地已经存在小时快照，则不要清理小时快照。
- 同时不要再写入日报 fallback 行。
- 只记录一次“已跳过 fallback，因为本地已有小时快照”的同步明细。

### 2. 统一处理 daily 场景下 `requests` 缺失的问题

中台日报接口在部分场景下不提供 `requests` 字段，或者提供的 `requests=0` 并不能表达真实请求量。

为避免写库时把 `requests` 永久落成错误的 `0`，需要在同步入库阶段加入更安全的取值策略：

- 如果 `requests > 0`，使用真实 `requests`
- 否则用 `responses_served` 作为兜底

这个逻辑并不改变小时数据本身的来源，而是防止日报 fallback 入库时把“明显不合理的 0”直接写死。

## 具体改动说明

### 一、`backend/app/sync/service.py`

#### 1. 新增 `_safe_requests(...)`

位置：

- [backend/app/sync/service.py](/abs/path/D:/code/adx-user-system/backend/app/sync/service.py:80)

作用：

- 统一计算写库时的 `requests`
- 优先使用上游返回的 `requests`
- 当 `requests` 缺失或为 `0` 时，用 `responses_served` 兜底

改动效果：

- 减少日报 fallback 场景下把 `requests=0` 写入本地库的概率
- 让后续展示层至少不会永远读到明显失真的 `0`

#### 2. 新增 `_has_account_hourly_snapshot_for_daily_rows(...)`

位置：

- [backend/app/sync/service.py](/abs/path/D:/code/adx-user-system/backend/app/sync/service.py:190)

作用：

- 根据日报行中的 `report_date` 和账号时区，计算该日对应的小时快照时间窗口
- 检查本地 `account_hourly_reports` 中是否已经存在该窗口内的小时数据

改动效果：

- 在进入 `account_daily` fallback 前，先判断本地是否已有可用小时快照
- 避免误删已经存在的小时数据

#### 3. 新增 `_has_site_hourly_snapshot_for_daily_rows(...)`

位置：

- [backend/app/sync/service.py](/abs/path/D:/code/adx-user-system/backend/app/sync/service.py:220)

作用：

- 和账号级保护逻辑一致，但作用于 `site_hourly_reports`

改动效果：

- 在站点日报 fallback 前，先确认本地是否已有对应站点小时快照
- 防止站点级小时数据被日报覆盖

#### 4. 修改账号日报 fallback 分支

位置：

- [backend/app/sync/service.py](/abs/path/D:/code/adx-user-system/backend/app/sync/service.py:651)

旧行为：

- 只要进入 fallback，就直接清理小时快照并写入日报

新行为：

- 如果 `account_daily_rows` 存在，且本地已有该日期小时快照
  - 不清小时快照
  - 不写日报 fallback
  - 只写 `SyncJobItem(resource_type="account_daily_fallback_skipped_existing_hourly")`
- 否则保持原 fallback 行为

改动效果：

- 将原先的破坏性 fallback 改为“有条件 fallback”
- 保证“已有小时数据”优先级高于“当天拉到的日报 fallback”

#### 5. 修改站点日报 fallback 分支

位置：

- [backend/app/sync/service.py](/abs/path/D:/code/adx-user-system/backend/app/sync/service.py:709)

新行为与账号级一致：

- 本地已有该站点该日小时快照时，跳过 fallback
- 记录 `site_daily_fallback_skipped_existing_hourly`

改动效果：

- 站点层面也具备同样的保护能力
- 避免站点报表比账号报表更早退化成日报脏数据

#### 6. 将 `_safe_requests(...)` 应用到 4 个写库入口

位置：

- [backend/app/sync/service.py](/abs/path/D:/code/adx-user-system/backend/app/sync/service.py:499)
- [backend/app/sync/service.py](/abs/path/D:/code/adx-user-system/backend/app/sync/service.py:519)
- [backend/app/sync/service.py](/abs/path/D:/code/adx-user-system/backend/app/sync/service.py:561)
- [backend/app/sync/service.py](/abs/path/D:/code/adx-user-system/backend/app/sync/service.py:579)

覆盖范围：

- `account_hourly`
- `account_daily`
- `site_hourly`
- `site_daily`

改动效果：

- 同步入库时对 `requests` 字段的处理逻辑统一
- 避免不同表之间对 `requests` 的处理方式不一致

### 二、`backend/tests/test_sync_service.py`

#### 1. 新增“已有小时快照时跳过 fallback”的回归测试

位置：

- [backend/tests/test_sync_service.py](/abs/path/D:/code/adx-user-system/backend/tests/test_sync_service.py:1174)

测试名：

- `test_sync_preserves_existing_hourly_snapshot_when_daily_fallback_would_overwrite_target_day`

测试覆盖的场景：

- 本地已有某日小时快照
- 上游小时接口当次返回空
- 上游日报接口返回非空
- 同步逻辑不应删除已有小时快照
- 同步逻辑不应写入新的日报 fallback 行
- `SyncJobItem` 应记录 `*_fallback_skipped_existing_hourly`

意义：

- 直接覆盖这次线上事故的高风险路径
- 确保后续修改不会把保护逻辑回退掉

#### 2. 新增“小时接口临时空时保留已有小时快照”的回归测试

位置：

- [backend/tests/test_sync_service.py](/abs/path/D:/code/adx-user-system/backend/tests/test_sync_service.py:1438)

测试名：

- `test_sync_preserves_existing_hourly_snapshot_when_hourly_upstream_is_temporarily_empty`

测试覆盖的场景：

- 中台小时接口临时返回空
- 本地已有有效小时快照
- 同步结果必须保留小时数据，且不写日报

意义：

- 将“上游临时空”这个更贴近生产故障的情形固定为自动化回归用例

## 改动后的效果

### 1. 同步任务更安全

改动前：

- 只要进入日报 fallback，就可能把已有小时数据删掉

改动后：

- 本地已有小时快照时，fallback 会被主动跳过
- 同步不再轻易把小时数据回退成日报数据

### 2. `Requests` 指标更稳定

改动前：

- 报表缺少 `requests` 常常是因为小时被删、日报 `requests=0`

改动后：

- 已有小时数据会被优先保住
- 日报写库时也不再无脑写入 `requests=0`

### 3. 同步明细更可追踪

新增的 `SyncJobItem.resource_type`：

- `account_daily_fallback_skipped_existing_hourly`
- `site_daily_fallback_skipped_existing_hourly`

效果：

- 后续排查时可以明确区分：
  - 是真的走了日报 fallback
  - 还是因为本地已有小时快照而主动跳过 fallback

## 本次改动没有解决的内容

为了控制风险，这次代码层改动没有处理以下事项：

### 1. 没有改造报表查询层的“按缺口混合回退”逻辑

当前报表查询逻辑仍然是：

- 查询区间内只要命中小时数据
- 整段查询就优先返回小时聚合结果
- 不会再对缺失日期按天补日报

因此，若某个区间存在“部分日期有小时、部分日期无小时”，页面上仍可能出现日期断档。

### 2. 没有在代码中内置“历史脏数据自动清理任务”

本次线上历史脏数据清理是通过人工审核后执行的定向操作完成的，不是本次代码层的一部分。

### 3. 没有根治“中台某天小时接口为什么返回空”

本次修复的重点是防破坏和可恢复，不是追溯上游所有小时空返回的根因。

## 验证结果

本地已执行并通过：

```bash
python -m pytest tests/test_sync_service.py
```

结果：

- `10 passed`

说明：

- 本次新增保护逻辑和相关同步回归测试已在本地通过

## 结论

本次代码改动的核心价值是：

1. 把“日报 fallback 误删小时快照”的高风险行为拦住。
2. 把 `requests` 写库逻辑统一收敛，降低 `0` 值脏数据继续扩散的概率。
3. 用自动化测试把本次事故路径固化为回归场景，避免后续再次复发。

如果后续要继续完善，建议下一阶段重点处理：

- 报表查询层按日期缺口混合使用“小时 + 日报”的逻辑
- 历史脏数据清理脚本化
- 对小时接口空返回增加更明确的审计日志与告警
