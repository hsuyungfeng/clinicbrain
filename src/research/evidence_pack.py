"""Phase 77：證據包（與現有 FAQ 比對 → JSON + 醫師判讀用 Markdown）。

證據包是研究草稿，不寫入資料庫；Markdown 每條 learning 附來源、日期、證據等級、原文摘錄、
與現有 FAQ 的比對結果，以及給醫師勾選的判讀欄。
"""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import re
from typing import Any

from src.research.context import ResearchContext
from src.research.llm import clean_text, extract_json
from src.research.models import CATEGORIES, EVIDENCE_LABEL_ZH, BudgetExhausted, Learning
from src.research.prompts import build_compare_prompt
from src.research.recurse import ResearchResult

STATUS_ZH = {"new": "現有 FAQ 沒寫到", "consistent": "與現有 FAQ 一致", "conflict": "可能與現有 FAQ 衝突", "": "未比對"}
WARNING_LINE = "⚠️ 研究草稿：由本機 LLM 依白名單來源整理，未經醫師審核，不得直接提供給病人。"


def compare_with_faqs(ctx: ResearchContext, topic: str, learnings: list[Learning], faqs: list[dict]) -> list[str]:
    """填入每條 learning 的 faq_status，回傳建議新問題。使用保留的最後一次 LLM 呼叫。"""
    if not learnings:
        return []
    numbered = [(f"L{i + 1}", l) for i, l in enumerate(learnings)]
    by_id = dict(numbered)
    faq_ids = {int(f["id"]) for f in faqs}
    try:
        raw = ctx.call_llm(build_compare_prompt(topic=topic, learnings=numbered, faqs=faqs), reserve=False)
        data = extract_json(raw)
    except BudgetExhausted:
        ctx.errors.append("比對現有 FAQ 時預算已用完，未比對")
        return []
    except Exception as e:
        ctx.errors.append(f"比對現有 FAQ 失敗：{e}")
        return []
    for item in data.get("items") or []:
        if not isinstance(item, dict):
            continue
        l = by_id.get(str(item.get("learning_id") or "").strip())
        if l is None:
            continue
        status = str(item.get("status") or "").strip().lower()
        if status not in ("new", "consistent", "conflict"):
            continue
        fid = item.get("faq_id")
        try:
            fid = int(str(fid).lstrip("Ff")) if fid not in (None, "", "null") else None
        except ValueError:
            fid = None
        if fid is not None and fid not in faq_ids:
            fid = None  # 不接受不存在的 FAQ 編號
        l.faq_status = status
        l.faq_id = fid
        l.faq_note = clean_text(str(item.get("note_zh") or ""))
    return [clean_text(str(q)) for q in (data.get("suggested_questions") or []) if str(q).strip()][:5]


def _deep_mask(obj: Any) -> Any:
    try:
        from src.utils.price_mask import deep_mask_prices

        return deep_mask_prices(obj)
    except Exception:
        return obj


def build_pack(
    ctx: ResearchContext,
    result: ResearchResult,
    *,
    faqs: list[dict],
    suggested_questions: list[str],
    params: dict[str, Any],
    model_id: str = "",
) -> dict[str, Any]:
    used_urls = {l.source_url for l in result.learnings}
    sources = [s.to_public_dict() for s in ctx.sources.values()]
    for s in sources:
        s["cited"] = s["url"] in used_urls
    pack = {
        "schema": "clinicbrain.research.evidence_pack/v1",
        "topic": result.topic,
        "topic_en": result.topic_en,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "model_id": model_id,
        "params": params,
        "run": {
            "llm_calls": ctx.llm_calls,
            "elapsed_seconds": round(ctx.elapsed(), 1),
            "sources_seen": len(ctx.sources),
            "sources_cited": len(used_urls),
            "stop_reason": ctx.stop_reason or "正常完成",
            "dropped": dict(ctx.dropped),
            "errors": list(ctx.errors),
        },
        # 不直接 dump __dict__：population 是物件，目標族群已記在 params["population"]
        "queries": [
            {"query_en": q.query_en, "query_zh": q.query_zh, "goal": q.goal, "depth_level": q.depth_level}
            for q in result.queries
        ],
        "learnings": [l.to_dict() for l in result.learnings],
        "sources": sources,
        "existing_faqs": [{"id": f["id"], "topic_key": f.get("topic_key"), "question": f["question"]} for f in faqs],
        "suggested_questions": suggested_questions,
        "db_writes": 0,
    }
    return _deep_mask(pack)


def _md_escape(text: str) -> str:
    return (text or "").replace("\n", " ").strip()


