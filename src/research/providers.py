"""Phase 77：研究來源提供者（只回傳白名單內的來源）。

- PubMedProvider：NCBI E-utilities（免金鑰），預設只取臨床指引、系統性回顧、統合分析、隨機對照試驗，
  且限近 N 年；證據等級由 PublicationType 決定。
- MedlinePlusProvider：NLM MedlinePlus Web Service（wsearch），取健康主題摘要；可選擇再用 Firecrawl 抓全文。
- FirecrawlSiteSearchProvider（選用，預設關閉）：本機 Firecrawl /v1/search 加 site: 限定白名單網域，
  需要你的 Firecrawl 有設定搜尋引擎。

所有提供者的 HTTP 函式都可注入，測試不連網；API 主機為固定常數，抓取的頁面網址一律先過白名單。
"""

from __future__ import annotations

from datetime import datetime, timezone
import html
import re
import time
from typing import Any, Callable, Optional, Protocol
import urllib.parse
import xml.etree.ElementTree as ET

from src.research.allowlist import ResearchAllowlist
from src.research.models import ResearchQuery, SourceDoc

HttpGet = Callable[[str, float], str]
HttpPost = Callable[[str, dict, float], dict]

PUBMED_API_HOST = "eutils.ncbi.nlm.nih.gov"
MEDLINEPLUS_API_HOST = "wsearch.nlm.nih.gov"
USER_AGENT = "ClinicBrain-Research/1.0"

BOT_CHALLENGE_MARKERS = (
    "the requested url was rejected",
    "verify you are human",
    "cf-turnstile",
    "attention required! | cloudflare",
    "access denied",
)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _default_http_get(url: str, timeout: float) -> str:
    parsed = urllib.parse.urlsplit(url)
    host = (parsed.hostname or "").lower()
    if parsed.scheme != "https" or host not in (PUBMED_API_HOST, MEDLINEPLUS_API_HOST):
        raise ValueError(f"研究模組只允許以 https 呼叫固定 API 主機，拒絕：{host}")
    import httpx

    resp = httpx.get(url, timeout=timeout, headers={"User-Agent": USER_AGENT}, follow_redirects=False)
    resp.raise_for_status()
    return resp.text


def _default_http_post(url: str, payload: dict, timeout: float) -> dict:
    import httpx

    resp = httpx.post(url, json=payload, timeout=timeout)
    resp.raise_for_status()
    return resp.json()


class SourceProvider(Protocol):
    name: str

    def search(self, rq: ResearchQuery, limit: int) -> list[SourceDoc]: ...


# ---------------------------------------------------------------- PubMed

_PT_TO_LEVEL: tuple[tuple[str, str], ...] = (
    ("practice guideline", "guideline"),
    ("guideline", "guideline"),
    ("systematic review", "systematic_review"),
    ("meta-analysis", "systematic_review"),
    ("randomized controlled trial", "rct"),
    ("review", "review"),
)

EVIDENCE_FILTER = (
    "(guideline[pt] OR practice guideline[pt] OR systematic[sb] OR meta-analysis[pt] "
    "OR randomized controlled trial[pt])"
)


def level_from_publication_types(types: list[str]) -> str:
    lowered = [t.strip().lower() for t in types]
    for needle, level in _PT_TO_LEVEL:
        if any(t == needle for t in lowered):
            return level
    return "other"


def build_pubmed_term(
    query_en: str,
    *,
    recent_years: int,
    evidence_filter: bool,
    now_year: Optional[int] = None,
    population_clause: str = "",
) -> str:
    q = re.sub(r"[^\w\s\-'/,]", " ", query_en or "").strip()
    q = re.sub(r"\s+", " ", q)
    if not q or q.replace(" ", "").isdigit():
        # 12/14 教訓：純數字會被 PubMed 當成文獻編號
        return ""
    parts = [f"({q})"]
    if population_clause:
        parts.append(f"({population_clause})")
    if evidence_filter:
        parts.append(EVIDENCE_FILTER)
    if recent_years > 0:
        y = (now_year or datetime.now(timezone.utc).year) - recent_years
        parts.append(f'("{y}"[dp] : "3000"[dp])')
    parts.append("english[la]")
    return " AND ".join(parts)


def parse_pubmed_efetch(xml_text: str, *, max_abstract_chars: int) -> list[dict[str, Any]]:
    root = ET.fromstring(xml_text)
    out: list[dict[str, Any]] = []
    for art in root.findall(".//PubmedArticle"):
        pmid = (art.findtext(".//MedlineCitation/PMID") or "").strip()
        title_el = art.find(".//ArticleTitle")
        title = "".join(title_el.itertext()).strip() if title_el is not None else ""
        if not pmid or not title:
            continue
        parts = []
        for el in art.findall(".//Abstract/AbstractText"):
            text = "".join(el.itertext()).strip()
            if not text:
                continue
            label = (el.get("Label") or "").strip()
            parts.append(f"{label}: {text}" if label else text)
        abstract = "\n".join(parts)[:max_abstract_chars]
        year = (art.findtext(".//JournalIssue/PubDate/Year") or "").strip()
        month = (art.findtext(".//JournalIssue/PubDate/Month") or "").strip()
        medline_date = (art.findtext(".//JournalIssue/PubDate/MedlineDate") or "").strip()
        published = f"{year}-{month}".strip("-") if year else medline_date[:4]
        types = [(pt.text or "") for pt in art.findall(".//PublicationTypeList/PublicationType")]
        journal = (art.findtext(".//Journal/Title") or "").strip()
        out.append(
            {
                "pmid": pmid,
                "title": title,
                "abstract": abstract,
                "published": published,
                "types": types,
                "journal": journal,
            }
        )
    return out


