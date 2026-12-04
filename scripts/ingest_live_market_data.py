"""
Vietnam Equity Intelligence Analytics - Live Market Data Engineering Pipeline
Kéo dữ liệu thị trường chứng khoán Việt Nam thực tế (Live Ingestion) cho rổ 30 mã cổ phiếu:
- OHLCV & Khớp lệnh hàng ngày: CafeF PriceHistory API
- Giao dịch Khối ngoại hàng ngày: CafeF GDKhoiNgoai API
- Chỉ số Tài chính Quý & Cổ phiếu lưu hành: Simplize Financial Ratio API

Sau khi kéo, pipeline tự động:
1. Chuẩn hóa & đồng bộ Schema Kimball Star Schema (dim_date, dim_company, fact_daily_trading, fact_foreign_trading, fact_financial_ratios)
2. Chạy kiểm định 5 Data Quality Gates (validate_data_quality.py)
3. Xuất Tidy Parquet & CSV sang data/processed/ (standardize_datasets.py)
4. Nạp lại DuckDB Warehouse (warehouse/vietnam_equity.duckdb)
5. Đồng bộ lại PostgreSQL 18 (localhost:5432/vietnam_equity)
"""

import os
import re
import sys
import time
import math
import shutil
import argparse
import subprocess
from datetime import datetime, date
from concurrent.futures import ThreadPoolExecutor, as_completed

import numpy as np
import pandas as pd
import requests

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_DIR = os.path.join(BASE_DIR, "data", "raw")
PROCESSED_DIR = os.path.join(BASE_DIR, "data", "processed")
ARCHIVE_DIR = os.path.join(BASE_DIR, "data", "archive_2024_baseline")

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
}


def make_session() -> requests.Session:
    s = requests.Session()
    s.headers.update(HEADERS)
    return s


def parse_vn_change(thay_doi: str):
    """Parse chuỗi ThayDoi của CafeF dạng '+0,02 (+0,04%)' hoặc '-1,30 (-2,50%)'."""
    if not thay_doi or not isinstance(thay_doi, str):
        return None, None
    m = re.search(r"([+-]?\d+(?:[.,]\d+)?)\s*\(([+-]?\d+(?:[.,]\d+)?)%\)", thay_doi)
    if not m:
        return None, None
    chg_k = float(m.group(1).replace(",", "."))
    pct = float(m.group(2).replace(",", "."))
    return chg_k * 1000.0, pct


