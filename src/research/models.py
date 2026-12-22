"""Phase 77：研究模組資料結構（來源、learning、搜尋詞、預算）。

設計原則：
1. 每條 learning 都必須綁定一個來源（source_id → SourceDoc），並附原文摘錄，方便醫師回查。
2. 證據等級由來源中繼資料決定（PubMed 文獻類型、白名單網域等級），不交給 LLM 判斷。
3. 純資料結構，不連線、不寫資料庫。
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Optional

from src.research.population import PopulationFilter

# 證據等級：數字越小越權威
EVIDENCE_TIER: dict[str, int] = {
    "guideline": 1,
    "systematic_review": 2,
    "official_education": 2,
    "rct": 3,
    "hospital_education": 3,
    "review": 4,
    "other": 5,
}

EVIDENCE_LABEL_ZH: dict[str, str] = {
    "guideline": "臨床指引",
    "systematic_review": "系統性回顧／統合分析",
    "official_education": "官方衛教",
    "rct": "隨機對照試驗",
    "hospital_education": "醫學中心衛教",
    "review": "文獻回顧",
    "other": "其他",
}

# learning 分類；STRONG_CATEGORIES 的說法需要權威來源（等級 ≤ 2）
CATEGORIES: tuple[str, ...] = (
    "定義與成因",
    "症狀與診斷",
    "治療選項",
    "療效",
    "風險與副作用",
    "術後照護",
    "用藥與劑量",
    "就醫時機",
    "其他",
)
STRONG_CATEGORIES: frozenset[str] = frozenset({"療效", "風險與副作用", "用藥與劑量"})
STRONG_MAX_TIER = 2


def evidence_tier(level: str) -> int:
    return EVIDENCE_TIER.get(level, EVIDENCE_TIER["other"])


@dataclass
class SourceDoc:
    """一個已通過白名單的來源。content 只用於萃取，不寫入報告全文。"""

    url: str
    title: str
    domain: str
    provider: str
    evidence_level: str
    published_at: str = ""
    fetched_at: str = ""
    content: str = ""
    attribution: str = ""
    language: str = ""

    @property
    def tier(self) -> int:
        return evidence_tier(self.evidence_level)

    def to_public_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d.pop("content", None)
        d["evidence_label"] = EVIDENCE_LABEL_ZH.get(self.evidence_level, self.evidence_level)
        d["tier"] = self.tier
        return d


@dataclass
class ResearchQuery:
    query_en: str
    query_zh: str
    goal: str
    depth_level: int = 0
    population: Optional[PopulationFilter] = None  # 目標族群（None 表示不過濾）
    fallback_en: str = ""  # 查無結果時改用的英文主題詞（通常是 topic_en）


@dataclass
class Learning:
    claim_zh: str
    category: str
    quote: str
    source_url: str
    query: str = ""
    flags: list[str] = field(default_factory=list)
    faq_status: str = ""  # new | consistent | conflict | ""（未比對）
    faq_id: Optional[int] = None
    faq_note: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ResearchBudget:
    """單一題目的資源上限。任何一項用完就停止往下遞迴，並在報告標註。"""

    time_budget_seconds: float = 2700.0
    max_llm_calls: int = 24
    max_sources: int = 30
    page_chars: int = 12000
    reserve_llm_calls: int = 1  # 保留給最後「與現有 FAQ 比對」


class BudgetExhausted(Exception):
    """預算用盡（時間、LLM 呼叫次數或來源數）。"""
