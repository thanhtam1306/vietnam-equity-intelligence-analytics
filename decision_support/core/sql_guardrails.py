"""
==============================================================================
MODULE: SQL SECURITY GUARDRAILS (Read-Only Policy Enforcement)
File: decision_support/core/sql_guardrails.py
==============================================================================
Kiểm duyệt mọi truy vấn SQL trước khi thực thi trên DuckDB / PostgreSQL 18:
- Chỉ cho phép SELECT hoặc WITH (CTE).
- Chặn đa câu lệnh (Stacked Queries via ';').
- Chặn toàn bộ từ khóa DDL/DML và hàm hệ thống nguy hiểm.
- Tự động giới hạn LIMIT chống quá tải bộ nhớ.
"""

import re
from typing import Tuple


class SQLSecurityError(Exception):
    """Ngoại lệ khi truy vấn SQL vi phạm chính sách bảo mật chỉ đọc."""


FORBIDDEN_KEYWORDS = [
    r"\bDROP\b",
    r"\bDELETE\b",
    r"\bUPDATE\b",
    r"\bINSERT\b",
    r"\bALTER\b",
    r"\bTRUNCATE\b",
    r"\bCREATE\b",
    r"\bREPLACE\b",
    r"\bGRANT\b",
    r"\bREVOKE\b",
    r"\bEXEC\b",
    r"\bEXECUTE\b",
    r"\bCALL\b",
    r"\bVACUUM\b",
    r"\bREINDEX\b",
    r"\bCOPY\b",
    r"\bLOCK\b",
    r"\bINTO\b",
    r"\bATTACH\b",
    r"\bDETACH\b",
    r"\bPRAGMA\b",
    r"\bEXPORT\b",
    r"\bIMPORT\b",
    r"\bINSTALL\b",
    r"\bLOAD\b",
]

DANGEROUS_SYSTEM_PATTERNS = [
    r"\bpg_sleep\b",
    r"\bpg_terminate_backend\b",
    r"\bpg_cancel_backend\b",
    r"\bdblink\b",
    r"\bpg_read_file\b",
    r"\bpg_write_file\b",
    r"\bpg_ls_dir\b",
    r"\bpg_stat_file\b",
    r"\blo_import\b",
    r"\blo_export\b",
    r"\bcurrent_setting\b",
    r"\bset_config\b",
    r"\bread_csv\b",
    r"\bread_csv_auto\b",
    r"\bread_parquet\b",
    r"\bread_json\b",
    r"\bread_text\b",
    r"\bread_blob\b",
    r"\bglob\b",
    r"\bduckdb_secrets\b",
    r"\bduckdb_settings\b",
    r"\bduckdb_extensions\b",
    r"\bhttpfs\b",
]


def _split_statements_outside_strings(sql: str) -> list:
    """Tách câu lệnh theo dấu ';' nằm ngoài chuỗi literal đơn ('...')."""
    statements = []
    buf = []
    in_single = False
    i = 0
    n = len(sql)
    while i < n:
        ch = sql[i]
        if ch == "'":
            # Xử lý escaped quote '' bên trong chuỗi SQL
            if in_single and i + 1 < n and sql[i + 1] == "'":
                buf.append("''")
                i += 2
                continue
            in_single = not in_single
            buf.append(ch)
        elif ch == ";" and not in_single:
            stmt = "".join(buf).strip()
            if stmt:
                statements.append(stmt)
            buf = []
        else:
            buf.append(ch)
        i += 1
    tail = "".join(buf).strip()
    if tail:
        statements.append(tail)
    return statements


def strip_sql_comments(sql: str) -> str:
    """Loại bỏ chú thích (-- và /* ... */) để ngăn che giấu từ khóa cấm."""
    sql_clean = re.sub(r"/\*.*?\*/", " ", sql, flags=re.DOTALL)
    sql_clean = re.sub(r"--[^\n]*", " ", sql_clean)
    return sql_clean.strip()


def validate_and_sanitize_sql(sql: str, max_limit: int = 500) -> Tuple[bool, str, str]:
    """
    Kiểm định và chuẩn hóa câu lệnh SQL.

    Returns:
        (is_safe, error_message, sanitized_sql)
    """
    if not sql or not sql.strip():
        return False, "Câu lệnh SQL rỗng.", ""

    clean_sql = strip_sql_comments(sql).strip()
    if not clean_sql:
        return False, "Câu lệnh SQL không có nội dung thực thi.", ""

    # 1. Chặn đa câu lệnh (Stacked Queries, bỏ qua dấu ';' nằm trong string literal)
    statements = _split_statements_outside_strings(clean_sql)
    if len(statements) > 1:
        return False, "Không cho phép thực thi nhiều câu lệnh SQL cùng lúc.", ""

    target_sql = statements[0]

    # 2. Chỉ chấp nhận SELECT hoặc WITH
    tokens = target_sql.split()
    first_token = tokens[0].upper() if tokens else ""
    if first_token not in ("SELECT", "WITH"):
        return False, f"Chỉ cho phép truy vấn đọc (SELECT/WITH). Nhận được: '{first_token}'.", ""

    # 3. Chặn từ khóa DDL/DML
    for pattern in FORBIDDEN_KEYWORDS:
        match = re.search(pattern, target_sql, flags=re.IGNORECASE)
        if match:
            return False, f"Từ khóa bị cấm trong truy vấn chỉ đọc: '{match.group(0).upper()}'.", ""

    # 4. Chặn hàm hệ thống / I/O nguy hiểm
    for pattern in DANGEROUS_SYSTEM_PATTERNS:
        match = re.search(pattern, target_sql, flags=re.IGNORECASE)
        if match:
            return False, f"Hàm hệ thống bị hạn chế bảo mật: '{match.group(0)}'.", ""

    # 5. Kiểm soát LIMIT
    limit_match = re.search(r"\bLIMIT\s+(\d+)\b", target_sql, flags=re.IGNORECASE)
    if limit_match:
        existing_limit = int(limit_match.group(1))
        if existing_limit > max_limit:
            target_sql = re.sub(
                r"\bLIMIT\s+\d+\b",
                f"LIMIT {max_limit}",
                target_sql,
                flags=re.IGNORECASE,
            )
    else:
        target_sql = f"{target_sql}\nLIMIT {max_limit}"

    return True, "", target_sql
