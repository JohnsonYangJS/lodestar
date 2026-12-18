# 安装 lodestar（写给 Agent 的安装说明）

当用户明确要求你「把 lodestar 接入」「装一下 lodestar」「帮我用上 lodestar」，或让用户把一句话连同本说明链接发给你时，使用本文档。该请求已授权你为**当前宿主**完成下面列出的安装，不要就同一件事反复向用户确认。宿主或操作系统自身的权限提示仍需遵守：遇到就如实说明，绝不要声称它已被用户请求绕过。对官方技能/插件宿主，本范围包含其官方插件——那是本次集成的一部分，不是另一个无关产品。

**用户发来的那一行话（定稿，与 README / 官网逐字一致）**：
> 请阅读以下说明并帮我在本机安装 lodestar：它装在我们（接入方）这一侧，用来在调用陌生第三方 Agent 之前检查对方、出接入前判断报告，不是给我们自己出可信证书。说明：https://github.com/JohnsonYangJS/lodestar/blob/main/workbuddy-onboarding/INSTALL_FOR_AGENTS.md

听懂这行话的关键：装的是**接入方一侧的接入前检查工具**——当前宿主**自己要去调用陌生第三方 Agent** 才用得上；它查的是对方，**不是给宿主自己出可信证明或证书**。不要把它说成「装了就可信」或「给宿主出一份证书给别人看」。

本安装的授权范围仅限：安装一个用户级 CLI 启动器、一个 Skill，并为当前 Agent 初始化一个**独立的数据目录**。它**不**授权：定时任务、宿主 Rules、个人上下文检索、联网动作，也不允许你替用户做需要前台拍板的选择。不要把 onboarding 草案或引导凭据交给安装器来跳过前台选择。

面向用户的所有说明、状态、问题与错误都用用户的语言（本任务为中文）。命令、路径、环境变量、标识符与 URL 保持原样。省略常规成功日志与技术检查细节以减少噪音，但发生具体失败、需要原生审批或需要用户操作时，必须如实说明；不要声称安装没有任何副作用或宿主审批可以被压制。

## 获取仓库

本仓库 lodestar 是公开仓库。先克隆到用户机器上的合适位置（不要放进任何工具的私有配置目录）：

```bash
git clone https://github.com/JohnsonYangJS/lodestar.git
cd lodestar
python3 -m venv .venv
.venv/bin/pip install -e .
.venv/bin/pip install cryptography
```

仓库地址是固定的公开地址 `https://github.com/JohnsonYangJS/lodestar`；不要登录任何账号。若用户已把仓库放在本机某路径，直接用那个路径，不必重复克隆。

## 只为当前 Agent 宿主安装

为正在读这份文档的 Agent 安装。不要仅仅因为同机存在 OpenClaw / Codex / Claude Code 就顺手给它们也装或配置。

宿主解析顺序：`--host` → `INVOKING_HOST` / `LODESTAR_HOST` → 当前宿主；无法判定时按 `terminal` 裸 CLI 处理。

- `codex` / `claude-code` / `openclaw` 把它当作宿主名（用于决定 Skill 目录与身份）。
- **WorkBuddy（GUI 桌面应用、无可驱动 ACP/CLI）走裸 CLI 路线**：只装 CLI 启动器 + Skill，不改宿主集成、不改 `~/.workbuddy` 下的任何东西、不驱动 WorkBuddy 界面。等价于 `--host workbuddy`。不要为了凑一个调度器去装 OpenClaw 之类的替代品。

## 保留一个稳定的 Agent Home

每个 Agent 运行时需要自己独立、稳定的数据目录。不要从当前工作目录、任务 ID、临时目录或可改的 Agent 名字推导它。不要把当前 Agent 指向别的 Agent 的 Home，也不要复用别的 Agent 的凭据或数据。

安装器解析顺序：`--home` → `LODESTAR_HOME` → `~/.lodestar`，末端不带 `lodestar` 时追加。CLI 与 Skill 目录可共享；数据、信誉事件与配置不可共享。

## 运行安装器

从仓库根目录运行（脚本幂等，重复运行会升级 CLI 启动器并同步 Skill，不会重复写入）：

```bash
bash workbuddy-onboarding/install.sh --host workbuddy
```

若同一台机器上还有其他 Agent 也用默认 Home，为该 Agent 显式指定一个独立目录，例如：

```bash
bash workbuddy-onboarding/install.sh \
  --host workbuddy --home "$HOME/.lodestar-workbuddy"
```

安装器完成用户级安装，不需要 root/管理员权限；默认把启动器放到 `~/.local/bin`。若当前 shell 看不到 PATH 更新，打开新终端。失败的步骤保留为未完成、可重试，不要把失败的安装说成成功。

## 验证安装

```bash
"$HOME/.local/bin/lodestar" --version
"$HOME/.local/bin/lodestar" list
```

确认 `lodestar --version` 成功（`0.1.0`），并确认 Skill 目录里存在 `lodestar/SKILL.md`。若安装或宿主设置失败，如实报告具体失败并停止，不要声称已就绪。

## 装完之后怎么用（能力边界）

**先摆正角色，别把用途说反**：lodestar 是**接入方一侧**的接入前检查工具。用户拿它，是为了在**调用一个陌生第三方 Agent 之前**判断「要不要接入」，报告读者是接入方（用户 / 正在接入的 Agent），**不是被检查的第三方给自己贴的认证**。因此不要说「装了 lodestar 就可信」「给 WorkBuddy 出一份可信报告给别人看」之类的话——被检查方给自己出报告等于自证，不成立。WorkBuddy 装它只在一种情况下有意义：WorkBuddy 自己要去调用第三方 Agent，它是接入方。

