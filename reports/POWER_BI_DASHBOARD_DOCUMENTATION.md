# 🛠️ TÀI LIỆU ĐẶC TẢ & HƯỚNG DẪN VẬN HÀNH POWER BI (ENTERPRISE v2.1)
## KIẾN TRÚC 5 TRANG, 77 EXPLICIT MEASURES & DRILL-THROUGH STOCK TEAR SHEET
### Dự án: Vietnam Equity Intelligence & Capital Flow Analytics (Live `20/11/2025 – 19/11/2026`)

> **Mục tiêu tài liệu**: Đặc tả đầy đủ kiến trúc Semantic Model, danh mục Display Folders, cấu trúc Field Mapping cho cả 5 trang báo cáo và bảng số liệu đối soát thực tế (Sanity Check) để kiểm định tức thì sau mỗi lần Refresh dữ liệu mới.  
> **File Báo cáo gốc**: [dashboards/Dashboard.pbix](file:///c:/vietnam-equity-intelligence-analytics/dashboards/Dashboard.pbix)  
> **Bộ DAX & TMDL**: [enterprise_measures.dax](file:///c:/vietnam-equity-intelligence-analytics/dashboards/dax/enterprise_measures.dax), [dynamic_titles.tmdl](file:///c:/vietnam-equity-intelligence-analytics/dashboards/dax/dynamic_titles.tmdl), [enterprise_upgrade_v2.tmdl](file:///c:/vietnam-equity-intelligence-analytics/dashboards/dax/enterprise_upgrade_v2.tmdl), [model_polish_v2_1.tmdl](file:///c:/vietnam-equity-intelligence-analytics/dashboards/dax/model_polish_v2_1.tmdl)  
> **Theme áp dụng**: [slate_emerald_enterprise.json](file:///c:/vietnam-equity-intelligence-analytics/dashboards/themes/slate_emerald_enterprise.json) (`Vietnam Equity Intelligence - Slate & Emerald`, nền sáng `#F8F9FA`, chữ `#1E293B`)

---

## ⚙️ 1. KIẾN TRÚC SEMANTIC MODEL & CHUẨN ENTERPRISE

- **Mô hình Kimball Star Schema (4 Dim, 3 Fact)**:
  - **Dimensions**: `dim_date` (`730` ngày, `year_month`, `year_quarter`, tắt Auto Date/Time), `dim_company` (`30` mã VN30), `dim_sector` (`9` nhóm ngành ICB), `dim_legal_policy` (`10` văn bản pháp quy).
  - **Facts**: `fact_daily_trading` (`7.380` phiên), `fact_foreign_trading` (`7.380` phiên), `fact_financial_ratios` (`210` bản ghi 7 quý `Q1/2025 – Q3/2026`).
  - **Quan hệ**: 6/6 quan hệ `1:N`, Single-direction cross-filter, `Active = True`.
- **77 Explicit DAX Measures** gom vào bảng ảo `_Measures`, chia thành **8 Display Folders** (0 lỗi, 0 Implicit Aggregation trên cột số):
  1. `01. Executive Liquidity KPIs`
  2. `02. Foreign Smart Money Flows` *(gồm `[Is TopBottom 5 Foreign Net]`)*
  3. `03. Sector Dynamics & Rotation`
  4. `04. Valuation & Financial Ratios` *(gồm `[Average P/E Ratio]`, `[Median P/E Ratio]`, `[Weighted P/E Ratio]`)*
  5. `05. Technical Indicators & Momentum` *(gồm `[Cumulative Return (%)]`, `[Price vs SMA 20 Divergence (%)]`)*
  6. `07. Dynamic Titles & Subtitles` *(Banner, Title, Subtitle, Policy Callout & `Latest Data Status Label`)*
  7. `08. Period-over-Period Deltas` *(so sánh QoQ nếu lọc 1 quý, hoặc 30 phiên gần nhất vs 30 phiên trước)*
  8. `09. Stock Tear Sheet` *(bộ 9 measure phục vụ Trang 5 Drill-through & lịch sử 7 quý BCTC)*
- **Thanh Sidebar & Sync Slicers đồng bộ 100% trên cả 4 trang chính**:
  - `Page Navigator` (dọc, 4 trang chính; Trang 5 ẩn `HiddenInViewMode`).
  - 4 nhóm Sync Slicers (`fieldChanges = True, filterChanges = True`): **Quý** (`dim_date[year_quarter]`), **Nhóm ngành** (`dim_sector[sector_short]`), **Phân tầng vốn hóa** (`dim_company[market_cap_tier]`), **Mã CP** (`dim_company[ticker]`).
  - Nút native **Reset lọc (`Clear all slicers`)** ở đáy sidebar + nhãn động **`[Latest Data Status Label]`** trên header cả 5 trang.

---

## 📊 2. ĐẶC TẢ CHI TIẾT 5 TRANG & SỐ LIỆU ĐỐI SOÁT (SANITY CHECK)

### TRANG 1: `Tổng quan` (Market Overview & Liquidity Pulse)
- **Banner động (`fx`)**: `[Dynamic Banner P1]`
- **4 KPI Cards (`cardVisual`)**:
  1. **Tổng GTGD (Nghìn tỷ)**: `[Total Turnover (Trillion VND)]` | Subtitle `fx`: `[Dynamic Sub P1 Turnover]` → **Sanity Check: `2.449,45`**
  2. **Tổng KLGD (Triệu CP)**: `[Total Volume (Million Shares)]` | Subtitle `fx`: `[Dynamic Sub P1 Volume]` → **Sanity Check: `62.320,16`**
  3. **Số Phiên Giao Dịch**: `[Trading Days Count]` | Subtitle `fx`: `[Dynamic Sub P1 Days]` → **Sanity Check: `246`**
  4. **GTGD Bình Quân Phiên (Tỷ VND)**: `[Daily Avg Turnover (Billion VND)]` | Subtitle `fx`: `[Daily Avg Turnover Delta Label]` (màu động `[Daily Avg Turnover Delta Color]`) → **Sanity Check: `9.957,12`** (`▼ -19.1% vs 30 phiên trước`)
- **Visual 1 — Combo Chart (`lineClusteredColumnComboChart`)**:
  - X-axis: `dim_date[year_month]` (Sort Ascending `2025-11 → 2026-11`)
  - Column Y: `[Total Turnover (Trillion VND)]` | Line Y: `[Total Volume (Million Shares)]` | Tooltips: `[Daily Avg Turnover (Billion VND)]`
  - Title `fx`: `[Dynamic Title P1 Monthly]` → **Sanity Check**: Đỉnh thanh khoản tại `2026-01` (**328,63T**).
- **Visual 2 — Horizontal Bar Chart Top 10 (`clusteredBarChart`)**:
  - Y-axis: `dim_company[ticker]` | X-axis: `[Total Turnover (Trillion VND)]` | Visual Filter: `TopN = 10`
  - Conditional Formatting: `>= 150T` tô Xanh ngọc `#10B981` (`VIC, HPG, VHM, FPT, SSI`), `< 150T` tô Xám `#64748B`.
  - Title `fx`: `[Dynamic Title P1 Top10]` → **Sanity Check**: Top 10 chiếm **58,50%**; dẫn đầu `VIC` (**205,02T**), `HPG` (**178,39T**), `VHM` (**173,56T**).

---

### TRANG 2: `Khối ngoại` (Foreign Smart Money Flows)
- **Banner động (`fx`)**: `[Dynamic Banner P2]`
- **4 KPI Cards**:
  1. **Khối Ngoại Mua (Tỷ VND)**: `[Foreign Buy Value (Billion VND)]` → **Sanity Check: `365.162,68`**
  2. **Khối Ngoại Bán (Tỷ VND)**: `[Foreign Sell Value (Billion VND)]` → **Sanity Check: `441.809,49`**
  3. **Mua/Bán Ròng Khối Ngoại (Tỷ VND)**: `[Foreign Net Value (Billion VND)]` | Delta `fx`: `[Foreign Net Delta Label]` → **Sanity Check: `-76.646,80`** (`▲ +117 tỷ vs 30 phiên trước`)
  4. **Tỷ Trọng Tham Gia Khối Ngoại**: `[Foreign Participation Rate (%)]` → **Sanity Check: `16,47%`**
- **Visual 1 — Area Chart Lũy kế (`areaChart`)**:
  - X-axis: `dim_date[year_month]` (Ascending) | Y-axis: `[Cumulative Foreign Net Value (Billion VND)]` | Title `fx`: `[Dynamic Title P2 Cumulative]`.
- **Visual 2 — Tornado Bar Chart Top 5 Gom vs Top 5 Bán (`clusteredBarChart`)**:
  - Y-axis: `dim_company[ticker]` | X-axis: `[Foreign Net Value (Billion VND)]` (Sort Descending)
  - **Visual Filter động**: `[Is TopBottom 5 Foreign Net] = 1` (tự động cập nhật khi đổi Slicer Quý/Ngành).
  - **Sanity Check Live**: Top 5 Gom (`HPG +5.165,5B`, `MBB +3.137,5B`, `MWG +2.574,6B`, `MSN +2.466,3B`, `VNM +1.389,3B`) vs Top 5 Bán (`VCB -8.112,0B`, `VIC -8.548,3B`, `ACB -8.857,8B`, `VHM -16.670,3B`, `FPT -17.688,6B`).
- **Visual 3 — Table Chi tiết 30 mã (`tableEx`)** & **Callout Pháp lý động (`[Dynamic Callout P2 Policy]`)**.

---

### TRANG 3: `Nhóm ngành` (Sector Rotation & Capital Migration)
- **Banner động (`fx`)**: `[Dynamic Banner P3]`
- **Visual 1 — Treemap Phân bổ 9 nhóm ngành (`treemap`, `x = 142`)**:
  - Group: `dim_sector[sector_name_vn]` | Values: `[Total Turnover (Trillion VND)]` | Title `fx`: `[Dynamic Title P3 Treemap]`.
  - **Sanity Check**: Ngân hàng **34,98%** (`856,80T`), Bất động sản **18,67%** (`457,25T`), Chứng khoán **11,56%** (`283,15T`).
- **Visual 2 — 100% Stacked Column Chart Luân chuyển Quý (`hundredPercentStackedColumnChart`)**:
  - X-axis: `dim_date[year_quarter]` (Ascending `2025-Q4 → 2026-Q4`) | Legend: `dim_sector[sector_name_vn]` | Y-axis: `[Total Turnover (VND)]` | Title `fx`: `[Dynamic Title P3 Rotation]`.
- **Visual 3 — Scatter Chart Thanh khoản vs Sinh lời tích lũy (`scatterChart`, `x = 141.4`)**:
  - Details: `dim_sector[sector_name_vn]` | X: `[Turnover Contribution (%)]` | Y: `[Cumulative Return (%)]` | Size: `[Total Turnover (Trillion VND)]` | Tooltips: `[Daily Return Avg (%)]`.
- **Callout Pháp lý ngành động**: `[Dynamic Callout P3 Policy]` (tự động đổi văn bản pháp quy theo ngành được lọc).

---

### TRANG 4: `Định giá` (Valuation Matrix & Technical Screening)
- **Banner động (`fx`)**: `[Dynamic Banner P4]`
- **Visual 1 — Scatter Plot Ma trận P/E vs ROE (`scatterChart`)**:
  - Details: `dim_company[ticker]` | Legend: `dim_sector[sector_name_vn]` | X: `[Average P/E Ratio]` | Y: `[Average ROE (%)]` | Size: `[Market Cap (Trillion VND)]` | Tooltips: `[Average P/B Ratio]`, `[Weighted P/E Ratio]`, `[Median P/E Ratio]`.
  - Reference Lines: **2 đường Median Line động** (**Median P/E `11,67x`**, **Median ROE `17,67%`**).
- **Visual 2 — Bar Chart Độ lệch SMA20 (`clusteredBarChart`)**:
  - Y: `dim_company[ticker]` | X: `[Price vs SMA 20 Divergence (%)]` (Sort Descending) | Visual Filter: `[Is TopBottom 5 SMA20] = 1` | Title `fx`: `[Dynamic Title P4 SMA20]`.
- **Visual 3 — Bảng Hiệu ứng Ngày trong tuần (`tableEx`)**:
  - Columns: `dim_date[day_name]`, `[Total Turnover (Trillion VND)]`, `[Daily Return Avg (%)]`, `[Foreign Net Value (Billion VND)]` (Sort `Monday → Friday`).
  - **Sanity Check**: Thứ Tư thanh khoản đỉnh (`533,66T`, `+0,46%`); Thứ Hai (`-0,37%`) & Thứ Sáu (`-0,37%`, ngoại xả `-18.743 tỷ`) yếu nhất.
- **Visual 4 — Bảng Top 5 Vận tốc Vòng quay (`tableEx`)** & **Callout Pháp lý (`[Dynamic Callout P4 Policy]`)**:
  - Top 5 `Turnover Velocity (%)`: `VND (214,13%)`, `PNJ (208,13%)`, `VCI (202,49%)`, `SSI (197,92%)`, `NKG (181,36%)`.

---

### TRANG 5: `Chi tiết CP` (Drill-through Stock Tear Sheet — `HiddenInViewMode`)
- **Cơ chế kích hoạt**: Chuột phải vào bất kỳ mã cổ phiếu nào trên Trang 1–4 → **Drill through → Chi tiết CP**. Có nút **`Back`** góc trên phải và Header động `[Stock Tear Sheet Header]`.
- **5 KPI Cards**:
  1. `GIÁ ĐÓNG CỬA (VND)`: `[Current Close Price]`
  2. `KHỐI NGOẠI RÒNG (TỶ)`: `[Foreign Net Value (Billion VND)]`
  3. `TỶ SUẤT TÍCH LŨY (%)`: `[Cumulative Return (%)]`
  4. `LỆCH ĐỈNH KỲ (%)`: `[Stock Drawdown from High (%)]`
  5. `TĂNG TRƯỞNG LNST QUÝ (QoQ %)`: `[Stock Quarterly Profit QoQ (%)]`
- **4 Biểu đồ chuyên sâu (`620x230`)**:
  1. *Diễn biến Giá đóng cửa, SMA20 & Khối lượng*: X `dim_date[full_date]` (Asc), Column `[Total Volume (Million Shares)]`, Lines `[Current Close Price]` & `[SMA 20 Close Price]`.
  2. *Dòng tiền Khối ngoại theo tháng & lũy kế*: X `dim_date[year_month]` (Asc), Column `[Foreign Net Value (Billion VND)]`, Line `[Cumulative Foreign Net Value (Billion VND)]`.
  3. *Lịch sử Doanh thu & LNST theo quý (7 quý)*: X `fiscal_year`, `quarter` (Asc), Y `[History Quarterly Revenue (Billion VND)]` & `[History Quarterly Net Profit (Billion VND)]`.
  4. *Bảng Chỉ số Tài chính 7 quý gần nhất*: Sort 2 tầng `fiscal_year (Descending)` → `quarter (Descending)`, hiển thị Revenue, Net Profit, ROE (`%`), P/E.

---

## 🔄 3. QUY TRÌNH CẬP NHẬT DỮ LIỆU MỚI (1-CLICK REFRESH)

1. Chạy pipeline kéo dữ liệu mới & kiểm định DQ:
   ```bash
   python scripts/ingest_live_market_data.py
   python scripts/quality_checks/validate_data_quality.py
   python warehouse/load_pipeline.py
   ```
2. Mở [dashboards/Dashboard.pbix](file:///c:/vietnam-equity-intelligence-analytics/dashboards/Dashboard.pbix) → bấm **Home → Refresh**. Toàn bộ 5 trang, 77 Measures, Dynamic Titles, Median Lines, Top 5/Top 10 và nhãn `Dữ liệu đến phiên ...` sẽ tự động cập nhật mà không cần chỉnh sửa thủ công.
