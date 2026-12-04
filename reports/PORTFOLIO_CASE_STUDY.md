# <img src="../decision_support/static/img/logo.svg" width="28" height="28" alt="VN30 Analytics" align="absmiddle" /> PORTFOLIO CASE STUDY: VIETNAM EQUITY MARKET INTELLIGENCE & CAPITAL FLOW ANALYTICS

> **Phạm vi dữ liệu thực chứng**: `20/11/2025 – 19/11/2026` (246 phiên giao dịch thực tế · 30 cổ phiếu trọng điểm HOSE/HNX · 9 nhóm ngành ICB · 7 quý BCTC `Q1/2025 – Q3/2026` · 10 văn bản pháp lý thị trường vốn)  
> **Định dạng trình bày**: Chuẩn STAR (*Situation – Task – Action – Result*) · 100% số liệu đối soát trực tiếp từ `warehouse/vietnam_equity.duckdb` & `dashboards/Dashboard.pbix`  
> **Chuẩn kiểm định**: 5 Data Quality Gates + 5-Layer QA Gate (**105/105 tests PASS**, 0 lỗi P0/P1/P2)

---

## 1. SITUATION (Bối cảnh Nghiệp vụ)

Trong chu kỳ 12 tháng `20/11/2025 – 19/11/2026`, thị trường chứng khoán Việt Nam (đại diện bởi 30 cổ phiếu trụ cột VN30 & Midcaps tiêu biểu) đạt quy mô thanh khoản **2.449,45 nghìn tỷ VND** (**62,32 tỷ cổ phiếu**), nhưng đứng trước bài toán điều hành phức tạp:

- **Áp lực rút vốn ngoại kéo dài**: Khối ngoại bán ròng **-76.646,80 tỷ VND** trong **12/13 tháng** (tỷ trọng tham gia **16,47%** toàn thị trường), tạo quán tính điều chỉnh giá trên diện rộng dù các nút thắt nâng hạng như **Thông tư `68/2024/TT-BTC`** (Non-prefunding) và **Quyết định `1726/QĐ-TTg`** đã có hiệu lực.
- **Độ phân hóa cực đoan giữa cơ bản và kỹ thuật**: Tại phiên chốt `19/11/2026`, **24/30 mã** đóng cửa dưới đường SMA20 (chỉ 6 mã giữ được xu hướng tăng ngắn hạn), trong khi định giá nhiều doanh nghiệp sinh lời cao đã chiết khấu sâu về vùng **Median P/E = 11,67x** và **Median ROE = 17,67%**.
- **Nhu cầu thực tế của Hội đồng Đầu tư (CIO / Investment Committee)**: Cần một hệ thống phân tích End-to-End thống nhất từ dữ liệu thô, kho dữ liệu phân tích, báo cáo quản trị Power BI đến công cụ tra cứu & kiểm thử tỷ trọng danh mục — đảm bảo **một nguồn sự thật duy nhất (Single Source of Truth)**, không sai lệch số liệu giữa các công cụ và gắn trực tiếp hành động đầu tư với khung pháp lý thị trường vốn.

---

## 2. TASK (Mục tiêu & Yêu cầu Thiết kế)

Xây dựng trọn gói chuỗi giá trị phân tích dữ liệu chuẩn Enterprise gồm 6 tầng liên thông:

