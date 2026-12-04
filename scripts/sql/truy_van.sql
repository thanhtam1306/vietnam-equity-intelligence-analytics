-- BÀI TOÁN 1.1: TOP 10 CỔ PHIẾU HÚT THANH KHOẢN NHẤT NĂM 2024 & TỶ TRỌNG % VN30
WITH
stock_summary as (
	SELECT
		f.ticker,
		c.company_name,
		s.sector_name_vn,
		sum(f.turnover_vnd) as total_turnover,
		sum(f.volume) as total_volume
	from fact_daily_trading f
	join dim_company c on f.ticker = c.ticker
	join dim_sector s on c.sector_id = s.sector_id
	WHERE
		f.trading_date >= '2024-01-01' and f.trading_date <= '2024-12-31'
	group BY
		f.ticker,
		c.company_name,
		s.sector_name_vn
),

ranking_and_pct as (
	select 
		ticker,
		company_name,
		sector_name_vn,
		dense_rank() over(
			order by total_turnover DESC
		) as rank_turnover,

		ROUND(cast(total_turnover as numeric) / 1e12, 2) as turnover_trillion_vnd,
		round(cast(total_volume as numeric) / 1e6, 2) as volume_million_shares,
		round(cast(total_turnover as numeric)/ sum(total_turnover) OVER() * 100, 2) as pct_contribution
	from stock_summary
)

select 
	rank_turnover,
	ticker,
	company_name,
	sector_name_vn,
	turnover_trillion_vnd,
	volume_million_shares,
	pct_contribution
from ranking_and_pct
WHERE rank_turnover <= 10
order by rank_turnover ASC;

-- BÀI TOÁN 1.2 - PHÂN TÍCH QUY LUẬT PARETO (80/20) & THANH KHOẢN LŨY KẾ
with 
pareto_summary as (
	select
		f.ticker,
		c.company_name,
		s.sector_name_vn,
		sum(f.turnover_vnd) as total_turnover,
		sum(f.volume) as total_volume
	FROM fact_daily_trading f
	join dim_company c on f.ticker = c.ticker
	join dim_sector s on c.sector_id = s.sector_id
	WHERE f.trading_date >= '2024-01-01' and f.trading_date <= '2024-12-31'
	group by
		f.ticker,
		c.company_name,
		s.sector_name_vn
),

ranking_and_pct as (
	select
		ticker,
		company_name,
		sector_name_vn,
		dense_rank() over(
			order by total_turnover DESC
		) as rank_turnover,
		round(cast(total_turnover as numeric) / 1e12, 2) as turnover_trillion_vnd,
		round(cast(total_volume as numeric) / 1e6, 2) as volume_million_shares,
		round(cast(total_turnover as numeric) / sum(total_turnover) over() * 100, 2) as pct_contribution,
		round(sum(total_turnover) over(order by total_turnover desc ROWS between unbounded preceding and current row) / sum(total_turnover) over() * 100, 2) as cumulative_pct
	from pareto_summary
)
SELECT
	rank_turnover,
	ticker,
	company_name,
	sector_name_vn,
	turnover_trillion_vnd,
	volume_million_shares,
	pct_contribution,
	cumulative_pct,
	case
		when cumulative_pct <= 70 then 'Top 70% Liquidity'
		when cumulative_pct <= 80 then 'Top 80% Liquidity (Pareto)'
		ELSE 'Long Tail (Bottom 20%)'
	end as pareto_tier
from ranking_and_pct
order by rank_turnover asc;

--BÀI TOÁN 2.1: XU HƯỚNG DÒNG TIỀN NGOẠI LŨY KẾ 12 THÁNG NĂM 2024
with 
monthly_foreign AS(
	select
		d.year,
		d.month,
		round(cast(sum(f.foreign_buy_value_vnd) as numeric) / 1e12, 2) as buy_trillion_vnd,
		round(cast(sum(f.foreign_sell_value_vnd) as numeric) / 1e12, 2) as sell_trillion_vnd,
		round(cast(sum(f.foreign_net_value_vnd) as numeric) / 1e12, 2) as net_trillion_vnd
	from fact_foreign_trading f
	join dim_date d on f.trading_date = d.full_date
	where d.year = 2024
	group by d.year, d.month
)

