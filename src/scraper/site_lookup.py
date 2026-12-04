"""以搜尋服務找出診所官網網址（僅用於取得網址，不採用搜尋結果內容）。"""

from __future__ import annotations

import datetime as dt
import os
import sqlite3
from urllib.parse import unquote, urlparse

import httpx

SEARCH_ENDPOINT = "https://api.deepseek.com/v1/tools/search"
DAILY_LIMIT = 20
BANNED_PATH_MARKERS = (
    "privacy", "news", "booking", "team", "contact", "about", "blog", "article",
    "預約", "隱私", "最新消息", "團隊", "聯絡", "關於", "文章", "活動",
)
EXCLUDED_HOST_MARKERS = (
    ".gov.tw", ".gov", 
    "mydent", "novmedical", "clinic-tw", "best-doctor", "twincn", "good-dental", "rwn.com",
    "idaeo", "drcooper", "wroom", "ppi.tw", "sunflower", "rawwhite", "104.com", "1111.com",
    "facebook", "fb.com", "instagram", "line.me", "lin.ee", "google", "goo.gl", "youtube",
    "twitter", "x.com", "pixnet", "blogspot", "medi-rank", "clinics.com", "olc.tw",
    "commonhealth", "health.udn", "edh.tw", "heho", "kingnet", "kanzhen", "tmip", "mainpi",
    "5914", "udnhealth", "pinmed", "codepulse", "xuite", "yahoo", "wikipedia",
    "twincn", "ppi.tw", "clinicmeow", "clinic-tw", "finddoctor", "twypage", "taiwanmedi",
    "idataiwan", "easyfindinfo", "zhupiter", "taiwan-dental", "clinictw", "kingnet",
    "1111.com", "gov.tw", "gov.taipei", "tda.org",
)

SCHEMA = """
CREATE TABLE IF NOT EXISTS clinic_site_lookup (
    clinic_name TEXT PRIMARY KEY,
    candidate_url TEXT,
    looked_up_at TEXT NOT NULL,
    status TEXT NOT NULL
)
"""


class LookupBudgetExceeded(RuntimeError):
    pass


def is_candidate_official_host(url: str) -> bool:
    host = (urlparse(url).netloc or "").lower()
    if not host:
        return False
    return not any(marker in host for marker in EXCLUDED_HOST_MARKERS)


def is_homepage_like(url: str) -> bool:
    parsed = urlparse(url)
    if parsed.query:
        return False
    segments = [unquote(seg) for seg in parsed.path.split("/") if seg]
    if len(segments) > 1:
        return False
    if segments:
        seg = segments[0].lower()
        if seg.endswith(".pdf") or any(marker in seg for marker in BANNED_PATH_MARKERS):
            return False
    return True


def clinic_core_name(clinic_name: str) -> str:
    core = clinic_name.strip()
    for suffix in ("牙醫診所", "牙醫", "診所"):
        if core.endswith(suffix) and len(core) > len(suffix):
            core = core[: -len(suffix)]
            break
    return core


def _matches_clinic(result: dict, core: str) -> bool:
    haystack = f"{result.get('title', '')} {result.get('snippet', '')}"
    return bool(core) and core in haystack


def pick_candidate(results: list[dict], clinic_name: str) -> str | None:
    core = clinic_core_name(clinic_name)
    for r in results:
        url = r.get("url", "")
        if is_candidate_official_host(url) and is_homepage_like(url) and _matches_clinic(r, core):
            return url
    return None


def invalidate_shared_hosts(conn: sqlite3.Connection) -> int:
    rows = conn.execute(
        "SELECT clinic_name, candidate_url FROM clinic_site_lookup WHERE candidate_url IS NOT NULL"
    ).fetchall()
    by_host: dict[str, list[str]] = {}
    for name, url in rows:
        by_host.setdefault(urlparse(url).netloc.lower(), []).append(name)
    shared = [name for names in by_host.values() if len(names) > 1 for name in names]
    for name in shared:
        conn.execute(
            "UPDATE clinic_site_lookup SET candidate_url = NULL, status = 'shared_host' WHERE clinic_name = ?",
            (name,),
        )
    conn.commit()
    return len(shared)


def _calls_today(conn: sqlite3.Connection) -> int:
    today = dt.datetime.now(dt.timezone.utc).date().isoformat()
    return conn.execute(
        "SELECT COUNT(*) FROM clinic_site_lookup WHERE substr(looked_up_at, 1, 10) = ?",
        (today,),
    ).fetchone()[0]


def lookup_clinic_site(
    conn: sqlite3.Connection,
    clinic_name: str,
    api_key: str | None = None,
    client: httpx.Client | None = None,
) -> str | None:
    conn.execute(SCHEMA)
    cached = conn.execute(
        "SELECT candidate_url FROM clinic_site_lookup WHERE clinic_name = ?", (clinic_name,)
    ).fetchone()
    if cached is not None:
        return cached[0]
    if _calls_today(conn) >= DAILY_LIMIT:
        raise LookupBudgetExceeded(f"已達每日查詢上限 {DAILY_LIMIT}")

    key = api_key if api_key is not None else os.getenv("DEEPSEEK_API_KEY", "").strip()
    if not key:
        raise RuntimeError("未提供搜尋金鑰（DEEPSEEK_API_KEY）")
    http = client or httpx.Client(timeout=30)
    now = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    resp = http.post(
        SEARCH_ENDPOINT,
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        json={"query": f"{clinic_name} 官網", "count": 5, "need_content": False},
    )
    resp.raise_for_status()
    results = resp.json().get("results", [])
    candidate = pick_candidate(results, clinic_name)
    status = "found" if candidate else "not_found"
    conn.execute(
        "INSERT OR REPLACE INTO clinic_site_lookup (clinic_name, candidate_url, looked_up_at, status) VALUES (?, ?, ?, ?)",
        (clinic_name, candidate, now, status),
    )
    conn.commit()
    return candidate