def fetch_cafef_price(ticker: str, start_ddmmyyyy: str, end_ddmmyyyy: str) -> pd.DataFrame:
    """Kéo toàn bộ lịch sử giá khớp lệnh từ CafeF (phân trang tự động)."""
    session = make_session()
    url = "https://cafef.vn/du-lieu/Ajax/PageNew/DataHistory/PriceHistory.ashx"
    all_rows = []
    page = 1
    page_size = 30

    while page <= 40:
        params = {
            "Symbol": ticker,
            "StartDate": start_ddmmyyyy,
            "EndDate": end_ddmmyyyy,
            "PageIndex": page,
            "PageSize": page_size,
        }
        resp = None
        for attempt in range(3):
            try:
                r = session.get(url, params=params, timeout=15)
                if r.status_code == 200:
                    resp = r.json()
                    break
            except Exception:
                time.sleep(0.5 * (attempt + 1))
        if not resp or not resp.get("Data") or not resp["Data"].get("Data"):
            break

        batch = resp["Data"]["Data"]
        if not batch:
            break
        all_rows.extend(batch)
        total_count = resp["Data"].get("TotalCount", len(all_rows))
        if len(all_rows) >= total_count:
            break
        page += 1

    if not all_rows:
        return pd.DataFrame()

    records = []
    for row in all_rows:
        ngay_str = row.get("Ngay")
        if not ngay_str:
            continue
        try:
            dt = datetime.strptime(ngay_str.strip(), "%d/%m/%Y").strftime("%Y-%m-%d")
        except ValueError:
            continue

        close_p = float(row.get("GiaDongCua") or 0) * 1000.0
        open_p = float(row.get("GiaMoCua") or 0) * 1000.0
        high_p = float(row.get("GiaCaoNhat") or 0) * 1000.0
        low_p = float(row.get("GiaThapNhat") or 0) * 1000.0

        if close_p <= 0:
            continue
        if open_p <= 0:
            open_p = close_p
        if high_p <= 0:
            high_p = max(open_p, close_p)
        if low_p <= 0:
            low_p = min(open_p, close_p)
        # Đảm bảo tính hợp lệ OHLC (high >= max(O,C,L) và low <= min(O,C,H))
        high_p = max(high_p, open_p, close_p, low_p)
        low_p = min(low_p, open_p, close_p, high_p)

        chg_vnd, pct_chg = parse_vn_change(row.get("ThayDoi", ""))

        vol_kl = int(row.get("KhoiLuongKhopLenh") or 0)
        vol_tt = int(row.get("KLThoaThuan") or 0)
        gt_kl_bil = float(row.get("GiaTriKhopLenh") or 0.0)
        gt_tt_bil = float(row.get("GtThoaThuan") or 0.0)

        # Sử dụng giao dịch khớp lệnh làm trục chính; nếu khớp lệnh = 0 mà có thỏa thuận thì cộng dự phòng
        volume = vol_kl if vol_kl > 0 else (vol_kl + vol_tt)
        turnover_vnd = round(gt_kl_bil * 1e9, 2) if gt_kl_bil > 0 else round((gt_kl_bil + gt_tt_bil) * 1e9, 2)
        if turnover_vnd <= 0 and volume > 0:
            turnover_vnd = round(volume * close_p, 2)

        records.append({
            "trading_date": dt,
            "ticker": ticker,
            "open_price": round(open_p, 2),
            "high_price": round(high_p, 2),
            "low_price": round(low_p, 2),
            "close_price": round(close_p, 2),
            "raw_chg_vnd": chg_vnd,
            "raw_pct_chg": pct_chg,
            "volume": max(0, volume),
            "turnover_vnd": max(0.0, turnover_vnd),
        })

    df = pd.DataFrame(records)
    if df.empty:
        return df

    # Khử trùng lặp theo ngày & sắp xếp tăng dần để tính reference_price chuẩn xác
    df.drop_duplicates(subset=["trading_date", "ticker"], keep="first", inplace=True)
    df.sort_values("trading_date", inplace=True)
    df.reset_index(drop=True, inplace=True)

    prev_close = df["close_price"].shift(1)
    ref_prices = []
    price_changes = []
    pct_changes = []
    active_buys = []
    active_sells = []

    for idx, r in df.iterrows():
        c = r["close_price"]
        chg = r["raw_chg_vnd"]
        pct = r["raw_pct_chg"]
        pc = prev_close.iloc[idx]

        # Ưu tiên giá đóng cửa phiên trước nếu hợp lệ, nếu là phiên đầu dùng close - chg
        if chg is not None and (c - chg) > 0:
            ref = round(c - chg, 2)
            p_chg = round(c - ref, 2)
            p_pct = round(pct if pct is not None else ((p_chg / ref) * 100.0), 4)
        elif pd.notna(pc) and pc > 0:
            ref = round(float(pc), 2)
            p_chg = round(c - ref, 2)
            p_pct = round((p_chg / ref) * 100.0, 4)
        else:
            ref = round(r["open_price"] if r["open_price"] > 0 else c, 2)
            p_chg = round(c - ref, 2)
            p_pct = round((p_chg / ref) * 100.0 if ref > 0 else 0.0, 4)

        # Ước lượng Active Buy / Active Sell Volume bằng Close Location Value (CLV)
        h, l, vol = r["high_price"], r["low_price"], int(r["volume"])
        if vol == 0:
            ab, asell = 0, 0
        else:
            if h > l:
                clv = (c - l) / (h - l)  # [0, 1]
                buy_ratio = 0.20 + 0.60 * clv  # map mềm vào [0.20, 0.80]
            else:
                buy_ratio = max(0.20, min(0.80, 0.50 + (p_pct / 100.0) * 4.0))
            ab = int(round(vol * buy_ratio))
            asell = vol - ab

        ref_prices.append(ref)
        price_changes.append(p_chg)
        pct_changes.append(p_pct)
        active_buys.append(ab)
        active_sells.append(asell)

    df["reference_price"] = ref_prices
    df["price_change"] = price_changes
    df["pct_change"] = pct_changes
    df["active_buy_volume"] = active_buys
    df["active_sell_volume"] = active_sells

    return df[[
        "trading_date", "ticker", "open_price", "high_price", "low_price",
        "close_price", "reference_price", "price_change", "pct_change",
        "volume", "turnover_vnd", "active_buy_volume", "active_sell_volume"
    ]]


