"""
==============================================================================
MODULE: EQUITY ANALYTICS ENGINE ORCHESTRATOR
File: decision_support/engine/equity_engine.py
==============================================================================
Điều phối toàn bộ chu trình xử lý yêu cầu:
Question + Context Filters -> Scoped KPIs -> Intent Router / Gemini Text-to-SQL
-> SQL Guardrails -> Execute Query -> Tóm tắt nhận định + ECharts Payload.
"""

import logging
import time
from typing import Any, Dict, List, Optional

import pandas as pd

from ..core.catalog import sanitize_filters_against_catalog
from ..core.db import execute_cached_query, execute_query, get_active_backend
from ..core.sql_guardrails import SQLSecurityError, validate_and_sanitize_sql
from .intent_router import route_query_intent
from .powerbi_knowledge import answer_powerbi_question
from .query_builder import build_scoped_kpi_sql, build_sql_for_intent
from .semantic_analyst import SemanticEquityAnalyst
from .storytelling_formatter import build_chart_config, build_summary_note

logger = logging.getLogger("VietnamEquityDSS.Engine")


def _clean_value(v: Any) -> Any:
    if pd.isna(v):
        return None
    if hasattr(v, "item"):
        return v.item()
    return v


def _df_to_records(df: pd.DataFrame) -> List[Dict[str, Any]]:
    records = []
    for _, row in df.iterrows():
        records.append({col: _clean_value(row[col]) for col in df.columns})
    return records


