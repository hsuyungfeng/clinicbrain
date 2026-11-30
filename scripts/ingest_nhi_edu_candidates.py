#!/usr/bin/env python3
"""Phase 63 群 A：把接地候選的 edu_json 寫回 clinic.db（可備份、可回復、可乾跑）。

紅線（見 .planning/phases/63-nhi-edu-ingestion/63-PLAN.md）：
- 僅寫目標列的 `edu_json` 與 `edu_updated_at` 兩欄（D4：不動 content_version / review_status / 其他欄位）。
- 不動非目標列（含 176 略過集）。golden/blind/manifest 全程不觸及。
- 寫入前必備份：整庫複製 clinic.db.bak + 逐支舊 edu_json 匯出，供 rollback。
- 預設冪等：目標 edu_json 已等於候選且候選 applied==true 則跳過（--allow-reingest 可強制）。
- `--dry-run` 不寫 DB、不備份，只產差異報告。

用法：
  # 乾跑（不寫、產報告）
  python scripts/ingest_nhi_edu_candidates.py --dry-run
  # 正式入庫（使用者「寫入」令後）
  python scripts/ingest_nhi_edu_candidates.py
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import sqlite3
import sys
from typing import Any, Dict, List, Optional, Tuple

PROJECT_ROOT = Path(__file__).resolve().parents[1]

DEFAULT_CLINIC_DB = PROJECT_ROOT / "clinic.db"
DEFAULT_CANDIDATES_DIR = PROJECT_ROOT / "data" / "icd10" / "_nhi_edu_candidates"
DEFAULT_BACKUP_ROOT = PROJECT_ROOT / "data" / "icd10" / "_nhi_edu_ingest_backup"
DEFAULT_DRYRUN_REPORT = (
    PROJECT_ROOT / ".planning" / "phases" / "63-nhi-edu-ingestion" / "63-INGEST-DRYRUN.md"
)

# 入庫只寫這兩欄（D4）
WRITE_COLUMNS = ("edu_json", "edu_updated_at")


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def utc_stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def canonical_edu(edu: Dict[str, Any]) -> str:
    """與 DB 既有序列化一致：ensure_ascii=False、預設分隔、保留鍵序。"""
    return json.dumps(edu, ensure_ascii=False)


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def iter_candidate_files(candidates_dir: Path) -> List[Path]:
    return sorted(
        p
        for p in candidates_dir.glob("*.json")
        if not p.name.startswith("_")
    )


def load_candidate(path: Path) -> Dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def validate_candidate(cand: Dict[str, Any], db_topics: set) -> Tuple[bool, str]:
    """前置驗證。回傳 (ok, reason)。"""
    tk = cand.get("topic_key")
    if not tk:
        return False, "missing_topic_key"
    if cand.get("status") != "candidate":
        return False, f"status_not_candidate:{cand.get('status')}"
    safety = cand.get("safety") or {}
    if not (safety.get("passed") is True or safety.get("status") == "PASS"):
        return False, "safety_not_passed"
    edu = cand.get("edu_json")
    if not isinstance(edu, dict) or not edu:
        return False, "edu_json_empty_or_bad"
    if edu.get("topic_key") != tk:
        return False, "edu_topic_key_mismatch"
    if tk not in db_topics:
        return False, "no_target_row"
    return True, "ok"


def _changed_sections(old_edu: Optional[Dict[str, Any]], new_edu: Dict[str, Any]) -> List[str]:
    if not isinstance(old_edu, dict):
        return ["<全部（舊版無法解析）>"]
    changed = []
    for k in new_edu.keys():
        if old_edu.get(k) != new_edu.get(k):
            changed.append(k)
    for k in old_edu.keys():
        if k not in new_edu and k not in changed:
            changed.append(f"-{k}")
    return changed


def plan_actions(
    candidate_paths: List[Path],
    conn: sqlite3.Connection,
    allow_reingest: bool,
) -> List[Dict[str, Any]]:
    """盤點每支候選的動作，不寫 DB。"""
    db_topics = {r[0] for r in conn.execute("SELECT topic_key FROM visual_assets")}
    actions: List[Dict[str, Any]] = []
    for path in candidate_paths:
        try:
            cand = load_candidate(path)
        except Exception as exc:  # noqa: BLE001
            actions.append({"path": str(path), "topic_key": path.stem,
                            "action": "skip", "reason": f"load_error:{exc}"})
            continue
        tk = cand.get("topic_key", path.stem)
        ok, reason = validate_candidate(cand, db_topics)
        if not ok:
            actions.append({"path": str(path), "topic_key": tk,
                            "action": "skip", "reason": reason})
            continue
        new_edu = cand["edu_json"]
        new_str = canonical_edu(new_edu)
        row = conn.execute(
            "SELECT edu_json FROM visual_assets WHERE topic_key=?", (tk,)
        ).fetchone()
        old_str = row[0] if row else None
        try:
            old_edu = json.loads(old_str) if old_str else None
        except Exception:  # noqa: BLE001
            old_edu = None
        already = (old_str == new_str) and bool(cand.get("applied"))
        if already and not allow_reingest:
            actions.append({"path": str(path), "topic_key": tk,
                            "action": "skip", "reason": "already_ingested"})
            continue
        actions.append({
            "path": str(path),
            "topic_key": tk,
            "action": "ingest",
            "reason": "reingest" if (old_str == new_str) else "update",
            "changed_sections": _changed_sections(old_edu, new_edu),
            "new_edu_str": new_str,
        })
    return actions


def do_backup(db_path: Path, backup_dir: Path, ingest_actions: List[Dict[str, Any]],
              conn: sqlite3.Connection) -> Dict[str, Any]:
    """整庫複製 + 逐支舊 edu 匯出。回傳備份清單。"""
    backup_dir.mkdir(parents=True, exist_ok=True)
    old_edu_dir = backup_dir / "old_edu"
    old_edu_dir.mkdir(parents=True, exist_ok=True)
    # 整庫複製（先嘗試 checkpoint flush WAL；非 WAL 模式無害）
    try:
        conn.execute("PRAGMA wal_checkpoint(FULL)")
    except sqlite3.Error:
        pass
    db_bak = backup_dir / "clinic.db.bak"
    shutil.copy2(db_path, db_bak)
    # 逐支舊 edu
    for act in ingest_actions:
        tk = act["topic_key"]
        row = conn.execute(
            "SELECT edu_json, edu_updated_at FROM visual_assets WHERE topic_key=?", (tk,)
        ).fetchone()
        payload = {
            "topic_key": tk,
            "edu_json": row[0] if row else None,
            "edu_updated_at": row[1] if row else None,
        }
        (old_edu_dir / f"{tk}.json").write_text(
            json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    manifest = {
        "created_at_utc": utc_now_iso(),
        "db_bak": str(db_bak),
        "db_bak_sha256": sha256_file(db_bak),
        "topics": [a["topic_key"] for a in ingest_actions],
        "count": len(ingest_actions),
    }
    (backup_dir / "backup_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return manifest


def apply_ingest(db_path: Path, ingest_actions: List[Dict[str, Any]]) -> Tuple[int, List[str]]:
    """單一 transaction 寫入；回傳 (成功數, 錯誤清單)。整批任一列命中數!=1 即 rollback。"""
    errors: List[str] = []
    now = utc_now_iso()
    conn = sqlite3.connect(db_path)
    try:
        conn.execute("BEGIN")
        done = 0
        for act in ingest_actions:
            tk = act["topic_key"]
            cur = conn.execute(
                "UPDATE visual_assets SET edu_json=?, edu_updated_at=? WHERE topic_key=?",
                (act["new_edu_str"], now, tk),
            )
            if cur.rowcount != 1:
                errors.append(f"{tk}: rowcount={cur.rowcount} (預期 1)")
            else:
                done += 1
        if errors:
            conn.execute("ROLLBACK")
            return 0, errors
        conn.execute("COMMIT")
        return done, errors
    except sqlite3.Error as exc:
        try:
            conn.execute("ROLLBACK")
        except sqlite3.Error:
            pass
        return 0, [f"db_error:{exc}"]
    finally:
        conn.close()


def stamp_candidates(ingest_actions: List[Dict[str, Any]], sha_before: str, sha_after: str) -> None:
    now = utc_now_iso()
    for act in ingest_actions:
        path = Path(act["path"])
        try:
            cand = load_candidate(path)
        except Exception:  # noqa: BLE001
            continue
        cand["applied"] = True
        cand["applied_at"] = now
        cand["applied_db_sha_before"] = sha_before
        cand["applied_db_sha_after"] = sha_after
        path.write_text(json.dumps(cand, ensure_ascii=False, indent=2), encoding="utf-8")


def write_dryrun_report(report_path: Path, actions: List[Dict[str, Any]], db_path: Path) -> None:
    ingest = [a for a in actions if a["action"] == "ingest"]
    skip = [a for a in actions if a["action"] == "skip"]
    from collections import Counter
    skip_reasons = Counter(a["reason"] for a in skip)
    lines = [
        "# 63-INGEST-DRYRUN — 入庫乾跑差異報告（群 A）",
        "",
        f"- 產生時間：{utc_now_iso()}",
        f"- 來源候選目錄：`data/icd10/_nhi_edu_candidates/`",
        f"- 目標 DB：`{db_path.name}`（乾跑，未寫入）",
        f"- **將入庫：{len(ingest)} 支｜跳過：{len(skip)} 支**",
        "",
        "## 跳過原因統計",
        *([f"- `{r}`：{n}" for r, n in skip_reasons.most_common()] or ["- （無）"]),
        "",
        "## 將入庫清單（逐支變更欄位）",
        "",
        "| topic_key | 動作 | 變更段落 |",
        "| :-- | :-- | :-- |",
    ]
    for a in ingest:
        secs = "、".join(a.get("changed_sections") or []) or "（無差異，--allow-reingest）"
        lines.append(f"| `{a['topic_key']}` | {a['reason']} | {secs} |")
    if skip:
        lines += ["", "## 跳過清單", "", "| topic_key | 原因 |", "| :-- | :-- |"]
        for a in skip:
            lines.append(f"| `{a['topic_key']}` | {a['reason']} |")
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    # JSON 版
    report_path.with_suffix(".json").write_text(
        json.dumps({"ingest": [{k: v for k, v in a.items() if k != "new_edu_str"} for a in ingest],
                    "skip": skip, "generated_at": utc_now_iso()},
                   ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Phase 63 群 A：接地候選 edu_json 入庫")
    p.add_argument("--candidates-dir", type=Path, default=DEFAULT_CANDIDATES_DIR)
    p.add_argument("--db", type=Path, default=DEFAULT_CLINIC_DB)
    p.add_argument("--backup-dir", type=Path, default=None,
                   help="預設 data/icd10/_nhi_edu_ingest_backup/<ts>/")
    p.add_argument("--dry-run", action="store_true", help="不寫 DB、不備份，只產報告")
    p.add_argument("--resume", action="store_true", help="續跑（跳過已入庫者；與預設冪等相同）")
    p.add_argument("--topics", type=str, default=None, help="僅處理這些 topic_key（逗號分隔）")
    p.add_argument("--allow-reingest", action="store_true", help="強制覆寫已一致者")
    p.add_argument("--report", type=Path, default=DEFAULT_DRYRUN_REPORT)
    return p.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(argv)
    if not args.db.exists():
        print(f"[ERR] DB 不存在：{args.db}", file=sys.stderr)
        return 2
    candidate_paths = iter_candidate_files(args.candidates_dir)
    if args.topics:
        wanted = {t.strip() for t in args.topics.split(",") if t.strip()}
        candidate_paths = [p for p in candidate_paths if p.stem in wanted]
    if not candidate_paths:
        print("[WARN] 無候選可處理", file=sys.stderr)
        return 0

    # 盤點（唯讀）
    ro = sqlite3.connect(f"file:{args.db}?mode=ro", uri=True)
    try:
        actions = plan_actions(candidate_paths, ro, args.allow_reingest)
    finally:
        ro.close()
    ingest = [a for a in actions if a["action"] == "ingest"]
    skip = [a for a in actions if a["action"] == "skip"]

    if args.dry_run:
        write_dryrun_report(args.report, actions, args.db)
        print(f"[DRY-RUN] 將入庫 {len(ingest)} 支、跳過 {len(skip)} 支；報告：{args.report}")
        return 0

    if not ingest:
        print(f"[OK] 無需入庫（跳過 {len(skip)} 支，可能皆已入庫）")
        return 0

    # 備份
    backup_dir = args.backup_dir or (DEFAULT_BACKUP_ROOT / utc_stamp())
    rw = sqlite3.connect(args.db)
    try:
        manifest = do_backup(args.db, backup_dir, ingest, rw)
    finally:
        rw.close()
    sha_before = sha256_file(args.db)
    print(f"[BACKUP] {backup_dir}（整庫 + {manifest['count']} 支舊 edu）")

    # 寫入
    done, errors = apply_ingest(args.db, ingest)
    if errors:
        print(f"[FAIL] 入庫失敗，已 rollback：{errors[:5]}", file=sys.stderr)
        print(f"       可用備份回復：{backup_dir}/clinic.db.bak", file=sys.stderr)
        return 1
    sha_after = sha256_file(args.db)
    stamp_candidates(ingest, sha_before, sha_after)
    print(f"[OK] 入庫 {done} 支完成（跳過 {len(skip)}）。DB sha {sha_before[:12]}→{sha_after[:12]}")
    print(f"     回復指令：python scripts/rollback_nhi_edu_ingest.py --backup-dir {backup_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