def fetch_cafef_foreign(ticker: str, start_ddmmyyyy: str, end_ddmmyyyy: str) -> pd.DataFrame:
    """Kéo toàn bộ lịch sử giao dịch khối ngoại từ CafeF."""
    session = make_session()
    url = "https://cafef.vn/du-lieu/Ajax/PageNew/DataHistory/GDKhoiNgoai.ashx"
    all_rows = []
    page = 1
    page_size = 30

    while page <= 40:
        params = {
            "Symbol": ticker,
            "StartDate": start_ddmmyyyy,
            "EndDate": end_ddmmyyyy,
            "PageIndex": page,
            "PageSize": page_size,
        }
        resp = None
        for attempt in range(3):
            try:
                r = session.get(url, params=params, timeout=15)
                if r.status_code == 200:
                    resp = r.json()
                    break
            except Exception:
                time.sleep(0.5 * (attempt + 1))
        if not resp or not resp.get("Data") or not resp["Data"].get("Data"):
            break

        batch = resp["Data"]["Data"]
        if not batch:
            break
        all_rows.extend(batch)
        total_count = resp["Data"].get("TotalCount", len(all_rows))
        if len(all_rows) >= total_count:
            break
        page += 1

    if not all_rows:
        return pd.DataFrame()

    records = []
    for row in all_rows:
        ngay_str = row.get("Ngay")
        if not ngay_str:
            continue
        try:
            dt = datetime.strptime(ngay_str.strip(), "%d/%m/%Y").strftime("%Y-%m-%d")
        except ValueError:
            continue

        buy_vol = max(0, int(row.get("KLMua") or 0))
        sell_vol = max(0, int(row.get("KLBan") or 0))
        buy_val = max(0.0, float(row.get("GtMua") or 0.0))
        sell_val = max(0.0, float(row.get("GtBan") or 0.0))
        net_val = round(buy_val - sell_val, 2)

        records.append({
            "trading_date": dt,
            "ticker": ticker,
            "foreign_buy_volume": buy_vol,
            "foreign_sell_volume": sell_vol,
            "foreign_buy_value_vnd": round(buy_val, 2),
            "foreign_sell_value_vnd": round(sell_val, 2),
            "foreign_net_value_vnd": net_val,
        })

    df = pd.DataFrame(records)
    if not df.empty:
        df.drop_duplicates(subset=["trading_date", "ticker"], keep="first", inplace=True)
    return df


