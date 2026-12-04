"""
Golden Benchmark Test Suite (Gate 6):
Kiểm chứng 15 câu hỏi nghiệp vụ cốt lõi, đối soát KPI live khớp 100% DuckDB,
kiểm thử Bộ Mô phỏng tỷ trọng danh mục và độ trễ < 1500ms.
"""

import pandas as pd
import pytest

from decision_support.engine.equity_engine import get_equity_engine
from decision_support.engine.intent_router import QueryIntent
from decision_support.engine.portfolio_simulator import simulate_portfolio
from decision_support.engine.semantic_analyst import SemanticEquityAnalyst
from decision_support.engine.storytelling_formatter import build_chart_config

GOLDEN_QUESTIONS = [
    ("Top 10 mã dẫn đầu thanh khoản VN30?", "TOP_TURNOVER"),
    ("Top 5 mã khối ngoại bán ròng mạnh nhất và tác động của Thông tư 68/2024?", "FOREIGN_NET_RANKING"),
    ("Xu hướng mua bán ròng khối ngoại theo tháng?", "FOREIGN_MONTHLY_TREND"),
    ("Độ trễ T+1 và T+2 khi khối ngoại bán ròng mạnh?", "FOREIGN_LAG_IMPACT"),
    ("Thanh khoản và dòng tiền theo nhóm ngành ICB?", "SECTOR_FLOW"),
    ("Luân chuyển dòng tiền nhóm ngành qua các quý?", "SECTOR_ROTATION"),
    ("Ma trận định giá P/E và ROE hiện tại gồm những mã nào rẻ?", "VALUATION_MATRIX"),
    ("Vị thế giá đóng cửa so với đường SMA20 phiên chốt mới nhất?", "TECHNICAL_SMA20"),
    ("Hiệu ứng giao dịch theo ngày trong tuần?", "WEEKDAY_EFFECT"),
    ("Top 5 mã có vận tốc vòng quay cổ phiếu cao nhất?", "TURNOVER_VELOCITY"),
    ("Phân tích chi tiết giao dịch mã FPT?", "TICKER_PROFILE"),
    ("Nội dung chính của Thông tư 68/2024/TT-BTC?", "LEGAL_POLICY"),
    ("Quy định về room ngoại theo Nghị định 155/2020?", "LEGAL_POLICY"),
    ("Top 5 thanh khoản ngành Ngân hàng quý 2026-Q3?", "TOP_TURNOVER"),
    ("Khối ngoại mua bán ròng nhóm Bất động sản?", "FOREIGN_NET_RANKING"),
    ("So sánh VCB, BID và TCB?", "TICKER_COMPARISON"),
    ("So sánh FPT và MWG về định giá và thanh khoản?", "TICKER_COMPARISON"),
]


def test_scoped_kpis_match_live_warehouse():
    engine = get_equity_engine()
    kpis = engine.get_scoped_kpis()
    assert kpis["trading_days"] == 246
    assert kpis["ticker_count"] == 30
    assert kpis["total_turnover_t"] == pytest.approx(2449.45, abs=0.05)
    assert kpis["foreign_net_b"] == pytest.approx(-76646.80, abs=0.5)
    assert kpis["foreign_share_pct"] == pytest.approx(16.47, abs=0.05)
    assert kpis["median_pe"] == pytest.approx(11.67, abs=0.1)
    assert kpis["median_roe"] == pytest.approx(17.67, abs=0.1)
    assert kpis["above_sma20"] == 6
    assert kpis["total_sma_tickers"] == 30


def test_scoped_kpis_with_sector_filter():
    engine = get_equity_engine()
    kpis = engine.get_scoped_kpis({"sector": "Ngân hàng"})
    assert kpis["ticker_count"] >= 5
    assert kpis["total_turnover_t"] > 0
    assert kpis["total_turnover_t"] < 2449.45


@pytest.mark.parametrize("question,expected_intent", GOLDEN_QUESTIONS)
def test_golden_benchmark_queries(question, expected_intent):
    engine = get_equity_engine()
    res = engine.query(question)
    assert res["status"] == "ok", f"Failed on: {question} -> {res.get('error_message')}"
    assert res["intent_code"] == expected_intent
    assert res["total_rows"] > 0
    assert res["latency_ms"] < 1500.0
    assert "SELECT" in res["sql_query"].upper() or "WITH" in res["sql_query"].upper()
    assert len(res["summary_note"]["bullets"]) >= 2


def test_portfolio_simulator_default_and_normalization():
    res = simulate_portfolio(45, 25, 10, 20, total_capital_bn=100)
    assert res["equity_weight_pct"] == pytest.approx(80.0, abs=0.1)
    assert res["cash_weight_pct"] == pytest.approx(20.0, abs=0.1)
    assert res["portfolio_pe"] > 0
    assert res["portfolio_roe"] > 0
    assert len(res["groups"]) == 4
    assert len(res["scenarios"]) == 3

    # Kiểm tra tự chuẩn hóa khi tổng khác 100
    res2 = simulate_portfolio(50, 50, 50, 50, total_capital_bn=200)
    assert sum(g["weight_pct"] for g in res2["groups"]) == pytest.approx(100.0, abs=0.2)

    # Kiểm tra Backtest thực chứng: có chuỗi NAV và 2 danh mục khác nhóm phải cho rủi ro/lợi suất khác nhau
    assert res["backtest"]["trading_days"] == 246
    assert len(res["nav_series"]["dates"]) > 20
    sim_bank = simulate_portfolio(80, 0, 0, 20, total_capital_bn=100)
    sim_growth = simulate_portfolio(0, 0, 80, 20, total_capital_bn=100)
    assert sim_bank["backtest"]["portfolio_return_pct"] != sim_growth["backtest"]["portfolio_return_pct"]
    assert sim_bank["backtest"]["annualized_vol_pct"] != sim_growth["backtest"]["annualized_vol_pct"]
    assert sim_bank["scenarios"][0]["est_return_pct"] != sim_growth["scenarios"][0]["est_return_pct"]


