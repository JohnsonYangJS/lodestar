# 真实第三方实测：lodestar 在「查陌生 Agent」场景下的价值边界

研究预览阶段的实测记录，观测日期 **2026-12-16**。对象均来自公开注册表，检查全程只读（仅 HTTPS GET，未向任何第三方发送任务、未登录、未带凭据），原始响应与逐条记录只留在本地，不进公开仓库。

> **阅读须知**：本文所有负面观测（如「某对象描述取不到」「某条目被注册表标记 deprecated」「某对象在注册表记为 conformance=false」）都是 **2026-12-16 某次只读观测的事实**，只描述当时这些地址的可达性与字段状态，**不是对任何一家公司或产品的评价**，也不构成对其可信度、安全性或可靠性的结论。对象的状态可能随时间变化。

> **评分口径说明**：下文记录的「10 个可达对象整齐 60/100」是**修正前**实现（2026-12-16 试点时）的产物。同日稍后已修正评分口径（缺失信号不计入分子/证据覆盖、分母固定 1.00、分数与证据覆盖同时呈现），复测见文末「评分口径修正后的真实卡片复测」一节。本文的历史数字按观测时的实现如实保留。

## 查了什么

12 个真实对象：8 个来自 [A2A Registry](https://a2aregistry.org/) 收录的 Agent Card，4 个来自 [MCP 官方 Registry](https://registry.modelcontextprotocol.io/) 的 `server.json`。刻意覆盖了不同状态，不只看健康的：

| 对象 | 来源 | 卡片 / 描述地址 |
|---|---|---|
| Aether | a2a | `https://explorer.aethchain.org/.well-known/agent-card.json` |
| Master AI Labs Store | a2a | `https://masterailabs.com/.well-known/agent-card.json` |
| Skowron Compliance Gateway | a2a | `https://skowron-compliance-gateway.mattskowronis.workers.dev/.well-known/agent-card.json` |
| 441 Engine — Agent Services | a2a | `https://441engine.com/.well-known/agent-card.json` |
| SwarmSync Commerce Demo Agent | a2a | `https://swarmsync-agents.onrender.com/.well-known/agent.json` |
| Nano Banana | a2a | `https://veida-a2a-studio.dockhosting.cloud/.well-known/agent-card.json` |
| Agent Rendezvous Board | a2a | `https://rendezboard.online/.well-known/agent-card.json` |
| 51Toko AI Collaboration Network | a2a | `https://51toko.com/.well-known/agent-card.json` |
| ac.compare/air-conditioners | mcp | `https://registry.modelcontextprotocol.io/v0/servers/ac.compare%2Fair-conditioners/versions/1.2.0` |
| aero.avioverse/library | mcp | `https://registry.modelcontextprotocol.io/v0/servers/aero.avioverse%2Flibrary/versions/1.0.0` |
| agency.lona/trading | mcp | `https://registry.modelcontextprotocol.io/v0/servers/agency.lona%2Ftrading/versions/2.0.0` |
| agency.extremely/agency | mcp | `https://registry.modelcontextprotocol.io/v0/servers/agency.extremely%2Fagency/versions/0.1.1` |

其中 `aero.avioverse/library@1.0.0` 与 `agency.lona/trading@2.0.0` 在官方 Registry 里标记为 `deprecated`；`agency.extremely/agency@0.1.1` 只有 npm 包、没有可调用的远端端点。

## 怎么查的（约束）

- 只对这些公开的卡片 / 描述地址发 HTTPS GET；对 A2A 端点**没有**发送任何 `message/send` 或其它任务，没有注册、登录、带凭据。
- 描述文件按不可信数据处理：只解析 JSON 字段，不执行其中出现的任何命令，不安装它点名的包，不跟随它指向的其它地址。
- `task_conformance`（任务应答）在第三方上一律标为「未测」，只在本地 mock 上做；CLI 与 MCP 工具新增 `passive` 开关，强制跳过任务 POST。
- 检查记录、原始响应、HTML 截图只留本地 `evidence/`，不进公开仓库。

## 结果（脱敏摘要）

| 结论 | 数量 | 占比 |
|---|---:|---:|
| 卡片 / 描述 GET 成功且 JSON 可解析 | 10 / 12 | 83% |
| 抓取失败（一个 503、一个 DNS/TLS 超时） | 2 / 12 | 17% |
| 实际携带签名 | **0 / 12** | 0% |
| 身份归属可核验 | 0 / 12 | 0% |
| 任务应答已测 | 0 / 12 | 0% |
| 有历史信誉记录 | 0 / 12 | 0% |
| 综合分 60/100（黄灯「需留意」） | 10 / 12 | 83% |
| 综合分 0/100（红灯「异常」，仅健康信号失败） | 2 / 12 | 17% |

更广地看，A2A Registry 首页内嵌的 996 条观测数据里，**没有一条真实卡片带 `signatures` 字段**（出现的几处 `signatures` 都只是技能标签词）。MCP `server.json` 的 schema 本身没有签名字段。也就是说，验签这个信号在今天的真实生态里几乎恒为「未签名」。

## 一个开发者拿到报告后能不能决定「接不接」

如实说，**大部分时候不能**：

- 2 / 12（17%）能得出明确否定结论——卡片确实取不到，连描述都没有，无法评估，不应接入。
- 10 / 12（83%）只能得到「URL 通、JSON 能解析、字段齐全、没签名、没信誉、没实测调用」。报告给出统一的 60/100 黄灯，但**这个分数不区分**对象之间实质差别，无法支撑「接」或「不接」的决定，只能作为继续人工核查的起点。
- 0 / 12 能得出明确肯定结论。证据不足以说任何一个对象「可信，可放心接入」。

换句话说，当前报告擅长回答「这个地址现在通不通、JSON 长什么样」，不擅长回答「这家是不是它自称的那家、历史上靠不靠谱」。

## 「未知」的主要来源

1. **签名**：12 / 12 未签名 → 签名项恒为未知，且按当前算法计 0 分。
2. **身份归属**：设计上恒为「未核验」，工具不核验密钥归属组织。
3. **任务应答**：第三方只读检查一律不测，12 / 12 标「未测」。
4. **信誉**：本地优先工具没有跨组织信誉源，12 / 12「无记录」。
5. **结构合规**：两个抓取失败的对象标「未核」（不是「不通过」）。

## 暴露的缺口与误导点

1. **分数千篇一律**：10 个可达对象全是 60/100。签名恒 0、信誉缺失、任务未测，剩下的「合规 + 健康」两个信号恰好能凑出同一个数。看到 60/100 容易误以为做了有意义的评级，其实只是「地址通、字段齐」。
2. **registry 已给出、但报告丢弃的信号**：MCP `server.json` 外层的 `_meta.status`（`deprecated`）在归一化时被解包丢掉；两个已弃用条目在报告里和活跃条目一样是 60/100。A2A Registry 内嵌的 `uptime`、`is_healthy`、`task_conformance` 观测也没有进入报告。
3. **结构合规口径比 registry 宽松**：Skowron Compliance Gateway、441 Engine 在 A2A Registry 记为 `conformance=false`，lodestar 的最小 schema 校验却判「通过」。两套口径不同，单看本报告会高估合规程度。
4. **活体信号被高估**：对 MCP 条目，`is_healthy` 实际是 GET 官方 Registry 的 `server.json` 地址成功，并不表示它声明的 MCP 服务可达；`agency.extremely/agency` 只有 npm 包、没有远端端点，仍显示「卡片可达」和 60/100。
5. **健康度口径可能相反**：51Toko 在 A2A Registry 记为不健康、uptime 0，lodestar 本次实时 GET 却成功，判为健康。说明「注册表历史观测」与「实时探测」会冲突，报告没有提示该以哪个为准。
6. **提供方信号弱**：6 / 12 显示「未声明」（4 个 MCP 条目 + 2 个抓取失败对象）；A2A 条目的提供方也只是卡片自述，没有外部身份核验。

## 结论：现在值不值得用，下一步补什么

**值得用于**：快速把一个陌生 Agent 的描述抓回来、看它当前能否访问、结构是否齐全、生成一份能交给同事一起看的判断依据；以及明确排除「连描述都拿不到」的对象。

**还不足以用于**：判断对方身份真假、历史是否可靠、值不值得接入。在这些关键问题上，真实对象几乎全部是「未知」。

**下一步最该补的一项（同日已修）**：让综合分在关键信号缺失时**不以数字呈现**。此前边界写着「信号缺失给未知不给 0 分」，但实现里「未签名」计 0 分、缺失权重被归一化剔除，结果 10 个对象整齐地显示 60/100。现已改为：缺失信号既不进分子也不进证据覆盖、分母固定为全部权重、分数与「证据覆盖 X%」同时呈现，覆盖不足时按 `? 未知` 显示；复测见文末一节。

**第二优先**：把来源侧已有的权威状态纳入摄取——MCP Registry 的 `status=deprecated`、A2A Registry 的 `uptime` / `is_healthy` / `task_conformance` 观测——并标注「来自注册表、非本工具实测」。这是不需要新建基础设施就能显著提高「可判断比例」的信号。

## 最小适配清单（本轮为完成只读检查而改）

- `probe_record(..., passive=True)`：跳过 `message/send` POST，任务应答标 `NOT_TESTED`；CLI 的 `probe` / `report` / `overview` 与 MCP 的 `probe_agent` 都加了 `passive` 开关。
- `composite_score`：`NOT_TESTED` 任务应答不参与打分、不当 0 分；摄取失败时结构合规标「未核」也不参与打分。
- `ingest_document`：识别 MCP 官方 Registry 的 `{"server": ..., "_meta": ...}` 包装。
- `render`：新增「未测（只读）」与「未核」两种未知呈现，HTML 仍为单文件、无外部资源。
- 核心信号算法、权重、验签与信誉逻辑未改动；本地 mock 上的任务应答测试保持原样。

## 评分口径修正后的真实卡片复测（2026-12-16）

为验证上述口径修正，对一张用户自行提供的真实第三方 Agent Card（`https://aisenseapi.com/.well-known/agent-card.json`，卡片名 **AI SENSE**，id `d19cf2fb26d4`）按同一只读流程复跑：`ingest` → `verify` → `probe --passive` → `report`。全程只发 GET 取描述、未向对方端点发送任何任务、未登录、未带凭据；原始响应与逐项记录只留在本地，不进入本公开仓库。以下是对 **2026-12-16 某次观测**的事实记录，不是对该对象的评价或可信度结论。

**观测到的字段状态**（与试点同类）：结构合规通过、卡片地址 HTTP 200 且 JSON 可解析、无 `signatures` 故验签为「未签名」、`provider` 未声明组织与 URL、任务应答未测、无信誉事件。

**修正前后对比**：

| | 修正前 | 修正后（本轮） |
|---|---|---|
| 综合分 | 60/100 黄灯「需留意」 | **30/100 · 证据覆盖 30%**，按 `? 未知` 呈现 |
| 签名 | `signature=0.00`（权重 0.20，当作测得 0 分） | 列为「未知/缺失（不计分）」，不进分子、不进覆盖 |
| 判定依据 | `conformance=1.00(0.15)`、`healthy=1.00(0.15)`、有效权重覆盖 0.50/1.00 | `conformance=1.00(0.15)`、`healthy=1.00(0.15)`、证据覆盖 30%（0.30/1.00）、缺失项单列 |
| 鉴权栏 | 无 | 新增：「未声明（卡片自述）」，并摘出描述中的凭据保管线索（如「task id 即唯一凭据、请当秘密保管」「地址按设计公开」「一次性返回读/写/worker 令牌」），标注为卡片声明/自述、本工具未实测 |

修正后的 30/100 整除自「只测到合规与存活两项、合计权重 0.30」，**不表示对象差，只表示证据少**；读者须连「证据覆盖 30%」一起读。这仍不足以支撑「可以放心接入」——身份归属未核验、任务应答未测、信誉无记录，签名为未签名。本轮只读改综合分与报告呈现，未动摄取/验签/探测逻辑。
