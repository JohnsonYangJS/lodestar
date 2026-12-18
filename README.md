# lodestar

**厂商中立、可自建的「接入前检查」工具箱（MVP，研究预览）**。装在**要调用陌生第三方 Agent 的这一侧**：把对方的 A2A Agent Card / MCP `server.json` 摄取进来，校验结构、核验签名、只读探测、按意图检索，记录可移植的信誉数据，产出一份「要不要接入它」的**判断依据**；以 CLI 与 MCP server 两种形态暴露能力。报告读者是**接入方**，不是被检查方。

> lodestar 是本项目对外名称；仓库名 `lodestar`，Python 包与 CLI 命令均为 `lodestar`。旧名 `pistis` / `agent-trust-kit` / `agenttrust` 仅见于历史与迁移说明。

定位：这是**中间件/工具箱，不是门户**。不做 Web 门户、不做广播流、不做支付、不做跨组织联邦。详见 `PRD.md`。

> **研究预览（research preview）**：本项目为本地优先（local-first）工具，处于早期验证阶段，接口与数据格式可能变化。它用于工程可行性与信号准确性的验证，不等于生产级信任服务，详见文末「信任边界」。

## 产品逻辑：谁用、查谁、给谁看

lodestar 是**接入方一侧的接入前检查工具**，不是被检查方给自己贴的认证徽章。把它放错角色，整个产品价值就说反了：

- **报告服务的是谁**：正准备调用一个陌生第三方 Agent 的开发者（或代表接入方行动的 Agent）。读者是**接入方**，不是被查的一方。
- **工具装在哪一侧**：装在接入方本机 / 接入方自己的 Agent 里。被检查方给自己装一份「可信报告」等于自证，没有意义，lodestar 也不做这件事。
- **输入是什么**：第三方给出的 Agent Card URL、MCP `server.json`，或本机只读发现的执行端描述。
- **输出是什么**：一份「要不要接入它」的**判断依据**，逐项回答下面这些问题；它不是安全背书，更不替你做接入决定。

正因为如此，「某 Agent 装了 lodestar」并不说明它可信——只说明它的**调用方**想查它。WorkBuddy 装 lodestar 只有在一种情况下有意义：**WorkBuddy 自己要去调用第三方 Agent，此时它是接入方**。官网、身份卡、网络地图那些是托管网络的账号与社交能力，需要一个中央注册表，不在本工具箱范围内。

### 价值：写实版（现在能做什么、还做不到什么）

不夸大，按 2026-12-16 对真实生态的只读试点（见 [`docs/third-party-findings.md`](docs/third-party-findings.md)）如实划界：

**现在能做的**
- 把一个陌生 Agent 的描述（Agent Card / `server.json`）抓回来、解析成统一字段；
- 判断这个地址**当前能否访问**、JSON 是否能解析、关键字段是否齐全；
- **排除连描述都拿不到**的对象——这是目前最明确、最有价值的否定结论；
- 从卡片里**只读摘出「它怎么鉴权、你要保管什么」**（结构化鉴权字段 + 描述中的凭据线索），区分「卡片声明」与「本工具实测」；
- 生成一份单文件离线 HTML / 终端摘要，**能直接交给同事**一起做接入核查，而不是一句口头印象。

**现在还做不到的**
- 判断对方**身份真假**：本工具的「身份归属」设计上恒为「未核验」，密钥是否属于声明的组织它不证明；
- 判断对方**历史是否可靠**：本地优先、无跨组织信誉源，真实对象几乎全是「无记录」；
- 判断**是否该接入**：综合分只是可解释的信号汇总，不是安全背书，不替你做接入决策。

> 涉及真实第三方的负面观测（如「某对象描述取不到」「某条目被注册表标记 deprecated」），均为 **2026-12-16 某次只读观测的事实**，只描述当时的可达性与字段状态，**不是对那家公司的评价**，也不构成对其可信度的结论。

## 一行话安装（发给要接入第三方的 Agent 宿主）

