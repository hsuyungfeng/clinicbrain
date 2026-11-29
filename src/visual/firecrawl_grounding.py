"""Phase 58 T1–T4: Firecrawl (/scrape) × 本地 LLM (enrich_with_llm) 兩段式權威接地管線。

設計原則：
1. 複用既有本機 Firecrawl (127.0.0.1:3002) 僅呼叫 /v1/scrape 取得乾淨 Markdown。
2. 嚴格前置檢查：載入 data/icd10/source_allowlist.json，透過 src.scraper.policy.check_url_allowed
   與 robots.txt 檢查，阻擋非白名單與 WAF/bot-challenge 頁面。
3. 兩段式本地萃取：由 clinicbrain 本地 :8080 LLM（透過 GENERATION_LOCK + 跨行程鎖）結合
   icd10_enrichment.enrich_with_llm 萃取四段繁體中文摘要並通過 validate_summary / validate_catalog_entry。
4. 產物隔離：只寫入 data/icd10/_candidates/<topic_key>.json（status="candidate", applied=False），
   絕不修改 primary_care_36_catalog.json、golden/、blind/ 或 production DB。
"""

from __future__ import annotations

from contextlib import nullcontext
from datetime import datetime, timezone
import hashlib
import json
import logging
from pathlib import Path
import sys
import time
from typing import Any, Callable, Dict, List, Optional
import urllib.parse
import urllib.robotparser

import httpx

from src.pageindex.llm_client import local_llm_call
from src.pageindex.llm_lock import GENERATION_LOCK
from src.scraper.policy import PolicyError, check_url_allowed, load_allowlist
from src.visual.icd10_catalog import DEFAULT_CATALOG_PATH, load_icd10_catalog, validate_catalog_entry
from src.visual.icd10_enrichment import build_llm_prompt, enrich_with_llm, validate_summary

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEVSOFT_ROOT = PROJECT_ROOT.parent
DEFAULT_FIRECRAWL_URL = "http://127.0.0.1:3002"
DEFAULT_ALLOWLIST_PATH = PROJECT_ROOT / "data" / "icd10" / "source_allowlist.json"
DEFAULT_CANDIDATES_DIR = PROJECT_ROOT / "data" / "icd10" / "_candidates"

BOT_CHALLENGE_MARKERS = (
    "the requested url was rejected",
    "verify you are human",
    "cf-turnstile",
    "attention required! | cloudflare",
    "access denied",
)


def _acquire_cross_process_llm_lock(timeout_seconds: float = 120.0):
    """可選取得跨專案 /tmp/local_llm_8080.lock，與 TWstock/drtoolbox 共用 8080 互斥保護。"""
    try:
        if str(DEVSOFT_ROOT) not in sys.path:
            sys.path.insert(0, str(DEVSOFT_ROOT))
        from infra.prefect.llm_lock import DEFAULT_LLM_LOCK_PATH, acquire_llm_8080_lock
        return acquire_llm_8080_lock(DEFAULT_LLM_LOCK_PATH, timeout_seconds=timeout_seconds)
    except Exception:
        return nullcontext()


def check_firecrawl_health(base_url: str = DEFAULT_FIRECRAWL_URL, timeout: float = 5.0) -> Dict[str, Any]:
    """T1: 檢查本機 Firecrawl (127.0.0.1:3002) 根端點可用性。"""
    url = base_url.rstrip("/") + "/"
    resp = httpx.get(url, timeout=timeout)
    resp.raise_for_status()
    return {"ok": True, "status_code": resp.status_code, "body": resp.json()}


def _default_robots_check(url: str, user_agent: str = "ClinicBrainBot") -> bool:
    parsed = urllib.parse.urlsplit(url)
    robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
    rp = urllib.robotparser.RobotFileParser()
    try:
        resp = httpx.get(robots_url, timeout=8.0, follow_redirects=True)
        if resp.status_code >= 400:
            return False
        if any(m in resp.text.lower() for m in BOT_CHALLENGE_MARKERS):
            return False
        rp.parse(resp.text.splitlines())
        return bool(rp.can_fetch(user_agent, url))
    except Exception as exc:
        logger.warning("robots.txt 檢查失敗 (%s): %s", robots_url, exc)
        return False


