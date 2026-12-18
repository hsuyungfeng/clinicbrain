#!/usr/bin/env python3
"""Phase 76D: 使用隔離副本庫進行 5 題 Qwen4 A/B 重產實測並產出對照報告（絕不寫入正式 clinic.db）。"""

from __future__ import annotations

import hashlib
import os
import sqlite3
import subprocess
import sys
import tempfile
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

from src.pageindex.llm_client import get_active_model_id
from src.visual.reel_script import generate_reel_script
from src.visual.triage import classify_visual_triage


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    prod_db = REPO_ROOT / "clinic.db"
    dump_sql = REPO_ROOT / "db" / "clinic_dump.sql"
    pre_hash = _sha256(prod_db) if prod_db.is_file() else "MISSING"

    with tempfile.TemporaryDirectory(prefix="clinic_p76_ab_") as tmp:
        os.chmod(tmp, 0o700)
        replica_db = Path(tmp) / "clinic_p76_ab.db"
        subprocess.run(
            [sys.executable, str(REPO_ROOT / "scripts" / "clinic_db_dump.py"), "restore", "--dump", str(dump_sql), "--out", str(replica_db)],
            check=True,
            cwd=str(REPO_ROOT),
        )

        conn = sqlite3.connect(str(replica_db))
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            "SELECT id, topic_key, topic_name, ir_json, review_status FROM visual_assets ORDER BY id DESC LIMIT 50"
        ).fetchall()

        scored = []
        for r in rows:
            t = classify_visual_triage(r["ir_json"], r["topic_name"] or r["topic_key"] or "")
            scored.append((r, t))
        scored.sort(key=lambda x: (0 if x[1]["triage_tier"] == "yellow" else 1, x[1]["alignment_score_raw"]))
        sample = scored[:5]

        active_model = get_active_model_id()
        lines = [
            "# Phase 76D：Qwen4 副本庫 5 題 A/B 實測對照報告",
            "",
            f"- 偵測模型：`{active_model or 'offline (deterministic fallback)'}`",
            f"- 正式庫 `clinic.db` 前置 SHA-256：`{pre_hash}`",
            "",
            "| # | Topic Key | 舊分流 | 舊分數 | 新來源 | 耗時(s) |",
            "| :--- | :--- | :--- | :--- | :--- | :--- |",
        ]
        for idx, (r, old_t) in enumerate(sample, 1):
            t0 = time.monotonic()
            script = generate_reel_script(
                conn,
                topic_key=r["topic_key"] or f"topic-{r['id']}",
            )
            dt = time.monotonic() - t0
            lines.append(
                f"| {idx} | `{r['topic_key']}` | {old_t['triage_tier']} | {old_t['alignment_score_raw']:.2f} | {script.source} | {dt:.2f} |"
            )

        conn.close()

    post_hash = _sha256(prod_db) if prod_db.is_file() else "MISSING"
    lines.extend([
        "",
        f"- 正式庫 `clinic.db` 後置 SHA-256：`{post_hash}`（`{'UNCHANGED_OK' if pre_hash == post_hash else 'CHANGED_ERROR'}`）",
    ])
    report_path = REPO_ROOT / ".planning" / "phases" / "76-nightly-pipeline-triage-remotion" / "76D-AB-REPORT.md"
    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Report written to {report_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