把下面这一行原样发给宿主（例如 WorkBuddy）。它装的是**接入方一侧的检查工具**——宿主自己要去调用陌生第三方 Agent 才用得上，**不是给宿主自己出可信证明或证书**。三处（安装说明、本 README、官网）保持一字不差：

```
请阅读以下说明并帮我在本机安装 lodestar：它装在我们（接入方）这一侧，用来在调用陌生第三方 Agent 之前检查对方、出接入前判断报告，不是给我们自己出可信证书。说明：https://github.com/JohnsonYangJS/lodestar/blob/main/workbuddy-onboarding/INSTALL_FOR_AGENTS.md
```

安装细节与授权边界见 `workbuddy-onboarding/INSTALL_FOR_AGENTS.md`。目录名 `workbuddy-onboarding/` 保持不变，是为了不使已经公开的那一行话链接失效；它装的是「宿主作为接入方」的本地 CLI + Skill，并非把 WorkBuddy 注册进任何注册表。

## 环境

- Python ≥ 3.10；依赖 `cryptography`（签名核验）。测试需 `pytest`。
- 本项目不调用任何付费服务；演示与自检无需外网（探测走本地 mock Agent）。

```bash
git clone https://github.com/JohnsonYangJS/lodestar.git
cd lodestar
python3 -m pip install -e .            # 或直接用 PYTHONPATH=. 运行
python3 -m pip install pytest          # 仅测试需要
```

## 一键演示（无外网）

```bash
bash run_demo.sh
```

默认输出是一张**结论摘要表**加一份**单个 Agent 的详细报告**：每个 Agent 一行，十秒内看出哪个可信、哪个不可信、哪个不知道以及为什么。原始 JSON 与 MCP 冒烟日志收进开关：`LODESTAR_DEMO_VERBOSE=1 bash run_demo.sh`。演示用仓库自带的 mock 与已签名样例卡，不需要私钥、不联网，数据写入独立的 `data/demo/`，结束自动关闭 mock Agent，并额外生成一份可离线打开的 HTML 报告 `data/demo/lodestar-report.html`。

## 接入方看到一个陌生 Agent 时，会拿到什么

场景：你（接入方）拿到一个陌生第三方的 Agent Card 链接或 MCP `server.json`，在决定是否接入之前，用 lodestar 查它。lodestar 不是门户，不会给你身份卡、网络地图、广播流或消息中心——那些是托管网络的账号与社交能力，需要中央注册表。你得到的是一份**接入前判断报告**：

**第一次用**（照 `workbuddy-onboarding/INSTALL_FOR_AGENTS.md` 装好后即可）：
1. `lodestar --version` 成功 → 工具就绪；
2. `lodestar ingest <第三方的 Agent Card / server.json>` → 收录成功并返回 id；没有真实来源就如实说缺什么，不造卡；
3. `lodestar report <id> --passive --jwks <jwks>` → 一段可读的接入前判断，且**同时**附上信任边界；
4. `lodestar overview --passive --html report.html` → 一份可离线打开的单文件 HTML 报告，可直接交给一起做接入决策的人看。

> **查真实第三方必须加 `--passive`（只读）**：上面的 `report` / `overview`（以及 `probe`）不带该参数时，会向对方卡片声明的端点 POST 一个真实的 `message/send` 测试任务（文本 "ping"）——也就是**会向第三方 Agent 发任务**。`--passive` 只做只读 GET 卡片 + 结构校验，任务应答标「未测（只读）」。不带 `--passive` 的写法只用于本地 mock 与仓库自带样例卡，详见下方「查真实第三方时加 `--passive`」。

**之后每查一个第三方**：`lodestar report <id> --passive` 或 `lodestar overview --passive`。一屏内逐项回答接入前该问的问题：

