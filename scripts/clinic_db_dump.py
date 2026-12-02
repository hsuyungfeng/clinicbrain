"""clinic.db 與 SQL 匯出檔之間的轉換（版控以 SQL 為準，二進位資料庫不進版控）。

用法：
    python scripts/clinic_db_dump.py export [--db clinic.db] [--out db/clinic_dump.sql]
    python scripts/clinic_db_dump.py restore [--dump db/clinic_dump.sql] [--out clinic.db]

FTS5 虛擬表不寫入匯出檔：其定義與索引於還原時由基底表重建（external-content 模式）。
"""

from __future__ import annotations

import argparse
import os
import re
import sqlite3
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB = PROJECT_ROOT / "clinic.db"
DEFAULT_DUMP = PROJECT_ROOT / "db" / "clinic_dump.sql"


def _quote(value) -> str:
    if value is None:
        return "NULL"
    if isinstance(value, bytes):
        return "X'" + value.hex() + "'"
    if isinstance(value, (int, float)):
        return repr(value)
    return "'" + str(value).replace("'", "''") + "'"


_EXTERNAL_CONTENT = re.compile(r"content\s*=\s*'[^']+'", re.IGNORECASE)


def _base_tables(conn: sqlite3.Connection) -> tuple[list[tuple[str, str]], list[tuple[str, str]], list[str]]:
    rows = conn.execute(
        "SELECT name, sql FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
    ).fetchall()
    virtual = {n: s for n, s in rows if s and s.upper().startswith("CREATE VIRTUAL TABLE")}
    shadow = {f"{f}_{suffix}" for f in virtual for suffix in ("data", "idx", "docsize", "config", "content")}
    base = [(n, s) for n, s in rows if n not in virtual and n not in shadow and s]
    fts_ddl = [(n, s) for n, s in virtual.items()]
    contentful = [n for n, s in virtual.items() if not _EXTERNAL_CONTENT.search(s)]
    return base, fts_ddl, contentful


def export_dump(db_path: Path, out_path: Path) -> None:
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    base, fts_ddl, contentful = _base_tables(conn)
    lines = ["-- clinic.db SQL 匯出（由 scripts/clinic_db_dump.py 產生，請勿手動編輯）", "BEGIN TRANSACTION;"]
    for name, sql in base:
        lines.append(sql + ";")
        for row in conn.execute(f'SELECT * FROM "{name}" ORDER BY rowid'):
            lines.append(f'INSERT INTO "{name}" VALUES(' + ",".join(_quote(v) for v in row) + ");")
    for name, sql in fts_ddl:
        lines.append(sql + ";")
    for name in contentful:
        cols = [r[1] for r in conn.execute(f'PRAGMA table_info("{name}")')]
        col_list = ",".join(f'"{c}"' for c in cols)
        for row in conn.execute(f'SELECT rowid, {col_list} FROM "{name}" ORDER BY rowid'):
            lines.append(f'INSERT INTO "{name}"(rowid,{col_list}) VALUES(' + ",".join(_quote(v) for v in row) + ");")
    for (sql,) in conn.execute("SELECT sql FROM sqlite_master WHERE type='trigger' AND sql IS NOT NULL ORDER BY name"):
        lines.append(sql + ";")
    lines.append("COMMIT;")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_path.with_suffix(out_path.suffix + ".tmp")
    tmp.write_text("\n".join(lines) + "\n", encoding="utf-8")
    os.replace(tmp, out_path)
    conn.close()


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
    tmp = out_path.with_suffix(out_path.suffix + ".restore")
    if tmp.exists():
        tmp.unlink()
    conn = sqlite3.connect(tmp)
    conn.executescript(dump_path.read_text(encoding="utf-8"))
    for name, sql in conn.execute(
        "SELECT name, sql FROM sqlite_master WHERE type='table' AND sql LIKE 'CREATE VIRTUAL TABLE%'"
    ).fetchall():
        if _EXTERNAL_CONTENT.search(sql):
            conn.execute(f"INSERT INTO \"{name}\"(\"{name}\") VALUES('rebuild')")
    conn.commit()
    integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
    conn.close()
    if integrity != "ok":
        tmp.unlink(missing_ok=True)
        raise SystemExit(f"integrity_check 失敗：{integrity}")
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
    args = parser.parse_args(argv)
    if args.cmd == "export":
        export_dump(args.db, args.out)
    else:
        restore_dump(args.dump, args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
