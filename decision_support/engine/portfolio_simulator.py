"""
==============================================================================
MODULE: PORTFOLIO ALLOCATION SIMULATOR & EMPIRICAL BACKTEST (What-If)
File: decision_support/engine/portfolio_simulator.py
==============================================================================
Tính toán thực chứng các chỉ số danh mục từ dữ liệu lịch sử 246 phiên trong DB:
- P/E gia quyền, ROE bình quân danh mục theo kỳ BCTC mới nhất.
- Backtest thực tế theo ngày trên `fact_daily_trading` cho 4 nhóm tài sản:
  + Lợi suất thực tế trong kỳ (%) so với VN30 Equal-Weight Benchmark.
  + Độ biến động năm hóa (Annualized Volatility %) & Max Drawdown thực tế (%).
  + Tỷ lệ Sharpe thực tế (risk-free = 4,5%/năm).
  + Chuỗi tăng trưởng NAV (tỷ VND) theo thời gian phục vụ vẽ biểu đồ ECharts.
- 3 kịch bản 12 tháng neo theo đặc tính lợi suất / biến động thực tế của tổ hợp tỷ trọng.
"""

import math
from typing import Any, Dict, List

import numpy as np
import pandas as pd

from ..core.db import execute_cached_query

RISK_FREE_ANNUAL = 4.5  # % / năm


def _load_bucket_fundamentals() -> pd.DataFrame:
    sql = """
    WITH latest_fin AS (
        SELECT
            fr.ticker,
            fr.pe_ratio,
            fr.pb_ratio,
            fr.roe_pct,
            ROW_NUMBER() OVER (PARTITION BY fr.ticker ORDER BY fr.fiscal_year DESC, fr.quarter DESC) AS rn
        FROM fact_financial_ratios fr
    ),
    all_latest AS (
        SELECT
            c.ticker,
            s.sector_name_vn,
            l.pe_ratio,
            l.pb_ratio,
            l.roe_pct
        FROM latest_fin l
        JOIN dim_company c ON l.ticker = c.ticker
        JOIN dim_sector s ON c.sector_id = s.sector_id
        WHERE l.rn = 1
    ),
    med AS (
        SELECT
            PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY pe_ratio) FILTER (WHERE pe_ratio > 0) AS med_pe,
            PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY roe_pct) AS med_roe
        FROM all_latest
    ),
    bucketed AS (
        SELECT
            v.ticker,
            v.sector_name_vn,
            v.pe_ratio,
            v.pb_ratio,
            v.roe_pct,
            CASE
                WHEN v.sector_name_vn = 'Ngân hàng' THEN 'core_bank'
                WHEN v.pe_ratio > 0 AND v.pe_ratio <= m.med_pe AND v.roe_pct >= m.med_roe THEN 'value_nonbank'
                WHEN v.sector_name_vn IN ('Công nghệ thông tin', 'Bán lẻ & Tiêu dùng', 'Thực phẩm & Đồ uống') THEN 'growth_retail'
                ELSE 'other'
            END AS bucket
        FROM all_latest v
        CROSS JOIN med m
    )
    SELECT
        bucket,
        COUNT(*) AS ticker_count,
        ROUND(
            COUNT(pe_ratio) FILTER (WHERE pe_ratio > 0)
            / NULLIF(SUM(1.0 / pe_ratio) FILTER (WHERE pe_ratio > 0), 0),
            2
        ) AS avg_pe,
        ROUND(AVG(pb_ratio) FILTER (WHERE pb_ratio > 0), 2) AS avg_pb,
        ROUND(AVG(roe_pct), 2) AS avg_roe,
        STRING_AGG(ticker, ', ' ORDER BY ticker) AS sample_tickers
    FROM bucketed
    WHERE bucket != 'other'
    GROUP BY bucket
    """
    return execute_cached_query(sql, max_limit=20)


