# BỘ TỪ ĐIỂN DỮ LIỆU & TÀI LIỆU NGHIỆP VỤ (DATA DICTIONARY)
## Dự án: Vietnam Equity Market Intelligence & Capital Flow Analytics

- **Đơn vị phân tích**: Thị trường Chứng khoán Việt Nam (HOSE & HNX)
- **Kỳ dữ liệu thực chứng (Live)**: `20/11/2025 – 19/11/2026` (**246 phiên giao dịch thực tế**, lịch đầy đủ 730 ngày năm 2025–2026)
- **Quy mô**: **30 cổ phiếu** đầu ngành (VN30 & Midcaps tiêu biểu), **9 nhóm ngành ICB**, **7 quý BCTC** (`2025-Q1` → `2026-Q3`), **10 văn bản pháp lý**
- **Nguồn dữ liệu**: CafeF (`PriceHistory.ashx`, `GDKhoiNgoai.ashx`), Simplize (`fi/ratio`) & danh mục văn bản quy phạm pháp luật thị trường vốn
- **Kho dữ liệu đồng bộ**: `data/raw/*.csv` ↔ `data/processed/*.parquet` ↔ `warehouse/vietnam_equity.duckdb` ↔ PostgreSQL 18 (`vietnam_equity`)

---

## TỔNG QUAN 7 BẢNG KIMBALL STAR SCHEMA (4 DIM – 3 FACT)

| STT | Tên Bảng | Loại | Số Dòng | Số Cột | Grain (Độ Chi Tiết) | Khóa Chính / Ngoại |
|:---:|---|:---:|---:|---:|---|---|
| 1 | `dim_sector` | Dimension | 9 | 5 | 1 dòng = 1 nhóm ngành ICB | PK: `sector_id` |
| 2 | `dim_company` | Dimension | 30 | 7 | 1 dòng = 1 mã cổ phiếu niêm yết | PK: `ticker`, FK: `sector_id` |
| 3 | `dim_date` | Dimension | 730 | 10 | 1 dòng = 1 ngày lịch (2025–2026) | PK: `date_id`, `full_date` |
| 4 | `fact_daily_trading` | Fact | 7,380 | 13 | 1 dòng = 1 phiên giao dịch của 1 mã CP (246 × 30) | FK: `trading_date`, `ticker` |
| 5 | `fact_foreign_trading` | Fact | 7,380 | 7 | 1 dòng = Giao dịch khối ngoại 1 phiên của 1 mã CP | FK: `trading_date`, `ticker` |
| 6 | `fact_financial_ratios` | Fact | 210 | 11 | 1 dòng = 1 quý tài chính của 1 mã CP (7 quý × 30) | FK: `ticker`, Grain: `(fiscal_year, quarter, ticker)` |
| 7 | `dim_legal_policy` | Dimension | 10 | 9 | 1 dòng = 1 văn bản pháp quy / chính sách trọng yếu | PK: `policy_id` |

---

### 1. BẢNG CHIỀU: `dim_sector` (9 dòng · 5 cột — Chiều Phân ngành ICB)
*Mô tả: Chuẩn hóa phân loại 9 nhóm ngành theo tiêu chuẩn ICB. Danh sách 9 giá trị chuẩn `sector_name_vn`: `Ngân hàng`, `Bất động sản`, `Dịch vụ chứng khoán`, `Thép & Tài nguyên`, `Công nghệ thông tin`, `Bán lẻ & Tiêu dùng`, `Thực phẩm & Đồ uống`, `Dầu khí & Năng lượng`, `Bất động sản KCN`.*

| Tên Cột | Kiểu Dữ Liệu | Khóa | Diễn Giải Nghiệp Vụ | Ví Dụ |
|---|---|---|---|---|
| `sector_id` | VARCHAR(20) | PK | Mã định danh duy nhất của ngành | `SEC_BANK`, `SEC_TECH`, `SEC_SEC` |
| `sector_name_vn` | VARCHAR(100) | | Tên nhóm ngành hiển thị chuẩn (Tiếng Việt) | `Ngân hàng`, `Dịch vụ chứng khoán`, `Dầu khí & Năng lượng` |
| `sector_name_en` | VARCHAR(100) | | Tên nhóm ngành (Tiếng Anh) | `Banking`, `Financial Services`, `Energy & Utilities` |
| `icb_level_1` | VARCHAR(100) | | Ngành cấp 1 (Supersector) | `Tài chính`, `Nguyên vật liệu`, `Công nghệ` |
| `icb_level_2` | VARCHAR(100) | | Ngành cấp 2 (Subsector) | `Ngân hàng`, `Môi giới & Đầu tư chứng khoán` |

