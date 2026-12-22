"""Phase 78：證據包 → 白話 FAQ 草稿產生器（純轉換，嚴禁寫入資料庫）。

規則：
- 輸入 Phase 77 證據包 JSON（含 topic_key 與 learnings 清單）。
- 沿用 src/research/llm.py（default_llm_call / extract_json / clean_text）。
- 每題 2～4 句白話；必須引用至少一條 learning，來源網址由 learning 帶出（不由 LLM 產生）。
- 通過 validate_single_faq(check_dosage=True, require_doctor_warning=True) 才保留，
  其餘丟棄並記錄原因。
"""

from __future__ import annotations

import json
import re
from typing import Any

from src.ingestion.generate_faq import validate_single_faq
from src.research.llm import LLMCall, clean_text, default_llm_call, extract_json

_SENTENCE_SPLIT_RE = re.compile(r"[。！？!?]+")


def _count_sentences(text: str) -> int:
    parts = [p.strip() for p in _SENTENCE_SPLIT_RE.split(text or "") if p.strip()]
    return len(parts)


def build_draft_prompt(evidence_pack: dict[str, Any], *, max_faqs: int = 5) -> str:
    """組裝將證據包轉換為病患白話 FAQ 草稿的 prompt。"""
    topic = clean_text(str(evidence_pack.get("topic") or evidence_pack.get("topic_key") or ""))
    learnings = evidence_pack.get("learnings") or []
    lines = []
    for idx, item in enumerate(learnings, start=1):
        summary = clean_text(str(item.get("summary") or item.get("text") or item.get("title") or ""))
        if summary:
            lines.append(f"[{idx}] {summary}")
    learnings_block = "\n".join(lines)

    return (
        "你是台灣外科診所的衛教編輯。請根據以下醫學證據重點，"
        f"撰寫最多 {max_faqs} 題病患看得懂的常見問答（FAQ）。\n\n"
        f"主題：{topic}\n"
        "證據重點：\n"
        f"{learnings_block}\n\n"
        "撰寫規則：\n"
        "1. 一律使用台灣繁體中文，禁用簡體字與政治立場詞彙。\n"
        "2. 禁止出現任何金額數字、保證療效詞彙，以及具體處方藥劑量。\n"
        "3. 每題答案 2 至 4 句白話，最後必須含一句「就醫警訊」（何時應盡速就醫）。\n"
        "4. 每題必須在 learning_indices 填寫引用的證據重點編號（從 1 開始的整數陣列，不可空）。\n"
        "5. 不要自己編造網址。只輸出一個 JSON 物件："
        '{"faqs": [{"question": "...", "answer": "...", "learning_indices": [1]}]}'
    )


def _normalize_sources(
    indices: Any,
    learnings: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[int]]:
    """依 learning_indices 從原始 learnings 帶出來源（忽略 LLM 提供的任何網址）。"""
    if not isinstance(indices, list) or not indices:
        return [], []
    valid_indices: list[int] = []
    sources: list[dict[str, Any]] = []
    seen_urls: set[str] = set()
    for raw_idx in indices:
        if isinstance(raw_idx, bool) or not isinstance(raw_idx, int):
            continue
        if raw_idx < 1 or raw_idx > len(learnings):
            continue
        learning = learnings[raw_idx - 1]
        url = str(learning.get("source_url") or learning.get("url") or "").strip()
        if not url.startswith("https://"):
            continue
        valid_indices.append(raw_idx)
        if url in seen_urls:
            continue
        seen_urls.add(url)
        sources.append(
            {
                "url": url,
                "title": clean_text(str(learning.get("title") or learning.get("source_title") or "")),
                "published_date": str(learning.get("published_date") or learning.get("date") or "").strip(),
                "evidence_level": str(learning.get("evidence_level") or learning.get("grade") or "").strip(),
            }
        )
    return sources, valid_indices