SELECT
	year,
	month,
	buy_trillion_vnd,
	sell_trillion_vnd,
	net_trillion_vnd,
	round(sum(net_trillion_vnd) OVER(order by year, month rows between unbounded preceding and current row), 2) as cumulative_net_flow_trillion_vnd
FROM monthly_foreign
ORDER by 
	month asc;

-- BÀI TOÁN 2.2: TOP 5 ĐƯỢC GOM RÒNG MẠNH NHẤT VS TOP 5 BỊ BÁN THÁO QUYẾT LIỆT NĂM 2024
with stock_foreign as(
	select
		f.ticker,
		c.company_name,
		s.sector_name_vn,
		round(cast(sum(f.foreign_buy_value_vnd) as numeric) / 1e12, 2) as buy_trillion_vnd,
		round(cast(sum(f.foreign_sell_value_vnd) as numeric) / 1e12, 2) as sell_trillion_vnd,
		round(cast(sum(f.foreign_net_value_vnd) as numeric) / 1e12, 2) as net_trillion_vnd
	from fact_foreign_trading f
	join dim_company c on f.ticker = c.ticker
	join dim_sector s on c.sector_id = s.sector_id
	where f.trading_date >= '2024-01-01' and f.trading_date <= '2024-12-31'
	group by f.ticker, c.company_name, s.sector_name_vn
),

ranked_foreign as (
	select
		ticker,
		company_name,
		sector_name_vn,
		buy_trillion_vnd,
		sell_trillion_vnd,
		net_trillion_vnd,
		row_number() over(order by net_trillion_vnd desc) as rank_buy,
		row_number() over(order by net_trillion_vnd asc) as rank_sell
	from stock_foreign
)

SELECT
	case
		when rank_buy <= 5 then 'Top 5 gom ròng'
		else 'Top 5 bán tháo'
	end as category,
	case 
		when rank_buy <=5 then rank_buy
		else rank_sell
	end as rank_position,
	ticker,
	company_name,
	sector_name_vn,
	buy_trillion_vnd,
	sell_trillion_vnd,
	net_trillion_vnd
from ranked_foreign
where rank_buy <= 5 or rank_sell <= 5
order by category DESC, rank_position ASC;

--BÀI 3.1: BẢN ĐỒ THANH KHOẢN & KHẨU VỊ NGOẠI TRÊN 9 NHÓM NGÀNH ICB
with sector_trading as (
	select
		s.sector_id,
		s.sector_name_vn,
		s.icb_level_1,
		count(DISTINCT c.ticker) as num_stocks,
		sum(d.turnover_vnd) as total_turnover
	from dim_sector s
	join dim_company c on s.sector_id = c.sector_id
	join fact_daily_trading d on c.ticker = d.ticker
	where d.trading_date >= '2024-01-01' and d.trading_date <= '2024-12-31'
	group by s.sector_id, s.sector_name_vn, s.icb_level_1
),

sector_foreign as (
	select
		c.sector_id,
		sum(f.foreign_buy_value_vnd) as foreign_buy_val,
		sum(f.foreign_sell_value_vnd) as foreign_sell_val,
		sum(f.foreign_net_value_vnd) as foreign_net_val
	from dim_company c
	join fact_foreign_trading f on c.ticker = f.ticker
	where f.trading_date >= '2024-01-01' and f.trading_date <= '2024-12-31'
	group by c.sector_id
)

SELECT
	t.sector_name_vn,
	t.icb_level_1,
	t.num_stocks,
	round(t.total_turnover::numeric / 1e12, 2) as turnover_trillion_vnd,
	round(t.total_turnover::numeric / sum(total_turnover) over() * 100, 2) as pct_market_turnover,
	round(f.foreign_buy_val::numeric / 1e12, 2) as foreign_buy_trillion,
	round(f.foreign_sell_val::numeric / 1e12, 2) as foreign_sell_trillion,
	round(f.foreign_net_val::numeric / 1e12, 2) as foreign_net_trillion,

	case
		when f.foreign_net_val > 0.05 * 1e12 then 'Gom mua ròng mạnh'
		when f.foreign_net_val > 0 then 'Mua ròng nhẹ'
		WHEN f.foreign_net_val < -0.05 * 1e12 THEN 'Bán Ròng Quyết Liệt'
        WHEN f.foreign_net_val < 0 THEN 'Bán Ròng Nhẹ'
       	ELSE 'Cân Bằng'
	end as foreign_flow_sentiment