1. **Chuẩn hóa & Kiểm định Dữ liệu (Phase 1)**: Tự động thu thập dữ liệu thị trường thực tế (OHLCV, giao dịch khối ngoại, BCTC 7 quý), chuẩn hóa thành Tidy Parquet và kiểm soát chất lượng qua 5 Data Quality Gates.
2. **Kho Dữ liệu Kimball Star Schema & SQL Analytics (Phase 2)**: Thiết kế mô hình 4 Dim – 3 Fact tương thích song song DuckDB & PostgreSQL 18; triển khai 17 truy vấn SQL nâng cao (CTEs, Window Functions, SMA20, độ trễ T+1/T+2, phân kỳ giá–khối lượng, tứ phân vị định giá).
3. **Semantic Layer & Báo cáo Power BI Đa trang (Phase 3 & 4)**: Xây dựng 81 Explicit DAX Measures (0 Implicit Aggregation, Slicer-Aware liên năm) trên `Dashboard.pbix` gồm 5 trang phân tích + Trang 6 nhúng Web DSS.
4. **Báo cáo Tham mưu Chiến lược Minto BLUF & HER-A (Phase 5)**: Chuyển hóa dữ liệu thành 3 quyết định phân bổ vốn (45/25/10/20%), 5 luận điểm HER-A gắn 10 văn bản pháp lý và 3 kịch bản quản trị rủi ro.
5. **Ứng dụng Web Phân tích & Giả lập Danh mục (Phase 6)**: Xây dựng Web App (`decision_support/`: Flask + Apache ECharts + Dual-DB + Hybrid Grounded Text-to-SQL), hỗ trợ Backtest NAV 246 phiên, so sánh đa mã, tra cứu công thức DAX và nhúng trực tiếp vào Power BI (`?embed=1`).
6. **Kiểm định Độc lập Đa tầng (5-Layer QA Gate)**: Loại bỏ "bẫy xanh giả" bằng bộ kiểm thử đối kháng xuyên suốt bảo mật SQL, đối soát chéo số liệu, toán tài chính, tổ hợp bộ lọc xung đột và môi trường nhúng `iframe`.

---

## 3. ACTION (Triển khai Kỹ thuật & Nghiệp vụ)

### 3.1. Kiến trúc End-to-End (Single Source of Truth)
```text
CafeF / Simplize Live API + Pháp lý (10 văn bản)
        │  [scripts/ingest_live_market_data.py + validate_data_quality.py]
        ▼
Tidy Parquet (data/processed/) ──► Kimball Star Schema (4 Dim, 3 Fact)
                                   DuckDB Read-Only + PostgreSQL 18
        │
        ├──► Phase 2: 17 SQL Analytics Queries (scripts/sql/analytical_insights.sql)
        ├──► Phase 3–4: Power BI Dashboard.pbix (6 trang, 81 Explicit DAX Measures, Sync Slicers)
        ├──► Phase 5: Executive Insights Brief Minto BLUF & HER-A (reports/EXECUTIVE_INSIGHTS_BRIEF.md)
        └──► Phase 6: VN30 Analytics Web DSS (Flask + ECharts + Backtest + Power BI Embed ?embed=1)
```

### 3.2. Các quyết định kỹ thuật trọng yếu
- **Khắc phục bài toán thời gian liên năm**: Bổ sung `year_month` (`2025-11` → `2026-11`) và `year_quarter` (`2025-Q4` → `2026-Q4`) vào `dim_date` để triệt tiêu lỗi gộp trùng `Q4/2025` & `Q4/2026`; liên thông Slicer Quý của giao dịch sang kỳ BCTC gần nhất đã công bố (`<=` kỳ lọc) nhất quán 100% giữa DAX (`[Selected Fiscal Year]`, `[Selected Quarter]`) và SQL Web DSS.
- **Chuẩn hóa toán tài chính & dữ liệu nguồn**:
  - Xử lý minh bạch 4 mã có `pe_ratio = 0` ở `2026-Q3` (`ACB, MSN, PLX, VPB`): lọc `pe_ratio > 0` khi tính `Median P/E` (`11,67x`) và `Weighted P/E` (Harmonic / Implied Earnings), nhưng vẫn giữ đủ 30 mã khi tính `Median ROE` (`17,67%`) và đủ 9/9 ngân hàng trong danh mục lõi.
  - Tính các hàm Window (`SMA20`, `LEAD` T+1/T+2) trên lịch sử đầy đủ *trước* khi áp dụng bộ lọc quý để không bị đứt chuỗi ở đầu/cuối quý.
  - Backtest thực chứng danh mục trên 246 phiên với Harmonic Weighted P/E, năm hóa CAGR cho Sharpe Ratio, tính Max Drawdown từ mốc vốn gốc và chuẩn hóa trọng số không bao giờ tạo tiền mặt âm.
