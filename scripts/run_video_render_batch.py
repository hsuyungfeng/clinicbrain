"""排程用動畫渲染批次：渲染已核准視覺資產（限量），正式庫需明確授權。"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.visual.video_queue import batch_render_queue, consume_render_queue  # noqa: E402

PROD_DB_PATH = PROJECT_ROOT / "clinic.db"


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="批次渲染已核准衛教動畫")
    p.add_argument("--db", default=str(PROD_DB_PATH))
    p.add_argument("--limit", type=int, default=5)
    p.add_argument("--aspect", choices=["landscape", "portrait", "both"], default="landscape")
    p.add_argument("--out-dir", default=None)
    p.add_argument("--source", choices=["queue", "assets"], default="queue")
    p.add_argument("--allow-prod-db", action="store_true")
    args = p.parse_args(argv)

    db_path = Path(args.db).resolve()
    if db_path == PROD_DB_PATH.resolve() and not args.allow_prod_db:
        print("拒絕寫入正式 clinic.db：請加上 --allow-prod-db", file=sys.stderr)
        return 2

    out_dir = Path(args.out_dir) if args.out_dir else None
    conn = sqlite3.connect(str(db_path), timeout=60)
    try:
        if args.source == "queue":
            result = consume_render_queue(conn, output_dir=out_dir, limit=args.limit, aspect=args.aspect)
        else:
            result = batch_render_queue(conn, output_dir=out_dir, limit=args.limit, aspect=args.aspect)
    finally:
        conn.close()
    summary = {k: v for k, v in result.items() if k != "details"}
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 1 if result.get("failed", 0) else 0


if __name__ == "__main__":
    raise SystemExit(main())