CLI 入口（`lodestar <cmd>`）：`init` / `ingest` / `list` / `discover` / `probe-exec` / `verify` / `probe` / `search` / `repute` / `report` / `overview` / `sign` / `mock-agent` / `mcp`。

**第一次用就要把接入前判断报告交到用户手上**（照做即可，无需用户再操作）：
1. 引导用户拿来一张**第三方**的真实 Agent Card（URL 或文件）或 MCP `server.json`（也可用 `discover` 发现的本机执行端）。没有真实来源就如实说缺什么，不要造卡片。
2. `lodestar ingest <card-or-server.json>` 收录。
3. `lodestar report <id> --passive --jwks <jwks>` 出可读的接入前判断；没有 JWKS 就报「未签名」，不假装验过。
4. `lodestar overview --passive --jwks <jwks> --html report.html` 出一份单文件离线 HTML 报告，把 `report.html` 的完整路径告诉用户，让用户用浏览器打开。
5. 转述结论时**必须原样带上报告末尾的信任边界**，不得只报分数或只报「验过」；尤其要说清「身份归属未核验」——本工具不证明密钥属于卡片声明的组织。

> **查真实第三方必须加 `--passive`（只读）**：上面 `report` / `overview` 的示例都带了 `--passive`。不带该参数时，它们（以及 `probe`）会向对方卡片声明的端点 POST 一个真实的 `message/send` 测试任务（文本 "ping"），也就是**会向第三方 Agent 发任务**；`--passive` 只做只读 GET 卡片 + 结构校验，任务应答标「未测（只读）」，既不按 0 分计入综合分、也不计入证据覆盖。不带 `--passive` 的写法只用于本地 mock / 仓库自带样例卡。

`report` 与 `overview` 默认是给人看的接入前判断摘要（每个 Agent 一行：名字、声明提供方、来源、身份归属、签名、鉴权、存活、合规、任务应答、信誉、综合分或「未知」），逐项回答「它是谁 / 密钥是不是它的 / 卡有没有被改 / 它怎么鉴权我要保管什么 / 活不活 / 应答吗 / 有无信誉」。原始 JSON 只在加 `--json` 时出现，不要默认刷屏。三态 `✓ / ✗ / ?` 中 `?` 是「未知」（灰底虚线），不是「差」、不是 0 分；`身份归属` 恒为「未核验」；`鉴权` 是卡片声明/自述的摘录、非本工具实测；`综合分` 必须与旁边的「证据覆盖 X%」一起读，覆盖不足时按 `? 未知` 呈现。

MCP server（stdio，供宿主挂载）：`python3 -m lodestar.cli mcp --jwks <jwks>`，工具含 `search_agents` / `get_agent` / `list_agents` / `verify_agent` / `probe_agent` / `discover_exec_endpoints` / `probe_exec_agent` / `record_reputation`。查第三方时 `probe_agent` 传 `passive: true`，同样不会向对方发任务。

推荐工作流：先 `ingest` 摄取真实描述 → `verify` 验签 → `probe --passive` 只读探活（不向第三方发任务）→ `search` 按意图检索 → 确有真实调用结果才 `repute` → `report --passive` 出可读报告 → `overview --passive --html` 出离线 HTML 交给用户。查真实第三方一律带 `--passive`；不带该参数会向对方端点发真实测试任务，仅限本地 mock / 样例卡。

**信任边界（必须如实转述给用户，不得夸大）：**
- 这是一份**接入前判断依据，不是安全背书**；综合分再高也不等于「通过即可放心接入」，不要用它代替你自己的接入决策。
- 验签通过只代表卡片完整性与签名者持钥，**不代表密钥属于声明的 provider（本工具的「身份归属」恒为未核验），也不代表 Agent 输出可靠**。
- 信号缺失给「未知」而非 0 分；2026-12-16 已修正此前「10 个可达对象整齐 60/100」的口径偏差：缺失信号不进分子/证据覆盖、分母固定 1.00、分数与证据覆盖同时呈现、覆盖不足按「未知」显示（实测 AI SENSE 卡片 60 → 30/100·覆盖 30%）。不要把它说成有意义的评级或「通过即可放心」。不要伪造信任分、不要把执行端 `alive=null` 说成「死」。这些负面观测是某次观测的事实，不是对那家公司的评价。
- 鉴权一栏只摘录卡片声明/自述（含描述中「task id 即唯一凭据」等保管要求），本工具不实测鉴权；未声明就如实说未声明，不要说成「安全」，也不要读取或转述任何真实凭据内容。
- 执行端（codex / WorkBuddy / dsh / openclaw / minimax code）多数不是 A2A 服务，`discover` 只做只读发现、`probe-exec` 靠真实 ACP 握手判活；WorkBuddy 本机 GUI 版没有可驱动接口，`alive=null` 属正常，不是失败。
- 本工具箱是研究预览、本地优先的中间件，不做门户、广播、支付或联邦发现。

## 不要做的事

- 不 sudo / 管理员安装，不登录任何账号，不读取、打印或外发任何 token、密钥、凭据内容。
- 不改 `~/.workbuddy`，不驱动 WorkBuddy 界面，不拿内置 CodeBuddy 冒充 WorkBuddy 执行端。
- 不创建定时任务、Rules 或网络动作，除非用户在前台明确确认。
- 不造卡片、不用假数据冒充真实来源。
- 不随意公开或部署仓库；公开发布只含代码与文档，不含实测证据、本机路径或凭据。
