"""
Vietnam Equity Intelligence Analytics - Data Standardization & Wrangling Pipeline
Chuẩn hóa dữ liệu thô sang Tidy Data & lưu trữ dưới dạng Parquet (tối ưu nạp Warehouse & Power BI).
"""

import os
import sys
import json
import numpy as np
import pandas as pd

if sys.stdout.encoding.lower() != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

def standardize_and_export(raw_dir="data/raw", processed_dir="data/processed"):
    os.makedirs(processed_dir, exist_ok=True)
    print("🚀 BẮT ĐẦU CHUẨN HÓA DỮ LIỆU & XUẤT TIDY PARQUET...")

    # 1. dim_sector
    df_sector = pd.read_csv(os.path.join(raw_dir, "dim_sector.csv"), encoding="utf-8-sig")
    df_sector["sector_id"] = df_sector["sector_id"].astype(str).str.strip()
    df_sector["sector_name_vn"] = df_sector["sector_name_vn"].astype(str).str.strip()
    df_sector["sector_name_en"] = df_sector["sector_name_en"].astype(str).str.strip()
    df_sector["icb_level_1"] = df_sector["icb_level_1"].astype(str).str.strip()
    df_sector["icb_level_2"] = df_sector["icb_level_2"].astype(str).str.strip()
    df_sector.to_parquet(os.path.join(processed_dir, "dim_sector.parquet"), index=False)
    df_sector.to_csv(os.path.join(processed_dir, "dim_sector.csv"), index=False, encoding="utf-8-sig")
    print(f"  ✅ dim_sector: {len(df_sector)} dòng -> Parquet")

    # 2. dim_company
    df_company = pd.read_csv(os.path.join(raw_dir, "dim_company.csv"), encoding="utf-8-sig")
    df_company["ticker"] = df_company["ticker"].astype(str).str.strip().str.upper()
    df_company["company_name"] = df_company["company_name"].astype(str).str.strip()
    df_company["exchange"] = df_company["exchange"].astype(str).str.strip().str.upper()
    df_company["sector_id"] = df_company["sector_id"].astype(str).str.strip()
    df_company["listed_shares_million"] = df_company["listed_shares_million"].astype(float)
    df_company["market_cap_tier"] = df_company["market_cap_tier"].astype(str).str.strip()
    df_company["founding_year"] = df_company["founding_year"].astype(int)
    df_company.to_parquet(os.path.join(processed_dir, "dim_company.parquet"), index=False)
    df_company.to_csv(os.path.join(processed_dir, "dim_company.csv"), index=False, encoding="utf-8-sig")
    print(f"  ✅ dim_company: {len(df_company)} mã cổ phiếu -> Parquet")

    # 3. dim_date
    df_date = pd.read_csv(os.path.join(raw_dir, "dim_date.csv"), encoding="utf-8-sig")
    df_date["date_id"] = df_date["date_id"].astype(int)
    df_date["full_date"] = pd.to_datetime(df_date["full_date"]).dt.strftime("%Y-%m-%d")
    df_date["day_of_week"] = df_date["day_of_week"].astype(int)
    df_date["day_name"] = df_date["day_name"].astype(str).str.strip()
    df_date["month"] = df_date["month"].astype(int)
    df_date["quarter"] = df_date["quarter"].astype(str).str.strip()
    df_date["year"] = df_date["year"].astype(int)
    df_date["is_trading_day"] = df_date["is_trading_day"].astype(int)
    df_date.to_parquet(os.path.join(processed_dir, "dim_date.parquet"), index=False)
    df_date.to_csv(os.path.join(processed_dir, "dim_date.csv"), index=False, encoding="utf-8-sig")
    print(f"  ✅ dim_date: {len(df_date)} ngày -> Parquet")

    # 4. fact_daily_trading
    df_daily = pd.read_csv(os.path.join(raw_dir, "fact_daily_trading.csv"), encoding="utf-8-sig")
    df_daily["trading_date"] = pd.to_datetime(df_daily["trading_date"]).dt.strftime("%Y-%m-%d")
    df_daily["ticker"] = df_daily["ticker"].astype(str).str.strip().str.upper()
    price_cols = ["open_price", "high_price", "low_price", "close_price", "reference_price", "price_change", "pct_change"]
    for col in price_cols:
        df_daily[col] = df_daily[col].astype(float)
    df_daily["volume"] = df_daily["volume"].astype(np.int64)
    df_daily["turnover_vnd"] = df_daily["turnover_vnd"].astype(float)
    df_daily["active_buy_volume"] = df_daily["active_buy_volume"].astype(np.int64)
    df_daily["active_sell_volume"] = df_daily["active_sell_volume"].astype(np.int64)
    df_daily.sort_values(by=["trading_date", "ticker"], inplace=True)
    df_daily.to_parquet(os.path.join(processed_dir, "fact_daily_trading.parquet"), index=False)
    df_daily.to_csv(os.path.join(processed_dir, "fact_daily_trading.csv"), index=False, encoding="utf-8-sig")
    print(f"  ✅ fact_daily_trading: {len(df_daily):,} phiên giao dịch -> Parquet")

    # 5. fact_foreign_trading
    df_foreign = pd.read_csv(os.path.join(raw_dir, "fact_foreign_trading.csv"), encoding="utf-8-sig")
    df_foreign["trading_date"] = pd.to_datetime(df_foreign["trading_date"]).dt.strftime("%Y-%m-%d")
    df_foreign["ticker"] = df_foreign["ticker"].astype(str).str.strip().str.upper()
    df_foreign["foreign_buy_volume"] = df_foreign["foreign_buy_volume"].astype(np.int64)
    df_foreign["foreign_sell_volume"] = df_foreign["foreign_sell_volume"].astype(np.int64)
    df_foreign["foreign_buy_value_vnd"] = df_foreign["foreign_buy_value_vnd"].astype(float)
    df_foreign["foreign_sell_value_vnd"] = df_foreign["foreign_sell_value_vnd"].astype(float)
    df_foreign["foreign_net_value_vnd"] = df_foreign["foreign_net_value_vnd"].astype(float)
    df_foreign.sort_values(by=["trading_date", "ticker"], inplace=True)
    df_foreign.to_parquet(os.path.join(processed_dir, "fact_foreign_trading.parquet"), index=False)
    df_foreign.to_csv(os.path.join(processed_dir, "fact_foreign_trading.csv"), index=False, encoding="utf-8-sig")
    print(f"  ✅ fact_foreign_trading: {len(df_foreign):,} dòng khối ngoại -> Parquet")

    # 6. fact_financial_ratios
    df_fin = pd.read_csv(os.path.join(raw_dir, "fact_financial_ratios.csv"), encoding="utf-8-sig")
    df_fin["fiscal_year"] = df_fin["fiscal_year"].astype(int)
    df_fin["quarter"] = df_fin["quarter"].astype(str).str.strip().str.upper()
    df_fin["ticker"] = df_fin["ticker"].astype(str).str.strip().str.upper()
    fin_metric_cols = ["revenue_billion_vnd", "net_profit_billion_vnd", "net_profit_margin_pct",
                       "pe_ratio", "pb_ratio", "roe_pct", "roa_pct", "market_cap_billion_vnd"]
    for col in fin_metric_cols:
        df_fin[col] = df_fin[col].astype(float)
    df_fin.sort_values(by=["fiscal_year", "quarter", "ticker"], inplace=True)
    df_fin.to_parquet(os.path.join(processed_dir, "fact_financial_ratios.parquet"), index=False)
    df_fin.to_csv(os.path.join(processed_dir, "fact_financial_ratios.csv"), index=False, encoding="utf-8-sig")
    print(f"  ✅ fact_financial_ratios: {len(df_fin)} bản ghi tài chính quý -> Parquet")

    # 7. Generate Data Catalog JSON
    catalog = {
        "dataset_name": "Vietnam Equity Market Intelligence 2024",
        "description": "Dữ liệu giao dịch khớp lệnh, khối ngoại và chỉ số tài chính nhóm VN30 thị trường chứng khoán Việt Nam năm 2024",
        "generated_at": "2026-11-09",
        "tables": {
            "dim_sector": {
                "type": "Dimension",
                "grain": "1 dòng = 1 phân ngành ICB",
                "row_count": len(df_sector),
                "primary_key": ["sector_id"],
                "columns": list(df_sector.columns)
            },
            "dim_company": {
                "type": "Dimension",
                "grain": "1 dòng = 1 mã cổ phiếu niêm yết",
                "row_count": len(df_company),
                "primary_key": ["ticker"],
                "foreign_keys": [{"column": "sector_id", "references": "dim_sector.sector_id"}],
                "columns": list(df_company.columns)
            },
            "dim_date": {
                "type": "Dimension",
                "grain": "1 dòng = 1 ngày theo lịch năm 2024",
                "row_count": len(df_date),
                "primary_key": ["date_id"],
                "columns": list(df_date.columns)
            },
            "fact_daily_trading": {
                "type": "Fact",
                "grain": "1 dòng = 1 phiên giao dịch của 1 mã cổ phiếu",
                "row_count": len(df_daily),
                "foreign_keys": [
                    {"column": "trading_date", "references": "dim_date.full_date"},
                    {"column": "ticker", "references": "dim_company.ticker"}
                ],
                "columns": list(df_daily.columns)
            },
            "fact_foreign_trading": {
                "type": "Fact",
                "grain": "1 dòng = Giao dịch khối ngoại 1 phiên của 1 mã cổ phiếu",
                "row_count": len(df_foreign),
                "foreign_keys": [
                    {"column": "trading_date", "references": "dim_date.full_date"},
                    {"column": "ticker", "references": "dim_company.ticker"}
                ],
                "columns": list(df_foreign.columns)
            },
            "fact_financial_ratios": {
                "type": "Fact",
                "grain": "1 dòng = 1 quý tài chính của 1 mã cổ phiếu",
                "row_count": len(df_fin),
                "foreign_keys": [
                    {"column": "ticker", "references": "dim_company.ticker"}
                ],
                "columns": list(df_fin.columns)
            }
        }
    }
    with open("data/data_catalog.json", "w", encoding="utf-8") as f:
        json.dump(catalog, f, ensure_ascii=False, indent=2)
    print("  ✅ Đã xuất từ điển dữ liệu kỹ thuật: data/data_catalog.json")

if __name__ == "__main__":
    standardize_and_export()
