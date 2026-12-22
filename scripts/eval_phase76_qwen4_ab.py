#!/usr/bin/env python3
"""Phase 76D: 使用隔離副本庫進行 5 題 Qwen4 完整 3 幕動畫 (autodraft) A/B 實測對照（絕不寫入正式 clinic.db）。"""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

from src.pageindex.llm_client import get_active_model_id
from src.visual.autodraft import (
    autodraft_tree_to_pending,
    fetch_eligible_trees,
    normalize_tree_topic_key,
)
from src.visual.triage import classify_visual_triage


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _extract_scenes(ir_raw: Any) -> List[Dict[str, str]]:
    if isinstance(ir_raw, str):
        try:
            ir = json.loads(ir_raw)
        except Exception:
            return []
    elif isinstance(ir_raw, dict):
        ir = ir_raw
    else:
        return []
    scenes = ir.get("scenes") or []
    out: List[Dict[str, str]] = []
    for idx, sc in enumerate(scenes, 1):
        if not isinstance(sc, dict):
            continue
        out.append(
            {
                "idx": str(idx),
                "bp": str(sc.get("blueprint") or ""),
                "title": str(sc.get("title") or ""),
                "caption": str(sc.get("caption") or ""),
            }
        )
    return out


def main() -> int:
    prod_db = REPO_ROOT / "clinic.db"
    dump_sql = REPO_ROOT / "db" / "clinic_dump.sql"
    pre_hash = _sha256(prod_db) if prod_db.is_file() else "MISSING"

    active_model = get_active_model_id()

    with tempfile.TemporaryDirectory(prefix="clinic_p76_ab_") as tmp:
        os.chmod(tmp, 0o700)
        replica_db = Path(tmp) / "clinic_p76_ab.db"
        subprocess.run(
            [
                sys.executable,
                str(REPO_ROOT / "scripts" / "clinic_db_dump.py"),
                "restore",
                "--dump",
                str(dump_sql),
                "--out",
                str(replica_db),
            ],
            check=True,
            cwd=str(REPO_ROOT),
        )

        conn = sqlite3.connect(str(replica_db))
        conn.row_factory = sqlite3.Row

        # 1. 取得所有已核准推理樹並對應 topic_key
        eligible_trees = fetch_eligible_trees(conn)
        tree_by_topic: Dict[str, Dict[str, Any]] = {}
        for tr in eligible_trees:
            tk = normalize_tree_topic_key(tr["doc_id"])
            tree_by_topic[tk] = tr

        # 2. 找出既有 visual_assets 中有對應推理樹者，依舊分流（黃燈優先）與舊分數由低到高排序挑 5 題
        rows = conn.execute(
            "SELECT id, clinic_id, topic_key, title, ir_json, review_status FROM visual_assets ORDER BY id DESC"
        ).fetchall()

        candidates = []
        seen_tk = set()
        for r in rows:
            tk = r["topic_key"]
            if not tk or tk in seen_tk or tk not in tree_by_topic:
                continue
            seen_tk.add(tk)
            old_t = classify_visual_triage(r["ir_json"], r["title"] or tk, tree=tree_by_topic[tk])
            candidates.append((r, tree_by_topic[tk], old_t))

        candidates.sort(
            key=lambda x: (0 if x[2]["triage_tier"] == "yellow" else 1, x[2]["alignment_score_raw"])
        )
        sample = candidates[:5]

        lines: List[str] = [
            "# Phase 76D：Qwen4 副本庫 5 題完整動畫 (autodraft) A/B 實測對照報告",
            "",
            f"- 偵測本機模型：`{active_model or 'offline'}`",
            f"- 正式庫 `clinic.db` 前置 SHA-256：`{pre_hash}`",
            "",
            "## 一、5 題分數與速度對照總表",
            "",
            "| # | Topic Key | 主題名稱 | 舊分流 / 舊分數 | Qwen4 新分流 / 新分數 | 結果狀態 | 耗時(s) |",
            "| :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
        ]

        detail_blocks: List[str] = ["", "## 二、逐題新舊 3 幕中文字幕對照", ""]

        for idx, (old_row, tree, old_t) in enumerate(sample, 1):
            tk = old_row["topic_key"]
            title = old_row["title"] or tk
            old_scenes = _extract_scenes(old_row["ir_json"])

            # 僅於臨時副本庫移除舊列以觸發全新 Qwen4 autodraft
            conn.execute("DELETE FROM visual_assets WHERE topic_key = ?", (tk,))
            conn.commit()

            t0 = time.monotonic()
            res = autodraft_tree_to_pending(conn, tree)
            dt = time.monotonic() - t0

            new_row = conn.execute(
                "SELECT title, ir_json FROM visual_assets WHERE topic_key = ? ORDER BY id DESC LIMIT 1",
                (tk,),
            ).fetchone()

            if new_row is not None:
                new_t = classify_visual_triage(new_row["ir_json"], new_row["title"] or title, tree=tree)
                new_scenes = _extract_scenes(new_row["ir_json"])
                new_col = f"{'🟢 green' if new_t['triage_tier'] == 'green' else '🟡 yellow'} / {new_t['alignment_score_raw']:.2f}"
                new_reasons = "；".join(new_t.get("triage_reasons") or []) or "無"
            else:
                new_scenes = []
                new_col = f"❌ {res.get('code') or res.get('status')}"
                new_reasons = str(res)

            old_col = f"{'🟢 green' if old_t['triage_tier'] == 'green' else '🟡 yellow'} / {old_t['alignment_score_raw']:.2f}"
            old_reasons = "；".join(old_t.get("triage_reasons") or []) or "無"

            lines.append(
                f"| {idx} | `{tk}` | {title} | {old_col} | {new_col} | `{res.get('status')}` | {dt:.2f} |"
            )

            detail_blocks.append(f"### {idx}. {title} (`{tk}`)")
            detail_blocks.append(f"- **舊版判定**：{old_col}（原因：{old_reasons}）")
            detail_blocks.append(f"- **Qwen4 新版判定**：{new_col}（耗時 `{dt:.2f}s`；原因：{new_reasons}）")
            detail_blocks.append("")
            detail_blocks.append("**舊版 3 幕字幕**：")
            for sc in old_scenes:
                detail_blocks.append(f"- 幕 {sc['idx']}（`{sc['bp']}`）**{sc['title']}**：{sc['caption']}")
            detail_blocks.append("")
            detail_blocks.append("**Qwen4 新版 3 幕字幕**：")
            if new_scenes:
                for sc in new_scenes:
                    detail_blocks.append(f"- 幕 {sc['idx']}（`{sc['bp']}`）**{sc['title']}**：{sc['caption']}")
            else:
                detail_blocks.append(f"- （未生成：{res}）")
            detail_blocks.append("")

        conn.close()

    post_hash = _sha256(prod_db) if prod_db.is_file() else "MISSING"
    lines.extend(detail_blocks)
    lines.extend(
        [
            "---",
            f"- 正式庫 `clinic.db` 後置 SHA-256：`{post_hash}`（`{'UNCHANGED_OK' if pre_hash == post_hash else 'CHANGED_ERROR'}`）",
        ]
    )

    report_path = (
        REPO_ROOT
        / ".planning"
        / "phases"
        / "76-nightly-pipeline-triage-remotion"
        / "76D-AB-REPORT.md"
    )
    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Report written to {report_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