def get_source_metadata(url: str, allowlist: dict) -> Dict[str, Any]:
    """取得白名單來源的授權與延遲中繼資料。"""
    host = (urllib.parse.urlsplit(url).hostname or "").lower()
    for item in allowlist.get("allowed_domains", []):
        if str(item.get("host", "")).lower() == host:
            return item
    return {}


def validate_source_url(
    url: str,
    *,
    allowlist_path: Path | str = DEFAULT_ALLOWLIST_PATH,
    check_robots: bool = True,
    robots_fn: Optional[Callable[[str], bool]] = None,
) -> Dict[str, Any]:
    """T2: 驗證 URL 符合白名單與 robots.txt 規範，並回傳授權中繼資料。"""
    allowlist = load_allowlist(allowlist_path)
    check_url_allowed(url, allowlist)
    if check_robots:
        checker = robots_fn or _default_robots_check
        if not checker(url):
            raise PolicyError(reason="robots_disallowed", message=f"robots.txt 拒絕或來源異常: {url}")
    return get_source_metadata(url, allowlist)


def scrape_authoritative_markdown(
    url: str,
    *,
    base_url: str = DEFAULT_FIRECRAWL_URL,
    allowlist_path: Path | str = DEFAULT_ALLOWLIST_PATH,
    check_robots: bool = True,
    robots_fn: Optional[Callable[[str], bool]] = None,
    http_post: Optional[Callable[..., Any]] = None,
    timeout: float = 45.0,
) -> Dict[str, Any]:
    """T3 階段一：經白名單與 robots 驗證後，呼叫 Firecrawl /v1/scrape 取得乾淨 Markdown。"""
    meta = validate_source_url(
        url,
        allowlist_path=allowlist_path,
        check_robots=check_robots,
        robots_fn=robots_fn,
    )
    delay = float(meta.get("crawl_delay_seconds", 0.0) or 0.0)
    if delay > 0 and http_post is None:
        time.sleep(min(delay, 2.0))

    endpoint = base_url.rstrip("/") + "/v1/scrape"
    payload = {"url": url, "formats": ["markdown"], "onlyMainContent": True}
    post_fn = http_post or httpx.post
    resp = post_fn(endpoint, json=payload, timeout=timeout)
    resp.raise_for_status()
    body = resp.json()

    if not body.get("success"):
        raise RuntimeError(f"Firecrawl /scrape 失敗: {body}")

    data = body.get("data") or {}
    markdown = str(data.get("markdown") or "").strip()
    if len(markdown) < 80:
        raise ValueError(f"Firecrawl /scrape 回傳內容過短或為空 ({len(markdown)} chars)")

    lower_md = markdown.lower()
    if any(marker in lower_md for marker in BOT_CHALLENGE_MARKERS):
        raise PolicyError(reason="bot_challenge", message=f"偵測到 WAF / bot-challenge 頁面: {url}")

    fetched_at = datetime.now(timezone.utc).isoformat()
    md_sha256 = hashlib.sha256(markdown.encode("utf-8")).hexdigest()
    return {
        "markdown": markdown,
        "provenance": {
            "source_url": url,
            "fetched_at_utc": fetched_at,
            "markdown_sha256": md_sha256,
            "license": meta.get("license", "Unknown"),
            "attribution": meta.get("attribution", ""),
            "language": meta.get("language", ""),
        },
    }


def _build_grounded_prompt(
    entry: Dict[str, Any],
    markdown: str,
    max_chars: int = 3200,
    *,
    native_zh: bool = False,
) -> str:
    base_prompt = build_llm_prompt(entry)
    excerpt = markdown[:max_chars]
    if native_zh:
        instruction = (
            "【繁體中文權威醫學參考原文（請直接依據下方繁體中文權威原文精煉為衛教摘要，"
            "勿改寫臨床事實，勿自行編造未提及之數據與藥名）】：\n"
        )
    else:
        instruction = (
            "【權威醫學參考原文（請僅依據下方內容翻譯並彙整為繁體中文，勿自行編造未提及之數據與藥名）】：\n"
        )
    return (
        f"{base_prompt}\n\n"
        f"{instruction}"
        f"{excerpt}\n\n"
        "嚴禁出現「根治／保證／百分之」等療效保證字樣，數字一律用中文。"
    )


def _default_locked_llm_call(prompt: str) -> str:
    """以 clinicbrain GENERATION_LOCK + 跨行程 8080 鎖呼叫本地 llama-server。"""
    with _acquire_cross_process_llm_lock():
        with GENERATION_LOCK:
            return local_llm_call(prompt, timeout=120)


