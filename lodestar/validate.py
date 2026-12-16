"""结构校验层：对归一化后的记录做最小 schema 校验。"""

from __future__ import annotations

from .models import AgentRecord


def validate_record(record: AgentRecord) -> tuple[bool, list[str]]:
    errors: list[str] = []
    if not record.name.strip():
        errors.append("缺少 name")
    if not record.description.strip():
        errors.append("缺少 description")
    if record.source == "a2a":
        if not record.version.strip():
            errors.append("A2A Agent Card 缺少 version")
        if not record.endpoints:
            errors.append("A2A Agent Card 缺少 url / supportedInterfaces")
        for i, s in enumerate(record.skills):
            if not s.name and not s.id:
                errors.append(f"skills[{i}] 缺少 name/id")
    elif record.source == "mcp":
        if not record.version.strip():
            errors.append("MCP server.json 缺少 version")
    elif record.source == "exec":
        # 执行端不是 A2A/MCP 文档，不强求 version / endpoints；
        # 只要求有名字和描述（由只读观测得到）。
        if not record.description.strip():
            errors.append("执行端记录缺少 description")
    else:
        errors.append(f"未知来源类型: {record.source}")
    return (len(errors) == 0), errors
