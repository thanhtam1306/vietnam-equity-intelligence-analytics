"""
Regression Test Suite — Wave 2 (P1 Financial Math, SQL Logic & Intent Router Hardening).
Khóa chặt toàn bộ 5 nhóm lỗi P1 phát hiện trong kiểm định độc lập Task 26:
- P1-1: Chuẩn hóa trọng số danh mục không bao giờ tạo tiền mặt âm (-0,1%) hoặc tiền mặt ảo (+0,1%).
- P1-2: Toán tài chính Simulator (9 ngân hàng đủ ACB & VPB, Harmonic P/E, Sharpe năm hóa,
        Max Drawdown tính từ vốn gốc, bỏ chiết khấu kép eq_ratio).
- P1-3: Intent Router & Sector Aliases (Bất động sản KCN vs Bất động sản, word-boundary cho 'it'/'điện',
        không leak sector='Công nghệ thông tin' từ mã FPT, chiều bán ròng 'nhiều nhất'/'bị bán ròng', 'PE' cuối câu).
- P1-4: SQL Window order (SMA20 & FOREIGN_LAG_IMPACT tính trước khi lọc quý), lọc ticker đồng bộ
        với KPI Cards, FOREIGN_NET_RANKING tôn trọng Top N 1 chiều.
- P1-5: SECTOR_ROTATION khi lọc 1 quý không in '+0,00 điểm %'; TICKER_PROFILE khớp 100%
        GTGD & lợi suất kỳ với TICKER_COMPARISON và có đủ P/E, P/B, ROE.
"""

import pytest

from decision_support.engine.equity_engine import get_equity_engine
from decision_support.engine.intent_router import route_query_intent
from decision_support.engine.portfolio_simulator import _load_bucket_fundamentals, simulate_portfolio


# --- P1-1: WEIGHT NORMALIZATION NEVER NEGATIVE OR PHANTOM CASH ---

@pytest.mark.parametrize(
    "weights_in",
    [
        (33.36, 33.36, 33.28, 0.0),
        (33.36, 33.36, 33.36, 0.0),
        (1.0, 1.0, 1.0, 0.0),
        (0.0, 0.0, 0.0, 100.0),
        (100.0, 0.0, 0.0, 0.0),
    ],
)
def test_p1_1_weight_normalization_never_negative_or_phantom_zero(weights_in):
    sim = simulate_portfolio(*weights_in, total_capital_bn=100.0)
    ws = [g["weight_pct"] for g in sim["groups"]]
    assert all(w >= 0.0 for w in ws), f"Negative weight found: {ws}"
    assert sum(ws) == pytest.approx(100.0, abs=0.01)
    if weights_in[3] == 0.0:
        assert sim["cash_weight_pct"] == 0.0


# --- P1-2: PORTFOLIO SIMULATOR FINANCIAL MATH ---

def test_p1_2_core_bank_includes_all_9_banks_and_harmonic_pe():
    df_bf = _load_bucket_fundamentals()
    bank_row = df_bf[df_bf["bucket"] == "core_bank"].iloc[0]
    assert int(bank_row["ticker_count"]) == 9
    assert "ACB" in bank_row["sample_tickers"]
    assert "VPB" in bank_row["sample_tickers"]

    sim = simulate_portfolio(45, 25, 10, 20, total_capital_bn=100.0)
    # Kiểm tra Harmonic Weighted P/E: 1 / SUM((w_i / eq_w) / pe_i)
    eq_w = sim["equity_weight_pct"]
    expected_ey = sum((g["weight_pct"] / eq_w) / g["avg_pe"] for g in sim["groups"][:3] if g["avg_pe"] > 0)
    expected_pe = round(1.0 / expected_ey, 2)
    assert sim["portfolio_pe"] == pytest.approx(expected_pe, abs=0.02)
    # Kiểm tra kịch bản không vượt quá -95% drawdown
    for sc in sim["scenarios"]:
        assert sc["max_drawdown_pct"] >= -95.0


# --- P1-3: INTENT ROUTER & SECTOR ALIAS PRECISION ---

def test_p1_3_sector_aliases_and_word_boundaries():
    it_kcn = route_query_intent("Thanh khoản nhóm Bất động sản KCN?")
    assert it_kcn.entities.sector == "Bất động sản KCN"

    it_bds = route_query_intent("Thanh khoản nhóm Bất động sản?")
    assert it_bds.entities.sector == "Bất động sản"

    # Từ tiếng Anh chứa 'it' (profit, equity) không bị nhận nhầm thành Công nghệ thông tin
    it_en = route_query_intent("Top 5 mã có profit cao nhất?")
    assert it_en.entities.sector is None

    # Từ 'đại diện' không bị nhận nhầm thành Năng lượng & Dầu khí
    it_vn = route_query_intent("Các mã đại diện ngành Ngân hàng?")
    assert it_vn.entities.sector == "Ngân hàng"

    # Mã FPT không tự động gán sector='Công nghệ thông tin'
    it_fpt = route_query_intent("Phân tích FPT quý 2026-Q3?")
    assert it_fpt.entities.ticker == "FPT"
    assert it_fpt.entities.sector is None


