"""
==============================================================================
MODULE: POWER BI DASHBOARD & DAX KNOWLEDGE ENGINE
File: decision_support/engine/powerbi_knowledge.py
==============================================================================
Kho tri thức thực chứng (Zero Hallucination) về báo cáo Power BI `Dashboard.pbix`:
- Tự động đọc và lập chỉ mục các Explicit DAX Measures trực tiếp từ thư mục
  `dashboards/dax/` (*.dax và *.tmdl).
- Mô tả chính xác cấu trúc 6 trang báo cáo, 4 nhóm Sync Slicers, thao tác
  Drill-through Trang 5 (`Chi tiết CP`) và cơ chế đồng bộ 1 chiều Power BI -> Web.
"""

from functools import lru_cache
from pathlib import Path
import re
from typing import Any, Dict, List, Optional, Tuple

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DAX_DIR = PROJECT_ROOT / "dashboards" / "dax"


# Danh mục 6 trang thực tế trên Dashboard.pbix (khớp 100% dashboards/README.md)
POWERBI_PAGES: List[Dict[str, Any]] = [
    {
        "page_no": "Trang 1",
        "page_key": "tong_quan",
        "tab_name": "Tổng quan",
        "purpose": "Giám sát tổng thanh khoản thị trường VN30, nhịp khớp lệnh theo tháng và Top 10 mã hút tiền.",
        "visuals": "4 KPI Cards (GTGD 2.449,45T, KL 62.320,16M CP, 246 phiên, TB 9.957,12B/phiên + Delta); Combo Chart thanh khoản & khối lượng theo year_month; Horizontal Bar Chart Top 10 mã (Conditional Formatting ngưỡng 150T).",
        "key_measures": [
            "Total Turnover (Trillion VND)",
            "Total Volume (Million Shares)",
            "Trading Days Count",
            "Daily Avg Turnover (Billion VND)",
            "Daily Avg Turnover Delta (%)",
        ],
        "keywords": ["trang 1", "page 1", "tổng quan", "thanh khoản", "top 10", "combo chart", "150t"],
    },
    {
        "page_no": "Trang 2",
        "page_key": "khoi_ngoai",
        "tab_name": "Khối ngoại",
        "purpose": "Theo dõi vị thế mua/bán ròng khối ngoại, xu hướng lũy kế và phân hóa Top 5 gom ròng vs Top 5 bán tháo.",
        "visuals": "4 KPI Cards (Mua 365.162,68B, Bán 441.809,49B, Bán ròng -76.646,80B + Delta, Tỷ trọng 16,47%); Area Chart lũy kế theo year_month (mốc 0); Tornado Bar Chart Top/Bottom 5; Bảng 30 mã kèm Data Bars; Callout Pháp lý động (TT 68/2024).",
        "key_measures": [
            "Foreign Net Value (Billion VND)",
            "Foreign Participation Rate (%)",
            "Cumulative Foreign Net Value (Billion VND)",
            "Is TopBottom 5 Foreign Net",
            "Foreign Net Value Delta (Billion VND)",
        ],
        "keywords": ["trang 2", "page 2", "khối ngoại", "tornado", "lũy kế", "data bars", "gom ròng", "bán tháo"],
    },
    {
        "page_no": "Trang 3",
        "page_key": "nhom_nganh",
        "tab_name": "Nhóm ngành",
        "purpose": "Đo lường độ tập trung thanh khoản 9 nhóm ngành ICB, luân chuyển dòng tiền qua các quý và hiệu suất sinh lời tích lũy.",
        "visuals": "Treemap thị phần 9 ngành ICB (Ngân hàng 34,98%, BĐS 18,67%, Chứng khoán 11,56%); 100% Stacked Column Chart luân chuyển theo year_quarter; Scatter Chart Thanh khoản vs Cumulative Return (%); Callout Pháp lý theo ngành.",
        "key_measures": [
            "Total Turnover (Trillion VND)",
            "Sector Turnover Share (%)",
            "Cumulative Return (%)",
            "Dynamic Callout Policy P3",
        ],
        "keywords": ["trang 3", "page 3", "nhóm ngành", "treemap", "luân chuyển", "rotation", "stacked", "cumulative return"],
    },
    {
        "page_no": "Trang 4",
        "page_key": "dinh_gia",
        "tab_name": "Định giá",
        "purpose": "Sàng lọc cổ phiếu theo ma trận định giá P/E – ROE, động lượng kỹ thuật SMA20, mùa vụ thứ trong tuần và vòng quay cổ phiếu.",
        "visuals": "Scatter Plot P/E vs ROE kèm 2 Median Line động (P/E 11,67x, ROE 17,67%); Bar Chart lệch SMA20 phiên gần nhất (Top/Bottom 5); Bảng Hiệu ứng ngày trong tuần (Mon–Fri); Bảng Top 5 Turnover Velocity (%); Callout Pháp lý giám sát.",
        "key_measures": [
            "Median P/E Ratio",
            "Weighted P/E Ratio",
            "Avg ROE (%)",
            "Price vs SMA20 (%)",
            "Is TopBottom 5 SMA20",
            "Turnover Velocity (%)",
            "Selected Fiscal Year",
            "Selected Quarter",
        ],
        "keywords": [
            "trang 4", "page 4", "định giá", "scatter", "p/e", "roe", "median",
            "sma20", "ngày trong tuần", "weekday", "velocity", "vòng quay",
        ],
    },
    {
        "page_no": "Trang 5",
        "page_key": "chi_tiet_cp",
        "tab_name": "Chi tiết CP (Drill-through)",
        "purpose": "Hồ sơ chuyên sâu 1 cổ phiếu (Stock Tear Sheet), ẩn ở chế độ xem thường và mở qua chuột phải Drill through.",
        "visuals": "Nút Back; 5 KPI Cards (Giá đóng cửa, Ròng ngoại, Tỷ suất tích lũy %, Lệch đỉnh %, Tăng trưởng LNST QoQ %); 4 biểu đồ (Giá + SMA20 + KL; Ròng ngoại tháng & lũy kế; Doanh thu & LNST 7 quý; Bảng BCTC 7 quý Q1/2025–Q3/2026).",
        "key_measures": [
            "Stock Drawdown from High (%)",
            "Stock Quarterly Profit QoQ (%)",
            "History Quarterly Revenue (Billion VND)",
            "History Quarterly Net Profit (Billion VND)",
            "History Quarterly ROE (%)",
            "History Quarterly PE Ratio",
        ],
        "keywords": ["trang 5", "page 5", "chi tiết cp", "drill-through", "drill through", "tear sheet", "7 quý", "drawdown", "bctc"],
    },
    {
        "page_no": "Trang 6",
        "page_key": "tro_ly_web",
        "tab_name": "Trợ lý Phân tích (Web DSS)",
        "purpose": "Nhúng trực tiếp ứng dụng Web VN30 Analytics vào Power BI để hỏi đáp dữ liệu, đối chiếu DAX và giả lập backtest danh mục.",
        "visuals": "Visual HTML Content đọc Measure [DSS Embed HTML] (iframe ?embed=1 đồng bộ 1 chiều các Slicer Quý/Ngành/Vốn hóa/Mã CP); kèm nút mở rộng Web URL động [DSS Deep-Link URL] trên Sidebar.",
        "key_measures": [
            "DSS Base URL",
            "DSS Deep-Link URL",
            "DSS Embed HTML",
            "DSS Sync Context Label",
        ],
        "keywords": ["trang 6", "page 6", "nhúng", "iframe", "web", "html content", "tích hợp", "deep-link", "đồng bộ"],
    },
]


