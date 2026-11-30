"""Phase 62 T2: 全量批次執行器單元測試（全 mock，不碰網路與 LLM，驗證紅線與斷點續跑）。"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sqlite3
from unittest.mock import MagicMock

import pytest

from scripts.run_nhi_edu_grounding_batch import (
    load_checkpoint,
    run_nhi_grounding_batch,
    save_checkpoint,
)


from tests.test_nhi_content_grounding_pilot import _valid_edu_json_str


def _create_mock_url_map(tmp_path: Path) -> Path:
    p = tmp_path / "mock_url_map.json"
    data = {
        "total": 4,
        "groundable_count": 2,
        "skipped_tcm_count": 1,
        "skipped_no_source_count": 1,
        "mappings": [
            {
                "topic_key": "nhi-c321-m26-62",
                "title": "中醫顳顎關節紊亂症衛教圖解",
                "disease_name": "中醫顳顎關節紊亂症",
                "icd10": "M26.62",
                "category": "中醫",
                "source_name": None,
                "source_url": None,
                "skip_reason": "no_source_tcm",
            },
            {
                "topic_key": "nhi-d372-m26-69",
                "title": "牙齒隱裂症候群衛教圖解",
                "disease_name": "牙齒隱裂症候群",
                "icd10": "M26.69",
                "category": "牙科",
                "source_name": None,
                "source_url": None,
                "skip_reason": "no_source",
            },
            {
                "topic_key": "nhi-w001-j06-9",
                "title": "急性上呼吸道感染衛教圖解",
                "disease_name": "急性上呼吸道感染",
                "icd10": "J06.9",
                "category": "西醫專科",
                "source_name": "nhs",
                "source_url": "https://www.nhs.uk/conditions/common-cold/",
                "skip_reason": None,
            },
            {
                "topic_key": "nhi-w002-j02-9",
                "title": "急性咽喉炎衛教圖解",
                "disease_name": "急性咽喉炎",
                "icd10": "J02.9",
                "category": "西醫專科",
                "source_name": "nhs",
                "source_url": "https://www.nhs.uk/conditions/sore-throat/",
                "skip_reason": None,
            },
        ],
    }
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return p


def test_batch_no_source_tcm_and_no_source_recorded(tmp_path):
    map_p = _create_mock_url_map(tmp_path)
    cand_dir = tmp_path / "candidates"
    ckpt_p = cand_dir / "_checkpoint.json"

    allowlist_p = Path(__file__).resolve().parents[1] / "data" / "icd10" / "source_allowlist.json"

    def fake_post(*args, **kwargs):
        resp = MagicMock()
        resp.json.return_value = {"success": True, "data": {"markdown": "Mock authoritative content. see a doctor if severe. " * 5}}
        return resp

    res = run_nhi_grounding_batch(
        url_map_path=map_p,
        candidates_dir=cand_dir,
        checkpoint_path=ckpt_p,
        clinic_db_path=tmp_path / "nonexistent.db",
        batch_size=40,
        resume=True,
        allowlist_path=allowlist_p,
        robots_fn=lambda _u: True,
        http_post=fake_post,
        llm_call=lambda p: _valid_edu_json_str("nhi-w001-j06-9", "感冒"),
    )

    assert res["ok"] is True
    assert res["processed"] == 2
    assert res["success"] == 2

    ckpt = load_checkpoint(ckpt_p)
    recs = ckpt["records"]
    assert recs["nhi-c321-m26-62"]["status"] == "no_source_tcm"
    assert recs["nhi-d372-m26-69"]["status"] == "no_source"
    assert recs["nhi-w001-j06-9"]["status"] == "done"
    assert recs["nhi-w002-j02-9"]["status"] == "done"
    assert ckpt["summary"]["no_source_tcm"] == 1
    assert ckpt["summary"]["no_source"] == 1
    assert ckpt["summary"]["done"] == 2


def test_batch_resume_skips_existing_done(tmp_path):
    map_p = _create_mock_url_map(tmp_path)
    cand_dir = tmp_path / "candidates"
    cand_dir.mkdir()
    ckpt_p = cand_dir / "_checkpoint.json"

    # 先預設一個候選檔
    (cand_dir / "nhi-w001-j06-9.json").write_text("{}", encoding="utf-8")

    allowlist_p = Path(__file__).resolve().parents[1] / "data" / "icd10" / "source_allowlist.json"
    call_counts = {"scrape": 0, "llm": 0}

    def fake_post(*args, **kwargs):
        call_counts["scrape"] += 1
        resp = MagicMock()
        resp.json.return_value = {"success": True, "data": {"markdown": "Content see a doctor " * 5}}
        return resp

    def fake_llm(p):
        call_counts["llm"] += 1
        return _valid_edu_json_str("nhi-w002-j02-9", "咽喉炎")

    res = run_nhi_grounding_batch(
        url_map_path=map_p,
        candidates_dir=cand_dir,
        checkpoint_path=ckpt_p,
        clinic_db_path=tmp_path / "nonexistent.db",
        batch_size=40,
        resume=True,
        allowlist_path=allowlist_p,
        robots_fn=lambda _u: True,
        http_post=fake_post,
        llm_call=fake_llm,
    )

    # w001 已存在候選檔，應被跳過；只處理 w002
    assert res["processed"] == 1
    assert res["success"] == 1
    assert call_counts["scrape"] == 1
    assert call_counts["llm"] == 1


def test_batch_single_failure_does_not_abort_batch(tmp_path):
    map_p = _create_mock_url_map(tmp_path)
    cand_dir = tmp_path / "candidates"
    ckpt_p = cand_dir / "_checkpoint.json"

    allowlist_p = Path(__file__).resolve().parents[1] / "data" / "icd10" / "source_allowlist.json"

    def flaky_post(endpoint, json=None, timeout=45.0):
        url = json.get("url", "")
        if "common-cold" in url:
            raise RuntimeError("Firecrawl scrape timeout 504")
        resp = MagicMock()
        resp.json.return_value = {"success": True, "data": {"markdown": "Content see doctor " * 5}}
        return resp

    res = run_nhi_grounding_batch(
        url_map_path=map_p,
        candidates_dir=cand_dir,
        checkpoint_path=ckpt_p,
        clinic_db_path=tmp_path / "nonexistent.db",
        batch_size=40,
        resume=True,
        allowlist_path=allowlist_p,
        robots_fn=lambda _u: True,
        http_post=flaky_post,
        llm_call=lambda p: _valid_edu_json_str("test", "test"),
    )

    # 雖然 w001 失敗，但 w002 依然成功完成，批次不中斷
    assert res["processed"] == 2
    assert res["failures"] == 1
    assert res["success"] == 1

    ckpt = load_checkpoint(ckpt_p)
    assert ckpt["records"]["nhi-w001-j06-9"]["status"] == "scrape_fail"
    assert "timeout 504" in ckpt["records"]["nhi-w001-j06-9"]["error"]
    assert ckpt["records"]["nhi-w002-j02-9"]["status"] == "done"


def test_batch_dry_run(tmp_path):
    map_p = _create_mock_url_map(tmp_path)
    cand_dir = tmp_path / "candidates"
    ckpt_p = cand_dir / "_checkpoint.json"

    res = run_nhi_grounding_batch(
        url_map_path=map_p,
        candidates_dir=cand_dir,
        checkpoint_path=ckpt_p,
        batch_size=40,
        dry_run=True,
    )
    assert res["dry_run"] is True
    assert res["batch_selected"] == 2
    assert "nhi-w001-j06-9" in res["selected_topics"]
    # dry run 不寫 checkpoint
    assert not ckpt_p.exists()


def test_clinic_db_readonly_hash_unchanged(tmp_path):
    """驗證正式 clinic.db 讀取後 hash 絕不變更。"""
    clinic_db = Path(__file__).resolve().parents[1] / "clinic.db"
    assert clinic_db.exists()
    hash_before = hashlib.sha256(clinic_db.read_bytes()).hexdigest()

    conn = sqlite3.connect(f"file:{clinic_db}?mode=ro", uri=True)
    rows = conn.execute("SELECT count(*) FROM visual_assets WHERE topic_key LIKE 'nhi-%'").fetchone()
    conn.close()
    assert rows[0] == 314

    hash_after = hashlib.sha256(clinic_db.read_bytes()).hexdigest()
    assert hash_before == hash_after, "clinic.db SHA-256 改變，違反唯讀紅線！"
