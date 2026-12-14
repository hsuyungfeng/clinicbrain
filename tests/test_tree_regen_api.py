"""推理樹重建候選審核 API 測試（Phase 70 T10）。全程使用暫存副本與假 LLM。"""

import json
import sqlite3

import pytest
from fastapi.testclient import TestClient

from src.api.app import app
from src.api.config import config
from src.batch.tree_regen_queue import ensure_tree_regen_schema, propose_tree_regen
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
def api_env(isolated_db_path, monkeypatch, tmp_path):
    monkeypatch.setattr(config, "db_path", isolated_db_path)
    monkeypatch.setattr(config, "allow_no_auth", True)
    monkeypatch.setattr(config, "admin_api_key", "")
    monkeypatch.setenv("REVIEW_PHYSICIAN", "test")
    import src.api.routes.admin.tree_regen as tr
    monkeypatch.setattr(tr, "SNAPSHOT_DIR", tmp_path / "snaps")

    conn = sqlite3.connect(str(isolated_db_path))
    ensure_tree_regen_schema(conn)
    set_needs_regeneration(conn, ["hifu-lifting"], True)
    pid = propose_tree_regen(conn, "hifu-lifting", "音波拉提", lambda p: _valid("API 測試候選摘要。")).proposal_id
    conn.commit()
    conn.close()
    with TestClient(app) as c:
        yield c, isolated_db_path, pid


def _live(db_path):
    return sqlite3.connect(str(db_path)).execute(
        "SELECT summary_text, content_version FROM page_index_trees WHERE doc_id = 'hifu-lifting'"
    ).fetchone()


def _status(db_path, pid):
    return sqlite3.connect(str(db_path)).execute(
        "SELECT status FROM tree_regen_proposals WHERE id = ?", (pid,)
    ).fetchone()[0]


def test_list_and_detail(api_env):
    client, _, pid = api_env
    r = client.get("/api/v1/admin/review/trees/regen")
    assert r.status_code == 200
    assert any(item["id"] == pid for item in r.json()["items"])

    d = client.get(f"/api/v1/admin/review/trees/regen/{pid}")
    assert d.status_code == 200
    body = d.json()
    assert body["stale"] is False
    assert body["diff"]["summary_text"]["proposed"] == "API 測試候選摘要。"


def test_detail_not_stale_after_approval(api_env):
    client, db, pid = api_env
    assert client.post(f"/api/v1/admin/review/trees/regen/{pid}/approve").status_code == 200
    d = client.get(f"/api/v1/admin/review/trees/regen/{pid}").json()
    assert d["status"] == "approved"
    assert d["stale"] is False, "已核准的候選不應因線上版本已遞增而顯示為過期"


def test_reject_without_reason_is_422_and_writes_nothing(api_env):
    client, db, pid = api_env
    before = _live(db)
    r = client.post(f"/api/v1/admin/review/trees/regen/{pid}/reject", json={})
    assert r.status_code == 422
    short = client.post(f"/api/v1/admin/review/trees/regen/{pid}/reject", json={"reason": "不好"})
    assert short.status_code == 422
    assert _status(db, pid) == "pending"
    assert _live(db) == before


def test_reject_with_reason_succeeds(api_env):
    client, db, pid = api_env
    before = _live(db)
    r = client.post(f"/api/v1/admin/review/trees/regen/{pid}/reject", json={"reason": "與指引不符，駁回"})
    assert r.status_code == 200
    assert _status(db, pid) == "rejected"
    assert _live(db) == before


def test_approve_updates_live_and_second_approve_is_conflict(api_env):
    client, db, pid = api_env
    _, ver_before = _live(db)
    r = client.post(f"/api/v1/admin/review/trees/regen/{pid}/approve")
    assert r.status_code == 200
    summary, ver_after = _live(db)
    assert summary == "API 測試候選摘要。"
    assert ver_after == ver_before + 1

    again = client.post(f"/api/v1/admin/review/trees/regen/{pid}/approve")
    assert again.status_code == 409


def test_approve_stale_is_conflict_and_keeps_live(api_env):
    client, db, pid = api_env
    conn = sqlite3.connect(str(db))
    conn.execute("UPDATE page_index_trees SET content_version = content_version + 1 WHERE doc_id = 'hifu-lifting'")
    conn.commit()
    conn.close()
    before = _live(db)

    r = client.post(f"/api/v1/admin/review/trees/regen/{pid}/approve")
    assert r.status_code == 409
    assert _live(db) == before
    assert _status(db, pid) == "pending"


def test_approve_without_physician_is_503(api_env, monkeypatch):
    client, db, pid = api_env
    monkeypatch.delenv("REVIEW_PHYSICIAN", raising=False)
    before = _live(db)
    r = client.post(f"/api/v1/admin/review/trees/regen/{pid}/approve")
    assert r.status_code == 503
    assert _live(db) == before