- **它是谁**：`声明提供方`（只是卡片自述，未做外部身份核验）+ 来源；
- **密钥是不是它的**：`身份归属`——**恒为「未核验」**。本工具不证明密钥属于声明的组织，不替你做域名持有证明；
- **卡有没有被改过**：`签名`（JWS 验签，只证明完整性；未签名是「未知」不是 0 分）；
- **它怎么鉴权、我要保管什么**：`鉴权`——只摘录**卡片声明/自述**的鉴权方式与凭据保管要求（如「task id 即唯一凭据，请当秘密保管」「地址按设计公开」），**本工具不实测鉴权**；未声明就如实标「未声明」；
- **现在活不活、结构是否合规、真调用是否应答**：`存活` / `结构合规` / `任务应答`；
- **有没有可查的历史信誉**：`信誉`（没有真实调用事件就是「无记录」，不是 0 分）；
- **要不要接入**：`综合分` 只是可解释的信号汇总，**必须与「证据覆盖」一起读**——覆盖不足时低分只表示证据少，**不是「通过即可放心」**，也不要用它代替上面的边界判断。

**结论怎么读**：`✓` 可信迹象（验签通过 / 探测正常 / 信誉良好）；`✗` 异常（探活失败 / 任务无应答 / 信誉差）；`?` 未知（灰底虚线：未签名、无信誉记录、执行端无可判定接口、密钥归属未核验、证据覆盖不足）。**未知不等于差**，绝不当成 0 分。原始 JSON 只在 `--json` 时出现，不刷屏。

**综合分怎么读（2026-12-16 已修正口径）**：分数 = 已测信号加权和 ÷ **全部权重**（分母固定 1.00），不再按「已覆盖权重」归一化；未签名、任务未测、无信誉等缺失信号**既不进分子、也不进证据覆盖**。分数必须与 `证据覆盖 X%` 一起读——例如「30/100 · 证据覆盖 30%」表示只测到合规与存活、证据不足，以 `? 未知` 呈现而非黄灯；覆盖充足时才按分数分档。详见下方「评分口径修正」。

**哪些结论必须同时带边界**：签名、身份归属、鉴权、存活、综合分这几类结论，任何一次呈现（终端或 HTML）都必须同时出现——验签通过 ≠ 组织身份属实 ≠ 输出可靠；信号缺失给「未知」而非 0 分；鉴权是卡片声明/自述、不是本工具实测；执行端「未知」是「无法判定」不是「死」；研究预览、本地优先，这是工具箱不是门户。HTML 报告底部固定印有这段文字。

**查真实第三方时加 `--passive`（只读）**：对方的描述是不可信数据，只读检查绝不向它声明的端点发送真实任务。**不带 `--passive` 时，`report` / `overview` / `probe` 会向对方端点 POST 一个真实的 `message/send` 测试任务（文本 "ping"），即向第三方 Agent 发任务——首次试用陌生第三方务必加 `--passive`；不带该参数的写法只用于本地 mock 与仓库自带样例卡。**
```bash
python3 -m lodestar.cli ingest https://example.com/.well-known/agent-card.json
python3 -m lodestar.cli report <id> --passive --html one.html
python3 -m lodestar.cli overview --passive --html report.html
```
`--passive` 只做 GET 卡片 + 结构校验，任务应答恒为「未测（只读）」，既不按 0 分计入综合分、也不计入证据覆盖。MCP 的 `probe_agent` 工具同样支持 `passive: true`。

**真实生态只读试点（2026-12-16）**：对 A2A Registry 与 MCP 官方 Registry 的 12 个真实对象做过只读检查，全程只发 GET、未向任何第三方发送任务。结论（能判断的比例、「未知」来源、口径冲突与误导点）见 [`docs/third-party-findings.md`](docs/third-party-findings.md)：2 / 12 因描述取不到能给出明确否定，10 / 12 只能停留在「地址通、字段齐」，0 / 12 能给出肯定结论。试点时用的是**修正前**口径，10 个可达对象整齐落在 60/100；本轮修正后，同类对象（实测 AI SENSE 卡片）重跑为「30/100 · 证据覆盖 30%」并标为 `? 未知`。一句话：当前报告能回答「地址通不通、字段齐不齐」，还不能回答「是不是它自称的那家、靠不靠谱」。这些是对 2026-12-16 某次观测的记录，不是对任何被检对象的评价。

## 单独运行

