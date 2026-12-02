"""夜間批次成功後匯出 SQL 快照的行為（以暫存路徑取代預設路徑，不觸及倉庫檔案）。"""

import sqlite3

import scripts.clinic_db_dump as dump_mod
from scripts.clinic_db_dump import export_default_dump


def _make_db(path):
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE t(id INTEGER PRIMARY KEY, v TEXT)")
    conn.execute("INSERT INTO t(v) VALUES ('甲')")
    conn.commit()
    conn.close()


def test_export_writes_dump_for_default_db(tmp_path, monkeypatch):
    db = tmp_path / "clinic.db"
    dump = tmp_path / "db" / "clinic_dump.sql"
    _make_db(db)
    monkeypatch.setattr(dump_mod, "DEFAULT_DB", db)
    monkeypatch.setattr(dump_mod, "DEFAULT_DUMP", dump)

    assert export_default_dump(db) == 0
    assert "INSERT INTO \"t\"" in dump.read_text(encoding="utf-8")


def test_export_skipped_for_non_default_db(tmp_path, monkeypatch):
    default_db = tmp_path / "clinic.db"
    other_db = tmp_path / "replica.db"
    dump = tmp_path / "db" / "clinic_dump.sql"
    _make_db(other_db)
    monkeypatch.setattr(dump_mod, "DEFAULT_DB", default_db)
    monkeypatch.setattr(dump_mod, "DEFAULT_DUMP", dump)

    assert export_default_dump(other_db) == 0
    assert not dump.exists()


def test_export_failure_returns_nonzero(tmp_path, monkeypatch):
    db = tmp_path / "clinic.db"
    db.write_bytes(b"not a sqlite database at all" * 100)
    monkeypatch.setattr(dump_mod, "DEFAULT_DB", db)
    monkeypatch.setattr(dump_mod, "DEFAULT_DUMP", tmp_path / "clinic_dump.sql")

    assert export_default_dump(db) == 1
