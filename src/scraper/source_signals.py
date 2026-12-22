"""來源訊號標籤推導、Beta 平滑評分與 ε-探索切片模組。"""

from __future__ import annotations

import json
import random
import sqlite3
from datetime import date
from typing import Any
from urllib.parse import urlparse

PROCEDURE_LINK_KEYWORDS = (
    "療程", "手術", "治療", "衛教", "適應症", "項目", "服務", "原理",
    "service", "treatment", "procedure", "surgery", "faq",
)

DIRECTORY_KEYWORDS = (
    "clinic", "clinics", "directory", "list", "search", "category", "tag", "index",
)


def classify_page_type(url: str, title: str = "") -> str:
    """依 URL 路徑與標題分類頁面類型：procedure / directory / other。"""
    parsed = urlparse(url)
    haystack = f"{parsed.path} {title}".lower()
    if any(kw in haystack for kw in PROCEDURE_LINK_KEYWORDS):
        return "procedure"
    if any(kw in haystack for kw in DIRECTORY_KEYWORDS):
        return "directory"
    return "other"


def label_from_faq_row(row: dict[str, Any]) -> tuple[str, str, str]:
    """從 faq_cache 列推導 (domain, page_type, topic_slug)；無法解析者標為 unknown。"""
    raw_meta = row.get("metadata")
    meta: dict[str, Any] = {}
    if isinstance(raw_meta, dict):
        meta = raw_meta
    elif isinstance(raw_meta, str) and raw_meta.strip():
        try:
            parsed = json.loads(raw_meta)
            if isinstance(parsed, dict):
                meta = parsed
        except json.JSONDecodeError:
            meta = {}

    url = str(meta.get("source_url") or meta.get("url") or "").strip()
    topic_slug = str(row.get("topic_key") or "general").strip() or "general"
    if not url:
        return ("unknown", "unknown", topic_slug)

    parsed_url = urlparse(url)
    domain = (parsed_url.hostname or "").lower()
    if not domain:
        return ("unknown", "unknown", topic_slug)

    title = str(meta.get("title") or row.get("question") or "")
    page_type = classify_page_type(url, title)
    return (domain, page_type, topic_slug)


def beta_score(
    approved: int,
    rejected: int,
    prior: float | None = None,
    *,
    min_samples: int = 5,
) -> float:
    """Beta 平滑評分：(approved + 1) / (approved + rejected + 2)，樣本不足時回退先驗。"""
    total = approved + rejected
    if total < min_samples and prior is not None:
        return float(prior)
    return (approved + 1) / (total + 2)


def rank_queue(conn: sqlite3.Connection) -> int:
    """依 source_signals 更新 web_discovery_queue.priority，回傳更新筆數。"""
    try:
        signals = conn.execute(
            "SELECT domain, page_type, score FROM source_signals WHERE domain != 'unknown'"
        ).fetchall()
    except sqlite3.OperationalError:
        return 0

    domain_scores: dict[str, float] = {}
    page_type_scores: dict[str, list[float]] = {}
    for domain, page_type, score in signals:
        domain_scores[str(domain)] = max(domain_scores.get(str(domain), 0.0), float(score))
        page_type_scores.setdefault(str(page_type), []).append(float(score))

    page_type_prior = {
        pt: sum(vals) / len(vals) for pt, vals in page_type_scores.items() if vals
    }

    rows = conn.execute("SELECT url FROM web_discovery_queue").fetchall()
    updated = 0
    for (url,) in rows:
        domain = (urlparse(str(url)).hostname or "").lower()
        pt = classify_page_type(str(url))
        score = domain_scores.get(domain, page_type_prior.get(pt, 0.5))
        conn.execute(
            "UPDATE web_discovery_queue SET priority = ? WHERE url = ?",
            (score, url),
        )
        updated += 1
    return updated


def epsilon_slice(
    conn: sqlite3.Connection,
    daily_slice: int,
    *,
    epsilon: float = 0.2,
    seed_date: str | None = None,
) -> list[tuple[str, str]]:
    """(1-ε) 依 priority DESC 選取，ε 比例隨機抽取；隨機種子以日期固定。"""
    if daily_slice <= 0:
        return []

    explore_n = max(0, min(daily_slice, round(daily_slice * epsilon)))
    exploit_n = daily_slice - explore_n

    exploit_rows = conn.execute(
        """
        SELECT clinic_name, url
        FROM web_discovery_queue
        ORDER BY last_attempted_at ASC NULLS FIRST, priority DESC, discovered_at ASC
        LIMIT ?
        """,
        (exploit_n,),
    ).fetchall()
    selected = [(str(r[0] or ""), str(r[1])) for r in exploit_rows]
    selected_urls = {u for _, u in selected}

    if explore_n > 0:
        pool_rows = conn.execute(
            """
            SELECT clinic_name, url
            FROM web_discovery_queue
            WHERE last_attempted_at IS NULL
            ORDER BY discovered_at ASC
            LIMIT ?
            """,
            (daily_slice * 4,),
        ).fetchall()
        candidates = [
            (str(r[0] or ""), str(r[1]))
            for r in pool_rows
            if str(r[1]) not in selected_urls
        ]
        if len(candidates) < explore_n:
            fallback_rows = conn.execute(
                """
                SELECT clinic_name, url
                FROM web_discovery_queue
                ORDER BY last_attempted_at ASC NULLS FIRST, discovered_at ASC
                LIMIT ?
                """,
                (daily_slice * 4,),
            ).fetchall()
            seen_cand = {u for _, u in candidates} | selected_urls
            for r in fallback_rows:
                u = str(r[1])
                if u not in seen_cand:
                    candidates.append((str(r[0] or ""), u))
                    seen_cand.add(u)
        rng = random.Random(seed_date or date.today().isoformat())
        if len(candidates) <= explore_n:
            selected.extend(candidates)
        else:
            selected.extend(rng.sample(candidates, explore_n))

    return selected[:daily_slice]
