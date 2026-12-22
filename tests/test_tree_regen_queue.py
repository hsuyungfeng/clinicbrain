"""推理樹重建候選佇列（Phase 70）。

所有待重建的樹（通用庫與診所樹）：
- 夜間只產生候選稿（tree_regen_proposals, status=pending），不改動 page_index_trees 的文字欄位。
- 醫師核准後才覆寫 live 內容、遞增 content_version，並保留 *_physician_notes。
- 駁回時 live 內容不變。
- 候選產生時的版本與目前不符（stale）時，核准一律拒絕。
"""

import json
from pathlib import Path
import sqlite3

import pytest

from src.batch.tree_regen_queue import (
    ensure_tree_regen_schema,
    approve_tree_proposal,
    propose_tree_regen,
    reject_tree_proposal,
)
from src.pageindex.db_writer import set_needs_regeneration

GENERAL_DOC = "hifu-lifting"  # clinic_id 為 NULL（通用庫）
CLINIC_ID = "3503190424"


def _valid_tree_json(summary_text: str = "音波拉提全新候選版本之摘要說明文字。") -> str:
    return json.dumps(
        {
            "pre_op": "術前需經由醫師詳細評估個人膚況與治療目標，避免過度日曬。",
            "procedure": "施作過程中能量精準聚焦於目標筋膜層，可能伴隨微溫熱微刺感。",
            "post_op_short": "術後一週內應加強全臉補水保濕與嚴格防曬，避免高溫場所。",
            "maintenance": "維持良好生活作息與日常規律防曬，可延長整體保養效果。",
            "summary_text": summary_text,
        },
        ensure_ascii=False,
    )


def _live_row(conn, doc_id):
    cur = conn.execute(
        "SELECT summary_text, content_version, needs_regeneration, review_status, "
        "pre_op_physician_notes, procedure_physician_notes, post_op_short_physician_notes, "
        "maintenance_physician_notes FROM page_index_trees WHERE doc_id = ?",
        (doc_id,),
    )
    return cur.fetchone()


def _seed_physician_notes(conn, doc_id):
    conn.execute(
        "UPDATE page_index_trees SET pre_op_physician_notes = ?, procedure_physician_notes = NULL, "
        "post_op_short_physician_notes = '', maintenance_physician_notes = ? WHERE doc_id = ?",
        ("醫師指令：術前停用酸類產品一週", "醫師指令：每季追蹤", doc_id),
    )
    conn.commit()


@pytest.fixture
def reviewer_env(monkeypatch):
    monkeypatch.setenv("REVIEW_PHYSICIAN", "test")
    return "test"


@pytest.fixture
def queue_conn(isolated_conn):
    ensure_tree_regen_schema(isolated_conn)
    _seed_physician_notes(isolated_conn, GENERAL_DOC)
    set_needs_regeneration(isolated_conn, [GENERAL_DOC], True)
    return isolated_conn


# ---- T1：夜間只產生候選，不改 live ----

def test_general_tree_nightly_creates_pending_proposal_without_touching_live(queue_conn):
    before = _live_row(queue_conn, GENERAL_DOC)

    res = propose_tree_regen(queue_conn, GENERAL_DOC, "音波拉提", lambda p: _valid_tree_json())

    assert res.status == "proposed"
    after = _live_row(queue_conn, GENERAL_DOC)
    assert after[0] == before[0], "live summary_text 不得在夜間被改動"
    assert after[1] == before[1], "content_version 不得在夜間遞增"
    assert after[2] == 0, "候選產生後 needs_regeneration 應清為 0，避免每晚重複生成"
    row = queue_conn.execute(
        "SELECT status, base_content_version FROM tree_regen_proposals WHERE doc_id = ?",
        (GENERAL_DOC,),
    ).fetchone()
    assert row == ("pending", before[1])


def test_clinic_tree_nightly_also_goes_to_queue(queue_conn):
    queue_conn.execute("UPDATE page_index_trees SET clinic_id = ? WHERE doc_id = ?", (CLINIC_ID, GENERAL_DOC))
    queue_conn.commit()
    before = _live_row(queue_conn, GENERAL_DOC)

    res = propose_tree_regen(queue_conn, GENERAL_DOC, "音波拉提", lambda p: _valid_tree_json())

    assert res.status == "proposed"
    assert _live_row(queue_conn, GENERAL_DOC)[0] == before[0]


def test_second_proposal_for_same_doc_is_already_pending(queue_conn):
    propose_tree_regen(queue_conn, GENERAL_DOC, "音波拉提", lambda p: _valid_tree_json())
    set_needs_regeneration(queue_conn, [GENERAL_DOC], True)

    res = propose_tree_regen(queue_conn, GENERAL_DOC, "音波拉提", lambda p: _valid_tree_json("另一版"))

    assert res.status == "already_pending"
    n = queue_conn.execute(
        "SELECT COUNT(*) FROM tree_regen_proposals WHERE doc_id = ? AND status = 'pending'",
        (GENERAL_DOC,),
    ).fetchone()[0]
    assert n == 1


# ---- T2：核准才生效，駁回不改 live ----

