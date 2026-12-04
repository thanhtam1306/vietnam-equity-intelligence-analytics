"""
==============================================================================
MODULE: SEMANTIC ANALYST — GEMINI GROUNDED TEXT-TO-SQL WITH SELF-CORRECTION
File: decision_support/engine/semantic_analyst.py
==============================================================================
- Sử dụng `google-genai` (GEMINI_API_KEY, GEMINI_MODEL=gemini-2.5-flash) để
  dịch câu hỏi nghiệp vụ tự do thành truy vấn SQL chỉ đọc (Read-Only).
- Tích hợp 1 vòng Self-Correction: nếu SQL chạy bị lỗi cú pháp/cột, tự gửi
  lại thông báo lỗi kèm Schema cho Gemini sửa rồi thực thi lại.
- Tổng hợp 3 dòng nhận định ngắn gọn từ dữ liệu thực chứng (Zero Hallucination).
- Nếu chưa cấu hình GEMINI_API_KEY hoặc hết quota -> trả về None để hệ thống
  tự fallback mượt mà về bộ Query Builder nội bộ.
"""

import logging
import os
import re
import time
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd
from dotenv import load_dotenv

from ..core.catalog import SCHEMA_KNOWLEDGE_BASE
from ..core.db import execute_query
from ..core.sql_guardrails import validate_and_sanitize_sql

load_dotenv()

logger = logging.getLogger("VietnamEquityDSS.SemanticAnalyst")


