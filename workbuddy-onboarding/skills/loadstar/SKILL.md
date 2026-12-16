---
name: loadstar
description: 厂商中立、可自建的 Agent 发现与信任工具箱。摄取 A2A Agent Card / MCP server.json 并做 JCS+JWS 验签、三路探活、本地语义检索、追加式信誉与综合报告；当用户要「查某个 Agent 可不可信 / 验签 / 探活 / 按意图找 Agent / 记一条调用信誉 / 发现本机执行端」时使用。
---

# loadstar Skill

这是研究预览、本地优先的工具箱，不是门户。不做广播、支付、联邦发现，也不替用户拍板。

## 何时用
- 用户拿来一份 Agent Card / `server.json`，要你核验或收录。
- 用户问「这个 Agent 还活着吗 / 签名对吗 / 按意图找能干某事的 Agent」。
- 用户要记一条真实调用结果作为信誉，或出综合报告。
- 用户要发现本机真实执行端（codex / WorkBuddy / dsh / openclaw / minimax code）。

## CLI 用法
入口是安装时生成的启动器（已内置独立数据目录，无需再加 `--data-dir`）：

```bash
loadstar ingest <card-or-server.json>        # 摄取并校验，入库
loadstar list                                # 列出已收录
loadstar verify <id> --jwks <jwks.json>      # JCS+JWS 验签
loadstar probe <id> [--card-uri <url>]       # is_healthy / conformance / task_conformance
loadstar search "<自然语言意图>"             # 本地语义检索（中英文）
loadstar repute <id> --rating 5 --reviewer <谁> --note "<真实结果>"
loadstar report <id> --jwks <jwks.json>      # 综合信任报告
loadstar discover [--dry-run]                # 只读发现五个本机真实执行端
loadstar probe-exec <id>                     # 对执行端做真实 ACP initialize 存活探测
loadstar mcp --jwks <jwks.json>              # 启动 MCP stdio server
```

## MCP 工具
宿主挂载后可用：`search_agents` / `get_agent` / `list_agents` / `verify_agent` / `probe_agent` / `discover_exec_endpoints` / `probe_exec_agent` / `record_reputation`。挂载命令见 `INSTALL_FOR_AGENTS.md`。

## 推荐工作流
1. `ingest` 摄取真实描述；来源不可得就如实说缺什么，不要造卡片。
2. `verify` 验签；没有受信任 JWKS 就报 `unsigned`，不假装验过。
3. `probe` 探活；区分「活着且是 A2A」「活着但不是 A2A」「真死」。
4. `search` 按意图检索，结果带分数与描述。
5. 只有确有真实调用结果才 `repute`；没有事件就别记。
6. `report` 出综合报告，原样转述其中的信任边界说明。

## 诚实规则（不可覆盖）
- 验签通过 ≠ 密钥属于声明的 provider，≠ 输出可靠。必须把这条边界告诉用户。
- 信号缺失时综合分是「未知」，不是 0；绝不伪造信任分。
- 执行端 `alive=null` 表示「无可用接口、无法判定」，不是「死」。WorkBuddy 本机 GUI 版本来就没有可驱动接口，这是正常结论。
- 不读、不打印、不外发任何凭据；不登录；不联网；不随意公开或部署仓库；不接付费服务。
