"""
==============================================================================
MODULE: SQL SECURITY GUARDRAILS (Read-Only Policy Enforcement)
File: decision_support/core/sql_guardrails.py
==============================================================================
Kiểm duyệt mọi truy vấn SQL trước khi thực thi trên DuckDB / PostgreSQL 18:
- Chỉ cho phép SELECT hoặc WITH (CTE).
- Chặn đa câu lệnh (Stacked Queries via ';') ngoài chuỗi literal.
- Tách chuỗi literal an toàn trước khi quét comment / từ khóa cấm (tránh false positive
  hoặc làm hỏng chuỗi chứa '--' / 'export' / 'create').
- Chặn toàn bộ từ khóa DDL/DML, hàm hệ thống, file scan và kiểm duyệt whitelist bảng
  (ALLOWED_TABLES) theo Kimball Star Schema.
- Chỉ kiểm soát LIMIT ở truy vấn ngoài cùng (depth = 0), không đè LIMIT trong CTE/subquery.
"""

import re
from typing import Optional, Set, Tuple

ALLOWED_TABLES: Set[str] = {
    "dim_sector",
    "dim_company",
    "dim_date",
    "dim_legal_policy",
    "fact_daily_trading",
    "fact_foreign_trading",
    "fact_financial_ratios",
}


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
    r"\bSET\b",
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
    r"\bcurrent_query\b",
    r"\bread_csv\b",
    r"\bread_csv_auto\b",
    r"\bread_parquet\b",
    r"\bread_json\b",
    r"\bread_json_auto\b",
    r"\bread_ndjson\b",
    r"\bread_ndjson_auto\b",
    r"\bread_xlsx\b",
    r"\bread_text\b",
    r"\bread_blob\b",
    r"\bparquet_scan\b",
    r"\bparquet_metadata\b",
    r"\bparquet_schema\b",
    r"\bcsv_scan\b",
    r"\bsqlite_scan\b",
    r"\bglob\b",
    r"\bduckdb_secrets\b",
    r"\bduckdb_settings\b",
    r"\bduckdb_extensions\b",
    r"\bduckdb_tables\b",
    r"\bduckdb_databases\b",
    r"\bduckdb_views\b",
    r"\bduckdb_functions\b",
    r"\bduckdb_variables\b",
    r"\bhttpfs\b",
    r"\bgetenv\b",
]


def strip_sql_comments(sql: str) -> str:
    """
    Loại bỏ chú thích (-- và /* ... */) CHỈ KHI nằm ngoài chuỗi literal ('...').
    Bảo toàn tuyệt đối nội dung bên trong chuỗi literal (VD: '--not a comment').
    """
    out = []
    i = 0
    n = len(sql)
    in_single = False
    while i < n:
        ch = sql[i]
        if in_single:
            out.append(ch)
            if ch == "'":
                if i + 1 < n and sql[i + 1] == "'":
                    out.append("'")
                    i += 2
                    continue
                in_single = False
            i += 1
        else:
            if ch == "'":
                in_single = True
                out.append(ch)
                i += 1
            elif ch == "-" and i + 1 < n and sql[i + 1] == "-":
                # Bỏ đến hết dòng
                i += 2
                while i < n and sql[i] != "\n":
                    i += 1
                out.append(" ")
            elif ch == "/" and i + 1 < n and sql[i + 1] == "*":
                # Bỏ đến '*/'
                i += 2
                while i + 1 < n and not (sql[i] == "*" and sql[i + 1] == "/"):
                    i += 1
                i += 2 if i + 1 < n else 1
                out.append(" ")
            else:
                out.append(ch)
                i += 1
    return "".join(out).strip()


def _mask_string_literals(sql: str) -> str:
    """Thay nội dung chuỗi đơn ('...') bằng '' để quét từ khóa/bảng không bị false positive."""
    out = []
    i = 0
    n = len(sql)
    in_single = False
    while i < n:
        ch = sql[i]
        if in_single:
            if ch == "'":
                if i + 1 < n and sql[i + 1] == "'":
                    i += 2
                    continue
                in_single = False
                out.append("'")
            i += 1
        else:
            if ch == "'":
                in_single = True
                out.append("'")
                i += 1
            else:
                out.append(ch)
                i += 1
    return "".join(out)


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


def _extract_cte_names(masked_sql: str) -> Set[str]:
    """Lấy danh sách tên CTE được khai báo trong mệnh đề WITH ... AS (...)."""
    cte_names: Set[str] = set()
    for match in re.finditer(r"(?:\bWITH(?:\s+RECURSIVE)?|,)\s*([A-Za-z_][A-Za-z0-9_]*)\s+AS\s*\(", masked_sql, flags=re.IGNORECASE):
        cte_names.add(match.group(1).lower())
    return cte_names


