"""
Tầng động cơ phân tích (Engine): Định tuyến câu hỏi, sinh SQL thực chứng,
Gemini Text-to-SQL, mô phỏng tỷ trọng danh mục và định dạng biểu đồ.
"""

from .intent_router import QueryEntities, QueryIntent, route_query_intent
from .query_builder import build_scoped_kpi_sql, build_sql_for_intent
from .semantic_analyst import SemanticEquityAnalyst
from .portfolio_simulator import simulate_portfolio
from .storytelling_formatter import build_chart_config, build_summary_note
from .equity_engine import EquityDecisionEngine, get_equity_engine

__all__ = [
    "QueryEntities",
    "QueryIntent",
    "route_query_intent",
    "build_scoped_kpi_sql",
    "build_sql_for_intent",
    "SemanticEquityAnalyst",
    "simulate_portfolio",
    "build_chart_config",
    "build_summary_note",
    "EquityDecisionEngine",
    "get_equity_engine",
]
