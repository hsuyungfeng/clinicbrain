"""Phase 77：遞迴研究主流程（改寫自 deep-research deepResearch）。

流程：產生 breadth 組搜尋詞 → 每組向各來源提供者取白名單來源 → 萃取 learnings 與後續問題 →
若 depth > 1，以「原研究目標 + 後續問題」為新方向、breadth 減半再往下一層。

與原版差異：
- 依序執行（單張 GPU），不平行；
- 同一網址只萃取一次；
- 任何預算用完就停止往下，已取得的結果照樣保留並在報告標註原因；
- 不寫入任何資料庫。
"""

from __future__ import annotations

from dataclasses import dataclass, field
import math

from src.research.context import ResearchContext
from src.research.extract import extract_learnings
from src.research.models import BudgetExhausted, Learning, ResearchQuery, SourceDoc
from src.research.planner import plan_queries


@dataclass
class ResearchResult:
    topic: str
    topic_en: str
    breadth: int
    depth: int
    queries: list[ResearchQuery] = field(default_factory=list)
    learnings: list[Learning] = field(default_factory=list)


def gather_sources(ctx: ResearchContext, rq: ResearchQuery) -> list[SourceDoc]:
    found: list[SourceDoc] = []
    for provider in ctx.providers:
        if ctx.exhausted():
            break
        try:
            docs = provider.search(rq, ctx.results_per_provider)
        except Exception as e:  # 單一來源失敗不影響其他來源
            ctx.errors.append(f"{provider.name} 搜尋失敗（{rq.query_en}）：{type(e).__name__}: {e}")
            continue
        dropped = int(getattr(provider, "last_dropped", 0) or 0)
        if dropped:
            ctx.note_drop("非目標族群", dropped)
        for d in docs:
            if not ctx.allowlist.is_allowed(d.url):
                ctx.note_drop("非白名單網址")
                continue
            if d.url in ctx.sources:
                ctx.note_drop("已處理過的網址")
                continue
            if len(ctx.sources) >= ctx.budget.max_sources:
                break
            d.content = (d.content or "")[: ctx.budget.page_chars]
            ctx.sources[d.url] = d
            found.append(d)
    return found


def _dedup(learnings: list[Learning]) -> list[Learning]:
    seen: set[tuple[str, str]] = set()
    out: list[Learning] = []
    for l in learnings:
        key = (l.claim_zh.strip(), l.source_url)
        if key in seen:
            continue
        seen.add(key)
        out.append(l)
    return out


def deep_research(
    ctx: ResearchContext,
    *,
    topic: str,
    topic_en: str,
    research_question: str,
    breadth: int,
    depth: int,
    known: list[Learning],
    all_queries: list[ResearchQuery],
    depth_level: int = 0,
) -> list[Learning]:
    """回傳本層（含其下層）新取得的 learnings。"""
    if depth <= 0 or breadth <= 0 or ctx.exhausted():
        return []
    try:
        queries = plan_queries(
            ctx,
            topic=topic,
            topic_en=topic_en,
            research_question=research_question,
            known=known,
            breadth=breadth,
            depth_level=depth_level,
        )
    except BudgetExhausted:
        ctx.exhausted()
        return []
    all_queries.extend(queries)

    new: list[Learning] = []
    for rq in queries:
        if ctx.exhausted():
            break
        sources = gather_sources(ctx, rq)
        if not sources:
            continue
        try:
            got, follow_ups = extract_learnings(
                ctx, topic=topic, rq=rq, sources=sources, num_follow_ups=math.ceil(breadth / 2)
            )
        except BudgetExhausted:
            ctx.exhausted()
            break
        new.extend(got)
        if depth - 1 > 0 and follow_ups and not ctx.exhausted():
            next_question = "先前研究目標：" + (rq.goal or rq.query_zh or rq.query_en) + "\n後續研究方向：\n" + "\n".join(
                f"- {q}" for q in follow_ups
            )
            new.extend(
                deep_research(
                    ctx,
                    topic=topic,
                    topic_en=topic_en,
                    research_question=next_question,
                    breadth=math.ceil(breadth / 2),
                    depth=depth - 1,
                    known=_dedup(known + new),
                    all_queries=all_queries,
                    depth_level=depth_level + 1,
                )
            )
    return _dedup(new)


def run_topic_research(
    ctx: ResearchContext,
    *,
    topic: str,
    topic_en: str = "",
    breadth: int = 3,
    depth: int = 2,
    known: list[Learning] | None = None,
) -> ResearchResult:
    result = ResearchResult(topic=topic, topic_en=topic_en, breadth=breadth, depth=depth)
    question = f"主題「{topic}」的病人衛教重點：成因、症狀、治療選項與效果、風險與副作用、術後或居家照護、何時需要就醫。"
    result.learnings = deep_research(
        ctx,
        topic=topic,
        topic_en=topic_en,
        research_question=question,
        breadth=breadth,
        depth=depth,
        known=list(known or []),
        all_queries=result.queries,
    )
    return result