def _parse_tmdl_measures(text: str, source_file: str) -> List[Dict[str, str]]:
    """Đọc các khối `measure 'Name' = ...` trong file TMDL."""
    measures: List[Dict[str, str]] = []
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        m = re.match(r"^\s*measure\s+'([^']+)'\s*=\s*(.*)$", lines[i])
        if not m:
            i += 1
            continue
        name = m.group(1).strip()
        first_expr = m.group(2).strip()
        expr_lines: List[str] = [first_expr] if first_expr else []
        folder = ""
        fmt = ""
        i += 1
        while i < len(lines):
            raw = lines[i]
            stripped = raw.strip()
            if re.match(r"^\s*measure\s+'[^']+'\s*=", raw) or re.match(r"^\s*ref\s+table\b", raw):
                break
            if stripped.startswith("displayFolder:"):
                folder = stripped.split(":", 1)[1].strip()
            elif stripped.startswith("formatString:"):
                fmt = stripped.split(":", 1)[1].strip()
            elif (
                stripped.startswith("lineageTag:")
                or stripped.startswith("annotation ")
                or stripped.startswith("dataCategory:")
                or stripped.startswith("summarizeBy:")
                or stripped.startswith("description:")
                or stripped.startswith("changedProperty")
                or stripped == "isHidden"
            ):
                pass
            else:
                if stripped or expr_lines:
                    expr_lines.append(raw.lstrip("\t"))
            i += 1
        while expr_lines and not expr_lines[-1].strip():
            expr_lines.pop()
        measures.append(
            {
                "name": name,
                "folder": folder or "Core Measures",
                "format": fmt,
                "formula": "\n".join(expr_lines).strip(),
                "source": source_file,
            }
        )
    return measures


