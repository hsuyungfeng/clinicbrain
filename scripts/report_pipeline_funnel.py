"""每日管線漏斗報表與連續零值告警腳本。"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path
from typing import Any, Optional

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def parse_nightly_log(log_path: Path) -> dict[str, int]:
    """從單一 nightly log 解析各段計數。"""
    counts = {
        "candidates": 0,
        "fetched": 0,
        "unchanged": 0,
        "distilled": 0,
        "faq_generated": 0,
        "videos_rendered": 0,
    }
    for line in log_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        if "web_discovery_stage_completed " in line:
            try:
                payload = json.loads(line.split("web_discovery_stage_completed ", 1)[1])
                counts["candidates"] = int(payload.get("candidates", 0))
                counts["fetched"] = int(payload.get("fetched", 0))
                counts["unchanged"] = int(payload.get("unchanged", 0))
                counts["distilled"] = int(payload.get("distilled", 0))
            except Exception:
                pass
        elif "batch_summary " in line:
            try:
                payload = json.loads(line.split("batch_summary ", 1)[1])
                counts["faq_generated"] = int(payload.get("faq_generated_count", payload.get("general_generated_count", 0)))
                counts["videos_rendered"] = int(payload.get("videos_rendered", 0))
            except Exception:
                pass
    return counts


def generate_funnel_report(
    *,
    log_dir: Path,
    out_dir: Path,
    report_date: Optional[str] = None,
) -> tuple[dict[str, Any], list[str]]:
    """彙整最近日誌並檢查連續兩晚為 0 之階段。"""
    logs = sorted(log_dir.glob("nightly-*.log"))
    daily = []
    for p in logs[-2:]:
        daily.append({"log": p.name, "counts": parse_nightly_log(p)})

    zero_alerts: list[str] = []
    if len(daily) >= 2:
        prev_c, curr_c = daily[-2]["counts"], daily[-1]["counts"]
        for stage in ("faq_generated", "videos_rendered"):
            if prev_c.get(stage, 0) == 0 and curr_c.get(stage, 0) == 0:
                zero_alerts.append(stage)

    today_str = report_date or date.today().isoformat()
    out_dir.mkdir(parents=True, exist_ok=True)
    report = {
        "date": today_str,
        "days": daily,
        "consecutive_zero_alerts": zero_alerts,
    }
    (out_dir / f"{today_str}.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    if zero_alerts:
        alert_line = f"{today_str} CONSECUTIVE_ZERO_ALERT stages={','.join(zero_alerts)}\n"
        with (out_dir / "alerts.log").open("a", encoding="utf-8") as fh:
            fh.write(alert_line)
    return report, zero_alerts


def main(argv: Optional[list[str]] = None) -> int:
    p = argparse.ArgumentParser(description="產出每日管線漏斗報表並檢查連續零值告警")
    p.add_argument("--log-dir", type=str, default=str(PROJECT_ROOT / "logs" / "nightly_batch"))
    p.add_argument("--out-dir", type=str, default=str(PROJECT_ROOT / "logs" / "funnel"))
    p.add_argument("--date", type=str, default=None)
    args = p.parse_args(argv)

    report, alerts = generate_funnel_report(
        log_dir=Path(args.log_dir),
        out_dir=Path(args.out_dir),
        report_date=args.date,
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 2 if alerts else 0


if __name__ == "__main__":
    raise SystemExit(main())
