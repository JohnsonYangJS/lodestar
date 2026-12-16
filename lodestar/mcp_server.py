"""最小 MCP server：stdio JSON-RPC，暴露信任工具箱核心能力。

符合 MCP stdio transport 的换行分隔 JSON-RPC 约定；实现 methods:
  initialize / notifications/initialized / ping / tools/list / tools/call
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from typing import Any

from .match import search
from .models import ReputationEvent, VerificationResult
from .probe import probe_record
from .reputation import append_event, read_events, summarize
from .signing import verify_card
from .store import Store

TOOLS = [
    {
        "name": "search_agents",
        "description": "按自然语言意图在本地 Agent 库中做语义检索（中英文）。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "top_k": {"type": "integer", "default": 5},
                "min_score": {"type": "number", "default": 0.01},
            },
            "required": ["query"],
        },
    },
    {
        "name": "get_agent",
        "description": "按 id 取 Agent 完整记录。",
        "inputSchema": {"type": "object", "properties": {"id": {"type": "string"}}, "required": ["id"]},
    },
    {
        "name": "list_agents",
        "description": "列出本地全部 Agent 摘要。",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "verify_agent",
        "description": "对 Agent Card 做 JCS+JWS 签名核验；结果含信任边界说明。",
        "inputSchema": {"type": "object", "properties": {"id": {"type": "string"}}, "required": ["id"]},
    },
    {
        "name": "probe_agent",
        "description": "对 Agent 做 is_healthy/conformance/task_conformance 主动探测；passive=true 时只读、不发送真实任务（用于陌生第三方）。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "id": {"type": "string"},
                "card_uri": {"type": "string", "description": "可选：覆盖卡片地址以便本地探测"},
                "timeout": {"type": "integer", "default": 4},
                "passive": {"type": "boolean", "default": False,
                            "description": "只读检查：不向端点 POST 真实任务"},
            },
            "required": ["id"],
        },
    },
    {
        "name": "discover_exec_endpoints",
        "description": "只读发现五个本机真实执行端（codex/WorkBuddy/mac dsh/ecs openclaw/minimax code），归一化为 source=exec 记录并入库；不读凭据、不登录、不造卡片。",
        "inputSchema": {"type": "object", "properties": {
            "dry_run": {"type": "boolean", "default": False, "description": "只返回观测结果，不写库"},
        }},
    },
    {
        "name": "probe_exec_agent",
        "description": "对执行端做真实 ACP initialize 存活探测；alive=null 表示无可用接口无法判定（非死），区别于 A2A 探活。",
        "inputSchema": {"type": "object", "properties": {
            "id": {"type": "string"}, "timeout": {"type": "integer", "default": 20},
        }, "required": ["id"]},
    },
    {
        "name": "record_reputation",
        "description": "追加一条信誉事件并给出聚合摘要。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "id": {"type": "string"},
                "rating": {"type": "integer", "minimum": 0, "maximum": 5},
                "reviewer": {"type": "string"},
                "note": {"type": "string"},
                "kind": {"type": "string", "default": "usage"},
            },
            "required": ["id", "rating", "reviewer"],
        },
    },
]


class MCPApp:
    def __init__(self, store_path: str, reputation_path: str, jwks_path: str | None):
        self.store = Store(store_path)
        self.reputation_path = reputation_path
        self.jwks_path = jwks_path

    def call_tool(self, name: str, args: dict[str, Any]) -> Any:
        if name == "search_agents":
            hits = search(self.store.all(), str(args.get("query", "")),
                          int(args.get("top_k", 5)), float(args.get("min_score", 0.01)))
            return [{"id": r.id, "name": r.name, "source": r.source,
                     "description": r.description, "score": s} for r, s in hits]
        if name == "get_agent":
            rec = self.store.get(str(args.get("id", "")))
            return rec.to_dict() if rec else {"error": "not found"}
        if name == "list_agents":
            return [{"id": r.id, "name": r.name, "source": r.source,
                     "version": r.version} for r in self.store.all()]
        if name == "verify_agent":
            rec = self.store.get(str(args.get("id", "")))
            if not rec:
                return {"error": "not found"}
            v = verify_card(rec.raw, jwks=self.jwks_path)
            return VerificationResult(
                status=v["status"], verified_count=v["verified_count"],
                details=v["details"]).to_dict()
        if name == "probe_agent":
            rec = self.store.get(str(args.get("id", "")))
            if not rec:
                return {"error": "not found"}
            return probe_record(rec, card_uri=args.get("card_uri"),
                                timeout=int(args.get("timeout", 4)),
                                passive=bool(args.get("passive", False))).to_dict()
        if name == "discover_exec_endpoints":
            from .exec_adapter import discover
            records = discover()
            dry = bool(args.get("dry_run", False))
            out = []
            for rec in records:
                if not dry:
                    self.store.put(rec)
                out.append(rec.to_dict())
            return {"stored": not dry, "count": len(out), "records": out}
        if name == "probe_exec_agent":
            from .exec_adapter import probe_exec
            rec = self.store.get(str(args.get("id", "")))
            if not rec:
                return {"error": "not found"}
            return probe_exec(rec, timeout=int(args.get("timeout", 20))).to_dict()
        if name == "record_reputation":
            sid = str(args.get("id", ""))
            rating = max(0, min(5, int(args.get("rating", 0))))
            ev = ReputationEvent(
                ts=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                subject=sid,
                rating=rating,
                reviewer=str(args.get("reviewer", "")),
                note=str(args.get("note", "")),
                kind=str(args.get("kind", "usage")),
            )
            append_event(self.reputation_path, ev)
            return summarize(read_events(self.reputation_path), sid).to_dict()
        return {"error": f"unknown tool: {name}"}

    def handle(self, msg: dict[str, Any]) -> dict[str, Any] | None:
        method = msg.get("method")
        mid = msg.get("id")
        if method == "initialize":
            return {"jsonrpc": "2.0", "id": mid, "result": {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "lodestar", "version": "0.1.0"},
            }}
        if method in ("notifications/initialized", "initialized"):
            return None
        if method == "ping":
            return {"jsonrpc": "2.0", "id": mid, "result": {}}
        if method == "tools/list":
            return {"jsonrpc": "2.0", "id": mid, "result": {"tools": TOOLS}}
        if method == "tools/call":
            params = msg.get("params", {}) or {}
            result = self.call_tool(str(params.get("name", "")), params.get("arguments", {}) or {})
            return {"jsonrpc": "2.0", "id": mid, "result": {
                "content": [{"type": "text", "text": json.dumps(result, ensure_ascii=False)}],
                "structuredContent": result,
            }}
        return {"jsonrpc": "2.0", "id": mid, "error": {
            "code": -32601, "message": f"Method not found: {method}"}}


def run_mcp(store_path: str, reputation_path: str, jwks_path: str | None = None) -> None:
    app = MCPApp(store_path, reputation_path, jwks_path)
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            continue
        resp = app.handle(msg)
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()