def _parse_dax_measures(text: str, source_file: str) -> List[Dict[str, str]]:
    """Đọc các khối `[Measure Name] = ...` trong file .dax."""
    measures: List[Dict[str, str]] = []
    current_folder = "Core Measures"
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        folder_match = re.search(r"DISPLAY FOLDER:\s*(.+)$", line, flags=re.IGNORECASE)
        if folder_match:
            current_folder = folder_match.group(1).strip()
            i += 1
            continue
        m = re.match(r"^\[([^\]]+)\]\s*=\s*(.*)$", line.strip())
        if not m:
            i += 1
            continue
        name = m.group(1).strip()
        first_expr = m.group(2).strip()
        expr_lines: List[str] = [first_expr] if first_expr else []
        i += 1
        while i < len(lines):
            nxt = lines[i]
            s = nxt.strip()
            if re.match(r"^\[([^\]]+)\]\s*=", s) or s.startswith("-- ===="):
                break
            if not s.startswith("--") or expr_lines:
                expr_lines.append(nxt)
            i += 1
        while expr_lines and (not expr_lines[-1].strip() or expr_lines[-1].strip().startswith("--")):
            expr_lines.pop()
        measures.append(
            {
                "name": name,
                "folder": current_folder,
                "format": "",
                "formula": "\n".join(expr_lines).strip(),
                "source": source_file,
            }
        )
    return measures


@lru_cache(maxsize=1)
def load_dax_catalog() -> Dict[str, Dict[str, str]]:
    """
    Nạp toàn bộ Explicit DAX Measures từ `dashboards/dax/`.
    Thứ tự ưu tiên ghi đè: enterprise_measures.dax -> dynamic_* -> upgrade_v2 -> polish_v2_1 -> web_integration.
    """
    catalog: Dict[str, Dict[str, str]] = {}
    if not DAX_DIR.exists():
        return catalog

    ordered_files = [
        "enterprise_measures.dax",
        "dynamic_titles.tmdl",
        "dynamic_policy_callouts.tmdl",
        "enterprise_upgrade_v2.tmdl",
        "model_polish_v2_1.tmdl",
        "web_integration_v2_2.tmdl",
    ]
    for fname in ordered_files:
        fpath = DAX_DIR / fname
        if not fpath.exists():
            continue
        content = fpath.read_text(encoding="utf-8", errors="ignore")
        parsed = (
            _parse_tmdl_measures(content, fname)
            if fpath.suffix.lower() == ".tmdl"
            else _parse_dax_measures(content, fname)
        )
        for item in parsed:
            catalog[item["name"].lower()] = item
    return catalog


