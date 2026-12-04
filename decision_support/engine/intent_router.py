"""
==============================================================================
MODULE: INTENT ROUTER & ENTITY EXTRACTOR
File: decision_support/engine/intent_router.py
==============================================================================
Phân tích câu hỏi tự nhiên tiếng Việt / tiếng Anh, bóc tách thực thể
(mã cổ phiếu, ngành ICB, quý, Top N, văn bản pháp lý) và định tuyến về
đúng bài toán phân tích hoặc tầng Gemini Text-to-SQL cho câu hỏi tự do.
"""

import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from ..core.catalog import get_known_tickers, get_sector_aliases

FALLBACK_TICKERS = {
    "ACB", "BCM", "BID", "BVH", "CTG", "FPT", "GAS", "GVR", "HDB", "HPG",
    "KDH", "MBB", "MSN", "MWG", "NKG", "PLX", "PNJ", "POW", "PVD", "SAB",
    "SHB", "SSB", "SSI", "STB", "TCB", "TPB", "VCB", "VCI", "VHM", "VIB",
    "VIC", "VJC", "VND", "VNM", "VPB", "VRE",
}


@dataclass
class QueryEntities:
    ticker: Optional[str] = None
    tickers: List[str] = field(default_factory=list)
    sector: Optional[str] = None
    quarter: Optional[str] = None
    market_cap_tier: Optional[str] = None
    limit: int = 10
    has_explicit_limit: bool = False
    sort_order: str = "DESC"
    asks_one_sided_foreign: bool = False
    policy_keyword: Optional[str] = None


@dataclass
class QueryIntent:
    intent_code: str
    intent_title: str
    entities: QueryEntities = field(default_factory=QueryEntities)
    use_llm: bool = False


def _extract_tickers(text: str) -> List[str]:
    known = get_known_tickers() or FALLBACK_TICKERS
    tokens = re.findall(r"\b[A-Za-z]{3}\b", text.upper())
    found: List[str] = []
    for tok in tokens:
        if tok in known and tok not in found:
            found.append(tok)
    return found


def _extract_ticker(text: str) -> Optional[str]:
    found = _extract_tickers(text)
    return found[0] if found else None


def _contains_whole_term(text_lower: str, term: str) -> bool:
    """Khớp từ/cụm từ theo ranh giới từ Unicode (tránh 'it' khớp 'profit' hay 'điện' khớp 'đại diện')."""
    pattern = rf"(?<![A-Za-z0-9À-ỹ]){re.escape(term.lower())}(?![A-Za-z0-9À-ỹ])"
    return re.search(pattern, text_lower) is not None


def _extract_sector(text_lower: str) -> Optional[str]:
    for canonical, aliases in get_sector_aliases().items():
        if _contains_whole_term(text_lower, canonical):
            return canonical
        for alias in aliases:
            if _contains_whole_term(text_lower, alias):
                return canonical
    return None


def _extract_quarter(text: str) -> Optional[str]:
    # Hỗ trợ dạng 2026-Q3, Q3/2026, Q3 2026, quý 3 năm 2026
    m1 = re.search(r"(202[56])\s*[-/]?\s*Q([1-4])", text, flags=re.IGNORECASE)
    if m1:
        return f"{m1.group(1)}-Q{m1.group(2)}"
    m2 = re.search(r"(?:Q|quý\s*)([1-4])\s*[/\-\s]*(?:năm\s*)?(202[56])", text, flags=re.IGNORECASE)
    if m2:
        return f"{m2.group(2)}-Q{m2.group(1)}"
    return None


def _extract_limit(text_lower: str, default: int = 10):
    m = re.search(r"\btop\s*(\d{1,2})\b", text_lower)
    if m:
        return max(1, min(30, int(m.group(1)))), True
    m2 = re.search(r"\b(\d{1,2})\s*(?:mã|cổ phiếu|cp|ngành)\b", text_lower)
    if m2:
        val = int(m2.group(1))
        if 1 <= val <= 30:
            return val, True
    return default, False


def _extract_policy_keyword(text_lower: str) -> Optional[str]:
    policy_patterns = [
        ("68/2024", ["68/2024", "thông tư 68", "tt 68", "tt68", "non-prefunding", "không ký quỹ", "npf"]),
        ("1726", ["1726", "nâng hạng", "ftse"]),
        ("155/2020", ["155/2020", "room ngoại", "fol", "nghị định 155"]),
        ("120/2020", ["120/2020", "biên độ", "thông tư 120"]),
        ("31/2024", ["luật đất đai", "31/2024"]),
        ("72/2024", ["vat", "72/2024", "giảm thuế"]),
        ("02/2023", ["02/2023", "nhóm nợ", "cơ cấu nợ"]),
        ("01/2024", ["chỉ thị 01", "room tín dụng", "tăng trưởng tín dụng"]),
        ("96/2020", ["96/2020", "công bố thông tin", "bctc"]),
        ("54/2019", ["luật chứng khoán", "54/2019"]),
    ]
    for code, kws in policy_patterns:
        if any(kw in text_lower for kw in kws):
            return code
    return None


