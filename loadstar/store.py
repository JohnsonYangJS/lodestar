"""本地 JSON 文件存储，原子写入。"""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Iterable

from .models import AgentRecord


class Store:
    def __init__(self, path: str | Path):
        self.path = Path(path)

    def _load(self) -> dict[str, dict]:
        if not self.path.exists():
            return {}
        return json.loads(self.path.read_text(encoding="utf-8"))

    def _save(self, data: dict[str, dict]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=str(self.path.parent), suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            os.replace(tmp, self.path)
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)

    def put(self, record: AgentRecord) -> None:
        data = self._load()
        data[record.id] = record.to_dict()
        self._save(data)

    def get(self, record_id: str) -> AgentRecord | None:
        data = self._load()
        d = data.get(record_id)
        return AgentRecord.from_dict(d) if d else None

    def all(self) -> list[AgentRecord]:
        return [AgentRecord.from_dict(d) for d in self._load().values()]

    def find_by_name(self, name: str) -> AgentRecord | None:
        for rec in self.all():
            if rec.name == name:
                return rec
        return None

    def delete(self, record_id: str) -> bool:
        data = self._load()
        if record_id not in data:
            return False
        del data[record_id]
        self._save(data)
        return True

    def clear(self) -> None:
        if self.path.exists():
            self.path.unlink()