from sector_trading t
join sector_foreign f on t.sector_id = f.sector_id
order by turnover_trillion_vnd desc;

--BÀI 3.2: DỊCH CHUYỂN TỶ TRỌNG THANH KHOẢN QUA 4 QUÝ NĂM 2024
with quarterly_sector as (
	select
		s.sector_name_vn,
		s.icb_level_1,
		d.quarter,
		sum(f.turnover_vnd) as sector_q_turnover
	from fact_daily_trading f
	join dim_date d on f.trading_date = d.full_date
	join dim_company c on f.ticker = c.ticker
	join dim_sector s on c.sector_id = s.sector_id
	where d.year = 2024
	group by s.sector_name_vn, s.icb_level_1, d.quarter
),

quarterly_totals as (
	select 
		quarter,
		sum(sector_q_turnover) as total_market_q_turnover
	from quarterly_sector
	group by quarter
),

sector_metrics AS (
	select
		qs.sector_name_vn,
		qs.icb_level_1,
		round(max(case when qs.quarter = '1' then qs.sector_q_turnover end) / 1e12, 2) as q1_turnover_trillion,
		round(max(case when qs.quarter = '1' then qs.sector_q_turnover end) * 100 / max(qt1.total_market_q_turnover), 2) as q1_pct,

		round(max(case when qs.quarter = '2' then qs.sector_q_turnover end) / 1e12, 2) as q2_turnover_trillion,
		round(max(case when qs.quarter = '2' then qs.sector_q_turnover end) * 100 / max(qt2.total_market_q_turnover), 2) as q2_pct,

		round(max(case when qs.quarter = '3' then qs.sector_q_turnover end) / 1e12, 2) as q3_turnover_trillion,
		round(max(case when qs.quarter = '3' then qs.sector_q_turnover end) * 100 / max(qt3.total_market_q_turnover), 2) as q3_pct,

		round(max(case when qs.quarter = '4' then qs.sector_q_turnover end) / 1e12, 2) as q4_turnover_trillion,
		round(max(case when qs.quarter = '4' then qs.sector_q_turnover end) * 100 / max(qt4.total_market_q_turnover), 2) as q4_pct

	from quarterly_sector qs
	LEFT JOIN quarterly_totals qt1 on qt1.quarter = '1'
	LEFT JOIN quarterly_totals qt2 ON qt2.quarter = '2'
    LEFT JOIN quarterly_totals qt3 ON qt3.quarter = '3'
    LEFT JOIN quarterly_totals qt4 ON qt4.quarter = '4'
    GROUP BY qs.sector_name_vn, qs.icb_level_1
)
select 
	sector_name_vn,
	icb_level_1,
	q1_turnover_trillion,
    q1_pct,
    q2_turnover_trillion,
    q2_pct,
    q3_turnover_trillion,
    q3_pct,
    q4_turnover_trillion,
    q4_pct,
	round(q4_pct - q1_pct, 2) as delta_pct_q4_vs_q1,
	case
		when (q4_pct - q1_pct) >= 0.3 then 'Tăng tỷ trọng mạnh (Inflow)'
		when (q4_pct - q1_pct) <= -0.3 then 'Hạ tỷ trọng rõ nét (Outflow)'
		else 'Ổn định / Đi ngang (Neutral)'
	end as rotation_trend
from sector_metrics
ORDER BY (q1_turnover_trillion + q2_turnover_trillion + q3_turnover_trillion + q4_turnover_trillion) DESC;


-- ====================================================================
-- CHUYÊN ĐỀ 4: ÁP LỰC LỆNH & XU HƯỚNG KỸ THUẬT (ORDER FLOW & MOMENTUM)
-- ====================================================================

