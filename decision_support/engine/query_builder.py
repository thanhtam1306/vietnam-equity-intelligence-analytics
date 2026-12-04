"""
==============================================================================
MODULE: GROUNDED SQL QUERY BUILDER (DuckDB & PostgreSQL 18 Compatible)
File: decision_support/engine/query_builder.py
==============================================================================
Sinh câu lệnh SQL chỉ đọc chuẩn xác cho từng Intent và bộ lọc ngữ cảnh.
100% không hardcode năm 2024; mọi mốc phiên chốt và kỳ BCTC đều tính động.
"""

from typing import Dict, List, Optional, Tuple

from .intent_router import QueryIntent


def _escape_sql_str(val: str) -> str:
    return val.replace("'", "''")


def _build_fin_quarter_condition(quarter: Optional[str], alias: str = "fr") -> Optional[str]:
    """
    Ánh xạ bộ lọc quý (VD '2026-Q1') sang điều kiện kỳ BCTC gần nhất đã công bố (<= kỳ lọc).
    Đồng nhất 100% logic Power BI Task 18, tương thích DuckDB & PostgreSQL 18.
    """
    if not quarter or "-Q" not in quarter:
        return None
    try:
        yr_str, q_str = quarter.upper().split("-Q", 1)
        yr = int(yr_str)
        qn = int(q_str)
        if not (1 <= qn <= 4):
            return None
        return (
            f"({alias}.fiscal_year < {yr} "
            f"OR ({alias}.fiscal_year = {yr} AND {alias}.quarter <= 'Q{qn}'))"
        )
    except Exception:
        return None


def _build_where_clauses(
    quarter: Optional[str] = None,
    sector: Optional[str] = None,
    market_cap_tier: Optional[str] = None,
    ticker: Optional[str] = None,
    date_alias: str = "d",
    company_alias: str = "c",
    sector_alias: str = "s",
    extra_conditions: Optional[List[str]] = None,
) -> str:
    clauses: List[str] = []
    if quarter:
        clauses.append(f"{date_alias}.year_quarter = '{_escape_sql_str(quarter)}'")
    if sector:
        clauses.append(f"{sector_alias}.sector_name_vn = '{_escape_sql_str(sector)}'")
    if market_cap_tier:
        clauses.append(f"{company_alias}.market_cap_tier = '{_escape_sql_str(market_cap_tier)}'")
    if ticker:
        clauses.append(f"{company_alias}.ticker = '{_escape_sql_str(ticker.upper())}'")
    if extra_conditions:
        clauses.extend([c for c in extra_conditions if c])
    return ("WHERE " + " AND ".join(clauses)) if clauses else ""


