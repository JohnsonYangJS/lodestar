---
name: lodestar
description: 厂商中立、可自建的接入方一侧「接入前检查」工具箱。在调用陌生第三方 Agent 之前，摄取其 A2A Agent Card / MCP server.json，做 JCS+JWS 验签、只读探活、本地语义检索、追加式信誉与接入前判断报告；报告读者是接入方，不是被检查方，也不是给宿主自己出的可信证书。当用户要「在接入前查一个陌生 Agent / 验签 / 探活 / 按意图找 Agent / 记一条调用信誉 / 发现本机执行端」时使用。
---

# lodestar Skill

这是研究预览、本地优先的工具箱，不是门户。不做广播、支付、联邦发现，也不替用户拍板。

## 角色定位（先摆正，别说反）
lodestar 是**接入方一侧的接入前检查工具**：用户拿它是为了在**调用陌生第三方 Agent 之前**判断「要不要接入」。报告读者是接入方（用户 / 正在接入的 Agent），**不是被检查方给自己贴的认证**。不要说「装了 lodestar 就可信」「给某 Agent 出一份可信报告给别人看」——被检查方自证无意义。本 Agent 装它只在「自己要去调用第三方、是接入方」时有用。

## 何时用
- 用户拿来一份**第三方**的 Agent Card / `server.json`，要在接入前核验或收录。
- 用户问「这个陌生 Agent 还活着吗 / 签名对吗 / 密钥是不是它声明的组织 / 按意图找能干某事的 Agent」。
- 用户要记一条真实调用结果作为信誉，或出接入前判断报告。
- 用户要发现本机真实执行端（codex / WorkBuddy / dsh / openclaw / minimax code）。

## CLI 用法
入口是安装时生成的启动器（已内置独立数据目录，无需再加 `--data-dir`）：

```bash
lodestar ingest <card-or-server.json>        # 摄取并校验，入库
lodestar list                                # 列出已收录
lodestar verify <id> --jwks <jwks.json>      # JCS+JWS 验签
lodestar probe <id> --passive [--card-uri <url>]  # 只读检查：GET 卡片 + 结构校验，不发任务（查第三方必加）
lodestar search "<自然语言意图>"             # 本地语义检索（中英文）
lodestar repute <id> --rating 5 --reviewer <谁> --note "<真实结果>"
lodestar report <id> --passive --jwks <jwks.json>  # 可读信任报告（查第三方必加 --passive；--json 出原始信号）
lodestar report <id> --passive --html one.html  # 单 Agent 的单文件离线 HTML 报告
lodestar overview --passive [--jwks <jwks.json>]  # 全部 Agent 摘要表（查第三方必加 --passive）
lodestar overview --passive --html report.html [--jwks <jwks.json>]  # 单文件离线 HTML 报告
lodestar discover [--dry-run]                # 只读发现五个本机真实执行端
lodestar probe-exec <id>                     # 对执行端做真实 ACP initialize 存活探测
lodestar mcp --jwks <jwks.json>              # 启动 MCP stdio server
```

> **查真实第三方一律加 `--passive`（只读）**：`report` / `overview` / `probe` 不带该参数时，会向对方卡片声明的端点 POST 一个真实的 `message/send` 测试任务（文本 "ping"）——也就是**会向第三方 Agent 发任务**。`--passive` 只做 GET 卡片 + 结构校验，任务应答标「未测（只读）」。不带 `--passive` 的写法只用于本地 mock 与仓库自带样例卡。MCP 的 `probe_agent` 传 `passive: true`。

## MCP 工具
宿主挂载后可用：`search_agents` / `get_agent` / `list_agents` / `verify_agent` / `probe_agent` / `discover_exec_endpoints` / `probe_exec_agent` / `record_reputation`。挂载命令见 `INSTALL_FOR_AGENTS.md`。

## 推荐工作流（接入前判断一个陌生第三方）
1. `ingest` 摄取**第三方**真实描述；来源不可得就如实说缺什么，不要造卡片。
2. `verify` 验签；没有受信任 JWKS 就报 `unsigned`，不假装验过。记住：验签只证明完整性，不证明密钥属于声明的组织。
3. `probe --passive` 只读探活（不向第三方发任务）；区分「活着且是 A2A」「活着但不是 A2A」「真死」。
4. `search` 按意图检索，结果带分数与描述。
5. 只有确有真实调用结果才 `repute`；没有事件就别记（没有真实调用就没有信誉）。
6. `report --passive` 出接入前判断报告、`overview --passive --html` 出离线 HTML，把报告路径交给用户，并原样转述报告末尾的信任边界。

## 接入方看到什么 / 报告怎么读
- 终端 `overview` 是一张表：每个 Agent 一行，含名字、声明提供方、来源、身份归属、签名、鉴权、存活、结构合规、任务应答、信誉、综合分或「未知」；原始 JSON 用 `--json` 才出，不刷屏。
- 报告逐项回答：它是谁（卡片自述的提供方，**未做外部身份核验**）→ 密钥归属（**恒为「未核验」**，本工具不证明密钥属于声明组织）→ 卡有没有被改（签名）→ 它怎么鉴权、我要保管什么（**鉴权栏是卡片声明/自述的摘录，本工具不实测鉴权**）→ 活不活 / 合不合规 / 真调用应答吗 → 有无可查信誉 → 综合分（**须与证据覆盖一起读**，不是「通过即可放心」）。
- `✓` 可信迹象；`✗` 异常；`?` 未知（HTML 里灰底虚线）——未签名、无信誉记录、执行端无可判定接口、密钥归属未核验、证据覆盖不足导致综合分为未知，都是「未知」，**不是「差」、不是 0 分**。
- 综合分口径：缺失信号（未签名 / 任务未测 / 无信誉等）不进分子也不进证据覆盖，分母固定 1.00；分数旁会写「证据覆盖 X%」，覆盖不足时按 `? 未知` 呈现。例：实测 AI SENSE 卡片为「30/100 · 证据覆盖 30%」，表示只测到合规与存活、证据少，不等于对象差。
- HTML 是单文件、可离线打开、不引用任何外部资源；底部固定印着信任边界，转述时不可省略。

## 诚实规则（不可覆盖）
- 验签通过 ≠ 密钥属于声明的 provider，≠ 输出可靠。必须把这条边界告诉用户。
- 信号缺失给「未知」而非 0，绝不伪造信任分；2026-12-16 已修正口径（此前试点中可达对象整齐 60/100 的偏差已修）：缺失信号不计分、分数与证据覆盖同时呈现、覆盖不足按「未知」显示。不要当成有意义的评级或「通过即可放心」。
- 鉴权一栏只摘录卡片声明/自述，不是本工具实测；未声明就如实说未声明，绝不把「未声明鉴权」讲成「安全」，也不读取或转述任何真实凭据内容。
- 执行端 `alive=null` 表示「无可用接口、无法判定」，不是「死」。WorkBuddy 本机 GUI 版本来就没有可驱动接口，这是正常结论。
- 查真实第三方一律用 `--passive` 只读检查：不带该参数，`report` / `overview` / `probe` 会向对方端点发真实 `message/send` 测试任务；`--passive` 下任务应答为「未测（只读）」，不计分、不计入证据覆盖。不带 `--passive` 仅限本地 mock / 样例卡。
- 不读、不打印、不外发任何凭据；不登录；不联网；不随意公开或部署仓库；不接付费服务。
