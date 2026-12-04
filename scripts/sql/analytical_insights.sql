-- ====================================================================
-- VIETNAM EQUITY INTELLIGENCE ANALYTICS - BỘ TRUY VẤN SQL PHÂN TÍCH CHUYÊN SÂU
-- 10 Truy vấn phức hợp (CTEs, Window Functions, Ranking, Pareto, Quartiles)
-- Tương thích 100% với DuckDB & PostgreSQL
-- ====================================================================

-- --------------------------------------------------------------------
-- QUERY 1: TỔNG QUAN THANH KHOẢN TOÀN THỊ TRƯỜNG THEO THÁNG (LIÊN NĂM)
-- Đo lường biến động thanh khoản bình quân phiên, tổng GTGD và số phiên giao dịch
-- --------------------------------------------------------------------
SELECT 
    d.year_month,
    d.year_quarter,
    COUNT(DISTINCT f.trading_date) AS trading_days,
    ROUND(SUM(f.turnover_vnd) / 1e12, 2) AS total_turnover_trillion_vnd,
    ROUND(AVG(daily_agg.day_turnover) / 1e12, 2) AS avg_daily_turnover_trillion_vnd,
    ROUND(SUM(f.volume) / 1e6, 2) AS total_volume_million_shares
FROM fact_daily_trading f
JOIN dim_date d ON f.trading_date = d.full_date
JOIN (
    SELECT trading_date, SUM(turnover_vnd) AS day_turnover
    FROM fact_daily_trading
    GROUP BY trading_date
) daily_agg ON f.trading_date = daily_agg.trading_date
GROUP BY d.year_month, d.year_quarter
ORDER BY d.year_month;


-- --------------------------------------------------------------------
-- QUERY 2: XẾP HẠNG TOP 10 CỔ PHIẾU HÚT THANH KHOẢN NHẤT & PHÂN TÍCH PARETO
-- Ứng dụng Window Functions: SUM OVER, DENSE_RANK, Tỷ trọng đóng góp lũy kế (%)
-- --------------------------------------------------------------------
WITH stock_turnover AS (
    SELECT 
        f.ticker,
        c.company_name,
        s.sector_name_vn,
        ROUND(SUM(f.turnover_vnd) / 1e12, 2) AS total_turnover_trillion_vnd,
        ROUND(SUM(f.volume) / 1e6, 2) AS total_volume_million_shares
    FROM fact_daily_trading f
    JOIN dim_company c ON f.ticker = c.ticker
    JOIN dim_sector s ON c.sector_id = s.sector_id
    GROUP BY f.ticker, c.company_name, s.sector_name_vn
),
ranked_stock AS (
    SELECT 
        *,
        DENSE_RANK() OVER (ORDER BY total_turnover_trillion_vnd DESC) AS rank_turnover,
        ROUND(total_turnover_trillion_vnd / SUM(total_turnover_trillion_vnd) OVER () * 100, 2) AS pct_contribution,
        ROUND(SUM(total_turnover_trillion_vnd) OVER (
            ORDER BY total_turnover_trillion_vnd DESC 
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ) / SUM(total_turnover_trillion_vnd) OVER () * 100, 2) AS cumulative_pct
    FROM stock_turnover
)
SELECT * 
FROM ranked_stock 
WHERE rank_turnover <= 10
ORDER BY rank_turnover;


-- --------------------------------------------------------------------
-- QUERY 3: DÒNG TIỀN KHỐI NGOẠI LŨY KẾ TOÀN THỊ TRƯỜNG THEO THÁNG
-- Tính toán vị thế mua ròng / bán ròng tích lũy (Running Total Net Flow)
-- --------------------------------------------------------------------
WITH monthly_foreign AS (
    SELECT 
        d.year_month,
        ROUND(SUM(f.foreign_buy_value_vnd) / 1e12, 2) AS buy_trillion_vnd,
        ROUND(SUM(f.foreign_sell_value_vnd) / 1e12, 2) AS sell_trillion_vnd,
        ROUND(SUM(f.foreign_net_value_vnd) / 1e12, 2) AS net_trillion_vnd
    FROM fact_foreign_trading f
    JOIN dim_date d ON f.trading_date = d.full_date
    GROUP BY d.year_month
)
SELECT 
    year_month,
    buy_trillion_vnd,
    sell_trillion_vnd,
    net_trillion_vnd,
    ROUND(SUM(net_trillion_vnd) OVER (ORDER BY year_month ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW), 2) AS cumulative_net_flow_trillion_vnd