-- BÀI 4.1: TỶ LỆ LỰC MUA CHỦ ĐỘNG (ACTIVE BUY RATIO) & ĐO LƯỜNG CUNG CẦU
SELECT 
    f.ticker,
    c.company_name,
    s.sector_name_vn,
    ROUND(SUM(f.active_buy_volume)::numeric / 1e6, 2) AS active_buy_vol_million,
    ROUND(SUM(f.active_sell_volume)::numeric / 1e6, 2) AS active_sell_vol_million,
    ROUND(SUM(f.volume)::numeric / 1e6, 2) AS total_vol_million,
    ROUND(SUM(f.active_buy_volume) * 100.0 / NULLIF(SUM(f.active_buy_volume + f.active_sell_volume), 0), 2) AS active_buy_ratio_pct,
    CASE 
        WHEN SUM(f.active_buy_volume) * 100.0 / NULLIF(SUM(f.active_buy_volume + f.active_sell_volume), 0) >= 55.0 THEN 'Lực mua gom áp đảo'
        WHEN SUM(f.active_buy_volume) * 100.0 / NULLIF(SUM(f.active_buy_volume + f.active_sell_volume), 0) <= 45.0 THEN 'Áp lực bán tháo chi phối'
        ELSE 'Trạng thái cân bằng'
    END AS flow_sentiment
FROM fact_daily_trading f
JOIN dim_company c ON f.ticker = c.ticker
JOIN dim_sector s ON c.sector_id = s.sector_id
GROUP BY f.ticker, c.company_name, s.sector_name_vn
ORDER BY active_buy_ratio_pct DESC;


-- BÀI 4.2: ĐƯỜNG TRUNG BÌNH ĐỘNG 20 PHIÊN (ROLLING SMA20) & ĐỘ LỆCH GIÁ CUỐI NĂM
WITH rolling_calc AS (
    SELECT 
        f.trading_date,
        f.ticker,
        c.company_name,
        s.sector_name_vn,
        f.close_price,
        AVG(f.close_price) OVER (
            PARTITION BY f.ticker 
            ORDER BY f.trading_date 
            ROWS BETWEEN 19 PRECEDING AND CURRENT ROW
        ) AS sma_20,
        ROW_NUMBER() OVER (
            PARTITION BY f.ticker 
            ORDER BY f.trading_date DESC
        ) AS rn
    FROM fact_daily_trading f
    JOIN dim_company c ON f.ticker = c.ticker
    JOIN dim_sector s ON c.sector_id = s.sector_id
)
SELECT 
    trading_date,
    ticker,
    company_name,
    sector_name_vn,
    ROUND(close_price, 2) AS close_price,
    ROUND(sma_20, 2) AS sma_20,
    ROUND((close_price - sma_20) * 100.0 / sma_20, 2) AS pct_diff_sma20,
    CASE 
        WHEN (close_price - sma_20) * 100.0 / sma_20 >= 3.0 THEN 'Tăng Mạnh Trên SMA20 (Bullish Momentum)'
        WHEN (close_price - sma_20) * 100.0 / sma_20 <= -3.0 THEN 'Thủng Sâu Dưới SMA20 (Bearish Pullback)'
        ELSE 'Tích Lũy Quanh SMA20 (Neutral Consolidation)'
    END AS technical_status
FROM rolling_calc
WHERE rn = 1
ORDER BY pct_diff_sma20 DESC;


-- ====================================================================
-- CHUYÊN ĐỀ 5: MA TRẬN ĐỊNH GIÁ & HIỆU QUẢ SINH LỜI (VALUATION MATRIX)
-- ====================================================================

-- BÀI 5.1: MA TRẬN TỨ PHÂN VỊ P/E VS ROE (QUARTILE SCREENING) - TÌM KIẾM VALUE CHAMPIONS
WITH fin_q4 AS (
    SELECT 
        f.ticker,
        c.company_name,
        s.sector_name_vn,
        f.pe_ratio,
        f.pb_ratio,
        f.roe_pct,
        ROUND(f.market_cap_billion_vnd::numeric / 1e3, 2) AS market_cap_trillion,
        NTILE(4) OVER (ORDER BY f.roe_pct DESC) AS roe_quartile,
        NTILE(4) OVER (ORDER BY f.pe_ratio ASC) AS pe_quartile
    FROM fact_financial_ratios f
    JOIN dim_company c ON f.ticker = c.ticker
    JOIN dim_sector s ON c.sector_id = s.sector_id
    WHERE f.quarter = 'Q4' AND f.fiscal_year = 2024
)
SELECT 
    ticker,
    company_name,
    sector_name_vn,
    pe_ratio,
    roe_pct,
    pb_ratio,
    market_cap_trillion,
    roe_quartile,
    pe_quartile,
    CASE 
        WHEN roe_quartile = 1 AND pe_quartile IN (1, 2) THEN 'Ngôi Sao Tăng Trưởng Giá Rẻ (Value Champions)'
        WHEN roe_quartile = 1 AND pe_quartile IN (3, 4) THEN 'Chất Lượng Thặng Dư (Premium Growth)'
        WHEN roe_quartile IN (3, 4) AND pe_quartile IN (1, 2) THEN 'Bẫy Giá Rẻ (Value Trap)'
        ELSE 'Trung Bình Ngành'
    END AS strategic_quadrant