- **Bảo mật & Kiểm thử Đa tầng (5-Layer QA Gate)**:
  - Khóa `SET enable_external_access = false` ở tầng DuckDB kết hợp whitelist `ALLOWED_TABLES`, tách string literal trước khi quét từ khóa/comment và chỉ kẹp `LIMIT` ở truy vấn ngoài cùng (`depth = 0`).
  - Sau khi hoàn tất bản v2.2 (57/57 happy-path tests), thực hiện **kiểm định đối kháng độc lập toàn dự án (Phase 1 → Phase 6)**, phát hiện và xử lý triệt để **28 lỗi ngầm** (6 P0, 10 P1, 9 P2, 3 P3) — khóa chặt toàn bộ bằng **47 regression tests đối kháng** nâng tổng số lên **104/104 tests PASS**.

---

## 4. RESULT (Kết quả Định lượng & Giá trị Kinh doanh)

### 4.1. Các phát hiện nghiệp vụ trọng yếu (100% Grounded trên DuckDB)
| Chuyên đề | Số liệu Thực chứng (`20/11/2025 – 19/11/2026`) | Khuyến nghị Hành động |
|---|---|---|
| **Tập trung Thanh khoản** | Tổng GTGD **2.449,45T VND**; Top 5 mã (`VIC, HPG, VHM, FPT, SSI`) chiếm **36,28%**, Top 10 chiếm **58,50%**; **Ngân hàng** giữ trụ neo **34,98%** (**856,80T**), BĐS **18,67%**, Dịch vụ CK **11,56%**. | Duy trì 35%–40% danh mục ở nhóm thanh khoản lõi (Ngân hàng, Thép, Bán lẻ đầu ngành) để đảm bảo thoái vốn `< 2` phiên. |
| **Dòng tiền Khối ngoại & Độ trễ T+2** | Bán ròng **-76.646,80 tỷ VND** (12/13 tháng); xả mạnh `FPT (-17,69T)`, `VHM (-16,67T)`, gom ngược dòng `HPG (+5,17T)`, `MBB (+3,14T)`, `MWG (+2,57T)`. Khi ngoại bán ròng $\le -50$ tỷ (1.191 lượt), giá giảm tiếp **-0,078% (T+1)** và **-0,156% (T+2)**. | Cấm bắt đáy ngay phiên ngoại xả $\ge 50$ tỷ; áp dụng quy tắc chờ **T+2** và tập trung giao điểm *"Ngoại gom + Value Champion"* (`HPG, MBB, MWG, VNM`). |
| **Ma trận Định giá P/E – ROE** | Trung vị **P/E 11,67x · ROE 17,67%** xác định **8 mã Value Champions** (`VHM, VNM, MWG, HDB, CTG, MBB, HPG, BID`) và loại bỏ nhóm Bẫy Giá Rẻ / P/E căng cứng (`STB` P/E 45,36x, ROE 2,41%; `VND`, `KDH`, `PNJ`, `PVD`). | Phân bổ lõi vào nhóm P/E `6x–11,5x`, ROE `19%–38%`, tăng trưởng LNST Q3/2026 dương; giảm tỷ trọng về 0% nhóm ROE thấp suy giảm lợi nhuận. |
| **Kỹ thuật SMA20 & Mùa vụ Thứ** | **24/30 mã** dưới SMA20 phiên `19/11/2026` (chỉ 6 mã trên SMA20); **Thứ Năm – Thứ Sáu** chịu **48,58%** áp lực bán ròng ngoại cả năm; **Thứ Hai** chiết khấu bình quân **-0,365%**, **Thứ Tư** thanh khoản đỉnh (**533,66T**) & tăng **+0,459%**. | Giải ngân rải lệnh 3 nhịp (`30%–30%–40%`) ưu tiên chiều Thứ Sáu & sáng Thứ Hai; ưu tiên cơ cấu/chốt lời từng phần vào Thứ Tư. |
| **Kiểm chứng Danh mục Đề xuất (45/25/10/20%)** | Backtest 246 phiên trên dữ liệu thực tế: Danh mục mặc định `45/25/10/20%` đạt **-3,68%** (vượt chuẩn **VN30 Equal-Weight -11,10%** tới **+7,42% Alpha**, Max Drawdown **-13,98%** so với **-22,98%** của VN30 EW, Harmonic P/E **9,17x**). | Áp dụng khung phân bổ **45% Core / 25% Chu kỳ Ngoại gom / 10% Chiến thuật / 20% Tiền mặt** kèm 3 kịch bản ứng phó Base / Bull / Bear. |

