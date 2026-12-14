"""
PageIndex 臨床推理樹重建測試（Phase 70 改版：候選佇列）。

Phase 70 之後，夜間只產生候選稿（propose_tree_regen），醫師核准（approve_tree_proposal）才會
覆寫 live 內容。本檔驗證的不變量沿用原本的重建保護，改為套用在候選與核准路徑上：

1. 核心保護：核准後 4 個 *_physician_notes 欄位逐欄位完全相同（含 NULL 與空字串之區分）。
2. 對照組陷阱驗證：若直接以 to_upsert_row 寫入，4 個 physician_notes 會被抹除為 NULL。
3. 隱私防護：Prompt 絕不包含既有樹的 physician_notes 機密字樣。
4. 驗證失敗攔截：違規輸出不產生候選、不更動 live，needs_regeneration 維持 1。
5. 內容未變判斷：候選與現存內容相同時不建立候選，清除旗標，版本號不遞增。
6. 快照機制：核准前必須寫入快照；快照失敗不更動 live；snapshot_dir 為 None 拋錯。
7. 後置檢查：核准寫入時若 physician_notes 遭竄改，整筆交易回滾，live 不變。
"""

import json
from pathlib import Path
import urllib.request

import pytest

from src.batch.tree_regen_queue import (
    approve_tree_proposal,
    propose_tree_regen,
)
from src.pageindex.db_writer import (
    set_needs_regeneration,
    upsert_trees,
)
from src.pageindex.prompt_template import to_upsert_row


@pytest.fixture(autouse=True)
def _block_external_llm_calls(monkeypatch):
    """防禦性 fixture：保證測試期間絕對不發起任何真實外部網路請求。"""
    def _fail_urlopen(*args, **kwargs):
        raise AssertionError("測試期間禁止呼叫 urllib.request.urlopen 發起真實網路連線！")

    monkeypatch.setattr(urllib.request, "urlopen", _fail_urlopen)


@pytest.fixture(autouse=True)
def _reviewer(monkeypatch):
    monkeypatch.setenv("REVIEW_PHYSICIAN", "test")


def _make_valid_tree_output(
    pre_op: str = "術前需經由醫師詳細評估個人膚況與治療目標，避免過度日曬。",
    procedure: str = "施作過程中能量精準聚焦於目標筋膜層，可能伴隨微溫熱微刺感。",
    post_op_short: str = "術後一週內應加強全臉補水保濕與嚴格防曬，避免高溫場所。",
    maintenance: str = "維持良好生活作息與日常規律防曬，可延長整體保養效果。",
    summary_text: str = "音波拉提臨床推理樹：適用於臉部輪廓緊緻保養，專業醫師親自評估操作。",
) -> str:
    """產生符合 prompt_template 驗證規範的合法假 LLM 輸出 JSON。"""
    return json.dumps(
        {
            "pre_op": pre_op,
            "procedure": procedure,
            "post_op_short": post_op_short,
            "maintenance": maintenance,
            "summary_text": summary_text,
        },
        ensure_ascii=False,
    )


def _pending_id(conn, doc_id="hifu-lifting"):
    row = conn.execute(
        "SELECT id FROM tree_regen_proposals WHERE doc_id = ? AND status = 'pending'", (doc_id,)
    ).fetchone()
    return row[0] if row else None


def _live(conn, doc_id="hifu-lifting"):
    return conn.execute(
        "SELECT pre_op_physician_notes, procedure_physician_notes, post_op_short_physician_notes, "
        "maintenance_physician_notes, needs_regeneration, source_type, content_version, summary_text, "
        "pre_op, procedure, post_op_short, maintenance FROM page_index_trees WHERE doc_id = ?",
        (doc_id,),
    ).fetchone()