def build_scoped_kpi_sql(filters: Optional[Dict[str, Optional[str]]] = None) -> Tuple[str, str, str]:
    """Trả về 3 câu SQL tính 4 KPI Cards động theo bộ lọc ngữ cảnh."""
    f = filters or {}
    where_trade = _build_where_clauses(
        quarter=f.get("quarter"),
        sector=f.get("sector"),
        market_cap_tier=f.get("market_cap_tier"),
        ticker=f.get("ticker"),
    )

    sql_market = f"""
    SELECT
        COUNT(DISTINCT t.trading_date) AS trading_days,
        COUNT(DISTINCT c.ticker) AS ticker_count,
        ROUND(COALESCE(SUM(t.turnover_vnd), 0) / 1e12, 2) AS total_turnover_t,
        ROUND(COALESCE(SUM(t.volume), 0) / 1e9, 2) AS total_volume_b,
        ROUND(COALESCE(SUM(fr.foreign_net_value_vnd), 0) / 1e9, 2) AS foreign_net_b,
        ROUND(
            (COALESCE(SUM(fr.foreign_buy_value_vnd), 0) + COALESCE(SUM(fr.foreign_sell_value_vnd), 0))
            * 100.0 / NULLIF(SUM(t.turnover_vnd) * 2.0, 0),
            2
        ) AS foreign_share_pct,
        CAST(MAX(t.trading_date) AS VARCHAR) AS latest_date
    FROM fact_daily_trading t
    JOIN dim_date d ON t.trading_date = d.full_date
    JOIN dim_company c ON t.ticker = c.ticker
    JOIN dim_sector s ON c.sector_id = s.sector_id
    LEFT JOIN fact_foreign_trading fr
        ON t.trading_date = fr.trading_date AND t.ticker = fr.ticker
    {where_trade}
    LIMIT 1
    """

    fin_q_cond = _build_fin_quarter_condition(f.get("quarter"), alias="fr")
    where_comp = _build_where_clauses(
        quarter=None,
        sector=f.get("sector"),
        market_cap_tier=f.get("market_cap_tier"),
        ticker=f.get("ticker"),
        extra_conditions=[fin_q_cond] if fin_q_cond else None,
    )
    sql_val = f"""
    WITH latest_fin AS (
        SELECT
            fr.ticker,
            fr.pe_ratio,
            fr.roe_pct,
            ROW_NUMBER() OVER (PARTITION BY fr.ticker ORDER BY fr.fiscal_year DESC, fr.quarter DESC) AS rn
        FROM fact_financial_ratios fr
        JOIN dim_company c ON fr.ticker = c.ticker
        JOIN dim_sector s ON c.sector_id = s.sector_id
        {where_comp}
    ),
    valid_fin AS (
        SELECT ticker, pe_ratio, roe_pct
        FROM latest_fin
        WHERE rn = 1
    ),
    med AS (
        SELECT
            PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY pe_ratio) FILTER (WHERE pe_ratio > 0) AS med_pe,
            PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY roe_pct) AS med_roe
        FROM valid_fin
    )
    SELECT
        ROUND(MAX(med.med_pe), 2) AS median_pe,
        ROUND(MAX(med.med_roe), 2) AS median_roe,
        SUM(CASE WHEN v.pe_ratio > 0 AND v.pe_ratio <= med.med_pe AND v.roe_pct >= med.med_roe THEN 1 ELSE 0 END) AS value_count
    FROM valid_fin v
    CROSS JOIN med
    LIMIT 1
    """

    where_no_quarter = _build_where_clauses(
        quarter=None,
        sector=f.get("sector"),
        market_cap_tier=f.get("market_cap_tier"),
        ticker=f.get("ticker"),
    )
    q_filter_outer = f"WHERE year_quarter = '{_escape_sql_str(f['quarter'])}'" if f.get("quarter") else ""
    sql_sma = f"""
    WITH full_calc AS (
        SELECT
            t.ticker,
            t.trading_date,
            d.year_quarter,
            t.close_price,
            AVG(t.close_price) OVER (
                PARTITION BY t.ticker ORDER BY t.trading_date ROWS BETWEEN 19 PRECEDING AND CURRENT ROW
            ) AS sma20,
            COUNT(*) OVER (
                PARTITION BY t.ticker ORDER BY t.trading_date ROWS BETWEEN 19 PRECEDING AND CURRENT ROW
            ) AS cnt20
        FROM fact_daily_trading t
        JOIN dim_date d ON t.trading_date = d.full_date
        JOIN dim_company c ON t.ticker = c.ticker
        JOIN dim_sector s ON c.sector_id = s.sector_id
        {where_no_quarter}
    ),
    scoped AS (
        SELECT * FROM full_calc
        {q_filter_outer}
    ),
    latest_dt AS (SELECT MAX(trading_date) AS max_dt FROM scoped)
    SELECT
        COUNT(*) AS total_tickers,
        SUM(CASE WHEN cnt20 >= 20 AND close_price > sma20 THEN 1 ELSE 0 END) AS above_sma20
    FROM scoped s
    JOIN latest_dt l ON s.trading_date = l.max_dt
    LIMIT 1
    """
    return sql_market, sql_val, sql_sma