class PubMedProvider:
    name = "pubmed"

    def __init__(
        self,
        allowlist: ResearchAllowlist,
        *,
        http_get: Optional[HttpGet] = None,
        recent_years: int = 5,
        evidence_filter: bool = True,
        max_abstract_chars: int = 4000,
        request_interval: float = 0.4,
        sleep: Callable[[float], None] = time.sleep,
    ):
        self.allowlist = allowlist
        self.http_get = http_get or _default_http_get
        self.recent_years = recent_years
        self.evidence_filter = evidence_filter
        self.max_abstract_chars = max_abstract_chars
        self.request_interval = request_interval
        self.sleep = sleep
        self.last_term = ""
        self.last_dropped = 0  # 上一次 search 因非目標族群被丟棄的筆數
        self.last_fallback = False  # 上一次 search 是否改用主題詞才找到結果

    def _esearch(self, query_en: str, pop, fetch_n: int) -> list[str]:
        term = build_pubmed_term(
            query_en,
            recent_years=self.recent_years,
            evidence_filter=self.evidence_filter,
            population_clause=pop.pubmed_clause() if pop else "",
        )
        self.last_term = term
        if not term:
            return []
        base = f"https://{PUBMED_API_HOST}/entrez/eutils"
        esearch = f"{base}/esearch.fcgi?db=pubmed&retmode=json&tool=clinicbrain&retmax={fetch_n}&term={urllib.parse.quote_plus(term)}"
        import json

        ids = (json.loads(self.http_get(esearch, 20.0)).get("esearchresult") or {}).get("idlist") or []
        return [i for i in ids if str(i).isdigit()][:fetch_n]

    def search(self, rq: ResearchQuery, limit: int) -> list[SourceDoc]:
        self.last_dropped = 0
        self.last_fallback = False
        pop = rq.population
        # 多抓幾筆：目標族群過濾在 Python 端做，丟掉的部分要有候補
        fetch_n = int(limit) * 3 if pop else int(limit)
        base = f"https://{PUBMED_API_HOST}/entrez/eutils"
        ids = self._esearch(rq.query_en, pop, fetch_n)
        # LLM 產生的長搜尋詞會被 PubMed 逐字 AND，加上族群條件後常為 0 筆；改用主題英文詞重試一次
        if not ids and rq.fallback_en and rq.fallback_en.strip().lower() != rq.query_en.strip().lower():
            ids = self._esearch(rq.fallback_en, pop, fetch_n)
            self.last_fallback = bool(ids)
        if not ids:
            return []
        self.sleep(self.request_interval)
        efetch = f"{base}/efetch.fcgi?db=pubmed&retmode=xml&tool=clinicbrain&id={','.join(ids)}"
        records = parse_pubmed_efetch(self.http_get(efetch, 30.0), max_abstract_chars=self.max_abstract_chars)
        fetched = _now()
        docs: list[SourceDoc] = []
        for r in records:
            url = f"https://pubmed.ncbi.nlm.nih.gov/{r['pmid']}/"
            if not self.allowlist.is_allowed(url) or not r["abstract"]:
                continue
            # 雙保險：查詢已限定 [ti]，這裡再檢查一次（include 須在題名；exclude 在題名或摘要），非目標族群不進證據包
            if pop and not pop.accepts_record(r["title"], r["abstract"]):
                self.last_dropped += 1
                continue
            meta = self.allowlist.meta_for(url) or {}
            journal = f"（{r['journal']}）" if r["journal"] else ""
            docs.append(
                SourceDoc(
                    url=url,
                    title=f"{r['title']}{journal}",
                    domain="pubmed.ncbi.nlm.nih.gov",
                    provider=self.name,
                    evidence_level=level_from_publication_types(r["types"]),
                    published_at=r["published"],
                    fetched_at=fetched,
                    content=f"{r['title']}\n\n{r['abstract']}",
                    attribution=str(meta.get("attribution", "")),
                    language="en",
                )
            )
        return docs[: int(limit)]


# ---------------------------------------------------------------- MedlinePlus

_TAG_RE = re.compile(r"<[^>]+>")


def _strip_html(text: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(_TAG_RE.sub(" ", text or ""))).strip()