def route_query_intent(
    question: str,
    filters: Optional[Dict[str, Optional[str]]] = None,
) -> QueryIntent:
    """
    Định tuyến câu hỏi nghiệp vụ vào Intent chuẩn kèm thực thể bóc tách.
    """
    filters = filters or {}
    q = (question or "").strip()
    ql = q.lower()

    extracted_tickers = _extract_tickers(q)
    primary_ticker = extracted_tickers[0] if extracted_tickers else (filters.get("ticker") or None)

    extracted_limit, has_explicit_limit = _extract_limit(ql, default=10)
    entities = QueryEntities(
        ticker=primary_ticker,
        tickers=extracted_tickers,
        sector=_extract_sector(ql) or filters.get("sector") or None,
        quarter=_extract_quarter(q) or filters.get("quarter") or None,
        market_cap_tier=filters.get("market_cap_tier") or None,
        limit=extracted_limit,
        has_explicit_limit=has_explicit_limit,
        policy_keyword=_extract_policy_keyword(ql),
    )

    asks_both_foreign = any(k in ql for k in ["mua bán ròng", "mua/bán ròng", "mua / bán ròng", "gom ròng và bán"])
    has_buy_term = any(k in ql for k in ["mua ròng", "gom ròng", "mua nhiều", "mua mạnh"])
    asks_sell_foreign = any(
        k in ql
        for k in [
            "bán ròng mạnh", "bán mạnh", "xả mạnh",
            "bán ròng nhiều", "bán nhiều nhất", "bị bán ròng", "xả nhiều", "bán tháo", "xả ròng",
        ]
    ) or ("bán ròng" in ql and not has_buy_term and not asks_both_foreign)
    asks_buy_foreign = any(
        k in ql
        for k in ["mua ròng mạnh", "mua ròng nhiều", "gom ròng mạnh", "gom ròng nhiều", "mua nhiều nhất"]
    )
    if any(k in ql for k in ["thấp nhất", "nhỏ nhất", "yếu nhất", "kém nhất"]) or (asks_sell_foreign and not asks_both_foreign):
        entities.sort_order = "ASC"
    if has_explicit_limit and not asks_both_foreign and (asks_sell_foreign or asks_buy_foreign):
        entities.asks_one_sided_foreign = True

    has_pe_kw = re.search(r"(?<![a-z0-9])p/?e(?![a-z0-9])", ql) is not None

    # 0. Hỏi đáp về Power BI Dashboard, công thức DAX Measures, Slicer & Drill-through
    pbi_explicit_kws = [
        "power bi", "powerbi", "pbix", "dashboard", "dax", "measure", "slicer",
        "drill-through", "drill through", "tear sheet", "tornado", "treemap",
        "trang 1", "trang 2", "trang 3", "trang 4", "trang 5", "trang 6",
        "page 1", "page 2", "page 3", "page 4", "page 5", "page 6",
        "clear all slicers", "nhúng web", "iframe", "html content", "chi tiết cp",
    ]
    pbi_formula_kws = ["công thức", "tính như thế nào", "tính thế nào", "tính ra sao", "nằm ở trang nào", "xem ở trang nào"]
    if any(k in ql for k in pbi_explicit_kws) or (
        any(k in ql for k in pbi_formula_kws)
        and (
            has_pe_kw
            or any(k in ql for k in ["roe", "sma20", "velocity", "vòng quay", "lũy kế", "delta", "drawdown", "biểu đồ", "báo cáo", "trang", "tỷ trọng", "ngày trong tuần"])
        )
    ):
        return QueryIntent("POWER_BI_GUIDE", "Hướng dẫn Power BI Dashboard & Công thức DAX", entities)

    # 1. Tra cứu thuần văn bản pháp lý (nếu không hỏi kèm bảng số giao dịch cụ thể)
    asks_trading_data = has_pe_kw or any(
        k in ql
        for k in ["top", "mã nào", "bao nhiêu", "bán ròng", "mua ròng", "thanh khoản", "roe", "sma20", "tỷ trọng", "so sánh"]
    )
    if (entities.policy_keyword or any(k in ql for k in ["pháp lý", "quy định", "văn bản", "nghị định", "thông tư", "luật"])) and not asks_trading_data:
        return QueryIntent("LEGAL_POLICY", "Tra cứu quy định & văn bản pháp lý", entities)

    # 1b. So sánh đa mã cổ phiếu (2+ mã cụ thể trong câu hỏi)
    if len(entities.tickers) >= 2:
        label = ", ".join(entities.tickers[:6])
        return QueryIntent("TICKER_COMPARISON", f"So sánh chỉ số giao dịch & định giá ({label})", entities)

    # 2. Độ trễ bán ròng khối ngoại T+1 / T+2
    if any(k in ql for k in ["t+1", "t+2", "độ trễ", "sau khi ngoại bán", "quán tính"]):
        return QueryIntent("FOREIGN_LAG_IMPACT", "Tác động độ trễ T+1 / T+2 khi khối ngoại bán ròng", entities)

    # 2b. Hiệu ứng ngày trong tuần (ưu tiên trước FOREIGN_NET_RANKING cho câu như "Thứ mấy khối ngoại xả mạnh nhất?")
    if any(k in ql for k in ["ngày trong tuần", "trong tuần", "thứ mấy", "thứ hai", "thứ ba", "thứ tư", "thứ năm", "thứ sáu", "weekday", "monday"]):
        return QueryIntent("WEEKDAY_EFFECT", "Hiệu ứng giao dịch theo ngày trong tuần", entities)

    # 3. Xu hướng khối ngoại theo tháng
    if any(k in ql for k in ["khối ngoại", "nước ngoài", "ngoại"]) and any(
        k in ql for k in ["theo tháng", "xu hướng", "diễn biến", "lũy kế", "12 tháng", "13 tháng"]
    ):
        return QueryIntent("FOREIGN_MONTHLY_TREND", "Diễn biến mua / bán ròng khối ngoại theo tháng", entities)

    # 4. Top mua / bán ròng khối ngoại
    if any(k in ql for k in ["khối ngoại", "nước ngoài", "bán ròng", "mua ròng", "room ngoại"]):
        return QueryIntent("FOREIGN_NET_RANKING", "Mua / Bán ròng khối ngoại theo mã", entities)

    # 5. Luân chuyển dòng tiền ngành qua các quý
    if any(k in ql for k in ["luân chuyển", "rotation", "qua các quý", "theo quý"]) and any(
        k in ql for k in ["ngành", "icb", "nhóm"]
    ):
        return QueryIntent("SECTOR_ROTATION", "Luân chuyển tỷ trọng thanh khoản nhóm ngành qua các quý", entities)

    # 6. Phân bổ theo nhóm ngành ICB
    if any(k in ql for k in ["nhóm ngành", "theo ngành", "các ngành", "ngành nào", "icb"]) and not any(
        k in ql for k in ["p/e", "roe", "định giá", "sma"]
    ):
        return QueryIntent("SECTOR_FLOW", "Thanh khoản & dòng tiền theo nhóm ngành ICB", entities)

    # 7. Ma trận Định giá P/E vs ROE / P/E thấp ROE cao
    if has_pe_kw or any(k in ql for k in ["p/b", "roe", "định giá", "rẻ", "value champion", "bẫy giá rẻ", "value trap", "sinh lời"]):
        return QueryIntent("VALUATION_MATRIX", "Định giá P/E và hiệu quả sinh lời ROE", entities)

    # 8. Kỹ thuật SMA20
    if any(k in ql for k in ["sma20", "sma 20", "đường trung bình", "kỹ thuật", "trên sma", "dưới sma", "động lượng"]):
        return QueryIntent("TECHNICAL_SMA20", "Vị thế giá so với đường SMA20", entities)

    # 9. Vòng quay cổ phiếu (Turnover Velocity)
    if any(k in ql for k in ["vòng quay", "velocity", "đổi chủ", "cô đặc"]):
        return QueryIntent("TURNOVER_VELOCITY", "Vận tốc vòng quay cổ phiếu", entities)

    # 11. Hồ sơ chi tiết 1 mã cổ phiếu cụ thể
    if entities.ticker and not any(k in ql for k in ["top ", "so sánh các", "toàn thị trường"]):
        return QueryIntent("TICKER_PROFILE", f"Hồ sơ giao dịch & định giá mã {entities.ticker}", entities)

    # 12. Top thanh khoản / GTGD
    if any(k in ql for k in ["thanh khoản", "gtgd", "giá trị giao dịch", "khối lượng", "top 10", "top 5", "hút tiền", "tổng quan"]):
        scope_parts = []
        if entities.sector:
            scope_parts.append(entities.sector)
        if entities.quarter:
            scope_parts.append(entities.quarter)
        scope_suffix = f" — {' · '.join(scope_parts)}" if scope_parts else " VN30"
        return QueryIntent("TOP_TURNOVER", f"Top {entities.limit} cổ phiếu dẫn đầu thanh khoản{scope_suffix}", entities)

    # 13. Câu hỏi tự do phức hợp -> ưu tiên Gemini Text-to-SQL (có fallback sang TOP_TURNOVER)
    return QueryIntent("FREEFORM_AI", "Phân tích dữ liệu theo yêu cầu", entities, use_llm=True)
