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
from .render import BOUNDARY, build_row, render_html, render_report_text, render_table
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


def _derive_card_uri(record) -> str | None:
    """A2A 卡片惯例地址：从记录的首个 http(s) 端点推导，便于汇总探活。"""
    for ep in record.endpoints:
        if ep.startswith(("http://", "https://")):
            return ep.rstrip("/") + "/.well-known/agent-card.json"
    return None


def _card_uri_for(record) -> str | None:
    """只读探活优先用摄取时的公开来源地址；本地来源再回退到端点推导。"""
    src = getattr(record, "source_uri", "") or ""
    if src.startswith(("http://", "https://")):
        return src
    return _derive_card_uri(record)


def _collect_rows(store, rep_path, *, jwks=None, timeout=4, live=False,
                  passive=False):
    """汇总全部 Agent 的呈现行；执行端默认用发现时的 ACP 快照，避免卡顿。"""
    from .exec_adapter import probe_exec
    rows = []
    for rec in store.all():
        rep = summarize(read_events(rep_path), rec.id)
        if rec.source == "exec":
            alive = None
            if live:
                alive = probe_exec(rec, timeout=max(timeout, 6)).alive
            else:
                cached = ((rec.raw or {}).get("observed") or {}).get("acp") or {}
                alive = cached.get("alive")
            rows.append(build_row(rec, reputation=rep, exec_alive=alive))
            continue
        v = verify_card(rec.raw, jwks=jwks)
        verification = VerificationResult(
            status=v["status"], verified_count=v["verified_count"], details=v["details"])
        pr = probe_record(rec, card_uri=_card_uri_for(rec), timeout=timeout,
                          passive=passive)
        report = build_report(rec, verification, pr, rep)
        rows.append(build_row(rec, verification=verification, probe=pr,
                              reputation=rep, composite=report.composite,
                              coverage=report.coverage, reasons=report.reasons))
    return rows


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="lodestar",
        description="厂商中立、可自建的 Agent 发现与信任工具箱（MVP）",
    )
    p.add_argument("--data-dir", default=str(DEFAULT_DATA), help="数据目录")
    p.add_argument("--json", dest="global_json", action="store_true",
                   help="report / overview 输出原始 JSON（默认人类可读摘要）")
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
    sp.add_argument("--passive", action="store_true",
                    help="只读检查：不向端点发送真实任务（用于陌生第三方）")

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

    sp = sub.add_parser("report", help="综合信任报告（默认可读摘要，--json 出原始信号）")
    sp.add_argument("id")
    sp.add_argument("--jwks")
    sp.add_argument("--card-uri")
    sp.add_argument("--timeout", type=int, default=4)
    sp.add_argument("--json", action="store_true", help="输出原始 JSON")
    sp.add_argument("--html", metavar="PATH", help="另存单文件离线 HTML 报告")
    sp.add_argument("--verbose", action="store_true", help="附带提示信息")
    sp.add_argument("--passive", action="store_true",
                    help="只读检查：不向端点发送真实任务（用于陌生第三方）")

    sp = sub.add_parser("overview", help="一眼看懂的信任摘要（全部 Agent）")
    sp.add_argument("--jwks", help="验签公钥；不传则签名标为未核签")
    sp.add_argument("--timeout", type=int, default=4)
    sp.add_argument("--live", action="store_true",
                    help="重新对执行端做 ACP 握手（默认用发现时快照）")
    sp.add_argument("--passive", action="store_true",
                    help="只读检查：不向端点发送真实任务（用于陌生第三方）")
    sp.add_argument("--json", action="store_true", help="输出原始 JSON")
    sp.add_argument("--html", metavar="PATH", help="另存单文件离线 HTML 报告")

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
        dump(probe_record(rec, card_uri=args.card_uri or _card_uri_for(rec),
                          timeout=args.timeout, passive=args.passive))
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
        as_json = args.global_json or args.json
        rep = summarize(read_events(rep_path), rec.id)
        if rec.source == "exec":
            from .exec_adapter import probe_exec
            alive = probe_exec(rec, timeout=max(args.timeout, 6)).alive
            row = build_row(rec, reputation=rep, exec_alive=alive)
            if as_json:
                dump({"record": rec.to_dict(), "verification": None, "probe": None,
                      "exec_alive": alive, "reputation": rep.to_dict(),
                      "composite": None, "coverage": None, "reasons": row["why"]})
                return
            print(render_report_text(row, verbose=args.verbose))
            if args.html:
                Path(args.html).write_text(render_html([row]), encoding="utf-8")
                print(f"HTML 报告已写入: {args.html}")
            return
        v = verify_card(rec.raw, jwks=args.jwks)
        verification = VerificationResult(
            status=v["status"], verified_count=v["verified_count"], details=v["details"])
        pr = probe_record(rec, card_uri=args.card_uri or _card_uri_for(rec),
                          timeout=args.timeout, passive=args.passive)
        report = build_report(rec, verification, pr, rep)
        if as_json:
            dump(report)
            return
        row = build_row(rec, verification=verification, probe=pr, reputation=rep,
                        composite=report.composite, coverage=report.coverage,
                        reasons=report.reasons)
        print(render_report_text(row, verbose=args.verbose))
        if args.html:
            Path(args.html).write_text(render_html([row]), encoding="utf-8")
            print(f"HTML 报告已写入: {args.html}")
    elif cmd == "overview":
        rows = _collect_rows(store, rep_path, jwks=args.jwks,
                             timeout=args.timeout, live=args.live,
                             passive=args.passive)
        if args.global_json or args.json:
            dump(rows)
        else:
            print(render_table(rows) if rows
                  else "库里还没有 Agent。先 ingest 一张 Agent Card，或运行 discover。")
            print()
            print(BOUNDARY)
            if args.html:
                Path(args.html).write_text(render_html(rows), encoding="utf-8")
                print(f"HTML 报告已写入: {args.html}")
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
