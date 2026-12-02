"""clinic.db SQL 匯出／還原往返測試（含 external-content 與 contentful FTS5、觸發器）。"""

import sqlite3

import pytest

from scripts.clinic_db_dump import export_dump, restore_dump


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