def _validate_referenced_tables(masked_sql: str, allowed_tables: Set[str]) -> Optional[str]:
    """
    Kiểm duyệt toàn bộ nguồn dữ liệu sau FROM / JOIN:
    - Chặn file path literal (VD: FROM 'data/raw/dim_company.csv').
    - Chỉ cho phép bảng thuộc ALLOWED_TABLES hoặc CTE khai báo trong cùng truy vấn.
    """
    # Chặn trực tiếp dạng FROM '...' hoặc JOIN '...' (DuckDB replacement scan)
    if re.search(r"\b(?:FROM|JOIN)\s*'", masked_sql, flags=re.IGNORECASE):
        return "Không cho phép truy vấn trực tiếp từ đường dẫn tệp (file scan)."

    cte_names = _extract_cte_names(masked_sql)
    allowed_lower = {t.lower() for t in allowed_tables}

    # Tìm mọi định danh ngay sau FROM hoặc JOIN (bỏ qua subquery '(' và EXTRACT(... FROM col))
    for match in re.finditer(r"\b(FROM|JOIN)\s+([A-Za-z_\"][A-Za-z0-9_.\"]*|\()", masked_sql, flags=re.IGNORECASE):
        token = match.group(2)
        if token == "(":
            continue
        # Bỏ qua cú pháp EXTRACT(YEAR FROM trading_date) / TRIM(... FROM ...) / SUBSTRING(... FROM ...)
        prefix = masked_sql[: match.start()].rstrip()
        if match.group(1).upper() == "FROM" and re.search(
            r"\b(?:EXTRACT|TRIM|SUBSTRING|POSITION)\s*\([^()]*$", prefix, flags=re.IGNORECASE
        ):
            continue

        # Chuẩn hóa tên bảng (bỏ schema prefix như public.dim_company và dấu nháy kép)
        clean_name = token.split(".")[-1].strip('"').lower()
        if clean_name in cte_names or clean_name in allowed_lower:
            continue
        return f"Bảng hoặc nguồn dữ liệu không nằm trong danh mục cho phép: '{clean_name}'."
    return None


def _clamp_outer_limit(sql: str, max_limit: int) -> str:
    """
    Chỉ kiểm tra & giới hạn mệnh đề LIMIT ở truy vấn ngoài cùng (depth = 0),
    tuyệt đối không đè LIMIT bên trong CTE hoặc subquery.
    """
    depth = 0
    in_single = False
    n = len(sql)
    top_level_chunks = []  # (start_idx, end_idx) của các đoạn ở depth == 0
    seg_start = 0
    i = 0
    while i < n:
        ch = sql[i]
        if in_single:
            if ch == "'":
                if i + 1 < n and sql[i + 1] == "'":
                    i += 2
                    continue
                in_single = False
        else:
            if ch == "'":
                in_single = True
            elif ch == "(":
                if depth == 0 and seg_start < i:
                    top_level_chunks.append((seg_start, i))
                depth += 1
            elif ch == ")":
                depth = max(0, depth - 1)
                if depth == 0:
                    seg_start = i + 1
        i += 1
    if depth == 0 and seg_start < n:
        top_level_chunks.append((seg_start, n))

    # Kiểm tra đoạn top-level cuối cùng xem có LIMIT <num> ở cuối câu không
    if top_level_chunks:
        s_idx, e_idx = top_level_chunks[-1]
        tail_segment = sql[s_idx:e_idx]
        m = re.search(r"\bLIMIT\s+(\d+)(\s+OFFSET\s+\d+)?\s*$", tail_segment, flags=re.IGNORECASE)
        if m:
            existing_limit = int(m.group(1))
            if existing_limit > max_limit:
                offset_part = m.group(2) or ""
                replaced_tail = (
                    tail_segment[: m.start()]
                    + f"LIMIT {max_limit}{offset_part}"
                    + tail_segment[m.end() :]
                )
                return sql[:s_idx] + replaced_tail + sql[e_idx:]
            return sql

    return f"{sql}\nLIMIT {max_limit}"


def validate_and_sanitize_sql(
    sql: str,
    max_limit: int = 500,
    allowed_tables: Optional[Set[str]] = None,
) -> Tuple[bool, str, str]:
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
    masked_sql = _mask_string_literals(target_sql)

    # 2. Chỉ chấp nhận SELECT hoặc WITH
    tokens = masked_sql.split()
    first_token = tokens[0].upper() if tokens else ""
    if first_token not in ("SELECT", "WITH"):
        return False, f"Chỉ cho phép truy vấn đọc (SELECT/WITH). Nhận được: '{first_token}'.", ""

    # 3. Chặn từ khóa DDL/DML (chỉ quét ngoài chuỗi literal)
    for pattern in FORBIDDEN_KEYWORDS:
        match = re.search(pattern, masked_sql, flags=re.IGNORECASE)
        if match:
            return False, f"Từ khóa bị cấm trong truy vấn chỉ đọc: '{match.group(0).upper()}'.", ""

    # 4. Chặn hàm hệ thống / I/O nguy hiểm (chỉ quét ngoài chuỗi literal)
    for pattern in DANGEROUS_SYSTEM_PATTERNS:
        match = re.search(pattern, masked_sql, flags=re.IGNORECASE)
        if match:
            return False, f"Hàm hệ thống bị hạn chế bảo mật: '{match.group(0)}'.", ""

    # 5. Kiểm duyệt whitelist bảng (ALLOWED_TABLES + CTEs) & chặn file scan
    table_err = _validate_referenced_tables(masked_sql, allowed_tables or ALLOWED_TABLES)
    if table_err:
        return False, table_err, ""

    # 6. Kiểm soát LIMIT chỉ ở truy vấn ngoài cùng (depth = 0)
    target_sql = _clamp_outer_limit(target_sql, max_limit=max_limit)

    return True, "", target_sql