class EquityDecisionEngine:
    """Bộ điều phối phân tích thị trường chứng khoán VN30."""

    def __init__(self) -> None:
        self.semantic_analyst = SemanticEquityAnalyst()

    def get_scoped_kpis(self, filters: Optional[Dict[str, Optional[str]]] = None) -> Dict[str, Any]:
        """Tính 4 chỉ số KPI động theo bộ lọc ngữ cảnh hiện tại (có whitelist & TTL cache)."""
        clean_filters = sanitize_filters_against_catalog(filters)
        sql_market, sql_val, sql_sma = build_scoped_kpi_sql(clean_filters)
        df_m = execute_cached_query(sql_market)
        df_v = execute_cached_query(sql_val)
        df_s = execute_cached_query(sql_sma)

        m = df_m.iloc[0] if not df_m.empty else {}
        v = df_v.iloc[0] if not df_v.empty else {}
        s = df_s.iloc[0] if not df_s.empty else {}

        return {
            "trading_days": int(m.get("trading_days") or 0),
            "ticker_count": int(m.get("ticker_count") or 0),
            "total_turnover_t": float(m.get("total_turnover_t") or 0.0),
            "total_volume_b": float(m.get("total_volume_b") or 0.0),
            "foreign_net_b": float(m.get("foreign_net_b") or 0.0),
            "foreign_share_pct": float(m.get("foreign_share_pct") or 0.0),
            "latest_date": str(m.get("latest_date") or ""),
            "median_pe": float(v.get("median_pe") or 0.0),
            "median_roe": float(v.get("median_roe") or 0.0),
            "value_count": int(v.get("value_count") or 0),
            "above_sma20": int(s.get("above_sma20") or 0),
            "total_sma_tickers": int(s.get("total_tickers") or 0),
        }

    def query(
        self,
        question: str,
        filters: Optional[Dict[str, Optional[str]]] = None,
        prefer_llm: bool = False,
        active_page: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Xử lý câu hỏi nghiệp vụ, trả về đầy đủ bảng, biểu đồ, nhận định và SQL.
        - prefer_llm=True (câu hỏi tự do người dùng gõ trong Chat): ưu tiên Gemini
          Grounded Text-to-SQL nếu GEMINI_API_KEY khả dụng để hiểu tổng quát mọi câu hỏi
          trên 7 bảng Star Schema; tự động fallback về Local SQL nếu chưa có key hoặc lỗi.
        - prefer_llm=False (nút Xem nhanh / Drilldown / Tab 3): dùng Local SQL < 30ms.
        """
        t0 = time.perf_counter()
        q = (question or "").strip()
        if not q:
            q = "Top 5 mã khối ngoại bán ròng mạnh nhất và tác động của Thông tư 68/2024?"

        clean_filters = sanitize_filters_against_catalog(filters)
        intent = route_query_intent(q, filters=clean_filters)
        engine_mode = "local_sql"
        sql_used = ""
        df = pd.DataFrame()
        llm_bullets = None

        if intent.intent_code == "POWER_BI_GUIDE":
            pbi_ans = answer_powerbi_question(q, filters=clean_filters, active_page=active_page)
            latency_ms = round((time.perf_counter() - t0) * 1000.0, 1)
            return {
                "status": "ok",
                "question": q,
                "intent_code": "POWER_BI_GUIDE",
                "intent_title": pbi_ans["title"],
                "engine_mode": "powerbi_knowledge",
                "db_backend": get_active_backend(),
                "latency_ms": latency_ms,
                "columns": pbi_ans["columns"],
                "records": pbi_ans["records"],
                "total_rows": len(pbi_ans["records"]),
                "summary_note": pbi_ans["summary_note"],
                "chart": pbi_ans["chart"],
                "sql_query": pbi_ans["dax_snippet"],
            }

        try:
            should_try_llm = (prefer_llm or intent.use_llm) and self.semantic_analyst.is_available()
            if should_try_llm:
                llm_res = self.semantic_analyst.generate_and_execute_sql(q, filters=clean_filters)
                if llm_res is not None:
                    sql_used, df = llm_res
                    engine_mode = f"gemini:{self.semantic_analyst.active_model_name}"
                    llm_bullets = self.semantic_analyst.summarize_dataframe(q, df)

            # Bảo vệ chống trả lời lạc đề: nếu là câu hỏi tự do ngoài 13 nhóm chuẩn mà Gemini chưa khả dụng/hết quota
            if not sql_used and intent.intent_code == "FREEFORM_AI":
                latency_ms = round((time.perf_counter() - t0) * 1000.0, 1)
                return {
                    "status": "ok",
                    "question": q,
                    "intent_code": "FREEFORM_AI",
                    "intent_title": "Cần chế độ Gemini SQL cho câu hỏi tự do",
                    "engine_mode": "offline_guard",
                    "db_backend": get_active_backend(),
                    "latency_ms": latency_ms,
                    "columns": [],
                    "records": [],
                    "total_rows": 0,
                    "summary_note": {
                        "title": "Chưa thể trả lời chính xác ở chế độ SQL cục bộ",
                        "policy_refs": [],
                        "bullets": [
                            {
                                "label": "Lý do",
                                "text": "Câu hỏi này nằm ngoài 13 nhóm truy vấn cục bộ cố định nên cần Gemini SQL (hiện chưa cấu hình GEMINI_API_KEY trong .env hoặc API tạm hết hạn mức). Hệ thống không tự đoán để tránh trả lời sai trọng tâm.",
                            },
                            {
                                "label": "Nhóm hỗ trợ 100% cục bộ",
                                "text": "Thanh khoản (Top N, theo quý/ngành), Khối ngoại (mua/bán ròng, theo tháng, độ trễ T+1/T+2), So sánh nhiều mã, Hồ sơ 1 mã, Nhóm ngành & Luân chuyển quý, Định giá P/E – ROE, Kỹ thuật SMA20, Ngày trong tuần, Vòng quay CP và Văn bản pháp lý.",
                            },
                        ],
                    },
                    "chart": {"type": "none", "title": "Chế độ bảo vệ chống trả lời sai trọng tâm", "subtitle": ""},
                    "sql_query": "",
                }

            # Mặc định hoặc Fallback cho 13 nhóm bài toán chuẩn thực chứng
            if not sql_used:
                raw_sql = build_sql_for_intent(intent)
                is_safe, err_msg, clean_sql = validate_and_sanitize_sql(raw_sql, max_limit=200)
                if not is_safe:
                    raise SQLSecurityError(err_msg)
                sql_used = clean_sql
                df = execute_query(sql_used, use_guardrails=False)

            # Khi chạy qua Gemini SQL, bảng kết quả có cột tùy biến -> dùng FREEFORM_AI cho cả summary fallback và Auto-Chart
            effective_intent = intent
            if engine_mode.startswith("gemini:"):
                from .intent_router import QueryIntent

                effective_intent = QueryIntent("FREEFORM_AI", q[:80], intent.entities, use_llm=True)

            summary_note = build_summary_note(effective_intent, df)
            if llm_bullets:
                summary_note["title"] = "Trả lời từ dữ liệu VN30"
                summary_note["bullets"] = llm_bullets

            chart_config = build_chart_config(effective_intent, df)
            # Ẩn các cột metadata nội bộ bắt đầu bằng '_' (VD: _med_pe, _med_roe) khỏi bảng hiển thị
            public_cols = [c for c in df.columns if not str(c).startswith("_")]
            public_df = df[public_cols] if public_cols else df
            latency_ms = round((time.perf_counter() - t0) * 1000.0, 1)

            return {
                "status": "ok",
                "question": q,
                "intent_code": intent.intent_code,
                "intent_title": intent.intent_title,
                "engine_mode": engine_mode,
                "db_backend": get_active_backend(),
                "latency_ms": latency_ms,
                "columns": public_df.columns.tolist(),
                "records": _df_to_records(public_df),
                "total_rows": len(public_df),
                "summary_note": summary_note,
                "chart": chart_config,
                "sql_query": sql_used,
            }
        except Exception as exc:
            logger.error("Lỗi xử lý câu hỏi '%s': %s", q, exc, exc_info=True)
            latency_ms = round((time.perf_counter() - t0) * 1000.0, 1)
            return {
                "status": "error",
                "question": q,
                "error_message": str(exc),
                "sql_query": sql_used,
                "latency_ms": latency_ms,
            }


_engine_singleton: Optional[EquityDecisionEngine] = None


def get_equity_engine() -> EquityDecisionEngine:
    global _engine_singleton
    if _engine_singleton is None:
        _engine_singleton = EquityDecisionEngine()
    return _engine_singleton
