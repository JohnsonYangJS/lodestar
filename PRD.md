# lodestar — Agent 发现与信任工具箱 PRD（MVP 版）

- 产品名：lodestar（仓库、Python 包与 CLI 命令同名；旧名 pistis / agent-trust-kit 仅见于迁移说明）
- 版本：v0.1（可实施 MVP，研究预览）
- 日期：2026-12-16
- 状态：MVP 已完成；作为研究预览开源，工具箱/中间件定位，非门户、非生产级 trust service

## 0. 一句话结论与可行性判断

方向可行，但要把它定位成**中间件/工具箱，而不是门户**。

深挖信任层后，判断更清楚了：

- **协议层已经把"名片签名"做完了**：A2A v1.0（2026-03 稳定）在 §8.4 定义了 Signed Agent Card——JCS(RFC 8785) 规范化 + JWS(RFC 7515)，protected 头含 `alg`/`typ`/`kid`/`jku`，客户端应至少验一个签名。但规范明说：JWS 只证明"卡在签发后没被改、签名者持有私钥"，**不证明这个密钥属于卡里 `provider` 写的组织，也不证明 Agent 输出可靠**（[A2A discovery 规范](https://agent2agent.info/specification/discovery)、[Emissar 术语页，2026-09-25 访问](https://emissar.ai/glossary/signed-agent-card)、[腾讯云解析，2026](https://cloud.tencent.com.cn/developer/article/2728564)）。→ 签名是可复用的积木，不是信任的全部。
- **探活与一致性已有可借鉴的成熟设计**：社区 a2a-registry（MIT，a2aregistry.org）用三个独立信号——`is_healthy`（GET 卡，30 分钟）、`conformance`（schema 校验，30 分钟）、`task_conformance`（真发 `message/send`，每天，带 WORKING/404/401/BAD_JSON/TIMEOUT 等分类）。这是目前最干净的"目录 + 探活"参考实现，但它是**单点托管、单人项目，不做签名核验、不做信誉、不跨协议**（[GitHub README，2026-12 访问](https://github.com/prassanna-ravishankar/a2a-registry)）。
- **身份/供应链信任最重但在 AGNTCY**：Cisco 2025-03 开源、2025-07-29 进 LF，Apache 2.0。OASF 记录 + OCI 内容寻址 + Kademlia DHT + Sigstore 无密钥签名 + 域名持有证明（`/.well-known/jwks.json`）+ POLIS did:key / Agent Badge(VC/SD-JWT) + 恶意代码扫描报告。**但：规范与实现不一致、目录协议仍是 IETF 草案、加入公网需 SPIFFE 联邦、组件多且重；OASF 11 个字段里没有 price/risk/owner，评估模块只有 `overall_rating`/`overall_scores`**（[LLM4Agents 技术审计，2026-08-06](https://llm4agents.com/blog/agntcy-agent-directory-oasf-discovery)、[cloudparts.dev，2026-10-28 核对](https://cloudparts.dev/technologies/agntcy)、[敖小剑笔记](https://skyao.net/learning-ai-agent-protocol/identity/agntcy)）。
- **官方 MCP Registry 刻意不做策展**：只存 `server.json` 元数据（反向 DNS 命名、包/远程地址、执行说明），REST API + OpenAPI，**不托管代码、不做安全扫描、不支持自托管、不支持私有 server**，明说把评级/策展留给下游聚合器（[官方 About，2026-12-16 访问](https://modelcontextprotocol.info/registry/about/)）。
- **"信誉/评分"是空白且仍碎片化**：已有的 Trust Score 服务基本是商业/闭源——BlueRock/mcp-trust.com（14,000+ MCP server，0–100 分，2026-10-14）、Agent Layers（公开评分公式：A2A = 0.25 auth + 0.20 signing + 0.20 delegation + 0.20 scope + 0.15 identity）、AgentGraph（多 provider 签名 attestation 聚合 + Trust Gateway 判决）、AgentForge Trust、AgentStars（用真实调用成功率算 AXR）。**没有一个是厂商中立、可自建、同时覆盖"摄取→验签→探活→跨协议→信誉"的开源参考实现**（[mcp-trust.com](https://mcp-trust.com/v2)、[Agent Layers 方法页](https://www.agent-layers.com/methodology/trust)、[AgentGraph Q2 2026 报告](https://agentgraph.co/state-of-agent-security-2026-v1.pdf)、[AgentForge](https://agentforge.community/en/blog/trust-layer-launch)、[AgentStars](https://agent-stars.com/about)）。

**共识性空白**：Agent Card、server.json、OASF 三方都不含 owner / risk / price / 履约历史字段。信誉与履约数据没有标准、没有可移植格式。这正是本项目的切口。

## 1. 目标用户与场景

**主要用户**：自建 Agent 平台的企业 IT / Agent 开发者，以及需要"在调用前判断一个外部 Agent 是否可信"的 Agent 应用开发者。

**角色定位（接入方工具，不是被查方认证）**：lodestar 装在**接入方**一侧，输入是陌生第三方的 Agent Card / `server.json`，输出是「要不要接入它」的判断依据；报告的读者是接入方，**不是被检查方**。被检查方给自己出一份「可信报告」属于自证、没有意义，不在产品范围内。「某 Agent 装了 lodestar」只说明它的调用方想查它，不代表它可信。

**价值边界（写实，按 2026-12-16 真实生态只读试点）**：
- 现在能做：把陌生 Agent 的描述抓回来、判断地址当前能否访问与字段是否齐全、排除连描述都拿不到的对象、只读摘出「它怎么鉴权、我要保管什么」、生成可交给同事一起核查的离线判断报告。
- 现在做不到：判断对方身份真假（身份归属设计上恒为「未核验」）、判断历史是否可靠（无跨组织信誉源）、判断是否该接入（综合分不是安全背书）、实测鉴权（鉴权栏是卡片声明/自述的摘录）。
- 报告逐项字段：`声明提供方`（卡片自述）/ `身份归属`（恒未核验）/ `签名`（只证明完整性）/ `鉴权`（卡片声明/自述的鉴权方式与凭据保管线索，非实测）/ `存活` / `结构合规` / `任务应答`（第三方只读检查恒为「未测」）/ `信誉`（无真实调用即「无记录」）/ `综合分`（须与证据覆盖一起读，非「通过即可放心」）。结论三态 `✓ / ✗ / ?`，`?` 为未知、不是 0 分。
- 涉及真实第三方的负面观测均为某次观测（带日期）的事实，不是对那家公司的评价。

**核心场景（用一句话串起来）**：
> 我手里有一批来自不同协议（A2A Agent Card、MCP server.json）的 Agent 描述；我想在本地把它们摄取进来，校验结构、核验签名、主动探测它们是不是真的活着且能应答，按自然语言意图检索出候选，再用可移植的信誉记录辅助决策——整个过程可自建、可审计、不依赖任何中心服务。

**不是**给最终用户的"Agent 应用商店"，也不是给 Agent 自主发现用的公共目录（那是门户，见第 3 节不做项）。

## 2. 验证什么 / 不验证什么（关键边界）

MVP 只能验证工程可行性与信号准确性，**不能验证冷启动/网络效应**。

| 本 MVP 验证 | 本 MVP 不验证 |
|---|---|
| 摄取 A2A Agent Card 与 MCP server.json 并归一化 | 有没有人真的用它（冷启动、网络效应） |
| JCS+JWS 签名核验的正确性（验签通过/篡改被拒） | 意图匹配的商业价值、付费意愿 |
| 三种探活信号能否正确区分"活/死/应答异常" | 公共目录的供给量与需求方是否成立 |
| 本地语义检索能否按意图排出合理候选 | 平台方自建目录后本工具是否仍有位置 |
| 信誉事件的可移植数据结构与聚合是否自洽 | 跨组织信誉传递、仲裁、支付闭环 |

判断标准：如果这五项在样例上跑通且测试通过，说明"中间件"这条路的工程风险已经排除；剩下的风险是产品/网络效应风险，需要另一轮验证（接真实 Agent、看调用转化），不在本 MVP 范围。

## 3. 最小功能范围（M0）与明确不做

### 3.1 最小功能范围

1. **摄取层（ingest）**
   - 输入：本地文件（A2A `agent-card.json`、MCP `server.json`），可选 URL（带超时）。
   - 自动识别类型，归一化为统一 `AgentRecord`（来源协议、原始文档、能力列表、端点、provider、签名）。
   - 本地 JSON 文件存储，原子写入。

2. **校验层（validate + signing）**
   - schema 校验：必填字段、协议版本、skills/接口结构。
   - 签名核验：JCS(RFC 8785) 规范化 → JWS 验签（ES256/RS256/EdDSA，经 `cryptography`）；支持受信任 JWKS（本地文件或 jku）；多签名逐一验证；输出"未签名/通过/失败/缺公钥"四种状态。
   - 明确输出边界：验签通过 ≠ 组织身份属实 ≠ 输出可靠（在报告里标注）。

3. **探测层（probe）**
   - 三个独立信号，沿用社区 a2a-registry 已验证的设计：`is_healthy`（GET 卡）、`conformance`（schema 校验）、`task_conformance`（POST JSON-RPC `message/send`，带分类）。
   - 自带本地 mock A2A Agent（ok / 404 / badjson 三种模式），无需外网即可演示真实 HTTP 探测。

4. **匹配层（match）**
   - 纯本地、零外部依赖的语义意图检索：TF-IDF + 余弦相似度，支持中英文（英文分词 + 中文字符 bigram）。
   - 可按"仅健康/仅验签通过/最低分"过滤；返回排序候选与分数。

5. **信誉层（reputation）**
   - 追加式（append-only）事件：`{ts, subject, rating(0–5), reviewer, note, task_ref, kind}`。
   - 聚合：计数、均值、简单可信度调整分。
   - 综合信任分（可解释、可调权重）：签名 20% + conformance 15% + task_conformance 25% + 信誉 25% + 存活 15%。设计意图是全部缺失时给"未知"而非 0 分；但当前实现有已知偏差（见第 11 节），本轮不改算法，只如实记录。

6. **接口层（CLI + MCP server）**
   - CLI：`init / ingest / verify / probe / search / repute / report / sign / mock-agent / mcp`。
   - MCP server：最小 stdio JSON-RPC（`initialize` / `tools/list` / `tools/call`），暴露 `search_agents`、`get_agent`、`list_agents`、`verify_agent`、`probe_agent`、`discover_exec_endpoints`、`probe_exec_agent`、`record_reputation` 八个工具，可直接被 Claude Code / Codex 等挂载。

### 3.2 明确不做（防止放大范围）

- 不做门户 Web UI、浏览页面、排行榜展示。
- 不做广播流、订阅推送、任务委托（这是 EigenFlux 的产品层）。
- 不做支付、钱包、结算、抽佣。
- 不做跨组织联邦（DHT/SPIFFE）、不做仲裁。
- 不托管代码、不依赖付费服务、不调用外部 API（探测样例走本地 mock）。
- 本地优先（local-first）：数据只写在本地 `data/`，不上传、不联邦。公开发布仅限代码与文档，不含任何实测证据、本机路径或凭据。

## 4. 核心数据模型

```
AgentRecord          id, source(a2a|mcp), source_uri, raw, name, description,
                     provider{organization,url}, version, endpoints[], skills[],
                     signatures[], ingested_at
VerificationResult   status(unsigned|verified|failed|no_key), verified_count,
                     details[], note(边界说明)
ProbeResult          is_healthy(bool), conformance(bool), task_conformance(bool),
                     task_category, checked_at, latency_ms, details
ReputationEvent      ts, subject, rating, reviewer, note, task_ref, kind
TrustReport          record + verification + probe + reputation_aggregate + composite_score
```

## 5. 关键流程（演示路径）

```
samples/agent-cards/*.json ─┐
samples/mcp-servers/*.json ─┼─ ingest ─ store.json
mock-agent (:8801..8804) ────┘
                                  │
                    ┌─────────────┼─────────────┐
                 verify          probe         match
                 (JCS+JWS)    (3 signals)   (语义检索)
                    └─────────────┼─────────────┘
                             repute (JSONL)
                                  │
                            report (综合分)
                                  │
                       MCP stdio server / CLI
```

## 6. 验收标准（可执行）

1. `pytest -q` 全部通过（覆盖签名验签、篡改拒绝、校验、摄取、探测分类、检索排序、信誉聚合、CLI 主流程）。
2. `bash run_demo.sh` 在无外网环境下完成：摄取 5 条样例（含 1 条 MCP server.json、1 条签名卡）→ 验签 → 探活 → 按中文/英文意图检索 → 写入 2 条信誉 → 输出综合报告。
3. 验签测试必须包含：合法签名通过；篡改任一字段后拒绝；无签名时状态为 unsigned。
4. 探测测试必须包含：mock `ok` 模式三信号全真；`404` 模式 `task_conformance=false` 且 category=404；`badjson` 模式给出 BAD_JSON 类。
5. 检索测试：用"合同审查"与 "weather forecast" 两种意图，排序首位分别是法律 Agent 与天气 Agent。
6. `mcp` 命令能完成一次 `tools/list` 和一次 `tools/call`（通过 stdin 喂 JSON-RPC），返回合法 JSON-RPC 响应。
7. 综合报告必须显式标注"验签通过仅代表完整性与持钥，不代表组织身份与输出可靠"。

## 7. 里程碑

| M | 内容 | 完成标志 |
|---|---|---|
| M1 | 数据模型 + 摄取 + 校验 + 存储 + 测试 | ingest/verify 可跑，测试过 |
| M2 | 签名核验（JCS/JWS）+ 样例签名卡 | 篡改被拒，测试过 |
| M3 | 探测 + mock Agent | 三信号与分类可演示，测试过 |
| M4 | 检索 + 信誉 + 综合报告 | 排序与聚合可演示，测试过 |
| M5 | CLI + MCP server + README + demo 脚本 | 端到端跑通，本文档验收项全过 |

## 8. 风险与缓解

| 风险 | 缓解 |
|---|---|
| JCS 完整 RFC 8785 边界（特殊数字等）实现复杂 | MVP 实现"常见情形兼容"的规范化，签名与验签用同一函数保证自洽；README 明确标注限制 |
| `cryptography` 未安装 | 依赖检查时给出可读错误；测签名的用例可跳过（但本次环境已具备） |
| 中文检索分词粗糙 | 用字符 bigram， tolerates 未登录词；在验收里用真实词验证 |
| 探测对真实外网 Agent 的 SSRF/超时风险 | MVP 仅对本地 mock 探测；URL 摄取设超时，不跟随重定向到私网 |
| 信誉冷启动无数据 | 综合分在信号缺失时返回"未知"，不伪造 0 分；信誉数据可移植（JSONL）便于后续接入 |
| 被误读为"又一个门户/平台" | 文档与 README 反复明确：工具箱、可自建、非门户、不做支付与广播 |

## 9. 与现有开源项目的差异（一句话定位）

a2a-registry 覆盖"目录 + 探活"；MCP Registry 覆盖"元数据登记"；AGNTCY 覆盖"身份 + 联邦 + 扫描"但重且规范未定；商业 Trust Score 覆盖"评分"但闭源。

**本项目 = 轻量、厂商中立、可自建，把"跨协议摄取 + 签名核验 + 探活 + 语义检索 + 可移植信誉"拼成一条可审计的流水线，并以 MCP server 形态让 Agent 直接调用。** 不替代上述项目，复用它们的标准与数据格式。

## 10. 主要来源（治理/协议以官方为准，产品/评分以第三方为准）

- A2A 规范与签名：https://a2a-protocol.org/latest/specification/ ；https://agent2agent.info/specification/discovery ；https://agent2agent.info/docs/api/ （v1.0.1，2026-05-28）
- Signed Agent Card 解读：https://emissar.ai/glossary/signed-agent-card （2026-09-25 访问）；https://www.agentcard.net/blog/signed-agent-cards-jws
- 社区 a2a-registry：https://github.com/prassanna-ravishankar/a2a-registry （MIT，2026-12 访问）
- AGNTCY 审计：https://llm4agents.com/blog/agntcy-agent-directory-oasf-discovery （2026-08-06）；https://cloudparts.dev/technologies/agntcy （2026-10-28）；https://skyao.net/learning-ai-agent-protocol/identity/agntcy
- MCP Registry：https://modelcontextprotocol.info/registry/about/ （2026-12-16 访问）
- 信誉/评分：https://mcp-trust.com/v2 ；https://www.agent-layers.com/methodology/trust ；https://agentgraph.co/state-of-agent-security-2026-v1.pdf ；https://agentforge.community/en/blog/trust-layer-launch ；https://agent-stars.com/about

## 11. 真实生态只读试点与已知缺口（2026-12-16）

> 事实来源：[`docs/third-party-findings.md`](docs/third-party-findings.md)。对象来自 A2A Registry 与 MCP 官方 Registry，全程只读（仅 HTTPS GET，未向任何第三方发送任务、未登录、未带凭据）。原始响应与逐条记录只在本地，不进公开仓库。以下负面观测是 **2026-12-16 某次观测的事实**，只描述当时的可达性与字段状态，**不是对任何被检对象的评价或可信度结论**。

**试点结果（12 个真实对象）**：2 / 12 因描述取不到能给出明确否定（不应接入）；10 / 12 只能停留在「地址通、JSON 能解析、字段齐、无签名、无信誉、未实测调用」，0 / 12 能给出肯定结论。签名 12 / 12 未签名、身份归属设计上恒未核验、任务应答未测、信誉无记录，是「未知」的主要来源。试点用的是**修正前**评分口径：10 个可达对象整齐 60/100；本轮修正后同类对象实测为「30/100 · 证据覆盖 30%」并按 `? 未知` 呈现。

**暴露的缺口（如实记录，不夸大）**：
- ~~综合分千篇一律：10 个可达对象全是 60/100~~ —— **本轮已修**：缺失信号不再进分子/覆盖、分母固定 1.00、分数与证据覆盖同时呈现，覆盖不足按「未知」显示（实测 60 → 30/100，覆盖 30%）。
- 注册表已有的权威状态被丢弃：MCP `server.json` 外层的 `_meta.status`（`deprecated`）、A2A Registry 内嵌的 `uptime` / `is_healthy` / `task_conformance` 观测在归一化时未进入报告。
- 口径冲突：部分对象在注册表记为 `conformance=false`，本工具的最小 schema 校验却判「通过」；「卡片可达」被高估（有的对象只有 npm 包、无远端端点仍显示可达）。
- 实时探测与注册表历史观测可能相反，报告未提示以哪个为准。
- **鉴权信息缺口（本轮补呈现，非补实测）**：此前报告没有「鉴权 / 我要保管什么」一栏，用户需自己读卡片描述才发现「task id 即唯一凭据」「地址按设计公开」等要求；现已新增该栏，只读摘录、明确标注「卡片声明/自述、非实测」。

**下一步优先级**：第一优先（**本轮已完成**）——综合分与证据覆盖同时呈现、缺失信号不计分，报告与自身边界一致；第二优先——把来源侧已有的权威状态纳入摄取并标注「来自注册表、非本工具实测」；第三优先——对鉴权做受控实测（本轮只做声明摘录）。本轮只改评分与报告呈现，**不动摄取/验签/探测逻辑**。

**一行话安装（接入方宿主用，与 README / 官网 / 安装说明逐字一致）**：
```
请阅读以下说明并帮我在本机安装 lodestar：它装在我们（接入方）这一侧，用来在调用陌生第三方 Agent 之前检查对方、出接入前判断报告，不是给我们自己出可信证书。说明：https://github.com/JohnsonYangJS/lodestar/blob/main/workbuddy-onboarding/INSTALL_FOR_AGENTS.md
```