FROM monthly_foreign
ORDER BY year_month;


-- --------------------------------------------------------------------
-- QUERY 4: LUÂN CHUYỂN DÒNG TIỀN THEO PHÂN NGÀNH ICB (SECTOR ROTATION)
-- Ma trận so sánh Tỷ trọng Thanh khoản vs Vị thế Khối ngoại theo từng nhóm ngành
-- --------------------------------------------------------------------
WITH sector_metrics AS (
    SELECT 
        s.sector_name_vn,
        s.icb_level_1,
        COUNT(DISTINCT c.ticker) AS num_stocks,
        ROUND(SUM(d.turnover_vnd) / 1e12, 2) AS sector_turnover_trillion,
        ROUND(SUM(f.foreign_net_value_vnd) / 1e12, 2) AS sector_foreign_net_trillion
    FROM dim_sector s
    JOIN dim_company c ON s.sector_id = c.sector_id
    JOIN fact_daily_trading d ON c.ticker = d.ticker
    JOIN fact_foreign_trading f ON d.trading_date = f.trading_date AND d.ticker = f.ticker
    GROUP BY s.sector_name_vn, s.icb_level_1
)
SELECT 
    sector_name_vn,
    icb_level_1,
    num_stocks,
    sector_turnover_trillion,
    ROUND(sector_turnover_trillion / SUM(sector_turnover_trillion) OVER () * 100, 2) AS pct_market_turnover,
    sector_foreign_net_trillion,
    CASE 
        WHEN sector_foreign_net_trillion > 0 THEN 'Mua ròng rực rỡ'
        WHEN sector_foreign_net_trillion BETWEEN -5.0 AND 0 THEN 'Bán ròng nhẹ'
        ELSE 'Bán ròng quyết liệt'
    END AS foreign_flow_status
FROM sector_metrics
ORDER BY sector_turnover_trillion DESC;


-- --------------------------------------------------------------------
-- QUERY 5: TÍNH ĐƯỜNG TRUNG BÌNH ĐỘNG SMA 20 PHIÊN & ĐỘ LỆCH GIÁ
-- Kỹ thuật phân tích kỹ thuật xu hướng bằng Window Functions ROWS PRECEDING
-- --------------------------------------------------------------------
WITH price_sma AS (
    SELECT 
        trading_date,
        ticker,
        close_price,
        ROUND(AVG(close_price) OVER (
            PARTITION BY ticker 
            ORDER BY trading_date 
            ROWS BETWEEN 19 PRECEDING AND CURRENT ROW
        ), 2) AS sma_20,
        ROW_NUMBER() OVER (PARTITION BY ticker ORDER BY trading_date) AS day_index
    FROM fact_daily_trading
)
SELECT 
    trading_date,
    ticker,
    close_price,
    sma_20,
    ROUND((close_price - sma_20) / sma_20 * 100, 2) AS price_sma_divergence_pct
FROM price_sma
WHERE day_index >= 20
  AND trading_date = (SELECT MAX(trading_date) FROM fact_daily_trading)
ORDER BY price_sma_divergence_pct DESC;


-- --------------------------------------------------------------------
-- QUERY 6: TỶ LỆ ÁP LỰC MUA CHỦ ĐỘNG (ORDER FLOW BUY RATIO)
-- Tỷ lệ Mua chủ động > 50% phản ánh dòng tiền phe mua áp đảo
-- --------------------------------------------------------------------
SELECT 
    f.ticker,
    c.company_name,
    SUM(f.active_buy_volume) AS total_buy_vol,
    SUM(f.active_sell_volume) AS total_sell_vol,
    SUM(f.volume) AS total_vol,
    ROUND(SUM(f.active_buy_volume) * 100.0 / NULLIF(SUM(f.active_buy_volume + f.active_sell_volume), 0), 2) AS active_buy_ratio_pct,
    CASE 
        WHEN SUM(f.active_buy_volume) * 100.0 / NULLIF(SUM(f.active_buy_volume + f.active_sell_volume), 0) >= 55.0 THEN 'Lực mua gom áp đảo'
        WHEN SUM(f.active_buy_volume) * 100.0 / NULLIF(SUM(f.active_buy_volume + f.active_sell_volume), 0) <= 45.0 THEN 'Áp lực bán tháo chi phối'
        ELSE 'Trạng thái cân bằng'
    END AS flow_sentiment
