"""
==============================================================================
MODULE: DATABASE CONNECTION & QUERY EXECUTION (Dual-Engine: DuckDB + PG18)
File: decision_support/core/db.py
==============================================================================
- Mặc định dùng DuckDB Read-Only (`warehouse/vietnam_equity.duckdb`) cho tốc độ
  phản hồi < 50ms và khả năng chạy độc lập trên mọi môi trường (kể cả Render).
- Hỗ trợ chuyển sang PostgreSQL 18 Connection Pool khi đặt `DB_BACKEND=postgres`
  và tự động fallback sang DuckDB nếu PostgreSQL không khả dụng.
"""

import os
import time
import logging
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import duckdb
import pandas as pd
from dotenv import load_dotenv

from .sql_guardrails import SQLSecurityError, validate_and_sanitize_sql

load_dotenv()

logger = logging.getLogger("VietnamEquityDSS.DB")
if not logger.handlers:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")

# Xác định thư mục gốc dự án an toàn (không phụ thuộc CWD)
PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DUCKDB_PATH = PROJECT_ROOT / "warehouse" / "vietnam_equity.duckdb"

DUCKDB_PATH = Path(os.getenv("DUCKDB_PATH", str(DEFAULT_DUCKDB_PATH)))
DB_BACKEND_PREF = os.getenv("DB_BACKEND", "duckdb").strip().lower()

PG_HOST = os.getenv("PGHOST", "localhost")
PG_PORT = os.getenv("PGPORT", "5432")
PG_USER = os.getenv("PGUSER", "postgres")
PG_PASS = os.getenv("PGPASSWORD", "123456")
PG_NAME = os.getenv("PGDATABASE", "vietnam_equity")

_pg_pool = None
_last_backend = "duckdb"
_query_cache: Dict[Tuple[str, Optional[Tuple[Any, ...]], int], Tuple[float, pd.DataFrame]] = {}
CACHE_TTL_SECONDS = float(os.getenv("QUERY_CACHE_TTL", "300"))
MAX_CACHE_ENTRIES = int(os.getenv("QUERY_CACHE_MAX_ENTRIES", "128"))


def clear_query_cache() -> None:
    """Xóa bộ nhớ đệm truy vấn (dùng khi refresh dữ liệu hoặc chạy test)."""
    _query_cache.clear()


def _evict_cache_if_needed(now: float, ttl_seconds: float) -> None:
    if len(_query_cache) < MAX_CACHE_ENTRIES:
        return
    expired = [k for k, (ts, _) in _query_cache.items() if (now - ts) >= ttl_seconds]
    for k in expired:
        _query_cache.pop(k, None)
    while len(_query_cache) >= MAX_CACHE_ENTRIES:
        oldest_key = min(_query_cache.items(), key=lambda item: item[1][0])[0]
        _query_cache.pop(oldest_key, None)


def execute_cached_query(
    sql: str,
    params: Optional[Tuple[Any, ...]] = None,
    use_guardrails: bool = True,
    max_limit: int = 500,
    ttl_seconds: float = CACHE_TTL_SECONDS,
) -> pd.DataFrame:
    """Thực thi truy vấn chỉ đọc có TTL cache giới hạn dung lượng cho các truy vấn lặp lại."""
    cache_key = (sql.strip(), params, max_limit)
    now = time.monotonic()
    cached = _query_cache.get(cache_key)
    if cached is not None:
        ts, df_cached = cached
        if (now - ts) < ttl_seconds:
            return df_cached.copy()
    df = execute_query(sql, params=params, use_guardrails=use_guardrails, max_limit=max_limit)
    _evict_cache_if_needed(now, ttl_seconds)
    _query_cache[cache_key] = (now, df.copy())
    return df


def _get_pg_pool():
    """Khởi tạo hoặc trả về PostgreSQL 18 ThreadedConnectionPool nếu có psycopg2."""
    global _pg_pool
    if _pg_pool is not None and not getattr(_pg_pool, "closed", True):
        return _pg_pool
    try:
        from psycopg2 import pool as pg_pool

        _pg_pool = pg_pool.ThreadedConnectionPool(
            minconn=1,
            maxconn=8,
            host=PG_HOST,
            port=PG_PORT,
            user=PG_USER,
            password=PG_PASS,
            dbname=PG_NAME,
            connect_timeout=3,
        )
        logger.info("Đã kết nối PostgreSQL 18 Pool (%s:%s/%s)", PG_HOST, PG_PORT, PG_NAME)
    except Exception as exc:
        logger.warning("Không thể kết nối PostgreSQL 18 (%s). Chuyển sang DuckDB Read-Only.", exc)
        _pg_pool = None
    return _pg_pool


