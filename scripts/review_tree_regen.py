"""推理樹重建候選審核 CLI（Phase 70）。

子命令：list / show / approve / reject。核准與駁回的寫入邏輯只在
src/batch/tree_regen_queue.py 實作，本 CLI 與網頁 API 共用。

    python scripts/review_tree_regen.py --db clinic.db list --status pending
    python scripts/review_tree_regen.py --db clinic.db show 12
    REVIEW_PHYSICIAN=<醫師> python scripts/review_tree_regen.py --db clinic.db approve 12
    REVIEW_PHYSICIAN=<醫師> python scripts/review_tree_regen.py --db clinic.db reject 12 --reason "與指引不符"

注意：approve / reject 需要 REVIEW_PHYSICIAN；正式庫操作前請先確認已備份。
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sqlite3
import sys

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.batch.tree_regen_queue import (  # noqa: E402
    PROPOSAL_STATUSES,
    approve_tree_proposal,
    get_tree_proposal,
    list_tree_proposals,
    reject_tree_proposal,
)

DEFAULT_SNAPSHOT_DIR = PROJECT_ROOT / "logs" / "tree_regen_snapshots"


def _print_list(rows: list[dict]) -> None:
    if not rows:
        print("（無符合條件的候選）")
        return
    for r in rows:
        print(
            f"#{r['id']}\t{r['status']}\tdoc={r['doc_id']}\tclinic={r['clinic_id'] or '-'}"
            f"\tbase_v={r['base_content_version']}\treviewer={r['reviewer'] or '-'}\t{r['created_at']}"
        )


def _print_show(detail: dict) -> None:
    print(json.dumps({k: v for k, v in detail.items() if k != "diff"}, ensure_ascii=False, indent=2))
    print("--- 差異（現行 → 候選）---")
    for field, d in detail["diff"].items():
        if d["current"] == d["proposed"]:
            continue
        print(f"[{field}]")
        print(f"  現行：{d['current']}")
        print(f"  候選：{d['proposed']}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="推理樹重建候選審核（Phase 70）")
    parser.add_argument("--db", type=Path, required=True, help="資料庫路徑")
    parser.add_argument("--snapshot-dir", type=Path, default=DEFAULT_SNAPSHOT_DIR, help="核准前快照目錄")
    sub = parser.add_subparsers(dest="command", required=True)

    p_list = sub.add_parser("list", help="列出候選")
    p_list.add_argument("--status", default="pending", choices=PROPOSAL_STATUSES + ("all",))
    p_list.add_argument("--limit", type=int, default=50)
    p_list.add_argument("--offset", type=int, default=0)

    p_show = sub.add_parser("show", help="檢視單筆候選與差異")
    p_show.add_argument("id", type=int)

    p_app = sub.add_parser("approve", help="核准候選（需 REVIEW_PHYSICIAN）")
    p_app.add_argument("id", type=int)

    p_rej = sub.add_parser("reject", help="駁回候選（需 REVIEW_PHYSICIAN）")
    p_rej.add_argument("id", type=int)
    p_rej.add_argument("--reason", required=True, help="駁回原因（至少 4 字）")

    args = parser.parse_args(argv)
    if not args.db.exists():
        print(f"找不到資料庫：{args.db}", file=sys.stderr)
        return 2

    conn = sqlite3.connect(str(args.db))
    try:
        if args.command == "list":
            status = None if args.status == "all" else args.status
            _print_list(list_tree_proposals(conn, status=status, limit=args.limit, offset=args.offset))
            return 0
        if args.command == "show":
            _print_show(get_tree_proposal(conn, args.id))
            return 0
        if args.command == "approve":
            res = approve_tree_proposal(conn, args.id, snapshot_dir=args.snapshot_dir)
            print(f"approve #{args.id}: {res.status}" + (f" ({res.reason})" if res.reason else ""))
            return 0 if res.status == "approved" else 1
        if args.command == "reject":
            status = reject_tree_proposal(conn, args.id, reason=args.reason)
            print(f"reject #{args.id}: {status}")
            return 0 if status == "rejected" else 1
    except (RuntimeError, ValueError) as e:
        print(f"拒絕執行：{e}", file=sys.stderr)
        return 3
    finally:
        conn.close()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