---

### 2. BẢNG CHIỀU: `dim_company` (30 dòng · 7 cột — Chiều Doanh nghiệp Niêm yết)
*Mô tả: Danh mục 30 doanh nghiệp dẫn dắt thị trường, phân bổ qua 9 nhóm ngành huyết mạch.*

| Tên Cột | Kiểu Dữ Liệu | Khóa | Diễn Giải Nghiệp Vụ | Ví Dụ |
|---|---|---|---|---|
| `ticker` | VARCHAR(10) | PK | Mã chứng khoán giao dịch | `VCB`, `FPT`, `HPG`, `VHM`, `MWG` |
| `company_name` | VARCHAR(255) | | Tên pháp nhân đầy đủ của doanh nghiệp | NHTMCP Ngoại Thương Việt Nam |
| `exchange` | VARCHAR(10) | | Sàn niêm yết chính thức | `HOSE`, `HNX` |
| `sector_id` | VARCHAR(20) | FK | Khóa ngoại liên kết tới `dim_sector` | `SEC_BANK` |
| `listed_shares_million` | DECIMAL | | Khối lượng cổ phiếu đang lưu hành mới nhất (Triệu CP) | Cập nhật từ Simplize |
| `market_cap_tier` | VARCHAR(20) | | Phân tầng vốn hóa doanh nghiệp | `Large Cap`, `Mid Cap` |
| `founding_year` | INT | | Năm thành lập | `1963`, `1988`, `1992` |

---

### 3. BẢNG CHIỀU: `dim_date` (730 dòng · 10 cột — Chiều Thời gian & Lịch giao dịch)
*Mô tả: Bảng lịch chuẩn liên năm (`2025-01-01` → `2026-12-31`, 730 ngày lịch, trong đó có 246 phiên giao dịch live từ `2025-11-20` đến `2026-11-19`), hỗ trợ phân tích liên năm không bị gộp trùng `Q4/2025` & `Q4/2026`.*

| Tên Cột | Kiểu Dữ Liệu | Khóa | Diễn Giải Nghiệp Vụ | Ví Dụ |
|---|---|---|---|---|
| `date_id` | INT | PK | Mã ngày dạng số nguyên `YYYYMMDD` | `20251120`, `20261119` |
| `full_date` | DATE | Unique | Ngày dương lịch (`YYYY-MM-DD`) | `2025-11-20`, `2026-11-19` |
| `day_of_week` | INT | | Thứ trong tuần (`1`: Thứ Hai → `7`: Chủ Nhật) | `1`, `2`, `3`, `4`, `5` |
| `day_name` | VARCHAR(20) | | Tên thứ trong tuần | `Monday` .. `Friday` |
| `month` | INT | | Tháng trong năm (`1` → `12`) | `1`, `6`, `11`, `12` |
| `quarter` | VARCHAR(5) | | Quý trong năm (`Q1` → `Q4`) | `Q1`, `Q2`, `Q3`, `Q4` |
| `year` | INT | | Năm dương lịch | `2025`, `2026` |
| `is_trading_day` | INT | | Cờ phiên giao dịch (`1`: Mở cửa có dữ liệu, `0`: Nghỉ lễ/cuối tuần) | `1`, `0` |
| `year_month` | VARCHAR(7) | | Chuỗi năm–tháng liên tục tránh gộp liên năm | `2025-11` → `2026-11` |
| `year_quarter` | VARCHAR(7) | | Chuỗi năm–quý liên tục cho Slicer & Sector Rotation | `2025-Q4` → `2026-Q4` |

---

### 4. BẢNG SỰ KIỆN: `fact_daily_trading` (7,380 dòng · 13 cột — Giao dịch Khớp lệnh Hằng ngày)
*Mô tả: Ghi nhận toàn bộ diễn biến OHLCV & áp lực mua/bán chủ động (tính theo phương pháp Close Location Value — CLV) cho 30 mã qua 246 phiên (`20/11/2025 – 19/11/2026`).*

