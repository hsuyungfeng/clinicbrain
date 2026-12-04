"""夜間批次整合之網路發現階段（web_discovery）。"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Optional


@dataclass
class WebStageSummary:
    """網路發現階段執行摘要。"""

    status: str = "completed"
    candidates: int = 0
    fetched: int = 0
    unchanged: int = 0
    distilled: int = 0
    faq_inserted: int = 0
    trees_written: int = 0
    budget_seconds: float = 0.0


def compute_web_stage_budget(time_budget_seconds: float, remaining_seconds: float) -> float:
    """網路階段預算上限為總預算 40%，且不超過剩餘時間。"""
    cap = 0.4 * max(0.0, float(time_budget_seconds))
    return max(0.0, min(cap, float(remaining_seconds)))


def run_web_discovery_stage(
    ctx: Any,
    *,
    remaining_seconds: Optional[float] = None,
    batch_fn: Optional[Callable[..., dict[str, Any]]] = None,
) -> WebStageSummary:
    """執行夜間網路發現階段（與 Prefect 互斥並受 40% 時間預算限制）。"""
    cfg = getattr(ctx, "cfg", None) or ctx.config
    if not getattr(cfg, "enable_web_discovery", False):
        return WebStageSummary(status="disabled")

    owner = getattr(cfg, "web_stage_owner", "nightly")
    if owner != "nightly":
        ctx.logger.info("web_discovery_stage_skipped", owner=owner)
        return WebStageSummary(status="skipped_owner")

    total_budget = float(getattr(cfg, "time_budget_seconds", 3600.0))
    rem = total_budget if remaining_seconds is None else float(remaining_seconds)
    stage_budget = compute_web_stage_budget(total_budget, rem)
    if stage_budget <= 0.0:
        ctx.logger.warning("web_stage_budget_exhausted", budget=stage_budget)
        return WebStageSummary(status="budget_exhausted", budget_seconds=0.0)

    if batch_fn is None:
        from scripts.run_web_research_batch import DEFAULT_SOURCE_DB, PROD_DB_PATH, run_batch

        db_file = Path(ctx.conn.execute("PRAGMA database_list").fetchone()[2] or str(PROD_DB_PATH))
        raw = run_batch(
            db_path=db_file,
            source_db=DEFAULT_SOURCE_DB,
            daily_slice=int(getattr(cfg, "web_daily_slice", 25)),
            time_budget_seconds=stage_budget,
            dry_run=bool(getattr(cfg, "dry_run", False)),
        )
    else:
        raw = batch_fn(
            time_budget_seconds=stage_budget,
            dry_run=bool(getattr(cfg, "dry_run", False)),
        )

    summary = WebStageSummary(
        status=str(raw.get("status", "completed")),
        candidates=int(raw.get("candidates_loaded", 0)),
        fetched=int(raw.get("processed", 0)),
        unchanged=int(raw.get("skipped_unchanged", 0)),
        distilled=int(raw.get("distilled", 0)),
        faq_inserted=int(raw.get("faq_inserted", 0)),
        trees_written=int(raw.get("trees_written", 0)),
        budget_seconds=stage_budget,
    )
    ctx.logger.info(
        "web_discovery_stage_completed",
        status=summary.status,
        candidates=summary.candidates,
        fetched=summary.fetched,
        unchanged=summary.unchanged,
        distilled=summary.distilled,
        faq_inserted=summary.faq_inserted,
        trees_written=summary.trees_written,
    )
    return summary
