"""Phase 74: FAQ 管線（gap_check 未覆蓋主題寫入 ctx 與 plan_faq 合併）重現與回歸測試。"""

from __future__ import annotations

import sqlite3
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from src.batch.runner import BatchConfig, BatchContext, BatchSummary, _stage_gap_check, _stage_plan_faq


def _make_ctx(conn: sqlite3.Connection, tmp_path: Path, **cfg_overrides) -> BatchContext:
    cfg = BatchConfig(
        seed_path=tmp_path / "seed.json",
        snapshot_dir=tmp_path,
        soap_clinic_id="clinic-test",
        enable_gap_check=True,
        enable_web_discovery=False,
        max_pending=200,
        **cfg_overrides,
    )
    noop_logger = SimpleNamespace(
        info=lambda *a, **kw: None,
        warning=lambda *a, **kw: None,
        error=lambda *a, **kw: None,
    )
    return BatchContext(
        conn=conn,
        cfg=cfg,
        summary=BatchSummary(),
        llm_call=lambda *a, **kw: "",
        health_check=lambda: True,
        logger=noop_logger,
        clock=lambda: 0.0,
        start_time=0.0,
    )


def _init_faq_cache(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS faq_cache (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            clinic_id TEXT,
            question TEXT,
            answer TEXT,
            review_status TEXT DEFAULT 'pending',
            topic_key TEXT
        )
        """
    )


def test_t1_stage_gap_check_populates_ctx_uncovered_topics(tmp_path: Path):
    """T1: _stage_gap_check 應將 run_gap_check 回傳的未覆蓋主題寫入 ctx.gap_uncovered_topics。"""
    conn = sqlite3.connect(":memory:")
    ctx = _make_ctx(conn, tmp_path)
    fake_report = SimpleNamespace(
        total_topics=10,
        covered=7,
        partial=1,
        uncovered=2,
        inserted_pending=0,
        uncovered_topics=["慢性腎臟病飲食", "帶狀皰疹照護"],
    )
    with patch("src.batch.gap_checker.run_gap_check", return_value=fake_report):
        _stage_gap_check(ctx)

    topics = getattr(ctx, "gap_uncovered_topics", [])
    assert topics == ["慢性腎臟病飲食", "帶狀皰疹照護"]


def test_t1_plan_faq_merges_gap_uncovered_topics_without_web_discovery(tmp_path: Path):
    """T1: 即使 enable_web_discovery=False，_stage_plan_faq 仍應合併 ctx.gap_uncovered_topics。"""
    conn = sqlite3.connect(":memory:")
    _init_faq_cache(conn)
    ctx = _make_ctx(conn, tmp_path)
    ctx.seed = SimpleNamespace(topics=[])
    ctx.gap_uncovered_topics = ["慢性腎臟病飲食"]

    (tmp_path / "seed.json").write_text("[]", encoding="utf-8")
    with patch("src.batch.runner.has_review_status", return_value=True):
        _stage_plan_faq(ctx)

    planned = [
        t[0].topic.title if isinstance(t, tuple) else getattr(getattr(t, "topic", None), "title", "")
        for t in (ctx.planned_topics or [])
    ]
    assert any("慢性腎臟病飲食" in p for p in planned)
