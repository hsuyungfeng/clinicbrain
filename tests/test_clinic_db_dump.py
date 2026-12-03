"""clinic.db SQL 匯出／還原測試（含 FTS5、觸發器、索引、計數器、CRLF、覆寫保護）。"""

import sqlite3

import pytest

import scripts.clinic_db_dump as dump_mod
from scripts.clinic_db_dump import export_dump, main, restore_dump


@pytest.fixture
def source_db(tmp_path):
    path = tmp_path / "src.db"
    conn = sqlite3.connect(path)
    conn.executescript(
        """
        CREATE TABLE drugs(id INTEGER PRIMARY KEY, name TEXT, note BLOB, amount REAL);
        CREATE VIRTUAL TABLE drugs_fts USING fts5(name, content='drugs', content_rowid='id', tokenize='trigram');
        CREATE TRIGGER drugs_ai AFTER INSERT ON drugs BEGIN
            INSERT INTO drugs_fts(rowid, name) VALUES (new.id, new.name);
        END;
        CREATE VIRTUAL TABLE nhi_fts USING fts5(code UNINDEXED, label, tokenize='trigram');
        INSERT INTO drugs(id, name, note, amount) VALUES
            (1, '甲溝炎 O''Brien', X'00FF', 1.5),
            (2, NULL, NULL, NULL),
            (3, '感冒用藥', X'', 2);
        INSERT INTO nhi_fts(rowid, code, label) VALUES (10, 'A1', '甲溝炎處置'), (11, 'B2', '感冒衛教');
        """
    )
    conn.commit()
    conn.close()
    return path


@pytest.fixture
def indexed_db(tmp_path):
    """含 AUTOINCREMENT、部分唯一索引、CRLF 字串值與視圖的資料庫。"""
    path = tmp_path / "idx.db"
    conn = sqlite3.connect(path)
    conn.executescript(
        """
        CREATE TABLE visual(id INTEGER PRIMARY KEY AUTOINCREMENT, topic TEXT, clinic_id TEXT, note TEXT);
        CREATE UNIQUE INDEX idx_visual_general ON visual(topic) WHERE clinic_id IS NULL;
        CREATE INDEX idx_visual_topic ON visual(topic);
        CREATE VIEW v_general AS SELECT id, topic FROM visual WHERE clinic_id IS NULL;
        INSERT INTO visual(topic, clinic_id, note) VALUES ('a', NULL, 'line1' || char(13) || char(10) || 'line2');
        INSERT INTO visual(topic, clinic_id, note) VALUES ('b', NULL, 'x');
        DELETE FROM visual WHERE id = 2;
        """
    )
    conn.commit()
    conn.close()
    return path


def _content(path):
    conn = sqlite3.connect(path)
    rows = conn.execute("SELECT id, name, note, amount FROM drugs ORDER BY id").fetchall()
    fts_hits = conn.execute("SELECT count(*) FROM drugs_fts WHERE drugs_fts MATCH '甲溝炎'").fetchone()[0]
    nhi_rows = conn.execute("SELECT rowid, code, label FROM nhi_fts ORDER BY rowid").fetchall()
    nhi_hits = conn.execute("SELECT count(*) FROM nhi_fts WHERE nhi_fts MATCH '感冒'").fetchone()[0]
    triggers = conn.execute("SELECT count(*) FROM sqlite_master WHERE type='trigger'").fetchone()[0]
    integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
    conn.close()
    return rows, fts_hits, nhi_rows, nhi_hits, triggers, integrity


def test_round_trip_preserves_rows_fts_triggers_and_blobs(source_db, tmp_path):
    dump = tmp_path / "dump.sql"
    restored = tmp_path / "restored.db"
    export_dump(source_db, dump)
    restore_dump(dump, restored)

    original = _content(source_db)
    copy = _content(restored)
    assert copy == original
    assert copy[5] == "ok"


