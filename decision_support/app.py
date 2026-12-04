"""
==============================================================================
VIETNAM EQUITY INTELLIGENCE — DECISION SUPPORT WEB APPLICATION (FLASK)
File: decision_support/app.py
==============================================================================
Ứng dụng web nội bộ tra cứu dữ liệu, phân tích dòng tiền & định giá VN30.
Chạy cục bộ:
    python -m decision_support.app
Hoặc qua Gunicorn:
    gunicorn decision_support.app:app
"""

import os
import time
from typing import Any, Dict, Optional, Tuple

from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request, send_from_directory

from decision_support.core.catalog import load_metadata_snapshot, sanitize_filters_against_catalog
from decision_support.core.chat_store import (
    DEFAULT_TTL_SECONDS,
    append_turn,
    build_session_key,
    clear_history,
    get_history,
)
from decision_support.core.db import test_connection
from decision_support.engine.equity_engine import get_equity_engine
from decision_support.engine.portfolio_simulator import simulate_portfolio

load_dotenv()

app = Flask(
    __name__,
    template_folder="templates",
    static_folder="static",
)
app.config["JSON_AS_ASCII"] = False
app.config["TEMPLATES_AUTO_RELOAD"] = True
app.jinja_env.auto_reload = True


@app.before_request
def handle_cors_preflight():
    """Xử lý preflight OPTIONS khi ứng dụng chạy trong iframe sandbox (Origin: null) của Power BI."""
    if request.method == "OPTIONS":
        return ("", 204)


@app.after_request
def allow_powerbi_iframe(response):
    """Cho phép nhúng iframe và gọi API từ Power BI Desktop (ms-pbi://, Origin: null) & Power BI Service."""
    response.headers.pop("X-Frame-Options", None)
    response.headers.pop("Content-Security-Policy", None)
    response.headers["Access-Control-Allow-Origin"] = "*"
    response.headers["Access-Control-Allow-Methods"] = "GET, POST, DELETE, OPTIONS"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type, Accept"
    response.headers["Access-Control-Allow-Private-Network"] = "true"
    response.headers["Access-Control-Max-Age"] = "86400"
    if response.mimetype == "text/html":
        response.headers["Cache-Control"] = "no-store, max-age=0"
    elif request.path.startswith("/static/vendor/"):
        # Thư viện vendor bất biến (echarts.min.js ~1MB): cache dài hạn để WebView2 không tải lại khi đổi Slicer
        response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
    elif request.path.startswith("/static/"):
        response.headers["Cache-Control"] = "public, max-age=604800"
    return response


_default_sim_cache: Optional[Tuple[float, Dict[str, Any]]] = None
_health_cache: Optional[Tuple[float, Dict[str, Any]]] = None
_MEM_CACHE_TTL = 300.0


def _get_cached_health() -> Dict[str, Any]:
    global _health_cache
    now = time.monotonic()
    if _health_cache is not None and (now - _health_cache[0]) < _MEM_CACHE_TTL:
        return _health_cache[1]
    res = test_connection()
    _health_cache = (now, res)
    return res


def _get_default_simulation() -> Dict[str, Any]:
    global _default_sim_cache
    now = time.monotonic()
    if _default_sim_cache is not None and (now - _default_sim_cache[0]) < _MEM_CACHE_TTL:
        return _default_sim_cache[1]
    res = simulate_portfolio(45, 25, 10, 20, total_capital_bn=100)
    _default_sim_cache = (now, res)
    return res


def _resolve_chat_session_key(explicit_sid: Optional[str] = None) -> str:
    forwarded_for = request.headers.get("X-Forwarded-For", "")
    client_ip = forwarded_for or (request.remote_addr or "unknown")
    user_agent = request.headers.get("User-Agent", "")
    return build_session_key(client_ip, user_agent, explicit_session_id=explicit_sid)


def _extract_filters(payload: Optional[Dict[str, Any]]) -> Dict[str, Optional[str]]:
    data = payload or {}
    return {
        "quarter": (data.get("quarter") or "").strip() or None,
        "sector": (data.get("sector") or "").strip() or None,
        "market_cap_tier": (data.get("market_cap_tier") or "").strip() or None,
        "ticker": (data.get("ticker") or "").strip().upper() or None,
    }