def test_approve_updates_live_bumps_version_and_keeps_physician_notes(queue_conn, reviewer_env, tmp_path):
    propose_tree_regen(queue_conn, GENERAL_DOC, "音波拉提", lambda p: _valid_tree_json("核准後的新摘要。"))
    pid = queue_conn.execute("SELECT id FROM tree_regen_proposals WHERE doc_id = ?", (GENERAL_DOC,)).fetchone()[0]
    before = _live_row(queue_conn, GENERAL_DOC)

    res = approve_tree_proposal(queue_conn, pid, snapshot_dir=tmp_path / "snaps")

    assert res.status == "approved"
    after = _live_row(queue_conn, GENERAL_DOC)
    assert after[0] == "核准後的新摘要。"
    assert after[1] == before[1] + 1, "核准後 content_version 必須遞增"
    assert after[3] == "approved", "核准後內容應對病人可見"
    assert after[4:] == before[4:], "醫師手寫註記必須完全保留"
    status, reviewer = queue_conn.execute(
        "SELECT status, reviewer FROM tree_regen_proposals WHERE id = ?", (pid,)
    ).fetchone()
    assert (status, reviewer) == ("approved", "test")
    assert list((tmp_path / "snaps").glob(f"{GENERAL_DOC}-*.json")), "核准前必須寫入快照"


def test_reject_leaves_live_unchanged(queue_conn, reviewer_env):
    propose_tree_regen(queue_conn, GENERAL_DOC, "音波拉提", lambda p: _valid_tree_json("不應生效的摘要。"))
    pid = queue_conn.execute("SELECT id FROM tree_regen_proposals WHERE doc_id = ?", (GENERAL_DOC,)).fetchone()[0]
    before = _live_row(queue_conn, GENERAL_DOC)

    reject_tree_proposal(queue_conn, pid, reason="內容與臨床指引不符")

    assert _live_row(queue_conn, GENERAL_DOC) == before
    status, reason = queue_conn.execute(
        "SELECT status, reason FROM tree_regen_proposals WHERE id = ?", (pid,)
    ).fetchone()
    assert status == "rejected"
    assert reason == "內容與臨床指引不符"


def test_reject_requires_reason_of_at_least_four_characters(queue_conn, reviewer_env):
    propose_tree_regen(queue_conn, GENERAL_DOC, "音波拉提", lambda p: _valid_tree_json())
    pid = queue_conn.execute("SELECT id FROM tree_regen_proposals WHERE doc_id = ?", (GENERAL_DOC,)).fetchone()[0]

    with pytest.raises(ValueError):
        reject_tree_proposal(queue_conn, pid, reason="不好")
    status = queue_conn.execute("SELECT status FROM tree_regen_proposals WHERE id = ?", (pid,)).fetchone()[0]
    assert status == "pending"


# ---- T3：版本不符（stale）一律拒絕 ----

def test_approve_refuses_stale_proposal_and_keeps_live(queue_conn, reviewer_env, tmp_path):
    propose_tree_regen(queue_conn, GENERAL_DOC, "音波拉提", lambda p: _valid_tree_json("候選摘要。"))
    pid = queue_conn.execute("SELECT id FROM tree_regen_proposals WHERE doc_id = ?", (GENERAL_DOC,)).fetchone()[0]
    # 模擬其他流程在候選產生後改動了 live
    queue_conn.execute(
        "UPDATE page_index_trees SET content_version = content_version + 1, summary_text = ? WHERE doc_id = ?",
        ("其他流程改過的摘要。", GENERAL_DOC),
    )
    queue_conn.commit()
    before = _live_row(queue_conn, GENERAL_DOC)

    res = approve_tree_proposal(queue_conn, pid, snapshot_dir=tmp_path / "snaps")

    assert res.status == "stale"
    assert _live_row(queue_conn, GENERAL_DOC) == before
    status = queue_conn.execute("SELECT status FROM tree_regen_proposals WHERE id = ?", (pid,)).fetchone()[0]
    assert status == "pending"


# ---- T4：未設定審核者不得核准 ----

def test_approve_without_review_physician_is_refused(queue_conn, monkeypatch, tmp_path):
    monkeypatch.delenv("REVIEW_PHYSICIAN", raising=False)
    propose_tree_regen(queue_conn, GENERAL_DOC, "音波拉提", lambda p: _valid_tree_json())
    pid = queue_conn.execute("SELECT id FROM tree_regen_proposals WHERE doc_id = ?", (GENERAL_DOC,)).fetchone()[0]
    before = _live_row(queue_conn, GENERAL_DOC)

    with pytest.raises(RuntimeError):
        approve_tree_proposal(queue_conn, pid, snapshot_dir=tmp_path / "snaps")

    assert _live_row(queue_conn, GENERAL_DOC) == before


# ---- T5：遷移冪等 ----

def test_schema_creation_is_idempotent(isolated_conn):
    ensure_tree_regen_schema(isolated_conn)
    ensure_tree_regen_schema(isolated_conn)
    cols = {r[1] for r in isolated_conn.execute("PRAGMA table_info(tree_regen_proposals)")}
    assert {"doc_id", "base_content_version", "proposed_json", "status", "reviewer", "reason"} <= cols
