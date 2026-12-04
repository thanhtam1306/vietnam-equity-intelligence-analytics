# BỘ TỪ ĐIỂN DỮ LIỆU & TÀI LIỆU NGHIỆP VỤ (DATA DICTIONARY)
## Dự án: Vietnam Equity Market Intelligence & Capital Flow Analytics
**Đơn vị phân tích**: Thị trường Chứng khoán Việt Nam (Sở GDCK TP.HCM - HOSE, HNX)  
**Thời gian bao phủ**: Toàn bộ năm 2024 (245 phiên giao dịch chính thức)  
**Quy mô**: 30 Cổ phiếu đầu ngành (Bluechips VN30 & Midcaps tiêu biểu)

---

### 1. BẢNG CHIỀU: `dim_sector.csv` (Chiều Phân ngành ICB)
*Mô tả: Chuẩn hóa phân loại ngành theo tiêu chuẩn phân ngành quốc tế ICB (Industry Classification Benchmark).*

| Tên Cột | Kiểu Dữ Liệu | Khóa | Diễn Giải Nghiệp Vụ | Ví Dụ |
|---|---|---|---|---|
| `sector_id` | VARCHAR(20) | PK | Mã định danh duy nhất của ngành | `SEC_BANK`, `SEC_TECH`, `SEC_STEEL` |
| `sector_name_vn` | VARCHAR(100) | | Tên nhóm ngành hiển thị (Tiếng Việt) | Ngân hàng, Thép & Tài nguyên |
| `sector_name_en` | VARCHAR(100) | | Tên nhóm ngành (Tiếng Anh) | Banking, Basic Resources |
| `icb_level_1` | VARCHAR(100) | | Ngành cấp 1 (Supersector) | Tài chính, Nguyên vật liệu, Công nghệ |
| `icb_level_2` | VARCHAR(100) | | Ngành cấp 2 (Subsector) | Ngân hàng, Bất động sản, Bán lẻ |

---

### 2. BẢNG CHIỀU: `dim_company.csv` (Chiều Doanh nghiệp Niêm yết)
*Mô tả: Danh mục 30 doanh nghiệp dẫn dắt thị trường, phân bổ qua 9 nhóm ngành huyết mạch.*

| Tên Cột | Kiểu Dữ Liệu | Khóa | Diễn Giải Nghiệp Vụ | Ví Dụ |
|---|---|---|---|---|
| `ticker` | VARCHAR(10) | PK | Mã chứng khoán giao dịch | `VCB`, `FPT`, `HPG`, `VHM`, `MWG` |
| `company_name` | VARCHAR(255) | | Tên pháp nhân đầy đủ của doanh nghiệp | NHTMCP Ngoại Thương Việt Nam |
| `exchange` | VARCHAR(10) | | Sàn niêm yết chính thức | `HOSE`, `HNX` |
| `sector_id` | VARCHAR(20) | FK | Khóa ngoại liên kết tới `dim_sector` | `SEC_BANK` |
| `listed_shares_million` | NUMERIC | | Khối lượng cổ phiếu đang lưu hành (Triệu CP) | 5,589 triệu CP (VCB) |
| `market_cap_tier` | VARCHAR(20) | | Phân tầng vốn hóa doanh nghiệp | `Large Cap` (Vốn hóa > 10.000 tỷ), `Mid Cap` |
| `founding_year` | INT | | Năm thành lập | 1963, 1988, 1992 |

---

### 3. BẢNG CHIỀU: `dim_date.csv` (Chiều Thời gian & Lịch giao dịch)
*Mô tả: Lịch giao dịch của thị trường chứng khoán Việt Nam (đã lọc các ngày thứ Bảy, Chủ Nhật, nghỉ Tết & nghỉ Lễ Quốc gia).*