```bash
# 初始化
python3 -m lodestar.cli init

# 摄取（A2A 卡 / MCP server.json）
python3 -m lodestar.cli ingest samples/agent-cards/weather.json
python3 -m lodestar.cli ingest samples/mcp-servers/server.json

# 列出 / 检索
python3 -m lodestar.cli list
python3 -m lodestar.cli search "合同审查"
python3 -m lodestar.cli search "weather forecast"

# 签名核验（用仓库自带的公钥 JWKS）
python3 -m lodestar.cli verify <id> --jwks samples/keys/jwks.json

# 主动探测（card-uri 指向本地 mock）
python3 -m lodestar.cli probe <id> --card-uri http://127.0.0.1:8801/.well-known/agent-card.json

# 信誉与综合报告
python3 -m lodestar.cli repute <id> --rating 5 --reviewer alice --note "调用成功"
python3 -m lodestar.cli report <id> --jwks samples/keys/jwks.json

# 一眼看懂的摘要表 / 可离线打开的 HTML 报告
python3 -m lodestar.cli overview --jwks samples/keys/jwks.json
python3 -m lodestar.cli overview --jwks samples/keys/jwks.json --html report.html
python3 -m lodestar.cli report <id> --jwks samples/keys/jwks.json --html one.html
python3 -m lodestar.cli report <id> --json      # 原始信号（默认不刷屏）

# 发现本机真实执行端 / 探测其存活（只读，不读凭据）
python3 -m lodestar.cli discover
python3 -m lodestar.cli probe-exec <exec-id>

# 启动一个 mock Agent
python3 -m lodestar.cli mock-agent --port 8801 --card samples/agent-cards/weather.json --mode ok
```

数据写在 `data/store.json`（记录）与 `data/reputation.jsonl`（追加式信誉事件）；`data/` 已被 `.gitignore` 排除。

## 关于签名与演示密钥

仓库公开的是**公钥** JWKS（`samples/keys/jwks.json`）与用对应私钥签发好的样例卡（`samples/agent-cards/finance.signed.json`）。任何人都能离线核验这张卡，但仓库不含也不应含任何私钥。

如需自己练习签发，可在本地一次性生成演示密钥（私钥会被 `.gitignore` 排除，切勿提交或用于任何真实用途）：

```bash
python3 samples/make_demo_key.py
python3 -m lodestar.cli sign samples/agent-cards/finance.json \
  --key samples/keys/demo_private.pem --kid demo-key-1 \
  --jku https://example.com/.well-known/jwks.json \
  --out samples/agent-cards/finance.signed.json
```

## 作为 MCP server 挂载

```bash
python3 -m lodestar.cli mcp --jwks samples/keys/jwks.json
```

stdio JSON-RPC，暴露 `search_agents` / `get_agent` / `list_agents` / `verify_agent` / `probe_agent` / `discover_exec_endpoints` / `probe_exec_agent` / `record_reputation` 八个工具。Claude Code / Codex 的 MCP 配置示例（命令路径按实际填写）：

```json
{
  "mcpServers": {
    "lodestar": {
      "command": "python3",
      "args": ["-m", "lodestar.cli", "mcp", "--jwks",
               "/path/to/lodestar/samples/keys/jwks.json"]
    }
  }
}
```

手动冒烟（换行分隔的 JSON-RPC）：

```bash
printf '%s\n' \
 '{"jsonrpc":"2.0","id":1,"method":"tools/list"}' \
 '{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"list_agents","arguments":{}}}' \
 | python3 -m lodestar.cli mcp
```

## 模块