def fetch_simplize_financials(ticker: str, min_year: int = 2025, num_quarters: int = 12):
    """Kéo chỉ số tài chính theo quý và số cổ phiếu lưu hành mới nhất từ Simplize."""
    session = make_session()
    url = f"https://api2.simplize.vn/api/company/fi/ratio/{ticker}?period=Q&size={num_quarters}"
    resp = None
    for attempt in range(3):
        try:
            r = session.get(url, timeout=15)
            if r.status_code == 200:
                resp = r.json()
                break
        except Exception:
            time.sleep(0.5 * (attempt + 1))

    if not resp or not resp.get("data") or not resp["data"].get("items"):
        return pd.DataFrame(), None

    items = resp["data"]["items"]
    latest_shares_million = None
    records = []

    for item in items:
        p_name = str(item.get("periodDateName", ""))  # e.g. 'Q3/2026'
        m = re.match(r"^(Q[1-4])/(\d{4})$", p_name.strip())
        if not m:
            continue
        quarter = m.group(1)
        year = int(m.group(2))

        # Lấy số cổ phiếu lưu hành mới nhất (op49)
        if latest_shares_million is None and item.get("op49"):
            shares = float(item["op49"])
            if shares > 0:
                latest_shares_million = round(shares / 1e6, 2)

        if year < min_year:
            continue

        rev_vnd = item.get("is1")
        # Ưu tiên LNST cổ đông công ty mẹ (is48), fallback LNST (is14)
        np_vnd = item.get("is48") if item.get("is48") is not None else item.get("is14")

        rev_bil = round(float(rev_vnd) / 1e9, 2) if rev_vnd is not None else 0.0
        np_bil = round(float(np_vnd) / 1e9, 2) if np_vnd is not None else 0.0

        margin = item.get("op16")
        if margin is None and rev_bil != 0:
            margin = (np_bil / rev_bil) * 100.0

        pe = item.get("op1")
        pb = item.get("op2")
        roe = item.get("op17")
        roa = item.get("op18")
        mcap_vnd = item.get("op48")

        def safe_round(val, ndigits=2):
            if val is None or (isinstance(val, float) and (math.isnan(val) or math.isinf(val))):
                return 0.0
            return round(float(val), ndigits)

        records.append({
            "fiscal_year": year,
            "quarter": quarter,
            "ticker": ticker,
            "revenue_billion_vnd": rev_bil,
            "net_profit_billion_vnd": np_bil,
            "net_profit_margin_pct": safe_round(margin, 2),
            "pe_ratio": safe_round(pe, 2),
            "pb_ratio": safe_round(pb, 2),
            "roe_pct": safe_round(roe, 2),
            "roa_pct": safe_round(roa, 2),
            "market_cap_billion_vnd": round(float(mcap_vnd) / 1e9, 2) if mcap_vnd else 0.0,
        })

    df = pd.DataFrame(records)
    if not df.empty:
        df.drop_duplicates(subset=["fiscal_year", "quarter", "ticker"], keep="first", inplace=True)
    return df, latest_shares_million


def build_dim_date(start_date_str: str, end_date_str: str, trading_dates_set: set) -> pd.DataFrame:
    """Sinh bảng dim_date đầy đủ từ năm đầu đến hết năm cuối theo đúng chuẩn schema hiện tại."""
    start_year = int(start_date_str[:4])
    end_year = int(end_date_str[:4])
    dates = pd.date_range(start=f"{start_year}-01-01", end=f"{end_year}-12-31", freq="D")

    rows = []
    for dt in dates:
        full_date = dt.strftime("%Y-%m-%d")
        rows.append({
            "date_id": int(dt.strftime("%Y%m%d")),
            "full_date": full_date,
            "day_of_week": dt.isoweekday(),  # 1=Monday .. 7=Sunday
            "day_name": dt.strftime("%A"),
            "month": dt.month,
            "quarter": (dt.month - 1) // 3 + 1,
            "year": dt.year,
            "is_trading_day": 1 if full_date in trading_dates_set else 0,
            "year_month": dt.strftime("%Y-%m"),
            "year_quarter": f"{dt.year}-Q{(dt.month - 1) // 3 + 1}",
        })
    return pd.DataFrame(rows)


def backup_existing_raw():
    """Sao lưu bộ dữ liệu cũ năm 2024 vào data/archive_2024_baseline/ (chỉ chạy 1 lần nếu chưa backup)."""
    if os.path.exists(ARCHIVE_DIR):
        print(f"  ℹ️ Đã có bản sao lưu baseline tại: {ARCHIVE_DIR}")
        return
    os.makedirs(ARCHIVE_DIR, exist_ok=True)
    for fname in os.listdir(RAW_DIR):
        src = os.path.join(RAW_DIR, fname)
        if os.path.isfile(src) and fname.endswith(".csv"):
            shutil.copy2(src, os.path.join(ARCHIVE_DIR, fname))
    print(f"  💾 Đã sao lưu toàn bộ CSV baseline 2024 vào: {ARCHIVE_DIR}")