| Tên Cột | Kiểu Dữ Liệu | Khóa | Diễn Giải Nghiệp Vụ | Ví Dụ |
|---|---|---|---|---|
| `date_id` | INT | PK | Mã ngày dạng số nguyên YYYYMMDD | 20240102, 20241231 |
| `full_date` | DATE | | Ngày dương lịch (YYYY-MM-DD) | 2024-01-02 |
| `day_of_week` | INT | | Thứ trong tuần (1: Thứ Hai -> 7: Chủ Nhật) | 1, 2, 3, 4, 5 |
| `day_name` | VARCHAR(20) | | Tên thứ trong tuần | Monday, Tuesday |
| `month` | INT | | Tháng trong năm (1 -> 12) | 1, 6, 12 |
| `quarter` | INT | | Quý tài chính (1 -> 4) | 1, 2, 3, 4 |
| `year` | INT | | Năm dương lịch | 2024 |
| `is_trading_day` | INT | | Cờ nhận diện phiên giao dịch (1: Có mở cửa, 0: Nghỉ lễ/cuối tuần) | 1 |

---

### 4. BẢNG SỰ KIỆN: `fact_daily_trading.csv` (Giao dịch Khớp lệnh Hằng ngày)
*Mô tả: Bảng sự kiện chính (Fact) ghi nhận toàn bộ diễn biến khớp lệnh trong từng phiên. Grain: Mỗi dòng là 1 phiên giao dịch của 1 mã cổ phiếu.*

| Tên Cột | Kiểu Dữ Liệu | Khóa | Diễn Giải Nghiệp Vụ | Đơn Vị Đo |
|---|---|---|---|---|
| `trading_date` | DATE | FK | Ngày diễn ra phiên giao dịch | YYYY-MM-DD |
| `ticker` | VARCHAR(10) | FK | Mã chứng khoán | VCB, FPT, HPG |
| `open_price` | NUMERIC | | Giá khớp lệnh đầu tiên trong phiên (ATO) | VNĐ/cổ phiếu |
| `high_price` | NUMERIC | | Giá cao nhất khớp được trong ngày | VNĐ/cổ phiếu |
| `low_price` | NUMERIC | | Giá thấp nhất khớp được trong ngày | VNĐ/cổ phiếu |
| `close_price` | NUMERIC | | Giá khớp lệnh cuối phiên (ATC) | VNĐ/cổ phiếu |
| `reference_price` | NUMERIC | | Giá tham chiếu (Giá đóng cửa của phiên hôm trước) | VNĐ/cổ phiếu |
| `price_change` | NUMERIC | | Mức thay đổi giá tuyệt đối (`close - ref`) | VNĐ/cổ phiếu |
| `pct_change` | NUMERIC | | Tỷ lệ tăng/giảm giá trong phiên (Biên độ HOSE tối đa +/- 7%) | % |
| `volume` | BIGINT | | Tổng khối lượng cổ phiếu khớp lệnh trong ngày | Cổ phiếu |
| `turnover_vnd` | BIGINT | | Tổng giá trị giao dịch phát sinh trong phiên | VNĐ |
| `active_buy_volume` | BIGINT | | Khối lượng khớp lệnh do bên mua chủ động "quét lên" giá dư bán | Cổ phiếu |
| `active_sell_volume` | BIGINT | | Khối lượng khớp lệnh do bên bán chủ động "bán xuống" giá dư mua | Cổ phiếu |

---

### 5. BẢNG SỰ KIỆN: `fact_foreign_trading.csv` (Dòng tiền Khối Ngoại)
*Mô tả: Dữ liệu theo dõi hành vi mua bán của các nhà đầu tư nước ngoài (Foreign Funds & Investors) - nguồn dữ liệu "Smart Money" then chốt.*

| Tên Cột | Kiểu Dữ Liệu | Khóa | Diễn Giải Nghiệp Vụ | Đơn Vị Đo |
|---|---|---|---|---|
| `trading_date` | DATE | FK | Ngày diễn ra phiên giao dịch | YYYY-MM-DD |
| `ticker` | VARCHAR(10) | FK | Mã chứng khoán | VCB, FPT, HPG |
| `foreign_buy_volume` | BIGINT | | Khối lượng cổ phiếu khối ngoại mua vào | Cổ phiếu |
| `foreign_sell_volume` | BIGINT | | Khối lượng cổ phiếu khối ngoại bán ra | Cổ phiếu |
| `foreign_buy_value_vnd` | BIGINT | | Giá trị tiền khối ngoại mua vào | VNĐ |
| `foreign_sell_value_vnd` | BIGINT | | Giá trị tiền khối ngoại bán ra | VNĐ |
| `foreign_net_value_vnd` | BIGINT | | **Giá trị Mua ròng / Bán ròng** (`Buy Value - Sell Value`) | VNĐ (>0: Gom ròng, <0: Xả ròng) |

