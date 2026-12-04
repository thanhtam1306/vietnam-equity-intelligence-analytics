"""
Tầng lõi (Core): Bảo mật SQL, kết nối CSDL Dual-Engine và Danh mục siêu dữ liệu.
"""

from .sql_guardrails import SQLSecurityError, validate_and_sanitize_sql, strip_sql_comments
from .db import execute_query, test_connection, get_active_backend
from .catalog import (
    SCHEMA_KNOWLEDGE_BASE,
    ALLOWED_TABLES,
    load_metadata_snapshot,
    get_sector_aliases,
)

__all__ = [
    "SQLSecurityError",
    "validate_and_sanitize_sql",
    "strip_sql_comments",
    "execute_query",
    "test_connection",
    "get_active_backend",
    "SCHEMA_KNOWLEDGE_BASE",
    "ALLOWED_TABLES",
    "load_metadata_snapshot",
    "get_sector_aliases",
]
