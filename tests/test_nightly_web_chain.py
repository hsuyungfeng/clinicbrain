"""單元測試：夜間批次整合網路發現階段（預算、互斥與主題合併）。"""

from __future__ import annotations

import logging
from types import SimpleNamespace

from src.batch.patient_prefill_plan import merge_topic_sources
from src.batch.web_discovery_stage import compute_web_stage_budget, run_web_discovery_stage


def test_compute_web_stage_budget_caps_at_40_percent() -> None:
    assert compute_web_stage_budget(1000.0, 900.0) == 400.0
    assert compute_web_stage_budget(1000.0, 250.0) == 250.0
    assert compute_web_stage_budget(100.0, 0.0) == 0.0


def test_run_web_discovery_stage_skips_when_owner_is_prefect() -> None:
    ctx = SimpleNamespace(
        config=SimpleNamespace(
            enable_web_discovery=True,
            web_stage_owner="prefect",
            time_budget_seconds=1000.0,
            dry_run=True,
        ),
        logger=logging.getLogger("test_nightly_web_chain"),
    )
    summary = run_web_discovery_stage(ctx)
    assert summary.status == "skipped_owner"


def test_merge_topic_sources_deduplicates_and_truncates() -> None:
    merged = merge_topic_sources(
        cache_misses=[("玻尿酸", 10), ("肉毒桿菌", 5), ("皮秒雷射", 3)],
        gap_uncovered=["肉毒桿菌", "音波拉提", "玻尿酸"],
        max_topics=3,
    )
    assert len(merged) == 3
    assert len(set(merged)) == 3
    assert merged[0] == "玻尿酸"


def test_stage_plan_faq_merges_cache_misses_only_with_web_discovery_and_merges_gap() -> None:
    import sqlite3
    from pathlib import Path
    from types import SimpleNamespace
    from unittest.mock import patch
    seed = SimpleNamespace(topics=[], keyword_map={})
    from src.batch.runner import BatchConfig, BatchSummary, _stage_plan_faq

    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE faq_cache (clinic_id TEXT, topic_key TEXT, question TEXT, review_status TEXT)")
    fake_selection = SimpleNamespace(
        topics=[],
        stats_available=True,
        unmapped_keywords=[("皮秒雷射", 8)],
    )

    def _make_ctx(enable: bool) -> SimpleNamespace:
        cfg = BatchConfig(
            seed_path=Path("data/batch/faq_seeds.json"),
            snapshot_dir=Path("scratch/snapshots"),
            dry_run=True,
            max_faq_topics=5,
            enable_web_discovery=enable,
        )
        return SimpleNamespace(
            cfg=cfg,
            conn=conn,
            seed=seed,
            summary=BatchSummary(),
            logger=SimpleNamespace(info=lambda *a, **k: None, warning=lambda *a, **k: None),
            planned_topics=[],
            gap_uncovered_topics=["音波拉提"],
        )

    with patch("src.batch.runner.select_topics", return_value=fake_selection):
        ctx_off = _make_ctx(enable=False)
        _stage_plan_faq(ctx_off)
        planned_off_keys = [st.topic.topic_key for st, _ in ctx_off.planned_topics]
        assert "皮秒雷射" not in planned_off_keys
        assert "音波拉提" in planned_off_keys

        ctx_on = _make_ctx(enable=True)
        _stage_plan_faq(ctx_on)
        planned_keys = [st.topic.topic_key for st, _ in ctx_on.planned_topics]
        assert "皮秒雷射" in planned_keys
        assert "音波拉提" in planned_keys



def test_stage_web_discovery_continues_pipeline_when_disabled() -> None:
    """回歸測試：web_discovery 停用時不得讓 run_batch 提早結束（曾回傳 True 造成整晚空跑）。"""
    from unittest.mock import patch

    from src.batch import runner

    ctx = SimpleNamespace(
        cfg=SimpleNamespace(enable_web_discovery=False, web_stage_owner="nightly"),
        logger=logging.getLogger("test_nightly_web_chain"),
    )
    with patch("src.batch.web_discovery_stage.run_web_discovery_stage", return_value=None):
        assert runner._stage_web_discovery(ctx) is False


def test_run_batch_reaches_batch_summary_after_web_discovery(monkeypatch) -> None:
    """回歸測試：web_discovery 之後的階段必須執行，且最後寫入 batch_summary。"""
    import sqlite3
    from pathlib import Path
    from unittest.mock import patch

    from src.batch import runner
    from src.batch.runner import BatchConfig, BatchStage

    events: list[str] = []

    class _FakeLogger:
        def info(self, event: str, **_: object) -> None:
            events.append(event)

        def warning(self, event: str, **_: object) -> None:
            events.append(event)

        def error(self, event: str, **_: object) -> None:
            events.append(event)

    def _later_stage(ctx) -> bool:
        events.append("later_stage")
        return False

    monkeypatch.setattr(
        runner,
        "_BATCH_STAGES",
        (
            BatchStage("web_discovery", runner._stage_web_discovery),
            BatchStage("later", _later_stage),
        ),
    )
    cfg = BatchConfig(seed_path=Path("data/batch/faq_seeds.json"), snapshot_dir=Path("scratch/snapshots"), dry_run=True)
    conn = sqlite3.connect(":memory:")
    with patch("src.batch.web_discovery_stage.run_web_discovery_stage", return_value=None):
        summary = runner.run_batch(
            conn,
            cfg,
            llm_call=lambda p: "",
            health_check=lambda: None,
            logger=_FakeLogger(),
        )
    assert "later_stage" in events
    assert events[-1] == "batch_summary"
    assert summary.status == "completed"