def test_physician_notes_preserved_across_approval(isolated_conn, tmp_path: Path):
    """核心測試：核准前後 4 個 *_physician_notes 欄位完全相同（含 NULL 與空字串區別）。"""
    notes = (
        "醫師指令：術前停用酸類產品一週",
        "",  # 空字串
        None,  # NULL
        "醫師指令：長期維持每季追蹤一次",
    )
    isolated_conn.execute(
        """
        UPDATE page_index_trees
        SET pre_op_physician_notes = ?, procedure_physician_notes = ?,
            post_op_short_physician_notes = ?, maintenance_physician_notes = ?
        WHERE doc_id = 'hifu-lifting'
        """,
        notes,
    )
    isolated_conn.commit()
    set_needs_regeneration(isolated_conn, ["hifu-lifting"], True)

    res = propose_tree_regen(
        isolated_conn, "hifu-lifting", "音波拉提",
        lambda p: _make_valid_tree_output(summary_text="音波拉提全新候選版本之摘要說明文字。"),
    )
    assert res.status == "proposed"
    ap = approve_tree_proposal(isolated_conn, res.proposal_id, snapshot_dir=tmp_path / "snaps")
    assert ap.status == "approved"

    row = _live(isolated_conn)
    assert tuple(row[0:4]) == notes
    assert row[4] == 0  # needs_regeneration 為 0
    assert row[5] == "llm_generated"
    assert row[6] >= 2  # content_version 已遞增
    assert "全新候選版本" in row[7]
    assert row[11] is not None  # 內容欄位確實被覆寫後仍有值


def test_control_group_direct_upsert_erases_notes(isolated_conn):
    """對照組測試（證明陷阱真實存在）：若直接呼叫 upsert_trees，4 個 notes 會被抹除為 NULL。"""
    cur = isolated_conn.cursor()
    cur.execute(
        "UPDATE page_index_trees SET pre_op_physician_notes = '機密指令' WHERE doc_id = 'hifu-lifting'"
    )
    isolated_conn.commit()

    from src.pageindex.prompt_template import parse_and_validate
    mock_tree = parse_and_validate(_make_valid_tree_output())
    row = to_upsert_row("hifu-lifting", "3503190424", "special", mock_tree)
    assert row["pre_op_physician_notes"] is None

    upsert_trees(isolated_conn, [row], source_type="llm_generated")

    cur.execute("SELECT pre_op_physician_notes FROM page_index_trees WHERE doc_id = 'hifu-lifting'")
    assert cur.fetchone()[0] is None


def test_prompt_does_not_leak_physician_notes(isolated_conn):
    """測試 Prompt 構建過程中絕不讀取或洩漏任何 physician_notes。"""
    secret = "SECRET_DOCTOR_INSTRUCTION_98765"
    isolated_conn.execute(
        "UPDATE page_index_trees SET procedure_physician_notes = ? WHERE doc_id = 'hifu-lifting'",
        (secret,),
    )
    isolated_conn.commit()
    set_needs_regeneration(isolated_conn, ["hifu-lifting"], True)

    captured_prompt = []

    def mock_llm(p: str) -> str:
        captured_prompt.append(p)
        return _make_valid_tree_output()

    propose_tree_regen(isolated_conn, "hifu-lifting", "音波拉提", mock_llm)
    assert len(captured_prompt) == 1
    assert secret not in captured_prompt[0]


def test_validation_failures_create_no_proposal_and_keep_live(isolated_conn):
    """違規輸出（價格、簡體字）遭拒絕：不產生候選、live 不變、旗標維持 1。"""
    set_needs_regeneration(isolated_conn, ["hifu-lifting"], True)
    before = _live(isolated_conn)

    bad_price = json.dumps(
        {
            "pre_op": "術前說明評估充足。",
            "procedure": "療程費用只要 15000元 整。",
            "post_op_short": "術後多喝水加強保濕。",
            "maintenance": "長期規律保養維持效果。",
            "summary_text": "音波拉提臨床推理樹說明。",
        },
        ensure_ascii=False,
    )
    res_price = propose_tree_regen(isolated_conn, "hifu-lifting", "音波拉提", lambda p: bad_price)
    assert res_price.status == "rejected"
    assert res_price.reason == "price_leak"
    assert "15000" not in repr(res_price)

    bad_simp = _make_valid_tree_output(procedure="这个疗程聚焦超音波刺激筋膜层。")
    res_simp = propose_tree_regen(isolated_conn, "hifu-lifting", "音波拉提", lambda p: bad_simp)
    assert res_simp.status == "rejected"
    assert res_simp.reason == "simplified"

    assert _pending_id(isolated_conn) is None
    assert _live(isolated_conn) == before
    assert _live(isolated_conn)[4] == 1  # needs_regeneration 維持 1，下次夜間再試


