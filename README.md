# 🎯 UNIVERSAL DATA ANALYST PROJECT & AGENT TEMPLATE (ENTERPRISE EDITION)
> **Khung Tiêu Chuẩn Cho Mọi Dự Án Data Analyst & Hệ Thống Trợ Lý Phân Tích Dữ Liệu (AI Decision Support System)**

---

## 📌 1. TỔNG QUAN & TƯ DUY CỐT LÕI

Khi bắt đầu một dự án Data Analyst mới (dù là Thương mại điện tử, Tài chính - Ngân hàng, Y tế, Logistics hay Khảo sát Kinh tế - Xã hội), DA thường mất rất nhiều thời gian để:
1. Loay hoay cấu trúc thư mục dự án và quy trình làm việc.
2. Viết lại các hàm xử lý dữ liệu ma trận thô/bẩn (merged cells, header nhiều tầng, footers).
3. Thiếu khung kiểm định chất lượng dữ liệu (Data Quality Gates), dẫn đến báo cáo sai số.
4. Tích hợp AI một cách hời hợt, để AI tự bịa số hoặc biến thành chatbot trả lời chung chung vô thưởng vô phạt.
5. Thiếu cấu trúc đóng gói Portfolio Case Study để gây ấn tượng với Lãnh đạo hoặc Nhà tuyển dụng.

**Bộ Template này giải quyết triệt để vấn đề đó:**
- Biến thư mục `.agents/` thành **"Hệ điều hành chuyên môn" (Operating System)** của một Senior Data Analyst.
- Chuẩn hóa quy trình làm việc 5 bước End-to-End từ Raw Data đến Executive Action.
- Tích hợp AI theo phương châm: **Tự nhiên - Điềm đạm - Business-First - No AI Hype**.

---

## 🏗️ 2. CẤU TRÚC THƯ MỤC CHUẨN CỦA DỰ ÁN DATA ANALYST

