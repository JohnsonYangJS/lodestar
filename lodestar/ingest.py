"""摄取层：读取 A2A Agent Card / MCP server.json，归一化为 AgentRecord。"""

from __future__ import annotations

import hashlib
import json
import urllib.request
from pathlib import Path
from typing import Any

from .models import AgentRecord, Skill


def make_id(source_uri: str, name: str) -> str:
    return hashlib.sha1(f"{source_uri}|{name}".encode("utf-8")).hexdigest()[:12]


def detect_kind(doc: dict[str, Any]) -> str:
    """粗粒度识别文档类型。"""
    if "signatures" in doc or "supportedInterfaces" in doc or "protocolVersion" in doc:
        return "a2a"
    if "serverInfo" in doc or "packages" in doc or "remotes" in doc:
        return "mcp"
    if "skills" in doc and "name" in doc and "description" in doc:
        return "a2a"  # 兼容 0.3 风格最小卡
    if "name" in doc and ("description" in doc or "version" in doc):
        return "mcp"
    raise ValueError("无法识别文档类型（既不像 A2A Agent Card，也不像 MCP server.json）")


def _skills_from_list(items: list[Any]) -> list[Skill]:
    out: list[Skill] = []
    for item in items or []:
        if isinstance(item, dict):
            out.append(Skill(
                id=str(item.get("id", "")),
                name=str(item.get("name", "")),
                description=str(item.get("description", "")),
                tags=[str(t) for t in item.get("tags", []) or []],
            ))
        elif isinstance(item, str):
            out.append(Skill(id=item, name=item))
    return out


def normalize_a2a(doc: dict[str, Any], source_uri: str) -> AgentRecord:
    endpoints: list[str] = []
    for iface in doc.get("supportedInterfaces", []) or []:
        if isinstance(iface, dict) and iface.get("url"):
            endpoints.append(str(iface["url"]))
    if not endpoints and doc.get("url"):
        endpoints.append(str(doc["url"]))

    provider = doc.get("provider", {}) or {}
    return AgentRecord(
        id=make_id(source_uri, str(doc.get("name", ""))),
        source="a2a",
        source_uri=source_uri,
        name=str(doc.get("name", "")),
        description=str(doc.get("description", "")),
        provider={
            "organization": str(provider.get("organization", "")),
            "url": str(provider.get("url", "")),
        },
        version=str(doc.get("version", "")),
        protocol_version=str(doc.get("protocolVersion", "")),
        endpoints=endpoints,
        skills=_skills_from_list(doc.get("skills", []) or []),
        signatures=list(doc.get("signatures", []) or []),
        raw=doc,
    )


def normalize_mcp(doc: dict[str, Any], source_uri: str) -> AgentRecord:
    endpoints: list[str] = []
    for remote in doc.get("remotes", []) or []:
        if isinstance(remote, dict) and remote.get("url"):
            endpoints.append(str(remote["url"]))
    for pkg in doc.get("packages", []) or []:
        if isinstance(pkg, dict):
            loc = pkg.get("name") or pkg.get("identifier")
            if loc:
                endpoints.append(f"{pkg.get('registry_name', 'package')}:{loc}")
    if not endpoints and doc.get("repository_url"):
        endpoints.append(str(doc["repository_url"]))

    info = doc.get("serverInfo", {}) or {}
    name = str(doc.get("name", ""))
    short = name.split("/")[-1].replace("-", " ")
    skills = _skills_from_list(doc.get("keywords", []) or [])
    if not skills:
        skills = [Skill(id=short, name=short, description=str(doc.get("description", "")))]
    return AgentRecord(
        id=make_id(source_uri, name),
        source="mcp",
        source_uri=source_uri,
        name=name or str(info.get("name", "")),
        description=str(doc.get("description", "")),
        provider={"organization": "", "url": str(doc.get("repository_url", ""))},
        version=str(doc.get("version", str(info.get("version", "")))),
        protocol_version="mcp",
        endpoints=endpoints,
        skills=skills,
        raw=doc,
    )


def normalize(doc: dict[str, Any], source_uri: str, kind: str | None = None) -> AgentRecord:
    kind = kind or detect_kind(doc)
    if kind == "a2a":
        return normalize_a2a(doc, source_uri)
    if kind == "mcp":
        return normalize_mcp(doc, source_uri)
    raise ValueError(f"未知文档类型: {kind}")


def load_document(uri: str, timeout: int = 5) -> dict[str, Any]:
    """从本地路径或 http(s) URL 读取 JSON。"""
    if uri.startswith("http://") or uri.startswith("https://"):
        with urllib.request.urlopen(uri, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    return json.loads(Path(uri).read_text(encoding="utf-8"))


def ingest_document(doc: dict[str, Any], uri: str,
                    kind: str | None = None) -> AgentRecord:
    """把已载入的 JSON 文档归一化；uri 作为来源地址（第三方检查用公开 URL）。

    MCP 官方 Registry 用 {"server": {...}, "_meta": {...}} 包装 server.json；
    顶层没有 server.json 自己的字段时才解包，避免误伤普通卡片。
    """
    if (isinstance(doc, dict) and isinstance(doc.get("server"), dict)
            and not any(k in doc for k in (
                "signatures", "supportedInterfaces", "protocolVersion",
                "serverInfo", "packages", "remotes"))):
        doc = doc["server"]
    return normalize(doc, uri, kind)


def ingest(uri: str, kind: str | None = None) -> AgentRecord:
    return ingest_document(load_document(uri), uri, kind)
