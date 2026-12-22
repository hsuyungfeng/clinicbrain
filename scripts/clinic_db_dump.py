"""clinic.db 與 SQL 匯出檔之間的轉換（版控以 SQL 為準，二進位資料庫不進版控）。

用法：
    python scripts/clinic_db_dump.py export [--db clinic.db] [--out db/clinic_dump.sql]
    python scripts/clinic_db_dump.py restore [--dump db/clinic_dump.sql] [--out clinic.db] [--confirm-prod-backup]

匯出內容：基底表與資料、FTS5 虛擬表（external-content 的索引於還原時重建；contentful 的資料列直接保存）、
索引、視圖、觸發器，以及 AUTOINCREMENT 的 sqlite_sequence 計數器。匯出在單一讀取交易內完成。

還原覆寫既有檔案前一律先備份為 <檔名>.bak-<時間>；覆寫預設的 clinic.db 另需 --confirm-prod-backup。
"""

from __future__ import annotations

import argparse
import math
import os
import re
import shutil
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB = PROJECT_ROOT / "clinic.db"
DEFAULT_DUMP = PROJECT_ROOT / "db" / "clinic_dump.sql"

_EXTERNAL_CONTENT = re.compile(r"content\s*=\s*'[^']+'", re.IGNORECASE)
_SHADOW_SUFFIXES = ("data", "idx", "docsize", "config", "content")


def _quote(value) -> str:
    if value is None:
        return "NULL"
    if isinstance(value, bytes):
        return "X'" + value.hex() + "'"
    if isinstance(value, float):
        if math.isnan(value):
            return "NULL"
        if math.isinf(value):
            return "9e999" if value > 0 else "-9e999"
        return repr(value)
    if isinstance(value, int):
        return str(value)
    return "'" + str(value).replace("'", "''") + "'"


def _open_readonly(db_path: Path) -> sqlite3.Connection:
    # as_uri() 會正確編碼路徑中的 ? # % 等字元，避免被 SQLite 當成 URI 語法解讀
    uri = db_path.resolve().as_uri() + "?mode=ro"
    return sqlite3.connect(uri, uri=True, isolation_level=None)


def _classify(conn: sqlite3.Connection):
    rows = conn.execute("SELECT type, name, tbl_name, sql FROM sqlite_master").fetchall()
    virtual = {n for t, n, _, s in rows if t == "table" and s and s.upper().startswith("CREATE VIRTUAL TABLE")}
    shadow = {f"{v}_{suf}" for v in virtual for suf in _SHADOW_SUFFIXES}
    reserved = virtual | shadow

    tables = sorted(
        (n, s) for t, n, _, s in rows
        if t == "table" and s and n not in reserved and not n.startswith("sqlite_")
    )
    fts = sorted((n, s) for t, n, _, s in rows if t == "table" and n in virtual)
    indexes = sorted(
        (n, s) for t, n, tbl, s in rows
        if t == "index" and s and not n.startswith("sqlite_") and tbl not in reserved
    )
    views = sorted((n, s) for t, n, _, s in rows if t == "view" and s)
    triggers = sorted((n, s) for t, n, _, s in rows if t == "trigger" and s)
    contentful = [n for n, s in fts if not _EXTERNAL_CONTENT.search(s)]
    return tables, fts, contentful, indexes, views, triggers