---

### 6. BẢNG SỰ KIỆN: `fact_financial_ratios.csv` (Chỉ số Cơ bản theo Quý)
*Mô tả: Tình hình tài chính và sức khỏe kinh doanh của doanh nghiệp qua 4 quý.*

| Tên Cột | Kiểu Dữ Liệu | Khóa | Diễn Giải Nghiệp Vụ | Đơn Vị Đo |
|---|---|---|---|---|
| `fiscal_year` | INT | | Năm tài chính | 2024 |
| `quarter` | VARCHAR(5) | | Quý báo cáo | Q1, Q2, Q3, Q4 |
| `ticker` | VARCHAR(10) | FK | Mã chứng khoán | VCB, FPT, HPG |
| `revenue_billion_vnd` | NUMERIC | | Doanh thu thuần của quý | Tỷ VNĐ |
| `net_profit_billion_vnd` | NUMERIC | | Lợi nhuận sau thuế của quý | Tỷ VNĐ |
| `net_profit_margin_pct` | NUMERIC | | Biên lợi nhuận ròng (`Profit / Revenue * 100`) | % |
| `pe_ratio` | NUMERIC | | Hệ số giá trên thu nhập (Price to Earnings) | Lần (P/E) |
| `pb_ratio` | NUMERIC | | Hệ số giá trên giá trị sổ sách (Price to Book) | Lần (P/B) |
| `roe_pct` | NUMERIC | | Tỷ suất sinh lời trên vốn chủ sở hữu (Return on Equity) | % |
| `roa_pct` | NUMERIC | | Tỷ suất sinh lời trên tổng tài sản (Return on Assets) | % |
| `market_cap_billion_vnd` | NUMERIC | | Vốn hóa thị trường tại thời điểm kết quý | Tỷ VNĐ |

---

### 7. BẢNG CHIỀU: `dim_legal_policy.csv` (Chiều Văn bản Quy phạm Pháp luật & Chính sách)
*Mô tả: Chuẩn hóa hệ thống văn bản pháp quy, nghị định, thông tư điều tiết thị trường chứng khoán, tiền tệ và bất động sản năm 2024.*

| Tên Cột | Kiểu Dữ Liệu | Khóa | Diễn Giải Nghiệp Vụ | Ví Dụ |
|---|---|---|---|---|
| `policy_id` | VARCHAR(50) | PK | Mã định danh duy nhất của chính sách | `TT_68_2024_BTC`, `QD_1726_TTG` |
| `document_number` | VARCHAR(100) | | Số hiệu văn bản chính thức | `68/2024/TT-BTC`, `1726/QĐ-TTg` |
| `legal_type` | VARCHAR(50) | | Loại văn bản pháp lý | Thông tư, Quyết định, Nghị định, Luật, Chỉ thị |
| `issuing_authority` | VARCHAR(100) | | Cơ quan ban hành có thẩm quyền | Bộ Tài chính, Thủ tướng Chính phủ, NHNN |
| `effective_date` | DATE | | Ngày có hiệu lực chính thức | 2024-11-02, 2024-08-01 |
| `policy_title` | TEXT | | Trích yếu nội dung văn bản | Non-prefunding NPF cho NĐT nước ngoài... |
| `target_domain` | VARCHAR(100) | | Lĩnh vực điều tiết trọng tâm | Khối ngoại & Nâng hạng, Tín dụng & Ngân hàng |
| `linked_fact_table` | VARCHAR(100) | | Bảng sự kiện liên kết trực tiếp | `fact_foreign_trading`, `fact_daily_trading` |
| `core_regulation_summary` | TEXT | | Tóm tắt quy định cốt lõi tác động đến số liệu | Bỏ yêu cầu 100% tiền ký quỹ trước lệnh mua |