### 4.2. Chỉ số Nghiệm thu Kỹ thuật
- **Chất lượng dữ liệu**: `5/5` Data Quality Gates ĐẠT (`0` missing keys, `0` duplicates, `0` orphan keys, `100%` đối soát Raw ↔ Parquet ↔ DuckDB).
- **SQL & BI**: `17/17` truy vấn SQL nâng cao PASS; `81` Explicit DAX Measures (`0` Implicit Measures, `0` metadata leak); tích hợp 1 chiều Power BI → Web DSS qua TMDL (`?embed=1`).
- **Kiểm thử tự động**: **104/104 tests PASS trong 7,15 giây** (gồm 57 test chức năng + 47 test đối kháng bảo mật, đối soát chéo, toán tài chính & UI/Embed).

---

## 5. TÀI SẢN BÀN GIAO CHÍNH CỦA DỰ ÁN

- **Dữ liệu & Kho phân tích**: [DATA_DICTIONARY.md](file:///c:/vietnam-equity-intelligence-analytics/DATA_DICTIONARY.md), [validate_data_quality.py](file:///c:/vietnam-equity-intelligence-analytics/scripts/quality_checks/validate_data_quality.py), [star_schema.sql](file:///c:/vietnam-equity-intelligence-analytics/warehouse/schema/star_schema.sql), [analytical_insights.sql](file:///c:/vietnam-equity-intelligence-analytics/scripts/sql/analytical_insights.sql).
- **Power BI & DAX**: `dashboards/Dashboard.pbix`, [dashboards/README.md](file:///c:/vietnam-equity-intelligence-analytics/dashboards/README.md), [POWER_BI_WEB_INTEGRATION.md](file:///c:/vietnam-equity-intelligence-analytics/dashboards/POWER_BI_WEB_INTEGRATION.md), [web_integration_v2_2.tmdl](file:///c:/vietnam-equity-intelligence-analytics/dashboards/dax/web_integration_v2_2.tmdl).
- **Báo cáo Quản trị**: [EXECUTIVE_INSIGHTS_BRIEF.md](file:///c:/vietnam-equity-intelligence-analytics/reports/EXECUTIVE_INSIGHTS_BRIEF.md), [SQL_ANALYTICS_FAIR_INSIGHTS.md](file:///c:/vietnam-equity-intelligence-analytics/reports/SQL_ANALYTICS_FAIR_INSIGHTS.md), [DATA_UNDERSTANDING_REPORT.md](file:///c:/vietnam-equity-intelligence-analytics/reports/DATA_UNDERSTANDING_REPORT.md).
- **Ứng dụng Web DSS (v2.3)**: `decision_support/` ([app.py](file:///c:/vietnam-equity-intelligence-analytics/decision_support/app.py), `core/`, `engine/`, `static/`, `tests/` — 104/104 tests PASS).
