"""
Kiểm thử tầng Core: SQL Guardrails, Dual-DB Connection & Data Catalog.
"""

import pytest

from decision_support.core.sql_guardrails import SQLSecurityError, validate_and_sanitize_sql
from decision_support.core.db import execute_query, test_connection as check_db_connection
from decision_support.core.catalog import load_metadata_snapshot, sanitize_filters_against_catalog


def test_guardrails_accepts_select_and_cte():
    ok, err, clean = validate_and_sanitize_sql("SELECT ticker FROM dim_company")
    assert ok is True
    assert err == ""
    assert "LIMIT 500" in clean

    ok2, _, clean2 = validate_and_sanitize_sql(
        "WITH t AS (SELECT ticker FROM dim_company) SELECT * FROM t LIMIT 10"
    )
    assert ok2 is True
    assert "LIMIT 10" in clean2


@pytest.mark.parametrize(
    "bad_sql",
    [
        "DROP TABLE fact_daily_trading",
        "DELETE FROM dim_company WHERE ticker = 'VCB'",
        "UPDATE dim_company SET exchange = 'HNX'",
        "INSERT INTO dim_sector VALUES ('S99','X','X','X','X')",
        "SELECT * FROM dim_company; DROP TABLE dim_sector",
        "SELECT pg_sleep(5)",
        "SELECT * FROM read_csv('secret.csv')",
        "SELECT * FROM read_csv_auto('secret.csv')",
        "SELECT * FROM glob('/etc/*')",
        "SELECT * FROM duckdb_secrets()",
        "SELECT pg_ls_dir('.')",
        "   -- chỉ là comment",
    ],
)
def test_guardrails_blocks_dangerous_sql(bad_sql):
    ok, err, _ = validate_and_sanitize_sql(bad_sql)
    assert ok is False
    assert err != ""


def test_guardrails_allows_semicolon_inside_string_literal():
    ok, err, clean = validate_and_sanitize_sql(
        "SELECT policy_title FROM dim_legal_policy WHERE core_regulation_summary LIKE '%a;b%'"
    )
    assert ok is True
    assert err == ""
    assert "a;b" in clean


def test_catalog_filter_whitelist_sanitizes_invalid_inputs():
    clean = sanitize_filters_against_catalog(
        {
            "quarter": "2026-Q3; DROP TABLE dim_date",
            "sector": "Ngân hàng",
            "market_cap_tier": "Fake Tier",
            "ticker": "vcb",
        }
    )
    assert clean["quarter"] is None
    assert clean["sector"] == "Ngân hàng"
    assert clean["market_cap_tier"] is None
    assert clean["ticker"] == "VCB"


def test_guardrails_clamps_excessive_limit():
    ok, _, clean = validate_and_sanitize_sql("SELECT * FROM fact_daily_trading LIMIT 99999", max_limit=200)
    assert ok is True
    assert "LIMIT 200" in clean


def test_execute_query_raises_on_unsafe_sql():
    with pytest.raises(SQLSecurityError):
        execute_query("DELETE FROM dim_company")


def test_db_health_and_live_reconciliation():
    health = check_db_connection()
    assert health["status"] == "ok"
    assert health["trading_days"] == 246
    assert health["tickers"] == 30
    assert health["min_date"] == "2025-11-20"
    assert health["max_date"] == "2026-11-19"

    # Đối soát 100% số liệu live khớp Power BI v2.1 & Phase 5
    df = execute_query(
        "SELECT ROUND(SUM(turnover_vnd) / 1e12, 2) AS total_t FROM fact_daily_trading"
    )
    assert float(df.iloc[0]["total_t"]) == pytest.approx(2449.45, abs=0.05)

    df_f = execute_query(
        "SELECT ROUND(SUM(foreign_net_value_vnd) / 1e9, 2) AS net_b FROM fact_foreign_trading"
    )
    assert float(df_f.iloc[0]["net_b"]) == pytest.approx(-76646.80, abs=0.5)


def test_metadata_snapshot():
    meta = load_metadata_snapshot()
    assert len(meta["tickers"]) == 30
    assert len(meta["sectors"]) == 9
    assert len(meta["quarters"]) == 5
    assert len(meta["policies"]) == 10
