"""單元測試：run_nightly_batch.main() 結尾自動呼叫漏斗報表且不影響結束碼。"""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest

from scripts import report_pipeline_funnel, run_nightly_batch


def _setup_minimal_main(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> list[str]:
    log_dir = tmp_path / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    db_file = tmp_path / "clinic.db"
    db_file.write_bytes(b"")

    monkeypatch.setattr(run_nightly_batch.sqlite3, "connect", lambda *a, **k: SimpleNamespace(close=lambda: None))
    monkeypatch.setattr(
        run_nightly_batch,
        "run_batch",
        lambda *a, **k: SimpleNamespace(
            status="completed",
            soap_sync_status="skipped",
            soap_distilled_count=0,
            soap_conditions=[],
            general_generated_count=0,
            general_skipped_count=0,
            faq_topics_planned=0,
            faq_topics_processed=0,
            faq_inserted=0,
            faq_rejected=0,
            faq_skipped_existing=0,
            trees_planned=0,
            trees_rebuilt=0,
            trees_unchanged=0,
            trees_skipped=0,
            prefill_generated=0,
            prefill_refreshed=0,
            prefill_protected_skipped=0,
            prefill_backlog=0,
            visual_autodraft_planned=0,
            visual_autodraft_generated=0,
            visual_autodraft_failed=0,
            trees_overwrote_handwritten=0,
            errors=0,
        ),
    )
    return ["--db", str(db_file), "--dry-run", "--log-dir", str(log_dir)]


def test_main_exit_code_unchanged_when_funnel_raises(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    argv = _setup_minimal_main(monkeypatch, tmp_path)

    def _boom(**_kwargs):
        raise RuntimeError("disk full")

    monkeypatch.setattr(report_pipeline_funnel, "generate_funnel_report", _boom)
    assert run_nightly_batch.main(argv) == 0


def test_main_exit_code_unchanged_when_funnel_alerts(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    argv = _setup_minimal_main(monkeypatch, tmp_path)

    monkeypatch.setattr(
        report_pipeline_funnel,
        "generate_funnel_report",
        lambda **_kwargs: ({"date": "2026-12-04"}, ["faq_generated", "videos_rendered"]),
    )
    assert run_nightly_batch.main(argv) == 0
