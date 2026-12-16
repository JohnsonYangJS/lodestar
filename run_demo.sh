#!/usr/bin/env bash
# 端到端演示：无外网，mock Agent 走本地回环。结束自动清理。
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"
export PYTHONPATH="$ROOT"
PY="python3"
CLI="$PY -m loadstar.cli"
DATA="$ROOT/data"
JWKS="$ROOT/samples/keys/jwks.json"
CARDS="$ROOT/samples/agent-cards"

PIDS=()
cleanup() {
  for p in "${PIDS[@]:-}"; do kill "$p" 2>/dev/null || true; done
}
trap cleanup EXIT

section() { printf '\n===== %s =====\n' "$1"; }
json_id() { "$PY" -c 'import json,sys; print(json.load(sys.stdin)["id"])'; }

section "0. 准备：初始化（使用仓库自带的已签名样例，无需私钥）"
$CLI init

section "1. 启动本地 mock A2A Agent"
$CLI mock-agent --port 8801 --card "$CARDS/weather.json"        --mode ok      >/dev/null 2>&1 & PIDS+=($!)
$CLI mock-agent --port 8802 --card "$CARDS/translation.json"    --mode ok      >/dev/null 2>&1 & PIDS+=($!)
$CLI mock-agent --port 8803 --card "$CARDS/legal.json"          --mode 404     >/dev/null 2>&1 & PIDS+=($!)
$CLI mock-agent --port 8804 --card "$CARDS/finance.signed.json" --mode ok      >/dev/null 2>&1 & PIDS+=($!)

# 等待端口就绪
$PY - <<'PY'
import socket, time
for port in (8801, 8802, 8803, 8804):
    for _ in range(50):
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.2):
                break
        except OSError:
            time.sleep(0.1)
    else:
        raise SystemExit(f"port {port} not ready")
print("mock agents ready")
PY

section "2. 摄取（4 张 A2A 卡 + 1 份 MCP server.json）"
W_ID=$($CLI ingest "$CARDS/weather.json" | json_id)
T_ID=$($CLI ingest "$CARDS/translation.json" | json_id)
L_ID=$($CLI ingest "$CARDS/legal.json" | json_id)
F_ID=$($CLI ingest "$CARDS/finance.signed.json" | json_id)
M_ID=$($CLI ingest "$ROOT/samples/mcp-servers/server.json" | json_id)
$CLI list

section "3. 签名核验（finance 卡带 JWS；weather 卡未签名）"
echo "--- finance (应 verified) ---"
$CLI verify "$F_ID" --jwks "$JWKS"
echo "--- weather (应 unsigned) ---"
$CLI verify "$W_ID" --jwks "$JWKS"

section "4. 主动探测（weather=WORKING, legal=404）"
echo "--- weather ---"
$CLI probe "$W_ID" --card-uri http://127.0.0.1:8801/.well-known/agent-card.json
echo "--- legal (404) ---"
$CLI probe "$L_ID" --card-uri http://127.0.0.1:8803/.well-known/agent-card.json

section "5. 语义意图检索（中文 / 英文）"
echo '--- 意图: 合同审查 ---'
$CLI search "合同审查" --top-k 3
echo '--- intent: weather forecast ---'
$CLI search "weather forecast" --top-k 3

section "6. 信誉记录"
$CLI repute "$W_ID" --rating 5 --reviewer alice --note "查询天气成功"
$CLI repute "$L_ID" --rating 2 --reviewer bob --note "端点 404"

section "7. 综合信任报告（finance）"
$CLI report "$F_ID" --jwks "$JWKS" \
  --card-uri http://127.0.0.1:8804/.well-known/agent-card.json

section "8. MCP server 冒烟"
printf '%s\n' \
 '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{}}' \
 '{"jsonrpc":"2.0","id":2,"method":"tools/list"}' \
 '{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"search_agents","arguments":{"query":"合同审查","top_k":2}}}' \
 | $CLI mcp --jwks "$JWKS"

section "完成"
echo "数据目录: $DATA"
