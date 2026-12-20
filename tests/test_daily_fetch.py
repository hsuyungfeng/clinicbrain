import json
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from src.scraper.policy import PolicyError, check_url_allowed, load_allowlist
from src.visual.daily_fetch import (
    DAILY_FETCH_CAP,
    compute_daily_fetch_quota,
    count_pending_candidates,
    run_daily_fetch,
)


def _write_allowlist(path: Path, review_status: str) -> Path:
    data = {
        "open_access": False,
        "allowed_domains": [
            {
                "host": "medlineplus.gov",
                "path_prefixes": ["/ency/"],
                "review_status": review_status,
            }
        ],
    }
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def _write_candidates(cdir: Path, candidate_count: int, non_candidate_count: int = 1) -> Path:
    cdir.mkdir(parents=True, exist_ok=True)
    for i in range(candidate_count):
        (cdir / f"cand_{i}.json").write_text(json.dumps({"status": "candidate"}), encoding="utf-8")
    for j in range(non_candidate_count):
        (cdir / f"other_{j}.json").write_text(json.dumps({"id": f"other_{j}"}), encoding="utf-8")
    return cdir


def test_allowlist_rejects_non_approved(tmp_path: Path):
    """A1：review_status != approved 的來源必須被拒絕並回傳明確錯誤。"""
    for st in ("pending", "rejected"):
        al_path = _write_allowlist(tmp_path / f"al_{st}.json", st)
        al = load_allowlist(al_path)
        with pytest.raises(PolicyError) as exc_info:
            check_url_allowed("https://medlineplus.gov/ency/article/000001.htm", al)
        assert exc_info.value.reason == "not_approved"

    al_ok = load_allowlist(_write_allowlist(tmp_path / "al_ok.json", "approved"))
    check_url_allowed("https://medlineplus.gov/ency/article/000001.htm", al_ok)


def test_daily_fetch_cap_default():
    """A2：DAILY_FETCH_CAP 預設為 30，且不超過 cap。"""
    assert DAILY_FETCH_CAP == 30
    q, reason = compute_daily_fetch_quota(pending_count=0, available_quota=50)
    assert q == 30
    assert reason == "ok"


def test_backpressure_boundaries(tmp_path: Path):
    """A3 & D1：待預審 29 可抓、30 抓取量 0、31 抓取量 0；NO_STATUS 不計入待預審。"""
    c29 = _write_candidates(tmp_path / "c29", 29, non_candidate_count=1)
    assert count_pending_candidates(c29) == 29
    q29, _ = compute_daily_fetch_quota(count_pending_candidates(c29))
    assert q29 == 30

    c30 = _write_candidates(tmp_path / "c30", 30, non_candidate_count=1)
    assert count_pending_candidates(c30) == 30
    q30, r30 = compute_daily_fetch_quota(count_pending_candidates(c30))
    assert q30 == 0
    assert "backpressure" in r30

    c31 = _write_candidates(tmp_path / "c31", 31, non_candidate_count=1)
    q31, _ = compute_daily_fetch_quota(count_pending_candidates(c31))
    assert q31 == 0


def test_dry_run_makes_zero_network_calls(tmp_path: Path):
    """A4：dry-run 不發出任何網路請求（fetch_fn 呼叫次數為 0）。"""
    al_path = _write_allowlist(tmp_path / "al.json", "approved")
    cdir = _write_candidates(tmp_path / "cands", 5)
    mock_fetch = MagicMock()

    res = run_daily_fetch(
        ["https://medlineplus.gov/ency/article/000001.htm"],
        dry_run=True,
        candidates_dir=cdir,
        allowlist_path=al_path,
        fetch_fn=mock_fetch,
    )
    assert res["dry_run"] is True
    assert res["planned"] == ["https://medlineplus.gov/ency/article/000001.htm"]
    assert res["fetched"] == []
    assert mock_fetch.call_count == 0
