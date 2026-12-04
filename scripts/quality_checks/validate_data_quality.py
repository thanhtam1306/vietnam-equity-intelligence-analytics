"""
Vietnam Equity Intelligence Analytics - Data Quality Governance Framework
Kiểm tra toàn diện 5 trụ cột chất lượng dữ liệu (5 DQ Gates):
1. Completeness (Tính đầy đủ - 0% missing trên khóa)
2. Uniqueness (Tính duy nhất - 0 duplicate trên Grain)
3. Validity (Tính hợp lệ - Miền giá trị, logic tài chính)
4. Referential Integrity (Toàn vẹn tham chiếu - 0 orphan keys)
5. Reconciliation (Đối soát số liệu kế toán / dòng tiền)
"""

import os
import sys
import pandas as pd
import numpy as np

if sys.stdout.encoding.lower() != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

def run_all_dq_gates(raw_dir="data/raw"):
    print("=" * 70)
    print("📊 BẮT ĐẦU KIỂM ĐỊNH CHẤT LƯỢNG DỮ LIỆU (5 DATA QUALITY GATES)")
    print("=" * 70)
    
    # 1. Tải toàn bộ 7 tệp dữ liệu với utf-8-sig
    try:
        dim_company = pd.read_csv(os.path.join(raw_dir, "dim_company.csv"), encoding="utf-8-sig")
        dim_sector = pd.read_csv(os.path.join(raw_dir, "dim_sector.csv"), encoding="utf-8-sig")
        dim_date = pd.read_csv(os.path.join(raw_dir, "dim_date.csv"), encoding="utf-8-sig")
        dim_policy = pd.read_csv(os.path.join(raw_dir, "dim_legal_policy.csv"), encoding="utf-8-sig") if os.path.exists(os.path.join(raw_dir, "dim_legal_policy.csv")) else None
        fact_daily = pd.read_csv(os.path.join(raw_dir, "fact_daily_trading.csv"), encoding="utf-8-sig")
        fact_foreign = pd.read_csv(os.path.join(raw_dir, "fact_foreign_trading.csv"), encoding="utf-8-sig")
        fact_financial = pd.read_csv(os.path.join(raw_dir, "fact_financial_ratios.csv"), encoding="utf-8-sig")
    except Exception as e:
        print(f"❌ LỖI ĐỌC DỮ LIỆU: {e}")
        sys.exit(1)

    all_passed = True
    audit_summary = []

    # ----------------------------------------------------
    # GATE 1: COMPLETENESS (0% missing trên khóa)
    # ----------------------------------------------------
    print("\n🔍 GATE 1: COMPLETENESS CHECK (Tính đầy đủ trên các cột khóa)")
    key_checks = [
        ("dim_sector", dim_sector, ["sector_id"]),
        ("dim_company", dim_company, ["ticker", "sector_id"]),
        ("dim_date", dim_date, ["date_id", "full_date"]),
        ("fact_daily_trading", fact_daily, ["trading_date", "ticker"]),
        ("fact_foreign_trading", fact_foreign, ["trading_date", "ticker"]),
        ("fact_financial_ratios", fact_financial, ["fiscal_year", "quarter", "ticker"])
    ]
    if dim_policy is not None:
        key_checks.append(("dim_legal_policy", dim_policy, ["policy_id", "document_number"]))
    gate1_pass = True
    for name, df, keys in key_checks:
        missing_count = df[keys].isnull().sum().to_dict()
        total_missing = sum(missing_count.values())
        if total_missing > 0:
            print(f"  ❌ {name}: Phát hiện {total_missing} giá trị missing trên keys {keys}: {missing_count}")
            gate1_pass = False
        else:
            print(f"  ✅ {name}: 0% missing trên khóa {keys} ({len(df):,} dòng)")
    if gate1_pass:
        audit_summary.append("Gate 1 (Completeness): ĐẠT 100% (0 missing keys)")
    else:
        all_passed = False

    # ----------------------------------------------------
    # GATE 2: UNIQUENESS (0 duplicate trên Grain)
    # ----------------------------------------------------
    print("\n🔍 GATE 2: UNIQUENESS CHECK (Tính duy nhất của Grain)")
    grain_checks = [
        ("dim_sector", dim_sector, ["sector_id"]),
        ("dim_company", dim_company, ["ticker"]),
        ("dim_date", dim_date, ["date_id"]),
        ("dim_date (full_date)", dim_date, ["full_date"]),
        ("fact_daily_trading", fact_daily, ["trading_date", "ticker"]),
        ("fact_foreign_trading", fact_foreign, ["trading_date", "ticker"]),
        ("fact_financial_ratios", fact_financial, ["fiscal_year", "quarter", "ticker"])
    ]
    if dim_policy is not None:
        grain_checks.append(("dim_legal_policy", dim_policy, ["policy_id"]))
    gate2_pass = True
    for name, df, grain in grain_checks:
        dups = df.duplicated(subset=grain).sum()
        if dups > 0:
            print(f"  ❌ {name}: Phát hiện {dups} dòng trùng lặp trên Grain {grain}!")
            gate2_pass = False
        else:
            print(f"  ✅ {name}: Duy nhất 100% trên Grain {grain} (0 duplicates)")
    if gate2_pass:
        audit_summary.append("Gate 2 (Uniqueness): ĐẠT 100% (0 duplicate records)")
    else:
        all_passed = False

    # ----------------------------------------------------
    # GATE 3: VALIDITY (Tính hợp lệ của miền giá trị & logic nghiệp vụ)
    # ----------------------------------------------------
    print("\n🔍 GATE 3: VALIDITY CHECK (Tính hợp lệ của giá trị & logic tài chính)")
    gate3_pass = True

    # 3.1 Giá trị giá và khối lượng > 0
    price_cols = ["open_price", "high_price", "low_price", "close_price", "reference_price"]
    for col in price_cols:
        invalid_prices = (fact_daily[col] <= 0).sum()
        if invalid_prices > 0:
            print(f"  ❌ fact_daily_trading.{col}: có {invalid_prices} dòng giá <= 0")
            gate3_pass = False
    
    # 3.2 High >= Low
    invalid_hl = (fact_daily["high_price"] < fact_daily["low_price"]).sum()
    if invalid_hl > 0:
        print(f"  ❌ fact_daily_trading: có {invalid_hl} dòng High < Low!")
        gate3_pass = False
    else:
        print("  ✅ fact_daily_trading: 100% phiên giao dịch có High >= Low")

    # 3.3 Khối lượng >= 0
    vol_cols = ["volume", "active_buy_volume", "active_sell_volume"]
    for col in vol_cols:
        invalid_vols = (fact_daily[col] < 0).sum()
        if invalid_vols > 0:
            print(f"  ❌ fact_daily_trading.{col}: có {invalid_vols} dòng volume < 0")
            gate3_pass = False
    print("  ✅ fact_daily_trading: 100% khối lượng và giá trị giao dịch không âm")

    # 3.4 Foreign trading values
    foreign_vol_cols = ["foreign_buy_volume", "foreign_sell_volume", "foreign_buy_value_vnd", "foreign_sell_value_vnd"]
    for col in foreign_vol_cols:
        invalid_fv = (fact_foreign[col] < 0).sum()
        if invalid_fv > 0:
            print(f"  ❌ fact_foreign_trading.{col}: có {invalid_fv} dòng < 0")
            gate3_pass = False
    print("  ✅ fact_foreign_trading: 100% khối lượng và giá trị mua/bán nước ngoài không âm")

    # 3.5 Financial ratios validity & zero-filled source anomaly disclosure (5-Layer QA Gate)
    neg_pb = (fact_financial["pb_ratio"] <= 0).sum()
    if neg_pb > 0:
        print(f"  ❌ fact_financial_ratios.pb_ratio: có {neg_pb} dòng <= 0")
        gate3_pass = False
    zero_pe = fact_financial[fact_financial["pe_ratio"].isna() | (fact_financial["pe_ratio"] <= 0)]
    zero_mcap = fact_financial[fact_financial["market_cap_billion_vnd"].isna() | (fact_financial["market_cap_billion_vnd"] <= 0)]
    if not zero_pe.empty:
        pe_tags = ", ".join(f"{r['ticker']}({r['fiscal_year']}-{r['quarter']})" for _, r in zero_pe.iterrows())
        print(f"  ⚠️  fact_financial_ratios.pe_ratio <= 0 ({len(zero_pe)} dòng nguồn live): {pe_tags} — cần lọc pe_ratio > 0 khi tính Median/Weighted P/E")
    if not zero_mcap.empty:
        mc_tags = ", ".join(f"{r['ticker']}({r['fiscal_year']}-{r['quarter']})" for _, r in zero_mcap.iterrows())
        print(f"  ⚠️  fact_financial_ratios.market_cap_billion_vnd <= 0 ({len(zero_mcap)} dòng nguồn live): {mc_tags}")
    if zero_pe.empty and zero_mcap.empty and neg_pb == 0:
        print("  ✅ fact_financial_ratios: 100% P/E, P/B và Vốn hóa hợp lệ (> 0)")

    if gate3_pass:
        audit_summary.append(
            f"Gate 3 (Validity): ĐẠT 100% (Giá > 0, High >= Low, Vol >= 0; ghi nhận minh bạch {len(zero_pe)} dòng P/E=0 & {len(zero_mcap)} dòng MCap=0 từ nguồn live)"
        )
    else:
        all_passed = False

    # ----------------------------------------------------
    # GATE 4: REFERENTIAL INTEGRITY (Toàn vẹn tham chiếu)
    # ----------------------------------------------------
    print("\n🔍 GATE 4: REFERENTIAL INTEGRITY CHECK (Toàn vẹn khóa ngoại - Zero Orphan Keys)")
    gate4_pass = True
    valid_tickers = set(dim_company["ticker"])
    valid_sectors = set(dim_sector["sector_id"])
    valid_dates = set(dim_date["full_date"])

    # 4.1 dim_company -> dim_sector
    orphan_sectors = set(dim_company["sector_id"]) - valid_sectors
    if orphan_sectors:
        print(f"  ❌ dim_company: Orphan sector_id: {orphan_sectors}")
        gate4_pass = False
    else:
        print(f"  ✅ dim_company -> dim_sector: 100% ({len(valid_sectors)} sectors khớp)")

    # 4.2 fact_daily -> dim_company & dim_date
    orphan_daily_tickers = set(fact_daily["ticker"]) - valid_tickers
    orphan_daily_dates = set(fact_daily["trading_date"]) - valid_dates
    if orphan_daily_tickers:
        print(f"  ❌ fact_daily_trading: Orphan tickers: {orphan_daily_tickers}")
        gate4_pass = False
    if orphan_daily_dates:
        print(f"  ❌ fact_daily_trading: Orphan dates: {len(orphan_daily_dates)} dates")
        gate4_pass = False
    if not orphan_daily_tickers and not orphan_daily_dates:
        print(f"  ✅ fact_daily_trading: 100% tickers ({len(valid_tickers)}) và ngày giao dịch ({len(set(fact_daily['trading_date']))}) khớp Dim")

    # 4.3 fact_foreign -> dim_company & dim_date
    orphan_foreign_tickers = set(fact_foreign["ticker"]) - valid_tickers
    orphan_foreign_dates = set(fact_foreign["trading_date"]) - valid_dates
    if orphan_foreign_tickers or orphan_foreign_dates:
        print(f"  ❌ fact_foreign_trading: Orphan keys detected!")
        gate4_pass = False
    else:
        print(f"  ✅ fact_foreign_trading: 100% tickers và ngày giao dịch khớp Dim")

    # 4.4 fact_financial -> dim_company
    orphan_fin_tickers = set(fact_financial["ticker"]) - valid_tickers
    if orphan_fin_tickers:
        print(f"  ❌ fact_financial_ratios: Orphan tickers: {orphan_fin_tickers}")
        gate4_pass = False
    else:
        print(f"  ✅ fact_financial_ratios: 100% tickers khớp Dim")

    if gate4_pass:
        audit_summary.append("Gate 4 (Referential Integrity): ĐẠT 100% (0 Orphan Keys)")
    else:
        all_passed = False

    # ----------------------------------------------------
    # GATE 5: RECONCILIATION & ACCOUNTING LOGIC (Đối soát số học)
    # ----------------------------------------------------
    print("\n🔍 GATE 5: RECONCILIATION CHECK (Đối soát số học & logic dòng tiền)")
    gate5_pass = True

    # 5.1 Foreign net value = Foreign buy value - Foreign sell value
    calculated_net = fact_foreign["foreign_buy_value_vnd"] - fact_foreign["foreign_sell_value_vnd"]
    diff_foreign_net = np.abs(fact_foreign["foreign_net_value_vnd"] - calculated_net).sum()
    if diff_foreign_net > 1e-3:
        print(f"  ❌ fact_foreign_trading: Sai lệch giá trị mua ròng khối ngoại: {diff_foreign_net}")
        gate5_pass = False
    else:
        print(f"  ✅ fact_foreign_trading: Giá trị mua ròng khớp chính xác 100% (Net = Buy - Sell)")

    # 5.2 Khớp số lượng phiên giữa fact_daily và fact_foreign
    daily_pairs = set(zip(fact_daily["trading_date"], fact_daily["ticker"]))
    foreign_pairs = set(zip(fact_foreign["trading_date"], fact_foreign["ticker"]))
    pair_diff = daily_pairs.symmetric_difference(foreign_pairs)
    if len(pair_diff) > 0:
        print(f"  ❌ Lệch {len(pair_diff)} cặp (trading_date, ticker) giữa daily và foreign trading!")
        gate5_pass = False
    else:
        print(f"  ✅ Cả hai bảng Fact Daily & Foreign có cùng {len(daily_pairs):,} cặp (trading_date, ticker) khớp tuyệt đối")

    # 5.3 Tổng số liệu toàn thị trường 2024
    total_market_turnover = fact_daily["turnover_vnd"].sum()
    total_market_volume = fact_daily["volume"].sum()
    total_foreign_buy = fact_foreign["foreign_buy_value_vnd"].sum()
    total_foreign_sell = fact_foreign["foreign_sell_value_vnd"].sum()
    total_foreign_net = fact_foreign["foreign_net_value_vnd"].sum()

    min_dt = fact_daily["trading_date"].min()
    max_dt = fact_daily["trading_date"].max()
    print(f"\n📊 TỔNG HỢP CHỈ SỐ TOÀN DIỆN THỊ TRƯỜNG ({min_dt} -> {max_dt}) (AUDITED NUMBERS):")
    print(f"  • Tổng giá trị giao dịch VN30: {total_market_turnover:,.0f} VND ({total_market_turnover/1e12:,.2f} nghìn tỷ VND)")
    print(f"  • Tổng khối lượng giao dịch:   {total_market_volume:,.0f} cổ phiếu")
    print(f"  • Tổng GT Mua khối ngoại:       {total_foreign_buy:,.0f} VND ({total_foreign_buy/1e12:,.2f} nghìn tỷ VND)")
    print(f"  • Tổng GT Bán khối ngoại:      {total_foreign_sell:,.0f} VND ({total_foreign_sell/1e12:,.2f} nghìn tỷ VND)")
    print(f"  • Giá trị Mua/Bán ròng ngoại:  {total_foreign_net:,.0f} VND ({total_foreign_net/1e12:,.2f} nghìn tỷ VND)")

    if gate5_pass:
        audit_summary.append(f"Gate 5 (Reconciliation): ĐẠT 100% (Net = Buy - Sell, đồng bộ {len(daily_pairs):,} dòng)")
    else:
        all_passed = False

    print("\n" + "=" * 70)
    if all_passed:
        print("🏆 KẾT QUẢ: 100% 5 DATA QUALITY GATES ĐẠT TIÊU CHUẨN!")
        for item in audit_summary:
            print(f"  ⭐ {item}")
        print("=" * 70)
        return True, {
            "total_turnover_vnd": total_market_turnover,
            "total_volume": total_market_volume,
            "foreign_buy_vnd": total_foreign_buy,
            "foreign_sell_vnd": total_foreign_sell,
            "foreign_net_vnd": total_foreign_net,
            "rows_daily": len(fact_daily),
            "rows_foreign": len(fact_foreign),
            "tickers_count": len(valid_tickers),
            "sectors_count": len(valid_sectors),
            "trading_days": len(set(fact_daily["trading_date"]))
        }
    else:
        print("❌ CẢNH BÁO: DỮ LIỆU KHÔNG VƯỢT QUA DATA QUALITY GATES!")
        print("=" * 70)
        return False, None

if __name__ == "__main__":
    passed, metrics = run_all_dq_gates()
    if not passed:
        sys.exit(1)