| Tên Cột | Kiểu Dữ Liệu | Khóa | Diễn Giải Nghiệp Vụ | Đơn Vị Đo |
|---|---|---|---|---|
| `trading_date` | DATE | FK | Ngày diễn ra phiên giao dịch (`dim_date.full_date`) | `YYYY-MM-DD` |
| `ticker` | VARCHAR(10) | FK | Mã chứng khoán (`dim_company.ticker`) | `VCB`, `FPT`, `HPG` |
| `open_price` | DECIMAL | | Giá khớp lệnh đầu tiên trong phiên (ATO) | VND/cổ phiếu |
| `high_price` | DECIMAL | | Giá cao nhất khớp được trong ngày (`>= low_price`) | VND/cổ phiếu |
| `low_price` | DECIMAL | | Giá thấp nhất khớp được trong ngày | VND/cổ phiếu |
| `close_price` | DECIMAL | | Giá khớp lệnh cuối phiên (ATC) | VND/cổ phiếu |
| `reference_price` | DECIMAL | | Giá tham chiếu (giá đóng cửa điều chỉnh phiên trước) | VND/cổ phiếu |
| `price_change` | DECIMAL | | Mức thay đổi giá tuyệt đối (`close - reference`) | VND/cổ phiếu |
| `pct_change` | DECIMAL | | Tỷ lệ tăng/giảm giá trong phiên (HOSE `±7%`, HNX `±10%`) | `%` |
| `volume` | BIGINT | | Tổng khối lượng cổ phiếu khớp lệnh trong ngày | Cổ phiếu |
| `turnover_vnd` | DECIMAL | | Tổng giá trị giao dịch phát sinh trong phiên | VND (chia `1e12` ra nghìn tỷ) |
| `active_buy_volume` | BIGINT | | Khối lượng bên mua chủ động (CLV) | Cổ phiếu |
| `active_sell_volume` | BIGINT | | Khối lượng bên bán chủ động (CLV; `buy + sell = volume`) | Cổ phiếu |

---

### 5. BẢNG SỰ KIỆN: `fact_foreign_trading` (7,380 dòng · 7 cột — Dòng tiền Khối Ngoại)
*Mô tả: Theo dõi vị thế mua/bán hàng ngày của nhà đầu tư nước ngoài, đồng bộ 100% `7,380` cặp `(trading_date, ticker)` với `fact_daily_trading`.*

| Tên Cột | Kiểu Dữ Liệu | Khóa | Diễn Giải Nghiệp Vụ | Đơn Vị Đo |
|---|---|---|---|---|
| `trading_date` | DATE | FK | Ngày diễn ra phiên giao dịch | `YYYY-MM-DD` |
| `ticker` | VARCHAR(10) | FK | Mã chứng khoán | `VCB`, `FPT`, `HPG` |
| `foreign_buy_volume` | BIGINT | | Khối lượng cổ phiếu khối ngoại mua vào | Cổ phiếu |
| `foreign_sell_volume` | BIGINT | | Khối lượng cổ phiếu khối ngoại bán ra | Cổ phiếu |
| `foreign_buy_value_vnd` | DECIMAL | | Giá trị khối ngoại mua vào | VND |
| `foreign_sell_value_vnd` | DECIMAL | | Giá trị khối ngoại bán ra | VND |
| `foreign_net_value_vnd` | DECIMAL | | **Giá trị Mua/Bán ròng** (`Buy Value - Sell Value`) | VND (chia `1e9` ra tỷ; `>0` mua ròng, `<0` bán ròng) |

---

### 6. BẢNG SỰ KIỆN: `fact_financial_ratios` (210 dòng · 11 cột — Chỉ số Cơ bản 7 Quý)
*Mô tả: Chỉ số tài chính và định giá theo quý từ `2025-Q1` đến `2026-Q3` (7 quý × 30 mã = 210 dòng).*

| Tên Cột | Kiểu Dữ Liệu | Khóa | Diễn Giải Nghiệp Vụ | Đơn Vị Đo |
|---|---|---|---|---|
| `fiscal_year` | INT | Grain | Năm tài chính | `2025`, `2026` |
| `quarter` | VARCHAR(5) | Grain | Quý báo cáo | `Q1`, `Q2`, `Q3`, `Q4` |
| `ticker` | VARCHAR(10) | FK, Grain | Mã chứng khoán | `VCB`, `FPT`, `HPG` |
| `revenue_billion_vnd` | DECIMAL | | Doanh thu thuần của quý | Tỷ VND |
| `net_profit_billion_vnd` | DECIMAL | | Lợi nhuận sau thuế của quý | Tỷ VND |
| `net_profit_margin_pct` | DECIMAL | | Biên lợi nhuận ròng (`LNST / Doanh thu * 100`) | `%` |
| `pe_ratio` | DECIMAL | | Hệ số giá trên thu nhập (Price to Earnings) | Lần (`x`) |
| `pb_ratio` | DECIMAL | | Hệ số giá trên giá trị sổ sách (Price to Book) | Lần (`x`) |
| `roe_pct` | DECIMAL | | Tỷ suất sinh lời trên vốn chủ sở hữu (Return on Equity) | `%` |
| `roa_pct` | DECIMAL | | Tỷ suất sinh lời trên tổng tài sản (Return on Assets) | `%` |
| `market_cap_billion_vnd` | DECIMAL | | Vốn hóa thị trường tại thời điểm kết quý | Tỷ VND |

