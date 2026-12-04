# <img src="decision_support/static/img/logo.svg" width="32" height="32" alt="VN30 Analytics" align="absmiddle" /> HỆ THỐNG PHÂN TÍCH THỊ TRƯỜNG CHỨNG KHOÁN VIỆT NAM & DÒNG TIỀN KHỐI NGOẠI (VN30 LIVE 11/2025 – 11/2026)

[![PostgreSQL 18](https://img.shields.io/badge/PostgreSQL-18.0-336791?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![DuckDB](https://img.shields.io/badge/DuckDB-1.0+-FFF000?logo=duckdb&logoColor=black)](https://duckdb.org/)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Power BI](https://img.shields.io/badge/Power_BI-Enterprise_Dashboard-F2C811?logo=powerbi&logoColor=black)](https://powerbi.microsoft.com/)
[![Apache ECharts 5](https://img.shields.io/badge/ECharts-5.0-AA344D?logo=apacheecharts&logoColor=white)](https://echarts.apache.org/)
[![Tests](https://img.shields.io/badge/QA_Tests-105%2F105_Passed-success)]()
[![Live Web App](https://img.shields.io/badge/Live_Demo-VN30_Analytics-1B365D?logo=render&logoColor=white)](https://vn30-analytics.onrender.com)

> **Định danh dự án**: `vietnam-equity-intelligence-analytics`  
> **Mục đích**: Dự án Thực hành & Xây dựng Portfolio Data Analyst (Lĩnh vực Tài chính – Chứng khoán)  
> **Phương pháp luận**: Live Market Ingestion & 5 DQ Gates $\rightarrow$ Kimball Star Schema $\rightarrow$ SQL Window Analytics $\rightarrow$ Power BI Dashboard (6 Trang · 81 DAX Measures) $\rightarrow$ Báo cáo Quản trị Minto BLUF & HER-A $\rightarrow$ Web Analytics & Backtest (5-Layer QA Gate)

---

## 📌 1. TỔNG QUAN DỰ ÁN & MỤC TIÊU PHÂN TÍCH

Dự án phân tích chuyên sâu thanh khoản, hành vi dòng tiền khối ngoại (Smart Money), luân chuyển dòng tiền 9 nhóm ngành ICB, ma trận định giá cơ bản (P/E, P/B, ROE) và tín hiệu kỹ thuật ngắn hạn (SMA20, vận tốc vòng quay, mùa vụ thứ trong tuần) trên rổ **30 cổ phiếu trọng điểm thị trường chứng khoán Việt Nam (HOSE & HNX)**.

Toàn bộ dữ liệu phân tích được thu thập và kiểm định trực tiếp từ nguồn thị trường thực tế:
* **Dữ liệu Giao dịch & Khối ngoại (Live `20/11/2025 – 19/11/2026`)**: **246 phiên giao dịch thực tế** (`7.380` dòng khớp lệnh OHLCV & `7.380` dòng giao dịch khối ngoại) thu thập tự động qua `scripts/ingest_live_market_data.py` từ CafeF (`PriceHistory.ashx`, `GDKhoiNgoai.ashx`).
* **Dữ liệu Tài chính Cơ bản (7 Quý `Q1/2025 – Q3/2026`)**: `210` bản ghi BCTC quý (Doanh thu, LNST, P/E, P/B, ROE, ROA, Vốn hóa) và khối lượng cổ phiếu lưu hành mới nhất từ Simplize (`fi/ratio`).
* **Khung Pháp lý Thị trường Vốn**: `10` văn bản quy phạm pháp luật trọng yếu (Thông tư `68/2024/TT-BTC` Non-prefunding, Quyết định `1726/QĐ-TTg` Nâng hạng FTSE, Nghị định `155/2020/NĐ-CP` Room ngoại FOL, Luật Đất đai `31/2024/QH15`, Chỉ thị `01/CT-NHNN`, Nghị định `72/2024/NĐ-CP`...).

Dự án triển khai trọn vẹn chu trình phân tích dữ liệu chuẩn doanh nghiệp:
1. **Data Wrangling & 5 Data Quality Gates**: Chuẩn hóa chuỗi ngày liên năm (`year_month`, `year_quarter`), tính áp lực mua/bán chủ động theo Close Location Value (CLV), xuất Tidy Parquet và kiểm định toàn vẹn 5 cổng chất lượng dữ liệu (công bố minh bạch các ngoại lệ nguồn live).
2. **Kimball Star Schema Data Modeling**: Thiết kế kho dữ liệu phân tích đồng bộ song song trên **DuckDB** và **PostgreSQL 18** gồm 4 Bảng Chiều (Dim) và 3 Bảng Sự Kiện (Fact) với đầy đủ Primary/Foreign Keys và B-Tree Indexes.
3. **Advanced SQL Analytics**: Triển khai 17 truy vấn SQL phân tích nâng cao (CTEs, Window Functions `ROWS BETWEEN 19 PRECEDING`, `LEAD()` T+1/T+2, `NTILE(4)`, Pareto 80/20, phân kỳ giá–khối lượng, Z-Score $+2\sigma$).
4. **Power BI Reporting & 81 Explicit DAX Measures**: Xây dựng Dashboard 6 trang chuẩn Enterprise (4 trang phân tích chính đồng bộ Sync Slicers, Trang 5 Drill-through `Chi tiết CP` 7 quý và Trang 6 nhúng trực tiếp ứng dụng Web qua TMDL).
5. **Ứng dụng Web Tra cứu & Backtest Danh mục (`decision_support/`)**: Ứng dụng Flask + Apache ECharts 5 chạy cục bộ và nhúng `iframe` trong Power BI (`?embed=1`), hỗ trợ tra cứu dữ liệu, so sánh đa mã, tra cứu công thức DAX và backtest NAV 246 phiên — được kiểm định qua **5-Layer QA Gate (105/105 tests PASS)**.

---

## 🏛️ 2. SƠ ĐỒ KIẾN TRÚC HỆ THỐNG TOÀN TRÌNH

```text
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                      END-TO-END EQUITY ANALYTICS ARCHITECTURE                          │
├────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                        │
│  [1. LIVE SOURCES]        CafeF (OHLCV & Khối ngoại 246 phiên)                         │
│                           Simplize (BCTC 7 quý Q1/2025–Q3/2026) + 10 Văn bản Pháp lý   │
│                                      │                                                 │
│  [2. WRANGLING & DQ]      scripts/ingest_live_market_data.py                           │
│                           scripts/quality_checks/validate_data_quality.py              │
│                           (5 DQ Gates, CLV Active Buy/Sell, year_month/year_quarter)   │
│                                      │                                                 │
│  [3. TIDY PARQUET]        4 Dimension Tables & 3 Fact Tables (Snappy Parquet)          │
│                                      │                                                 │
│  [4. DATA WAREHOUSE]      DUCKDB (Read-Only + External Access Locked) + POSTGRESQL 18  │
│                           ├── Star Schema: 4 Dim, 3 Fact, 0 Orphan Keys                │
│                           └── 17 SQL Analytical Queries (SMA20, T+1/T+2, Pareto, ROE)  │
│                                      ├─────────────────────────────┐                   │
│                                      ▼                             ▼                   │
│  [5. BI & DECISION APP]   POWER BI DESKTOP (6 TRANG)    VN30 ANALYTICS WEB (v2.3)      │
│                           ├── 81 Explicit DAX Measures  ├── Flask + ECharts 5 (Offline)│
│                           ├── 4 Nhóm Sync Slicers       ├── SQL Guardrails (Whitelist) │
│                           ├── Drill-through Trang 5     ├── Empirical Backtest 246d    │
│                           └── Nhúng Web Trang 6 (TMDL)  └── 104/104 Automated QA Tests │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 📂 3. CẤU TRÚC THƯ MỤC DỰ ÁN (PROJECT REPOSITORY)

```text
vietnam-equity-intelligence-analytics/
├── data/
│   ├── raw/                    # 7 tệp CSV live chuẩn hóa đầu vào (Read-Only)
│   ├── processed/              # 7 tệp Tidy Parquet đồng bộ 100% với DuckDB & PG18
│   └── archive_2024_baseline/  # Lưu trữ mốc lịch sử năm 2024 để đối chiếu
├── warehouse/                  # Hạ tầng Kho dữ liệu phân tích
│   ├── schema/                 # DDL Star Schema (star_schema.sql)
│   ├── load_pipeline.py        # Pipeline nạp đồng bộ DuckDB & PostgreSQL 18
│   └── vietnam_equity.duckdb   # CSDL DuckDB độc lập (Read-Only cho Web App)
├── scripts/                    # Mã nguồn thu thập, kiểm định và truy vấn SQL
│   ├── ingest_live_market_data.py # Thu thập dữ liệu live CafeF & Simplize
│   ├── quality_checks/         # Bộ kiểm định 5 Data Quality Gates
│   ├── wrangling/              # Chuẩn hóa dữ liệu & EDA
│   └── sql/                    # 17 truy vấn SQL nâng cao (analytical_insights.sql)
├── notebooks/                  # Jupyter Notebooks khảo sát EDA & chuẩn hóa
├── dashboards/                 # Hệ thống Báo cáo Power BI Enterprise (6 trang)
│   ├── Dashboard.pbix          # File báo cáo Power BI hoàn chỉnh
│   ├── dax/                    # 81 Explicit DAX Measures (.dax & .tmdl v2.1 / v2.2)
│   ├── themes/                 # Theme JSON (slate_emerald_enterprise.json)
│   ├── images/                 # Ảnh chụp 6 trang Dashboard thực tế
│   └── POWER_BI_WEB_INTEGRATION.md # Hướng dẫn nhúng Web & đồng bộ Slicer 1 chiều
├── decision_support/           # Ứng dụng Web Phân tích & Backtest Danh mục (v2.3)
│   ├── core/                   # Dual-DB, SQL Guardrails (Whitelist), Catalog, Chat Store
│   ├── engine/                 # Intent Router, Query Builder, Backtest Simulator, DAX Engine
│   ├── static/                 # CSS Clean Light/Dark, JS Controller, ECharts 5 offline
│   ├── templates/index.html    # Giao diện nghiên cứu & chế độ nhúng ?embed=1
│   ├── tests/                  # 104 tests tự động (57 chức năng + 47 đối kháng 5-Layer QA)
│   └── app.py                  # Flask server (chạy cục bộ hoặc deploy Render)
├── reports/                    # Báo cáo Quản trị & Tài liệu Phân tích
│   ├── EXECUTIVE_INSIGHTS_BRIEF.md       # Báo cáo Quản trị Minto BLUF & HER-A (CIO)
│   ├── PORTFOLIO_CASE_STUDY.md           # Hồ sơ Case Study chuẩn STAR
│   ├── SQL_ANALYTICS_FAIR_INSIGHTS.md    # Tổng hợp 17 bài toán SQL & phân tích FAIR
│   ├── DATA_UNDERSTANDING_REPORT.md      # Báo cáo khảo sát dữ liệu & phiên dị biệt
│   └── POWER_BI_DASHBOARD_DOCUMENTATION.md # Cẩm nang xây dựng & đối soát Power BI
├── DATA_DICTIONARY.md          # Từ điển dữ liệu 7 bảng Star Schema
└── README.md                   # Tài liệu tổng quan dự án
```

---

## 📊 4. MÔ HÌNH DỮ LIỆU KIMBALL STAR SCHEMA (DUCKDB & POSTGRESQL 18)

Kho dữ liệu thiết kế theo chuẩn **Kimball Dimensional Modeling** (4 Dim – 3 Fact, 6 quan hệ 1:N một chiều, 0 Orphan Keys):

### 4 Bảng Chiều (Dimension Tables):
* **`dim_sector`** (9 dòng): Chuẩn hóa 9 nhóm ngành ICB (`Ngân hàng`, `Bất động sản`, `Dịch vụ chứng khoán`, `Thép & Tài nguyên`, `Công nghệ thông tin`, `Bán lẻ & Tiêu dùng`, `Thực phẩm & Đồ uống`, `Dầu khí & Năng lượng`, `Bất động sản KCN`).
* **`dim_company`** (30 dòng): Danh mục 30 cổ phiếu đầu ngành kèm sàn niêm yết (`HOSE`/`HNX`), phân tầng vốn hóa (`Large Cap`/`Mid Cap`) và số cổ phiếu lưu hành mới nhất.
* **`dim_date`** (730 dòng): Lịch liên năm 2025–2026 (246 phiên giao dịch live), bổ sung `year_month` (`2025-11` → `2026-11`) và `year_quarter` (`2025-Q4` → `2026-Q4`) tránh gộp trùng liên năm.
* **`dim_legal_policy`** (10 dòng): Hệ thống 10 văn bản pháp lý thị trường vốn liên kết trực tiếp vào các bảng sự kiện.

### 3 Bảng Sự Kiện (Fact Tables):
1. **`fact_daily_trading`** (7.380 dòng — Grain: `trading_date + ticker`): Diễn biến OHLCV, `pct_change`, `turnover_vnd`, `active_buy_volume` và `active_sell_volume`.
2. **`fact_foreign_trading`** (7.380 dòng — Grain: `trading_date + ticker`): Khối lượng và giá trị mua, bán, mua/bán ròng khối ngoại (`Net = Buy - Sell` khớp 100%).
3. **`fact_financial_ratios`** (210 dòng — Grain: `fiscal_year + quarter + ticker`): Doanh thu, LNST, biên ròng, P/E, P/B, ROE, ROA và vốn hóa qua 7 quý (`2025-Q1` → `2026-Q3`).

---

## 💡 5. CÁC PHÁT HIỆN NGHIỆP VỤ TRỌNG TÂM (KEY FINDINGS)

Mọi nhận định tuân thủ cấu trúc **HER-A (Headline $\rightarrow$ Evidence $\rightarrow$ Root Cause $\rightarrow$ Action)**, đối soát 100% trên `warehouse/vietnam_equity.duckdb` cho chu kỳ **`20/11/2025 – 19/11/2026`**:

| STT | Chuyên đề | Phát hiện Cốt lõi & Số liệu Thực chứng | Khuyến nghị Hành động & Căn cứ Pháp lý |
|:---:|---|---|---|
| **1** | **Tập trung Thanh khoản & Trụ ngành** | Tổng GTGD đạt **2.449,45 nghìn tỷ VND** (62,32 tỷ CP); Top 5 mã (`VIC, HPG, VHM, FPT, SSI`) chiếm **36,28%**, Top 10 chiếm **58,50%**. **Ngân hàng** giữ trục neo **34,98%** (856,80T), Bất động sản **18,67%**, Dịch vụ CK **11,56%**. | Duy trì 35%–40% danh mục ở nhóm thanh khoản lõi (Ngân hàng, Thép, Bán lẻ đầu ngành) theo Chỉ thị `01/CT-NHNN` & Luật Đất đai `31/2024/QH15` để đảm bảo thoái vốn `< 2` phiên. |
| **2** | **Bán ròng Khối ngoại & Phân hóa Cực đoan** | Khối ngoại bán ròng **-76.646,80 tỷ VND** trong **12/13 tháng** (tỷ trọng tham gia **16,47%**): xả mạnh `FPT (-17,69T)`, `VHM (-16,67T)`, `ACB (-8,86T)` nhưng gom ngược dòng `HPG (+5,17T)`, `MBB (+3,14T)`, `MWG (+2,57T)`, `MSN (+2,47T)`, `VNM (+1,39T)`. | Tập trung vốn vào giao điểm *"Khối ngoại gom ròng + Value Champion"* (`HPG, MBB, MWG, VNM`), bám sát tiến độ nâng hạng theo TT `68/2024/TT-BTC` & QĐ `1726/QĐ-TTg`. |
| **3** | **Hiệu ứng Độ trễ Giảm giá T+1 / T+2** | Qua **1.191 lượt** khối ngoại bán ròng mạnh ($\le -50$ tỷ/mã/phiên), giá giảm **-0,856%** tại T0 và tiếp tục giảm ở **T+1 (-0,078%)** và **T+2 (-0,156%)**; ngược lại nhóm gom ròng mạnh (742 lượt) giữ quán tính dương ở T+1 (+0,042%) và T+2 (+0,023%). | Áp dụng kỷ luật **Chờ T+2**: cấm bắt đáy ngay trong phiên mã mục tiêu bị ngoại xả $\ge 50$ tỷ VND; chờ lực cung ngoại hạ nhiệt dưới 20 tỷ/phiên. |
| **4** | **Ma trận Định giá P/E vs ROE (Q3/2026)** | Ngưỡng trung vị **P/E 11,67x · ROE 17,67%** định danh **8 mã Value Champions** (`VHM, VNM, MWG, HDB, CTG, MBB, HPG, BID` với P/E `6,07x–11,50x`, ROE `18,94%–37,99%`), tách biệt khỏi nhóm định giá căng cứng (`STB` P/E 45,36x, ROE 2,41%) và Bẫy Giá Rẻ (`VND, KDH, PNJ`). | Phân bổ lõi **45%** vào nhóm Value Champions tăng trưởng LNST dương (`MBB, CTG, BID, HDB, VNM`) & **25%** nhóm chu kỳ ngoại gom (`HPG, MWG, MSN`); hạ tỷ trọng về 0% nhóm ROE yếu. |
| **5** | **Kỹ thuật SMA20 & Vòng quay Đầu cơ** | Phiên `19/11/2026`: **24/30 mã** đóng cửa dưới SMA20 (chỉ 6 mã trên SMA20: `KDH, FRT, NKG, VND, STB, SAB`). Nhóm Chứng khoán có vòng quay cực cao (`VND 214,13%`, `VCI 202,49%`, `SSI 197,92%`) nhưng giảm sâu nhất ngành (**-38,92%**). | Giải ngân rải lệnh 3 nhịp (`30%–30%–40%`), chỉ vào nhịp cuối khi giá cắt lên SMA20 kèm KL $> 1,2\times$ TB; loại bỏ các phiên Kéo xả ảo (178 phiên tăng $\ge 2\%$ nhưng KL $< 0,8\times$ TB). |
| **6** | **Hiệu ứng Ngày trong tuần (Weekday Effect)** | **Thứ Năm – Thứ Sáu** chịu **48,58%** tổng áp lực bán ròng ngoại cả năm (`-37,23T`); **Thứ Hai** chiết khấu bình quân **-0,365%**, trong khi **Thứ Tư** đạt thanh khoản cao nhất (**533,66T**) và tỷ suất dương cao nhất (**+0,459%**). | Lập lịch giải ngân tích lũy vào **chiều Thứ Sáu & sáng Thứ Hai**; ưu tiên cơ cấu hoặc chốt lời từng phần vào **Thứ Tư**. |
| **7** | **Backtest Danh mục 45/25/10/20% (246 phiên)** | Kiểm chứng thực tế trên 246 phiên: Tổ hợp **45% Ngân hàng lõi / 25% Value ngoài NH / 10% Tăng trưởng / 20% Tiền mặt** đạt **-3,68%** (vượt chuẩn VN30 Equal-Weight **-11,10%** tới **+7,42% Alpha**, Max Drawdown **-13,98%** vs **-22,98%**, Harmonic P/E **9,17x**). | Duy trì **20% tiền mặt dự phòng** cùng 3 kịch bản ứng phó Base (55%) / Bull (25%) / Bear (20%) và ngưỡng cắt lỗ kỷ luật `-7%` cho nhóm Chiến thuật. |

---

## 📈 6. HỆ THỐNG POWER BI DASHBOARD (6 TRANG PHÂN TÍCH)

Dashboard thiết kế chuẩn **Enterprise Slate & Navy (16:9)**, đồng bộ **4 nhóm Sync Slicers** (`Quý`, `Nhóm ngành`, `Phân tầng vốn hóa`, `Mã CP`), nút `Reset lọc` một chạm và nút mở rộng Web DSS động.

### 🖼️ Trực Quan Hóa Chi Tiết 6 Trang Báo Cáo:

#### Trang 1: Tổng Quan Thanh Khoản Thị Trường
> *Giám sát 2.449,45 nghìn tỷ GTGD, 62.320,16 triệu CP qua 246 phiên, nhịp khớp lệnh liên năm (11/2025 – 11/2026) và Top 10 mã hút tiền (Conditional Formatting ngưỡng 150T).*

![Trang 1: Tổng Quan Thanh Khoản](dashboards/images/trang_1_tong_quan_thanh_khoan.png)

---

#### Trang 2: Hành Vi Dòng Tiền Khối Ngoại
> *Theo dõi vị thế mua/bán ròng -76.646,80 tỷ (tỷ trọng 16,47%), đường lũy kế 13 tháng, biểu đồ Tornado Top 5 gom ròng vs Top 5 bán tháo và Callout pháp lý động (TT 68/2024, QĐ 1726, NĐ 155).*

![Trang 2: Hành Vi Dòng Tiền Khối Ngoại](dashboards/images/trang_2_dong_tien_khoi_ngoai.png)

---

#### Trang 3: Luân Chuyển Nhóm Ngành (Sector Rotation)
> *Bản đồ thị phần Treemap 9 ngành ICB, cơ cấu dịch chuyển tỷ trọng qua 5 quý (`2025-Q4` → `2026-Q4`) và tương quan Thanh khoản vs Tỷ suất sinh lời tích lũy.*

![Trang 3: Luân Chuyển Nhóm Ngành](dashboards/images/trang_3_luan_chuyen_nhom_nganh.png)

---

#### Trang 4: Định Giá P/E – ROE & Tín Hiệu Kỹ Thuật
> *Ma trận tứ phân vị P/E vs ROE kèm 2 đường Trung vị động (11,67x & 17,67%), độ lệch SMA20 phiên 19/11/2026, bảng mùa vụ thứ trong tuần và Top 5 vận tốc vòng quay cổ phiếu.*

![Trang 4: Định Giá & Kỹ Thuật](dashboards/images/trang_4_dinh_gia_ky_thuat.png)

---

#### Trang 5: Hồ Sơ Chi Tiết Cổ Phiếu (Drill-through Stock Tear Sheet)
> *Mở qua chuột phải `Drill through → Chi tiết CP` từ bất kỳ mã nào ở Trang 1–4: 5 KPI động, biểu đồ Giá + SMA20 + KL, dòng tiền ngoại tháng & lũy kế và lịch sử BCTC 7 quý (`Q1/2025 – Q3/2026`).*

![Trang 5: Chi Tiết Cổ Phiếu (SSI)](dashboards/images/trang_5_chi_tiet_co_phieu.png)

---

#### Trang 6: Trợ Lý Phân Tích Web Nhúng Trực Tiếp Trong Power BI
> *Nhúng trực tiếp ứng dụng Web `decision_support/` qua Visual `HTML Content` & Measure `[DSS Embed HTML]` (`?embed=1`), đồng bộ 1 chiều 4 Slicer Power BI → Web để tra cứu, so sánh đa mã, hỏi công thức DAX và backtest danh mục ngay trong báo cáo.*

![Trang 6: Trợ Lý Phân Tích Web Nhúng Power BI](dashboards/images/trang_6_tro_ly_phan_tich_web.png)

---

### Điểm nhấn Kỹ thuật DAX Nâng cao:
* **81 Explicit DAX Measures** phân chia trong 10 Display Folders (`01` → `10`), **0 Implicit Aggregation**, 100% phép chia an toàn qua `DIVIDE()`.
* **Liên thông Slicer Quý $\rightarrow$ BCTC**: `[Selected Fiscal Year]` và `[Selected Quarter]` tự động ánh xạ kỳ giao dịch đang lọc sang kỳ BCTC gần nhất đã công bố (`<=` kỳ lọc).
* **Tích hợp Web 1 chiều qua TMDL (`web_integration_v2_2.tmdl`)**: Tự động ghép Slicer vào URL query params (`?embed=1&quarter=...&sector=...&market_cap_tier=...&ticker=...`) cho cả Trang 6 và nút `Mở Trợ lý Web ↗`.

---

## 🖥️ 7. ỨNG DỤNG WEB PHÂN TÍCH & BACKTEST (`decision_support/` — v2.3)

Ứng dụng web nội bộ xây dựng bằng **Python/Flask + Apache ECharts 5 (offline) + DuckDB Read-Only / PostgreSQL 18**, hỗ trợ chạy độc lập lẫn nhúng `iframe` trong Power BI:
* **SQL Security Guardrails**: Khóa `SET enable_external_access = false` ở tầng DuckDB, thực thi whitelist `ALLOWED_TABLES`, tách chuỗi literal trước khi quét từ khóa/comment và chỉ kẹp `LIMIT` ở truy vấn ngoài cùng (`depth = 0`).
* **Tra cứu & Đối soát Thực chứng**: 13 nhóm bài toán cục bộ (`< 30ms`), hỗ trợ so sánh đa mã (biểu đồ cột nhóm trục Y kép), hồ sơ chi tiết cổ phiếu, kho tri thức 81 DAX Measures từ `dashboards/dax/`, và nhánh Gemini Grounded Text-to-SQL (tùy chọn khi cấu hình `GEMINI_API_KEY`).
* **Empirical Portfolio Simulator**: Backtest thực chứng trên 246 phiên với Harmonic Weighted P/E, Sharpe năm hóa CAGR, Max Drawdown tính từ vốn gốc và chuẩn hóa trọng số an toàn (không sinh tiền mặt âm, chặn `NaN`/`Infinity`).
* **Kiểm thử 5-Layer QA Gate**: **104/104 tests PASS** (gồm 57 test chức năng và 47 regression tests đối kháng về bảo mật, đối soát số liệu chéo, toán tài chính và chế độ nhúng Power BI).

---

## 🚀 8. HƯỚNG DẪN CÀI ĐẶT & KHỞI CHẠY (QUICK START)

### Bước 1: Cài đặt Môi trường Python
```powershell
cd vietnam-equity-intelligence-analytics
pip install -r requirements.txt
```

### Bước 2: Kiểm định Dữ liệu & Kho Phân tích
```powershell
# Chạy 5 Data Quality Gates trên dữ liệu live
python scripts/quality_checks/validate_data_quality.py

# Nạp đồng bộ DuckDB & PostgreSQL 18 (tùy chọn khi cập nhật dữ liệu mới)
python warehouse/load_pipeline.py
```

### Bước 3: Chạy Bộ Kiểm thử Toàn diện (104 Tests) & Khởi chạy Web App
```powershell
# Chạy toàn bộ 104 tests (57 chức năng + 47 đối kháng 5-Layer QA)
python -m pytest decision_support/tests/ -v

# Khởi chạy ứng dụng Web tại http://localhost:8501 (hoặc dùng run.bat)
python -m decision_support.app
```

### Bước 4: Mở Báo cáo Power BI
* Mở tệp `dashboards/Dashboard.pbix` bằng **Power BI Desktop**.
* Bấm **Refresh** để đồng bộ dữ liệu live mới nhất; tham khảo [dashboards/POWER_BI_WEB_INTEGRATION.md](dashboards/POWER_BI_WEB_INTEGRATION.md) để cấu hình URL nhúng Trang 6.

---

## 🎯 9. BẢNG ĐỐI SOÁT TÍNH TOÀN VẸN SỐ LIỆU (DATA RECONCILIATION)

| Chỉ tiêu Kiểm toán (`20/11/2025 – 19/11/2026`) | Raw CSV | Tidy Parquet | DuckDB / PG18 | Power BI DAX | Web DSS (v2.3) | Độ Lệch | Kết Luận |
|---|---:|---:|---:|---:|---:|:---:|:---:|
| **Tổng GTGD (30 mã · 246 phiên)** | 2.449,45T | 2.449,45T | 2.449,45T | 2.449,45T | 2.449,45T | **0,00** | Khớp 100% |
| **Tổng Khối lượng khớp lệnh** | 62,32 tỷ CP | 62,32 tỷ CP | 62,32 tỷ CP | 62,32 tỷ CP | 62,32 tỷ CP | **0,00** | Khớp 100% |
| **Khối ngoại Mua / Bán ròng** | -76.646,80 tỷ | -76.646,80 tỷ | -76.646,80 tỷ | -76.646,80 tỷ | -76.646,80 tỷ | **0,00** | Khớp 100% |
| **Tỷ trọng tham gia khối ngoại** | 16,47% | 16,47% | 16,47% | 16,47% | 16,47% | **0,00%** | Khớp 100% |
| **Tỷ trọng thanh khoản Ngân hàng** | 34,98% | 34,98% | 34,98% | 34,98% | 34,98% | **0,00%** | Khớp 100% |
| **Trung vị P/E · Trung vị ROE (Q3/2026)** | 11,67x · 17,67% | 11,67x · 17,67% | 11,67x · 17,67% | 11,67x · 17,67% | 11,67x · 17,67% | **0,00** | Khớp 100% |
| **Số mã trên SMA20 (`19/11/2026`)** | 6 / 30 mã | 6 / 30 mã | 6 / 30 mã | 6 / 30 mã | 6 / 30 mã | **0** | Khớp 100% |

---

## 👨‍💻 THÔNG TIN TÁC GIẢ & LIÊN HỆ

* **Họ và tên**: Nguyễn Hoàng Thanh Tâm
* **Vai trò**: Data Analyst
* **Email**: [tamnguyen130620004@gmail.com](mailto:tamnguyen130620004@gmail.com)
* **GitHub Repository**: [vietnam-equity-intelligence-analytics](https://github.com/thanhtam1306/vietnam-equity-intelligence-analytics)

### 📚 Tài Liệu Báo Cáo & Đặc Tả Kỹ Thuật:
* [Slide Tóm Tắt Kết Quả Phân Tích VN30 — 12 Trang PDF (executive_presentation.pdf)](reports/executive_presentation.pdf) · [Bản PowerPoint (.pptx)](reports/executive_presentation.pptx) · [Bản Trình Chiếu Web (.html)](reports/executive_presentation.html)
* [Báo Cáo Quản Trị Điều Hành Minto BLUF & HER-A (EXECUTIVE_INSIGHTS_BRIEF.md)](reports/EXECUTIVE_INSIGHTS_BRIEF.md)
* [Hồ Sơ Case Study Dự Án Chuẩn STAR (PORTFOLIO_CASE_STUDY.md)](reports/PORTFOLIO_CASE_STUDY.md)
* [Tổng Hợp 17 Bài Toán SQL & Phân Tích FAIR (SQL_ANALYTICS_FAIR_INSIGHTS.md)](reports/SQL_ANALYTICS_FAIR_INSIGHTS.md)
* [Từ Điển Dữ Liệu 7 Bảng Star Schema (DATA_DICTIONARY.md)](DATA_DICTIONARY.md)
* [Cẩm Nang Power BI & Tích Hợp Web DSS (POWER_BI_WEB_INTEGRATION.md)](dashboards/POWER_BI_WEB_INTEGRATION.md)
