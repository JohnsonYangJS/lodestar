"""最小信誉层：追加式事件 + 可移植聚合。

事件存 JSONL（一行一个事件），天然 append-only、便于导出与后续接入外部系统。
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable

from .models import ReputationEvent, ReputationSummary, utcnow

PRIOR = 3.0   # 贝叶斯先验强度
PRIOR_MEAN = 2.5  # 先验均值（0–5 量表）


def append_event(path: str | Path, event: ReputationEvent) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8") as f:
        f.write(json.dumps(event.to_dict(), ensure_ascii=False) + "\n")


def read_events(path: str | Path) -> list[ReputationEvent]:
    p = Path(path)
    if not p.exists():
        return []
    out: list[ReputationEvent] = []
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        d = json.loads(line)
        out.append(ReputationEvent(
            ts=d.get("ts", utcnow()),
            subject=d.get("subject", ""),
            rating=int(d.get("rating", 0)),
            reviewer=d.get("reviewer", ""),
            note=d.get("note", ""),
            task_ref=d.get("task_ref", ""),
            kind=d.get("kind", "usage"),
        ))
    return out


def summarize(events: Iterable[ReputationEvent], subject: str | None = None) -> ReputationSummary:
    evs = [e for e in events if subject is None or e.subject == subject]
    if not evs:
        return ReputationSummary()
    ratings = [max(0, min(5, e.rating)) for e in evs]
    mean = sum(ratings) / len(ratings)
    adjusted = (PRIOR * PRIOR_MEAN + sum(ratings)) / (PRIOR + len(ratings))
    return ReputationSummary(count=len(evs), mean=round(mean, 2),
                             adjusted=round(adjusted, 2))