def parse_medlineplus_wsearch(xml_text: str) -> list[dict[str, str]]:
    root = ET.fromstring(xml_text)
    out: list[dict[str, str]] = []
    for doc in root.iter("document"):
        url = (doc.get("url") or "").strip()
        fields: dict[str, str] = {}
        for c in doc.findall("content"):
            name = (c.get("name") or "").strip()
            fields[name] = _strip_html("".join(c.itertext()))
        if url:
            out.append({"url": url, "title": fields.get("title", ""), "summary": fields.get("FullSummary", "") or fields.get("snippet", "")})
    return out


class MedlinePlusProvider:
    name = "medlineplus"

    def __init__(
        self,
        allowlist: ResearchAllowlist,
        *,
        http_get: Optional[HttpGet] = None,
        scrape_page: Optional[Callable[[str], dict]] = None,
        max_chars: int = 12000,
    ):
        self.allowlist = allowlist
        self.http_get = http_get or _default_http_get
        self.scrape_page = scrape_page  # 例如 firecrawl_grounding.scrape_authoritative_markdown
        self.max_chars = max_chars

    def search(self, rq: ResearchQuery, limit: int) -> list[SourceDoc]:
        q = (rq.query_en or "").strip()
        if not q:
            return []
        url = f"https://{MEDLINEPLUS_API_HOST}/ws/query?db=healthTopics&retmax={int(limit)}&term={urllib.parse.quote_plus(q)}"
        records = parse_medlineplus_wsearch(self.http_get(url, 20.0))
        fetched = _now()
        docs: list[SourceDoc] = []
        for r in records[:limit]:
            page_url = r["url"]
            if not self.allowlist.is_allowed(page_url):
                continue
            content = r["summary"]
            if self.scrape_page is not None:
                try:
                    content = str(self.scrape_page(page_url).get("markdown") or content)
                except Exception:
                    pass  # 抓全文失敗時退回摘要
            if not content:
                continue
            meta = self.allowlist.meta_for(page_url) or {}
            docs.append(
                SourceDoc(
                    url=page_url,
                    title=r["title"] or page_url,
                    domain=self.allowlist.host_of(page_url),
                    provider=self.name,
                    evidence_level=str(meta.get("evidence_tier") or "official_education"),
                    published_at="",
                    fetched_at=fetched,
                    content=content[: self.max_chars],
                    attribution=str(meta.get("attribution", "")),
                    language=str(meta.get("language", "en")),
                )
            )
        return docs


# ---------------------------------------------------------------- Firecrawl site search（選用）

DEFAULT_SITE_SEARCH_HOSTS = ("www.nhs.uk", "health99.hpa.gov.tw")


class FirecrawlSiteSearchProvider:
    name = "firecrawl_site"

    def __init__(
        self,
        allowlist: ResearchAllowlist,
        *,
        base_url: str = "http://127.0.0.1:3002",
        hosts: tuple[str, ...] = DEFAULT_SITE_SEARCH_HOSTS,
        http_post: Optional[HttpPost] = None,
        max_chars: int = 12000,
    ):
        parsed = urllib.parse.urlsplit(base_url)
        if parsed.hostname not in ("127.0.0.1", "localhost"):
            raise ValueError("Firecrawl 只允許使用本機自架服務")
        self.allowlist = allowlist
        self.base_url = base_url.rstrip("/")
        self.hosts = tuple(h for h in hosts if h in allowlist.hosts())
        self.http_post = http_post or _default_http_post
        self.max_chars = max_chars

    def search(self, rq: ResearchQuery, limit: int) -> list[SourceDoc]:
        docs: list[SourceDoc] = []
        fetched = _now()
        for host in self.hosts:
            meta_lang = "zh-TW" if host.endswith(".tw") else "en"
            q = rq.query_zh if meta_lang == "zh-TW" else rq.query_en
            if not (q or "").strip():
                continue
            payload = {
                "query": f"site:{host} {q}",
                "limit": int(limit),
                "scrapeOptions": {"formats": ["markdown"], "onlyMainContent": True},
            }
            try:
                body = self.http_post(f"{self.base_url}/v1/search", payload, 60.0)
            except Exception:
                continue
            for item in (body or {}).get("data") or []:
                url = str(item.get("url") or "")
                md = str(item.get("markdown") or "")
                if not self.allowlist.is_allowed(url) or len(md) < 80:
                    continue
                if any(m in md.lower() for m in BOT_CHALLENGE_MARKERS):
                    continue
                meta = self.allowlist.meta_for(url) or {}
                title = str(item.get("title") or (item.get("metadata") or {}).get("title") or url)
                docs.append(
                    SourceDoc(
                        url=url,
                        title=title,
                        domain=self.allowlist.host_of(url),
                        provider=self.name,
                        evidence_level=str(meta.get("evidence_tier") or "other"),
                        published_at="",
                        fetched_at=fetched,
                        content=md[: self.max_chars],
                        attribution=str(meta.get("attribution", "")),
                        language=str(meta.get("language", meta_lang)),
                    )
                )
        return docs[: limit * max(1, len(self.hosts))]
