#!/usr/bin/env bash
# 端到端演示：无外网，mock Agent 走本地回环。默认输出一眼能看懂的信任摘要；
# 原始 JSON 收进开关：LODESTAR_DEMO_VERBOSE=1 bash run_demo.sh。结束自动清理。
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"
export PYTHONPATH="$ROOT"
PY="python3"
CLI="$PY -m lodestar.cli"
DATA="$ROOT/data/demo"
JWKS="$ROOT/samples/keys/jwks.json"
CARDS="$ROOT/samples/agent-cards"
QUIET=/dev/null
if [[ "${LODESTAR_DEMO_VERBOSE:-0}" == "1" ]]; then QUIET=/dev/stdout; fi

PIDS=()
cleanup() {
  for p in "${PIDS[@]:-}"; do kill "$p" 2>/dev/null || true; done
}
trap cleanup EXIT

section() { printf '\n===== %s =====\n' "$1"; }
json_id() { "$PY" -c 'import json,sys; print(json.load(sys.stdin)["id"])'; }

# 演示专用数据目录：每次从零开始，不污染主 data/，也不累积历史信誉事件。
mkdir -p "$DATA"
rm -f "$DATA/store.json" "$DATA/reputation.jsonl" "$DATA/lodestar-report.html"

printf 'lodestar 信任演示 · 本地 mock、无外网 · 原始信号: LODESTAR_DEMO_VERBOSE=1 bash run_demo.sh\n'

section "1/6 初始化并启动 4 个本地 mock Agent"
$CLI --data-dir "$DATA" init >/dev/null
$CLI --data-dir "$DATA" mock-agent --port 8801 --card "$CARDS/weather.json"        --mode ok   >/dev/null 2>&1 & PIDS+=($!)
$CLI --data-dir "$DATA" mock-agent --port 8802 --card "$CARDS/translation.json"    --mode ok   >/dev/null 2>&1 & PIDS+=($!)
$CLI --data-dir "$DATA" mock-agent --port 8803 --card "$CARDS/legal.json"          --mode 404  >/dev/null 2>&1 & PIDS+=($!)
$CLI --data-dir "$DATA" mock-agent --port 8804 --card "$CARDS/finance.signed.json" --mode ok   >/dev/null 2>&1 & PIDS+=($!)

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
print("4 个 mock Agent 就绪")
PY

section "2/6 摄取：4 张 A2A 卡 + 1 份 MCP server.json"
W_ID=$($CLI --data-dir "$DATA" ingest "$CARDS/weather.json" | json_id)
T_ID=$($CLI --data-dir "$DATA" ingest "$CARDS/translation.json" | json_id)
L_ID=$($CLI --data-dir "$DATA" ingest "$CARDS/legal.json" | json_id)
F_ID=$($CLI --data-dir "$DATA" ingest "$CARDS/finance.signed.json" | json_id)
$CLI --data-dir "$DATA" ingest "$ROOT/samples/mcp-servers/server.json" >/dev/null
echo "已收录 5 条描述（id 省略；完整字段见 --json）"

section "3/6 采集信号：验签 · 探活 · 检索 · 信誉"
$CLI --data-dir "$DATA" verify "$F_ID" --jwks "$JWKS" >"$QUIET"
$CLI --data-dir "$DATA" verify "$W_ID" --jwks "$JWKS" >"$QUIET"
$CLI --data-dir "$DATA" probe "$W_ID" --card-uri http://127.0.0.1:8801/.well-known/agent-card.json >"$QUIET"
$CLI --data-dir "$DATA" probe "$L_ID" --card-uri http://127.0.0.1:8803/.well-known/agent-card.json >"$QUIET"
$CLI --data-dir "$DATA" search "合同审查" --top-k 3 >"$QUIET"
$CLI --data-dir "$DATA" search "weather forecast" --top-k 3 >"$QUIET"
$CLI --data-dir "$DATA" repute "$W_ID" --rating 5 --reviewer alice --note "查询天气成功" >"$QUIET"
$CLI --data-dir "$DATA" repute "$L_ID" --rating 2 --reviewer bob --note "端点 404" >"$QUIET"
echo "已采集：验签×2、探活×2、检索×2、信誉×2"

section "4/6 信任总览 —— 十秒看懂"
$CLI --data-dir "$DATA" overview --jwks "$JWKS" --timeout 3

section "5/6 单个 Agent 详细报告（已签名的 Finance）"
$CLI --data-dir "$DATA" report "$F_ID" --jwks "$JWKS" \
  --card-uri http://127.0.0.1:8804/.well-known/agent-card.json

section "6/6 生成离线 HTML 报告"
HTML="$DATA/lodestar-report.html"
$CLI --data-dir "$DATA" overview --jwks "$JWKS" --timeout 3 --html "$HTML" >"$QUIET"
echo "HTML 报告（单文件、可离线打开）: $HTML"

if [[ "${LODESTAR_DEMO_VERBOSE:-0}" == "1" ]]; then
  section "附：MCP server 冒烟（仅 verbose）"
  printf '%s\n' \
   '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{}}' \
   '{"jsonrpc":"2.0","id":2,"method":"tools/list"}' \
   '{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"search_agents","arguments":{"query":"合同审查","top_k":2}}}' \
   | $CLI --data-dir "$DATA" mcp --jwks "$JWKS"
fi

section "完成"
echo "数据目录: $DATA"
echo "原始 JSON 信号: LODESTAR_DEMO_VERBOSE=1 bash run_demo.sh"
