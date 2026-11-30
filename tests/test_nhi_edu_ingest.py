"""Phase 63 群 A：入庫/備份/rollback/乾跑 全 mock 單元測試（不碰正式 clinic.db）。

對應 63-PLAN T4 驗收：
  (a) 前置驗證擋壞候選
  (b) 只改 edu_json/edu_updated_at，不動其他欄位與其他列
  (c) 備份產生且 rollback 可完整還原（逐列 + 整庫）
  (d) --resume/冪等不重複覆寫
  (e) --dry-run 零寫入
  (f) 全程僅用 tmp_path，不觸及正式 clinic.db
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest

from scripts.ingest_nhi_edu_candidates import (
    canonical_edu,
    main as ingest_main,
    validate_candidate,
)
from scripts.rollback_nhi_edu_ingest import main as rollback_main


# ---- 夾具 ----

def _make_db(path: Path, rows) -> None:
    conn = sqlite3.connect(path)
    conn.execute(
        """CREATE TABLE visual_assets(
            topic_key TEXT PRIMARY KEY, title TEXT, ir_json TEXT,
            review_status TEXT CHECK(review_status IN ('pending','approved','rejected')),
            content_version INTEGER NOT NULL DEFAULT 1,
            edu_json TEXT, edu_updated_at TEXT)"""
    )
    for r in rows:
        conn.execute(
            "INSERT INTO visual_assets(topic_key,title,ir_json,review_status,"
            "content_version,edu_json,edu_updated_at) VALUES(?,?,?,?,?,?,?)",
            (r["topic_key"], r.get("title", "T"), r.get("ir_json", "{}"),
             r.get("review_status", "approved"), r.get("content_version", 1),
             r.get("edu_json"), r.get("edu_updated_at")),
        )
    conn.commit()
    conn.close()


def _edu(tk: str, summary: str) -> dict:
    return {"topic_key": tk, "title": f"{tk} 衛教圖解",
            "definition": {"summary": summary}, "red_flags_takeaway": {"takeaway": "就醫"}}


def _write_candidate(cdir: Path, tk: str, edu: dict, *, status="candidate",
                     passed=True, applied=False) -> Path:
    cdir.mkdir(parents=True, exist_ok=True)
    data = {
        "topic_key": tk, "icd10_code": "J00.0", "status": status, "applied": applied,
        "provenance": {"source_url": "https://www.nhs.uk/x", "license": "OGL"},
        "safety": {"passed": passed, "status": "PASS" if passed else "FAIL",
                   "violations": [], "gate_type": "edu"},
        "edu_json": edu,
    }
    p = cdir / f"{tk}.json"
    p.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return p


def _row(db: Path, tk: str):
    conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    r = conn.execute("SELECT * FROM visual_assets WHERE topic_key=?", (tk,)).fetchone()
    conn.close()
    return r


# ---- (a) 前置驗證 ----

def test_validate_candidate_rules():
    db_topics = {"nhi-a"}
    good = {"topic_key": "nhi-a", "status": "candidate",
            "safety": {"passed": True}, "edu_json": {"topic_key": "nhi-a"}}
    assert validate_candidate(good, db_topics) == (True, "ok")
    # topic_key 不符
    bad = dict(good, edu_json={"topic_key": "nhi-b"})
    assert validate_candidate(bad, db_topics)[0] is False
    # safety 未過
    assert validate_candidate(dict(good, safety={"passed": False}), db_topics)[0] is False
    # status 非 candidate
    assert validate_candidate(dict(good, status="applied"), db_topics)[0] is False
    # 無目標列
    assert validate_candidate(good, set())[1] == "no_target_row"


# ---- (e) 乾跑零寫入 ----

def test_dry_run_no_write(tmp_path):
    db = tmp_path / "t.db"
    _make_db(db, [{"topic_key": "nhi-a", "edu_json": canonical_edu(_edu("nhi-a", "OLD"))}])
    cdir = tmp_path / "cand"
    _write_candidate(cdir, "nhi-a", _edu("nhi-a", "NEW"))
    before = _row(db, "nhi-a")["edu_json"]
    report = tmp_path / "dry.md"
    bdir = tmp_path / "bk"
    rc = ingest_main(["--dry-run", "--db", str(db), "--candidates-dir", str(cdir),
                      "--report", str(report), "--backup-dir", str(bdir)])
    assert rc == 0
    assert _row(db, "nhi-a")["edu_json"] == before  # 未寫
    assert report.exists() and "將入庫" in report.read_text(encoding="utf-8")
    assert not bdir.exists()  # 乾跑不備份


# ---- (b) 只改 edu 兩欄、其他列/欄不變 ----

def test_ingest_only_edu_fields_and_isolation(tmp_path):
    db = tmp_path / "t.db"
    _make_db(db, [
        {"topic_key": "nhi-a", "title": "TA", "ir_json": "IR_A", "review_status": "approved",
         "content_version": 3, "edu_json": canonical_edu(_edu("nhi-a", "OLD")),
         "edu_updated_at": "2020-01-01T00:00:00Z"},
        {"topic_key": "other-x", "title": "TX", "ir_json": "IR_X", "review_status": "pending",
         "content_version": 7, "edu_json": "OTHER_EDU", "edu_updated_at": "2019-01-01"},
    ])
    cdir = tmp_path / "cand"
    cpath = _write_candidate(cdir, "nhi-a", _edu("nhi-a", "NEW"))
    other_before = tuple(_row(db, "other-x"))
    rc = ingest_main(["--db", str(db), "--candidates-dir", str(cdir),
                      "--backup-dir", str(tmp_path / "bk")])
    assert rc == 0
    a = _row(db, "nhi-a")
    assert a["edu_json"] == canonical_edu(_edu("nhi-a", "NEW"))   # edu 變
    assert a["edu_updated_at"] != "2020-01-01T00:00:00Z"          # 時間戳變
    assert a["content_version"] == 3                              # D4 不動
    assert a["review_status"] == "approved"                       # 不動
    assert a["ir_json"] == "IR_A" and a["title"] == "TA"          # 不動
    assert tuple(_row(db, "other-x")) == other_before             # 非目標列全不動
    # 候選被標 applied=true
    cand = json.loads(cpath.read_text(encoding="utf-8"))
    assert cand["applied"] is True and cand.get("applied_at")


# ---- (c) 備份產生 + 逐列 rollback 還原 ----

def test_backup_and_per_row_rollback(tmp_path):
    db = tmp_path / "t.db"
    old_edu = canonical_edu(_edu("nhi-a", "OLD"))
    _make_db(db, [{"topic_key": "nhi-a", "edu_json": old_edu,
                   "edu_updated_at": "2020-01-01T00:00:00Z"}])
    cdir = tmp_path / "cand"
    _write_candidate(cdir, "nhi-a", _edu("nhi-a", "NEW"))
    bdir = tmp_path / "bk"
    ingest_main(["--db", str(db), "--candidates-dir", str(cdir), "--backup-dir", str(bdir)])
    # 備份物件齊全
    assert (bdir / "clinic.db.bak").exists()
    assert (bdir / "old_edu" / "nhi-a.json").exists()
    assert (bdir / "backup_manifest.json").exists()
    assert _row(db, "nhi-a")["edu_json"] != old_edu  # 已改
    # 逐列還原
    rc = rollback_main(["--backup-dir", str(bdir), "--db", str(db)])
    assert rc == 0
    r = _row(db, "nhi-a")
    assert r["edu_json"] == old_edu
    assert r["edu_updated_at"] == "2020-01-01T00:00:00Z"


def test_full_rollback(tmp_path):
    db = tmp_path / "t.db"
    old_edu = canonical_edu(_edu("nhi-a", "OLD"))
    _make_db(db, [{"topic_key": "nhi-a", "edu_json": old_edu}])
    cdir = tmp_path / "cand"
    _write_candidate(cdir, "nhi-a", _edu("nhi-a", "NEW"))
    bdir = tmp_path / "bk"
    ingest_main(["--db", str(db), "--candidates-dir", str(cdir), "--backup-dir", str(bdir)])
    assert _row(db, "nhi-a")["edu_json"] != old_edu
    rc = rollback_main(["--backup-dir", str(bdir), "--db", str(db),
                        "--mode", "full", "--confirm-full"])
    assert rc == 0
    assert _row(db, "nhi-a")["edu_json"] == old_edu


# ---- (d) 冪等 / --resume 不重複 ----

def test_resume_idempotent(tmp_path):
    db = tmp_path / "t.db"
    _make_db(db, [{"topic_key": "nhi-a", "edu_json": canonical_edu(_edu("nhi-a", "OLD"))}])
    cdir = tmp_path / "cand"
    _write_candidate(cdir, "nhi-a", _edu("nhi-a", "NEW"))
    bdir1 = tmp_path / "bk1"
    ingest_main(["--db", str(db), "--candidates-dir", str(cdir), "--backup-dir", str(bdir1)])
    ts1 = _row(db, "nhi-a")["edu_updated_at"]
    # 第二次（候選已 applied=true 且 edu 已一致）→ 跳過、不再寫、不再備份
    bdir2 = tmp_path / "bk2"
    rc = ingest_main(["--resume", "--db", str(db), "--candidates-dir", str(cdir),
                      "--backup-dir", str(bdir2)])
    assert rc == 0
    assert _row(db, "nhi-a")["edu_updated_at"] == ts1   # 未再寫
    assert not bdir2.exists()                            # 無入庫 → 無備份


def test_full_rollback_requires_confirm(tmp_path):
    db = tmp_path / "t.db"
    _make_db(db, [{"topic_key": "nhi-a", "edu_json": "x"}])
    cdir = tmp_path / "cand"
    _write_candidate(cdir, "nhi-a", _edu("nhi-a", "NEW"))
    bdir = tmp_path / "bk"
    ingest_main(["--db", str(db), "--candidates-dir", str(cdir), "--backup-dir", str(bdir)])
    rc = rollback_main(["--backup-dir", str(bdir), "--db", str(db), "--mode", "full"])
    assert rc == 2  # 未加 --confirm-full 應拒絕