def test_contentful_fts_rows_are_not_lost(source_db, tmp_path):
    dump = tmp_path / "dump.sql"
    restored = tmp_path / "restored.db"
    export_dump(source_db, dump)
    restore_dump(dump, restored)

    conn = sqlite3.connect(restored)
    assert conn.execute("SELECT count(*) FROM nhi_fts").fetchone()[0] == 2
    conn.close()


def test_export_is_deterministic(source_db, tmp_path):
    first = tmp_path / "a.sql"
    second = tmp_path / "b.sql"
    export_dump(source_db, first)
    export_dump(source_db, second)
    assert first.read_bytes() == second.read_bytes()


def test_indexes_and_views_are_restored_and_uniqueness_enforced(indexed_db, tmp_path):
    dump = tmp_path / "dump.sql"
    restored = tmp_path / "restored.db"
    export_dump(indexed_db, dump)
    restore_dump(dump, restored)

    conn = sqlite3.connect(restored)
    names = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='index'")}
    assert {"idx_visual_general", "idx_visual_topic"} <= names
    assert conn.execute("SELECT count(*) FROM v_general").fetchone()[0] == 1
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("INSERT INTO visual(topic, clinic_id, note) VALUES ('a', NULL, 'dup')")
    conn.close()


def test_autoincrement_counter_is_not_reused_after_tail_delete(indexed_db, tmp_path):
    dump = tmp_path / "dump.sql"
    restored = tmp_path / "restored.db"
    export_dump(indexed_db, dump)
    restore_dump(dump, restored)

    conn = sqlite3.connect(restored)
    new_id = conn.execute("INSERT INTO visual(topic, clinic_id, note) VALUES ('c', 'k', 'y')").lastrowid
    conn.close()
    assert new_id == 3  # 原本已發出 id=2，還原後不得重用


def test_crlf_in_text_values_is_preserved(indexed_db, tmp_path):
    dump = tmp_path / "dump.sql"
    restored = tmp_path / "restored.db"
    export_dump(indexed_db, dump)
    restore_dump(dump, restored)

    conn = sqlite3.connect(restored)
    note = conn.execute("SELECT note FROM visual WHERE id = 1").fetchone()[0]
    conn.close()
    assert note == "line1\r\nline2"


def test_export_path_with_hash_and_percent_is_opened_correctly(tmp_path):
    folder = tmp_path / "clinic#2 100%"
    folder.mkdir()
    db = folder / "clinic.db"
    conn = sqlite3.connect(db)
    conn.execute("CREATE TABLE t(v TEXT)")
    conn.execute("INSERT INTO t VALUES ('ok')")
    conn.commit()
    conn.close()
    dump = tmp_path / "out.sql"
    export_dump(db, dump)
    assert "INSERT INTO \"t\"" in dump.read_text(encoding="utf-8")


def test_restore_refuses_default_db_without_flag(tmp_path, monkeypatch):
    target = tmp_path / "clinic.db"
    target.write_bytes(b"existing")
    monkeypatch.setattr(dump_mod, "DEFAULT_DB", target)
    dump = tmp_path / "dump.sql"
    dump.write_text("BEGIN TRANSACTION;\nCOMMIT;\n", encoding="utf-8")

    assert main(["restore", "--dump", str(dump), "--out", str(target)]) == 2
    assert target.read_bytes() == b"existing"


def test_restore_backs_up_existing_file_before_overwrite(source_db, tmp_path):
    dump = tmp_path / "dump.sql"
    export_dump(source_db, dump)
    target = tmp_path / "existing.db"
    target.write_bytes(b"old contents")

    restore_dump(dump, target)

    backups = list(tmp_path.glob("existing.db.bak-*"))
    assert len(backups) == 1
    assert backups[0].read_bytes() == b"old contents"
    assert _content(target)[5] == "ok"


def test_failed_restore_leaves_no_temp_file(tmp_path):
    dump = tmp_path / "bad.sql"
    dump.write_text("THIS IS NOT SQL;", encoding="utf-8")
    target = tmp_path / "out.db"

    assert main(["restore", "--dump", str(dump), "--out", str(target)]) == 1
    assert not target.exists()
    assert not (tmp_path / "out.db.restore").exists()