def _build_init_payload() -> Dict[str, Any]:
    engine = get_equity_engine()
    health = _get_cached_health()
    meta = load_metadata_snapshot()
    raw_init_filters = _extract_filters(
        {
            "quarter": request.args.get("quarter"),
            "sector": request.args.get("sector"),
            "market_cap_tier": request.args.get("market_cap_tier"),
            "ticker": request.args.get("ticker"),
        }
    )
    init_filters = sanitize_filters_against_catalog(raw_init_filters)
    active_page = (request.args.get("page") or "").strip() or None
    kpis = engine.get_scoped_kpis(init_filters)

    custom_q = (request.args.get("q") or "").strip()
    if custom_q:
        default_q = custom_q
    elif init_filters.get("ticker"):
        default_q = f"Phân tích chi tiết giao dịch mã {init_filters['ticker']}"
    elif init_filters.get("sector"):
        default_q = f"Top 10 mã dẫn đầu thanh khoản ngành {init_filters['sector']}?"
    else:
        default_q = "Top 5 mã khối ngoại bán ròng mạnh nhất và tác động của Thông tư 68/2024?"

    initial_result = engine.query(default_q, filters=init_filters, active_page=active_page)
    initial_sim = _get_default_simulation()

    explicit_sid = (request.args.get("session_id") or "").strip() or None
    chat_history = get_history(_resolve_chat_session_key(explicit_sid))

    return {
        "health": health,
        "llm_enabled": engine.semantic_analyst.is_available(),
        "metadata": meta,
        "applied_filters": init_filters,
        "active_page": active_page,
        "kpis": kpis,
        "initial_result": initial_result,
        "initial_simulation": initial_sim,
        "chat_history": chat_history,
    }


@app.route("/")
def index():
    embed_mode = (request.args.get("embed") or "").strip().lower() in ("1", "true")
    initial_data = _build_init_payload()
    return render_template("index.html", embed_mode=embed_mode, initial_data=initial_data)


@app.route("/favicon.ico")
def favicon():
    return send_from_directory(
        os.path.join(app.static_folder or "static", "img"),
        "favicon.svg",
        mimetype="image/svg+xml",
    )


@app.route("/api/health", methods=["GET"])
def api_health():
    return jsonify(test_connection())


@app.route("/api/init", methods=["GET"])
def api_init():
    return jsonify(_build_init_payload())


@app.route("/api/kpis", methods=["POST"])
def api_kpis():
    payload = request.get_json(silent=True) or {}
    filters = _extract_filters(payload.get("filters") or payload)
    engine = get_equity_engine()
    return jsonify({"status": "ok", "kpis": engine.get_scoped_kpis(filters)})


@app.route("/api/investigate", methods=["POST"])
def api_investigate():
    payload = request.get_json(silent=True) or {}
    question = (payload.get("question") or "").strip()
    filters = _extract_filters(payload.get("filters"))
    prefer_llm = bool(payload.get("prefer_llm", False))
    active_page = (payload.get("active_page") or "").strip() or None
    save_chat = bool(payload.get("save_chat", False))
    explicit_sid = (payload.get("session_id") or "").strip() or None
    engine = get_equity_engine()
    result = engine.query(question, filters=filters, prefer_llm=prefer_llm, active_page=active_page)
    if save_chat and question:
        session_key = _resolve_chat_session_key(explicit_sid)
        append_turn(session_key, question, result)
    status_code = 200 if result.get("status") == "ok" else 400
    return jsonify(result), status_code


@app.route("/api/chat-history", methods=["GET", "DELETE"])
def api_chat_history():
    explicit_sid = (request.args.get("session_id") or "").strip() or None
    session_key = _resolve_chat_session_key(explicit_sid)
    if request.method == "DELETE":
        clear_history(session_key)
        return jsonify({"status": "ok", "cleared": True})
    turns = get_history(session_key)
    return jsonify(
        {
            "status": "ok",
            "history": turns,
            "ttl_seconds": DEFAULT_TTL_SECONDS,
        }
    )


@app.route("/api/chat-history/clear", methods=["POST"])
def api_chat_history_clear():
    payload = request.get_json(silent=True) or {}
    explicit_sid = (payload.get("session_id") or request.args.get("session_id") or "").strip() or None
    session_key = _resolve_chat_session_key(explicit_sid)
    clear_history(session_key)
    return jsonify({"status": "ok", "cleared": True})


@app.route("/api/simulate", methods=["POST"])
def api_simulate():
    payload = request.get_json(silent=True) or {}
    try:
        res = simulate_portfolio(
            w_core_bank=float(payload.get("w_core_bank", 45)),
            w_value_nonbank=float(payload.get("w_value_nonbank", 25)),
            w_growth_retail=float(payload.get("w_growth_retail", 10)),
            w_cash=float(payload.get("w_cash", 20)),
            total_capital_bn=float(payload.get("total_capital_bn", 100)),
        )
        return jsonify({"status": "ok", "simulation": res})
    except Exception as exc:
        return jsonify({"status": "error", "error_message": str(exc)}), 400


if __name__ == "__main__":
    port = int(os.getenv("PORT", "8501"))
    app.run(host="0.0.0.0", port=port, debug=False)
