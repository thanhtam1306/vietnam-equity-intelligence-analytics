# 📑 BÁO CÁO THẤU HIỂU & KHẢO SÁT CHUYÊN SÂU DỮ LIỆU THỊ TRƯỜNG (ADVANCED DATA UNDERSTANDING & RECONCILIATION REPORT)

> **Dự án**: Vietnam Equity Market Intelligence & Capital Flow Analytics  
> **Phạm vi dữ liệu Live**: 30 Cổ phiếu rổ VN30 trong **246 phiên giao dịch thực tế (`20/11/2025 – 19/11/2026`)** & **7 quý BCTC (`Q1/2025 – Q3/2026`)** (nguồn CafeF & Simplize)  
> **Tài liệu trực quan chi tiết**: [01_data_profiling.ipynb](file:///c:/vietnam-equity-intelligence-analytics/notebooks/01_data_profiling.ipynb) & [02_data_standardization.ipynb](file:///c:/vietnam-equity-intelligence-analytics/notebooks/02_data_standardization.ipynb)  
> **Trạng thái kiểm định**: Đã nghiệm thu 100% qua 5 Cổng Kiểm soát Chất lượng Dữ liệu (5 DQ Gates)

---

## 1. TỔNG QUAN TÀI SẢN DỮ LIỆU & GRAIN NGUYÊN TỬ

Hệ thống dữ liệu chuẩn hóa gồm **7 bảng (4 Dimension, 3 Fact)** định dạng Apache Parquet & CSV tại [data/processed/](file:///c:/vietnam-equity-intelligence-analytics/data/processed/) và đồng bộ vào kho dữ liệu DuckDB / PostgreSQL 18:

| Bảng dữ liệu | Phân loại | Quy mô | Grain (Độ chi tiết 1 bản ghi) | Khóa định danh chính / ngoại |
|---|:---:|:---:|---|---|
| **`dim_sector`** | Chiều (Dim) | 9 dòng, 5 cột | 1 dòng = 1 nhóm ngành theo chuẩn phân ngành ICB | PK: `sector_id` |
| **`dim_company`** | Chiều (Dim) | 30 dòng, 7 cột | 1 dòng = 1 doanh nghiệp niêm yết rổ VN30 | PK: `ticker`, FK: `sector_id` |
| **`dim_date`** | Chiều (Dim) | 730 dòng, 10 cột | 1 dòng = 1 ngày dương lịch (`2025 – 2026`, gồm `year_month`, `year_quarter`) | PK: `date_id`, `full_date` |
| **`dim_legal_policy`** | Chiều (Dim) | 10 dòng, 9 cột | 1 dòng = 1 văn bản quy phạm pháp luật trọng yếu (TT 68, QĐ 1726, NĐ 155...) | PK: `policy_id` |
| **`fact_daily_trading`** | Sự kiện (Fact) | 7.380 dòng, 13 cột | 1 dòng = Diễn biến khớp lệnh OHLCV & CLV 1 phiên của 1 mã CP | Composite PK: `(trading_date, ticker)` |
| **`fact_foreign_trading`** | Sự kiện (Fact) | 7.380 dòng, 7 cột | 1 dòng = Vị thế Khối ngoại (Mua/Bán/Ròng) 1 phiên của 1 mã CP | Composite PK: `(trading_date, ticker)` |
| **`fact_financial_ratios`** | Sự kiện (Fact) | 210 dòng, 11 cột | 1 dòng = Báo cáo tài chính & Tỷ số 1 quý của 1 mã (`Q1/2025 – Q3/2026`) | Composite PK: `(fiscal_year, quarter, ticker)` |

---

## 2. KẾT QUẢ KIỂM ĐỊNH 5 CỔNG CHẤT LƯỢNG (5 DATA QUALITY GATES)

Script kiểm tra tự động: [validate_data_quality.py](file:///c:/vietnam-equity-intelligence-analytics/scripts/quality_checks/validate_data_quality.py).

| Cổng kiểm định | Yêu cầu kỹ thuật | Kết quả đối soát thực tế | Đánh giá |
|---|---|---|:---:|
| **Gate 1: Completeness** | 0% missing values trên các trường khóa chính/ngoại | Không phát hiện bản ghi khuyết thiếu trên toàn bộ 7 bảng (`0.00%`) | **ĐẠT 100%** |
| **Gate 2: Uniqueness** | 0 duplicate records trên tập Grain xác định | Toàn bộ 7.380 phiên giao dịch, 7.380 dòng ngoại và 210 BCTC quý là duy nhất tuyệt đối | **ĐẠT 100%** |
| **Gate 3: Validity** | Giá hợp lệ (`Low <= Open, Close <= High`), `Volume >= 0` | 100% phiên giao dịch có biên độ giá và khối lượng khớp chuẩn logic thị trường | **ĐẠT 100%** |
| **Gate 4: Referential Integrity** | Khóa ngoại Fact – Dimension khớp 100% | 0 Orphan Keys; 30 mã CP, 9 nhóm ngành và 246 phiên giao dịch ánh xạ chính xác | **ĐẠT 100%** |
| **Gate 5: Reconciliation** | Logic dòng tiền: `Net_Value = Buy - Sell` | 7.380 bản ghi khớp chuẩn xác số học sai số `= 0.00 VND` | **ĐẠT 100%** |

---

## 3. BÓC TÁCH CƠ CẤU & BẢN CHẤT DÒNG TIỀN (20/11/2025 – 19/11/2026)

### 3.1. Độ Tập Trung Thanh Khoản Theo Ngành (Liquidity Concentration)
Tổng giá trị giao dịch toàn rổ VN30 trong 246 phiên đạt **2.449,45 nghìn tỷ VND** (tương đương **62.320,16 triệu cổ phiếu**, bình quân **9.957,12 tỷ VND/phiên**):
- **Ngân hàng**: Dẫn đầu toàn thị trường với **856,80 nghìn tỷ VND** (chiếm **34,98%** tổng thanh khoản).
- **Bất động sản**: Đứng thứ hai với **457,25 nghìn tỷ VND** (chiếm **18,67%**), tập trung mạnh tại `VIC` (`205,02T`) và `VHM` (`173,56T`).
- **Dịch vụ chứng khoán**: Đứng thứ ba với **283,15 nghìn tỷ VND** (chiếm **11,56%**), dẫn dắt bởi `SSI` (`161,76T`).
- **Mức độ tập trung**: **Top 3 nhóm ngành dẫn đầu chiếm 65,21%** tổng giá trị giao dịch toàn rổ VN30; Top 10 cổ phiếu lớn nhất chiếm **58,50%** thanh khoản toàn rổ.

### 3.2. Sự Phân Cực Của Dòng Tiền Khối Ngoại (Foreign Capital Flow)
Tổng giá trị khối ngoại mua đạt **365.162,68 tỷ VND** (`365,16T`) và bán đạt **441.809,49 tỷ VND** (`441,81T`), tạo vị thế **bán ròng -76.646,80 tỷ VND** (`-76,65T`), với tỷ trọng tham gia **16,47%** toàn thị trường:
- **Top 5 cổ phiếu được gom ròng mạnh nhất**:
  1. `HPG`: **+5.165,53 tỷ VND** (`+5,17T`) — Thép & Tài nguyên.
  2. `MBB`: **+3.137,47 tỷ VND** (`+3,14T`) — Ngân hàng.
  3. `MWG`: **+2.574,58 tỷ VND** (`+2,57T`) — Bán lẻ & Tiêu dùng.
  4. `MSN`: **+2.466,26 tỷ VND** (`+2,47T`) — Thực phẩm & Đồ uống.
  5. `VNM`: **+1.389,32 tỷ VND** (`+1,39T`) — Thực phẩm & Đồ uống.
- **Top 5 cổ phiếu chịu áp lực bán ròng mạnh nhất**:
  1. `FPT`: **-17.688,63 tỷ VND** (`-17,69T`) — Công nghệ thông tin.
  2. `VHM`: **-16.670,25 tỷ VND** (`-16,67T`) — Bất động sản.
  3. `ACB`: **-8.857,75 tỷ VND** (`-8,86T`) — Ngân hàng.
  4. `VIC`: **-8.548,27 tỷ VND** (`-8,55T`) — Bất động sản.
  5. `VCB`: **-8.111,99 tỷ VND** (`-8,11T`) — Ngân hàng.

---

## 4. MA TRẬN TƯƠNG QUAN ĐỊNH LƯỢNG (CORRELATION MATRIX)

Phân tích tương quan Pearson trên toàn bộ **7.380 phiên giao dịch live**:

| Cặp Biến Số Tương Quan | Hệ Số Pearson (`r`) | Đánh Giá Tác Động Nghiệp Vụ |
|---|:---:|---|
| **Tỷ lệ Mua Chủ Động vs Biến Động Giá** (`active_buy_ratio` & `pct_change`) | **`+0.68`** | **Tương quan dương mạnh**: Lực mua chủ động (CLV) là yếu tố giải thích chính cho hướng đóng cửa giá trong phiên. |
| **Giá Trị Giao Dịch vs Khối Lượng** (`turnover_vnd` & `volume`) | **`+0.74`** | **Tương quan dương cao**: Dòng tiền mở rộng đồng pha với khối lượng khớp lệnh trên diện rộng. |
| **Giá Trị Khối Ngoại Ròng vs Biến Động Giá** (`foreign_net_value_vnd` & `pct_change`) | **`+0.27`** | **Tương quan dương trung bình**: Khối ngoại khuếch đại quán tính giá trong phiên (đặc biệt phiên mua/bán >10 tỷ), nhưng dòng tiền nội vẫn giữ vai trò hấp thụ chính. |
| **Tỷ Trọng Khối Ngoại vs Biến Động Giá** (`foreign_part_ratio` & `pct_change`) | **`+0.01`** | **Không tương quan tuyến tính**: Quy mô tham gia của khối ngoại cao có thể đi kèm cả phiên gom mạnh lẫn phiên xả mạnh. |

---

## 5. NHẬN DIỆN CÁC PHIÊN DỊ BIỆT & NGOẠI LAI (ANOMALIES & EXTREME EVENTS)

Qua kiểm định thống kê `Z-Score` trên tổng giá trị giao dịch ngày toàn rổ, thị trường ghi nhận **16 phiên có thanh khoản vượt ngưỡng `+2σ`**:

### Top 5 Phiên Thanh Khoản Bùng Nổ Kỷ Lục (`2025-11 → 2026-11`):
1. **Ngày `2026-01-15`** (`24.113,85 tỷ VND`, `Z = +3.32σ`): Phiên thanh khoản cao nhất chu kỳ, chỉ số rổ giằng co mạnh quanh tham chiếu (`+0,06%`).
2. **Ngày `2026-01-12`** (`23.552,78 tỷ VND`, `Z = +3.18σ`): Phiên bùng nổ dòng tiền đầu năm mới, rổ VN30 tăng bình quân `+1,97%`.
3. **Ngày `2026-01-14`** (`23.546,59 tỷ VND`, `Z = +3.18σ`): Thanh khoản duy trì mức kỷ lục liên tiếp, giá tăng nhẹ `+0,37%`.
4. **Ngày `2026-03-04`** (`23.422,68 tỷ VND`, `Z = +3.15σ`): Nhịp xoay vòng dòng tiền lớn đầu tháng 3, tăng bình quân `+0,52%`.
5. **Ngày `2026-03-09`** (`22.752,41 tỷ VND`, `Z = +3.00σ`): **Phiên bán tháo diện rộng (Distribution Climax)**, rổ VN30 lao dốc bình quân **`-6,84%`**.

---

## 6. MA TRẬN ĐỊNH GIÁ P/E VS HIỆU QUẢ SINH LỜI ROE (`Q3/2026`)

Phân tầng 30 doanh nghiệp theo mức trung vị thực tế kỳ BCTC gần nhất (**Median P/E = `11,67x`**, **Median ROE = `17,67%`**; Avg P/E = `16,20x`, Weighted P/E = `13,85x`, Avg ROE = `17,80%`):
1. **Nhóm Ngôi Sao Tăng Trưởng Giá Rẻ (Value Champions)**:
   - Tiêu biểu: `VHM` (ROE `37,99%`, P/E `7,37x`), `VNM` (ROE `30,00%`, P/E `11,50x`), `MWG` (ROE `27,83%`, P/E `10,91x`).
   - Đặc điểm: Hiệu quả sinh lời ROE vượt trội nhưng định giá P/E thấp hơn hoặc sát trung vị thị trường.
2. **Nhóm Chất Lượng Thặng Dư (Premium Growth)**:
   - Tiêu biểu: `FRT` (ROE `34,08%`, P/E `20,92x`), `FPT` (ROE `24,80%`, P/E `12,21x`).
   - Đặc điểm: ROE cao bền vững, thị trường chấp nhận định giá P/E cao hơn trung vị nhờ kỳ vọng tăng trưởng dài hạn.
3. **Nhóm Chu Kỳ / Cần Thận Trọng**:
   - Tiêu biểu: `HSG` (ROE `5,34%`, P/E `13,17x`), `NKG` (ROE `3,15%`, P/E `31,92x`), `STB` (ROE `2,41%`, P/E `45,36x`).

---

## 7. NGHIỆM THU & BÀN GIAO GIAI ĐOẠN 1

- **Đánh giá toàn diện**: Dữ liệu live (`20/11/2025 – 19/11/2026`) đạt độ tin cậy `100%` về số học, logic tài chính và tính toàn vẹn khóa trên cả 7 bảng.
- **Cổng Gate 1**: **CHÍNH THỨC THÔNG QUA (100% PASSED)**.
- **Chuyển giao**: Toàn bộ 7 bảng chuẩn hóa tại [data/processed/](file:///c:/vietnam-equity-intelligence-analytics/data/processed/) đã được nạp đồng bộ vào DuckDB (`warehouse/vietnam_equity.duckdb`), PostgreSQL 18 và Power BI Semantic Model.