def _clean_sql_output(raw_text: str) -> str:
    text = (raw_text or "").strip()
    text = re.sub(r"^```(?:sql)?\s*", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\s*```$", "", text)
    return text.strip()


class SemanticEquityAnalyst:
    """Bộ xử lý Text-to-SQL & Tóm tắt thực chứng dùng Gemini API (tùy chọn)."""

    def __init__(self) -> None:
        self.api_key = os.getenv("GEMINI_API_KEY", "").strip()
        self.model_name = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()
        fallback_env = os.getenv("GEMINI_FALLBACK_MODEL", "gemini-2.0-flash").strip()
        self.model_chain: List[str] = [self.model_name]
        if fallback_env and fallback_env not in self.model_chain:
            self.model_chain.append(fallback_env)
        self.active_model_name = self.model_name
        self.client = None
        self._llm_cache: Dict[Tuple[str, Tuple[Tuple[str, str], ...]], Tuple[float, str, pd.DataFrame]] = {}
        self._cache_ttl = 300.0  # 5 phút tránh tốn token khi hỏi lặp câu giống hệt
        self._max_cache_entries = 64

        if self.api_key and self.api_key != "your_gemini_api_key_here":
            try:
                from google import genai

                self.client = genai.Client(
                    api_key=self.api_key,
                    http_options={"timeout": 15000},
                )
                logger.info("Đã kết nối Gemini API (%s).", " -> ".join(self.model_chain))
            except Exception as exc:
                logger.warning("Không khởi tạo được Gemini Client (%s). Dùng Local Engine.", exc)
                self.client = None

    def is_available(self) -> bool:
        return self.client is not None

    def _call_model(self, prompt: str, temperature: float = 0.1, max_tokens: int = 1200) -> Optional[str]:
        if not self.is_available():
            return None
        for idx, m_name in enumerate(self.model_chain):
            try:
                res = self.client.models.generate_content(
                    model=m_name,
                    contents=prompt,
                    config={"temperature": temperature, "max_output_tokens": max_tokens},
                )
                self.active_model_name = m_name
                return getattr(res, "text", None)
            except Exception as exc:
                is_last = idx == len(self.model_chain) - 1
                if not is_last:
                    logger.warning("Model %s gặp lỗi (%s). Tự chuyển sang model dự phòng %s.", m_name, exc, self.model_chain[idx + 1])
                else:
                    logger.warning("Toàn bộ model Gemini đều không khả dụng (%s). Chuyển về SQL cục bộ.", exc)
        return None

    def generate_and_execute_sql(
        self,
        question: str,
        filters: Optional[Dict[str, Optional[str]]] = None,
    ) -> Optional[Tuple[str, pd.DataFrame]]:
        """
        Sinh SQL từ câu hỏi tự do, kiểm duyệt qua Guardrails và thực thi.
        Nếu lỗi cú pháp -> tự sửa 1 lần (Self-Correction).
        """
        if not self.is_available():
            return None

        flt_key = tuple(sorted((k, str(v)) for k, v in (filters or {}).items() if v))
        cache_key = (question.strip().lower(), flt_key)
        cached = self._llm_cache.get(cache_key)
        if cached is not None:
            ts, cached_sql, cached_df = cached
            if (time.monotonic() - ts) < self._cache_ttl:
                return cached_sql, cached_df.copy()

        filter_desc = ", ".join(f"{k}={v}" for k, v in (filters or {}).items() if v) or "Không giới hạn"
        base_prompt = f"""
Bạn là chuyên viên phân tích dữ liệu thị trường chứng khoán Việt Nam.
{SCHEMA_KNOWLEDGE_BASE}

Bộ lọc ngữ cảnh đang chọn: {filter_desc}
Câu hỏi: "{question}"

Viết DUY NHẤT 1 câu lệnh SQL SELECT (hoặc WITH ... SELECT) tương thích DuckDB và PostgreSQL để lấy đúng dữ liệu trả lời câu hỏi.
Chỉ trả về mã SQL thuần, không markdown fence, không giải thích.
"""
        sql_raw = self._call_model(base_prompt, temperature=0.05, max_tokens=1000)
        if not sql_raw:
            return None

        candidate_sql = _clean_sql_output(sql_raw)
        for attempt in range(2):
            is_safe, err_msg, clean_sql = validate_and_sanitize_sql(candidate_sql, max_limit=200)
            if not is_safe:
                if attempt == 0:
                    fix_prompt = f"{base_prompt}\nSQL trước bị từ chối bảo mật: {err_msg}\nHãy viết lại câu SELECT hợp lệ."
                    fixed = self._call_model(fix_prompt, temperature=0.05, max_tokens=1000)
                    if fixed:
                        candidate_sql = _clean_sql_output(fixed)
                        continue
                return None
            try:
                df = execute_query(clean_sql, use_guardrails=False)
                if len(self._llm_cache) >= self._max_cache_entries:
                    oldest = min(self._llm_cache.items(), key=lambda item: item[1][0])[0]
                    self._llm_cache.pop(oldest, None)
                self._llm_cache[cache_key] = (time.monotonic(), clean_sql, df.copy())
                return clean_sql, df
            except Exception as exc:
                if attempt == 0:
                    fix_prompt = (
                        f"{base_prompt}\nSQL trước gặp lỗi khi chạy:\n{clean_sql}\n"
                        f"Thông báo lỗi: {exc}\nHãy sửa lại cho đúng tên cột và cú pháp DuckDB."
                    )
                    fixed = self._call_model(fix_prompt, temperature=0.05, max_tokens=1000)
                    if fixed:
                        candidate_sql = _clean_sql_output(fixed)
                        continue
                logger.warning("Gemini SQL thất bại sau self-correction: %s", exc)
                return None
        return None

    def summarize_dataframe(self, question: str, df: pd.DataFrame) -> Optional[List[Dict[str, str]]]:
        """Trả lời trực diện câu hỏi từ bảng dữ liệu thực tế (Zero Hallucination, không câu khuôn mẫu)."""
        if not self.is_available() or df.empty:
            return None

        preview = df.head(15).to_string(index=False)
        prompt = f"""
Trả lời TRỰC DIỆN câu hỏi sau chỉ dựa trên bảng dữ liệu thực tế bên dưới:
Câu hỏi: "{question}"

Bảng dữ liệu thực tế từ kho dữ liệu VN30:
{preview}

Yêu cầu bắt buộc:
- Tuyệt đối KHÔNG bịa số ngoài bảng; mọi con số, mã cổ phiếu, tên ngành, thời gian phải khớp 100% bảng trên.
- Đi thẳng vào trọng tâm câu hỏi, KHÔNG viết các câu khuyên chung chung hay lý thuyết sách giáo khoa.
- Trả về đúng 2 đến 3 gạch đầu dòng ngắn gọn bằng tiếng Việt theo định dạng:
- Kết quả chính: (trả lời thẳng câu hỏi kèm số liệu cụ thể)
- Điểm nổi bật: (so sánh đối chiếu hoặc cực trị rút ra ngay từ bảng)
"""
        text = self._call_model(prompt, temperature=0.15, max_tokens=450)
        if not text:
            return None

        bullets: List[Dict[str, str]] = []
        for line in text.splitlines():
            line = line.strip().lstrip("-•* ").strip()
            if ":" in line:
                label, content = line.split(":", 1)
                bullets.append({"label": label.strip(), "text": content.strip()})
        return bullets[:3] if len(bullets) >= 1 else None
