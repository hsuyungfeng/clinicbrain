"""建立 tree_regen_proposals 資料表（Phase 70，冪等）。

安全設計：
- 預設為 dry-run：只列出將執行的動作，不改任何檔案。
- 必須加 --confirm 才會執行；執行前先備份資料庫並記錄備份檔 SHA-256。
- 正式 clinic.db 的遷移必須經使用者明確確認後才可執行（見 Phase 70 規劃 4.1 節）。

用法：
    python scripts/migrate_tree_regen_proposals.py --db /path/to/clinic.db            # dry-run
    python scripts/migrate_tree_regen_proposals.py --db /path/to/clinic.db --confirm  # 執行
"""

from __future__ import annotations

import argparse
from datetime import datetime
import hashlib
from pathlib import Path
import shutil
import sqlite3
import sys

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.batch.tree_regen_queue import ensure_tree_regen_schema, tree_regen_table_exists  # noqa: E402


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--db", required=True, type=Path, help="資料庫路徑（正式庫需經使用者確認）")
    parser.add_argument("--confirm", action="store_true", help="確認執行；未加本參數則只做 dry-run")
    args = parser.parse_args(argv)

    db_path: Path = args.db
    if not db_path.exists():
        print(f"找不到資料庫：{db_path}")
        return 2

    with sqlite3.connect(f"file:{db_path}?mode=ro", uri=True) as ro:
        exists = tree_regen_table_exists(ro)
    print(f"資料庫：{db_path}")
    print(f"tree_regen_proposals 目前{'已存在（將略過建立）' if exists else '不存在（將建立）'}")

    if not args.confirm:
        print("dry-run：未加 --confirm，未做任何變更。")
        return 0

    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    backup = db_path.with_name(f"{db_path.name}.bak-{stamp}")
    shutil.copy2(db_path, backup)
    print(f"已備份：{backup}")
    print(f"備份 SHA-256：{_sha256(backup)}")

    conn = sqlite3.connect(str(db_path))
    try:
        ensure_tree_regen_schema(conn)
        conn.commit()
        rows = conn.execute("SELECT COUNT(*) FROM page_index_trees").fetchone()[0]
    finally:
        conn.close()
    print(f"遷移完成。page_index_trees 列數：{rows}（應與備份前一致）")
    print(f"回復方式：以 {backup} 覆寫 {db_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