def extract_and_validate_candidate(
    entry: Dict[str, Any],
    source_url: str,
    *,
    base_url: str = DEFAULT_FIRECRAWL_URL,
    allowlist_path: Path | str = DEFAULT_ALLOWLIST_PATH,
    candidates_dir: Path | str = DEFAULT_CANDIDATES_DIR,
    check_robots: bool = True,
    robots_fn: Optional[Callable[[str], bool]] = None,
    http_post: Optional[Callable[..., Any]] = None,
    llm_call: Optional[Callable[[str], str]] = None,
    max_attempts: int = 3,
    source_name: Optional[str] = None,
    native_zh: Optional[bool] = None,
) -> Dict[str, Any]:
    """T3+T4: 兩段式擷取→本地萃取（含重試與失敗原因記錄）→驗證→輸出候選檔（絕不改寫 catalog）。"""
    scraped = scrape_authoritative_markdown(
        source_url,
        base_url=base_url,
        allowlist_path=allowlist_path,
        check_robots=check_robots,
        robots_fn=robots_fn,
        http_post=http_post,
    )
    markdown = scraped["markdown"]
    provenance = dict(scraped["provenance"])
    clean_source = source_name.strip() if isinstance(source_name, str) and source_name.strip() else None
    if clean_source:
        provenance["source_name"] = clean_source

    is_native_zh = (provenance.get("language") == "zh-TW") if native_zh is None else bool(native_zh)

    caller = llm_call or _default_locked_llm_call

    def _grounded_caller(_unused_prompt: str) -> str:
        return caller(_build_grounded_prompt(entry, markdown, native_zh=is_native_zh))

    fail_codes: List[str] = []
    enriched_entry, extraction_source = enrich_with_llm(
        entry,
        _grounded_caller,
        max_attempts=max_attempts,
        on_attempt_fail=fail_codes.append,
    )
    fallback_reason: Optional[str] = (
        fail_codes[-1] if extraction_source == "offline_fallback" and fail_codes else None
    )

    # T4: 驗證 clinical_summary 與整筆 catalog entry 結構
    summary_ok, summary_code = validate_summary(enriched_entry.get("clinical_summary"))
    entry_ok, entry_code = validate_catalog_entry(enriched_entry)
    if not summary_ok or not entry_ok:
        raise ValueError(f"候選驗證未通過: summary={summary_code}, entry={entry_code}")

    candidate_payload: Dict[str, Any] = {
        "topic_key": enriched_entry["topic_key"],
        "icd10_code": enriched_entry.get("icd10_code", ""),
        "code_system": "ICD-10-CM",
        "status": "candidate",
        "applied": False,
        "extraction_source": extraction_source,
        "fallback_reason": fallback_reason,
        "provenance": provenance,
        "validation": {
            "summary_ok": summary_ok,
            "summary_code": summary_code,
            "entry_ok": entry_ok,
            "entry_code": entry_code,
        },
        "source_markdown_excerpt": markdown[:4000],
        "entry": enriched_entry,
    }

    out_dir = Path(candidates_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = f"{enriched_entry['topic_key']}__{clean_source}" if clean_source else enriched_entry["topic_key"]
    out_file = out_dir / f"{stem}.json"
    out_file.write_text(json.dumps(candidate_payload, ensure_ascii=False, indent=2), encoding="utf-8")

    return {
        "ok": True,
        "topic_key": enriched_entry["topic_key"],
        "source_name": clean_source,
        "candidate_path": str(out_file),
        "extraction_source": extraction_source,
        "fallback_reason": fallback_reason,
        "provenance": provenance,
    }


def find_catalog_entry_by_icd_prefix(
    icd_query: str,
    catalog_path: Path | str = DEFAULT_CATALOG_PATH,
) -> Optional[Dict[str, Any]]:
    """依 ICD 碼（如 J06.9 / J45.909 / H66.90）從 primary_care_36_catalog.json 唯讀查找對應條目。"""
    normalized = icd_query.strip().lower().replace(".", "")
    catalog = load_icd10_catalog(catalog_path)
    for item in catalog:
        tkey = str(item.get("topic_key", "")).lower()
        code = str(item.get("icd10_code", "")).lower().replace(".", "")
        if code == normalized or f"-{normalized}-" in tkey:
            return item
    return None