def _load_bucket_daily_returns() -> pd.DataFrame:
    """
    Trả về lợi suất ngày (%) bình quân đều (Equal-Weight) của từng nhóm tài sản
    và toàn rổ VN30 trên toàn bộ lịch sử giao dịch thực tế.
    """
    sql = """
    WITH latest_fin AS (
        SELECT
            fr.ticker,
            fr.pe_ratio,
            fr.roe_pct,
            ROW_NUMBER() OVER (PARTITION BY fr.ticker ORDER BY fr.fiscal_year DESC, fr.quarter DESC) AS rn
        FROM fact_financial_ratios fr
    ),
    all_latest AS (
        SELECT c.ticker, s.sector_name_vn, l.pe_ratio, l.roe_pct
        FROM latest_fin l
        JOIN dim_company c ON l.ticker = c.ticker
        JOIN dim_sector s ON c.sector_id = s.sector_id
        WHERE l.rn = 1
    ),
    med AS (
        SELECT
            PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY pe_ratio) FILTER (WHERE pe_ratio > 0) AS med_pe,
            PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY roe_pct) AS med_roe
        FROM all_latest
    ),
    ticker_bucket AS (
        SELECT
            v.ticker,
            CASE
                WHEN v.sector_name_vn = 'Ngân hàng' THEN 'core_bank'
                WHEN v.pe_ratio > 0 AND v.pe_ratio <= m.med_pe AND v.roe_pct >= m.med_roe THEN 'value_nonbank'
                WHEN v.sector_name_vn IN ('Công nghệ thông tin', 'Bán lẻ & Tiêu dùng', 'Thực phẩm & Đồ uống') THEN 'growth_retail'
                ELSE 'other'
            END AS bucket
        FROM all_latest v
        CROSS JOIN med m
    )
    SELECT
        CAST(t.trading_date AS VARCHAR) AS trading_date,
        AVG(CASE WHEN tb.bucket = 'core_bank' THEN t.pct_change END) AS ret_core_bank,
        AVG(CASE WHEN tb.bucket = 'value_nonbank' THEN t.pct_change END) AS ret_value_nonbank,
        AVG(CASE WHEN tb.bucket = 'growth_retail' THEN t.pct_change END) AS ret_growth_retail,
        AVG(t.pct_change) AS ret_vn30
    FROM fact_daily_trading t
    LEFT JOIN ticker_bucket tb ON t.ticker = tb.ticker
    GROUP BY t.trading_date
    ORDER BY t.trading_date ASC
    LIMIT 500
    """
    return execute_cached_query(sql, max_limit=500)


def _compute_max_drawdown(nav_arr: np.ndarray) -> float:
    if len(nav_arr) == 0:
        return 0.0
    running_max = np.maximum.accumulate(nav_arr)
    drawdowns = (nav_arr - running_max) / np.where(running_max == 0, 1.0, running_max)
    return float(np.min(drawdowns) * 100.0)


