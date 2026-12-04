"""
Regression Test Suite — Wave 1 (P0 Security & Data Integrity Hardening).
Khóa chặt toàn bộ 5 lỗi P0 phát hiện trong kiểm định độc lập Task 26:
- P0-1: SQL Guardrails (file scan, ALLOWED_TABLES, CTE LIMIT, string literals) & DuckDB enable_external_access=false.
- P0-2: Đồng bộ 100% median_pe, median_roe và value_count giữa KPI Card 3 và VALUATION_MATRIX trên mọi quý.
- P0-3: Câu tóm tắt TOP_TURNOVER phân tách chính xác tỷ trọng Top 5 vs Top 10.
- P0-4: TICKER_PROFILE không trả về 0 dòng khi đang bật bộ lọc sector / market_cap_tier xung đột.
- P0-5: /api/simulate & simulate_portfolio chặn NaN / Infinity và trả 400 Bad Request hợp lệ.
"""

import pytest

from decision_support.app import app
from decision_support.core.db import execute_query
from decision_support.core.sql_guardrails import SQLSecurityError, validate_and_sanitize_sql
from decision_support.engine.equity_engine import get_equity_engine
from decision_support.engine.portfolio_simulator import simulate_portfolio


# --- P0-1: SQL GUARDRAILS & DUCKDB EXTERNAL ACCESS LOCKDOWN ---

@pytest.mark.parametrize(
    "attack_sql",
    [
        "SELECT * FROM 'data/raw/dim_company.csv'",
        "SELECT * FROM read_ndjson('secret.ndjson')",
        "SELECT * FROM read_json_auto('secret.json')",
        "SELECT * FROM parquet_scan('data/processed/dim_company.parquet')",
        "SELECT * FROM duckdb_tables()",
        "SELECT * FROM duckdb_databases()",
        "SELECT getenv('PATH')",
        "SELECT * FROM unauthorized_table",
        "WITH a AS (SELECT * FROM dim_company) SELECT * FROM secret_table",
        "SET enable_external_access = true",
    ],
)
def test_p0_1_guardrails_blocks_file_scans_and_unlisted_tables(attack_sql):
    ok, err, _ = validate_and_sanitize_sql(attack_sql)
    assert ok is False
    assert err != ""


def test_p0_1_duckdb_engine_blocks_external_file_even_without_guardrails():
    """Ngay cả khi tắt guardrails (defense-in-depth), DuckDB vẫn phải chặn đọc file ngoài."""
    with pytest.raises(Exception):
        execute_query("SELECT * FROM 'data/raw/dim_company.csv' LIMIT 1", use_guardrails=False)


def test_p0_1_limit_clamping_respects_cte_inner_limit_and_clamps_outer_limit():
    # Inner LIMIT 5, outer LIMIT 9999 -> phải giữ inner LIMIT 5 và kẹp outer thành LIMIT 500
    ok, err, clean = validate_and_sanitize_sql(
        "WITH a AS (SELECT ticker FROM dim_company LIMIT 5) SELECT * FROM a LIMIT 9999",
        max_limit=500,
    )
    assert ok is True, err
    assert "LIMIT 5)" in clean
    assert clean.rstrip().endswith("LIMIT 500")

    # Inner LIMIT 5, outer không có LIMIT -> phải tự gắn LIMIT 500 ở cuối
    ok2, err2, clean2 = validate_and_sanitize_sql(
        "WITH a AS (SELECT ticker FROM dim_company LIMIT 5) SELECT * FROM a",
        max_limit=500,
    )
    assert ok2 is True, err2
    assert "LIMIT 5)" in clean2
    assert clean2.rstrip().endswith("LIMIT 500")

    # Outer LIMIT 1000 + inner LIMIT 5 -> chỉ kẹp outer, không biến inner LIMIT 5 thành 500
    ok3, err3, clean3 = validate_and_sanitize_sql(
        "WITH a AS (SELECT ticker FROM dim_company LIMIT 5) SELECT * FROM a LIMIT 1000",
        max_limit=200,
    )
    assert ok3 is True, err3
    assert "LIMIT 5)" in clean3
    assert clean3.rstrip().endswith("LIMIT 200")


def test_p0_1_string_literals_preserve_comments_and_avoid_keyword_false_positives():
    ok1, err1, clean1 = validate_and_sanitize_sql(
        "SELECT policy_title FROM dim_legal_policy WHERE LOWER(core_regulation_summary) LIKE '%export%'"
    )
    assert ok1 is True, err1
    assert "'%export%'" in clean1

    ok2, err2, clean2 = validate_and_sanitize_sql(
        "SELECT '--not a comment' AS txt FROM dim_company LIMIT 1"
    )
    assert ok2 is True, err2
    assert "'--not a comment'" in clean2

    # Thực thi trực tiếp trên DuckDB phải thành công
    df = execute_query("SELECT '--not a comment' AS txt FROM dim_company LIMIT 1")
    assert df.iloc[0]["txt"] == "--not a comment"


