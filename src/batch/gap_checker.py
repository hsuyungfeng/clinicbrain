"""每日醫療趨勢與一般醫學衛教對話覆蓋率檢查器 (gap_checker)。

結合「診所高頻 ICD-10 疾病」與「每日網路最新醫療討論主題」，盤點 `faq_cache` 與
`page_index_trees` 是否已備妥對應之一般醫學問答（`covered` / `partial` / `uncovered`），
並將缺漏題單透過唯一權威路徑 `faq_writer.upsert_faqs(source_type='llm_generated')`
送入「📝 待審衛教草稿簽核」待審隊列（`review_status='pending'`）。

設計原則：
- Fail-Closed 審核隔離：一律以 `source_type='llm_generated'` 寫入 `pending`，絕不自動核准。
- 單一寫入路徑：嚴格呼叫 `src.pageindex.faq_writer.upsert_faqs`。
- 網路與內容合規：遵守 `src/scraper/policy.py`（HTTPS/443/白名單/SSRF 公網檢核），
  文字強制經 `to_traditional`、`deidentify_text`（或金鑰未設時之基礎遮蔽）與 `deep_mask_prices`。
- FTS5 中文鐵則：3+ 字走 `MATCH`，小於 3 字走 `LIKE ... ESCAPE '\\'`。
  **例外（2026-12-12）**：`_fetch_coverage_matches` 的覆蓋率比對統一走關鍵詞 `LIKE`。
  原因有兩個，**都與「中文」無關**（FTS 虛擬表採 trigram tokenizer，3 字以上
  的中文詞 `MATCH` 與 `LIKE` 結果一致）：
  1. 題目標題帶樣板字尾（「原理圖解」「衛教圖解」），而任何 FAQ 內文都不含該子字串，
     因此以整句標題 `MATCH` 必然 0 筆；
  2. `topic_key` 命名空間不相交（manifest 的 400 個 key 與 `faq_cache` 的 622 個 key
     交集為 0）。
  兩個管道同時失效，導致 389/389 題目全被誤判為 `uncovered`。改走 `LIKE` 後統一以
  關鍵詞比對，並對無鑑別力的寬詞設命中上限（見 `_WIDE_TERM_MAX_HITS`）。
- 待審寫入節流：`run_gap_check` 寫入 pending 前先查既有 pending 總量並套用
  `max_pending_total` 上限；`partial`（已有內容）題目預設不自動寫入，只出報表。
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sqlite3
from typing import Any, Callable, Optional, Sequence
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

from src.api.routes.query import deep_mask_prices
from src.batch.faq_generator import generate_topic_faqs
from src.batch.patient_prefill_plan import INTENT_TEMPLATES
from src.batch.topic_sources import SeedTopic
from src.ingestion.convert_chinese import to_traditional
from src.ingestion.generate_faq import validate_single_faq
from src.pageindex.faq_review import count_faq_rows, select_faq_rows
from src.pageindex.faq_writer import upsert_faqs
from src.pageindex.tree_review import visible_tree_sql
from src.query.search import escape_like
from src.scraper.policy import (
    PolicyError,
    check_url_allowed,
    load_allowlist,
    resolve_public_addresses,
)
from src.soap.deid import DeidKeyError, deidentify_text
from src.soap.icd10_stats import get_top_clinic_diseases

_PUNCT_SPACE_RE = re.compile(r"[\s？?！!。，,、；;：:「」『』（）()\[\]{}]+")
_PARTICLE_RE = re.compile(r"[嗎呢吧啊呀喔哦嘛]$")
_HTML_TAG_RE = re.compile(r"<[^>]+>")
_MAX_FETCH_BYTES = 512 * 1024
_DEFAULT_PLACEHOLDER_ANSWER = (
    "此為系統依高頻診斷碼或近期醫療趨勢預先建立之待審衛教題目，"
    "請由本地模型自動補齊或醫師審核編修後再行發布。"
)


@dataclass
class TrendTopic:
    """每日趨勢或高頻診斷碼推演出的單一衛教主題。"""

    title: str
    topic_key: str
    icd10: Optional[str] = None
    source_name: str = "clinic_icd10"
    source_url: Optional[str] = None
    questions: list[str] = field(default_factory=list)
    clinic_rank: Optional[int] = None
    # 覆蓋率比對用的同義詞／別名（manifest 的 keywords + alias）；空值則只用標題
    keywords: list[str] = field(default_factory=list)
    # 本題目的主題字串（疾病名等）。其子字串視為主題詞，不得被當寬詞捨棄；
    # 標題本身一律自動納入，不需重複填寫。
    subject_terms: list[str] = field(default_factory=list)


@dataclass
class GapItemReport:
    """單一主題之衛教覆蓋率盤點結果。"""

    topic_key: str
    title: str
    status: str  # "covered" | "partial" | "uncovered"
    existing_questions: list[str] = field(default_factory=list)
    missing_questions: list[str] = field(default_factory=list)
    has_tree: bool = False
    icd10: Optional[str] = None
    clinic_rank: Optional[int] = None
    sources: list[str] = field(default_factory=list)
    # 僅在 answer 欄位命中、question 未命中的列數。獨立記錄，不計入
    # existing_questions，以免 partial 被答案偶然命中撐高（2026-12-12 agy D3）。
    answer_only_matches: int = 0
    # 因寬詞無鑑別力而被捨棄的比對詞
    dropped_wide_terms: list[str] = field(default_factory=list)


@dataclass
class GapCheckReport:
    """整體覆蓋率檢查與待審草稿寫入摘要。"""

    checked_at: str
    total_topics: int = 0
    covered: int = 0
    partial: int = 0
    uncovered: int = 0
    inserted_pending: int = 0
    updated_pending: int = 0
    unchanged: int = 0
    dry_run: bool = False
    items: list[GapItemReport] = field(default_factory=list)
    uncovered_topics: list[str] = field(default_factory=list)
    # 節流統計（2026-12-12 agy D1）
    pending_existing: int = 0  # 寫入前 faq_cache 既有的 general pending 列數
    pending_budget: int = 0  # 本次可寫入的額度（max_pending_total - pending_existing）
    skipped_by_cap: int = 0  # 因額度不足而未寫入的列數
    skipped_partial_topics: int = 0  # 因 write_partial=False 而未寫入的 partial 題目數

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def validate_url_safety(
    url: str,
    allowlist: Optional[dict[str, Any]] = None,
    *,
    resolver: Optional[Callable[[str], Sequence[str]]] = None,
) -> str:
    """組合 `scraper.policy` 之 HTTPS/白名單檢查與 DNS/SSRF 公網 IP 驗證。"""
    effective_allowlist = allowlist or {"allowed_domains": [], "by_host": {}, "open": True}
    check_url_allowed(url, effective_allowlist)
    normalized = url.strip()
    parsed = urllib.parse.urlsplit(normalized)
    host = parsed.hostname or ""
    resolve_public_addresses(host, resolver=resolver)
    return normalized


def _sanitize_public_text(raw: str) -> str:
    """將外部網頁/趨勢文字轉繁體、去個資並遮蔽價格。"""
    if not raw:
        return ""
    text = _HTML_TAG_RE.sub(" ", raw)
    text = to_traditional(text).strip()
    try:
        text = deidentify_text(text)
    except DeidKeyError:
        text = deep_mask_prices(text)
    return str(deep_mask_prices(text)).strip()


def _default_http_fetcher(url: str) -> str:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "clinicbrain-trend-checker/1.0 (+https://doctor-toolbox.com)"},
    )
    with urllib.request.urlopen(req, timeout=10) as resp:  # noqa: S310
        data = resp.read(_MAX_FETCH_BYTES)
    return data.decode("utf-8", errors="replace")


def _slugify_title(title: str) -> str:
    ascii_part = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
    if ascii_part:
        return f"trend-{ascii_part[:40]}"
    hex_hash = hex(abs(hash(title)))[2:10]
    return f"trend-{hex_hash}"


def _parse_feed_or_html_items(content: str, url: str) -> list[TrendTopic]:
    """解析 RSS/Atom XML 或 HTML 標題為清潔後的 TrendTopic 清單。"""
    stripped = (content or "").lstrip()
    topics: list[TrendTopic] = []

    if stripped.startswith("<") and ("<rss" in stripped[:300].lower() or "<feed" in stripped[:300].lower()):
        try:
            root = ET.fromstring(stripped)
            for item in root.findall(".//item") + root.findall(".//{http://www.w3.org/2005/Atom}entry"):
                title_el = item.find("title")
                if title_el is None:
                    title_el = item.find("{http://www.w3.org/2005/Atom}title")
                raw_title = (title_el.text or "").strip() if title_el is not None else ""
                clean_title = _sanitize_public_text(raw_title)
                if len(clean_title) < 2:
                    continue
                topics.append(
                    TrendTopic(
                        title=clean_title[:40],
                        topic_key=_slugify_title(clean_title),
                        source_name="web_trend_rss",
                        source_url=url,
                    )
                )
        except ET.ParseError:
            pass

    if not topics:
        title_matches = re.findall(r"<h[1-3][^>]*>(.*?)</h[1-3]>", content or "", re.IGNORECASE | re.DOTALL)
        if not title_matches:
            title_matches = re.findall(r"<title[^>]*>(.*?)</title>", content or "", re.IGNORECASE | re.DOTALL)
        for raw_title in title_matches:
            clean_title = _sanitize_public_text(raw_title)
            if len(clean_title) < 2:
                continue
            topics.append(
                TrendTopic(
                    title=clean_title[:40],
                    topic_key=_slugify_title(clean_title),
                    source_name="web_trend_html",
                    source_url=url,
                )
            )
    return topics


def fetch_daily_health_trends(
    urls: Sequence[str] = (),
    *,
    fetcher: Optional[Callable[[str], str]] = None,
    allowlist_path: Optional[Path | str] = None,
    resolver: Optional[Callable[[str], Sequence[str]]] = None,
    max_items: int = 10,
) -> list[TrendTopic]:
    """安全擷取每日醫療討論主題（未提供 URL 時安全回傳空清單）。"""
    if not urls or max_items <= 0:
        return []

    allowlist = load_allowlist(allowlist_path) if allowlist_path else None
    fetch_fn = fetcher or _default_http_fetcher
    collected: list[TrendTopic] = []
    seen_titles: set[str] = set()

    for raw_url in urls:
        safe_url = validate_url_safety(raw_url, allowlist, resolver=resolver)
        body = fetch_fn(safe_url)
        for item in _parse_feed_or_html_items(body, safe_url):
            if item.title in seen_titles:
                continue
            seen_titles.add(item.title)
            collected.append(item)
            if len(collected) >= max_items:
                return collected
    return collected


def _normalize_question(q: str) -> str:
    norm = to_traditional(q or "").strip().lower()
    norm = _PUNCT_SPACE_RE.sub("", norm)
    norm = _PARTICLE_RE.sub("", norm)
    return norm


def _char_overlap_ratio(a: str, b: str) -> float:
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    set_a, set_b = set(a), set(b)
    return len(set_a & set_b) / max(len(set_a), len(set_b))


def derive_patient_questions(
    title: str,
    *,
    extra_questions: Sequence[str] = (),
) -> list[str]:
    """依疾病名稱展開 5 大標準衛教意圖問題，並合併額外熱搜口語提問。"""
    clean_title = _sanitize_public_text(title)
    if not clean_title:
        return []

    candidates: list[str] = [tpl.format(title=clean_title) for tpl in INTENT_TEMPLATES.values()]
    for q in extra_questions:
        cleaned_q = _sanitize_public_text(q)
        if cleaned_q:
            if not cleaned_q.endswith(("？", "?")):
                cleaned_q = f"{cleaned_q}？"
            candidates.append(cleaned_q)

    deduped: list[str] = []
    seen_norm: set[str] = set()
    for q in candidates:
        ok, _ = validate_single_faq({"question": q, "answer": "請由醫師或藥師評估。"})
        if not ok:
            continue
        nq = _normalize_question(q)
        if nq and nq not in seen_norm:
            seen_norm.add(nq)
            deduped.append(q)
    return deduped


def _table_exists(conn: sqlite3.Connection, table_name: str) -> bool:
    row = conn.cursor().execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name = ?",
        (table_name,),
    ).fetchone()
    return row is not None


# 題目標題常帶樣板字尾（例：「胃潰瘍衛教圖解」），比對前先去掉才有鑑別力
_TITLE_TEMPLATE_SUFFIXES = ("原理圖解", "衛教圖解", "圖解")
# 單字詞（「痛」「腫」）會大量誤命中，設下限
_MIN_LIKE_TERM_LEN = 2
# 命中超過此列數的詞視為無鑑別力（「化膿」536、「發燒」196、「微創手術」60）並捨棄。
# 以命中數而非詞長判定：4 字詞一樣可能是寬詞（2026-12-12 agy D3）。
_WIDE_TERM_MAX_HITS = 50
# 覆蓋率比對取樣上限；搭配 ORDER BY id 讓結果可重現
_COVERAGE_MATCH_LIMIT = 50
# 待審隊列總量預設上限（與 runner.max_pending 對齊）
_DEFAULT_MAX_PENDING_TOTAL = 200
# manifest 的 topic_key 帶此前綴，page_index_trees.doc_id 則否
_TOPIC_KEY_TREE_PREFIX = "tree-"


def _strip_title_template(title: str) -> str:
    clean = (title or "").strip()
    for suffix in _TITLE_TEMPLATE_SUFFIXES:
        if clean.endswith(suffix) and len(clean) > len(suffix):
            return clean[: -len(suffix)]
    return clean


def _like_terms(title: str, keywords: Sequence[str] = ()) -> list[str]:
    """組出 LIKE 比對詞：關鍵詞優先，再加去樣板字的標題。"""
    out: list[str] = []
    seen: set[str] = set()
    for raw in list(keywords) + [_strip_title_template(title)]:
        term = (raw or "").strip()
        if len(term) < _MIN_LIKE_TERM_LEN or term in seen:
            continue
        seen.add(term)
        out.append(term)
    return out


def _is_topic_own_term(term: str, subjects: Sequence[str]) -> bool:
    """該詞是否為本題目自身的主題詞（出現在標題／疾病名之中）。

    主題詞一律不得當成寬詞捨棄：「粉瘤」命中 81 題，但它正是「未感染粉瘤微創切除」
    的主題，捨棄後該題目就失去最關鍵的比對依據（2026-12-12 Claude 自查）。
    """
    return any(subject and term in subject for subject in subjects)


def _discriminative_terms(
    cur: sqlite3.Cursor,
    terms: Sequence[str],
    review_clause: str,
    subjects: Sequence[str],
) -> tuple[list[str], list[str]]:
    """濾掉無鑑別力的寬詞，但保留本題目自身的主題詞。

    回傳 (保留詞, 捨棄詞)。兩項判定準則：

    1. **以 `question` 命中數計算**，不含 `answer`。只有 `question` 命中會進入
       `existing_questions` 並影響 covered/partial 判定，所以守門要衡量它實際影響的
       對象。以 `question + answer` 計數會誤殺「甲溝炎」這類詞（q+a 115 列，但其中
       108 列是真正在問甲溝炎）。
    2. **主題詞豁免**：出現在本題目標題或疾病名之中的詞不捨棄（見
       `_is_topic_own_term`）。

    寬詞判定看命中數而非詞長：「微創手術」有 4 字仍可能是寬詞（agy D3）。
    """
    kept: list[str] = []
    dropped: list[str] = []
    for term in terms:
        if _is_topic_own_term(term, subjects):
            kept.append(term)
            continue
        hits = count_faq_rows(
            cur,
            f"category = 'general' {review_clause} AND question LIKE ? ESCAPE '\\'",
            (f"%{escape_like(term)}%",),
        )
        if hits > _WIDE_TERM_MAX_HITS:
            dropped.append(term)
        else:
            kept.append(term)
    return kept, dropped


def _fetch_coverage_matches(
    conn: sqlite3.Connection,
    topic_key: str,
    title: str,
    keywords: Sequence[str] = (),
    subject_terms: Sequence[str] = (),
) -> tuple[list[str], int, list[str]]:
    """回傳 (既有問題清單, 僅答案命中列數, 捨棄的寬詞)。

    `question` 命中才算既有問題；只在 `answer` 命中的列**不計入**，另以數量回報，
    避免 `partial` 被答案偶然命中撐高（2026-12-12 agy D3）。
    """
    if not _table_exists(conn, "faq_cache"):
        return [], 0, []

    cur = conn.cursor()
    cols = {r[1] for r in cur.execute("PRAGMA table_info(faq_cache)").fetchall()}
    review_clause = "AND review_status IN ('approved', 'pending')" if "review_status" in cols else ""
    has_answer = "answer" in cols

    rows = select_faq_rows(
        cur,
        "question",
        f"category = 'general' {review_clause} AND topic_key = ?",
        (topic_key,),
        order_sql="id",
    )
    questions: list[str] = [r[0] for r in rows if r[0]]

    # 關鍵詞 LIKE 比對（改走 LIKE 的理由見模組 docstring）。
    # subjects：本題目的主題字串，其子字串視為主題詞、不得當寬詞捨棄。
    subjects = [_strip_title_template(title), *(str(s).strip() for s in subject_terms)]
    terms, dropped = _discriminative_terms(
        cur, _like_terms(title, keywords), review_clause, subjects
    )
    answer_only = 0
    if terms:
        q_where = " OR ".join(["question LIKE ? ESCAPE '\\'"] * len(terms))
        q_params = [f"%{escape_like(t)}%" for t in terms]
        # ORDER BY 讓 LIMIT 的取樣可重現（2026-12-12 agy D3）
        q_rows = select_faq_rows(
            cur,
            "question",
            f"category = 'general' {review_clause} AND ({q_where})",
            q_params,
            order_sql="id",
            limit_sql=str(_COVERAGE_MATCH_LIMIT),
        )
        questions.extend(r[0] for r in q_rows if r[0])

        if has_answer:
            a_where = " OR ".join(["answer LIKE ? ESCAPE '\\'"] * len(terms))
            answer_only = count_faq_rows(
                cur,
                f"category = 'general' {review_clause} AND ({a_where}) AND NOT ({q_where})",
                q_params + q_params,
            )

    # 去重
    seen: set[str] = set()
    unique: list[str] = []
    for q in questions:
        if q not in seen:
            seen.add(q)
            unique.append(q)
    return unique, answer_only, dropped


def _has_visible_tree(conn: sqlite3.Connection, topic_key: str, title: str) -> bool:
    """題目是否已有可見的推理樹。

    原本的兩個比對管道對本庫都失效（2026-12-12 實測，389 題全為 False）：

    1. `doc_id = topic_key`：命名空間不相交。manifest 的 key 帶 `tree-` 前綴
       （`tree-laser-skin-resurfacing`），`page_index_trees.doc_id` 沒有
       （`laser-skin-resurfacing`）。389 個 key 直接命中 0 個，去前綴後命中 49 個。
    2. `title LIKE '%題目標題%'`：方向寫反。樹標題（「皮秒雷射」）比題目標題
       （「皮秒雷射原理圖解」）短，較短的字串不可能包含較長的，故恆為 0 筆。
       正確方向是「題目標題包含樹標題」。

    修正：`doc_id` 同時比對原始與去前綴的 key；標題改以去樣板字尾後的題目標題
    反向包含樹標題（並要求樹標題至少 2 字，避免過短標題誤命中）。
    """
    if not _table_exists(conn, "page_index_trees"):
        return False
    vis = visible_tree_sql(conn)
    cur = conn.cursor()
    stripped_key = topic_key[len(_TOPIC_KEY_TREE_PREFIX):] if topic_key.startswith(
        _TOPIC_KEY_TREE_PREFIX
    ) else topic_key
    subject = _strip_title_template(title)
    row = cur.execute(
        f"""
        SELECT 1
        FROM page_index_trees
        WHERE {vis}
          AND (
            doc_id = ?
            OR doc_id = ?
            OR (
              title IS NOT NULL
              AND LENGTH(title) >= 2
              AND ? LIKE '%' || title || '%'
            )
          )
        LIMIT 1
        """,
        (topic_key, stripped_key, subject),
    ).fetchone()
    return row is not None


def check_topic_coverage(conn: sqlite3.Connection, topic: TrendTopic) -> GapItemReport:
    """盤點單一主題在既有一般醫學 FAQ 與推理樹的覆蓋狀態。"""
    target_questions = topic.questions or derive_patient_questions(topic.title)
    existing_qs, answer_only, dropped_terms = _fetch_coverage_matches(
        conn, topic.topic_key, topic.title, topic.keywords, topic.subject_terms
    )
    norm_existing = [_normalize_question(q) for q in existing_qs]
    has_tree = _has_visible_tree(conn, topic.topic_key, topic.title)

    missing: list[str] = []
    for q in target_questions:
        nq = _normalize_question(q)
        matched = any(
            nq == ex or _char_overlap_ratio(nq, ex) >= 0.85
            for ex in norm_existing
        )
        if not matched:
            missing.append(q)

    if not missing:
        status = "covered"
    elif existing_qs or has_tree:
        status = "partial"
    else:
        status = "uncovered"

    sources = [topic.source_name]
    if topic.source_url:
        sources.append(topic.source_url)

    return GapItemReport(
        topic_key=topic.topic_key,
        title=topic.title,
        status=status,
        existing_questions=existing_qs,
        missing_questions=missing,
        has_tree=has_tree,
        icd10=topic.icd10,
        clinic_rank=topic.clinic_rank,
        sources=sources,
        answer_only_matches=answer_only,
        dropped_wide_terms=dropped_terms,
    )


def _merge_clinic_and_trend_topics(
    conn: sqlite3.Connection,
    *,
    clinic_id: Optional[str],
    aggregated_icd10: Optional[Sequence[dict[str, Any]]],
    trend_topics: Optional[Sequence[TrendTopic]],
    trend_urls: Sequence[str],
    fetcher: Optional[Callable[[str], str]],
    allowlist_path: Optional[Path | str],
    max_topics: int,
    max_trend_items: Optional[int] = None,
) -> list[TrendTopic]:
    """合併診斷碼與趨勢題目。

    max_trend_items 指定時，趨勢依此上限擷取，總題數上限為 max_topics＋max_trend_items，
    讓大量 ICD 題目不會擠掉趨勢（趨勢無 clinic_rank，排序在後）；未指定時維持舊行為。
    """
    merged: dict[str, TrendTopic] = {}

    if clinic_id or aggregated_icd10:
        diseases = get_top_clinic_diseases(
            conn,
            clinic_id=clinic_id,
            aggregated_counts=aggregated_icd10,
            limit=max_topics,
        )
        for d in diseases:
            title = d["disease_name"]
            tkey = d["topic_key"] or _slugify_title(title)
            qs = derive_patient_questions(title)
            merged[tkey] = TrendTopic(
                title=title,
                topic_key=tkey,
                icd10=d["icd10"],
                source_name="clinic_icd10",
                questions=qs,
                clinic_rank=d["clinic_rank"],
                subject_terms=[title],
            )

    fetched = list(trend_topics or [])
    if trend_urls:
        fetched.extend(
            fetch_daily_health_trends(
                trend_urls,
                fetcher=fetcher,
                allowlist_path=allowlist_path,
                max_items=max_trend_items if max_trend_items is not None else max_topics,
            )
        )

    for tr in fetched:
        qs = tr.questions or derive_patient_questions(tr.title)
        if tr.topic_key in merged:
            existing = merged[tr.topic_key]
            existing.questions = derive_patient_questions(
                existing.title, extra_questions=qs
            )
            if tr.source_url and not existing.source_url:
                existing.source_url = tr.source_url
                existing.source_name = f"{existing.source_name}+{tr.source_name}"
            # 合併雙方的關鍵詞與主題詞，覆蓋率比對才不會漏掉別名
            for kw in tr.keywords:
                if kw not in existing.keywords:
                    existing.keywords.append(kw)
            for st in tr.subject_terms:
                if st not in existing.subject_terms:
                    existing.subject_terms.append(st)
        else:
            merged[tr.topic_key] = TrendTopic(
                title=tr.title,
                topic_key=tr.topic_key,
                icd10=tr.icd10,
                source_name=tr.source_name,
                source_url=tr.source_url,
                questions=qs,
                clinic_rank=tr.clinic_rank,
                keywords=list(tr.keywords),
                subject_terms=list(tr.subject_terms),
            )

    # 排序後再截斷：原本依 dict 插入順序取前 N 題，來源固定時每晚會重複同一批，
    # 且沒有優先序（2026-12-12 agy D1c）。clinic_rank 小者優先，其次標題字典序。
    ordered = sorted(
        merged.values(),
        key=lambda t: (
            t.clinic_rank if t.clinic_rank is not None else 1 << 30,
            t.title,
            t.topic_key,
        ),
    )
    total_cap = max_topics + max_trend_items if max_trend_items is not None else max_topics
    return ordered[:total_cap]


def run_gap_check(
    conn: sqlite3.Connection,
    *,
    clinic_id: Optional[str] = None,
    aggregated_icd10: Optional[Sequence[dict[str, Any]]] = None,
    trend_topics: Optional[Sequence[TrendTopic]] = None,
    trend_urls: Sequence[str] = (),
    fetcher: Optional[Callable[[str], str]] = None,
    allowlist_path: Optional[Path | str] = None,
    llm_call: Optional[Callable[[str], str]] = None,
    dry_run: bool = False,
    max_topics: int = 10,
    max_trend_items: Optional[int] = None,
    write_partial: bool = False,
    max_pending_total: int = _DEFAULT_MAX_PENDING_TOTAL,
) -> GapCheckReport:
    """執行高頻診斷碼＋每日網路趨勢之覆蓋率檢查，並將缺漏寫入 pending 待審隊列。

    `write_partial=False`（預設）時，`partial`（已有內容）題目只出報表、不寫入待審，
    避免把已有內容的題目重複塞進隊列；`max_pending_total` 以 `faq_cache` 既有的
    general pending 列數為基準計算本次額度，超出部分不寫入並記於 `skipped_by_cap`。
    兩者皆為 2026-12-12 agy PLANCHECK D1 的要求。
    """
    checked_at = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    report = GapCheckReport(checked_at=checked_at, dry_run=dry_run)

    topics = _merge_clinic_and_trend_topics(
        conn,
        clinic_id=clinic_id,
        aggregated_icd10=aggregated_icd10,
        trend_topics=trend_topics,
        trend_urls=trend_urls,
        fetcher=fetcher,
        allowlist_path=allowlist_path,
        max_topics=max_topics,
        max_trend_items=max_trend_items,
    )
    report.total_topics = len(topics)

    pending_rows: list[dict[str, Any]] = []
    for topic in topics:
        item_rep = check_topic_coverage(conn, topic)
        report.items.append(item_rep)
        if item_rep.status == "covered":
            report.covered += 1
            continue
        if item_rep.status == "partial":
            report.partial += 1
        else:
            report.uncovered += 1
            if getattr(item_rep, "topic", ""):
                report.uncovered_topics.append(item_rep.topic)

        if dry_run or not item_rep.missing_questions:
            continue

        # partial 題目已有內容，預設不自動補題，只出報表（agy D1b）
        if item_rep.status == "partial" and not write_partial:
            report.skipped_partial_topics += 1
            continue

        if llm_call is not None:
            seed_topic = SeedTopic(
                topic_key=topic.topic_key,
                title=topic.title,
                category="general",
                clinic_id=None,
                keywords=(),
                always=False,
                tree_doc_id=None,
                questions=tuple(item_rep.missing_questions),
            )
            gen_res = generate_topic_faqs(conn, seed_topic, llm_call)
            for faq in gen_res.valid_faqs:
                faq["metadata"] = json.dumps(
                    {
                        "origin": "daily_icd_trend_gap_check",
                        "icd10": topic.icd10,
                        "clinic_rank": topic.clinic_rank,
                        "trend_source": topic.source_name,
                        "gap_status": item_rep.status,
                        "checked_at": checked_at,
                        "needs_answer": False,
                    },
                    ensure_ascii=False,
                )
                pending_rows.append(faq)
        else:
            for q in item_rep.missing_questions:
                pending_rows.append({
                    "clinic_id": None,
                    "topic_key": topic.topic_key,
                    "question": q,
                    "answer": _DEFAULT_PLACEHOLDER_ANSWER,
                    "category": "general",
                    "metadata": json.dumps(
                        {
                            "origin": "daily_icd_trend_gap_check",
                            "icd10": topic.icd10,
                            "clinic_rank": topic.clinic_rank,
                            "trend_source": topic.source_name,
                            "gap_status": item_rep.status,
                            "checked_at": checked_at,
                            "needs_answer": True,
                        },
                        ensure_ascii=False,
                    ),
                })

    if not dry_run and pending_rows:
        # 寫入前先查既有 pending 總量，套用額度上限（agy D1a）
        report.pending_existing = _count_pending_general(conn)
        report.pending_budget = max(0, max_pending_total - report.pending_existing)
        if len(pending_rows) > report.pending_budget:
            report.skipped_by_cap = len(pending_rows) - report.pending_budget
            pending_rows = pending_rows[: report.pending_budget]

    if not dry_run and pending_rows:
        inserted, updated, unchanged = upsert_faqs(
            conn, pending_rows, source_type="llm_generated"
        )
        report.inserted_pending = inserted
        report.updated_pending = updated
        report.unchanged = unchanged

    return report


def _count_pending_general(conn: sqlite3.Connection) -> int:
    """既有的 general 待審列數；無 review_status 欄位時回傳 0。"""
    if not _table_exists(conn, "faq_cache"):
        return 0
    cur = conn.cursor()
    cols = {r[1] for r in cur.execute("PRAGMA table_info(faq_cache)").fetchall()}
    if "review_status" not in cols:
        return 0
    return count_faq_rows(cur, "category = 'general' AND review_status = 'pending'")


def load_manifest_topics(
    manifest_paths: Sequence[Path | str],
    *,
    max_topics: Optional[int] = None,
) -> list[TrendTopic]:
    """從 visual manifest 載入題目，並把 keywords／alias／疾病名帶進 TrendTopic。

    `TrendTopic.keywords` 原本沒有任何程式路徑會填入，覆蓋率判定因此退化為僅靠標題
    （389 題中 uncovered 296 而非 270）。本載入器補上該路徑（2026-12-12 agy D4）。

    manifest 元素需含 `topic_key` 與 `title`（或 `disease_name`）；其餘欄位可缺。
    重複的 `topic_key` 以先出現者為準，並聯集其關鍵詞。
    """
    merged: dict[str, TrendTopic] = {}
    for raw_path in manifest_paths:
        path = Path(raw_path)
        if not path.is_file():
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        items = data if isinstance(data, list) else (data.get("items") or [])
        for item in items:
            if not isinstance(item, dict):
                continue
            topic_key = str(item.get("topic_key") or "").strip()
            title = str(item.get("title") or item.get("disease_name") or "").strip()
            if not topic_key or not title:
                continue
            kws = [
                str(k).strip()
                for k in list(item.get("keywords") or []) + list(item.get("alias") or [])
                if str(k).strip()
            ]
            subjects = [
                str(extra).strip()
                for extra in (item.get("disease_name"), item.get("clean_name"))
                if extra and str(extra).strip()
            ]
            kws.extend(subjects)
            if topic_key in merged:
                for kw in kws:
                    if kw not in merged[topic_key].keywords:
                        merged[topic_key].keywords.append(kw)
                for s in subjects:
                    if s not in merged[topic_key].subject_terms:
                        merged[topic_key].subject_terms.append(s)
                continue
            seen: set[str] = set()
            uniq = [k for k in kws if not (k in seen or seen.add(k))]
            merged[topic_key] = TrendTopic(
                title=title,
                topic_key=topic_key,
                icd10=item.get("icd10"),
                source_name="visual_manifest",
                keywords=uniq,
                subject_terms=subjects,
            )
    topics = list(merged.values())
    return topics[:max_topics] if max_topics is not None else topics
