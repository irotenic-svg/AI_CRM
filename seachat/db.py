from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable


@dataclass(frozen=True)
class ChatMessage:
    role: str
    content: str
    created_at: str


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def connect(db_path: str) -> sqlite3.Connection:
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def ensure_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        PRAGMA journal_mode=WAL;

        CREATE TABLE IF NOT EXISTS users (
            phone_number TEXT PRIMARY KEY,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS chat_messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            phone_number TEXT NOT NULL,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            metadata_json TEXT NOT NULL DEFAULT '{}',
            created_at TEXT NOT NULL,
            FOREIGN KEY(phone_number) REFERENCES users(phone_number)
        );

        CREATE INDEX IF NOT EXISTS idx_chat_messages_phone_time
        ON chat_messages(phone_number, created_at);
        """
    )
    conn.commit()


def ensure_user(conn: sqlite3.Connection, phone_number: str) -> None:
    conn.execute(
        "INSERT OR IGNORE INTO users(phone_number, created_at) VALUES (?, ?)",
        (phone_number, _utc_now_iso()),
    )
    conn.commit()


def add_chat_message(
    conn: sqlite3.Connection,
    phone_number: str,
    role: str,
    content: str,
    metadata: dict[str, Any] | None = None,
) -> None:
    ensure_user(conn, phone_number)
    conn.execute(
        """
        INSERT INTO chat_messages(phone_number, role, content, metadata_json, created_at)
        VALUES (?, ?, ?, ?, ?)
        """,
        (phone_number, role, content, json.dumps(metadata or {}, ensure_ascii=False), _utc_now_iso()),
    )
    conn.commit()


def fetch_chat_history(
    conn: sqlite3.Connection, phone_number: str, limit: int = 30
) -> list[ChatMessage]:
    rows = conn.execute(
        """
        SELECT role, content, created_at
        FROM chat_messages
        WHERE phone_number = ?
        ORDER BY id DESC
        LIMIT ?
        """,
        (phone_number, limit),
    ).fetchall()
    rows = list(reversed(rows))
    return [ChatMessage(role=r["role"], content=r["content"], created_at=r["created_at"]) for r in rows]


def delete_chat_history(conn: sqlite3.Connection, phone_number: str) -> int:
    cur = conn.execute(
        "DELETE FROM chat_messages WHERE phone_number = ?",
        (phone_number,),
    )
    conn.execute(
        "DELETE FROM users WHERE phone_number = ?",
        (phone_number,),
    )
    conn.commit()
    return cur.rowcount


def run_readonly_query(conn: sqlite3.Connection, sql: str, params: Iterable[Any] | None = None) -> list[dict[str, Any]]:
    sql_strip = sql.strip().lower()
    if not sql_strip.startswith("select"):
        raise ValueError("Only SELECT is allowed")
    cur = conn.execute(sql, tuple(params or ()))
    cols = [d[0] for d in cur.description] if cur.description else []
    out: list[dict[str, Any]] = []
    for row in cur.fetchall():
        out.append({c: row[c] for c in cols})
    return out


def list_phone_numbers(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT u.phone_number, u.created_at,
               (SELECT COUNT(*) FROM chat_messages WHERE phone_number = u.phone_number) AS msg_count,
               (SELECT created_at FROM chat_messages WHERE phone_number = u.phone_number ORDER BY id DESC LIMIT 1) AS last_msg_at
        FROM users u
        ORDER BY last_msg_at DESC NULLS LAST
        """
    ).fetchall()
    return [
        {
            "phone_number": r["phone_number"],
            "created_at": r["created_at"],
            "message_count": r["msg_count"],
            "last_message_at": r["last_msg_at"],
        }
        for r in rows
    ]


def get_db_schema(conn: sqlite3.Connection) -> dict[str, Any]:
    tables = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
    ).fetchall()
    schema: dict[str, Any] = {"tables": {}}
    for t in tables:
        name = t["name"]
        cols = conn.execute(f"PRAGMA table_info({name})").fetchall()
        schema["tables"][name] = [{"name": c["name"], "type": c["type"]} for c in cols]
    return schema