FROM fact_daily_trading f
JOIN dim_company c ON f.ticker = c.ticker
GROUP BY f.ticker, c.company_name
ORDER BY active_buy_ratio_pct DESC;


-- --------------------------------------------------------------------
-- QUERY 7: MA TRẬN ĐỊNH GIÁ & HIỆU QUẢ SINH LỜI (P/E VS ROE TỨ PHÂN VỊ)
-- Phân loại cổ phiếu: Hạt nhân Tăng trưởng, Định giá Hời, Cần cảnh giác
-- --------------------------------------------------------------------
WITH latest_period AS (
    SELECT fiscal_year, quarter
    FROM fact_financial_ratios
    ORDER BY fiscal_year DESC, quarter DESC
    LIMIT 1
),
fin_latest AS (
    SELECT 
        f.fiscal_year,
        f.quarter,
        f.ticker,
        c.company_name,
        s.sector_name_vn,
        f.pe_ratio,
        f.pb_ratio,
        f.roe_pct,
        f.market_cap_billion_vnd,
        NTILE(4) OVER (ORDER BY f.roe_pct DESC) AS roe_quartile,
        NTILE(4) OVER (ORDER BY f.pe_ratio ASC) AS pe_quartile
    FROM fact_financial_ratios f
    JOIN latest_period lp ON f.fiscal_year = lp.fiscal_year AND f.quarter = lp.quarter
    JOIN dim_company c ON f.ticker = c.ticker
    JOIN dim_sector s ON c.sector_id = s.sector_id
    WHERE f.pe_ratio > 0
)
SELECT 
    fiscal_year,
    quarter,
    ticker,
    company_name,
    sector_name_vn,
    pe_ratio,
    roe_pct,
    pb_ratio,
    market_cap_billion_vnd,
    CASE 
        WHEN roe_quartile = 1 AND pe_quartile IN (1, 2) THEN 'Ngôi Sao Tăng Trưởng Giá Rẻ (Value Champions)'
        WHEN roe_quartile = 1 AND pe_quartile IN (3, 4) THEN 'Chất Lượng Thặng Dư (Premium Growth)'
        WHEN roe_quartile IN (3, 4) AND pe_quartile IN (1, 2) THEN 'Bẫy Giá Rẻ (Value Trap)'
        ELSE 'Trung Bình Ngành'
    END AS strategic_matrix_quadrant
FROM fin_latest
ORDER BY roe_pct DESC;


-- --------------------------------------------------------------------
-- QUERY 8: TOP 5 MÃ ĐƯỢC KHỐI NGOẠI GOM MẠNH NHẤT VS TOP 5 BÁN RÒNG MẠNH NHẤT
-- --------------------------------------------------------------------
WITH foreign_stock_net AS (
    SELECT 
        f.ticker,
        c.company_name,
        s.sector_name_vn,
        ROUND(SUM(f.foreign_net_value_vnd) / 1e12, 2) AS foreign_net_trillion_vnd,
        ROUND(SUM(f.foreign_buy_value_vnd) / 1e12, 2) AS foreign_buy_trillion_vnd,
        ROUND(SUM(f.foreign_sell_value_vnd) / 1e12, 2) AS foreign_sell_trillion_vnd
    FROM fact_foreign_trading f
    JOIN dim_company c ON f.ticker = c.ticker
    JOIN dim_sector s ON c.sector_id = s.sector_id
    GROUP BY f.ticker, c.company_name, s.sector_name_vn
)
(
    SELECT 'TOP 5 GOM MUA RÒNG' AS category, *
    FROM foreign_stock_net
    ORDER BY foreign_net_trillion_vnd DESC
    LIMIT 5
)
UNION ALL
(
    SELECT 'TOP 5 BỊ BÁN RÒNG NHẤT' AS category, *
    FROM foreign_stock_net
    ORDER BY foreign_net_trillion_vnd ASC
    LIMIT 5
);


-- ====================================================================
-- PHẦN II: 4 TRUY VẤN PHÂN TÍCH ĐỘT PHÁ (BREAKTHROUGH ANALYTICS)
-- ====================================================================

