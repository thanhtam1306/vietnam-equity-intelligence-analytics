-- ====================================================================
-- VIETNAM EQUITY INTELLIGENCE ANALYTICS - DDL KIMBALL STAR SCHEMA
-- Hỗ trợ chuẩn ANSI SQL tương thích 100% với DuckDB & PostgreSQL
-- ====================================================================

-- 1. BẢNG CHIỀU THỜI GIAN (DIM_DATE)
DROP TABLE IF EXISTS dim_date CASCADE;
CREATE TABLE dim_date (
    date_id             INTEGER PRIMARY KEY,
    full_date           DATE NOT NULL UNIQUE,
    day_of_week         INTEGER NOT NULL,
    day_name            VARCHAR(15) NOT NULL,
    month               INTEGER NOT NULL,
    quarter             VARCHAR(5) NOT NULL,
    year                INTEGER NOT NULL,
    is_trading_day      INTEGER NOT NULL,
    year_month          VARCHAR(7),
    year_quarter        VARCHAR(7)
);

-- 2. BẢNG CHIỀU PHÂN NGÀNH ICB (DIM_SECTOR)
DROP TABLE IF EXISTS dim_sector CASCADE;
CREATE TABLE dim_sector (
    sector_id           VARCHAR(20) PRIMARY KEY,
    sector_name_vn      VARCHAR(100) NOT NULL,
    sector_name_en      VARCHAR(100) NOT NULL,
    icb_level_1         VARCHAR(50) NOT NULL,
    icb_level_2         VARCHAR(50) NOT NULL
);

-- 3. BẢNG CHIỀU CỔ PHIẾU DOANH NGHIỆP (DIM_COMPANY)
DROP TABLE IF EXISTS dim_company CASCADE;
CREATE TABLE dim_company (
    ticker                 VARCHAR(10) PRIMARY KEY,
    company_name           VARCHAR(200) NOT NULL,
    exchange               VARCHAR(10) NOT NULL,
    sector_id              VARCHAR(20) NOT NULL REFERENCES dim_sector(sector_id),
    listed_shares_million  NUMERIC(15, 2) NOT NULL,
    market_cap_tier        VARCHAR(50) NOT NULL,
    founding_year          INTEGER NOT NULL
);

-- 4. BẢNG CHIỀU VĂN BẢN QUY PHẠM PHÁP LUẬT & CHÍNH SÁCH (DIM_LEGAL_POLICY)
DROP TABLE IF EXISTS dim_legal_policy CASCADE;
CREATE TABLE dim_legal_policy (
    policy_id                VARCHAR(50) PRIMARY KEY,
    document_number          VARCHAR(100) NOT NULL,
    legal_type               VARCHAR(50) NOT NULL,
    issuing_authority        VARCHAR(100) NOT NULL,
    effective_date           DATE NOT NULL,
    policy_title             TEXT NOT NULL,
    target_domain            VARCHAR(100) NOT NULL,
    linked_fact_table        VARCHAR(100) NOT NULL,
    core_regulation_summary  TEXT NOT NULL
);

-- 5. BẢNG SỰ KIỆN GIAO DỊCH KHỚP LỆNH HÀNG NGÀY (FACT_DAILY_TRADING)
-- Grain: 1 dòng = 1 phiên giao dịch của 1 mã cổ phiếu
DROP TABLE IF EXISTS fact_daily_trading CASCADE;
CREATE TABLE fact_daily_trading (
    trading_date        DATE NOT NULL REFERENCES dim_date(full_date),
    ticker              VARCHAR(10) NOT NULL REFERENCES dim_company(ticker),
    open_price          NUMERIC(12, 2) NOT NULL,
    high_price          NUMERIC(12, 2) NOT NULL,
    low_price           NUMERIC(12, 2) NOT NULL,
    close_price         NUMERIC(12, 2) NOT NULL,
    reference_price     NUMERIC(12, 2) NOT NULL,
    price_change        NUMERIC(12, 2) NOT NULL,
    pct_change          NUMERIC(8, 4) NOT NULL,
    volume              BIGINT NOT NULL,
    turnover_vnd        NUMERIC(20, 2) NOT NULL,
    active_buy_volume   BIGINT NOT NULL,
    active_sell_volume  BIGINT NOT NULL,
    PRIMARY KEY (trading_date, ticker)
);

-- 6. BẢNG SỰ KIỆN GIAO DỊCH KHỐI NGOẠI (FACT_FOREIGN_TRADING)
-- Grain: 1 dòng = Giao dịch khối ngoại 1 phiên của 1 mã cổ phiếu
DROP TABLE IF EXISTS fact_foreign_trading CASCADE;
CREATE TABLE fact_foreign_trading (
    trading_date            DATE NOT NULL REFERENCES dim_date(full_date),
    ticker                  VARCHAR(10) NOT NULL REFERENCES dim_company(ticker),
    foreign_buy_volume      BIGINT NOT NULL,
    foreign_sell_volume     BIGINT NOT NULL,
    foreign_buy_value_vnd   NUMERIC(20, 2) NOT NULL,
    foreign_sell_value_vnd  NUMERIC(20, 2) NOT NULL,
    foreign_net_value_vnd   NUMERIC(20, 2) NOT NULL,
    PRIMARY KEY (trading_date, ticker)
);

-- 7. BẢNG SỰ KIỆN CHỈ SỐ TÀI CHÍNH QUÝ (FACT_FINANCIAL_RATIOS)
-- Grain: 1 dòng = Báo cáo tài chính 1 quý của 1 mã cổ phiếu
DROP TABLE IF EXISTS fact_financial_ratios CASCADE;
CREATE TABLE fact_financial_ratios (
    fiscal_year             INTEGER NOT NULL,
    quarter                 VARCHAR(5) NOT NULL,
    ticker                  VARCHAR(10) NOT NULL REFERENCES dim_company(ticker),
    revenue_billion_vnd     NUMERIC(15, 2),
    net_profit_billion_vnd  NUMERIC(15, 2),
    net_profit_margin_pct   NUMERIC(8, 4),
    pe_ratio                NUMERIC(10, 2),
    pb_ratio                NUMERIC(10, 2),
    roe_pct                 NUMERIC(8, 4),
    roa_pct                 NUMERIC(8, 4),
    market_cap_billion_vnd  NUMERIC(18, 2),
    PRIMARY KEY (fiscal_year, quarter, ticker)
);

-- TẠO CHỈ MỤC INDEX TỐI ƯU HÓA TRUY VẤN OLAP
CREATE INDEX IF NOT EXISTS idx_fdt_ticker ON fact_daily_trading(ticker);
CREATE INDEX IF NOT EXISTS idx_fdt_date ON fact_daily_trading(trading_date);
CREATE INDEX IF NOT EXISTS idx_fft_ticker ON fact_foreign_trading(ticker);
CREATE INDEX IF NOT EXISTS idx_fft_date ON fact_foreign_trading(trading_date);
CREATE INDEX IF NOT EXISTS idx_ffr_ticker ON fact_financial_ratios(ticker);
CREATE INDEX IF NOT EXISTS idx_comp_sector ON dim_company(sector_id);
CREATE INDEX IF NOT EXISTS idx_policy_domain ON dim_legal_policy(target_domain);
