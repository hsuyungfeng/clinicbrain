"""夜間批次 CLI 的 gap 檢查輸入參數接線測試（scripts/run_nightly_batch.py）。

以 --dry-run 與臨時資料庫執行，run_batch 以假函式攔截 BatchConfig 後中止（main 會吞下例外並回傳 1）；不呼叫 LLM、不碰正式庫。
"""

import sqlite3
from pathlib import Path

import pytest

from scripts import run_nightly_batch


class _Captured(Exception):
    pass


def _run_and_capture_cfg(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, extra: list[str]):
    db = tmp_path / "t.db"
    sqlite3.connect(str(db)).close()
    box = {}

    def fake_run_batch(conn, cfg, **_):
        box["cfg"] = cfg
        raise _Captured()

    monkeypatch.setattr(run_nightly_batch, "run_batch", fake_run_batch)
    # main() 會攔下所有例外並回傳 1，故以 box 是否取得 cfg 判斷
    run_nightly_batch.main(
        ["--db", str(db), "--dry-run", "--log-dir", str(tmp_path / "logs"), *extra]
    )
    assert "cfg" in box, "未進入 run_batch（參數解析或前置檢查失敗）"
    return box["cfg"]


def test_gap_inputs_reach_batch_config(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    cfg = _run_and_capture_cfg(
        monkeypatch,
        tmp_path,
        [
            "--gap-icd-json", "data/icd10/agg.json",
            "--gap-trend-url", "https://a.example/rss",
            "--gap-trend-url", "https://b.example/rss",
            "--gap-allowlist", "data/trends/allow.json",
            "--gap-max-topics", "80",
            "--gap-max-trend-items", "10",
        ],
    )
    assert cfg.gap_max_topics == 80
    assert cfg.gap_max_trend_items == 10
    assert cfg.gap_icd_json_path == Path("data/icd10/agg.json")
    assert cfg.gap_trend_urls == ("https://a.example/rss", "https://b.example/rss")
    assert cfg.gap_allowlist_path == Path("data/trends/allow.json")


def test_gap_inputs_default_empty(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    cfg = _run_and_capture_cfg(monkeypatch, tmp_path, [])
    assert cfg.gap_icd_json_path is None
    assert cfg.gap_trend_urls == ()
    assert cfg.gap_allowlist_path is None
    assert cfg.gap_max_topics == 10
    assert cfg.gap_max_trend_items is None
