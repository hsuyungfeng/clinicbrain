from __future__ import annotations

import re
import unicodedata
from typing import Any

_PUNCT_RE = re.compile(r"[\s\W_]+", re.UNICODE)
_SUFFIX_RE = re.compile(r"(是什麼|為什麼|怎麼樣|怎麼|如何|哪些|多少|為何|嗎|呢|啊|吧)+$")

# 來源說明：依 Phase 65-02 牙醫衛教語料（齒列矯正/牙齒矯正、齒色/牙色、疑問句型）人工核實之同義詞表，
# 僅於相似度計算前正規化使用，不改寫入庫之 question 原文。
DENTAL_SYNONYM_MAP: tuple[tuple[str, str], ...] = (
    ("齒列矯正", "牙齒矯正"),
    ("齒色", "牙色"),
    ("是針對", "適合"),
    ("是如何", "怎麼"),
    ("為何", "是什麼"),
)


def normalize_question(text: str) -> str:
    """正規化問題：全形轉半形、異體字與牙醫同義詞統一、去標點空白與疑問詞尾綴。"""
    s = unicodedata.normalize("NFKC", text or "").strip().lower()
    s = s.replace("臺", "台")
    s = _PUNCT_RE.sub("", s)
    for src, dst in DENTAL_SYNONYM_MAP:
        s = s.replace(src, dst)
    s = _SUFFIX_RE.sub("", s)
    return s


def _char_trigrams(s: str) -> set[str]:
    if not s:
        return set()
    if len(s) < 3:
        return {s}
    return {s[i : i + 3] for i in range(len(s) - 2)}


def trigram_jaccard(q1: str, q2: str) -> float:
    """計算兩問題正規化後的字元 3-gram Jaccard 相似度。"""
    n1 = normalize_question(q1)
    n2 = normalize_question(q2)
    if not n1 or not n2:
        return 0.0
    if n1 == n2:
        return 1.0
    g1 = _char_trigrams(n1)
    g2 = _char_trigrams(n2)
    union = g1 | g2
    if not union:
        return 0.0
    return len(g1 & g2) / len(union)


def group_semantic_duplicates(
    items: list[dict[str, Any]],
    threshold: float = 0.8,
) -> tuple[list[dict[str, Any]], int]:
    """對同 topic_key 的問題做語意去重，保留答案較長者，回傳 (保留清單, 跳過數)。"""
    kept: list[dict[str, Any]] = []
    skipped = 0

    for item in items:
        q = str(item.get("question") or "")
        a = str(item.get("answer") or "")
        group_key = (item.get("clinic_id"), item.get("category"), item.get("topic_key"))

        matched_idx: int | None = None
        for idx, existing in enumerate(kept):
            existing_key = (existing.get("clinic_id"), existing.get("category"), existing.get("topic_key"))
            if existing_key != group_key:
                continue
            if trigram_jaccard(q, str(existing.get("question") or "")) >= threshold:
                matched_idx = idx
                break

        if matched_idx is None:
            kept.append(item)
        else:
            skipped += 1
            if len(a) > len(str(kept[matched_idx].get("answer") or "")):
                kept[matched_idx] = item

    return kept, skipped
