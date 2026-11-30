#!/usr/bin/env python3
"""Phase 63 群 A：入庫回復工具。

兩種模式：
- per-row（預設，較安全）：依備份的 old_edu/<topic>.json 逐列還原 edu_json / edu_updated_at。
- full：以 clinic.db.bak 整庫覆蓋還原（需 --confirm-full）。

用法：
  python scripts/rollback_nhi_edu_ingest.py --backup-dir data/icd10/_nhi_edu_ingest_backup/<ts>
  python scripts/rollback_nhi_edu_ingest.py --backup-dir <dir> --mode full --confirm-full
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil
import sqlite3
import sys
from typing import List, Optional

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CLINIC_DB = PROJECT_ROOT / "clinic.db"


def rollback_per_row(db_path: Path, backup_dir: Path, topics: Optional[set]) -> int:
    old_edu_dir = backup_dir / "old_edu"
    if not old_edu_dir.is_dir():
        print(f"[ERR] 找不到 {old_edu_dir}", file=sys.stderr)
        return 2
    files = sorted(old_edu_dir.glob("*.json"))
    if topics:
        files = [f for f in files if f.stem in topics]
    conn = sqlite3.connect(db_path)
    restored = 0
    try:
        conn.execute("BEGIN")
        for f in files:
            payload = json.loads(f.read_text(encoding="utf-8"))
            tk = payload["topic_key"]
            cur = conn.execute(
                "UPDATE visual_assets SET edu_json=?, edu_updated_at=? WHERE topic_key=?",
                (payload.get("edu_json"), payload.get("edu_updated_at"), tk),
            )
            if cur.rowcount == 1:
                restored += 1
            else:
                print(f"[WARN] {tk} rowcount={cur.rowcount}", file=sys.stderr)
        conn.execute("COMMIT")
    except sqlite3.Error as exc:
        conn.execute("ROLLBACK")
        print(f"[FAIL] 回復失敗，已 rollback：{exc}", file=sys.stderr)
        return 1
    finally:
        conn.close()
    print(f"[OK] 逐列還原 {restored}/{len(files)} 支 edu_json")
    return 0


def rollback_full(db_path: Path, backup_dir: Path, confirm: bool) -> int:
    db_bak = backup_dir / "clinic.db.bak"
    if not db_bak.exists():
        print(f"[ERR] 找不到 {db_bak}", file=sys.stderr)
        return 2
    if not confirm:
        print("[ERR] 整庫還原需 --confirm-full（會覆蓋現有 clinic.db）", file=sys.stderr)
        return 2
    shutil.copy2(db_bak, db_path)
    print(f"[OK] 已以 {db_bak} 整庫覆蓋還原 {db_path}")
    return 0


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Phase 63 入庫回復")
    p.add_argument("--backup-dir", type=Path, required=True)
    p.add_argument("--db", type=Path, default=DEFAULT_CLINIC_DB)
    p.add_argument("--mode", choices=["per-row", "full"], default="per-row")
    p.add_argument("--topics", type=str, default=None, help="僅還原這些 topic_key（逗號分隔）")
    p.add_argument("--confirm-full", action="store_true")
    return p.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(argv)
    if not args.db.exists():
        print(f"[ERR] DB 不存在：{args.db}", file=sys.stderr)
        return 2
    if not args.backup_dir.is_dir():
        print(f"[ERR] 備份目錄不存在：{args.backup_dir}", file=sys.stderr)
        return 2
    if args.mode == "full":
        return rollback_full(args.db, args.backup_dir, args.confirm_full)
    topics = {t.strip() for t in args.topics.split(",")} if args.topics else None
    return rollback_per_row(args.db, args.backup_dir, topics)


if __name__ == "__main__":
    raise SystemExit(main())