-- --------------------------------------------------------------------
-- QUERY 9: NHẬN DIỆN PHIÊN DỊ BIỆT DÒNG TIỀN (+2 SIGMA VOLUME SPIKES)
-- Phát hiện các phiên thanh khoản đột biến lịch sử (Z-Score >= +2.0)
-- --------------------------------------------------------------------
WITH daily_stats AS (
    SELECT 
        AVG(turnover_vnd) AS mean_turnover,
        STDDEV(turnover_vnd) AS std_turnover
    FROM fact_daily_trading
),
spikes AS (
    SELECT 
        f.trading_date,
        f.ticker,
        c.company_name,
        s.sector_name_vn,
        ROUND(f.turnover_vnd / 1e9, 2) AS turnover_billion,
        ROUND(f.volume / 1e6, 2) AS volume_million,
        f.pct_change,
        ROUND((f.turnover_vnd - s_stat.mean_turnover) / s_stat.std_turnover, 2) AS z_score_turnover
    FROM fact_daily_trading f
    CROSS JOIN daily_stats s_stat
    JOIN dim_company c ON f.ticker = c.ticker
    JOIN dim_sector s ON c.sector_id = s.sector_id
    WHERE (f.turnover_vnd - s_stat.mean_turnover) / s_stat.std_turnover >= 2.0
)
SELECT * FROM spikes 
ORDER BY z_score_turnover DESC 
LIMIT 10;


-- --------------------------------------------------------------------
-- QUERY 10: BIÊN ĐỘ DAO ĐỘNG TRONG PHIÊN (INTRADAY SPREAD & RỦI RO KÉO - XẢ)
-- Đo lường mức độ biến động giá trong ngày làm việc
-- --------------------------------------------------------------------
WITH intraday_spread AS (
    SELECT 
        f.ticker,
        c.company_name,
        s.sector_name_vn,
        ROUND(AVG((f.high_price - f.low_price) * 100.0 / NULLIF(f.reference_price, 0)), 2) AS avg_intraday_spread_pct,
        ROUND(MAX((f.high_price - f.low_price) * 100.0 / NULLIF(f.reference_price, 0)), 2) AS max_intraday_spread_pct,
        ROUND(AVG(ABS(f.pct_change)), 2) AS avg_abs_daily_change_pct
    FROM fact_daily_trading f
    JOIN dim_company c ON f.ticker = c.ticker
    JOIN dim_sector s ON c.sector_id = s.sector_id
    GROUP BY f.ticker, c.company_name, s.sector_name_vn
)
SELECT * FROM intraday_spread 
ORDER BY avg_intraday_spread_pct DESC;


-- --------------------------------------------------------------------
-- QUERY 11: ĐỘ TRỄ TÁC ĐỘNG CỦA DÒNG TIỀN KHỐI NGOẠI (T+1, T+2 LAG)
-- Ứng dụng LEAD() phân tích quán tính giá sau khi ngoại mua/bán ròng mạnh
-- --------------------------------------------------------------------
WITH daily_lead AS (
    SELECT 
        f.ticker,
        f.trading_date,
        f.pct_change AS return_t0,
        LEAD(f.pct_change, 1) OVER (PARTITION BY f.ticker ORDER BY f.trading_date) AS return_t1,
        LEAD(f.pct_change, 2) OVER (PARTITION BY f.ticker ORDER BY f.trading_date) AS return_t2,
        fr.foreign_net_value_vnd
    FROM fact_daily_trading f
    JOIN fact_foreign_trading fr ON f.trading_date = fr.trading_date AND f.ticker = fr.ticker
)
SELECT 
    CASE 
        WHEN foreign_net_value_vnd > 10e9 THEN 'Ngoại Mua Ròng Mạnh (>10 tỷ)'
        WHEN foreign_net_value_vnd < -10e9 THEN 'Ngoại Bán Ròng Mạnh (<-10 tỷ)'
        ELSE 'Ngoại Giao Dịch Trung Tính'
    END AS foreign_flow_tier,
    COUNT(*) AS sample_size,
    ROUND(AVG(return_t0)::numeric, 3) AS avg_return_t0_pct,
    ROUND(AVG(return_t1)::numeric, 3) AS avg_return_t1_pct,
    ROUND(AVG(return_t2)::numeric, 3) AS avg_return_t2_pct
FROM daily_lead
GROUP BY foreign_flow_tier
ORDER BY avg_return_t0_pct DESC;