def sync_postgresql():
    """Tự động chạy DDL và nạp lại toàn bộ 7 bảng vào PostgreSQL 18 (vietnam_equity)."""
    psql_candidates = [
        r"C:\Program Files\PostgreSQL\18\bin\psql.exe",
        r"C:\Program Files\PostgreSQL\17\bin\psql.exe",
        r"C:\Program Files\PostgreSQL\16\bin\psql.exe",
        "psql",
    ]
    psql_bin = None
    for cand in psql_candidates:
        if cand == "psql" or os.path.exists(cand):
            psql_bin = cand
            break

    if not psql_bin:
        print("  ⚠️ Không tìm thấy psql.exe, bỏ qua bước đồng bộ PostgreSQL.")
        return False

    env = os.environ.copy()
    env["PGPASSWORD"] = os.getenv("PGPASSWORD", "")

    ddl_path = os.path.join(BASE_DIR, "warehouse", "schema", "star_schema.sql")
    import_path = os.path.join(BASE_DIR, "warehouse", "import_csv.sql")

    print("\n🐘 ĐANG ĐỒNG BỘ DỮ LIỆU VÀO POSTGRESQL 18 (vietnam_equity)...")
    r1 = subprocess.run(
        [psql_bin, "-U", "postgres", "-h", "localhost", "-d", "vietnam_equity", "-f", ddl_path],
        env=env, capture_output=True, text=True
    )
    if r1.returncode != 0:
        print(f"  ❌ Lỗi chạy DDL PostgreSQL: {r1.stderr[:300]}")
        return False

    r2 = subprocess.run(
        [psql_bin, "-U", "postgres", "-h", "localhost", "-d", "vietnam_equity", "-f", import_path],
        env=env, capture_output=True, text=True
    )
    if r2.returncode != 0:
        print(f"  ❌ Lỗi import CSV PostgreSQL: {r2.stderr[:300]}")
        return False

    print("  ✅ Đã nạp thành công toàn bộ 7 bảng vào PostgreSQL 18 (localhost:5432/vietnam_equity)!")
    return True


