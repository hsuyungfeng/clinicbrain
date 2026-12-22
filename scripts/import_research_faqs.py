#!/usr/bin/env python3
"""Phase 78 匯入器：將白話 Research FAQ JSON 匯入 faq_cache（唯一寫入路徑 faq_writer.upsert_faqs）。

原則：
- 放在 scripts/（不在 src/research/ 內，該目錄有「禁止寫入」測試）。
- 唯一寫入路徑：faq_writer.upsert_faqs(source_type='llm_generated', source_url=...)。
- category='general'、clinic_id=NULL；metadata={source_kind:'research', sources:[...], flags:[...]}。
- 同 (clinic_id, topic_key, question) 已存在就跳過，避免覆寫或將已核准列打回 pending。
- D3 安全護欄：若項目包含未經審閱的 proposed / proposed_warning 欄位
  （或 warning_status == 'proposed' / warning_reviewed is False），一律拒絕匯入。
- 預設 dry-run（零寫入）；加 --apply 才寫入；加 --approve 另走
  set_review_status(..., enforce_general_warning=True)，且必須設定 REVIEW_PHYSICIAN 環境變數。
"""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.pageindex.faq_review import REVIEW_APPROVED, find_faq_id, set_review_status
from src.pageindex.faq_writer import upsert_faqs


def _has_unreviewed_proposed_warning(item: dict[str, Any]) -> str | None:
    """D3 護欄：若就醫警訊仍在 proposed／未審閱狀態，回傳拒絕原因。"""
    if item.get("warning_reviewed") is False:
        return "就醫警訊尚未審閱（warning_reviewed=false）"
    if str(item.get("warning_status") or "").strip().lower() == "proposed":
        return "就醫警訊仍為 proposed 狀態，未經醫師審閱"
    if item.get("proposed") not in (None, "", []):
        return "包含未經審閱之 proposed 欄位"
    if item.get("proposed_warning") not in (None, "", []):
        return "包含未經審閱之 proposed_warning 欄位"
    return None


def _extract_sources(item: dict[str, Any]) -> list[dict[str, Any]]:
    meta = item.get("metadata") if isinstance(item.get("metadata"), dict) else {}
    raw_sources = meta.get("sources") or item.get("sources") or []
    sources: list[dict[str, Any]] = []
    for src in raw_sources:
        if not isinstance(src, dict):
            continue
        url = str(src.get("url") or "").strip()
        if not url.startswith("https://"):
            continue
        sources.append(
            {
                "url": url,
                "title": str(src.get("title") or "").strip(),
                "published_date": str(src.get("published_date") or "").strip(),
                "evidence_level": str(src.get("evidence_level") or "").strip(),
            }
        )
    return sources


def _row_exists(
    conn: sqlite3.Connection,
    clinic_id: str | None,
    topic_key: str | None,
    question: str,
) -> int | None:
    # 改用 faq_review.find_faq_id（讀取白名單內），不在本腳本直接查 faq_cache
    return find_faq_id(conn, clinic_id, topic_key, question, "llm_generated")


def import_research_faqs(
    conn: sqlite3.Connection,
    items: list[dict[str, Any]],
    *,
    apply: bool = False,
    approve: bool = False,
    reviewer: str | None = None,
) -> dict[str, Any]:
    """匯入 Research FAQ 至資料庫（預設 dry-run）。"""
    if approve and apply:
        reviewer_name = (reviewer or os.getenv("REVIEW_PHYSICIAN") or "").strip()
        if not reviewer_name:
            raise ValueError("使用 --approve 時必須設定環境變數 REVIEW_PHYSICIAN")
    else:
        reviewer_name = (reviewer or os.getenv("REVIEW_PHYSICIAN") or "").strip()

    report: dict[str, Any] = {
        "dry_run": not apply,
        "inserted": 0,
        "skipped_existing": 0,
        "rejected": [],
        "approved": 0,
        "approve_skipped": [],
    }

    inserted_ids: list[int] = []

    pending_ids: list[int] = []

    for idx, item in enumerate(items):
        if not isinstance(item, dict):
            report["rejected"].append({"index": idx, "reason": "項目非 dict 格式"})
            continue

        question = str(item.get("question") or "").strip()
        answer = str(item.get("answer") or "").strip()
        topic_key = str(item.get("topic_key") or "").strip() or None

        if not question or not answer:
            report["rejected"].append({"index": idx, "question": question, "reason": "question 或 answer 為空"})
            continue

        proposed_err = _has_unreviewed_proposed_warning(item)
        if proposed_err:
            report["rejected"].append({"index": idx, "question": question, "reason": proposed_err})
            continue

        sources = _extract_sources(item)
        if not sources:
            report["rejected"].append(
                {"index": idx, "question": question, "reason": "缺少有效的 https 來源網址"}
            )
            continue

        existing_id = _row_exists(conn, None, topic_key, question)
        if existing_id is not None:
            report["skipped_existing"] += 1
            # 上次匯入中斷時可能留下 pending 列：仍可由本次 --approve 補核准（不動已核准列）
            pending_ids.append(existing_id)
            continue

        if not apply:
            report["inserted"] += 1
            continue

        meta_in = item.get("metadata") if isinstance(item.get("metadata"), dict) else {}
        metadata = {
            "source_kind": "research",
            "sources": sources,
            "flags": list(meta_in.get("flags") or item.get("flags") or []),
        }
        primary_url = sources[0]["url"]
        faq_row = {
            "clinic_id": None,
            "topic_key": topic_key,
            "category": "general",
            "question": question,
            "answer": answer,
            "metadata": json.dumps(metadata, ensure_ascii=False),
        }
        upsert_faqs(conn, [faq_row], source_type="llm_generated", source_url=primary_url)
        new_id = _row_exists(conn, None, topic_key, question)
        if new_id is not None:
            inserted_ids.append(new_id)
        report["inserted"] += 1

    if apply and approve and (inserted_ids or pending_ids):
        res = set_review_status(
            conn,
            inserted_ids + pending_ids,
            REVIEW_APPROVED,
            enforce_general_warning=True,
        )
        report["approved"] = len(res.changed)
        report["approve_skipped"] = list(res.skipped)

    return report


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="匯入 Research FAQ JSON 至 faq_cache（預設 dry-run）")
    parser.add_argument("--input", required=True, help="FAQ JSON 檔案路徑（支援 list 或含 faqs 鍵之 dict）")
    parser.add_argument("--db", required=True, help="SQLite 資料庫路徑")
    parser.add_argument("--apply", action="store_true", default=False, help="實際寫入資料庫（未加則 dry-run）")
    parser.add_argument(
        "--approve",
        action="store_true",
        default=False,
        help="寫入後立即走 set_review_status 核准（需 REVIEW_PHYSICIAN）",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    raw = json.loads(Path(args.input).read_text(encoding="utf-8"))
    if isinstance(raw, list):
        items = raw
    elif isinstance(raw, dict) and isinstance(raw.get("faqs"), list):
        items = raw["faqs"]
    else:
        print("錯誤：輸入 JSON 必須是陣列或包含 faqs 陣列的物件", file=sys.stderr)
        return 2

    conn = sqlite3.connect(args.db)
    try:
        report = import_research_faqs(conn, items, apply=args.apply, approve=args.approve)
        if args.apply:
            conn.commit()
    finally:
        conn.close()

    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
