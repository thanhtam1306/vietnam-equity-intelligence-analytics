"""
==============================================================================
MODULE: DATA CATALOG & SCHEMA KNOWLEDGE BASE
File: decision_support/core/catalog.py
==============================================================================
Cung cấp:
- Danh sách bảng hợp lệ (ALLOWED_TABLES) cho SQL Audit.
- Mô tả chính xác 100% 7 bảng (4 Dim, 3 Fact) trong `vietnam_equity.duckdb`
  để cấp ngữ cảnh cho tầng Text-to-SQL (Gemini) & Intent Router.
- Hàm nạp danh sách thực thể thực tế (30 mã, 9 ngành, 5 quý, 10 văn bản pháp lý).
"""

from typing import Any, Dict, List, Optional, Set

from .db import execute_cached_query

ALLOWED_TABLES = {
    "dim_sector",
    "dim_company",
    "dim_date",
    "dim_legal_policy",
    "fact_daily_trading",
    "fact_foreign_trading",
    "fact_financial_ratios",
}

SCHEMA_KNOWLEDGE_BASE = """
CƠ SỞ DỮ LIỆU KIMBALL STAR SCHEMA — THỊ TRƯỜNG CHỨNG KHOÁN VIỆT NAM (VN30 & MIDCAPS TIÊU BIỂU):
Kho dữ liệu live: 246 phiên giao dịch (2025-11-20 đến 2026-11-19), 30 mã cổ phiếu, 9 nhóm ngành ICB, 7 quý BCTC (2025-Q1 đến 2026-Q3).

1. BẢNG CHIỀU (DIMENSIONS):
   - `dim_sector` (9 dòng):
     sector_id (PK), sector_name_vn, sector_name_en, icb_level_1, icb_level_2
   - `dim_company` (30 dòng):
     ticker (PK, VD: 'VCB', 'FPT', 'HPG', 'VIC', 'VHM', 'SSI', 'TCB', 'MBB', 'MWG'...),
     company_name, exchange ('HOSE'/'HNX'), sector_id (FK -> dim_sector),
     listed_shares_million (DECIMAL), market_cap_tier ('Large Cap'/'Mid Cap'), founding_year (INT)
   - `dim_date` (365 dòng):
     date_id (PK), full_date (DATE), day_of_week (INT, 1=Mon..5=Fri), day_name ('Monday'..'Friday'),
     month (INT), quarter ('Q1'..'Q4'), year (INT), is_trading_day (0/1),
     year_month ('2025-11'..'2026-11'), year_quarter ('2025-Q4'..'2026-Q4')
   - `dim_legal_policy` (10 dòng):
     policy_id (PK), document_number (VD: '68/2024/TT-BTC', '1726/QĐ-TTg', '155/2020/NĐ-CP'...),
     legal_type, issuing_authority, effective_date (DATE), policy_title,
     target_domain, linked_fact_table, core_regulation_summary

2. BẢNG SỰ KIỆN (FACTS):
   - `fact_daily_trading` (7.380 dòng — Grain: trading_date + ticker):
     trading_date (DATE, FK -> dim_date.full_date), ticker (FK -> dim_company.ticker),
     open_price, high_price, low_price, close_price, reference_price, price_change,
     pct_change (DECIMAL, đơn vị %, VD: 1.50 nghĩa là +1.50%),
     volume (BIGINT, số cổ phiếu), turnover_vnd (DECIMAL, giá trị giao dịch bằng VND; chia 1e12 ra nghìn tỷ, chia 1e9 ra tỷ),
     active_buy_volume (BIGINT), active_sell_volume (BIGINT)
   - `fact_foreign_trading` (7.380 dòng — Grain: trading_date + ticker):
     trading_date (DATE, FK -> dim_date.full_date), ticker (FK -> dim_company.ticker),
     foreign_buy_volume, foreign_sell_volume,
     foreign_buy_value_vnd (VND), foreign_sell_value_vnd (VND),
     foreign_net_value_vnd (VND = buy - sell; chia 1e9 ra tỷ VND)
   - `fact_financial_ratios` (210 dòng — Grain: fiscal_year + quarter + ticker):
     fiscal_year (INT: 2025, 2026), quarter ('Q1'..'Q4'), ticker (FK -> dim_company.ticker),
     revenue_billion_vnd, net_profit_billion_vnd, net_profit_margin_pct,
     pe_ratio, pb_ratio, roe_pct, roa_pct, market_cap_billion_vnd

QUY TẮC SQL BẮT BUỘC (TƯƠNG THÍCH DUCKDB & POSTGRESQL 18):
- Chỉ dùng câu lệnh SELECT hoặc WITH (Read-Only).
- Không hardcode năm 2024; khi cần phiên chốt mới nhất dùng `(SELECT MAX(trading_date) FROM fact_daily_trading)`.
- Khi cần kỳ BCTC mới nhất của mỗi mã dùng:
  `ROW_NUMBER() OVER (PARTITION BY ticker ORDER BY fiscal_year DESC, quarter DESC) = 1`
- Chuẩn đơn vị:
  + GTGD toàn thị trường / ngành: `ROUND(SUM(turnover_vnd) / 1e12, 2)` (nghìn tỷ VND).
  + Mua/bán ròng khối ngoại: `ROUND(SUM(foreign_net_value_vnd) / 1e9, 2)` (tỷ VND).
- Chia an toàn: luôn dùng `NULLIF(..., 0)`.
- Lọc định giá: chỉ lấy `pe_ratio > 0` khi tính trung bình / trung vị P/E.
- Luôn có `ORDER BY` và `LIMIT` hợp lý (tối đa 50 dòng).
"""


