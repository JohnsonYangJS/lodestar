# loadstar

**厂商中立、可自建的 Agent 发现与信任工具箱（MVP，研究预览）**。把 A2A Agent Card 与 MCP `server.json` 摄取进来，校验结构、核验签名、主动探测、按意图检索，并记录可移植的信誉数据；以 CLI 与 MCP server 两种形态暴露能力。

> loadstar 是本项目对外名称；仓库名 `loadstar`，Python 包与 CLI 命令均为 `loadstar`。旧名 `pistis` / `agent-trust-kit` / `agenttrust` 仅见于历史与迁移说明。

定位：这是**中间件/工具箱，不是门户**。不做 Web 门户、不做广播流、不做支付、不做跨组织联邦。详见 `PRD.md`。

> **研究预览（research preview）**：本项目为本地优先（local-first）工具，处于早期验证阶段，接口与数据格式可能变化。它用于工程可行性与信号准确性的验证，不等于生产级信任服务，详见文末「信任边界」。

## 环境

- Python ≥ 3.10；依赖 `cryptography`（签名核验）。测试需 `pytest`。
- 本项目不调用任何付费服务；演示与自检无需外网（探测走本地 mock Agent）。

```bash
git clone https://github.com/<your-account>/loadstar.git
cd loadstar
python3 -m pip install -e .            # 或直接用 PYTHONPATH=. 运行
python3 -m pip install pytest          # 仅测试需要
```

## 一键演示（无外网）

```bash
bash run_demo.sh
```

它会启动 4 个本地 mock A2A Agent（正常 / 404 / 坏 JSON 等模式），完成：摄取 → 验签 → 探活 → 中英文意图检索 → 写信誉 → 综合报告 → MCP 冒烟测试，并在结束时关闭所有 mock Agent。演示使用仓库自带的已签名样例卡，不需要私钥。

## 单独运行

```bash
# 初始化
python3 -m loadstar.cli init

# 摄取（A2A 卡 / MCP server.json）
python3 -m loadstar.cli ingest samples/agent-cards/weather.json
python3 -m loadstar.cli ingest samples/mcp-servers/server.json

# 列出 / 检索
python3 -m loadstar.cli list
python3 -m loadstar.cli search "合同审查"
python3 -m loadstar.cli search "weather forecast"

# 签名核验（用仓库自带的公钥 JWKS）
python3 -m loadstar.cli verify <id> --jwks samples/keys/jwks.json

# 主动探测（card-uri 指向本地 mock）
python3 -m loadstar.cli probe <id> --card-uri http://127.0.0.1:8801/.well-known/agent-card.json

# 信誉与综合报告
python3 -m loadstar.cli repute <id> --rating 5 --reviewer alice --note "调用成功"
python3 -m loadstar.cli report <id> --jwks samples/keys/jwks.json

# 发现本机真实执行端 / 探测其存活（只读，不读凭据）
python3 -m loadstar.cli discover
python3 -m loadstar.cli probe-exec <exec-id>

# 启动一个 mock Agent
python3 -m loadstar.cli mock-agent --port 8801 --card samples/agent-cards/weather.json --mode ok
```

数据写在 `data/store.json`（记录）与 `data/reputation.jsonl`（追加式信誉事件）；`data/` 已被 `.gitignore` 排除。

## 关于签名与演示密钥

仓库公开的是**公钥** JWKS（`samples/keys/jwks.json`）与用对应私钥签发好的样例卡（`samples/agent-cards/finance.signed.json`）。任何人都能离线核验这张卡，但仓库不含也不应含任何私钥。

如需自己练习签发，可在本地一次性生成演示密钥（私钥会被 `.gitignore` 排除，切勿提交或用于任何真实用途）：

```bash
python3 samples/make_demo_key.py
python3 -m loadstar.cli sign samples/agent-cards/finance.json \
  --key samples/keys/demo_private.pem --kid demo-key-1 \
  --jku https://example.com/.well-known/jwks.json \
  --out samples/agent-cards/finance.signed.json
```

## 作为 MCP server 挂载

```bash
python3 -m loadstar.cli mcp --jwks samples/keys/jwks.json
```

stdio JSON-RPC，暴露 `search_agents` / `get_agent` / `list_agents` / `verify_agent` / `probe_agent` / `discover_exec_endpoints` / `probe_exec_agent` / `record_reputation` 八个工具。Claude Code / Codex 的 MCP 配置示例（命令路径按实际填写）：

```json
{
  "mcpServers": {
    "loadstar": {
      "command": "python3",
      "args": ["-m", "loadstar.cli", "mcp", "--jwks",
               "/path/to/loadstar/samples/keys/jwks.json"]
    }
  }
}
```

手动冒烟（换行分隔的 JSON-RPC）：

```bash
printf '%s\n' \
 '{"jsonrpc":"2.0","id":1,"method":"tools/list"}' \
 '{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"list_agents","arguments":{}}}' \
 | python3 -m loadstar.cli mcp
```

## 模块

| 文件 | 职责 |
|---|---|
| `loadstar/models.py` | 统一数据模型（AgentRecord / 各信号 / 报告） |
| `loadstar/ingest.py` | 摄取 A2A Card 与 MCP server.json 并归一化 |
| `loadstar/validate.py` | 最小 schema 校验 |
| `loadstar/signing.py` | JCS(RFC 8785) 规范化 + JWS 签发/核验（ES256/RS256/EdDSA） |
| `loadstar/probe.py` | `is_healthy` / `conformance` / `task_conformance` 三信号与分类 |
| `loadstar/exec_adapter.py` | 只读发现本机真实执行端，经 ACP 握手探活（source=exec） |
| `loadstar/match.py` | 本地 TF-IDF 语义检索（中英文） |
| `loadstar/reputation.py` | 追加式信誉事件与聚合 |
| `loadstar/pipeline.py` | 可解释综合信任分 |
| `loadstar/mcp_server.py` | MCP stdio server |
| `loadstar/cli.py` | 命令行入口 |
| `loadstar/mock_agent.py` | 本地 mock A2A Agent（演示探测） |

## 信任边界（重要，务必如实转述）

- **验签通过 ≠ 组织身份属实 ≠ 输出可靠**：JWS 只证明卡片在签发后未被改动、签名者持有私钥。它不证明该密钥属于 `provider` 字段声明的组织，也不证明 Agent 的输出正确、安全或可用。综合报告会显式标注这一点。
- **信号缺失时综合分为「未知」而非 0**：不伪造信任分；执行端 `alive=null` 表示「无可判定接口」，不是「死」。
- **探活只适用于 A2A 对象**：`is_healthy` / `conformance` / `task_conformance` 依赖卡片可达与 `message/send` 应答；对非 A2A 的执行端会误判，需靠 ACP 适配层另判。
- **信誉为追加式 JSONL**：可导出、可移植；本 MVP 不含跨组织信誉传递与仲裁，且存在冷启动（无真实调用即无事件）。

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