```text
my-da-project/
├── .agents/                               # [HỆ THỐNG QUY TẮC & TRÍ TUỆ CỦA DỰ ÁN]
│   ├── rules/                             # Các nguyên tắc nghiệp vụ & kỹ thuật bắt buộc
│   │   ├── agentic-ai-architecture.md     # Kiến trúc Agentic AI (Planning, Tool Use, Self-Correction)
│   │   ├── data-wrangling-standardization.md # Chuẩn hóa Tidy Data, unpivot, regex làm sạch
│   │   ├── data-quality-governance.md     # Kiểm định 0% missing key, đối soát reconciliation
│   │   ├── data-modeling-sql.md           # Thiết kế Kimball Star Schema & SQL Analytics
│   │   ├── bi-reporting-dax.md            # Tiêu chuẩn thiết kế Dashboard & DAX Explicit
│   │   └── data-storytelling-insights.md  # Viết nhận định & khuyến nghị theo mô hình HER-A
│   ├── workflows/                         # Các quy trình thao tác chuẩn (SOP)
│   │   ├── da-project-lifecycle.md        # Lộ trình 7 giai đoạn của dự án DA phân tích thị trường
│   │   └── task-flow-sop.md               # Chu trình 4 bước bắt buộc khi thực hiện task
│   ├── skills/                            # [TRỌN BỘ 17 KỸ NĂNG CHUYÊN MÔN THỰC CHIẾN]
│   │   ├── da-data-profiling-catalog/     # Khảo sát dữ liệu thô & sinh Data Dictionary tự động
│   │   ├── da-data-standardization/       # Bóc tách ma trận ngang, unpivot, regex làm sạch
│   │   ├── data-quality-reconciliation/   # Bộ test 5 trụ cột DQ & đối soát tổng cha-con
│   │   ├── star-schema-modeling/          # Thiết kế Kimball Star Schema (Dim/Fact) & DDL
│   │   ├── advanced-sql-analytics/        # Thư viện CTEs, Window functions, Pareto, Quartiles
│   │   ├── dashboard-ui-ux-design/        # Thiết kế UI/UX Dashboard, lưới 8-pt Grid, Theme JSON
│   │   ├── information-design-dataviz/    # Ma trận chọn biểu đồ (Visual Picker), nguyên lý Gestalt
│   │   ├── enterprise-dashboard-ui/       # Thiết kế bố cục thị giác (Stephen Few / 5-Second Rule)
│   │   ├── bi-dax-auditor/                # Kiểm toán Semantic Model & DAX Explicit Measures
│   │   ├── executive-reporting-writing/   # Viết Báo cáo Quản trị cấp cao theo Kim tự tháp Minto (BLUF)
│   │   ├── data-storytelling-hera/        # Khung tham mưu 4 bước HER-A (Headline-Evidence-Cause-Action)
│   │   ├── presentation-slide-deck-architect/ # Cấu trúc Slide Deck 10 trang chuẩn McKinsey/BCG (Action Titles)
│   │   ├── python-pptx-generator/         # Tự động hóa tạo file PowerPoint (.pptx) bằng code Python
│   │   ├── agentic-dss-builder/           # Xây dựng Trợ lý Tham mưu AI (Streamlit DSS, Text-to-SQL, Ngân sách)
│   │   ├── regulatory-legal-policy-framework/ # Tích hợp Thông tư, Nghị định, Quyết định Thủ tướng & Ngân sách
│   │   ├── decision-support-engine/       # Mẫu ứng dụng tham mưu Streamlit DSS nội bộ
│   │   └── portfolio-case-study-packager/ # Đóng gói Case Study chuẩn STAR cho CV & phỏng vấn
│   ├── subagents/                         # [BIỆT ĐỘI 7 CHUYÊN GIA AI TRONG MỘT TEAM ANALYTICS]
│   │   ├── data-profiler/                 # GĐ 1: Khảo sát dữ liệu thô, kiểm tra grain, 5 DQ gates
│   │   ├── analytics-engineer/            # GĐ 2: Viết DDL Star Schema, pipeline load CSDL & SQL
│   │   ├── bi-specialist/                 # GĐ 3: Thiết kế Semantic Model & DAX measures chuẩn
│   │   ├── dashboard-ui-designer/         # GĐ 4: Thiết kế bố cục UI/UX Dashboard, lưới 8-pt, Theme JSON
│   │   ├── decision-support-analyst/      # GĐ 5: Viết báo cáo quản trị Minto, tham mưu HER-A
│   │   ├── dss-agentic-engineer/          # GĐ 6: Dựng Trợ lý Tham mưu AI (Interactive Decision Support System)
│   │   └── presentation-deck-builder/     # GĐ 7: Dựng Slide thuyết trình McKinsey & xuất PPTX tự động
│   └── learning/                          # Bộ nhớ tiến độ của dự án
│       └── progress.md                    # Nhật ký đối soát số liệu & tiến độ từng pha
│
├── data/                                  # [DỮ LIỆU DỰ ÁN]
│   ├── raw/                               # Dữ liệu gốc (BẤT BIẾN - Read-only)
│   ├── staging/                           # Dữ liệu trung gian trong quá trình transform
│   └── processed/                         # Dữ liệu sạch phẳng (Parquet/CSV Tidy Data)
│
├── warehouse/                             # [CƠ SỞ DỮ LIỆU PHÂN TÍCH]
│   ├── schema/                            # DDL Star Schema (DDL PostgreSQL / DuckDB)
│   └── load_pipeline.py                   # Script tự động nạp processed data vào CSDL
│
├── notebooks/                             # [JUPYTER NOTEBOOKS PHÂN TÍCH]
│   ├── 01_data_profiling.ipynb            # Khám phá cấu trúc & đánh giá chất lượng dữ liệu
│   └── 02_data_standardization.ipynb      # Pipeline làm sạch và chuẩn hóa tự động
│
├── scripts/                               # [MÃ NGUỒN XỬ LÝ & TRUY VẤN]
│   ├── wrangling/                         # Module làm sạch & unpivot dùng chung
│   ├── quality_checks/                    # Bộ test đối soát số liệu tự động
│   └── sql/                               # Bộ truy vấn SQL phân tích chuyên sâu
│
├── dashboards/                            # [FILE BÁO CÁO BI]
│   ├── dax/                               # Bộ mã nguồn công thức DAX Explicit
│   └── *.pbix                             # File báo cáo Power BI Desktop / Tableau
│
├── reports/                               # [BÁO CÁO NGHIỆP VỤ & CASE STUDY]
│   ├── DATA_UNDERSTANDING_REPORT.md       # Báo cáo thấu hiểu dữ liệu nguồn
│   ├── EXECUTIVE_INSIGHTS_BRIEF.md        # Bản tham mưu chỉ đạo dành cho Ban Lãnh đạo
│   └── PORTFOLIO_CASE_STUDY.md            # Tài liệu Case Study đóng gói cho CV
│
├── policy_assistant/                      # [TRỢ LÝ THAM MƯU RA QUYẾT ĐỊNH (DSS)]
│   └── app.py                             # Giao diện tra cứu & hỗ trợ ra quyết định nội bộ
│
├── GEMINI.md                              # Chỉ thị hệ thống AI (System Prompt của dự án)
├── requirements.txt                       # Thư viện Python phụ thuộc
└── README.md                              # Tổng quan dự án & hướng dẫn tái lập
```

---

## ⚡ 3. CÁCH KHỞI TẠO DỰ ÁN MỚI TRONG 5 PHÚT

Khi bắt đầu một dự án Data Analyst mới:
1. **Copy thư mục `.agents/` và file `GEMINI.md`** vào thư mục gốc của dự án mới.
2. **Cập nhật ngữ cảnh trong file `GEMINI.md`**:
   - Đổi tên dự án, lĩnh vực kinh doanh (Domain: E-commerce / Sales / KTXH / Fintech).
   - Khai báo hệ sinh thái công nghệ (PostgreSQL, DuckDB, Pandas, Power BI...).
3. **Thả dữ liệu thô vào `data/raw/`**.
4. **Mở trình soạn thảo / trợ lý AI và bắt đầu theo quy trình chuẩn**:
   - AI sẽ tự động đọc `.agents/workflows/task-flow-sop.md` và `.agents/learning/progress.md`.
   - Làm việc theo đúng vai trò Senior DA, tuyệt đối không bịa số liệu, luôn bám sát dữ liệu thực chứng.