def build_sql_for_intent(intent: QueryIntent) -> str:
    """Sinh câu truy vấn SQL thực chứng tương ứng với từng Intent."""
    e = intent.entities
    code = intent.intent_code
    where_all = _build_where_clauses(
        quarter=e.quarter,
        sector=e.sector,
        market_cap_tier=e.market_cap_tier,
        ticker=e.ticker,
    )
    where_no_quarter = _build_where_clauses(
        quarter=None,
        sector=e.sector,
        market_cap_tier=e.market_cap_tier,
        ticker=e.ticker,
    )
    q_filter_outer = f"WHERE year_quarter = '{_escape_sql_str(e.quarter)}'" if e.quarter else ""

    if code == "LEGAL_POLICY":
        kw_clause = ""
        if e.policy_keyword:
            kw = _escape_sql_str(e.policy_keyword)
            kw_clause = (
                f"WHERE document_number LIKE '%{kw}%' "
                f"OR LOWER(policy_title) LIKE '%{kw.lower()}%' "
                f"OR LOWER(core_regulation_summary) LIKE '%{kw.lower()}%'"
            )
        return f"""
        SELECT
            document_number AS so_van_ban,
            legal_type AS loai_van_ban,
            issuing_authority AS co_quan_ban_hanh,
            CAST(effective_date AS VARCHAR) AS hieu_luc,
            policy_title AS ten_van_ban,
            target_domain AS linh_vuc,
            core_regulation_summary AS noi_dung_chinh
        FROM dim_legal_policy
        {kw_clause}
        ORDER BY effective_date DESC
        LIMIT 15
        """

    if code == "FOREIGN_NET_RANKING":
        order_dir = "ASC" if e.sort_order == "ASC" else "DESC"
        if e.asks_one_sided_foreign:
            return f"""
            SELECT
                c.ticker AS ma_cp,
                s.sector_name_vn AS nganh,
                ROUND(SUM(fr.foreign_buy_value_vnd) / 1e9, 2) AS mua_ngoai_ty,
                ROUND(SUM(fr.foreign_sell_value_vnd) / 1e9, 2) AS ban_ngoai_ty,
                ROUND(SUM(fr.foreign_net_value_vnd) / 1e9, 2) AS rong_ngoai_ty,
                ROUND(SUM(t.turnover_vnd) / 1e12, 2) AS gtgd_nghin_ty
            FROM fact_foreign_trading fr
            JOIN fact_daily_trading t ON fr.trading_date = t.trading_date AND fr.ticker = t.ticker
            JOIN dim_date d ON fr.trading_date = d.full_date
            JOIN dim_company c ON fr.ticker = c.ticker
            JOIN dim_sector s ON c.sector_id = s.sector_id
            {where_all}
            GROUP BY c.ticker, s.sector_name_vn
            ORDER BY rong_ngoai_ty {order_dir}
            LIMIT {e.limit}
            """
        return f"""
        WITH agg AS (
            SELECT
                c.ticker AS ma_cp,
                s.sector_name_vn AS nganh,
                ROUND(SUM(fr.foreign_buy_value_vnd) / 1e9, 2) AS mua_ngoai_ty,
                ROUND(SUM(fr.foreign_sell_value_vnd) / 1e9, 2) AS ban_ngoai_ty,
                ROUND(SUM(fr.foreign_net_value_vnd) / 1e9, 2) AS rong_ngoai_ty,
                ROUND(SUM(t.turnover_vnd) / 1e12, 2) AS gtgd_nghin_ty
            FROM fact_foreign_trading fr
            JOIN fact_daily_trading t ON fr.trading_date = t.trading_date AND fr.ticker = t.ticker
            JOIN dim_date d ON fr.trading_date = d.full_date
            JOIN dim_company c ON fr.ticker = c.ticker
            JOIN dim_sector s ON c.sector_id = s.sector_id
            {where_all}
            GROUP BY c.ticker, s.sector_name_vn
        ),
        ranked AS (
            SELECT
                *,
                ROW_NUMBER() OVER (ORDER BY rong_ngoai_ty ASC) AS rn_sell,
                ROW_NUMBER() OVER (ORDER BY rong_ngoai_ty DESC) AS rn_buy
            FROM agg
        )
        SELECT
            ma_cp, nganh, mua_ngoai_ty, ban_ngoai_ty, rong_ngoai_ty, gtgd_nghin_ty
        FROM ranked
        WHERE rn_sell <= 5 OR rn_buy <= 5
        ORDER BY rong_ngoai_ty {order_dir}
        LIMIT 10
        """

    if code == "FOREIGN_MONTHLY_TREND":
        return f"""
        SELECT
            d.year_month AS thang,
            ROUND(SUM(fr.foreign_buy_value_vnd) / 1e9, 2) AS mua_ngoai_ty,
            ROUND(SUM(fr.foreign_sell_value_vnd) / 1e9, 2) AS ban_ngoai_ty,
            ROUND(SUM(fr.foreign_net_value_vnd) / 1e9, 2) AS rong_ngoai_ty,
            ROUND(SUM(SUM(fr.foreign_net_value_vnd) / 1e9) OVER (ORDER BY d.year_month), 2) AS luy_ke_ty
        FROM fact_foreign_trading fr
        JOIN dim_date d ON fr.trading_date = d.full_date
        JOIN dim_company c ON fr.ticker = c.ticker
        JOIN dim_sector s ON c.sector_id = s.sector_id
        {where_all}
        GROUP BY d.year_month
        ORDER BY d.year_month ASC
        LIMIT 24
        """

    if code == "FOREIGN_LAG_IMPACT":
        return f"""
        WITH seq_all AS (
            SELECT
                t.ticker,
                t.trading_date,
                d.year_quarter,
                fr.foreign_net_value_vnd / 1e9 AS net_bn,
                t.pct_change AS ret_t0,
                LEAD(t.pct_change, 1) OVER (PARTITION BY t.ticker ORDER BY t.trading_date) AS ret_t1,
                LEAD(t.pct_change, 2) OVER (PARTITION BY t.ticker ORDER BY t.trading_date) AS ret_t2
            FROM fact_daily_trading t
            JOIN fact_foreign_trading fr ON t.trading_date = fr.trading_date AND t.ticker = fr.ticker
            JOIN dim_date d ON t.trading_date = d.full_date
            JOIN dim_company c ON t.ticker = c.ticker
            JOIN dim_sector s ON c.sector_id = s.sector_id
            {where_no_quarter}
        ),
        seq AS (
            SELECT * FROM seq_all
            {q_filter_outer}
        )
        SELECT
            CASE
                WHEN net_bn <= -50 THEN 'Bán ròng mạnh (<= -50 tỷ)'
                WHEN net_bn <= -10 THEN 'Bán ròng (-50 đến -10 tỷ)'
                WHEN net_bn >= 50 THEN 'Mua ròng mạnh (>= +50 tỷ)'
                WHEN net_bn >= 10 THEN 'Mua ròng (+10 đến +50 tỷ)'
                ELSE 'Trung tính (-10 đến +10 tỷ)'
            END AS nhom_dong_tien,
            COUNT(*) AS so_phien_ma,
            ROUND(AVG(ret_t0), 3) AS tb_t0_pct,
            ROUND(AVG(ret_t1), 3) AS tb_t1_pct,
            ROUND(AVG(ret_t2), 3) AS tb_t2_pct
        FROM seq
        GROUP BY 1
        ORDER BY tb_t2_pct ASC
        LIMIT 10
        """

    if code == "SECTOR_FLOW":
        return f"""
        WITH sec AS (
            SELECT
                s.sector_name_vn AS nganh,
                COUNT(DISTINCT c.ticker) AS so_ma,
                SUM(t.turnover_vnd) AS raw_turnover,
                ROUND(SUM(t.turnover_vnd) / 1e12, 2) AS gtgd_nghin_ty,
                ROUND(SUM(fr.foreign_net_value_vnd) / 1e9, 2) AS rong_ngoai_ty,
                ROUND(AVG(t.pct_change), 3) AS tb_bien_dong_ngay_pct
            FROM fact_daily_trading t
            JOIN fact_foreign_trading fr ON t.trading_date = fr.trading_date AND t.ticker = fr.ticker
            JOIN dim_date d ON t.trading_date = d.full_date
            JOIN dim_company c ON t.ticker = c.ticker
            JOIN dim_sector s ON c.sector_id = s.sector_id
            {where_all}
            GROUP BY s.sector_name_vn
        )
        SELECT
            nganh,
            so_ma,
            gtgd_nghin_ty,
            ROUND(raw_turnover * 100.0 / NULLIF(SUM(raw_turnover) OVER (), 0), 2) AS ty_trong_pct,
            rong_ngoai_ty,
            tb_bien_dong_ngay_pct
        FROM sec
        ORDER BY raw_turnover DESC
        LIMIT 15
        """

    if code == "SECTOR_ROTATION":
        return f"""
        WITH q_sec AS (
            SELECT
                d.year_quarter AS quy,
                s.sector_name_vn AS nganh,
                SUM(t.turnover_vnd) / 1e12 AS gtgd_t
            FROM fact_daily_trading t
            JOIN dim_date d ON t.trading_date = d.full_date
            JOIN dim_company c ON t.ticker = c.ticker
            JOIN dim_sector s ON c.sector_id = s.sector_id
            {where_all}
            GROUP BY d.year_quarter, s.sector_name_vn
        )
        SELECT
            quy,
            nganh,
            ROUND(gtgd_t, 2) AS gtgd_nghin_ty,
            ROUND(gtgd_t * 100.0 / NULLIF(SUM(gtgd_t) OVER (PARTITION BY quy), 0), 2) AS ty_trong_quy_pct
        FROM q_sec
        ORDER BY quy ASC, gtgd_t DESC
        LIMIT 200
        """

    if code == "VALUATION_MATRIX":
        fin_q_cond = _build_fin_quarter_condition(e.quarter, alias="fr")
        where_val = _build_where_clauses(
            quarter=None,
            sector=e.sector,
            market_cap_tier=e.market_cap_tier,
            ticker=e.ticker,
            extra_conditions=[fin_q_cond] if fin_q_cond else None,
        )
        return f"""
        WITH latest_fin AS (
            SELECT
                fr.ticker,
                fr.fiscal_year,
                fr.quarter,
                fr.pe_ratio,
                fr.pb_ratio,
                fr.roe_pct,
                fr.net_profit_billion_vnd,
                ROW_NUMBER() OVER (PARTITION BY fr.ticker ORDER BY fr.fiscal_year DESC, fr.quarter DESC) AS rn
            FROM fact_financial_ratios fr
            JOIN dim_company c ON fr.ticker = c.ticker
            JOIN dim_sector s ON c.sector_id = s.sector_id
            {where_val}
        ),
        all_latest AS (
            SELECT *
            FROM latest_fin
            WHERE rn = 1
        ),
        med AS (
            SELECT
                PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY pe_ratio) FILTER (WHERE pe_ratio > 0) AS med_pe,
                PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY roe_pct) AS med_roe
            FROM all_latest
        ),
        valid AS (
            SELECT
                l.ticker AS ma_cp,
                s.sector_name_vn AS nganh,
                CAST(l.fiscal_year AS VARCHAR) || '-' || l.quarter AS ky_bctc,
                l.pe_ratio AS raw_pe,
                l.roe_pct AS raw_roe,
                ROUND(l.pe_ratio, 2) AS pe,
                ROUND(l.pb_ratio, 2) AS pb,
                ROUND(l.roe_pct, 2) AS roe_pct,
                ROUND(l.net_profit_billion_vnd, 1) AS lnst_ty
            FROM all_latest l
            JOIN dim_company c ON l.ticker = c.ticker
            JOIN dim_sector s ON c.sector_id = s.sector_id
            WHERE l.pe_ratio > 0
        )
        SELECT
            v.ma_cp,
            v.nganh,
            v.ky_bctc,
            v.pe,
            v.pb,
            v.roe_pct,
            v.lnst_ty,
            CASE
                WHEN v.raw_pe <= m.med_pe AND v.raw_roe >= m.med_roe THEN 'P/E thấp, ROE cao'
                WHEN v.raw_pe > m.med_pe AND v.raw_roe >= m.med_roe THEN 'Tăng trưởng định giá cao'
                WHEN v.raw_pe <= m.med_pe AND v.raw_roe < m.med_roe THEN 'P/E thấp, ROE thấp'
                ELSE 'Định giá cao, ROE thấp'
            END AS phan_nhom,
            ROUND(m.med_pe, 2) AS _med_pe,
            ROUND(m.med_roe, 2) AS _med_roe
        FROM valid v
        CROSS JOIN med m
        ORDER BY v.roe_pct DESC, v.pe ASC
        LIMIT 30
        """

    if code == "TECHNICAL_SMA20":
        return f"""
        WITH full_calc AS (
            SELECT
                t.ticker,
                s.sector_name_vn AS nganh,
                t.trading_date,
                d.year_quarter,
                t.close_price,
                AVG(t.close_price) OVER (
                    PARTITION BY t.ticker ORDER BY t.trading_date ROWS BETWEEN 19 PRECEDING AND CURRENT ROW
                ) AS sma20,
                COUNT(*) OVER (
                    PARTITION BY t.ticker ORDER BY t.trading_date ROWS BETWEEN 19 PRECEDING AND CURRENT ROW
                ) AS cnt20
            FROM fact_daily_trading t
            JOIN dim_date d ON t.trading_date = d.full_date
            JOIN dim_company c ON t.ticker = c.ticker
            JOIN dim_sector s ON c.sector_id = s.sector_id
            {where_no_quarter}
        ),
        calc AS (
            SELECT * FROM full_calc
            {q_filter_outer}
        ),
        latest_dt AS (SELECT MAX(trading_date) AS max_dt FROM calc)
        SELECT
            c.ticker AS ma_cp,
            c.nganh,
            CAST(c.trading_date AS VARCHAR) AS ngay_chot,
            ROUND(c.close_price, 2) AS gia_dong_cua,
            ROUND(c.sma20, 2) AS sma20,
            ROUND((c.close_price - c.sma20) * 100.0 / NULLIF(c.sma20, 0), 2) AS lech_sma20_pct,
            CASE WHEN c.close_price > c.sma20 THEN 'Trên SMA20' ELSE 'Dưới SMA20' END AS trang_thai
        FROM calc c
        JOIN latest_dt l ON c.trading_date = l.max_dt
        WHERE c.cnt20 >= 20
        ORDER BY lech_sma20_pct DESC
        LIMIT 30
        """

    if code == "WEEKDAY_EFFECT":
        return f"""
        SELECT
            d.day_of_week AS thu_so,
            d.day_name AS ngay_trong_tuan,
            COUNT(DISTINCT t.trading_date) AS so_phien,
            ROUND(SUM(t.turnover_vnd) / 1e12, 2) AS gtgd_nghin_ty,
            ROUND(AVG(t.pct_change), 3) AS tb_tang_gia_pct,
            ROUND(SUM(fr.foreign_net_value_vnd) / 1e9, 2) AS rong_ngoai_ty
        FROM fact_daily_trading t
        JOIN fact_foreign_trading fr ON t.trading_date = fr.trading_date AND t.ticker = fr.ticker
        JOIN dim_date d ON t.trading_date = d.full_date
        JOIN dim_company c ON t.ticker = c.ticker
        JOIN dim_sector s ON c.sector_id = s.sector_id
        {where_all}
        GROUP BY d.day_of_week, d.day_name
        ORDER BY d.day_of_week ASC
        LIMIT 7
        """

    if code == "TURNOVER_VELOCITY":
        return f"""
        SELECT
            c.ticker AS ma_cp,
            s.sector_name_vn AS nganh,
            ROUND(c.listed_shares_million, 1) AS cp_luu_hanh_trieu,
            ROUND(SUM(t.volume) / 1e6, 2) AS kl_giao_dich_trieu,
            ROUND((SUM(t.volume) / 1e6) * 100.0 / NULLIF(c.listed_shares_million, 0), 2) AS vong_quay_pct,
            ROUND(SUM(t.turnover_vnd) / 1e12, 2) AS gtgd_nghin_ty
        FROM fact_daily_trading t
        JOIN dim_date d ON t.trading_date = d.full_date
        JOIN dim_company c ON t.ticker = c.ticker
        JOIN dim_sector s ON c.sector_id = s.sector_id
        {where_all}
        GROUP BY c.ticker, s.sector_name_vn, c.listed_shares_million
        ORDER BY vong_quay_pct DESC
        LIMIT {e.limit}
        """

    if code == "TICKER_COMPARISON" and len(e.tickers) >= 2:
        tickers_in = ", ".join(f"'{_escape_sql_str(t)}'" for t in e.tickers[:8])
        q_clause = f"AND d.year_quarter = '{_escape_sql_str(e.quarter)}'" if e.quarter else ""
        fin_q_cond = _build_fin_quarter_condition(e.quarter, alias="fr")
        fin_q_sql = f"AND {fin_q_cond}" if fin_q_cond else ""
        return f"""
        WITH trade_scoped AS (
            SELECT
                t.ticker,
                s.sector_name_vn AS nganh,
                t.trading_date,
                t.close_price,
                t.turnover_vnd,
                fr.foreign_net_value_vnd,
                AVG(t.close_price) OVER (
                    PARTITION BY t.ticker ORDER BY t.trading_date ROWS BETWEEN 19 PRECEDING AND CURRENT ROW
                ) AS sma20,
                FIRST_VALUE(t.close_price) OVER (
                    PARTITION BY t.ticker ORDER BY t.trading_date ASC
                ) AS first_close,
                ROW_NUMBER() OVER (
                    PARTITION BY t.ticker ORDER BY t.trading_date DESC
                ) AS rn_last
            FROM fact_daily_trading t
            JOIN fact_foreign_trading fr ON t.trading_date = fr.trading_date AND t.ticker = fr.ticker
            JOIN dim_date d ON t.trading_date = d.full_date
            JOIN dim_company c ON t.ticker = c.ticker
            JOIN dim_sector s ON c.sector_id = s.sector_id
            WHERE c.ticker IN ({tickers_in}) {q_clause}
        ),
        trade_agg AS (
            SELECT
                ticker,
                MAX(nganh) AS nganh,
                ROUND(SUM(turnover_vnd) / 1e12, 2) AS gtgd_nghin_ty,
                ROUND(SUM(foreign_net_value_vnd) / 1e9, 2) AS rong_ngoai_ty,
                ROUND(MAX(CASE WHEN rn_last = 1 THEN close_price END), 2) AS gia_dong_cua,
                ROUND(
                    (MAX(CASE WHEN rn_last = 1 THEN close_price END) - MAX(first_close))
                    * 100.0 / NULLIF(MAX(first_close), 0),
                    2
                ) AS loi_suat_ky_pct,
                ROUND(
                    (MAX(CASE WHEN rn_last = 1 THEN close_price END) - MAX(CASE WHEN rn_last = 1 THEN sma20 END))
                    * 100.0 / NULLIF(MAX(CASE WHEN rn_last = 1 THEN sma20 END), 0),
                    2
                ) AS lech_sma20_pct
            FROM trade_scoped
            GROUP BY ticker
        ),
        latest_fin AS (
            SELECT
                fr.ticker,
                fr.pe_ratio,
                fr.pb_ratio,
                fr.roe_pct,
                ROW_NUMBER() OVER (PARTITION BY fr.ticker ORDER BY fr.fiscal_year DESC, fr.quarter DESC) AS rn
            FROM fact_financial_ratios fr
            WHERE fr.ticker IN ({tickers_in}) {fin_q_sql}
        )
        SELECT
            a.ticker AS ma_cp,
            a.nganh,
            a.gtgd_nghin_ty,
            a.rong_ngoai_ty,
            a.loi_suat_ky_pct,
            ROUND(f.pe_ratio, 2) AS pe,
            ROUND(f.pb_ratio, 2) AS pb,
            ROUND(f.roe_pct, 2) AS roe_pct,
            a.lech_sma20_pct
        FROM trade_agg a
        LEFT JOIN latest_fin f ON a.ticker = f.ticker AND f.rn = 1
        ORDER BY a.gtgd_nghin_ty DESC
        LIMIT 10
        """

    if code == "TICKER_PROFILE" and e.ticker:
        # Tra cứu đích danh 1 mã CP: chỉ giữ bộ lọc quý, bỏ sector/market_cap_tier để tránh trả về 0 dòng khi xung đột
        where_ticker_only = _build_where_clauses(
            quarter=e.quarter,
            ticker=e.ticker,
        )
        fin_q_cond = _build_fin_quarter_condition(e.quarter, alias="fr")
        fin_q_sql = f"AND {fin_q_cond}" if fin_q_cond else ""
        tk_esc = _escape_sql_str(e.ticker.upper())
        return f"""
        WITH scoped_days AS (
            SELECT
                t.trading_date,
                d.year_month,
                t.close_price,
                t.high_price,
                t.low_price,
                t.turnover_vnd,
                fr.foreign_net_value_vnd,
                FIRST_VALUE(t.close_price) OVER (ORDER BY t.trading_date ASC) AS first_close,
                FIRST_VALUE(t.close_price) OVER (ORDER BY t.trading_date DESC) AS last_close
            FROM fact_daily_trading t
            JOIN fact_foreign_trading fr ON t.trading_date = fr.trading_date AND t.ticker = fr.ticker
            JOIN dim_date d ON t.trading_date = d.full_date
            JOIN dim_company c ON t.ticker = c.ticker
            JOIN dim_sector s ON c.sector_id = s.sector_id
            {where_ticker_only}
        ),
        overall AS (
            SELECT
                ROUND(SUM(turnover_vnd) / 1e12, 2) AS exact_total_gtgd,
                ROUND(SUM(foreign_net_value_vnd) / 1e9, 2) AS exact_total_foreign,
                ROUND(MAX(last_close), 2) AS last_close_price,
                ROUND((MAX(last_close) - MAX(first_close)) * 100.0 / NULLIF(MAX(first_close), 0), 2) AS period_return_pct
            FROM scoped_days
        ),
        latest_fin AS (
            SELECT
                CAST(fr.fiscal_year AS VARCHAR) || '-' || fr.quarter AS ky_bctc,
                ROUND(fr.pe_ratio, 2) AS pe,
                ROUND(fr.pb_ratio, 2) AS pb,
                ROUND(fr.roe_pct, 2) AS roe_pct,
                ROW_NUMBER() OVER (ORDER BY fr.fiscal_year DESC, fr.quarter DESC) AS rn
            FROM fact_financial_ratios fr
            WHERE fr.ticker = '{tk_esc}' {fin_q_sql}
        ),
        monthly AS (
            SELECT
                year_month AS thang,
                COUNT(*) AS so_phien,
                ROUND(AVG(close_price), 2) AS gia_tb,
                ROUND(MAX(high_price), 2) AS gia_cao_nhat,
                ROUND(MIN(low_price), 2) AS gia_thap_nhat,
                ROUND(SUM(turnover_vnd) / 1e12, 2) AS gtgd_nghin_ty,
                ROUND(SUM(foreign_net_value_vnd) / 1e9, 2) AS rong_ngoai_ty
            FROM scoped_days
            GROUP BY year_month
        )
        SELECT
            m.thang,
            m.so_phien,
            m.gia_tb,
            m.gia_cao_nhat,
            m.gia_thap_nhat,
            m.gtgd_nghin_ty,
            m.rong_ngoai_ty,
            o.exact_total_gtgd AS _exact_total_gtgd,
            o.exact_total_foreign AS _exact_total_foreign,
            o.last_close_price AS _last_close_price,
            o.period_return_pct AS _period_return_pct,
            f.pe AS _pe,
            f.pb AS _pb,
            f.roe_pct AS _roe_pct,
            f.ky_bctc AS _ky_bctc
        FROM monthly m
        CROSS JOIN overall o
        LEFT JOIN latest_fin f ON f.rn = 1
        ORDER BY m.thang ASC
        LIMIT 24
        """

    # Mặc định: TOP_TURNOVER (Top N thanh khoản)
    order_dir = "ASC" if e.sort_order == "ASC" else "DESC"
    return f"""
    WITH agg AS (
        SELECT
            c.ticker AS ma_cp,
            s.sector_name_vn AS nganh,
            SUM(t.turnover_vnd) AS raw_turnover,
            ROUND(SUM(t.turnover_vnd) / 1e12, 2) AS gtgd_nghin_ty,
            ROUND(SUM(t.volume) / 1e6, 2) AS kl_trieu_cp,
            ROUND(SUM(fr.foreign_net_value_vnd) / 1e9, 2) AS rong_ngoai_ty,
            ROUND(AVG(t.pct_change), 3) AS tb_ngay_pct
        FROM fact_daily_trading t
        JOIN fact_foreign_trading fr ON t.trading_date = fr.trading_date AND t.ticker = fr.ticker
        JOIN dim_date d ON t.trading_date = d.full_date
        JOIN dim_company c ON t.ticker = c.ticker
        JOIN dim_sector s ON c.sector_id = s.sector_id
        {where_all}
        GROUP BY c.ticker, s.sector_name_vn
    )
    SELECT
        ma_cp,
        nganh,
        gtgd_nghin_ty,
        ROUND(raw_turnover * 100.0 / NULLIF(SUM(raw_turnover) OVER (), 0), 2) AS ty_trong_pct,
        kl_trieu_cp,
        rong_ngoai_ty
    FROM agg
    ORDER BY raw_turnover {order_dir}
    LIMIT {e.limit}
    """
