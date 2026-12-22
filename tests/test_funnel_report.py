"""單元測試：scripts/report_pipeline_funnel.py"""

from __future__ import annotations

from pathlib import Path

from scripts.report_pipeline_funnel import generate_funnel_report


def test_funnel_report_triggers_alert_on_consecutive_zeros(tmp_path: Path) -> None:
    log_dir = tmp_path / "nightly_batch"
    out_dir = tmp_path / "funnel"
    log_dir.mkdir()

    (log_dir / "nightly-20261203-033000.log").write_text(
        '2026-12-03T03:30:00 INFO batch_summary {"faq_generated_count": 0, "videos_rendered": 0}\n',
        encoding="utf-8",
    )
    (log_dir / "nightly-20261204-033002.log").write_text(
        '2026-12-04T03:30:02 INFO batch_summary {"faq_generated_count": 0, "videos_rendered": 0}\n',
        encoding="utf-8",
    )

    report, alerts = generate_funnel_report(log_dir=log_dir, out_dir=out_dir, report_date="2026-12-04")
    assert "faq_generated" in alerts
    assert "videos_rendered" in alerts
    assert (out_dir / "2026-12-04.json").exists()
    assert (out_dir / "alerts.log").exists()