def test_quarter_filter_syncs_valuation_kpi_and_matrix():
    engine = get_equity_engine()
    res_q4_2025 = engine.query(
        "Ma trận định giá P/E và ROE?",
        filters={"quarter": "2025-Q4"},
    )
    assert res_q4_2025["status"] == "ok"
    assert res_q4_2025["total_rows"] > 0
    # Mọi kỳ BCTC phải <= 2025-Q4 (không bị nhảy lên 2026-Q3)
    for rec in res_q4_2025["records"]:
        assert rec["ky_bctc"] <= "2025-Q4"

    kpi_2025 = engine.get_scoped_kpis({"quarter": "2025-Q4"})
    kpi_all = engine.get_scoped_kpis()
    assert kpi_2025["median_pe"] > 0
    assert kpi_2025["median_pe"] != kpi_all["median_pe"]


def test_ticker_comparison_chart_and_columns():
    engine = get_equity_engine()
    res = engine.query("So sánh VCB, BID và TCB?")
    assert res["status"] == "ok"
    assert res["intent_code"] == "TICKER_COMPARISON"
    assert res["total_rows"] == 3
    assert set(r["ma_cp"] for r in res["records"]) == {"VCB", "BID", "TCB"}
    assert res["chart"]["type"] == "grouped_bar"
    assert {"pe", "roe_pct", "loi_suat_ky_pct", "gtgd_nghin_ty"}.issubset(set(res["columns"]))


def test_auto_chart_inference_for_freeform_ai():
    intent = QueryIntent("FREEFORM_AI", "Phân tích tự do")
    df_time = pd.DataFrame({"thang": ["2026-01", "2026-02", "2026-03"], "gtgd": [10.0, 12.5, 11.2]})
    assert build_chart_config(intent, df_time)["type"] == "line"

    df_div = pd.DataFrame({"ma": ["VCB", "FPT", "HPG"], "net": [-120.5, 85.2, -30.0]})
    assert build_chart_config(intent, df_div)["type"] == "diverging_bar"


def test_semantic_analyst_self_correction_loop(monkeypatch):
    analyst = SemanticEquityAnalyst()
    # Giả lập client khả dụng và lần 1 trả SQL sai tên cột, lần 2 sửa đúng
    analyst.client = object()
    responses = iter(
        [
            "SELECT non_existent_col FROM dim_company LIMIT 5",
            "SELECT ticker, company_name FROM dim_company ORDER BY ticker LIMIT 5",
        ]
    )
    monkeypatch.setattr(analyst, "_call_model", lambda *args, **kwargs: next(responses))
    res = analyst.generate_and_execute_sql("Liệt kê 5 mã đầu tiên?")
    assert res is not None
    sql_used, df = res
    assert "ticker" in sql_used.lower()
    assert len(df) == 5


def test_prefer_llm_routes_freeform_question_to_gemini_even_with_local_keywords(monkeypatch):
    engine = get_equity_engine()
    monkeypatch.setattr(engine.semantic_analyst, "is_available", lambda: True)
    df_mock = pd.DataFrame({"ma_cp": ["MBB", "TCB"], "pb": [1.21, 1.26], "roe_pct": [21.5, 15.9]})
    monkeypatch.setattr(
        engine.semantic_analyst,
        "generate_and_execute_sql",
        lambda q, filters=None: ("SELECT ticker AS ma_cp, pb_ratio AS pb, roe_pct FROM fact_financial_ratios LIMIT 2", df_mock),
    )
    monkeypatch.setattr(
        engine.semantic_analyst,
        "summarize_dataframe",
        lambda q, df: [{"label": "Kết quả chính", "text": "Có 2 mã thỏa mãn P/B < 1,5: MBB (1,21x), TCB (1,26x)."}],
    )
    res = engine.query("Mã nào có P/B dưới 1,5 và ROE trên 15%?", prefer_llm=True)
    assert res["status"] == "ok"
    assert res["engine_mode"].startswith("gemini:")
    assert res["total_rows"] == 2
    assert "MBB" in res["summary_note"]["bullets"][0]["text"]


def test_freeform_question_without_llm_returns_honest_guard_not_offtopic(monkeypatch):
    engine = get_equity_engine()
    monkeypatch.setattr(engine.semantic_analyst, "is_available", lambda: False)
    res = engine.query("Mã nào có biên lợi nhuận ròng cao nhất?", prefer_llm=True)
    assert res["status"] == "ok"
    assert res["engine_mode"] == "offline_guard"
    assert res["total_rows"] == 0
    assert "GEMINI_API_KEY" in res["summary_note"]["bullets"][0]["text"]