# --- P0-2: KPI CARD 3 VS VALUATION_MATRIX 100% RECONCILIATION ---

@pytest.mark.parametrize("quarter", [None, "2025-Q4", "2026-Q1", "2026-Q2", "2026-Q3", "2026-Q4"])
def test_p0_2_kpi_and_valuation_matrix_medians_match_across_all_quarters(quarter):
    engine = get_equity_engine()
    flt = {"quarter": quarter} if quarter else None
    kpis = engine.get_scoped_kpis(flt)
    res = engine.query("Ma trận định giá P/E và ROE?", filters=flt)

    assert res["status"] == "ok"
    # Không rò rỉ cột nội bộ _med_pe / _med_roe ra bảng hiển thị
    assert "_med_pe" not in res["columns"]
    assert "_med_roe" not in res["columns"]

    # Đường trung vị trên Scatter Chart phải khớp 100% KPI Card 3
    assert res["chart"]["median_x"] == pytest.approx(kpis["median_pe"], abs=0.01)
    assert res["chart"]["median_y"] == pytest.approx(kpis["median_roe"], abs=0.01)

    # Số mã Value Champions trong bảng phải khớp 100% KPI Card 3
    val_cnt = sum(1 for r in res["records"] if r["phan_nhom"] == "P/E thấp, ROE cao")
    assert val_cnt == kpis["value_count"]


# --- P0-3: TOP_TURNOVER SUMMARY SEPARATES TOP 5 VS TOP 10 SHARE ---

def test_p0_3_top_turnover_summary_accurately_separates_top5_and_top10_share():
    engine = get_equity_engine()
    res = engine.query("Top 10 mã dẫn đầu thanh khoản VN30?")
    assert res["status"] == "ok"
    assert res["total_rows"] == 10

    top5_sum = sum(r["ty_trong_pct"] for r in res["records"][:5])
    top10_sum = sum(r["ty_trong_pct"] for r in res["records"])
    bullet0 = res["summary_note"]["bullets"][0]["text"]

    # Phải ghi rõ cả tỷ trọng Top 5 (~36,28%) lẫn toàn bộ Top 10 (~58,50%)
    top5_str = f"{top5_sum:.2f}".replace(".", ",")
    top10_str = f"{top10_sum:.2f}".replace(".", ",")
    assert top5_str in bullet0
    assert top10_str in bullet0
    assert "Top 5" in bullet0
    assert "Top 10" in bullet0


# --- P0-4: TICKER_PROFILE IGNORES CONFLICTING SECTOR / MARKET_CAP_TIER FILTERS ---

def test_p0_4_ticker_profile_succeeds_even_with_conflicting_sector_or_tier_filter():
    engine = get_equity_engine()

    res_hpg = engine.query("Phân tích chi tiết mã HPG?", filters={"sector": "Ngân hàng"})
    assert res_hpg["status"] == "ok"
    assert res_hpg["intent_code"] == "TICKER_PROFILE"
    assert res_hpg["total_rows"] >= 10

    res_vcb = engine.query("Phân tích chi tiết mã VCB?", filters={"market_cap_tier": "Mid Cap"})
    assert res_vcb["status"] == "ok"
    assert res_vcb["intent_code"] == "TICKER_PROFILE"
    assert res_vcb["total_rows"] >= 10


# --- P0-5: PORTFOLIO SIMULATOR BLOCKS NAN / INFINITY ---

@pytest.mark.parametrize(
    "bad_payload",
    [
        {"w_core_bank": "nan", "w_value_nonbank": 25, "w_growth_retail": 10, "w_cash": 20, "total_capital_bn": 100},
        {"w_core_bank": 45, "w_value_nonbank": 25, "w_growth_retail": 10, "w_cash": 20, "total_capital_bn": "inf"},
        {"w_core_bank": "-inf", "w_value_nonbank": 25, "w_growth_retail": 10, "w_cash": 20, "total_capital_bn": 100},
        {"w_core_bank": "abc", "w_value_nonbank": 25, "w_growth_retail": 10, "w_cash": 20, "total_capital_bn": 100},
    ],
)
def test_p0_5_api_simulate_rejects_nan_infinity_and_non_numeric(bad_payload):
    client = app.test_client()
    resp = client.post("/api/simulate", json=bad_payload)
    assert resp.status_code == 400
    data = resp.get_json()
    assert data["status"] == "error"
    assert "error_message" in data


def test_p0_5_simulate_portfolio_raises_value_error_on_non_finite():
    with pytest.raises(ValueError):
        simulate_portfolio(float("nan"), 25, 10, 20, 100)
    with pytest.raises(ValueError):
        simulate_portfolio(45, 25, 10, 20, float("inf"))