def _match_measures(question_lower: str, limit: int = 5) -> List[Dict[str, str]]:
    catalog = load_dax_catalog()
    if not catalog:
        return []

    alias_map: List[Tuple[List[str], List[str]]] = [
        (["tornado", "top 5", "top/bottom 5", "gom ròng", "bán tháo"], ["Is TopBottom 5 Foreign Net", "Foreign Net Value (Billion VND)"]),
        (["median p/e", "trung vị p/e", "p/e", "pe "], ["Median P/E Ratio", "Weighted P/E Ratio", "Avg P/E Ratio"]),
        (["roe", "sinh lời"], ["Avg ROE (%)", "History Quarterly ROE (%)"]),
        (["sma20", "sma 20", "đường trung bình"], ["Price vs SMA20 (%)", "Is TopBottom 5 SMA20", "SMA20 Price"]),
        (["vòng quay", "velocity"], ["Turnover Velocity (%)"]),
        (["lũy kế", "cumulative foreign"], ["Cumulative Foreign Net Value (Billion VND)"]),
        (["tỷ suất tích lũy", "cumulative return"], ["Cumulative Return (%)"]),
        (["delta", "30 phiên", "so với kỳ trước"], ["Daily Avg Turnover Delta (%)", "Foreign Net Value Delta (Billion VND)"]),
        (["drawdown", "lệch đỉnh", "sụt giảm"], ["Stock Drawdown from High (%)"]),
        (["qoq", "tăng trưởng lnst", "7 quý", "bctc"], ["Stock Quarterly Profit QoQ (%)", "History Quarterly Net Profit (Billion VND)", "Selected Fiscal Year", "Selected Quarter"]),
        (["nhúng", "iframe", "web url", "deep-link", "tích hợp"], ["DSS Base URL", "DSS Deep-Link URL", "DSS Embed HTML"]),
        (["tỷ trọng tham gia", "participation"], ["Foreign Participation Rate (%)"]),
        (["tổng gtgd", "thanh khoản", "turnover"], ["Total Turnover (Trillion VND)", "Daily Avg Turnover (Billion VND)"]),
    ]

    picked: List[Dict[str, str]] = []
    seen = set()

    # 1. Khớp trực tiếp theo tên measure
    for key, item in catalog.items():
        if key in question_lower and key not in seen:
            picked.append(item)
            seen.add(key)

    # 2. Khớp theo nhóm từ khóa nghiệp vụ
    has_pe_token = re.search(r"(?<![a-z0-9])p/?e(?![a-z0-9])", question_lower) is not None
    for kws, target_names in alias_map:
        matched_kw = any(kw in question_lower for kw in kws) or ("p/e" in kws and has_pe_token)
        if matched_kw:
            for tname in target_names:
                item = catalog.get(tname.lower())
                if item and tname.lower() not in seen:
                    picked.append(item)
                    seen.add(tname.lower())

    return picked[:limit]


def _match_page(question_lower: str, active_page: Optional[str] = None) -> Optional[Dict[str, Any]]:
    overview_kws = ["các trang", "tất cả trang", "tất cả các trang", "mấy trang", "toàn bộ trang", "tổng quan dashboard", "tổng quan power bi", "cấu trúc dashboard"]
    if any(kw in question_lower for kw in overview_kws):
        return None
    for page in POWERBI_PAGES:
        if any(kw in question_lower for kw in page["keywords"]):
            return page
    if active_page:
        ap = active_page.strip().lower()
        for page in POWERBI_PAGES:
            if ap in (page["page_key"], page["tab_name"].lower(), page["page_no"].lower()):
                return page
    return None


