"""Phase 77：產生搜尋詞（改寫自 deep-research generateSerpQueries）。"""

from __future__ import annotations

from src.research.context import ResearchContext
from src.research.llm import extract_json, to_traditional
from src.research.models import Learning, ResearchQuery
from src.research.prompts import build_plan_prompt


def plan_queries(
    ctx: ResearchContext,
    *,
    topic: str,
    topic_en: str,
    research_question: str,
    known: list[Learning],
    breadth: int,
    depth_level: int,
) -> list[ResearchQuery]:
    prompt = build_plan_prompt(
        topic=topic,
        topic_en=topic_en,
        research_question=research_question,
        known_learnings=known,
        num_queries=breadth,
        lessons=ctx.lessons,
    )
    raw = ctx.call_llm(prompt)
    try:
        data = extract_json(raw)
    except Exception as e:
        ctx.errors.append(f"搜尋詞 JSON 解析失敗：{e}")
        return []
    out: list[ResearchQuery] = []
    seen: set[str] = set()
    for item in data.get("queries") or []:
        if not isinstance(item, dict):
            continue
        q_en = str(item.get("query_en") or "").strip()
        q_zh = to_traditional(str(item.get("query_zh") or "").strip())
        goal = to_traditional(str(item.get("goal") or "").strip())
        key = q_en.lower()
        if not (q_en or q_zh) or key in seen:
            continue
        seen.add(key)
        out.append(
            ResearchQuery(
                query_en=q_en,
                query_zh=q_zh,
                goal=goal,
                depth_level=depth_level,
                population=ctx.population,
                fallback_en=topic_en,
            )
        )
        if len(out) >= breadth:
            break
    ctx.logger(f"[research] 第 {depth_level} 層產生 {len(out)} 組搜尋詞：{[q.query_en for q in out]}")
    return out
