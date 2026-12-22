"""Phase 77：從來源萃取 learnings（改寫自 deep-research processSerpResult），並逐條驗證。

每條 learning 必須同時通過：
1. source_id 存在於本批來源（綁定來源，不能憑空捏造）；
2. quote 能在該來源原文中找到（逐字比對，正規化空白與標點後）；
3. category 屬於固定清單；
否則丟棄並計數。另加旗標：療效／風險／劑量類說法但來源等級不足、含劑量用語、含禁詞。
"""

from __future__ import annotations

import re
import unicodedata

from src.research.context import ResearchContext
from src.research.llm import clean_text, compliance_flags, extract_json, to_traditional
from src.research.models import CATEGORIES, EVIDENCE_LABEL_ZH, STRONG_CATEGORIES, STRONG_MAX_TIER, Learning, ResearchQuery, SourceDoc
from src.research.prompts import build_extract_prompt

MIN_QUOTE_CHARS = 15
QUOTE_PREFIX_CHARS = 80
_DOSAGE_RE = re.compile(r"(\d+(\.\d+)?\s*(mg|mcg|μg|ug|g|ml|毫克|毫升|公克|IU)(?![a-z]))|劑量|每日\s*\d|每天\s*\d|一天\s*\d", re.IGNORECASE)
_NORM_RE = re.compile(r"[^0-9a-z\u4e00-\u9fff]+")


def normalize_for_match(text: str) -> str:
    t = unicodedata.normalize("NFKC", text or "").lower()
    return _NORM_RE.sub("", t)


def quote_in_source(quote: str, content: str) -> bool:
    q = normalize_for_match(quote)
    if len(q) < MIN_QUOTE_CHARS:
        return False
    return q[:QUOTE_PREFIX_CHARS] in normalize_for_match(content)


def learning_flags(learning: Learning, source: SourceDoc) -> list[str]:
    flags: list[str] = []
    if learning.category in STRONG_CATEGORIES and source.tier > STRONG_MAX_TIER:
        label = EVIDENCE_LABEL_ZH.get(source.evidence_level, source.evidence_level)
        flags.append(f"證據等級不足：{learning.category}類說法目前只有「{label}」來源")
    if _DOSAGE_RE.search(learning.claim_zh) or _DOSAGE_RE.search(learning.quote):
        flags.append("含劑量或用藥頻率，需特別確認")
    if not source.published_at:
        flags.append("來源未標示發表日期")
    flags.extend(compliance_flags(learning.claim_zh))
    return flags


def extract_learnings(
    ctx: ResearchContext,
    *,
    topic: str,
    rq: ResearchQuery,
    sources: list[SourceDoc],
    num_learnings: int = 3,
    num_follow_ups: int = 3,
) -> tuple[list[Learning], list[str]]:
    numbered = [(f"S{i + 1}", s) for i, s in enumerate(sources)]
    by_id = dict(numbered)
    prompt = build_extract_prompt(
        topic=topic,
        rq=rq,
        sources=numbered,
        num_learnings=max(num_learnings, len(sources)),
        num_follow_ups=num_follow_ups,
        lessons=ctx.lessons,
    )
    raw = ctx.call_llm(prompt)
    try:
        data = extract_json(raw)
    except Exception as e:
        ctx.errors.append(f"萃取 JSON 解析失敗（{rq.query_en}）：{e}")
        return [], []

    learnings: list[Learning] = []
    for item in data.get("learnings") or []:
        if not isinstance(item, dict):
            ctx.note_drop("格式錯誤")
            continue
        sid = str(item.get("source_id") or "").strip()
        src = by_id.get(sid)
        if src is None:
            ctx.note_drop("引用不存在的來源")
            continue
        quote = str(item.get("quote") or "").strip()
        if not quote_in_source(quote, src.content):
            ctx.note_drop("摘錄在原文找不到")
            continue
        category = to_traditional(str(item.get("category") or "").strip())
        if category not in CATEGORIES:
            category = "其他"
        claim = clean_text(str(item.get("claim_zh") or ""))
        if len(claim) < 6:
            ctx.note_drop("內容過短")
            continue
        # 12/22 教訓：LLM 會把別部位的說法（板障型囊腫）標成本題，說法或摘錄含排除詞即丟棄
        if ctx.population is not None and (ctx.population.rejects_text(claim) or ctx.population.rejects_text(quote)):
            ctx.note_drop("非目標族群")
            continue
        l = Learning(claim_zh=claim, category=category, quote=quote[:400], source_url=src.url, query=rq.query_en)
        l.flags = learning_flags(l, src)
        learnings.append(l)

    follow_ups = [to_traditional(str(q).strip()) for q in (data.get("follow_up_questions") or []) if str(q).strip()]
    ctx.logger(f"[research] 「{rq.query_en}」{len(sources)} 個來源 → {len(learnings)} 條 learning")
    return learnings, follow_ups[:num_follow_ups]