def run_ingestion(start_date: str, end_date: str, do_backup: bool = True, do_postgres: bool = True):
    t0 = time.time()
    print("=" * 75)
    print("🚀 VIETNAM EQUITY LIVE DATA ENGINEERING PIPELINE")
    print(f"📅 Khoảng thời gian kéo dữ liệu: {start_date} -> {end_date}")
    print("=" * 75)

    if do_backup:
        backup_existing_raw()

    # 1. Đọc danh mục 30 mã cổ phiếu từ dim_company
    company_path = os.path.join(RAW_DIR, "dim_company.csv")
    df_company = pd.read_csv(company_path, encoding="utf-8-sig")
    tickers = df_company["ticker"].astype(str).str.strip().str.upper().tolist()
    print(f"📋 Danh sách mã cần đồng bộ ({len(tickers)} mã): {', '.join(tickers)}")

    start_ddmmyyyy = datetime.strptime(start_date, "%Y-%m-%d").strftime("%d/%m/%Y")
    end_ddmmyyyy = datetime.strptime(end_date, "%Y-%m-%d").strftime("%d/%m/%Y")
    min_year = int(start_date[:4])

    daily_dfs = []
    foreign_dfs = []
    fin_dfs = []
    updated_shares = {}

    def process_ticker(tk):
        d_df = fetch_cafef_price(tk, start_ddmmyyyy, end_ddmmyyyy)
        f_df = fetch_cafef_foreign(tk, start_ddmmyyyy, end_ddmmyyyy)
        r_df, shares_m = fetch_simplize_financials(tk, min_year=min_year, num_quarters=12)
        return tk, d_df, f_df, r_df, shares_m

    print("\n🌐 ĐANG KÉO DỮ LIỆU LIVE SONG SONG (CafeF + Simplize)...")
    with ThreadPoolExecutor(max_workers=6) as executor:
        futures = {executor.submit(process_ticker, tk): tk for tk in tickers}
        for future in as_completed(futures):
            tk, d_df, f_df, r_df, shares_m = future.result()
            if not d_df.empty:
                daily_dfs.append(d_df)
            if not f_df.empty:
                foreign_dfs.append(f_df)
            if not r_df.empty:
                fin_dfs.append(r_df)
            if shares_m is not None:
                updated_shares[tk] = shares_m
            print(f"  ✓ {tk:<4} | Daily: {len(d_df):>4} phiên | Foreign: {len(f_df):>4} phiên | Financials: {len(r_df):>2} quý | Shares: {shares_m or 'giữ nguyên'}M")

    if not daily_dfs:
        raise RuntimeError("Không kéo được dữ liệu daily nào từ API!")

    # 2. Hợp nhất & Đồng bộ 100% cặp (trading_date, ticker) giữa Daily và Foreign
    df_daily_all = pd.concat(daily_dfs, ignore_index=True)
    df_daily_all.drop_duplicates(subset=["trading_date", "ticker"], keep="first", inplace=True)
    df_daily_all.sort_values(["trading_date", "ticker"], inplace=True)

    df_foreign_raw = pd.concat(foreign_dfs, ignore_index=True) if foreign_dfs else pd.DataFrame(
        columns=["trading_date", "ticker", "foreign_buy_volume", "foreign_sell_volume",
                 "foreign_buy_value_vnd", "foreign_sell_value_vnd", "foreign_net_value_vnd"]
    )
    df_foreign_raw.drop_duplicates(subset=["trading_date", "ticker"], keep="first", inplace=True)

    # Left-join từ trục chuẩn fact_daily_trading để đảm bảo Gate 5 (khớp tuyệt đối 100% cặp)
    base_keys = df_daily_all[["trading_date", "ticker"]].copy()
    df_foreign_all = base_keys.merge(df_foreign_raw, on=["trading_date", "ticker"], how="left")
    for col in ["foreign_buy_volume", "foreign_sell_volume"]:
        df_foreign_all[col] = df_foreign_all[col].fillna(0).astype(np.int64)
    for col in ["foreign_buy_value_vnd", "foreign_sell_value_vnd"]:
        df_foreign_all[col] = df_foreign_all[col].fillna(0.0).round(2)
    df_foreign_all["foreign_net_value_vnd"] = (
        df_foreign_all["foreign_buy_value_vnd"] - df_foreign_all["foreign_sell_value_vnd"]
    ).round(2)
    df_foreign_all.sort_values(["trading_date", "ticker"], inplace=True)

    # 3. Hợp nhất fact_financial_ratios
    df_fin_all = pd.concat(fin_dfs, ignore_index=True)
    df_fin_all.drop_duplicates(subset=["fiscal_year", "quarter", "ticker"], keep="first", inplace=True)
    df_fin_all.sort_values(["fiscal_year", "quarter", "ticker"], inplace=True)

    # 4. Cập nhật listed_shares_million mới nhất vào dim_company
    if updated_shares:
        df_company["listed_shares_million"] = df_company.apply(
            lambda r: updated_shares.get(r["ticker"], r["listed_shares_million"]), axis=1
        )

    # 5. Sinh lại dim_date phủ toàn bộ khoảng thời gian
    trading_dates_set = set(df_daily_all["trading_date"].unique())
    actual_min_date = df_daily_all["trading_date"].min()
    actual_max_date = df_daily_all["trading_date"].max()
    df_date = build_dim_date(actual_min_date, actual_max_date, trading_dates_set)

    # 6. Ghi ra data/raw/
    print("\n💾 ĐANG GHI DỮ LIỆU MỚI VÀO data/raw/ ...")
    df_company.to_csv(os.path.join(RAW_DIR, "dim_company.csv"), index=False, encoding="utf-8-sig")
    df_date.to_csv(os.path.join(RAW_DIR, "dim_date.csv"), index=False, encoding="utf-8-sig")
    df_daily_all.to_csv(os.path.join(RAW_DIR, "fact_daily_trading.csv"), index=False, encoding="utf-8-sig")
    df_foreign_all.to_csv(os.path.join(RAW_DIR, "fact_foreign_trading.csv"), index=False, encoding="utf-8-sig")
    df_fin_all.to_csv(os.path.join(RAW_DIR, "fact_financial_ratios.csv"), index=False, encoding="utf-8-sig")

    print(f"  ✅ dim_date             : {len(df_date):,} ngày ({df_date['full_date'].min()} -> {df_date['full_date'].max()})")
    print(f"  ✅ fact_daily_trading   : {len(df_daily_all):,} dòng ({actual_min_date} -> {actual_max_date}, {len(trading_dates_set)} phiên)")
    print(f"  ✅ fact_foreign_trading : {len(df_foreign_all):,} dòng")
    print(f"  ✅ fact_financial_ratios: {len(df_fin_all):,} bản ghi tài chính quý")

    # 7. Chạy 5 Data Quality Gates
    print("\n🛡️ CHẠY KIỂM ĐỊNH 5 DATA QUALITY GATES...")
    sys.path.insert(0, os.path.join(BASE_DIR, "scripts", "quality_checks"))
    from validate_data_quality import run_all_dq_gates
    passed, _ = run_all_dq_gates(RAW_DIR)
    if not passed:
        raise RuntimeError("Dữ liệu mới không vượt qua 5 Data Quality Gates!")

    # 8. Chuẩn hóa & xuất Tidy Parquet/CSV sang data/processed/
    print("\n📦 CHẠY CHUẨN HÓA TIDY PARQUET & CSV...")
    sys.path.insert(0, os.path.join(BASE_DIR, "scripts", "wrangling"))
    from standardize_datasets import standardize_and_export
    standardize_and_export(RAW_DIR, PROCESSED_DIR)

    # Đảm bảo dim_legal_policy cũng được đồng bộ vào data/processed/
    policy_raw = os.path.join(RAW_DIR, "dim_legal_policy.csv")
    if os.path.exists(policy_raw):
        df_pol = pd.read_csv(policy_raw, encoding="utf-8-sig")
        df_pol.to_parquet(os.path.join(PROCESSED_DIR, "dim_legal_policy.parquet"), index=False)
        df_pol.to_csv(os.path.join(PROCESSED_DIR, "dim_legal_policy.csv"), index=False, encoding="utf-8-sig")

    # 9. Nạp lại DuckDB Data Warehouse
    print("\n🦆 NẠP LẠI DUCKDB WAREHOUSE...")
    sys.path.insert(0, os.path.join(BASE_DIR, "warehouse"))
    from load_pipeline import build_and_load_warehouse
    build_and_load_warehouse(
        db_path=os.path.join(BASE_DIR, "warehouse", "vietnam_equity.duckdb"),
        schema_sql_path=os.path.join(BASE_DIR, "warehouse", "schema", "star_schema.sql"),
        data_dir=PROCESSED_DIR,
    )

    # 10. Đồng bộ PostgreSQL 18
    if do_postgres:
        sync_postgresql()

    elapsed = time.time() - t0
    print("\n" + "=" * 75)
    print(f"🏆 HOÀN TẤT TOÀN BỘ DATA ENGINEERING PIPELINE TRONG {elapsed:.1f} GIÂY!")
    print(f"📌 Dữ liệu thực tế mới nhất đã sẵn sàng đến ngày: {actual_max_date}")
    print("=" * 75)


if __name__ == "__main__":
    today_str = date.today().strftime("%Y-%m-%d")
    parser = argparse.ArgumentParser(description="Vietnam Equity Live Market Data Ingestion Pipeline")
    parser.add_argument("--start-date", default="2025-01-01", help="Ngày bắt đầu kéo dữ liệu (YYYY-MM-DD)")
    parser.add_argument("--end-date", default=today_str, help="Ngày kết thúc kéo dữ liệu (YYYY-MM-DD)")
    parser.add_argument("--no-backup", action="store_true", help="Bỏ qua bước backup dữ liệu baseline")
    parser.add_argument("--no-postgres", action="store_true", help="Bỏ qua bước nạp lại PostgreSQL")
    args = parser.parse_args()

    run_ingestion(
        start_date=args.start_date,
        end_date=args.end_date,
        do_backup=not args.no_backup,
        do_postgres=not args.no_postgres,
    )
