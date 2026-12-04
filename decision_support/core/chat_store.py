"""
==============================================================================
VIETNAM EQUITY INTELLIGENCE — SHARED TEMPORARY CHAT SESSION STORE (SQLITE)
File: decision_support/core/chat_store.py
==============================================================================
Lưu lịch sử hội thoại tạm theo phiên (mặc định TTL 2 giờ, tối đa 20 lượt/phiên)
trong SQLite WAL ở thư mục tạm hệ thống để chia sẻ đồng bộ giữa nhiều Gunicorn
workers trên Render, kể cả khi iframe sandbox của Power BI chặn sessionStorage.
"""

from contextlib import closing
import hashlib
import json
import os
import sqlite3
import tempfile
import time
from typing import Any, Dict, List, Optional

DEFAULT_TTL_SECONDS = int(os.getenv("CHAT_HISTORY_TTL_SECONDS", "7200"))  # 2 giờ
MAX_TURNS_PER_SESSION = int(os.getenv("CHAT_HISTORY_MAX_TURNS", "20"))
DEFAULT_STORE_PATH = os.getenv(
    "CHAT_STORE_PATH",
    os.path.join(tempfile.gettempdir(), "vn30_dss_chat_sessions.sqlite3"),
)


def _get_conn(db_path: str = DEFAULT_STORE_PATH) -> sqlite3.Connection:
    parent = os.path.dirname(db_path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    conn = sqlite3.connect(db_path, timeout=5.0)
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS chat_sessions (
            session_key TEXT PRIMARY KEY,
            history_json TEXT NOT NULL,
            updated_at REAL NOT NULL
        )
        """
    )
    return conn


def build_session_key(
    client_ip: str,
    user_agent: str,
    explicit_session_id: Optional[str] = None,
) -> str:
    """Tạo khóa phiên ổn định cho cùng một người dùng Power BI / trình duyệt."""
    clean_explicit = (explicit_session_id or "").strip()
    if clean_explicit:
        raw = f"sid:{clean_explicit}"
    else:
        ip = (client_ip or "unknown").split(",")[0].strip()
        ua = (user_agent or "unknown").strip()[:200]
        raw = f"embed:{ip}|{ua}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:32]


def _purge_expired(conn: sqlite3.Connection, now: float, ttl_seconds: int) -> None:
    cutoff = now - max(1, int(ttl_seconds))
    conn.execute("DELETE FROM chat_sessions WHERE updated_at < ?", (cutoff,))


def get_history(
    session_key: str,
    *,
    db_path: str = DEFAULT_STORE_PATH,
    ttl_seconds: int = DEFAULT_TTL_SECONDS,
) -> List[Dict[str, Any]]:
    """Đọc danh sách lượt hỏi đáp còn hiệu lực của phiên."""
    now = time.time()
    try:
        with closing(_get_conn(db_path)) as conn:
            with conn:
                _purge_expired(conn, now, ttl_seconds)
                row = conn.execute(
                    "SELECT history_json, updated_at FROM chat_sessions WHERE session_key = ?",
                    (session_key,),
                ).fetchone()
                if not row:
                    return []
                history_json, updated_at = row
                if now - float(updated_at) > ttl_seconds:
                    conn.execute("DELETE FROM chat_sessions WHERE session_key = ?", (session_key,))
                    return []
                parsed = json.loads(history_json)
                return parsed if isinstance(parsed, list) else []
    except Exception:
        return []


def append_turn(
    session_key: str,
    question: str,
    result: Dict[str, Any],
    *,
    db_path: str = DEFAULT_STORE_PATH,
    ttl_seconds: int = DEFAULT_TTL_SECONDS,
    max_turns: int = MAX_TURNS_PER_SESSION,
) -> List[Dict[str, Any]]:
    """Lưu thêm 1 lượt hỏi đáp vào phiên và tự dọn các phiên hết hạn (an toàn đa worker)."""
    now = time.time()
    compact_turn = {
        "question": str(question or "").strip(),
        "result": result,
        "saved_at": int(now),
    }
    try:
        with closing(_get_conn(db_path)) as conn:
            conn.isolation_level = None
            conn.execute("BEGIN IMMEDIATE")
            try:
                _purge_expired(conn, now, ttl_seconds)
                row = conn.execute(
                    "SELECT history_json FROM chat_sessions WHERE session_key = ?",
                    (session_key,),
                ).fetchone()
                turns: List[Dict[str, Any]] = []
                if row:
                    try:
                        loaded = json.loads(row[0])
                        if isinstance(loaded, list):
                            turns = loaded
                    except Exception:
                        turns = []
                turns.append(compact_turn)
                if len(turns) > max_turns:
                    turns = turns[-max_turns:]
                payload = json.dumps(turns, ensure_ascii=False)
                conn.execute(
                    """
                    INSERT INTO chat_sessions (session_key, history_json, updated_at)
                    VALUES (?, ?, ?)
                    ON CONFLICT(session_key) DO UPDATE SET
                        history_json = excluded.history_json,
                        updated_at = excluded.updated_at
                    """,
                    (session_key, payload, now),
                )
                conn.execute("COMMIT")
                return turns
            except Exception:
                conn.execute("ROLLBACK")
                raise
    except Exception:
        return [compact_turn]


def clear_history(
    session_key: str,
    *,
    db_path: str = DEFAULT_STORE_PATH,
) -> None:
    """Xóa toàn bộ lịch sử hội thoại của phiên hiện tại."""
    try:
        with closing(_get_conn(db_path)) as conn:
            with conn:
                conn.execute("DELETE FROM chat_sessions WHERE session_key = ?", (session_key,))
    except Exception:
        pass
