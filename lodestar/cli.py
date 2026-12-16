"""命令行入口：lodestar <command> ..."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

from . import __version__
from .ingest import ingest
from .match import search
from .models import ReputationEvent, VerificationResult
from .pipeline import build_report
from .probe import probe_record
from .reputation import append_event, read_events, summarize
from .signing import sign_card, verify_card
from .store import Store
from .validate import validate_record

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DATA = ROOT / "data"


def dump(obj) -> None:
    if hasattr(obj, "to_dict"):
        obj = obj.to_dict()
    print(json.dumps(obj, ensure_ascii=False, indent=2))


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="lodestar",
        description="厂商中立、可自建的 Agent 发现与信任工具箱（MVP）",
    )
    p.add_argument("--data-dir", default=str(DEFAULT_DATA), help="数据目录")
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("init", help="初始化数据目录")

    sp = sub.add_parser("ingest", help="摄取 Agent Card / server.json")
    sp.add_argument("uri", help="本地路径或 http(s) URL")
    sp.add_argument("--kind", choices=["a2a", "mcp"], help="强制文档类型")

    sub.add_parser("list", help="列出已摄取 Agent")

    sp = sub.add_parser("discover", help="只读发现五个本机真实执行端并入库（source=exec）")
    sp.add_argument("--dry-run", action="store_true", help="只打印观测，不写库")

    sp = sub.add_parser("probe-exec", help="对执行端做真实 ACP initialize 存活探测")
    sp.add_argument("id")
    sp.add_argument("--timeout", type=int, default=20)

    sp = sub.add_parser("verify", help="核验签名")
    sp.add_argument("id")
    sp.add_argument("--jwks", help="受信任 JWKS 文件路径")

    sp = sub.add_parser("probe", help="主动探测")
    sp.add_argument("id")
    sp.add_argument("--card-uri", help="覆盖卡片地址（本地探测用）")
    sp.add_argument("--timeout", type=int, default=4)

    sp = sub.add_parser("search", help="语义意图检索")
    sp.add_argument("query")
    sp.add_argument("--top-k", type=int, default=5)
    sp.add_argument("--min-score", type=float, default=0.01)
    sp.add_argument("--verified-only", action="store_true")
    sp.add_argument("--healthy-only", action="store_true")

    sp = sub.add_parser("repute", help="写入一条信誉事件")
    sp.add_argument("id")
    sp.add_argument("--rating", type=int, required=True)
    sp.add_argument("--reviewer", required=True)
    sp.add_argument("--note", default="")
    sp.add_argument("--kind", default="usage")

    sp = sub.add_parser("report", help="综合信任报告")
    sp.add_argument("id")
    sp.add_argument("--jwks")
    sp.add_argument("--card-uri")
    sp.add_argument("--timeout", type=int, default=4)

    sp = sub.add_parser("sign", help="用 P-256 私钥签发 Agent Card (ES256)")
    sp.add_argument("card")
    sp.add_argument("--key", required=True)
    sp.add_argument("--kid", required=True)
    sp.add_argument("--jku")
    sp.add_argument("--out", help="输出路径；默认 <card>.signed.json")

    sp = sub.add_parser("mock-agent", help="启动本地 mock A2A Agent")
    sp.add_argument("--port", type=int, required=True)
    sp.add_argument("--card", required=True)
    sp.add_argument("--mode", choices=["ok", "404", "badjson"], default="ok")

    sp = sub.add_parser("mcp", help="运行 MCP stdio server")
    sp.add_argument("--jwks")
    return p


def main(argv: list[str] | None = None) -> None:
    args = build_parser().parse_args(argv)
    data_dir = Path(args.data_dir)
    data_dir.mkdir(parents=True, exist_ok=True)
    store = Store(data_dir / "store.json")
    rep_path = data_dir / "reputation.jsonl"

    cmd = args.cmd
    if cmd == "init":
        dump({"data_dir": str(data_dir), "status": "ready"})
    elif cmd == "ingest":
        rec = ingest(args.uri, args.kind)
        ok, errs = validate_record(rec)
        store.put(rec)
        dump({"id": rec.id, "source": rec.source, "name": rec.name,
              "version": rec.version, "endpoints": rec.endpoints,
              "skills": [s.name for s in rec.skills],
              "valid": ok, "errors": errs})
    elif cmd == "list":
        dump([{"id": r.id, "name": r.name, "source": r.source,
               "version": r.version} for r in store.all()])
    elif cmd == "discover":
        from .exec_adapter import discover
        records = discover()
        out = []
        for rec in records:
            ok, errs = validate_record(rec)
            if not args.dry_run:
                store.put(rec)
            out.append({"id": rec.id, "source": rec.source, "name": rec.name,
                        "version": rec.version, "endpoints": rec.endpoints,
                        "valid": ok, "errors": errs,
                        "observed": (rec.raw or {}).get("observed", {})})
        dump({"stored": not args.dry_run, "count": len(out), "records": out})
    elif cmd == "probe-exec":
        from .exec_adapter import probe_exec
        rec = store.get(args.id)
        if not rec:
            dump({"error": "not found", "id": args.id})
            return
        dump(probe_exec(rec, timeout=args.timeout))
    elif cmd == "verify":
        rec = store.get(args.id)
        if not rec:
            dump({"error": "not found", "id": args.id})
            return
        v = verify_card(rec.raw, jwks=args.jwks)
        dump(VerificationResult(
            status=v["status"], verified_count=v["verified_count"],
            details=v["details"]))
    elif cmd == "probe":
        rec = store.get(args.id)
        if not rec:
            dump({"error": "not found", "id": args.id})
            return
        dump(probe_record(rec, card_uri=args.card_uri, timeout=args.timeout))
    elif cmd == "search":
        hits = search(store.all(), args.query, args.top_k, args.min_score)
        out = []
        for rec, score in hits:
            item = {"id": rec.id, "name": rec.name, "source": rec.source,
                    "score": score, "description": rec.description}
            if args.verified_only:
                v = verify_card(rec.raw, jwks=None)
                item["verify_status"] = v["status"]
            if args.healthy_only:
                pr = probe_record(rec, timeout=4)
                item["is_healthy"] = pr.is_healthy
                item["task_conformance"] = pr.task_conformance
            out.append(item)
        if args.verified_only:
            out = [x for x in out if x.get("verify_status") == "verified"]
        if args.healthy_only:
            out = [x for x in out if x.get("is_healthy")]
        dump(out)
    elif cmd == "repute":
        ev = ReputationEvent(
            ts=datetime.now(timezone.utc).isoformat(timespec="seconds"),
            subject=args.id, rating=max(0, min(5, args.rating)),
            reviewer=args.reviewer, note=args.note, kind=args.kind,
        )
        append_event(rep_path, ev)
        dump(summarize(read_events(rep_path), args.id))
    elif cmd == "report":
        rec = store.get(args.id)
        if not rec:
            dump({"error": "not found", "id": args.id})
            return
        v = verify_card(rec.raw, jwks=args.jwks)
        verification = VerificationResult(
            status=v["status"], verified_count=v["verified_count"], details=v["details"])
        pr = probe_record(rec, card_uri=args.card_uri, timeout=args.timeout)
        rep = summarize(read_events(rep_path), rec.id)
        dump(build_report(rec, verification, pr, rep))
    elif cmd == "sign":
        import json as _json
        card = _json.loads(Path(args.card).read_text(encoding="utf-8"))
        signed = sign_card(card, args.key, args.kid, args.jku)
        out = Path(args.out) if args.out else Path(str(args.card) + ".signed.json")
        out.write_text(_json.dumps(signed, ensure_ascii=False, indent=2) + "\n",
                       encoding="utf-8")
        dump({"signed_card": str(out), "signatures": len(signed["signatures"])})
    elif cmd == "mock-agent":
        from .mock_agent import run_mock_agent
        run_mock_agent(args.port, args.card, args.mode)
    elif cmd == "mcp":
        from .mcp_server import run_mcp
        run_mcp(str(data_dir / "store.json"), str(rep_path), args.jwks)


if __name__ == "__main__":
    main()
