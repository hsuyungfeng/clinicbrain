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
