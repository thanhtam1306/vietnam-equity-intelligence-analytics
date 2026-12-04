# 📊 DASHBOARD POWER BI & HỆ THỐNG PHÂN TÍCH THỊ TRƯỜNG CHỨNG KHOÁN (VN30)

> Thư mục này chứa toàn bộ tài sản kỹ thuật phục vụ báo cáo quản trị Power BI (v2 — 5 trang chuẩn Enterprise) của dự án **Vietnam Equity Intelligence & Capital Flow Analytics** trên dữ liệu thực tế giai đoạn **20/11/2025 – 19/11/2026** (nguồn CafeF & Simplize).

---

## 📁 DANH MỤC TÀI SẢN KỸ THUẬT

1. **File Báo Cáo Power BI Gốc**:
   * 👉 [Dashboard.pbix](file:///c:/vietnam-equity-intelligence-analytics/dashboards/Dashboard.pbix)
   * Tích hợp Semantic Model chuẩn Kimball Star Schema (**4 Dim, 3 Fact**, 6 quan hệ `1:N` Single direction) và **77 Explicit DAX Measures** phân nhóm vào 8 Display Folders (0 Implicit Aggregation trên cột số).

2. **Bộ Công Thức DAX & TMDL Scripts**:
   * 👉 [dax/enterprise_measures.dax](file:///c:/vietnam-equity-intelligence-analytics/dashboards/dax/enterprise_measures.dax) — Bộ DAX nền tảng (Dynamic Context, Slicer-Aware, `DIVIDE` an toàn).
   * 👉 [dax/dynamic_titles.tmdl](file:///c:/vietnam-equity-intelligence-analytics/dashboards/dax/dynamic_titles.tmdl) & [dax/dynamic_policy_callouts.tmdl](file:///c:/vietnam-equity-intelligence-analytics/dashboards/dax/dynamic_policy_callouts.tmdl) — Nhóm tiêu đề, phụ đề và hộp trích dẫn pháp lý động (`07. Dynamic Titles & Subtitles`).
   * 👉 [dax/enterprise_upgrade_v2.tmdl](file:///c:/vietnam-equity-intelligence-analytics/dashboards/dax/enterprise_upgrade_v2.tmdl) — Bộ nâng cấp v2 (Period-over-Period Deltas, Median/Weighted P/E, Cumulative Return, Stock Tear Sheet 7 quý).
   * 👉 [dax/model_polish_v2_1.tmdl](file:///c:/vietnam-equity-intelligence-analytics/dashboards/dax/model_polish_v2_1.tmdl) — Bản vá chuẩn hóa v2.1 (`[Is TopBottom 5 Foreign Net]`, chuẩn hóa `FormatString` `"%"` đồng nhất).

3. **Theme Giao Diện Chuẩn Quản Trị (Light Slate & Emerald)**:
   * 👉 [themes/slate_emerald_enterprise.json](file:///c:/vietnam-equity-intelligence-analytics/dashboards/themes/slate_emerald_enterprise.json) (đồng bộ với custom theme `Vietnam Equity Intelligence - Slate & Emerald` đang áp dụng trên `Dashboard.pbix`: nền sáng `#F8F9FA`, chữ `#1E293B`, điểm nhấn Navy `#0F4C81`, Emerald `#00A86B`, Crimson `#D9381E`).
   * *(File cũ `themes/bloomberg_dark_slate.json` được giữ lại để bảo toàn tham chiếu lịch sử).*

4. **Tài Liệu Đặc Tả & Hướng Dẫn Vận Hành**:
   * 👉 [reports/POWER_BI_DASHBOARD_DOCUMENTATION.md](file:///c:/vietnam-equity-intelligence-analytics/reports/POWER_BI_DASHBOARD_DOCUMENTATION.md)

---

## 🧭 CẤU TRÚC 5 TRANG BÁO CÁO TRÊN POWER BI

Cả 4 trang chính đều đồng bộ **4 nhóm Sync Slicers** (`Quý` `year_quarter`, `Nhóm ngành` `sector_short`, `Phân tầng vốn hóa` `market_cap_tier`, `Mã CP` `ticker`), nút native **Reset lọc (`Clear all slicers`)** và nhãn trạng thái dữ liệu mới nhất (`Latest Data Status Label`).

* **Trang 1: `Tổng quan` (Market Overview & Liquidity Pulse)**
  * 4 KPI Cards: Tổng GTGD **2.449,45 nghìn tỷ VND**, Khối lượng **62.320,16 triệu CP**, **246 phiên**, Bình quân **9.957,12 tỷ/phiên** (kèm Delta so với 30 phiên trước / quý trước).
  * Combo Chart biến động thanh khoản & khối lượng theo `year_month` (`2025-11` → `2026-11`).
  * Horizontal Bar Chart Top 10 cổ phiếu hút thanh khoản nhất (Conditional Formatting ngưỡng `150T` tách nhóm dẫn đầu `VIC, HPG, VHM, FPT, SSI`).
* **Trang 2: `Khối ngoại` (Foreign Capital Flow & Smart Money Tracking)**
  * 4 KPI Cards: Mua **365.162,68 tỷ**, Bán **441.809,49 tỷ**, Bán ròng **-76.646,80 tỷ** (kèm Delta động), Tỷ trọng tham gia **16,47%**.
  * Area Chart lũy kế dòng tiền khối ngoại theo `year_month` kèm đường mốc 0.
  * Tornado Bar Chart Top 5 Gom ròng (`HPG, MBB, MWG, MSN, VNM`) vs Top 5 Bán tháo (`FPT, VHM, ACB, VIC, VCB`) lọc động bằng `[Is TopBottom 5 Foreign Net] = 1`.
  * Bảng chi tiết 30 mã VN30 kèm Data Bars & hộp Callout Pháp lý động đọc từ `dim_legal_policy`.
* **Trang 3: `Nhóm ngành` (Sector Rotation & Capital Migration)**
  * Treemap thị phần thanh khoản 9 nhóm ngành ICB (Ngân hàng dẫn đầu **34,98%** — 856,80T; Bất động sản **18,67%**; Chứng khoán **11,56%**).
  * 100% Stacked Column Chart luân chuyển tỷ trọng dòng tiền theo `year_quarter` (`2025-Q4` → `2026-Q4`).
  * Scatter Chart tương quan Tỷ trọng thanh khoản vs Tỷ suất sinh lời tích lũy (`Cumulative Return (%)`) & Callout Pháp lý động theo ngành.
* **Trang 4: `Định giá` (Valuation Matrix & Technical Screening)**
  * Scatter Plot ma trận P/E vs ROE với 2 đường Median Line động (Median P/E **11,67x**, Median ROE **17,67%**; Avg P/E **16,20x**, Weighted P/E **13,85x**).
  * Bar Chart độ lệch giá so với SMA20 phiên gần nhất (`19/11/2026`), lọc động Top/Bottom 5 bằng `[Is TopBottom 5 SMA20] = 1`.
  * Bảng Hiệu ứng Mùa vụ theo ngày trong tuần (`Monday → Friday`), Bảng Top 5 Vận tốc Vòng quay cổ phiếu (`Turnover Velocity (%)`) & Callout Pháp lý giám sát biến động.
* **Trang 5: `Chi tiết CP` (Drill-through Stock Tear Sheet — `HiddenInViewMode`)**
  * Kích hoạt bằng thao tác chuột phải **Drill through → Chi tiết CP** từ bất kỳ mã cổ phiếu nào ở Trang 1–4, kèm nút `Back`.
  * 5 KPI Cards: Giá đóng cửa, Khối ngoại ròng, Tỷ suất tích lũy (%), Lệch đỉnh kỳ (%), Tăng trưởng LNST quý (QoQ %).
  * 4 biểu đồ chuyên sâu: Diễn biến Giá đóng cửa + SMA20 + Khối lượng theo ngày; Dòng tiền khối ngoại theo tháng & lũy kế; Lịch sử Doanh thu & LNST 7 quý (`Q1/2025 – Q3/2026`); Bảng chỉ số tài chính 7 quý gần nhất.
