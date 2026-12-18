import json
import sqlite3
from datetime import datetime, timezone
from app.core.config import get_settings

settings = get_settings()

def init_db() -> None:
    con = sqlite3.connect(settings.audit_db_path)
    con.execute(
        """CREATE TABLE IF NOT EXISTS query_audit (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT NOT NULL,
            question TEXT NOT NULL,
            source_used TEXT NOT NULL,
            trace_json TEXT NOT NULL
        )"""
    )
    con.execute(
        """CREATE TABLE IF NOT EXISTS chat_sessions (
            id TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )"""
    )
    con.execute(
        """CREATE TABLE IF NOT EXISTS chat_messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT NOT NULL,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            source_used TEXT DEFAULT '',
            trace_json TEXT DEFAULT '[]',
            citations_json TEXT DEFAULT '[]',
            created_at TEXT NOT NULL
        )"""
    )
    con.commit()
    con.close()

def write_audit(question: str, source_used: str, trace: list[str]) -> None:
    con = sqlite3.connect(settings.audit_db_path)
    con.execute(
        "INSERT INTO query_audit(created_at, question, source_used, trace_json) VALUES (?, ?, ?, ?)",
        (datetime.now(timezone.utc).isoformat(), question, source_used, json.dumps(trace)),
    )
    con.execute(
        """CREATE TABLE IF NOT EXISTS chat_sessions (
            id TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )"""
    )
    con.execute(
        """CREATE TABLE IF NOT EXISTS chat_messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT NOT NULL,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            source_used TEXT DEFAULT '',
            trace_json TEXT DEFAULT '[]',
            citations_json TEXT DEFAULT '[]',
            created_at TEXT NOT NULL
        )"""
    )
    con.commit()
    con.close()


def save_chat_turn(
    session_id: str,
    question: str,
    answer: str,
    source_used: str,
    trace: list[str],
    citations: list[dict],
) -> None:
    now = datetime.now(timezone.utc).isoformat()
    title = question.strip()[:60] + ("..." if len(question.strip()) > 60 else "")
    con = sqlite3.connect(settings.audit_db_path)
    con.execute(
        """INSERT INTO chat_sessions(id, title, created_at, updated_at)
           VALUES (?, ?, ?, ?)
           ON CONFLICT(id) DO UPDATE SET updated_at = excluded.updated_at""",
        (session_id, title, now, now),
    )
    con.execute(
        """INSERT INTO chat_messages(session_id, role, content, source_used, trace_json, citations_json, created_at)
           VALUES (?, 'user', ?, '', '[]', '[]', ?)""",
        (session_id, question, now),
    )
    con.execute(
        """INSERT INTO chat_messages(session_id, role, content, source_used, trace_json, citations_json, created_at)
           VALUES (?, 'assistant', ?, ?, ?, ?, ?)""",
        (session_id, answer, source_used, json.dumps(trace), json.dumps(citations), now),
    )
    con.commit()
    con.close()

def list_chat_sessions(limit: int = 30) -> list[dict]:
    con = sqlite3.connect(settings.audit_db_path)
    con.row_factory = sqlite3.Row
    rows = con.execute(
        "SELECT id, title, created_at, updated_at FROM chat_sessions ORDER BY updated_at DESC LIMIT ?",
        (limit,),
    ).fetchall()
    con.close()
    return [dict(r) for r in rows]

def get_chat_messages(session_id: str) -> list[dict]:
    con = sqlite3.connect(settings.audit_db_path)
    con.row_factory = sqlite3.Row
    rows = con.execute(
        """SELECT role, content, source_used, trace_json, citations_json, created_at
           FROM chat_messages WHERE session_id = ? ORDER BY id ASC""",
        (session_id,),
    ).fetchall()
    con.close()
    messages = []
    for r in rows:
        messages.append({
            "role": r["role"],
            "content": r["content"],
            "source_used": r["source_used"],
            "trace": json.loads(r["trace_json"] or "[]"),
            "citations": json.loads(r["citations_json"] or "[]"),
            "created_at": r["created_at"],
        })
    return messages

def delete_chat_session(session_id: str) -> None:
    con = sqlite3.connect(settings.audit_db_path)
    con.execute("DELETE FROM chat_messages WHERE session_id = ?", (session_id,))
    con.execute("DELETE FROM chat_sessions WHERE id = ?", (session_id,))
    con.commit()
    con.close()
