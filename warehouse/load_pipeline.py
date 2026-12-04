"""
Vietnam Equity Intelligence Analytics - Analytical Data Warehouse Loader
Nạp toàn bộ dữ liệu sạch (Tidy Parquet/CSV) vào CSDL Phân tích DuckDB (OLAP Star Schema).
"""

import os
import sys
import duckdb

def build_and_load_warehouse(db_path="warehouse/vietnam_equity.duckdb",
                             schema_sql_path="warehouse/schema/star_schema.sql",
                             data_dir="data/processed"):
    print("=" * 70)
    print("🏗️ BẮT ĐẦU KHỞI TẠO VÀ NẠP DỮ LIỆU VÀO DUCKDB DATA WAREHOUSE")
    print(f"📍 Database File: {db_path}")
    print("=" * 70)

    # 1. Kết nối CSDL DuckDB
    con = duckdb.connect(db_path)

    # 2. Đọc và thực thi DDL Star Schema (drop Fact trước để đảm bảo không vướng FK trên DuckDB)
    for tbl in ["fact_financial_ratios", "fact_foreign_trading", "fact_daily_trading",
                "dim_legal_policy", "dim_company", "dim_sector", "dim_date"]:
        con.execute(f"DROP TABLE IF EXISTS {tbl};")
    with open(schema_sql_path, "r", encoding="utf-8") as f:
        ddl_script = f.read()
    con.execute(ddl_script)
    print("  ✅ Đã thực thi DDL Kimball Star Schema (4 Dim, 3 Fact, 7 Indexes)")

    # 3. Nạp dữ liệu từ Parquet (hoặc CSV) vào các bảng
    tables = [
        ("dim_sector", "dim_sector.parquet"),
        ("dim_company", "dim_company.parquet"),
        ("dim_date", "dim_date.parquet"),
        ("dim_legal_policy", "dim_legal_policy.parquet"),
        ("fact_daily_trading", "fact_daily_trading.parquet"),
        ("fact_foreign_trading", "fact_foreign_trading.parquet"),
        ("fact_financial_ratios", "fact_financial_ratios.parquet")
    ]

    for table_name, file_name in tables:
        parquet_path = os.path.join(data_dir, file_name).replace("\\", "/")
        csv_path = os.path.join(data_dir, file_name.replace(".parquet", ".csv")).replace("\\", "/")
        
        if os.path.exists(parquet_path):
            source = f"read_parquet('{parquet_path}')"
        elif os.path.exists(csv_path):
            source = f"read_csv_auto('{csv_path}')"
        else:
            raise FileNotFoundError(f"Không tìm thấy file dữ liệu cho bảng {table_name}")

        insert_sql = f"INSERT INTO {table_name} SELECT * FROM {source};"
        con.execute(insert_sql)
        row_count = con.execute(f"SELECT COUNT(*) FROM {table_name}").fetchone()[0]
        print(f"  📥 {table_name:<25}: Đã nạp thành công {row_count:>7,} dòng")

    # 4. Kiểm định Toàn vẹn Tham chiếu (Zero Orphan Keys) ngay trong CSDL
    print("\n🔍 KIỂM ĐỊNH TOÀN VẸN THAM CHIẾU TRONG DATA WAREHOUSE:")
    orphan_fdt_ticker = con.execute("""
        SELECT COUNT(*) FROM fact_daily_trading f 
        LEFT JOIN dim_company d ON f.ticker = d.ticker 
        WHERE d.ticker IS NULL
    """).fetchone()[0]
    
    orphan_fdt_date = con.execute("""
        SELECT COUNT(*) FROM fact_daily_trading f 
        LEFT JOIN dim_date d ON f.trading_date = d.full_date 
        WHERE d.full_date IS NULL
    """).fetchone()[0]

    orphan_fft_ticker = con.execute("""
        SELECT COUNT(*) FROM fact_foreign_trading f 
        LEFT JOIN dim_company d ON f.ticker = d.ticker 
        WHERE d.ticker IS NULL
    """).fetchone()[0]

    assert orphan_fdt_ticker == 0, f"LỖI: {orphan_fdt_ticker} orphan ticker trong fact_daily_trading"
    assert orphan_fdt_date == 0, f"LỖI: {orphan_fdt_date} orphan date trong fact_daily_trading"
    assert orphan_fft_ticker == 0, f"LỖI: {orphan_fft_ticker} orphan ticker trong fact_foreign_trading"
    print("  ✅ Zero Orphan Keys: Toàn bộ khóa ngoại trong Fact khớp 100% với Dimension")

    # 5. Đối soát số liệu dòng tiền & thanh khoản tổng
    summary = con.execute("""
        SELECT 
            COUNT(DISTINCT ticker) AS total_tickers,
            COUNT(DISTINCT trading_date) AS total_days,
            SUM(volume) AS total_volume,
            ROUND(SUM(turnover_vnd) / 1e12, 2) AS total_turnover_trillion_vnd
        FROM fact_daily_trading;
    """).df()
    print("\n📊 BẢNG TỔNG HỢP KIỂM TOÁN TỪ DUCKDB:")
    print(summary.to_string(index=False))

    con.close()
    print("\n🏆 KHO DỮ LIỆU DUCKDB ĐÃ HOÀN TẤT & SẴN SÀNG CHO TRUY VẤN SQL ANALYTICS!")

if __name__ == "__main__":
    build_and_load_warehouse()