def render_markdown(pack: dict[str, Any]) -> str:
    src_by_url = {s["url"]: s for s in pack["sources"]}
    learnings = pack["learnings"]
    run = pack["run"]
    lines: list[str] = []
    lines.append(f"# 研究證據包：{pack['topic']}")
    lines.append("")
    lines.append(WARNING_LINE)
    lines.append("")
    lines.append(f"- 產生時間（UTC）：{pack['generated_at']}")
    if pack.get("topic_en"):
        lines.append(f"- 英文主題：{pack['topic_en']}")
    if pack.get("model_id"):
        lines.append(f"- 模型：{pack['model_id']}")
    p = pack["params"]
    lines.append(f"- 參數：廣度 {p.get('breadth')}、深度 {p.get('depth')}、來源 {', '.join(p.get('providers', []))}、近 {p.get('recent_years')} 年")
    lines.append(
        f"- 執行：LLM 呼叫 {run['llm_calls']} 次、耗時 {run['elapsed_seconds']} 秒、看過 {run['sources_seen']} 個來源、引用 {run['sources_cited']} 個；{run['stop_reason']}"
    )
    if run["dropped"]:
        lines.append("- 自動丟棄：" + "、".join(f"{k} {v} 條" for k, v in run["dropped"].items()))
    lines.append("")

    counts = {k: 0 for k in ("new", "consistent", "conflict", "")}
    for l in learnings:
        counts[l.get("faq_status", "")] = counts.get(l.get("faq_status", ""), 0) + 1
    lines.append("## 摘要")
    lines.append("")
    lines.append("| 項目 | 數量 |")
    lines.append("|---|---|")
    lines.append(f"| 研究發現 | {len(learnings)} |")
    for k in ("conflict", "new", "consistent", ""):
        if counts.get(k):
            lines.append(f"| {STATUS_ZH[k]} | {counts[k]} |")
    flagged = sum(1 for l in learnings if l.get("flags"))
    lines.append(f"| 有旗標需特別確認 | {flagged} |")
    lines.append("")

    conflicts = [l for l in learnings if l.get("faq_status") == "conflict"]
    if conflicts:
        lines.append("## 先看這幾條：可能與現有 FAQ 衝突")
        lines.append("")
        for l in conflicts:
            fid = f"FAQ #{l['faq_id']}" if l.get("faq_id") else "相關 FAQ"
            lines.append(f"- {_md_escape(l['claim_zh'])}（{fid}：{_md_escape(l.get('faq_note', ''))}）")
        lines.append("")

    lines.append("## 研究發現（依分類，權威來源在前）")
    lines.append("")
    n = 0
    for cat in CATEGORIES:
        items = [l for l in learnings if l.get("category") == cat]
        if not items:
            continue
        items.sort(key=lambda l: (src_by_url.get(l["source_url"], {}).get("tier", 9)))
        lines.append(f"### {cat}")
        lines.append("")
        for l in items:
            n += 1
            s = src_by_url.get(l["source_url"], {})
            label = EVIDENCE_LABEL_ZH.get(s.get("evidence_level", ""), s.get("evidence_level", ""))
            lines.append(f"**{n}. {_md_escape(l['claim_zh'])}**")
            lines.append("")
            lines.append(f"- 來源：[{_md_escape(s.get('title', l['source_url']))}]({l['source_url']})（{s.get('domain', '')}，{label}，發表 {s.get('published_at') or '未標示'}）")
            lines.append(f"- 原文摘錄：「{_md_escape(l['quote'])}」")
            status = STATUS_ZH.get(l.get("faq_status", ""), "未比對")
            fid = f"，FAQ #{l['faq_id']}" if l.get("faq_id") else ""
            note = f"：{_md_escape(l['faq_note'])}" if l.get("faq_note") else ""
            lines.append(f"- 與現有 FAQ：{status}{fid}{note}")
            for f in l.get("flags") or []:
                lines.append(f"- 旗標：{f}")
            lines.append("- 判讀：☐ 正確有用　☐ 正確但沒用　☐ 錯誤（說明：　　　　）")
            lines.append("")

    if pack.get("suggested_questions"):
        lines.append("## 建議新增的 FAQ 問題（LLM 建議，尚未撰寫答案）")
        lines.append("")
        for q in pack["suggested_questions"]:
            lines.append(f"- {_md_escape(q)}")
        lines.append("")

    if pack.get("existing_faqs"):
        lines.append("## 比對用的現有已核准 FAQ")
        lines.append("")
        for f in pack["existing_faqs"]:
            lines.append(f"- #{f['id']}（{f.get('topic_key') or '無主題'}）{_md_escape(f['question'])}")
        lines.append("")

    lines.append("## 搜尋詞")
    lines.append("")
    for q in pack["queries"]:
        lines.append(f"- 第 {q.get('depth_level', 0)} 層：{q.get('query_en')} ／ {q.get('query_zh')}")
    lines.append("")

    lines.append("## 來源清單")
    lines.append("")
    for s in sorted(pack["sources"], key=lambda s: (not s.get("cited"), s.get("tier", 9))):
        mark = "（已引用）" if s.get("cited") else ""
        lines.append(f"- [{_md_escape(s['title'])}]({s['url']}) — {s['domain']}，{s.get('evidence_label', '')}，發表 {s.get('published_at') or '未標示'}，擷取 {s.get('fetched_at', '')}{mark}")
        if s.get("attribution"):
            lines.append(f"  - {s['attribution']}")
    lines.append("")

    if pack["run"]["errors"]:
        lines.append("## 執行錯誤")
        lines.append("")
        for e in pack["run"]["errors"]:
            lines.append(f"- {_md_escape(e)}")
        lines.append("")
    return "\n".join(lines)


def _slug(topic: str) -> str:
    s = re.sub(r"[^\w\u4e00-\u9fff]+", "-", topic or "topic").strip("-")
    return s[:60] or "topic"


def write_pack(pack: dict[str, Any], out_dir: str | Path) -> tuple[Path, Path]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M")
    base = f"{_slug(pack['topic'])}-{stamp}"
    md_path = out / f"{base}.md"
    json_path = out / f"{base}.json"
    md_path.write_text(render_markdown(pack), encoding="utf-8")
    json_path.write_text(json.dumps(pack, ensure_ascii=False, indent=2), encoding="utf-8")
    return md_path, json_path
