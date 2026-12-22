"""推理樹候選審核 CLI 測試（Phase 70 T7）。僅使用暫存副本。"""

import json
import sqlite3

import pytest

from scripts.review_tree_regen import main as cli
from src.batch.tree_regen_queue import propose_tree_regen
from src.pageindex.db_writer import set_needs_regeneration


def _valid(summary: str) -> str:
    return json.dumps(
        {
            "pre_op": "術前需經由醫師詳細評估個人膚況與治療目標，避免過度日曬。",
            "procedure": "施作過程中能量精準聚焦於目標筋膜層，可能伴隨微溫熱微刺感。",
            "post_op_short": "術後一週內應加強全臉補水保濕與嚴格防曬，避免高溫場所。",
            "maintenance": "維持良好生活作息與日常規律防曬，可延長整體保養效果。",
            "summary_text": summary,
        },
        ensure_ascii=False,
    )


@pytest.fixture
def db_with_pending(isolated_conn, isolated_db_path):
    set_needs_regeneration(isolated_conn, ["hifu-lifting"], True)
    res = propose_tree_regen(isolated_conn, "hifu-lifting", "音波拉提", lambda p: _valid("CLI 測試候選摘要。"))
    assert res.status == "proposed"
    isolated_conn.close()
    return isolated_db_path, res.proposal_id


def test_cli_list_and_show(db_with_pending, capsys):
    db, pid = db_with_pending
    assert cli(["--db", str(db), "list"]) == 0
    assert f"#{pid}" in capsys.readouterr().out
    assert cli(["--db", str(db), "show", str(pid)]) == 0
    assert "CLI 測試候選摘要" in capsys.readouterr().out


def test_cli_approve_refused_without_physician(db_with_pending, monkeypatch, tmp_path):
    monkeypatch.delenv("REVIEW_PHYSICIAN", raising=False)
    db, pid = db_with_pending
    assert cli(["--db", str(db), "--snapshot-dir", str(tmp_path / "s"), "approve", str(pid)]) == 3
    status = sqlite3.connect(str(db)).execute(
        "SELECT status FROM tree_regen_proposals WHERE id = ?", (pid,)
    ).fetchone()[0]
    assert status == "pending"


def test_cli_approve_then_list_all(db_with_pending, monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("REVIEW_PHYSICIAN", "test")
    db, pid = db_with_pending
    assert cli(["--db", str(db), "--snapshot-dir", str(tmp_path / "s"), "approve", str(pid)]) == 0
    assert cli(["--db", str(db), "list", "--status", "approved"]) == 0
    assert f"#{pid}" in capsys.readouterr().out


def test_cli_reject_requires_reason_and_applies(db_with_pending, monkeypatch):
    monkeypatch.setenv("REVIEW_PHYSICIAN", "test")
    db, pid = db_with_pending
    with pytest.raises(SystemExit):
        cli(["--db", str(db), "reject", str(pid)])  # 缺 --reason 由 argparse 拒絕
    assert cli(["--db", str(db), "reject", str(pid), "--reason", "與指引不符"]) == 0
    status = sqlite3.connect(str(db)).execute(
        "SELECT status FROM tree_regen_proposals WHERE id = ?", (pid,)
    ).fetchone()[0]
    assert status == "rejected"