-- --------------------------------------------------------------------
-- QUERY 12: TÍN HIỆU PHÂN KỲ GIÁ VÀ KHỐI LƯỢNG (PRICE-VOLUME DIVERGENCE)
-- Nhận diện 4 mẫu hình VSA: Breakout, Distribution Climax, Bull Trap, No Supply
-- --------------------------------------------------------------------
WITH pv_divergence AS (
    SELECT 
        f.trading_date,
        f.ticker,
        c.company_name,
        s.sector_name_vn,
        f.pct_change,
        f.volume,
        AVG(f.volume) OVER (
            PARTITION BY f.ticker 
            ORDER BY f.trading_date 
            ROWS BETWEEN 19 PRECEDING AND 1 PRECEDING
        ) AS avg_vol_20
    FROM fact_daily_trading f
    JOIN dim_company c ON f.ticker = c.ticker
    JOIN dim_sector s ON c.sector_id = s.sector_id
),
flagged AS (
    SELECT 
        trading_date,
        ticker,
        company_name,
        sector_name_vn,
        pct_change,
        volume,
        ROUND(avg_vol_20::numeric, 0) AS avg_vol_20,
        CASE 
            WHEN pct_change <= -2.0 AND volume >= 1.5 * avg_vol_20 THEN 'Xả Hàng Mạnh (Distribution Climax)'
            WHEN pct_change >= 2.0 AND volume >= 1.5 * avg_vol_20 THEN 'Bùng Nổ Gom Hàng (Breakout Volume)'
            WHEN pct_change >= 2.0 AND volume <= 0.7 * avg_vol_20 THEN 'Tăng Kéo Xả Ảo (Low Vol Bull Trap)'
            WHEN pct_change <= -2.0 AND volume <= 0.7 * avg_vol_20 THEN 'Tiết Cung / Cạn Cung (No Supply Pullback)'
            ELSE 'Bình Thường'
        END AS divergence_signal
    FROM pv_divergence
    WHERE avg_vol_20 IS NOT NULL
)
SELECT 
    divergence_signal, 
    COUNT(*) AS occurrences,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 2) AS pct_share
FROM flagged
GROUP BY divergence_signal
ORDER BY occurrences DESC;


-- ====================================================================
-- PHẦN III: 5 TRUY VẤN BỔ TRỢ ĐỊNH LƯỢNG NÂNG CAO (EXECUTIVE ADD-ONS)
-- ====================================================================

-- --------------------------------------------------------------------
-- QUERY 13: HIỆU ỨNG MÙA VỤ THEO NGÀY TRONG TUẦN (DAY-OF-WEEK SEASONALITY)
-- Phân tích tỷ suất sinh lời và dòng tiền theo Thứ Hai - Thứ Sáu
-- --------------------------------------------------------------------
SELECT 
    d.day_name,
    d.day_of_week,
    COUNT(DISTINCT f.trading_date) AS num_sessions,
    ROUND(SUM(f.turnover_vnd)::numeric / 1e12, 2) AS total_turnover_trillion,
    ROUND(AVG(day_turnover.total_turnover)::numeric / 1e12, 2) AS avg_daily_turnover_trillion,
    ROUND(AVG(f.pct_change)::numeric, 3) AS avg_return_pct,
    ROUND(SUM(fr.foreign_net_value_vnd)::numeric / 1e9, 2) AS foreign_net_billion
FROM fact_daily_trading f
JOIN dim_date d ON f.trading_date = d.full_date
JOIN fact_foreign_trading fr ON f.trading_date = fr.trading_date AND f.ticker = fr.ticker
JOIN (
    SELECT trading_date, SUM(turnover_vnd) AS total_turnover
    FROM fact_daily_trading
    GROUP BY trading_date
) day_turnover ON f.trading_date = day_turnover.trading_date
GROUP BY d.day_name, d.day_of_week
ORDER BY d.day_of_week;


-- --------------------------------------------------------------------
-- QUERY 14: TỐC ĐỘ VÒNG QUAY CỔ PHIẾU (TURNOVER VELOCITY = VOL / LISTED SHARES)
-- Đo lường mức độ sang tay và tính đầu cơ cổ phiếu
-- --------------------------------------------------------------------
SELECT 
    c.ticker,
    c.company_name,
    s.sector_name_vn,
    c.listed_shares_million,
    ROUND(SUM(f.volume)::numeric / 1e6, 2) AS total_traded_vol_million,
    ROUND((SUM(f.volume)::numeric / 1e6) / NULLIF(c.listed_shares_million, 0) * 100, 2) AS turnover_velocity_pct,
    ROUND(SUM(f.turnover_vnd)::numeric / 1e12, 2) AS turnover_trillion
