"""SQLite 持久化：会话历史 + 上传记录。

教学重点：
- 用标准库 sqlite3 就能完成 CRUD，先建立「表结构 → SQL → Python」直觉
- 生产可换成 PostgreSQL（SQL 语句几乎一样，换驱动与连接串即可）
"""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator, Literal

from app.config import DB_PATH

Kind = Literal["chat", "agent"]


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def ensure_db(path: Path | None = None) -> Path:
    db_path = Path(path) if path else DB_PATH
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                kind TEXT NOT NULL CHECK (kind IN ('chat', 'agent')),
                question TEXT NOT NULL,
                answer TEXT NOT NULL,
                meta_json TEXT NOT NULL DEFAULT '{}',
                created_at TEXT NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_history_session
            ON history(session_id, created_at DESC);

            CREATE TABLE IF NOT EXISTS uploads (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                filename TEXT NOT NULL,
                stored_path TEXT NOT NULL,
                pages INTEGER NOT NULL DEFAULT 0,
                chunks INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            );
            """
        )
        conn.commit()
    return db_path


@contextmanager
def connect(path: Path | None = None) -> Iterator[sqlite3.Connection]:
    db_path = Path(path) if path else DB_PATH
    ensure_db(db_path)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def add_history(
    *,
    session_id: str,
    kind: Kind,
    question: str,
    answer: str,
    meta: dict[str, Any] | None = None,
) -> int:
    payload = json.dumps(meta or {}, ensure_ascii=False)
    with connect() as conn:
        cur = conn.execute(
            """
            INSERT INTO history (session_id, kind, question, answer, meta_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (session_id, kind, question, answer, payload, _utc_now()),
        )
        return int(cur.lastrowid)


def list_history(
    *,
    session_id: str | None = None,
    kind: Kind | None = None,
    limit: int = 50,
) -> list[dict[str, Any]]:
    clauses: list[str] = []
    params: list[Any] = []
    if session_id:
        clauses.append("session_id = ?")
        params.append(session_id)
    if kind:
        clauses.append("kind = ?")
        params.append(kind)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    sql = f"""
        SELECT id, session_id, kind, question, answer, meta_json, created_at
        FROM history
        {where}
        ORDER BY id DESC
        LIMIT ?
    """
    params.append(max(1, min(limit, 200)))
    with connect() as conn:
        rows = conn.execute(sql, params).fetchall()
    items: list[dict[str, Any]] = []
    for row in rows:
        try:
            meta = json.loads(row["meta_json"] or "{}")
        except json.JSONDecodeError:
            meta = {}
        items.append(
            {
                "id": row["id"],
                "session_id": row["session_id"],
                "kind": row["kind"],
                "question": row["question"],
                "answer": row["answer"],
                "meta": meta,
                "created_at": row["created_at"],
            }
        )
    return items


def add_upload(*, filename: str, stored_path: str, pages: int, chunks: int) -> int:
    with connect() as conn:
        cur = conn.execute(
            """
            INSERT INTO uploads (filename, stored_path, pages, chunks, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (filename, stored_path, pages, chunks, _utc_now()),
        )
        return int(cur.lastrowid)