def get_db_connection() -> Tuple[str, Any]:
    """Lấy kết nối CSDL Read-Only theo cấu hình DB_BACKEND."""
    global _last_backend

    if DB_BACKEND_PREF == "postgres" and os.getenv("RENDER") is None:
        pg_pool = _get_pg_pool()
        if pg_pool is not None:
            try:
                conn = pg_pool.getconn()
                conn.set_session(readonly=True, autocommit=True)
                _last_backend = "postgres"
                return "postgres", conn
            except Exception as exc:
                logger.warning("Lỗi lấy kết nối từ PG Pool (%s). Fallback sang DuckDB.", exc)

    if not DUCKDB_PATH.exists():
        raise FileNotFoundError(f"Không tìm thấy tệp DuckDB tại: {DUCKDB_PATH}")

    dconn = duckdb.connect(str(DUCKDB_PATH), read_only=True)
    # Khóa hoàn toàn quyền đọc file cục bộ / URL ngoài qua DuckDB replacement scan
    dconn.execute("SET enable_external_access = false;")
    _last_backend = "duckdb"
    return "duckdb", dconn


def release_db_connection(backend: str, conn: Any) -> None:
    """Giải phóng kết nối an toàn."""
    if conn is None:
        return
    if backend == "postgres" and _pg_pool is not None and not getattr(_pg_pool, "closed", True):
        try:
            _pg_pool.putconn(conn)
        except Exception:
            pass
    elif backend == "duckdb":
        try:
            conn.close()
        except Exception:
            pass


def get_active_backend() -> str:
    """Trả về tên engine CSDL đang hoạt động gần nhất."""
    return _last_backend


def execute_query(
    sql: str,
    params: Optional[Tuple[Any, ...]] = None,
    use_guardrails: bool = True,
    max_limit: int = 500,
) -> pd.DataFrame:
    """
    Thực thi truy vấn SQL chỉ đọc có kiểm định SQL Guardrails.
    """
    sanitized_sql = sql
    if use_guardrails:
        is_safe, err_msg, sanitized_sql = validate_and_sanitize_sql(sql, max_limit=max_limit)
        if not is_safe:
            raise SQLSecurityError(err_msg)

    backend, conn = get_db_connection()
    start = time.perf_counter()
    try:
        if backend == "duckdb":
            if params:
                df = conn.execute(sanitized_sql, list(params)).fetchdf()
            else:
                df = conn.execute(sanitized_sql).fetchdf()
        else:
            # Chuyển placeholder ? sang %s nếu cần cho PostgreSQL
            pg_sql = sanitized_sql.replace("?", "%s") if params else sanitized_sql
            with conn.cursor() as cur:
                cur.execute(pg_sql, params)
                cols = [desc[0] for desc in cur.description] if cur.description else []
                rows = cur.fetchall() if cols else []
            df = pd.DataFrame(rows, columns=cols)

        elapsed_ms = (time.perf_counter() - start) * 1000.0
        logger.debug("[%s] Thực thi SQL thành công (%d dòng, %.1f ms)", backend, len(df), elapsed_ms)
        return df
    finally:
        release_db_connection(backend, conn)


def test_connection() -> Dict[str, Any]:
    """Kiểm tra trạng thái kho dữ liệu và khoảng thời gian live."""
    try:
        df = execute_query(
            """
            SELECT
                COUNT(DISTINCT trading_date) AS trading_days,
                COUNT(DISTINCT ticker) AS tickers,
                MIN(trading_date) AS min_date,
                MAX(trading_date) AS max_date
            FROM fact_daily_trading
            """,
            use_guardrails=True,
            max_limit=5,
        )
        row = df.iloc[0]
        return {
            "status": "ok",
            "backend": get_active_backend(),
            "trading_days": int(row["trading_days"]),
            "tickers": int(row["tickers"]),
            "min_date": str(row["min_date"])[:10],
            "max_date": str(row["max_date"])[:10],
        }
    except Exception as exc:
        return {"status": "error", "backend": get_active_backend(), "error": str(exc)}