FROM fact_daily_trading f
JOIN dim_company c ON f.ticker = c.ticker
JOIN dim_sector s ON c.sector_id = s.sector_id
GROUP BY c.ticker, c.company_name, s.sector_name_vn, c.listed_shares_million
ORDER BY turnover_velocity_pct DESC;


-- --------------------------------------------------------------------
-- QUERY 15: TỶ LỆ PHIÊN THẮNG / THUA & ĐỘ ỔN ĐỊNH DÀI HẠN (WIN-LOSS RATIO)
-- Đếm số phiên tăng, giảm, đứng giá của 30 mã VN30
-- --------------------------------------------------------------------
SELECT 
    f.ticker,
    c.company_name,
    s.sector_name_vn,
    COUNT(*) AS total_sessions,
    COUNT(CASE WHEN f.pct_change > 0 THEN 1 END) AS green_days,
    COUNT(CASE WHEN f.pct_change < 0 THEN 1 END) AS red_days,
    COUNT(CASE WHEN f.pct_change = 0 THEN 1 END) AS yellow_days,
    ROUND(COUNT(CASE WHEN f.pct_change > 0 THEN 1 END) * 100.0 / COUNT(*), 2) AS win_rate_pct,
    ROUND(AVG(f.pct_change)::numeric, 3) AS avg_daily_pct,
    ROUND(STDDEV(f.pct_change)::numeric, 3) AS volatility_pct
FROM fact_daily_trading f
JOIN dim_company c ON f.ticker = c.ticker
JOIN dim_sector s ON c.sector_id = s.sector_id
GROUP BY f.ticker, c.company_name, s.sector_name_vn
ORDER BY win_rate_pct DESC;


-- --------------------------------------------------------------------
-- QUERY 16: GIA TỐC TĂNG TRƯỞNG LỢI NHUẬN QUÝ (QOQ EARNINGS MOMENTUM)
-- So sánh lợi nhuận sau thuế kỳ BCTC mới nhất so với kỳ liền trước (QoQ)
-- --------------------------------------------------------------------
WITH ranked_fin AS (
    SELECT 
        ticker,
        fiscal_year,
        quarter,
        fiscal_year || '-' || quarter AS period_label,
        net_profit_billion_vnd,
        LAG(net_profit_billion_vnd) OVER (PARTITION BY ticker ORDER BY fiscal_year, quarter) AS prev_qtr_profit,
        ROW_NUMBER() OVER (PARTITION BY ticker ORDER BY fiscal_year DESC, quarter DESC) AS rn
    FROM fact_financial_ratios
)
SELECT 
    r.period_label AS latest_period,
    r.ticker,
    c.company_name,
    s.sector_name_vn,
    ROUND(r.prev_qtr_profit::numeric, 2) AS prev_qtr_profit_billion,
    ROUND(r.net_profit_billion_vnd::numeric, 2) AS latest_qtr_profit_billion,
    ROUND((r.net_profit_billion_vnd - r.prev_qtr_profit) * 100.0 / NULLIF(ABS(r.prev_qtr_profit), 0), 2) AS profit_growth_qoq_pct
FROM ranked_fin r
JOIN dim_company c ON r.ticker = c.ticker
JOIN dim_sector s ON c.sector_id = s.sector_id
WHERE r.rn = 1
ORDER BY profit_growth_qoq_pct DESC;


-- --------------------------------------------------------------------
-- QUERY 17: PHÂN TÍCH HÀNH VI TÂM LÝ MỞ CỬA ATO GAP
-- Đo lường tần suất Gap Up / Gap Down và biên độ mở cửa
-- --------------------------------------------------------------------
WITH gap_data AS (
    SELECT 
        ticker,
        trading_date,
        open_price,
        reference_price,
        ROUND((open_price - reference_price) * 100.0 / NULLIF(reference_price, 0), 2) AS gap_pct,
        CASE 
            WHEN open_price > reference_price THEN 'Gap Up'
            WHEN open_price < reference_price THEN 'Gap Down'
            ELSE 'No Gap'
        END AS gap_type
    FROM fact_daily_trading
)
SELECT 
    gap_type,
    COUNT(*) AS total_cases,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER(), 2) AS pct_cases,
    ROUND(AVG(ABS(gap_pct))::numeric, 2) AS avg_gap_size_pct
FROM gap_data
GROUP BY gap_type
ORDER BY total_cases DESC;