---

### 7. BẢNG CHIỀU: `dim_legal_policy` (10 dòng · 9 cột — Chiều Văn bản Quy phạm Pháp luật)
*Mô tả: Hệ thống 10 văn bản pháp quy xương sống điều tiết thanh khoản, dòng vốn ngoại, room tín dụng, bất động sản và công bố thông tin thị trường vốn.*

| Tên Cột | Kiểu Dữ Liệu | Khóa | Diễn Giải Nghiệp Vụ | Ví Dụ |
|---|---|---|---|---|
| `policy_id` | VARCHAR(50) | PK | Mã định danh duy nhất của văn bản | `TT_68_2024_BTC`, `QD_1726_TTG` |
| `document_number` | VARCHAR(100) | | Số hiệu văn bản chính thức | `68/2024/TT-BTC`, `1726/QĐ-TTg`, `155/2020/NĐ-CP` |
| `legal_type` | VARCHAR(50) | | Loại văn bản pháp lý | Thông tư, Quyết định, Nghị định, Luật, Chỉ thị |
| `issuing_authority` | VARCHAR(100) | | Cơ quan ban hành có thẩm quyền | Bộ Tài chính, Thủ tướng Chính phủ, NHNN, Quốc hội |
| `effective_date` | DATE | | Ngày có hiệu lực chính thức | `2024-11-02`, `2024-08-01` |
| `policy_title` | TEXT | | Trích yếu nội dung văn bản | Non-prefunding (NPF) cho NĐT tổ chức nước ngoài |
| `target_domain` | VARCHAR(100) | | Lĩnh vực điều tiết trọng tâm | Khối ngoại & Nâng hạng, Tín dụng & Ngân hàng |
| `linked_fact_table` | VARCHAR(100) | | Bảng sự kiện liên kết phân tích | `fact_foreign_trading`, `fact_daily_trading` |
| `core_regulation_summary` | TEXT | | Tóm tắt quy định cốt lõi tác động đến số liệu | Bỏ yêu cầu ký quỹ 100% tiền trước lệnh mua |

---

## GHI CHÚ KIỂM ĐỊNH CHẤT LƯỢNG & NGOẠI LỆ NGUỒN LIVE (5-LAYER QA DISCLOSURE)

1. **Đối soát 100% xuyên suốt 3 tầng**: Tổng GTGD (`2.449,451770 nghìn tỷ VND`) và Tổng ròng khối ngoại (`-76.646,804074 tỷ VND`) khớp tuyệt đối giữa `data/raw/*.csv`, `data/processed/*.parquet` và `warehouse/vietnam_equity.duckdb`.
2. **Ngoại lệ nguồn dữ liệu BCTC live (`fact_financial_ratios`)**:
   - **4 bản ghi `pe_ratio = 0.0` kỳ `2026-Q3`**: `ACB`, `MSN`, `PLX`, `VPB` (từ nguồn Simplize chưa cập nhật kịp TTM P/E). Toàn bộ tầng SQL, DAX (`Median P/E Ratio`, `Weighted P/E Ratio`) và Web DSS đều áp dụng quy tắc **`pe_ratio > 0`** khi tính trung vị/gia quyền P/E, trong khi vẫn giữ đủ 30 mã khi tính `Median ROE` (`17,67%`) và nhóm `core_bank` (9/9 ngân hàng).
   - **2 bản ghi `market_cap_billion_vnd = 0.0` kỳ `2025-Q1`**: `HPG`, `PVD` (tự động loại trừ bởi điều kiện `market_cap_billion_vnd > 0` trong `[Weighted P/E Ratio]`).
   - **4 bản ghi `net_profit_margin_pct > 100%`**: `VRE (2025-Q4: 114,99%)`, `KDH (2026-Q1..Q3: 116,24% – 480,47%)` — phản ánh thực tế kế toán BĐS Việt Nam khi thu nhập tài chính / lãi công ty liên kết vượt doanh thu thuần trong quý bàn giao thấp.
