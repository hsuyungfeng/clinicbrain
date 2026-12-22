#!/usr/bin/env python3
"""Phase 77：對指定主題做醫療版遞迴研究，輸出證據包（Markdown + JSON），絕不寫入資料庫。

範例：
  .venv/bin/python scripts/run_topic_research.py --topic 粉瘤 --topic-en "epidermoid cyst" --db clinic.db
  .venv/bin/python scripts/run_topic_research.py --topics-file data/research/phase1_topics.example.json --db clinic.db

--db 只用唯讀連線查詢現有已核准 FAQ 做比對；不給 --db 就不比對。
結束碼：0 完成；2 參數錯誤；3 本機 LLM 無法使用；4 夜間批次執行中。
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.research.allowlist import DEFAULT_RESEARCH_ALLOWLIST, ResearchAllowlist  # noqa: E402
from src.research.context import ResearchContext  # noqa: E402
from src.research.evidence_pack import build_pack, compare_with_faqs, write_pack  # noqa: E402
from src.research.existing_faq import find_approved_faqs, open_readonly  # noqa: E402
from src.research.llm import LLMCall, default_llm_call, log  # noqa: E402
from src.research.models import ResearchBudget  # noqa: E402
from src.research.population import PopulationFilter  # noqa: E402
from src.research.providers import FirecrawlSiteSearchProvider, MedlinePlusProvider, PubMedProvider  # noqa: E402
from src.research.recurse import run_topic_research  # noqa: E402

PROVIDER_NAMES = ("pubmed", "medlineplus")


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="醫療版遞迴研究：產生證據包供醫師判讀（不寫入資料庫）")
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--topic", help="中文主題，例如：粉瘤")
    g.add_argument("--topics-file", help='JSON 檔：[{"topic": "粉瘤", "topic_en": "epidermoid cyst", "keywords": ["表皮囊腫"]}]')
    p.add_argument("--topic-en", default="", help="英文主題（建議提供，PubMed 用）")
    p.add_argument("--keywords", nargs="*", default=[], help="比對現有 FAQ 時額外使用的關鍵字")
    p.add_argument("--include-terms", nargs="*", default=[], help="目標族群：來源題名／摘要須含其中一詞（PubMed 與萃取都套用）")
    p.add_argument("--exclude-terms", nargs="*", default=[], help="非目標族群：來源或萃取說法含任一詞即排除")
    p.add_argument("--breadth", type=int, default=3)
    p.add_argument("--depth", type=int, default=2)
    p.add_argument("--max-llm-calls", type=int, default=24)
    p.add_argument("--max-sources", type=int, default=30)
    p.add_argument("--time-budget", type=float, default=2700.0, help="每題秒數上限")
    p.add_argument("--page-chars", type=int, default=12000, help="每個來源送進 LLM 的最多字元數")
    p.add_argument("--results-per-provider", type=int, default=3)
    p.add_argument("--providers", default="pubmed,medlineplus", help="逗號分隔：pubmed,medlineplus")
    p.add_argument("--recent-years", type=int, default=5, help="PubMed 只取近 N 年（0 表示不限）")
    p.add_argument("--all-evidence-types", action="store_true", help="PubMed 不限指引／系統性回顧／RCT")
    p.add_argument("--scrape-pages", action="store_true", help="MedlinePlus 改用本機 Firecrawl 抓全文（預設只用摘要）")
    p.add_argument("--firecrawl-search", action="store_true", help="啟用本機 Firecrawl /v1/search 搜尋 NHS 與健康九九+（需已設定搜尋引擎）")
    p.add_argument("--firecrawl-url", default="http://127.0.0.1:3002")
    p.add_argument("--allowlist", default=str(DEFAULT_RESEARCH_ALLOWLIST))
    p.add_argument("--db", default="", help="唯讀比對現有已核准 FAQ（例如 clinic.db 或其複本）")
    p.add_argument("--out", default=str(ROOT_DIR / "reports" / "research"))
    p.add_argument("--dry-run", action="store_true", help="相容旗標：本工具永遠不寫入資料庫")
    return p


def load_topics(args: argparse.Namespace) -> list[dict]:
    if args.topic:
        population = {"include": list(args.include_terms), "exclude": list(args.exclude_terms)}
        return [
            {"topic": args.topic, "topic_en": args.topic_en, "keywords": list(args.keywords), "population": population}
        ]
    data = json.loads(Path(args.topics_file).read_text(encoding="utf-8"))
    if not isinstance(data, list) or not all(isinstance(t, dict) and t.get("topic") for t in data):
        raise ValueError("topics-file 必須是含 topic 欄位的物件陣列")
    return [
        {
            "topic": t["topic"],
            "topic_en": t.get("topic_en", ""),
            "keywords": list(t.get("keywords") or []),
            "population": t.get("population") or {},
        }
        for t in data
    ]


def build_providers(args: argparse.Namespace, allowlist: ResearchAllowlist) -> list:
    names = [n.strip() for n in args.providers.split(",") if n.strip()]
    bad = [n for n in names if n not in PROVIDER_NAMES]
    if bad:
        raise ValueError(f"未知的來源：{bad}，可用：{PROVIDER_NAMES}")
    providers: list = []
    if "pubmed" in names:
        providers.append(PubMedProvider(allowlist, recent_years=args.recent_years, evidence_filter=not args.all_evidence_types))
    if "medlineplus" in names:
        scrape = None
        if args.scrape_pages:
            from src.visual.firecrawl_grounding import scrape_authoritative_markdown

            def scrape(url: str) -> dict:
                return scrape_authoritative_markdown(url, base_url=args.firecrawl_url, allowlist_path=args.allowlist)

        providers.append(MedlinePlusProvider(allowlist, scrape_page=scrape, max_chars=args.page_chars))
    if args.firecrawl_search:
        providers.append(FirecrawlSiteSearchProvider(allowlist, base_url=args.firecrawl_url, max_chars=args.page_chars))
    return providers


def research_one(
    topic: dict,
    args: argparse.Namespace,
    *,
    llm_call: LLMCall,
    allowlist: ResearchAllowlist,
    providers: list,
    db_path: str,
    model_id: str = "",
) -> tuple[Path, Path, dict]:
    budget = ResearchBudget(
        time_budget_seconds=args.time_budget,
        max_llm_calls=args.max_llm_calls,
        max_sources=args.max_sources,
        page_chars=args.page_chars,
        reserve_llm_calls=1 if db_path else 0,
    )
    ctx = ResearchContext(
        llm_call=llm_call,
        providers=providers,
        allowlist=allowlist,
        budget=budget,
        results_per_provider=args.results_per_provider,
        population=PopulationFilter.from_dict(topic.get("population")),
    )
    log(f"[research] 開始：{topic['topic']}（{topic.get('topic_en') or '無英文'}）")
    result = run_topic_research(ctx, topic=topic["topic"], topic_en=topic.get("topic_en", ""), breadth=args.breadth, depth=args.depth)

    faqs: list[dict] = []
    suggestions: list[str] = []
    if db_path:
        conn = open_readonly(db_path)
        try:
            faqs = find_approved_faqs(conn, [topic["topic"], *topic.get("keywords", [])])
        finally:
            conn.close()
        suggestions = compare_with_faqs(ctx, topic["topic"], result.learnings, faqs)

    params = {
        "breadth": args.breadth,
        "depth": args.depth,
        "providers": [p.name for p in providers],
        "recent_years": args.recent_years,
        "evidence_filter": not args.all_evidence_types,
        "max_llm_calls": args.max_llm_calls,
        "max_sources": args.max_sources,
        "time_budget_seconds": args.time_budget,
        "page_chars": args.page_chars,
        "population": topic.get("population") or {},
    }
    pack = build_pack(ctx, result, faqs=faqs, suggested_questions=suggestions, params=params, model_id=model_id)
    md_path, json_path = write_pack(pack, args.out)
    log(f"[research] 完成：{topic['topic']} → {md_path}（{len(pack['learnings'])} 條，{pack['run']['stop_reason']}）")
    return md_path, json_path, pack


def main(argv: list[str] | None = None, *, llm_call: LLMCall | None = None, providers: list | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        topics = load_topics(args)
        allowlist = ResearchAllowlist(args.allowlist)
        provs = providers if providers is not None else build_providers(args, allowlist)
    except Exception as e:
        log(f"[research] 參數錯誤：{e}")
        return 2

    db_path = args.db.strip()
    if db_path:
        if not Path(db_path).is_file():
            log(f"[research] 找不到資料庫：{db_path}")
            return 2
        try:
            from src.pageindex.llm_lock import nightly_batch_running

            if nightly_batch_running(db_path):
                log("[research] 夜間批次執行中，避免搶 GPU，請稍後再跑")
                return 4
        except Exception:
            pass

    call = llm_call
    model_id = ""
    if call is None:
        try:
            from src.pageindex.llm_client import check_llm_health

            model_id = str(check_llm_health(timeout=5) or "")  # 成功時回傳模型 ID
        except Exception as e:
            log(f"[research] 本機 LLM 無法使用：{e}")
            return 3
        call = default_llm_call

    summary = []
    for t in topics:
        md_path, _json_path, pack = research_one(
            t, args, llm_call=call, allowlist=allowlist, providers=provs, db_path=db_path, model_id=model_id
        )
        summary.append((t["topic"], len(pack["learnings"]), pack["run"]["elapsed_seconds"], str(md_path)))
    log("[research] 全部完成：")
    for topic, n, secs, path in summary:
        log(f"  - {topic}：{n} 條，{secs} 秒，{path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