FROM fin_q4
ORDER BY roe_pct DESC;


-- ====================================================================
-- PHẦN II: CÁC CHUYÊN ĐỀ PHÂN TÍCH ĐỘT PHÁ (BREAKTHROUGH ANALYTICS)
-- ====================================================================

-- ĐỘT PHÁ 1: NHẬN DIỆN PHIÊN DỊ BIỆT DÒNG TIỀN (+2 SIGMA VOLUME SPIKES)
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


-- ĐỘT PHÁ 2: PHÂN TÍCH RỦI RO "KÉO - XẢ" & BIÊN ĐỘ TRONG PHIÊN (INTRADAY SPREAD)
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


-- ĐỘT PHÁ 3: ĐỘ TRỄ TÁC ĐỘNG CỦA DÒNG TIỀN KHỐI NGOẠI (T+1, T+2 LAG)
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


-- ĐỘT PHÁ 4: TÍN HIỆU PHÂN KỲ GIÁ VÀ KHỐI LƯỢNG (PRICE-VOLUME DIVERGENCE)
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
-- PHẦN III: PHẦN BỔ TRỢ ĐỊNH LƯỢNG NÂNG CAO (EXECUTIVE QUANT ADD-ONS)
-- ====================================================================

-- BỔ TRỢ 1: HIỆU ỨNG MÙA VỤ THEO NGÀY TRONG TUẦN (DAY-OF-WEEK SEASONALITY)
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


-- BỔ TRỢ 2: TỐC ĐỘ VÒNG QUAY CỔ PHIẾU (TURNOVER VELOCITY)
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


-- BỔ TRỢ 3: TỶ LỆ PHIÊN THẮNG / THUA (WIN-LOSS RATIO)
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


-- BỔ TRỢ 4: GIA TỐC TĂNG TRƯỞNG LỢI NHUẬN QUÝ (QOQ EARNINGS MOMENTUM)
WITH quarterly_fin AS (
    SELECT 
        ticker,
        quarter,
        net_profit_billion_vnd
    FROM fact_financial_ratios
    WHERE fiscal_year = 2024
)
SELECT 
    q.ticker,
    c.company_name,
    s.sector_name_vn,
    SUM(CASE WHEN quarter = 'Q1' THEN net_profit_billion_vnd END) AS q1_profit,
    SUM(CASE WHEN quarter = 'Q2' THEN net_profit_billion_vnd END) AS q2_profit,
    SUM(CASE WHEN quarter = 'Q3' THEN net_profit_billion_vnd END) AS q3_profit,
    SUM(CASE WHEN quarter = 'Q4' THEN net_profit_billion_vnd END) AS q4_profit,
    ROUND(SUM(net_profit_billion_vnd)::numeric, 2) AS total_year_profit,
    ROUND((SUM(CASE WHEN quarter = 'Q4' THEN net_profit_billion_vnd END) - SUM(CASE WHEN quarter = 'Q1' THEN net_profit_billion_vnd END)) * 100.0 / 
          NULLIF(SUM(CASE WHEN quarter = 'Q1' THEN net_profit_billion_vnd END), 0), 2) AS profit_growth_q4_vs_q1_pct
FROM quarterly_fin q
JOIN dim_company c ON q.ticker = c.ticker
JOIN dim_sector s ON c.sector_id = s.sector_id
GROUP BY q.ticker, c.company_name, s.sector_name_vn
ORDER BY profit_growth_q4_vs_q1_pct DESC;


-- BỔ TRỢ 5: HÀNH VI TÂM LÝ MỞ CỬA ATO GAP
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
