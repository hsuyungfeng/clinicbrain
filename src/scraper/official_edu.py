from __future__ import annotations

import re
import sqlite3
from datetime import datetime, timezone
from typing import Any, Callable, Optional
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import httpx

from src.scraper.distill_pipeline import distill_site_content

DAILY_SEARCH_LIMIT = 20


def is_allowed_gov_url(url: str) -> bool:
    """強制檢查網址為 http/https 且 host 為 *.gov.tw。"""
    if not url or not isinstance(url, str):
        return False
    parsed = urlparse(url.strip())
    if parsed.scheme not in ("http", "https"):
        return False
    host = (parsed.hostname or "").strip().lower()
    if not host:
        return False
    return host == "gov.tw" or host.endswith(".gov.tw")


def is_robots_allowed(
    url: str,
    *,
    user_agent: str = "ClinicBrainBot",
    fetcher: Optional[Callable[[str], str]] = None,
) -> bool:
    """抓取該站台 robots.txt 並檢查是否允許存取指定網址。"""
    parsed = urlparse(url)
    robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
    try:
        if fetcher is not None:
            content = fetcher(robots_url)
        else:
            resp = httpx.get(robots_url, timeout=10.0, follow_redirects=True)
            if resp.status_code >= 400:
                return True
            content = resp.text
    except Exception:
        return True

    rp = RobotFileParser()
    rp.parse(content.splitlines())
    return rp.can_fetch(user_agent, url)


def _ensure_usage_table(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS search_api_usage (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            query TEXT NOT NULL,
            called_at TEXT NOT NULL
        )
        """
    )


def calls_today(conn: sqlite3.Connection) -> int:
    _ensure_usage_table(conn)
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    row = conn.execute(
        "SELECT COUNT(*) FROM search_api_usage WHERE called_at LIKE ?",
        (f"{today}%",),
    ).fetchone()
    return int(row[0]) if row else 0


def record_search_usage(conn: sqlite3.Connection, query: str) -> int:
    """記錄一次搜尋額度使用；達每日上限時拋出 RuntimeError。"""
    used = calls_today(conn)
    if used >= DAILY_SEARCH_LIMIT:
        raise RuntimeError(f"已達每日搜尋上限 {DAILY_SEARCH_LIMIT}")
    now_iso = datetime.now(timezone.utc).isoformat()
    conn.execute(
        "INSERT INTO search_api_usage (query, called_at) VALUES (?, ?)",
        (query, now_iso),
    )
    conn.commit()
    return used + 1


def search_gov_urls(
    conn: sqlite3.Connection,
    query: str,
    *,
    search_fn: Callable[[str], list[str]],
) -> list[str]:
    """記錄搜尋額度後，僅回傳符合 *.gov.tw 規則的網址。"""
    record_search_usage(conn, query)
    raw_urls = search_fn(query)
    return [u for u in raw_urls if is_allowed_gov_url(u)]


def deepseek_search(query: str, *, api_key: str, count: int = 10) -> list[str]:
    """呼叫已核准之 DeepSeek 搜尋 API 取得候選網址清單。"""
    if not api_key or not api_key.strip():
        raise ValueError("DEEPSEEK_API_KEY 不可為空")
    resp = httpx.post(
        "https://api.deepseek.com/v1/tools/search",
        headers={
            "Authorization": f"Bearer {api_key.strip()}",
            "Content-Type": "application/json",
        },
        json={"query": query, "count": count, "need_content": False},
        timeout=30.0,
    )
    resp.raise_for_status()
    data = resp.json()
    items = data.get("results") or data.get("data") or []
    urls: list[str] = []
    for it in items:
        if isinstance(it, dict) and it.get("url"):
            urls.append(str(it["url"]))
    return urls


def _extract_plain_text(html: str) -> str:
    text = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", html, flags=re.S | re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def run_official_edu_pilot(
    conn: sqlite3.Connection,
    disease_name: str,
    url: str,
    *,
    page_fetcher: Optional[Callable[[str], str]] = None,
    robots_fetcher: Optional[Callable[[str], str]] = None,
    llm_call: Optional[Callable[[str], str]] = None,
) -> dict[str, Any]:
    """對單一 *.gov.tw 官方衛教頁面執行抓取與 pending 提煉。"""
    if not is_allowed_gov_url(url):
        raise ValueError(f"不允許的網域（僅限 *.gov.tw）: {url}")

    if not is_robots_allowed(url, fetcher=robots_fetcher):
        return {"status": "robots_blocked", "url": url, "disease": disease_name}

    if page_fetcher is not None:
        raw_html = page_fetcher(url)
    else:
        resp = httpx.get(url, timeout=20.0, follow_redirects=True)
        resp.raise_for_status()
        raw_html = resp.text

    plain_text = _extract_plain_text(raw_html)
    res = distill_site_content(
        plain_text,
        clinic_id=None,
        clinic_name="衛福部官方衛教",
        conn=conn,
        llm_call=llm_call,
        max_trees=0,
        source_url=url,
        category="general",
        source_kind="official_web",
    )
    return {
        "status": "ok",
        "disease": disease_name,
        "url": url,
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "faq_candidates": res.faq_candidates,
        "faq_accepted": res.faq_accepted,
        "faq_written": res.faq_written,
        "errors": res.errors,
    }