def draft_faqs_from_evidence_pack(
    evidence_pack: dict[str, Any],
    *,
    llm_call: LLMCall | None = None,
    max_faqs: int = 5,
) -> dict[str, Any]:
    """從單一證據包產生白話 FAQ 草稿與丟棄原因清單（不寫入 DB）。"""
    topic_key = str(evidence_pack.get("topic_key") or "").strip()
    learnings: list[dict[str, Any]] = list(evidence_pack.get("learnings") or [])
    if not learnings:
        return {
            "topic_key": topic_key,
            "faqs": [],
            "discarded": [{"item": None, "reason": "證據包無 learnings"}],
        }

    caller = llm_call or default_llm_call
    prompt = build_draft_prompt(evidence_pack, max_faqs=max_faqs)
    raw = caller(prompt)
    payload = extract_json(raw)
    raw_items = payload.get("faqs")
    if not isinstance(raw_items, list):
        raise ValueError("LLM 回覆缺少 faqs 陣列")

    accepted: list[dict[str, Any]] = []
    discarded: list[dict[str, Any]] = []

    for idx, item in enumerate(raw_items):
        if not isinstance(item, dict):
            discarded.append({"index": idx, "item": item, "reason": "項目非 dict 格式"})
            continue

        question = clean_text(str(item.get("question") or ""))
        answer = clean_text(str(item.get("answer") or ""))

        sources, used_indices = _normalize_sources(item.get("learning_indices"), learnings)
        if not sources:
            discarded.append(
                {
                    "index": idx,
                    "question": question,
                    "reason": "未引用有效 learning 或缺少 https 來源網址",
                }
            )
            continue

        sentence_count = _count_sentences(answer)
        if sentence_count < 2 or sentence_count > 4:
            discarded.append(
                {
                    "index": idx,
                    "question": question,
                    "reason": f"答案句數須為 2～4 句（實際 {sentence_count} 句）",
                }
            )
            continue

        ok, reason = validate_single_faq(
            {"question": question, "answer": answer},
            check_dosage=True,
            require_doctor_warning=True,
        )
        if not ok:
            discarded.append(
                {
                    "index": idx,
                    "question": question,
                    "reason": reason or "合規驗證未通過",
                }
            )
            continue

        accepted.append(
            {
                "clinic_id": None,
                "topic_key": topic_key or None,
                "category": "general",
                "question": question,
                "answer": answer,
                "learning_indices": used_indices,
                "metadata": {
                    "source_kind": "research",
                    "sources": sources,
                    "flags": list(item.get("flags") or []),
                },
            }
        )

    return {
        "topic_key": topic_key,
        "faqs": accepted,
        "discarded": discarded,
    }


def render_draft_markdown(result: dict[str, Any]) -> str:
    """將草稿結果轉為人工審閱用 Markdown。"""
    topic_key = result.get("topic_key") or "(未指定)"
    faqs = result.get("faqs") or []
    discarded = result.get("discarded") or []

    lines = [
        f"# Research FAQ 草稿：{topic_key}",
        "",
        f"- 通過：{len(faqs)} 題",
        f"- 丟棄：{len(discarded)} 題",
        "",
    ]

    if faqs:
        lines.append("## 通過草稿")
        lines.append("")
        for i, faq in enumerate(faqs, start=1):
            lines.append(f"### Q{i}. {faq['question']}")
            lines.append("")
            lines.append(faq["answer"])
            lines.append("")
            for src in (faq.get("metadata") or {}).get("sources") or []:
                meta = " / ".join(
                    p for p in (src.get("published_date"), src.get("evidence_level")) if p
                )
                suffix = f"（{meta}）" if meta else ""
                lines.append(f"- 來源：[{src.get('title') or src['url']}]({src['url']}){suffix}")
            lines.append("")

    if discarded:
        lines.append("## 丟棄項目與原因")
        lines.append("")
        for d in discarded:
            q = d.get("question") or f"index={d.get('index')}"
            lines.append(f"- `{q}`：{d.get('reason')}")
        lines.append("")

    return "\n".join(lines).strip() + "\n"


def save_draft_outputs(result: dict[str, Any], json_path: str, md_path: str | None = None) -> None:
    """將草稿結果存成 JSON（及可選 Markdown）。"""
    from pathlib import Path

    jp = Path(json_path)
    jp.parent.mkdir(parents=True, exist_ok=True)
    jp.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    if md_path:
        mp = Path(md_path)
        mp.parent.mkdir(parents=True, exist_ok=True)
        mp.write_text(render_draft_markdown(result), encoding="utf-8")
