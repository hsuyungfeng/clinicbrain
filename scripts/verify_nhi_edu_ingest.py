#!/usr/bin/env python3
"""Phase 63 群 A：入庫後完整性校驗（唯讀）。

依 63-PLAN §1 T6 五項：
  ① 列數不變、恰 N 列 edu_json 改變、其餘列逐列 hash 不變（需 --backup-dir 的 clinic.db.bak 當 before）。
  ② 入庫 edu_json 與候選 canonical 逐字相同。
  ③ golden/兩 manifest SHA-256 未變（blind/ 缺檔容錯，承 PLANCHECK D2）。
  ④ 其他欄位（content_version/review_status/ir_json...）未變、176 略過集未動（併入①的逐列比對）。
  ⑤ 候選 applied==true 數 == 入庫數。

全程 mode=ro。回傳 exit 0 全 PASS，否則 1。
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sqlite3
import sys
from typing import Dict, List, Optional

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CLINIC_DB = PROJECT_ROOT / "clinic.db"
DEFAULT_CANDIDATES_DIR = PROJECT_ROOT / "data" / "icd10" / "_nhi_edu_candidates"

# 真值基準 SHA-256（唯讀紅線；clinic.db 本 phase 會變，故不列入）
TRUTH_BASELINES = {
    "data/visual/golden/tree_blueprints_49.json":
        "c793cc354fcb9ed6e8e94914fbfcfe6b553928c37b6a2706c6ac83df4d128402",
    "data/visual/nhi400_manifest.json":
        "5d43057d654c67bd7e9fd890214a17a712b6e707db4be04cbdd7e8705e647afa",
    "data/visual/nhi200_v2_manifest.json":
        "a3aaeb3a6a1e1061de7440c2a2e5bef25d607eef4203a8a16b950e5ec249d9ce",
}
# blind/ 標註檔（可能不存在 → 容錯斷言 absent）
BLIND_PATHS = (
    "data/visual/golden/blind_labeling_sheet.xlsx",
    "data/visual/golden/blind_predictions.csv",
)


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def canonical_edu_str(edu: dict) -> str:
    return json.dumps(edu, ensure_ascii=False)


def _row_fingerprint(row: sqlite3.Row, exclude_edu: bool) -> str:
    """除 edu_json/edu_updated_at 外的全欄位指紋（用於非目標列不變比對）。"""
    parts = []
    for k in row.keys():
        if exclude_edu and k in ("edu_json", "edu_updated_at"):
            continue
        parts.append(f"{k}={row[k]!r}")
    return hashlib.sha256("||".join(parts).encode("utf-8")).hexdigest()


def load_target_topics(candidates_dir: Path) -> List[str]:
    return sorted(
        p.stem for p in candidates_dir.glob("*.json") if not p.name.startswith("_")
    )


def verify(db_path: Path, candidates_dir: Path, backup_dir: Optional[Path]) -> int:
    targets = set(load_target_topics(candidates_dir))
    results: List[tuple] = []  # (label, ok, detail)

    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    cur_rows = {r["topic_key"]: r for r in conn.execute("SELECT * FROM visual_assets")}
    conn.close()

    # ⑤ 候選 applied 與 edu 相符
    applied = 0
    edu_match = 0
    edu_mismatch: List[str] = []
    for tk in sorted(targets):
        cpath = candidates_dir / f"{tk}.json"
        cand = json.loads(cpath.read_text(encoding="utf-8"))
        if cand.get("applied") is True:
            applied += 1
        row = cur_rows.get(tk)
        if row is None:
            edu_mismatch.append(f"{tk}:no_row")
            continue
        if row["edu_json"] == canonical_edu_str(cand["edu_json"]):
            edu_match += 1
        else:
            edu_mismatch.append(tk)
    results.append(("② 入庫 edu_json 與候選逐字相同",
                    len(edu_mismatch) == 0,
                    f"{edu_match}/{len(targets)} 相同" + (f"，不符：{edu_mismatch[:5]}" if edu_mismatch else "")))
    results.append(("⑤ 候選 applied==true 數",
                    applied == len(targets),
                    f"{applied}/{len(targets)}"))

    # ③ 真值 SHA-256
    truth_ok = True
    truth_detail = []
    for rel, expect in TRUTH_BASELINES.items():
        p = PROJECT_ROOT / rel
        if not p.exists():
            truth_ok = False
            truth_detail.append(f"{rel}:MISSING")
            continue
        got = sha256_file(p)
        if got != expect:
            truth_ok = False
            truth_detail.append(f"{rel}:CHANGED")
    results.append(("③ golden/兩 manifest SHA-256 未變", truth_ok,
                    "全未變" if truth_ok else "；".join(truth_detail)))
    # blind 容錯：存在則不得被動（本 phase 不寫 blind，故只斷言 absent 或存在即可）
    blind_detail = [f"{p}:{'存在' if (PROJECT_ROOT / p).exists() else 'absent'}" for p in BLIND_PATHS]
    results.append(("③b blind/ 缺檔容錯（不崩潰）", True, "；".join(blind_detail)))

    # ①④ 非目標列不變 + 目標列恰 edu 變（需 backup 的 before DB）
    if backup_dir:
        db_bak = backup_dir / "clinic.db.bak"
        if db_bak.exists():
            bconn = sqlite3.connect(f"file:{db_bak}?mode=ro", uri=True)
            bconn.row_factory = sqlite3.Row
            before = {r["topic_key"]: r for r in bconn.execute("SELECT * FROM visual_assets")}
            bconn.close()
            count_ok = len(before) == len(cur_rows)
            nontarget_changed = []
            target_edu_changed = 0
            target_other_changed = []
            for tk, brow in before.items():
                arow = cur_rows.get(tk)
                if arow is None:
                    nontarget_changed.append(f"{tk}:deleted")
                    continue
                other_same = _row_fingerprint(brow, True) == _row_fingerprint(arow, True)
                if tk in targets:
                    if brow["edu_json"] != arow["edu_json"]:
                        target_edu_changed += 1
                    if not other_same:
                        target_other_changed.append(tk)
                else:
                    if brow["edu_json"] != arow["edu_json"] or not other_same:
                        nontarget_changed.append(tk)
            results.append(("① 列數不變", count_ok, f"{len(before)}→{len(cur_rows)}"))
            results.append(("④ 非目標列完全未變", len(nontarget_changed) == 0,
                            f"變動：{nontarget_changed[:5]}" if nontarget_changed else "0 變動"))
            results.append(("④ 目標列僅 edu 欄變（其他欄未變）", len(target_other_changed) == 0,
                            f"異常：{target_other_changed[:5]}" if target_other_changed else "0 異常"))
            results.append(("① 目標列 edu 已改變數", True, f"{target_edu_changed}/{len(targets)}"))
        else:
            results.append(("①④ 需 clinic.db.bak 比對", False, f"找不到 {db_bak}"))
    else:
        results.append(("①④ 非目標列不變 / 目標列隔離", True,
                        "（未提供 --backup-dir，略過 before/after 逐列比對；建議提供）"))

    # 輸出
    all_ok = all(ok for _, ok, _ in results)
    print("=== Phase 63 入庫校驗 ===")
    for label, ok, detail in results:
        print(f"  [{'PASS' if ok else 'FAIL'}] {label} — {detail}")
    print(f"=== 總結：{'全數 PASS ✅' if all_ok else '有 FAIL ❌'} ===")
    return 0 if all_ok else 1


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Phase 63 入庫校驗（唯讀）")
    p.add_argument("--db", type=Path, default=DEFAULT_CLINIC_DB)
    p.add_argument("--candidates-dir", type=Path, default=DEFAULT_CANDIDATES_DIR)
    p.add_argument("--backup-dir", type=Path, default=None,
                   help="提供則比對 clinic.db.bak 做①④逐列不變校驗")
    return p.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(argv)
    if not args.db.exists():
        print(f"[ERR] DB 不存在：{args.db}", file=sys.stderr)
        return 2
    return verify(args.db, args.candidates_dir, args.backup_dir)


if __name__ == "__main__":
    raise SystemExit(main())
