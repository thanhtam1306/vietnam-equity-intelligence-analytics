"""
Regression Test Suite — Wave 3 (P2/P3 Power BI Embed, TMDL Parser, Frontend & Infra Hardening).
Khóa chặt toàn bộ lỗi P2/P3 phát hiện trong kiểm định độc lập Task 26:
- P2-1: TMDL parser không dính metadata (dataCategory:, summarizeBy:, isHidden...) vào công thức DAX;
        khớp chuẩn câu hỏi có 'PE?' cuối câu.
- P2-2: Dual Y-axis cho grouped_bar của TICKER_COMPARISON; app.js xử lý null -> '—',
        fallback clipboard (copyTextSafe), giữ ẩn #filterBar trong embed-mode, bỏ dead code hydrateChatHistory.
- P2-3: /api/init sanitize applied_filters (chặn XSS/rác), CSP frame-ancestors *,
        chat_store đóng connection & BEGIN IMMEDIATE an toàn, db._query_cache bị giới hạn dung lượng.
"""

from pathlib import Path

from decision_support.app import app
from decision_support.core import chat_store, db
from decision_support.engine.equity_engine import get_equity_engine
from decision_support.engine.powerbi_knowledge import answer_powerbi_question, load_dax_catalog

JS_PATH = Path(__file__).resolve().parents[1] / "static" / "js" / "app.js"


def test_p2_1_tmdl_parser_has_zero_leaked_metadata_in_all_measures():
    load_dax_catalog.cache_clear()
    cat = load_dax_catalog()
    assert len(cat) >= 75
    forbidden_tokens = [
        "dataCategory:",
        "displayFolder:",
        "formatString:",
        "summarizeBy:",
        "lineageTag:",
        "changedProperty",
    ]
    for name, item in cat.items():
        for bad in forbidden_tokens:
            assert bad not in item["formula"], f"Leaked '{bad}' in measure '{name}'"

    # Câu hỏi kết thúc bằng 'PE?' vẫn khớp đúng các measure P/E
    ans = answer_powerbi_question("Công thức DAX tính PE?")
    assert "Median P/E Ratio" in ans["dax_snippet"]


def test_p2_2_ticker_comparison_chart_uses_dual_y_axis():
    engine = get_equity_engine()
    res = engine.query("So sánh VCB, BID và TCB?")
    chart = res["chart"]
    assert chart["type"] == "grouped_bar"
    axis_indices = {s["name"]: s.get("yAxisIndex") for s in chart["series"]}
    assert axis_indices["GTGD (nghìn tỷ)"] == 0
    assert axis_indices["ROE (%)"] == 1
    assert axis_indices["Lợi suất kỳ (%)"] == 1


def test_p2_2_frontend_js_guards_null_clipboard_embed_and_no_dead_code():
    js_src = JS_PATH.read_text(encoding="utf-8")
    assert "copyTextSafe" in js_src
    assert "!state.embedMode && target === \"research\"" in js_src
    assert "val === null || val === undefined" in js_src
    assert "simRequestSeq" in js_src
    assert "function hydrateChatHistory" not in js_src


def test_p2_3_api_init_sanitizes_applied_filters_and_allows_powerbi_iframe():
    client = app.test_client()
    resp = client.get("/api/init?quarter=INVALID_Q&sector=<script>alert(1)</script>&ticker=VCB")
    assert resp.status_code == 200
    assert "X-Frame-Options" not in resp.headers
    assert "Content-Security-Policy" not in resp.headers
    data = resp.get_json()
    applied = data["applied_filters"]
    assert applied["quarter"] is None
    assert applied["sector"] is None
    assert applied["ticker"] == "VCB"


def test_p2_3_chat_store_closing_and_begin_immediate_persistence(tmp_path):
    db_file = str(tmp_path / "chat_test.sqlite3")
    key = chat_store.build_session_key("127.0.0.1", "pytest-agent", explicit_session_id="wave3")
    chat_store.append_turn(key, "Q1", {"status": "ok"}, db_path=db_file)
    chat_store.append_turn(key, "Q2", {"status": "ok"}, db_path=db_file)
    hist = chat_store.get_history(key, db_path=db_file)
    assert [h["question"] for h in hist] == ["Q1", "Q2"]
    chat_store.clear_history(key, db_path=db_file)
    assert chat_store.get_history(key, db_path=db_file) == []


def test_p2_3_db_query_cache_respects_max_entries_cap(monkeypatch):
    db.clear_query_cache()
    monkeypatch.setattr(db, "MAX_CACHE_ENTRIES", 3)
    for i in range(5):
        db.execute_cached_query(f"SELECT ticker FROM dim_company LIMIT {i + 1}")
    assert len(db._query_cache) <= 3
    db.clear_query_cache()


def test_cross_phase_sector_aliases_match_dim_sector_100_percent():
    """Khóa chặt 100% khóa trong get_sector_aliases() phải tồn tại chính xác trong dim_sector."""
    from decision_support.core.catalog import get_sector_aliases, load_metadata_snapshot

    meta = load_metadata_snapshot()
    db_sectors = {s["sector_name_vn"] for s in meta["sectors"]}
    alias_keys = set(get_sector_aliases().keys())
    assert alias_keys == db_sectors

    engine = get_equity_engine()
    res_sec = engine.query("Thanh khoản ngành Chứng khoán?")
    assert res_sec["status"] == "ok" and res_sec["total_rows"] > 0

    res_en = engine.query("Thanh khoản ngành Dầu khí?")
    assert res_en["status"] == "ok" and res_en["total_rows"] > 0


def test_cross_phase_dax_participation_rate_lookup():
    ans = answer_powerbi_question("Công thức DAX tính tỷ trọng tham gia khối ngoại?")
    assert "Foreign Participation Rate (%)" in ans["dax_snippet"]