def test_p1_3_foreign_sell_sort_order_and_pe_at_end_of_sentence():
    it_sell1 = route_query_intent("Top 5 mã khối ngoại bán ròng nhiều nhất?")
    assert it_sell1.intent_code == "FOREIGN_NET_RANKING"
    assert it_sell1.entities.sort_order == "ASC"
    assert it_sell1.entities.asks_one_sided_foreign is True
    assert it_sell1.entities.limit == 5

    it_sell2 = route_query_intent("Những mã nào bị khối ngoại bán ròng?")
    assert it_sell2.intent_code == "FOREIGN_NET_RANKING"
    assert it_sell2.entities.sort_order == "ASC"

    it_pe = route_query_intent("Mã nào có chỉ số PE?")
    assert it_pe.intent_code == "VALUATION_MATRIX"


# --- P1-4: SQL WINDOW ORDER, TICKER FILTER SYNC & FOREIGN TOP N LIMIT ---

def test_p1_4_foreign_net_ranking_respects_one_sided_top_n_limit():
    engine = get_equity_engine()
    res5 = engine.query("Top 5 mã khối ngoại bán ròng mạnh nhất?")
    assert res5["status"] == "ok"
    assert res5["total_rows"] == 5
    # Phải sắp xếp theo chiều bán ròng mạnh nhất trước (tăng dần)
    nets = [r["rong_ngoai_ty"] for r in res5["records"]]
    assert nets == sorted(nets)

    # Câu hỏi 2 chiều vẫn giữ đầy đủ Top mua & Top bán (tornado)
    res_both = engine.query("Khối ngoại mua bán ròng nhóm Ngân hàng?")
    assert res_both["status"] == "ok"
    assert res_both["total_rows"] >= 5


def test_p1_4_ticker_filter_syncs_with_main_queries():
    engine = get_equity_engine()
    res = engine.query("Top 10 mã dẫn đầu thanh khoản VN30?", filters={"ticker": "VCB"})
    assert res["status"] == "ok"
    assert res["total_rows"] == 1
    assert res["records"][0]["ma_cp"] == "VCB"


def test_p1_4_sma20_and_foreign_lag_compute_before_quarter_filter():
    engine = get_equity_engine()
    res_sma = engine.query("Vị thế giá đóng cửa so với đường SMA20?", filters={"quarter": "2026-Q4"})
    assert res_sma["status"] == "ok"
    assert res_sma["total_rows"] == 30

    res_lag = engine.query("Độ trễ T+1 và T+2 khi khối ngoại bán ròng mạnh?", filters={"quarter": "2026-Q1"})
    assert res_lag["status"] == "ok"
    assert res_lag["total_rows"] >= 3


# --- P1-5: SECTOR_ROTATION SINGLE QUARTER & TICKER_PROFILE RECONCILIATION ---

def test_p1_5_sector_rotation_single_quarter_does_not_print_zero_delta():
    engine = get_equity_engine()
    res = engine.query("Luân chuyển dòng tiền nhóm ngành qua các quý?", filters={"quarter": "2026-Q3"})
    assert res["status"] == "ok"
    joined = " ".join(b["text"] for b in res["summary_note"]["bullets"])
    assert "+0,00 điểm %" not in joined
    assert "1 quý" in joined


def test_p1_5_ticker_profile_matches_ticker_comparison_and_includes_valuation():
    engine = get_equity_engine()
    comp = engine.query("So sánh FPT và VCB?")
    prof = engine.query("Phân tích chi tiết giao dịch mã FPT?")

    assert comp["status"] == "ok" and prof["status"] == "ok"
    fpt_comp = next(r for r in comp["records"] if r["ma_cp"] == "FPT")

    # Không rò rỉ cột _ nội bộ ra bảng hiển thị
    assert all(not c.startswith("_") for c in prof["columns"])

    prof_text = " ".join(b["text"] for b in prof["summary_note"]["bullets"])
    expected_gtgd = f"{fpt_comp['gtgd_nghin_ty']:.2f}".replace(".", ",")
    expected_ret = f"{fpt_comp['loi_suat_ky_pct']:.2f}".replace(".", ",")
    assert expected_gtgd in prof_text
    assert expected_ret in prof_text
    # Có thông tin định giá P/E, P/B, ROE đúng như tiêu đề hồ sơ
    assert any("Định giá" in b["label"] for b in prof["summary_note"]["bullets"])
