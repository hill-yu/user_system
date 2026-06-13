# 双会话协作工作流

你想开的两个窗口，建议这样分：

## 窗口 A：User System

负责：

- `user_system/frontend`
- `user_system/backend`
- 权限、报表、同步、登录、UI

启动提示词：

```text
先读 docs/session-handoff-user-system.md，然后只处理 user_system 相关问题。
```

## 窗口 B：中台与节点

负责：

- 中台 backend
- collector
- 新节点接入
- OAuth / 代理 / cron / systemd / PHP 接口

启动提示词：

```text
先读 docs/session-handoff-platform-and-nodes.md，然后只处理中台与节点问题。
```

## 最重要的原则

### 1. 不要靠聊天历史继承

新窗口最稳的方式不是“让模型猜”，而是：

- 先读 handoff 文档
- 再读对应关键代码
- 再开始干活

### 2. 每个窗口只负责一个边界

这样不会互相污染上下文。

### 3. 每做完一轮，回写 handoff

把下面内容写回对应 handoff 文档：

- 做了什么
- 现在卡在哪
- 下一步是什么

## 推荐操作顺序

1. 当前窗口保留一个主会话
2. 新开窗口 A，粘贴 `user_system` 启动提示词
3. 新开窗口 B，粘贴“中台与节点”启动提示词
4. 以后每次切换会话前，先更新 handoff 文档

这样基本就能做到“近似继承记忆”，而且比纯聊天历史更稳。
