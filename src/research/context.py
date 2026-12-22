"""Phase 77：單一題目研究的執行環境（LLM、來源提供者、白名單、預算、已用來源）。"""

from __future__ import annotations

from dataclasses import dataclass, field
import time
from typing import Callable, Optional

from src.research.allowlist import ResearchAllowlist
from src.research.llm import LLMCall, log
from src.research.models import BudgetExhausted, ResearchBudget, SourceDoc
from src.research.population import PopulationFilter
from src.research.providers import SourceProvider


@dataclass
class ResearchContext:
    llm_call: LLMCall
    providers: list[SourceProvider]
    allowlist: ResearchAllowlist
    budget: ResearchBudget = field(default_factory=ResearchBudget)
    clock: Callable[[], float] = time.monotonic
    logger: Callable[[str], None] = log
    lessons: str = ""
    results_per_provider: int = 3
    population: Optional[PopulationFilter] = None  # 本題的目標族群（None 表示不過濾）

    started_at: float = 0.0
    llm_calls: int = 0
    sources: dict[str, SourceDoc] = field(default_factory=dict)  # url → 來源
    stop_reason: str = ""
    errors: list[str] = field(default_factory=list)
    dropped: dict[str, int] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.started_at:
            self.started_at = self.clock()

    # ---- 預算
    def elapsed(self) -> float:
        return self.clock() - self.started_at

    def exhausted(self, *, reserve: bool = True) -> bool:
        if self.stop_reason:
            return True
        limit = self.budget.max_llm_calls - (self.budget.reserve_llm_calls if reserve else 0)
        if self.llm_calls >= limit:
            self.stop_reason = "已達 LLM 呼叫上限"
        elif self.elapsed() >= self.budget.time_budget_seconds:
            self.stop_reason = "已達時間上限"
        elif len(self.sources) >= self.budget.max_sources:
            self.stop_reason = "已達來源數上限"
        return bool(self.stop_reason)

    def call_llm(self, prompt: str, *, reserve: bool = True) -> str:
        limit = self.budget.max_llm_calls - (self.budget.reserve_llm_calls if reserve else 0)
        if self.llm_calls >= limit:
            raise BudgetExhausted("LLM 呼叫次數已用完")
        if self.elapsed() >= self.budget.time_budget_seconds and reserve:
            raise BudgetExhausted("時間預算已用完")
        self.llm_calls += 1
        return self.llm_call(prompt)

    def note_drop(self, reason: str, n: int = 1) -> None:
        self.dropped[reason] = self.dropped.get(reason, 0) + n

    def source_by_url(self, url: str) -> Optional[SourceDoc]:
        return self.sources.get(url)