def test_unchanged_content_clears_flag_without_proposal(isolated_conn):
    """候選與現存內容相同：不建立候選、清除旗標、版本號不遞增。"""
    c1, c2, c3, c4, c5, ver_before = isolated_conn.execute(
        "SELECT pre_op, procedure, post_op_short, maintenance, summary_text, content_version "
        "FROM page_index_trees WHERE doc_id = 'hifu-lifting'"
    ).fetchone()
    set_needs_regeneration(isolated_conn, ["hifu-lifting"], True)

    same_output = json.dumps(
        {"pre_op": c1, "procedure": c2, "post_op_short": c3, "maintenance": c4, "summary_text": c5},
        ensure_ascii=False,
    )
    res = propose_tree_regen(isolated_conn, "hifu-lifting", "音波拉提", lambda p: same_output)
    assert res.status == "unchanged"
    assert _pending_id(isolated_conn) is None

    flag, ver_after = isolated_conn.execute(
        "SELECT needs_regeneration, content_version FROM page_index_trees WHERE doc_id = 'hifu-lifting'"
    ).fetchone()
    assert flag == 0
    assert ver_after == ver_before


def test_snapshot_required_before_approval(isolated_conn, tmp_path: Path):
    """核准時快照必須寫入；快照目錄為檔案時不更動 live；snapshot_dir 為 None 拋錯。"""
    set_needs_regeneration(isolated_conn, ["hifu-lifting"], True)
    res = propose_tree_regen(
        isolated_conn, "hifu-lifting", "音波拉提",
        lambda p: _make_valid_tree_output(summary_text="音波拉提快照測試版本更新。"),
    )
    pid = res.proposal_id

    blocked_file = tmp_path / "blocked.txt"
    blocked_file.write_text("檔案", encoding="utf-8")
    before = _live(isolated_conn)
    res_fail = approve_tree_proposal(isolated_conn, pid, snapshot_dir=blocked_file)
    assert res_fail.status == "error"
    assert res_fail.reason == "snapshot_failed"
    assert _live(isolated_conn) == before
    assert _pending_id(isolated_conn) == pid  # 候選仍為 pending

    snap_dir = tmp_path / "valid_snaps"
    ok = approve_tree_proposal(isolated_conn, pid, snapshot_dir=snap_dir)
    assert ok.status == "approved"
    snap_files = list(snap_dir.glob("hifu-lifting-proposal*.json"))
    assert len(snap_files) == 1
    snap_data = json.loads(snap_files[0].read_text(encoding="utf-8"))
    assert snap_data["doc_id"] == "hifu-lifting"
    assert "old" in snap_data and "new" in snap_data

    with pytest.raises(ValueError):
        approve_tree_proposal(isolated_conn, pid, snapshot_dir=None)


def test_notes_mismatch_during_approval_rolls_back(isolated_conn, tmp_path: Path, monkeypatch):
    """核准寫入時若 physician_notes 遭竄改，整筆交易回滾：live 不變、候選仍為 pending。"""
    isolated_conn.execute(
        "UPDATE page_index_trees SET pre_op_physician_notes = '絕對不可消失之醫囑' WHERE doc_id = 'hifu-lifting'"
    )
    isolated_conn.commit()
    set_needs_regeneration(isolated_conn, ["hifu-lifting"], True)
    res = propose_tree_regen(
        isolated_conn, "hifu-lifting", "音波拉提",
        lambda p: _make_valid_tree_output(summary_text="此版不應生效。"),
    )
    before = _live(isolated_conn)

    import src.batch.tree_regen_queue as q_mod
    real_upsert = q_mod.upsert_trees

    def corrupting_upsert(conn, trees, source_type, review_status=None, commit=True):
        ret = real_upsert(conn, trees, source_type=source_type, review_status=review_status, commit=False)
        conn.execute("UPDATE page_index_trees SET pre_op_physician_notes = NULL WHERE doc_id = 'hifu-lifting'")
        return ret

    monkeypatch.setattr(q_mod, "upsert_trees", corrupting_upsert)

    ap = approve_tree_proposal(isolated_conn, res.proposal_id, snapshot_dir=tmp_path / "snaps")
    assert ap.status == "error"
    assert ap.reason == "physician_notes_mismatch"
    assert _live(isolated_conn) == before
    assert _pending_id(isolated_conn) == res.proposal_id
