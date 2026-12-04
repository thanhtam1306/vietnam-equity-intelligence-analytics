"""
==============================================================================
UNIT TESTS: POWER BI INTEGRATION, IFRAME EMBED & DAX KNOWLEDGE ENGINE
File: decision_support/tests/test_powerbi_integration.py
==============================================================================
"""

from decision_support.app import app
from decision_support.engine.equity_engine import get_equity_engine
from decision_support.engine.powerbi_knowledge import load_dax_catalog


def test_dax_catalog_loads_real_measures():
    catalog = load_dax_catalog()
    assert len(catalog) >= 30
    assert "is topbottom 5 foreign net" in catalog
    assert "median p/e ratio" in catalog
    assert "dss deep-link url" in catalog
    assert "dss embed html" in catalog
    assert "RANKX" in catalog["is topbottom 5 foreign net"]["formula"]


def test_powerbi_dax_question_routes_without_sql_hallucination():
    engine = get_equity_engine()
    res = engine.query("Công thức DAX của biểu đồ Tornado Trang 2 tính thế nào?")
    assert res["status"] == "ok"
    assert res["intent_code"] == "POWER_BI_GUIDE"
    assert res["engine_mode"] == "powerbi_knowledge"
    assert "RANKX" in res["sql_query"]
    assert res["total_rows"] >= 1


def test_powerbi_page_and_interaction_questions():
    engine = get_equity_engine()

    res_p5 = engine.query("Làm sao dùng Drill-through để xem Trang 5 Chi tiết CP?")
    assert res_p5["status"] == "ok"
    assert res_p5["intent_code"] == "POWER_BI_GUIDE"
    assert any("Drill-through" in str(r) or "Drill through" in str(r) for r in res_p5["records"])

    res_overview = engine.query("Tổng quan các trang Power BI Dashboard?")
    assert res_overview["status"] == "ok"
    assert res_overview["intent_code"] == "POWER_BI_GUIDE"
    assert res_overview["total_rows"] == 6


def test_flask_allows_iframe_and_syncs_url_filters():
    client = app.test_client()

    r_home = client.get("/?embed=1&quarter=2025-Q4&sector=Ng%C3%A2n%20h%C3%A0ng")
    assert r_home.status_code == 200
    assert "X-Frame-Options" not in r_home.headers
    assert "Content-Security-Policy" not in r_home.headers
    assert r_home.headers.get("Access-Control-Allow-Origin") == "*"
    assert "no-store" in r_home.headers.get("Cache-Control", "")
    html = r_home.get_data(as_text=True)
    # Power BI sandbox iframe không bật allow-forms -> không dùng <form> / type="submit" cho chat
    assert "<form" not in html
    assert 'type="submit"' not in html
    assert 'type="button" id="btnSendChat"' in html
    assert 'id="btnClearChat"' in html

    r_opt = client.options("/api/investigate", headers={"Origin": "null"})
    assert r_opt.status_code == 204
    assert r_opt.headers.get("Access-Control-Allow-Origin") == "*"
    assert r_opt.headers.get("Access-Control-Allow-Private-Network") == "true"
    assert "POST" in r_opt.headers.get("Access-Control-Allow-Methods", "")

    r_init = client.get("/api/init?quarter=2025-Q4&ticker=VCB&page=chi_tiet_cp")
    assert r_init.status_code == 200
    data = r_init.get_json()
    assert data["applied_filters"]["quarter"] == "2025-Q4"
    assert data["applied_filters"]["ticker"] == "VCB"
    assert data["active_page"] == "chi_tiet_cp"
    assert data["initial_result"]["status"] == "ok"
    assert data["initial_result"]["intent_code"] == "TICKER_PROFILE"


def test_investigate_endpoint_supports_powerbi_guide():
    client = app.test_client()
    resp = client.post(
        "/api/investigate",
        json={
            "question": "Median P/E trên Trang 4 tính ra sao?",
            "filters": {"quarter": "2026-Q3"},
            "active_page": "dinh_gia",
        },
    )
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["status"] == "ok"
    assert data["intent_code"] == "POWER_BI_GUIDE"
    assert "Median P/E Ratio" in data["sql_query"]


def test_chat_history_persists_across_slicer_reloads_and_clears(tmp_path, monkeypatch):
    from decision_support.core import chat_store

    test_db = str(tmp_path / "test_chat_sessions.sqlite3")
    monkeypatch.setattr(chat_store, "DEFAULT_STORE_PATH", test_db)
    # Rebind default arg references in app via monkeypatching wrapper functions
    orig_get = chat_store.get_history
    orig_append = chat_store.append_turn
    orig_clear = chat_store.clear_history

    import decision_support.app as app_module

    monkeypatch.setattr(
        app_module,
        "get_history",
        lambda key, **kw: orig_get(key, db_path=test_db, **kw),
    )
    monkeypatch.setattr(
        app_module,
        "append_turn",
        lambda key, q, r, **kw: orig_append(key, q, r, db_path=test_db, **kw),
    )
    monkeypatch.setattr(
        app_module,
        "clear_history",
        lambda key, **kw: orig_clear(key, db_path=test_db, **kw),
    )

    client = app.test_client()
    pbi_headers = {
        "X-Forwarded-For": "203.0.113.42",
        "User-Agent": "PowerBI-Desktop-WebView2/Test",
    }

    # 1. Ban đầu rỗng
    r0 = client.get("/api/chat-history", headers=pbi_headers)
    assert r0.status_code == 200
    assert r0.get_json()["history"] == []

    # 2. Gửi câu hỏi từ khung chat (save_chat=True)
    r_ask = client.post(
        "/api/investigate",
        headers=pbi_headers,
        json={
            "question": "Top 10 mã dẫn đầu thanh khoản VN30?",
            "filters": {"quarter": "2026-Q3"},
            "save_chat": True,
        },
    )
    assert r_ask.status_code == 200

    # 3. Mô phỏng Power BI đổi Slicer → iframe reload và gọi GET /api/chat-history
    r1 = client.get("/api/chat-history", headers=pbi_headers)
    assert r1.status_code == 200
    hist = r1.get_json()["history"]
    assert len(hist) == 1
    assert hist[0]["question"] == "Top 10 mã dẫn đầu thanh khoản VN30?"
    assert hist[0]["result"]["status"] == "ok"

    # 4. Người dùng bấm "Xóa hội thoại"
    r_clr = client.post("/api/chat-history/clear", headers=pbi_headers, json={})
    assert r_clr.status_code == 200
    assert r_clr.get_json()["cleared"] is True

    r2 = client.get("/api/chat-history", headers=pbi_headers)
    assert r2.get_json()["history"] == []


def test_chat_store_ttl_expiration(tmp_path):
    from decision_support.core import chat_store

    test_db = str(tmp_path / "ttl_test.sqlite3")
    key = chat_store.build_session_key("10.0.0.1", "TestUA")
    chat_store.append_turn(key, "Câu hỏi cũ", {"status": "ok"}, db_path=test_db, ttl_seconds=7200)
    assert len(chat_store.get_history(key, db_path=test_db, ttl_seconds=7200)) == 1

    # Lùi timestamp quá 2 giờ để kiểm tra cơ chế tự dọn TTL
    import sqlite3
    import time

    with sqlite3.connect(test_db) as conn:
        conn.execute("UPDATE chat_sessions SET updated_at = ?", (time.time() - 7300,))

    assert chat_store.get_history(key, db_path=test_db, ttl_seconds=7200) == []