| 文件 | 职责 |
|---|---|
| `lodestar/models.py` | 统一数据模型（AgentRecord / 各信号 / 报告） |
| `lodestar/ingest.py` | 摄取 A2A Card 与 MCP server.json 并归一化 |
| `lodestar/validate.py` | 最小 schema 校验 |
| `lodestar/signing.py` | JCS(RFC 8785) 规范化 + JWS 签发/核验（ES256/RS256/EdDSA） |
| `lodestar/probe.py` | `is_healthy` / `conformance` / `task_conformance` 三信号与分类 |
| `lodestar/exec_adapter.py` | 只读发现本机真实执行端，经 ACP 握手探活（source=exec） |
| `lodestar/match.py` | 本地 TF-IDF 语义检索（中英文） |
| `lodestar/reputation.py` | 追加式信誉事件与聚合 |
| `lodestar/pipeline.py` | 可解释综合分（分数 + 证据覆盖；缺失信号不计分） |
| `lodestar/auth.py` | 只读摘取卡片声明的鉴权方式与凭据保管线索（不联网、不读凭据） |
| `lodestar/render.py` | 呈现层：可读摘要表与单文件离线 HTML 报告（不改信号/分数） |
| `lodestar/mcp_server.py` | MCP stdio server |
| `lodestar/cli.py` | 命令行入口 |
| `lodestar/mock_agent.py` | 本地 mock A2A Agent（演示探测） |

## 信任边界（重要，务必如实转述）

- **验签通过 ≠ 组织身份属实 ≠ 输出可靠**：JWS 只证明卡片在签发后未被改动、签名者持有私钥。它不证明该密钥属于 `provider` 字段声明的组织，也不证明 Agent 的输出正确、安全或可用。综合报告会显式标注这一点。
- **信号缺失给「未知」而非 0**：未签名、任务未测、无信誉等一律不计入分子；执行端 `alive=null` 表示「无可判定接口」，不是「死」。
- **鉴权栏是卡片声明，不是本工具实测**：不把「未声明鉴权」说成「安全」，不读取也不转述任何真实凭据内容。
- **探活只适用于 A2A 对象**：`is_healthy` / `conformance` / `task_conformance` 依赖卡片可达与 `message/send` 应答；对非 A2A 的执行端会误判，需靠 ACP 适配层另判。
- **信誉为追加式 JSONL**：可导出、可移植；本 MVP 不含跨组织信誉传递与仲裁，且存在冷启动（无真实调用即无事件）。

## 评分口径修正（2026-12-16 本轮已修）

> 本轮只改综合分与报告呈现，**不动核心摄取/验签/探测逻辑**。

- **已修**：此前 `composite_score` 把「未签名」按 0 分计入，又按「已覆盖权重」归一化，导致 10 个可达的真实对象整齐显示 **60/100**（2026-12-16 只读试点，见 [`docs/third-party-findings.md`](docs/third-party-findings.md)），与报告自身「信号缺失给未知不给 0 分」的声明相冲突。现改为：缺失信号（未签名 / 无公钥 / 验签错误 / 结构未核 / 任务未测 / 无信誉）**既不进分子也不进证据覆盖**；分母固定为全部权重 1.00；分数与 `证据覆盖 X%` **同时呈现**，覆盖不足时按 `? 未知` 显示。实测 AI SENSE 卡片从 60/100 变为 **30/100 · 证据覆盖 30%**。
- **报告新增「鉴权」栏**：只读摘取 `securitySchemes` / `security` / `authentication` / `auth` 字段及描述中的凭据保管线索，明确标注「卡片声明/自述、非本工具实测」；未声明如实标「未声明」。
- **仍未修（下一步）**：注册表已有的权威状态（`_meta.status` deprecated、`uptime`、`task_conformance`）仍被丢弃；「卡片可达」仍被高估；最小 schema 校验口径与注册表不一致。这些属于摄取层，本轮未动。

## 已知限制（MVP 范围之外）

- JCS 规范化覆盖常见 JSON 类型；RFC 8785 的极端数字序列化，以及 A2A proto 的完整 field-presence 默认值剔除规则，未在本 MVP 实现（签发与核验共用同一规范化函数，自洽但不保证与其他实现的字节级互操作）。
- `jku` 远端拉取默认关闭（防 SSRF）；演示用本地 `--jwks`。
- 语义检索用 TF-IDF + 中文 bigram，是轻量启发式，不是向量模型。
- `discover` 的发现结果依赖调用 shell 的 PATH（shell 函数形式的 CLI 在干净 shell 中可能解析不到）。
- 不做门户 UI、广播订阅、支付结算、联邦发现。

## 测试

```bash
python3 -m pytest -q
```