def simulate_portfolio(
    w_core_bank: float = 45.0,
    w_value_nonbank: float = 25.0,
    w_growth_retail: float = 10.0,
    w_cash: float = 20.0,
    total_capital_bn: float = 100.0,
) -> Dict[str, Any]:
    """
    Mô phỏng định giá & backtest lịch sử thực chứng cho danh mục 4 nhóm tài sản.
    Tự động chuẩn hóa về tổng 100% nếu tổng đầu vào khác 100.
    """
    numeric_inputs = {
        "w_core_bank": w_core_bank,
        "w_value_nonbank": w_value_nonbank,
        "w_growth_retail": w_growth_retail,
        "w_cash": w_cash,
        "total_capital_bn": total_capital_bn,
    }
    parsed: Dict[str, float] = {}
    for k, raw_val in numeric_inputs.items():
        try:
            fval = float(raw_val)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Tham số '{k}' phải là số hợp lệ.") from exc
        if not math.isfinite(fval):
            raise ValueError(f"Tham số '{k}' không chấp nhận giá trị NaN hoặc Infinity.")
        parsed[k] = fval

    raw_weights = [
        max(0.0, parsed["w_core_bank"]),
        max(0.0, parsed["w_value_nonbank"]),
        max(0.0, parsed["w_growth_retail"]),
        max(0.0, parsed["w_cash"]),
    ]
    total_w = sum(raw_weights)
    if total_w <= 0:
        raw_weights = [45.0, 25.0, 10.0, 20.0]
        total_w = 100.0
    weights = [round(w * 100.0 / total_w, 1) for w in raw_weights]
    diff = round(100.0 - sum(weights), 1)
    if diff != 0.0:
        # Dồn sai số làm tròn vào nhóm có tỷ trọng lớn nhất (không tạo trọng số âm hoặc tiền mặt ảo)
        max_idx = max(range(len(weights)), key=lambda i: weights[i])
        weights[max_idx] = round(weights[max_idx] + diff, 1)

    capital = max(1.0, parsed["total_capital_bn"])
    df_fund = _load_bucket_fundamentals()
    bucket_map = {row["bucket"]: row for _, row in df_fund.iterrows()}

    default_pe, default_roe = 11.67, 17.67

    def _bval(bname: str, col: str, fallback: Any) -> Any:
        if bname in bucket_map and bucket_map[bname][col] is not None:
            return bucket_map[bname][col]
        return fallback

    groups: List[Dict[str, Any]] = [
        {
            "key": "core_bank",
            "name": "Nhóm Ngân hàng lõi",
            "weight_pct": weights[0],
            "capital_bn": round(capital * weights[0] / 100.0, 2),
            "avg_pe": float(_bval("core_bank", "avg_pe", default_pe)),
            "avg_roe": float(_bval("core_bank", "avg_roe", default_roe)),
            "tickers": str(_bval("core_bank", "sample_tickers", "VCB, BID, CTG, TCB, MBB")),
        },
        {
            "key": "value_nonbank",
            "name": "P/E thấp, ROE cao (ngoài NH)",
            "weight_pct": weights[1],
            "capital_bn": round(capital * weights[1] / 100.0, 2),
            "avg_pe": float(_bval("value_nonbank", "avg_pe", default_pe)),
            "avg_roe": float(_bval("value_nonbank", "avg_roe", default_roe)),
            "tickers": str(_bval("value_nonbank", "sample_tickers", "HPG, SSI, GAS")),
        },
        {
            "key": "growth_retail",
            "name": "Tăng trưởng & Tiêu dùng",
            "weight_pct": weights[2],
            "capital_bn": round(capital * weights[2] / 100.0, 2),
            "avg_pe": float(_bval("growth_retail", "avg_pe", 18.5)),
            "avg_roe": float(_bval("growth_retail", "avg_roe", 19.0)),
            "tickers": str(_bval("growth_retail", "sample_tickers", "FPT, MWG, PNJ, VNM")),
        },
        {
            "key": "cash",
            "name": "Tiền mặt & Dự phòng",
            "weight_pct": weights[3],
            "capital_bn": round(capital * weights[3] / 100.0, 2),
            "avg_pe": 0.0,
            "avg_roe": RISK_FREE_ANNUAL,
            "tickers": "Tiền gửi ngắn hạn / Dự phòng giải ngân",
        },
    ]

    equity_weight = weights[0] + weights[1] + weights[2]
    if equity_weight > 0:
        # Harmonic weighted P/E (chuẩn tài chính: 1 / SUM(w_i / PE_i))
        earnings_yield = sum(
            (g["weight_pct"] / equity_weight) / g["avg_pe"]
            for g in groups[:3]
            if g["weight_pct"] > 0 and g["avg_pe"] > 0
        )
        port_pe = round(1.0 / earnings_yield, 2) if earnings_yield > 0 else 0.0
        equity_roe = sum(g["avg_roe"] * g["weight_pct"] for g in groups[:3]) / equity_weight
    else:
        port_pe = 0.0
        equity_roe = 0.0
    port_roe = round(sum(g["avg_roe"] * g["weight_pct"] for g in groups) / 100.0, 2)

    # --- BACKTEST THỰC CHỨNG TRÊN LỊCH SỬ GIAO DỊCH (DAILY EQUAL-WEIGHT REBALANCING) ---
    df_ret = _load_bucket_daily_returns()
    w0, w1, w2, w3 = [w / 100.0 for w in weights]
    daily_cash_ret = RISK_FREE_ANNUAL / 252.0  # % / phiên

    if not df_ret.empty:
        r_bank = df_ret["ret_core_bank"].fillna(df_ret["ret_vn30"]).fillna(0.0).to_numpy(dtype=float)
        r_val = df_ret["ret_value_nonbank"].fillna(df_ret["ret_vn30"]).fillna(0.0).to_numpy(dtype=float)
        r_gro = df_ret["ret_growth_retail"].fillna(df_ret["ret_vn30"]).fillna(0.0).to_numpy(dtype=float)
        r_bm = df_ret["ret_vn30"].fillna(0.0).to_numpy(dtype=float)

        port_daily_pct = w0 * r_bank + w1 * r_val + w2 * r_gro + w3 * daily_cash_ret
        port_nav = capital * np.cumprod(1.0 + port_daily_pct / 100.0)
        bm_nav = capital * np.cumprod(1.0 + r_bm / 100.0)

        trading_days = len(df_ret)
        backtest_return_pct = round(float((port_nav[-1] / capital - 1.0) * 100.0), 2)
        benchmark_return_pct = round(float((bm_nav[-1] / capital - 1.0) * 100.0), 2)
        # Năm hóa lợi suất (CAGR) để tính Sharpe chuẩn mực bất kể độ dài cửa sổ phiên
        ann_return_pct = (
            float(((max(port_nav[-1], 1e-9) / capital) ** (252.0 / trading_days) - 1.0) * 100.0)
            if trading_days > 0
            else 0.0
        )
        ann_vol_pct = round(float(np.std(port_daily_pct, ddof=1) * math.sqrt(252.0)), 2) if len(port_daily_pct) > 1 else 0.0
        bm_vol_pct = round(float(np.std(r_bm, ddof=1) * math.sqrt(252.0)), 2) if len(r_bm) > 1 else 0.0
        # Chèn vốn gốc ban đầu trước phiên 1 để không bỏ sót sụt giảm phiên đầu tiên
        max_dd_pct = round(_compute_max_drawdown(np.concatenate(([capital], port_nav))), 2)
        bm_max_dd_pct = round(_compute_max_drawdown(np.concatenate(([capital], bm_nav))), 2)
        sharpe = round((ann_return_pct - RISK_FREE_ANNUAL) / ann_vol_pct, 2) if ann_vol_pct > 0.05 else 0.0

        # Lấy mẫu đều (~65 điểm) để đường NAV mượt và payload gọn
        step = max(1, len(df_ret) // 65)
        idxs = list(range(0, len(df_ret), step))
        if idxs[-1] != len(df_ret) - 1:
            idxs.append(len(df_ret) - 1)
        nav_series = {
            "dates": [str(df_ret.iloc[i]["trading_date"])[:10] for i in idxs],
            "portfolio_nav": [round(float(port_nav[i]), 2) for i in idxs],
            "benchmark_nav": [round(float(bm_nav[i]), 2) for i in idxs],
        }
    else:
        backtest_return_pct = 0.0
        benchmark_return_pct = 0.0
        ann_return_pct = 0.0
        ann_vol_pct = 0.0
        bm_vol_pct = 0.0
        max_dd_pct = 0.0
        bm_max_dd_pct = 0.0
        sharpe = 0.0
        trading_days = 0
        nav_series = {"dates": [], "portfolio_nav": [], "benchmark_nav": []}

    # --- 3 KỊCH BẢN NEO THEO ĐỘ BIẾN ĐỘNG & LỢI SUẤT THỰC CHỨNG CỦA TỔ HỢP ---
    # Không chiết khấu kép eq_ratio: tách riêng phần ROE cổ phiếu (equity_roe) và lãi suất tiền mặt
    eq_ratio = equity_weight / 100.0
    fundamental_expected_ret = equity_roe * 0.65 * eq_ratio + RISK_FREE_ANNUAL * (1.0 - eq_ratio)
    base_ret = round(
        max(-15.0, min(35.0, 0.45 * ann_return_pct + 0.55 * fundamental_expected_ret)),
        1,
    )
    bull_ret = round(base_ret + 0.65 * ann_vol_pct, 1)
    bear_ret = round(base_ret - 0.85 * ann_vol_pct, 1)

    base_dd = round(max(-95.0, max_dd_pct * 0.75), 1)
    bull_dd = round(max(-95.0, max_dd_pct * 0.45), 1)
    bear_dd = round(max(-95.0, min(max_dd_pct * 1.25, -round(ann_vol_pct * 0.9, 1))), 1)

    scenarios = [
        {
            "name": "Kịch bản Cơ sở",
            "condition": "Khối ngoại giảm dần đà bán ròng, tín dụng đạt ~15%, độ biến động duy trì quanh mức lịch sử",
            "est_return_pct": base_ret,
            "max_drawdown_pct": base_dd,
        },
        {
            "name": "Kịch bản Tích cực",
            "condition": "TT 68/2024 vận hành ổn định, nâng hạng FTSE hút dòng vốn mới (+0,65σ biến động thực tế)",
            "est_return_pct": bull_ret,
            "max_drawdown_pct": bull_dd,
        },
        {
            "name": "Kịch bản Thận trọng",
            "condition": "Áp lực tỷ giá & bán ròng ngoại kéo dài (-0,85σ biến động thực tế của danh mục)",
            "est_return_pct": bear_ret,
            "max_drawdown_pct": bear_dd,
        },
    ]

    return {
        "total_capital_bn": round(capital, 2),
        "equity_weight_pct": round(equity_weight, 1),
        "cash_weight_pct": weights[3],
        "portfolio_pe": port_pe,
        "portfolio_roe": port_roe,
        "backtest": {
            "trading_days": trading_days,
            "portfolio_return_pct": backtest_return_pct,
            "benchmark_return_pct": benchmark_return_pct,
            "excess_return_pct": round(backtest_return_pct - benchmark_return_pct, 2),
            "annualized_vol_pct": ann_vol_pct,
            "benchmark_vol_pct": bm_vol_pct,
            "max_drawdown_pct": max_dd_pct,
            "benchmark_max_drawdown_pct": bm_max_dd_pct,
            "sharpe_ratio": sharpe,
            "final_nav_bn": nav_series["portfolio_nav"][-1] if nav_series["portfolio_nav"] else capital,
            "benchmark_final_nav_bn": nav_series["benchmark_nav"][-1] if nav_series["benchmark_nav"] else capital,
        },
        "nav_series": nav_series,
        "groups": groups,
        "scenarios": scenarios,
    }
