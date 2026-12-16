"""本地 mock A2A Agent，用于无外网演示真实 HTTP 探测。

模式：
  ok       - 正常返回 JSON-RPC result
  404      - message/send 返回 404
  badjson  - message/send 返回非法 JSON
"""

from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


def make_handler(card: dict, mode: str):
    class Handler(BaseHTTPRequestHandler):
        def _send(self, code: int, body: bytes, ctype: str = "application/json"):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):  # noqa: N802
            if self.path.startswith("/.well-known/agent-card.json") or \
               self.path.startswith("/.well-known/agent.json") or \
               self.path == "/":
                body = json.dumps(card, ensure_ascii=False).encode("utf-8")
                self._send(200, body)
            else:
                self._send(404, b'{"error":"not found"}')

        def do_POST(self):  # noqa: N802
            length = int(self.headers.get("Content-Length", 0))
            self.rfile.read(length)
            if mode == "404":
                self._send(404, b'{"error":"not found"}')
            elif mode == "badjson":
                self._send(200, b"{not valid json", "application/json")
            else:
                result = {
                    "jsonrpc": "2.0",
                    "id": "probe-1",
                    "result": {
                        "message": {
                            "role": "agent",
                            "parts": [{"kind": "text", "text": "pong"}],
                            "messageId": "probe-reply-1",
                        }
                    },
                }
                self._send(200, json.dumps(result).encode("utf-8"))

        def log_message(self, fmt, *args):  # 静默
            pass

    return Handler


def run_mock_agent(port: int, card_path: str, mode: str = "ok") -> None:
    card = json.loads(Path(card_path).read_text(encoding="utf-8"))
    handler = make_handler(card, mode)
    server = ThreadingHTTPServer(("127.0.0.1", port), handler)
    print(f"mock A2A agent on http://127.0.0.1:{port} mode={mode}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
