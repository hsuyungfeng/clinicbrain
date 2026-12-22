"""Phase 77：研究模組的 LLM 呼叫與輸出清洗。

1. 預設 LLM 呼叫走本機 llama-server，並取得 GENERATION_LOCK 與跨專案 8080 鎖，
   不和夜間批次、病人端、TWshockV2 搶 GPU（延遲 import，測試時可注入假 LLM）。
2. LLM 回傳一律解析 JSON（不依賴伺服器端 JSON schema）。
3. 輸出清洗：轉台灣正體、遮蔽價格、檢查保證療效與政治立場用語。
"""

from __future__ import annotations

from contextlib import nullcontext
import json
import re
import sys
from typing import Any, Callable

LLMCall = Callable[[str], str]

# 沿用 AGENTS §2.5／prompt_template 的禁詞；延遲 import 失敗時用這份備援
_FALLBACK_FORBIDDEN = ("保證有效", "一定能消除", "保證消除", "保證", "百分之百有效", "保證根除", "徹底根除", "一定有效")
_FALLBACK_POLITICAL = ("不可分割的一部分", "一個中國", "中國台灣", "中國臺灣", "台灣地區", "臺灣地區")

_CODE_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE | re.MULTILINE)
_THINK_RE = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)


def default_llm_call(prompt: str) -> str:
    """以 GENERATION_LOCK + 跨行程 8080 鎖呼叫本機 LLM（RAG 類任務關閉重複懲罰）。"""
    from src.pageindex.llm_client import local_llm_call
    from src.pageindex.llm_lock import GENERATION_LOCK

    with _cross_process_lock():
        with GENERATION_LOCK:
            return local_llm_call(
                prompt,
                timeout=420,
                sampling={"dry_multiplier": 0.0, "repeat_penalty": 1.0},
            )


def _cross_process_lock(timeout_seconds: float = 300.0):
    try:
        from src.visual.firecrawl_grounding import _acquire_cross_process_llm_lock

        return _acquire_cross_process_llm_lock(timeout_seconds=timeout_seconds)
    except Exception:
        return nullcontext()


def extract_json(raw: str) -> dict[str, Any]:
    """從 LLM 回覆取出第一個 JSON 物件；失敗拋 ValueError。"""
    if not isinstance(raw, str) or not raw.strip():
        raise ValueError("LLM 回覆為空")
    text = _THINK_RE.sub("", raw)
    text = _CODE_FENCE_RE.sub("", text.strip()).strip()
    try:
        obj = json.loads(text)
        if isinstance(obj, dict):
            return obj
    except json.JSONDecodeError:
        pass
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end <= start:
        raise ValueError("LLM 回覆找不到 JSON 物件")
    obj = json.loads(text[start : end + 1])
    if not isinstance(obj, dict):
        raise ValueError("LLM 回覆的 JSON 不是物件")
    return obj


def to_traditional(text: str) -> str:
    if not text:
        return text
    try:
        from src.ingestion.convert_chinese import to_traditional as _tt

        return _tt(text)
    except Exception:  # opencc 未安裝時保持原文（報告會由人工審閱）
        return text


def mask_prices(text: str) -> str:
    if not text:
        return text
    from src.utils.price_mask import mask_prices as _mask

    return _mask(text)


def clean_text(text: str) -> str:
    """轉正體 + 遮蔽價格。"""
    return mask_prices(to_traditional((text or "").strip()))


def _phrase_lists() -> tuple[tuple[str, ...], tuple[str, ...]]:
    try:
        from src.pageindex.prompt_template import _FORBIDDEN_PHRASES, _POLITICAL_STANCE_PHRASES

        return tuple(_FORBIDDEN_PHRASES), tuple(_POLITICAL_STANCE_PHRASES)
    except Exception:
        return _FALLBACK_FORBIDDEN, _FALLBACK_POLITICAL


def compliance_flags(text: str) -> list[str]:
    """回傳合規旗標（不刪除內容，交給醫師判讀）。"""
    forbidden, political = _phrase_lists()
    flags: list[str] = []
    hits = [p for p in forbidden if p and p in (text or "")]
    if hits:
        flags.append(f"含保證療效用語：{'、'.join(hits)}")
    hits = [p for p in political if p and p in (text or "")]
    if hits:
        flags.append(f"含政治立場用語：{'、'.join(hits)}")
    return flags


def log(msg: str) -> None:
    print(msg, file=sys.stderr, flush=True)