def get_sector_aliases() -> Dict[str, List[str]]:
    """Ánh xạ từ khóa tiếng Việt thường dùng sang tên nhóm ngành chuẩn trong dim_sector.
    Lưu ý: Đặt tên ngành cụ thể hơn ('Bất động sản KCN') trước ngành tổng quát ('Bất động sản').
    """
    return {
        "Bất động sản KCN": ["bất động sản kcn", "bđs kcn", "khu công nghiệp", "kcn"],
        "Ngân hàng": ["ngân hàng", "bank", "tín dụng", "nhà băng"],
        "Bất động sản": ["bất động sản", "bđs", "nhà đất", "địa ốc"],
        "Dịch vụ chứng khoán": ["dịch vụ chứng khoán", "chứng khoán", "môi giới", "ctck"],
        "Thép & Tài nguyên": ["thép", "tài nguyên", "kim loại", "vật liệu"],
        "Công nghệ thông tin": ["công nghệ thông tin", "công nghệ", "cntt", "it", "phần mềm"],
        "Bán lẻ & Tiêu dùng": ["bán lẻ", "tiêu dùng", "retail"],
        "Thực phẩm & Đồ uống": ["thực phẩm", "đồ uống", "f&b", "bia", "sữa"],
        "Dầu khí & Năng lượng": ["dầu khí", "năng lượng", "điện lực", "khí đốt", "xăng dầu"],
    }


def load_metadata_snapshot() -> Dict[str, Any]:
    """Nạp toàn bộ danh mục bộ lọc từ kho dữ liệu thực tế (có TTL cache)."""
    df_quarters = execute_cached_query(
        """
        SELECT DISTINCT d.year_quarter
        FROM fact_daily_trading f
        JOIN dim_date d ON f.trading_date = d.full_date
        ORDER BY d.year_quarter ASC
        """
    )
    df_sectors = execute_cached_query(
        """
        SELECT sector_id, sector_name_vn, icb_level_1
        FROM dim_sector
        ORDER BY sector_name_vn ASC
        """
    )
    df_companies = execute_cached_query(
        """
        SELECT c.ticker, c.company_name, c.market_cap_tier, s.sector_name_vn
        FROM dim_company c
        JOIN dim_sector s ON c.sector_id = s.sector_id
        ORDER BY c.ticker ASC
        """
    )
    df_policies = execute_cached_query(
        """
        SELECT policy_id, document_number, legal_type, issuing_authority,
               CAST(effective_date AS VARCHAR) AS effective_date,
               policy_title, target_domain, linked_fact_table, core_regulation_summary
        FROM dim_legal_policy
        ORDER BY effective_date DESC
        """
    )

    tiers = sorted(df_companies["market_cap_tier"].dropna().unique().tolist())

    return {
        "quarters": df_quarters["year_quarter"].tolist(),
        "sectors": df_sectors.to_dict(orient="records"),
        "companies": df_companies.to_dict(orient="records"),
        "tickers": df_companies["ticker"].tolist(),
        "market_cap_tiers": tiers,
        "policies": df_policies.to_dict(orient="records"),
    }


def get_known_tickers() -> Set[str]:
    """Lấy danh sách mã cổ phiếu thực tế từ dim_company (không hardcode)."""
    try:
        meta = load_metadata_snapshot()
        return {str(t).upper() for t in meta.get("tickers", [])}
    except Exception:
        return set()


def sanitize_filters_against_catalog(
    filters: Optional[Dict[str, Optional[str]]],
) -> Dict[str, Optional[str]]:
    """
    Kiểm duyệt đầu vào bộ lọc theo whitelist thực tế từ kho dữ liệu.
    Loại bỏ mọi giá trị không tồn tại trong dim_date / dim_sector / dim_company.
    """
    raw = filters or {}
    meta = load_metadata_snapshot()
    valid_quarters = set(meta.get("quarters", []))
    valid_sectors = {s["sector_name_vn"] for s in meta.get("sectors", [])}
    valid_tiers = set(meta.get("market_cap_tiers", []))
    valid_tickers = {str(t).upper() for t in meta.get("tickers", [])}

    q = (raw.get("quarter") or "").strip() or None
    sec = (raw.get("sector") or "").strip() or None
    tier = (raw.get("market_cap_tier") or "").strip() or None
    tk = (raw.get("ticker") or "").strip().upper() or None

    return {
        "quarter": q if q in valid_quarters else None,
        "sector": sec if sec in valid_sectors else None,
        "market_cap_tier": tier if tier in valid_tiers else None,
        "ticker": tk if tk in valid_tickers else None,
    }
