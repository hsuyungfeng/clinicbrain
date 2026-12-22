#!/usr/bin/env python3
"""引擎改版後只更新影片快取紀錄（meta sha256），不重新渲染。

背景（Phase 72，2026-12-16）：`video_queue._visual_engine_salt()` 以 visual_engine.js 的雜湊作為快取鹽，
引擎任何修改都會讓所有既有影片被判定過期而重新渲染。驗收時 5 支既有動畫以新舊引擎渲染出的 mp4
逐位元相同，因此符合下列條件的影片，可以直接把 meta 的 sha256 換成新引擎的值：

1. meta 的 sha256 正好等於「舊引擎鹽 + 目前 IR」的雜湊：對舊引擎而言是最新的；
2. IR 不含 Phase 72 新功能參數（文字卡 points／icons、警訊卡 red_flags、stage_notes、nerve_pathway），
   這些參數在新舊引擎下的畫面不同，必須真的重新渲染。

其餘影片一律不動，留給夜間批次照常重新渲染。預設只預演，加上 --apply 才會寫入，寫入前會先備份 meta。

用法：
  python scripts/refresh_video_cache_salt.py --old-engine /path/to/old/visual_engine.js
  python scripts/refresh_video_cache_salt.py --old-engine ... --apply --backup-dir backups/meta-YYYYMMDD
  （舊引擎檔可由 `git show <舊commit>:src/web/static/visual_engine.js > /tmp/old_engine.js` 取得）
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import sqlite3
import sys
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.visual.video_queue import DEFAULT_VIDEO_DIR, compute_ir_sha256  # noqa: E402

ASPECTS = ("landscape", "portrait")
# 含這些參數或版型的 IR，新舊引擎畫面不同，不得只改快取紀錄
NEW_FEATURE_MARKERS = ('"points"', '"icons"', '"icon"', '"red_flags"', '"stage_notes"', '"nerve_pathway"')


def hash_with_salt(ir: Any, salt: str) -> str:
    """與 video_queue.compute_ir_sha256 相同的算法，但使用指定的引擎鹽。"""
    canonical = json.dumps(ir, sort_keys=True, ensure_ascii=False)
    payload = f"{salt}:{canonical}" if salt else canonical
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def engine_salt_of(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()[:12]


def plan_refresh(conn: sqlite3.Connection, video_dir: Path, old_salt: str) -> list[dict[str, Any]]:
    """只讀規劃：逐支影片判斷 update／skip_current／leave_stale／leave_new_feature。"""
    plan: list[dict[str, Any]] = []
    for topic_key, ir_raw in conn.execute("SELECT topic_key, ir_json FROM visual_assets"):
        try:
            ir = json.loads(ir_raw) if isinstance(ir_raw, str) else ir_raw
        except Exception:
            continue
        ir_dump = json.dumps(ir, ensure_ascii=False)
        has_new_feature = any(m in ir_dump for m in NEW_FEATURE_MARKERS)
        new_hash = compute_ir_sha256(ir)
        old_hash = hash_with_salt(ir, old_salt)
        for aspect in ASPECTS:
            mp4 = Path(video_dir) / f"{topic_key}_{aspect}.mp4"
            meta = Path(video_dir) / f"{topic_key}_{aspect}.meta.json"
            if not (mp4.exists() and mp4.stat().st_size > 0 and meta.exists()):
                continue
            try:
                current = json.loads(meta.read_text(encoding="utf-8")).get("sha256")
            except Exception:
                continue
            if current == new_hash:
                action = "skip_current"
            elif current != old_hash:
                action = "leave_stale"
            elif has_new_feature:
                action = "leave_new_feature"
            else:
                action = "update"
            plan.append({"topic_key": topic_key, "aspect": aspect, "meta": str(meta),
                         "action": action, "new_sha256": new_hash})
    return plan


def apply_refresh(plan: list[dict[str, Any]], backup_dir: Path) -> int:
    """先把要修改的 meta 備份到 backup_dir，再以暫存檔替換的方式寫入新 sha256；回傳更新筆數。"""
    targets = [a for a in plan if a["action"] == "update"]
    backup_dir = Path(backup_dir)
    backup_dir.mkdir(parents=True, exist_ok=True)
    for a in targets:
        shutil.copy2(a["meta"], backup_dir / Path(a["meta"]).name)
    for a in targets:
        meta_path = Path(a["meta"])
        data = json.loads(meta_path.read_text(encoding="utf-8"))
        data["sha256"] = a["new_sha256"]
        tmp = meta_path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        tmp.replace(meta_path)
    return len(targets)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="引擎改版後只更新影片快取紀錄，不重新渲染")
    p.add_argument("--db", default=str(PROJECT_ROOT / "clinic.db"))
    p.add_argument("--video-dir", default=str(DEFAULT_VIDEO_DIR))
    p.add_argument("--old-engine", required=True, help="改版前的 visual_engine.js 檔案路徑")
    p.add_argument("--apply", action="store_true", help="實際寫入（預設只預演）")
    p.add_argument("--backup-dir", default=None, help="寫入前備份 meta 的目錄（--apply 時必填）")
    args = p.parse_args(argv)

    if args.apply and not args.backup_dir:
        print("錯誤：--apply 需要指定 --backup-dir", file=sys.stderr)
        return 2
    old_salt = engine_salt_of(Path(args.old_engine))
    conn = sqlite3.connect(f"file:{Path(args.db).resolve()}?mode=ro", uri=True)  # 只讀資料庫
    try:
        plan = plan_refresh(conn, Path(args.video_dir), old_salt)
    finally:
        conn.close()

    counts: dict[str, int] = {}
    for a in plan:
        counts[a["action"]] = counts.get(a["action"], 0) + 1
    print(f"舊引擎鹽 {old_salt}；影片 meta 共 {len(plan)} 份：{json.dumps(counts, ensure_ascii=False)}")
    if not args.apply:
        print("預演模式，未寫入。確認後加上 --apply --backup-dir <目錄>。")
        return 0
    n = apply_refresh(plan, Path(args.backup_dir))
    print(f"已更新 {n} 份 meta；備份於 {args.backup_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