def export_dump(db_path: Path, out_path: Path) -> None:
    conn = _open_readonly(db_path)
    try:
        conn.execute("BEGIN")  # 單一讀取交易：所有表讀到同一時間點的快照
        tables, fts, contentful, indexes, views, triggers = _classify(conn)
        lines = [
            "-- clinic.db SQL 匯出（由 scripts/clinic_db_dump.py 產生，請勿手動編輯）",
            "BEGIN TRANSACTION;",
        ]
        for name, sql in tables:
            lines.append(sql + ";")
            for row in conn.execute(f'SELECT * FROM "{name}" ORDER BY rowid'):
                lines.append(f'INSERT INTO "{name}" VALUES(' + ",".join(_quote(v) for v in row) + ");")
        for _, sql in fts:
            lines.append(sql + ";")
        for name in contentful:
            cols = [r[1] for r in conn.execute(f'PRAGMA table_info("{name}")')]
            col_list = ",".join(f'"{c}"' for c in cols)
            for row in conn.execute(f'SELECT rowid, {col_list} FROM "{name}" ORDER BY rowid'):
                lines.append(f'INSERT INTO "{name}"(rowid,{col_list}) VALUES(' + ",".join(_quote(v) for v in row) + ");")
        if conn.execute("SELECT 1 FROM sqlite_master WHERE name='sqlite_sequence'").fetchone():
            for name, seq in conn.execute("SELECT name, seq FROM sqlite_sequence ORDER BY name").fetchall():
                lines.append(f"DELETE FROM sqlite_sequence WHERE name={_quote(name)};")
                lines.append(f"INSERT INTO sqlite_sequence(name,seq) VALUES({_quote(name)},{_quote(seq)});")
        for _, sql in indexes:
            lines.append(sql + ";")
        for _, sql in views:
            lines.append(sql + ";")
        for _, sql in triggers:
            lines.append(sql + ";")
        lines.append("COMMIT;")
        conn.execute("COMMIT")
    except Exception:
        conn.execute("ROLLBACK")
        raise
    finally:
        conn.close()

    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_path.with_name(out_path.name + ".tmp")
    try:
        # newline="" 保留字串值中的 \r\n，避免寫入與讀取時被通用換行改寫
        with open(tmp, "w", encoding="utf-8", newline="") as f:
            f.write("\n".join(lines) + "\n")
        os.replace(tmp, out_path)
    except Exception:
        tmp.unlink(missing_ok=True)
        raise


def export_default_dump(db_path: Path) -> int:
    """僅當寫入的是預設 clinic.db 時更新匯出檔；其他資料庫（複本、測試庫）不處理。"""
    if db_path.resolve() != DEFAULT_DB.resolve():
        return 0
    try:
        export_dump(db_path, DEFAULT_DUMP)
    except Exception as exc:
        sys.stderr.write(f"clinic.db SQL 匯出失敗：{type(exc).__name__}\n")
        return 1
    print(f"clinic.db SQL 匯出完成：{DEFAULT_DUMP}")
    return 0


def restore_dump(dump_path: Path, out_path: Path) -> None:
    with open(dump_path, encoding="utf-8", newline="") as f:
        script = f.read()
    tmp = out_path.with_name(out_path.name + ".restore")
    tmp.unlink(missing_ok=True)
    conn = sqlite3.connect(tmp)
    try:
        conn.executescript(script)
        for name, sql in conn.execute(
            "SELECT name, sql FROM sqlite_master WHERE type='table' AND sql LIKE 'CREATE VIRTUAL TABLE%'"
        ).fetchall():
            if _EXTERNAL_CONTENT.search(sql):
                conn.execute(f"INSERT INTO \"{name}\"(\"{name}\") VALUES('rebuild')")
        conn.commit()
        integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
    except Exception:
        conn.close()
        tmp.unlink(missing_ok=True)
        raise
    conn.close()
    if integrity != "ok":
        tmp.unlink(missing_ok=True)
        raise RuntimeError(f"integrity_check 失敗：{integrity}")
    if out_path.exists():
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        shutil.copy2(out_path, out_path.with_name(f"{out_path.name}.bak-{stamp}"))
    os.replace(tmp, out_path)


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    p_exp = sub.add_parser("export")
    p_exp.add_argument("--db", type=Path, default=DEFAULT_DB)
    p_exp.add_argument("--out", type=Path, default=DEFAULT_DUMP)
    p_res = sub.add_parser("restore")
    p_res.add_argument("--dump", type=Path, default=DEFAULT_DUMP)
    p_res.add_argument("--out", type=Path, default=DEFAULT_DB)
    p_res.add_argument(
        "--confirm-prod-backup",
        action="store_true",
        help="允許覆寫預設 clinic.db（覆寫前會先備份既有檔案）",
    )
    args = parser.parse_args(argv)
    try:
        if args.cmd == "export":
            export_dump(args.db, args.out)
            return 0
        if args.out.resolve() == DEFAULT_DB.resolve() and not args.confirm_prod_backup:
            sys.stderr.write("拒絕覆寫正式 clinic.db：請加上 --confirm-prod-backup（覆寫前會先備份）\n")
            return 2
        restore_dump(args.dump, args.out)
        return 0
    except Exception as exc:
        sys.stderr.write(f"失敗：{type(exc).__name__}: {exc}\n")
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