def answer_powerbi_question(
    question: str,
    filters: Optional[Dict[str, Optional[str]]] = None,
    active_page: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Trả lời các câu hỏi về cấu trúc Power BI Dashboard, công thức DAX Measures,
    cách dùng Slicer / Drill-through và cơ chế đồng bộ Web.
    """
    ql = (question or "").lower()
    catalog = load_dax_catalog()
    matched_measures = _match_measures(ql, limit=4)
    matched_page = _match_page(ql, active_page=active_page)

    asks_dax = any(
        k in ql
        for k in ["dax", "measure", "công thức", "tính như thế nào", "tính thế nào", "tính ra sao", "lọc top", "tính theo"]
    )
    asks_interaction = any(
        k in ql
        for k in ["slicer", "drill", "chi tiết cp", "reset", "xóa lọc", "clear all", "đồng bộ", "nhúng", "iframe", "1 chiều", "2 chiều"]
    )

    columns: List[str] = []
    records: List[Dict[str, Any]] = []
    bullets: List[Dict[str, str]] = []
    dax_snippet = ""
    title = "Hướng dẫn Power BI Dashboard & Bộ DAX Measures"

    if asks_dax and matched_measures:
        title = f"Tra cứu công thức DAX trên Dashboard.pbix ({len(matched_measures)} measures)"
        columns = ["measure", "nhom_folder", "nguon_file", "mo_ta_cong_thuc"]
        for m in matched_measures:
            first_line = m["formula"].splitlines()[0] if m["formula"] else ""
            records.append(
                {
                    "measure": m["name"],
                    "nhom_folder": m["folder"],
                    "nguon_file": m["source"],
                    "mo_ta_cong_thuc": first_line[:110] + ("..." if len(first_line) > 110 else ""),
                }
            )
        dax_snippet = "\n\n".join(
            f"-- [{m['name']}] ({m['source']})\n[{m['name']}] =\n{m['formula']}"
            for m in matched_measures
        )
        bullets = [
            {
                "label": "Nguồn đối chứng",
                "text": f"Trích xuất trực tiếp từ bộ {len(catalog)} Explicit DAX Measures trên dashboards/dax/ của Dashboard.pbix (0 Implicit Aggregation).",
            },
            {
                "label": "Công thức trọng tâm",
                "text": "Các measure liên quan: " + ", ".join(f"[{m['name']}]" for m in matched_measures) + ". Bấm 'Xem công thức DAX / SQL' bên dưới để xem và sao chép nguyên văn.",
            },
            {
                "label": "Ngữ cảnh lọc",
                "text": "100% measure là Slicer-Aware (co giãn động theo 4 nhóm Sync Slicers: Quý, Ngành, Vốn hóa, Mã CP) và dùng DIVIDE an toàn tránh lỗi chia 0.",
            },
        ]
    elif matched_page and not asks_interaction:
        title = f"Cấu trúc {matched_page['page_no']} — {matched_page['tab_name']} (Power BI)"
        columns = ["hang_muc", "chi_tiet"]
        records = [
            {"hang_muc": "Tên trang", "chi_tiet": f"{matched_page['page_no']}: {matched_page['tab_name']}"},
            {"hang_muc": "Mục tiêu nghiệp vụ", "chi_tiet": matched_page["purpose"]},
            {"hang_muc": "Các biểu đồ chính", "chi_tiet": matched_page["visuals"]},
            {"hang_muc": "DAX Measures cốt lõi", "chi_tiet": ", ".join(matched_page["key_measures"])},
        ]
        page_dax_blocks = []
        for mname in matched_page["key_measures"][:3]:
            item = catalog.get(mname.lower())
            if item:
                page_dax_blocks.append(f"-- [{item['name']}] ({item['source']})\n[{item['name']}] =\n{item['formula']}")
        dax_snippet = "\n\n".join(page_dax_blocks)
        bullets = [
            {"label": "Mục tiêu trang", "text": matched_page["purpose"]},
            {"label": "Thành phần trực quan", "text": matched_page["visuals"]},
            {
                "label": "Cách thao tác nhanh",
                "text": "Chọn Slicer ở thanh trên để lọc chéo toàn bộ 4 trang chính; chuột phải vào bất kỳ mã cổ phiếu nào rồi chọn 'Drill through → Chi tiết CP' để mở Trang 5.",
            },
        ]
    elif asks_interaction:
        title = "Hướng dẫn thao tác Slicer, Drill-through & Đồng bộ Web trên Power BI"
        columns = ["tinh_nang", "cach_thao_tac", "pham_vi_ap_dung"]
        records = [
            {
                "tinh_nang": "4 nhóm Sync Slicers",
                "cach_thao_tac": "Chọn Quý (year_quarter), Ngành (sector_short), Vốn hóa (market_cap_tier) hoặc Mã CP (ticker).",
                "pham_vi_ap_dung": "Đồng bộ tự động trên cả 4 trang chính (Tổng quan, Khối ngoại, Nhóm ngành, Định giá).",
            },
            {
                "tinh_nang": "Liên thông Quý → Định giá",
                "cach_thao_tac": "Chọn Quý ở Slicer (VD: 2025-Q4); [Selected Fiscal Year] & [Selected Quarter] tự ánh xạ kỳ BCTC gần nhất <= quý lọc.",
                "pham_vi_ap_dung": "Trang 4 (Định giá P/E vs ROE) & Trang 6 (Web DSS).",
            },
            {
                "tinh_nang": "Reset bộ lọc nhanh",
                "cach_thao_tac": "Bấm nút 'Clear all slicers' trên thanh đầu trang.",
                "pham_vi_ap_dung": "Trang 1 → Trang 4.",
            },
            {
                "tinh_nang": "Drill-through Trang 5 (Chi tiết CP)",
                "cach_thao_tac": "Chuột phải vào 1 mã CP trên bảng/biểu đồ → chọn Drill through → Chi tiết CP; bấm nút Back để quay lại.",
                "pham_vi_ap_dung": "Từ bất kỳ visual nào có mã CP ở Trang 1–4.",
            },
            {
                "tinh_nang": "Đồng bộ Web DSS (1 chiều)",
                "cach_thao_tac": "Power BI tự ghép Slicer vào URL (?embed=1&quarter=...&sector=...&ticker=...) truyền vào Trang 6 hoặc nút Web URL.",
                "pham_vi_ap_dung": "1 chiều Power BI → Web (sandbox không cho Web đổi ngược Slicer của Power BI).",
            },
        ]
        web_m = catalog.get("dss deep-link url")
        if web_m:
            dax_snippet = f"-- [{web_m['name']}] ({web_m['source']})\n[{web_m['name']}] =\n{web_m['formula']}"
        bullets = [
            {
                "label": "Đồng bộ 4 trang",
                "text": "12/12 Slicer trên Trang 1–4 đã bật Sync Slicers (fieldChanges & filterChanges), kèm nút Clear all slicers xóa lọc 1 chạm.",
            },
            {
                "label": "Xem hồ sơ 1 mã (Trang 5)",
                "text": "Trang 5 (Chi tiết CP) ẩn ở chế độ thường; chuột phải vào bất kỳ mã cổ phiếu nào trên Trang 1–4 và chọn 'Drill through → Chi tiết CP' để mở.",
            },
            {
                "label": "Cơ chế tích hợp Web",
                "text": "Bộ lọc từ Power BI tự động truyền 1 chiều sang Web qua URL Query Params (?embed=1&quarter=...&sector=...&ticker=...).",
            },
        ]
    else:
        title = "Tổng quan kiến trúc Power BI Dashboard (6 trang · 77+ DAX Measures)"
        columns = ["trang", "ten_tab", "muc_tieu_nghiep_vu", "bieu_do_chinh"]
        for p in POWERBI_PAGES:
            records.append(
                {
                    "trang": p["page_no"],
                    "ten_tab": p["tab_name"],
                    "muc_tieu_nghiep_vu": p["purpose"],
                    "bieu_do_chinh": p["visuals"],
                }
            )
        bullets = [
            {
                "label": "Mô hình dữ liệu",
                "text": f"Kimball Star Schema 4 Dim – 3 Fact (6 quan hệ 1:N), {len(catalog)} Explicit DAX Measures chia theo Display Folders, 0 Implicit Aggregation, đồng bộ 100% số liệu live 20/11/2025 – 19/11/2026.",
            },
            {
                "label": "Cấu trúc báo cáo",
                "text": "Gồm 4 trang phân tích chính (Tổng quan, Khối ngoại, Nhóm ngành, Định giá), 1 trang Drill-through (Chi tiết CP) và Trang 6 nhúng trực tiếp Web DSS.",
            },
            {
                "label": "Gợi ý hỏi sâu hơn",
                "text": "Bạn có thể hỏi cụ thể: 'Công thức DAX của Tornado Trang 2?', 'Median P/E Trang 4 tính ra sao?', 'Cách dùng Drill-through Trang 5?' hoặc hỏi trực tiếp số liệu VN30.",
            },
        ]

    active_filters = [f"{k}={v}" for k, v in (filters or {}).items() if v]
    if active_filters:
        bullets.append(
            {
                "label": "Ngữ cảnh lọc đang bật",
                "text": "Đang áp dụng bộ lọc: " + ", ".join(active_filters) + ".",
            }
        )

    return {
        "title": title,
        "columns": columns,
        "records": records,
        "summary_note": {
            "title": title,
            "policy_refs": [],
            "bullets": bullets,
        },
        "chart": {
            "type": "none",
            "title": title,
            "subtitle": "Tri thức trích xuất trực tiếp từ Dashboard.pbix & bộ DAX Measures",
        },
        "dax_snippet": dax_snippet,
    }
