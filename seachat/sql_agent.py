from __future__ import annotations

import json
import sqlite3
from typing import Any

from . import db
from .llm import LLM, ToolSpec


def build_sql_tools(conn: sqlite3.Connection) -> list[ToolSpec]:
    def _get_schema(_: dict[str, Any]) -> Any:
        return db.get_db_schema(conn)

    def _run_query(args: dict[str, Any]) -> Any:
        sql = str(args.get("sql") or "")
        params = args.get("params") or []
        if not isinstance(params, list):
            raise ValueError("params must be a list")
        return {"rows": db.run_readonly_query(conn, sql, params=params)}

    return [
        ToolSpec(
            name="get_db_schema",
            description="获取 SQLite 数据库的表结构与字段信息",
            parameters={
                "type": "object",
                "properties": {},
                "required": [],
            },
            handler=_get_schema,
        ),
        ToolSpec(
            name="run_sql_query",
            description="执行只读 SQL 查询（仅 SELECT），返回结果行",
            parameters={
                "type": "object",
                "properties": {
                    "sql": {"type": "string", "description": "要执行的 SELECT 语句"},
                    "params": {"type": "array", "items": {}, "description": "SQLite 参数数组，可选"},
                },
                "required": ["sql"],
            },
            handler=_run_query,
        ),
    ]


def answer_sql_question(llm: LLM, conn: sqlite3.Connection, system_prompt: str, question: str) -> str:
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": question},
    ]
    tools = build_sql_tools(conn)
    return llm.chat_with_tools(messages=messages, tools=tools)


def safe_json(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False)

