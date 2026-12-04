"""從 faq_cache（唯讀）重建 source_signals 表並輸出排名報表。"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from datetime import date
from pathlib import Path
from typing import Optional

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.scraper.source_signals import beta_score, label_from_faq_row

PROD_DB_PATH = PROJECT_ROOT / "clinic.db"


def _ensure_source_signals_table(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS source_signals (
            domain TEXT NOT NULL,
            page_type TEXT NOT NULL,
            topic_slug TEXT NOT NULL,
            approved INTEGER NOT NULL DEFAULT 0,
            rejected INTEGER NOT NULL DEFAULT 0,
            score REAL NOT NULL DEFAULT 0.5,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY (domain, page_type, topic_slug)
        )
        """
    )


def build_signals(
    *,
    read_db: Path,
    write_db: Path,
    report_dir: Path,
) -> dict[str, object]:
    """以 mode=ro 讀取 faq_cache，重建 write_db 的 source_signals 並輸出 JSON 報表。"""
    ro_conn = sqlite3.connect(f"file:{read_db}?mode=ro", uri=True, timeout=15)
    ro_conn.row_factory = sqlite3.Row
    try:
        rows = ro_conn.execute(
            """
            SELECT topic_key, question, review_status, metadata
            FROM faq_cache
            WHERE source_type = 'web_upload'
              AND review_status IN ('approved', 'rejected')
            """
        ).fetchall()
    finally:
        ro_conn.close()

    counts: dict[tuple[str, str, str], list[int]] = {}
    page_type_totals: dict[str, list[int]] = {}
    total_approved = 0
    total_rejected = 0

    for row in rows:
        row_dict = dict(row)
        key = label_from_faq_row(row_dict)
        bucket = counts.setdefault(key, [0, 0])
        pt_bucket = page_type_totals.setdefault(key[1], [0, 0])
        if row_dict["review_status"] == "approved":
            bucket[0] += 1
            pt_bucket[0] += 1
            total_approved += 1
        else:
            bucket[1] += 1
            pt_bucket[1] += 1
            total_rejected += 1

    priors = {
        pt: beta_score(app, rej)
        for pt, (app, rej) in page_type_totals.items()
    }

    wr_conn = sqlite3.connect(str(write_db), timeout=30)
    try:
        _ensure_source_signals_table(wr_conn)
        wr_conn.execute("DELETE FROM source_signals")
        records = []
        for (domain, page_type, topic_slug), (app, rej) in sorted(counts.items()):
            score = beta_score(app, rej, prior=priors.get(page_type, 0.5))
            wr_conn.execute(
                """
                INSERT INTO source_signals (domain, page_type, topic_slug, approved, rejected, score)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (domain, page_type, topic_slug, app, rej, score),
            )
            records.append(
                {
                    "domain": domain,
                    "page_type": page_type,
                    "topic_slug": topic_slug,
                    "approved": app,
                    "rejected": rej,
                    "score": round(score, 6),
                }
            )
        wr_conn.commit()
    finally:
        wr_conn.close()

    report_dir.mkdir(parents=True, exist_ok=True)
    today_str = date.today().isoformat()
    report_path = report_dir / f"source_signals_{today_str}.json"
    summary = {
        "date": today_str,
        "total_approved": total_approved,
        "total_rejected": total_rejected,
        "total_reviewed": total_approved + total_rejected,
        "buckets": len(records),
        "records": records,
    }
    report_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    summary["report_path"] = str(report_path)
    return summary


def main(argv: Optional[list[str]] = None) -> int:
    p = argparse.ArgumentParser(description="重建 source_signals 並輸出排名報表")
    p.add_argument("--db", type=str, default=str(PROD_DB_PATH), help="目標寫入 clinic.db 路徑")
    p.add_argument("--read-db", type=str, default="", help="唯讀來源 clinic.db（預設同 --db）")
    p.add_argument("--report-dir", type=str, default=str(PROJECT_ROOT / "logs" / "funnel"))
    p.add_argument("--allow-prod-db", action="store_true", help="允許寫入正式 clinic.db")
    args = p.parse_args(argv)

    write_db = Path(args.db).resolve()
    read_db = Path(args.read_db).resolve() if args.read_db else write_db
    if write_db == PROD_DB_PATH.resolve() and not args.allow_prod_db:
        print("拒絕寫入正式 clinic.db：請加上 --allow-prod-db 或指定複本 --db", file=sys.stderr)
        return 2

    summary = build_signals(
        read_db=read_db,
        write_db=write_db,
        report_dir=Path(args.report_dir),
    )
    print(json.dumps({k: v for k, v in summary.items() if k != "records"}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
