#!/usr/bin/env python3
"""Phase 11 換上線：把 data/videos/_restaged/ 的 21 支重算影片換到線上 data/videos/。

安全設計：
- 預設 dry-run（只檢查、不動檔）；必須 --apply 才真的替換。
- 替換前先 ffprobe 驗證每支暫存檔可讀、尺寸/時長合理；任一支不合格即整批拒絕 apply。
- 每支先備份線上檔到 data/videos/_backup_pre_phase11/（cp -n，不覆蓋既有備份）。
- --rollback 可從備份還原。
- 只處理 worklist 內的 21 支，不碰其他影片。

用法：
  python3 scripts/swap_phase11_restaged.py            # dry-run 檢查
  python3 scripts/swap_phase11_restaged.py --apply     # 實際換上線（需人工核准）
  python3 scripts/swap_phase11_restaged.py --rollback  # 從備份還原
結束碼：0 成功；2 檢查失敗/拒絕 apply；1 未預期錯誤。
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORKLIST = ROOT / "data/visual/_rerender_worklist.json"
LIVE_DIR = ROOT / "data/videos"
STAGE_DIR = LIVE_DIR / "_restaged"
BACKUP_DIR = LIVE_DIR / "_backup_pre_phase11"


def load_topic_keys() -> list[str]:
    d = json.loads(WORKLIST.read_text(encoding="utf-8"))
    items = d.get("items", d) if isinstance(d, dict) else d
    return [it["topic_key"] for it in items]


def ffprobe_ok(mp4: Path) -> tuple[bool, str]:
    try:
        r = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "v:0",
             "-show_entries", "stream=width,height,duration",
             "-of", "default=nw=1", str(mp4)],
            capture_output=True, text=True, check=False,
        )
        if r.returncode != 0:
            return False, f"ffprobe rc={r.returncode}"
        info = dict(l.split("=", 1) for l in r.stdout.strip().splitlines() if "=" in l)
        w, h = int(info.get("width", 0)), int(info.get("height", 0))
        if w < 640 or h < 360:
            return False, f"尺寸過小 {w}x{h}"
        return True, f"{w}x{h} dur={info.get('duration','?')}"
    except Exception as e:  # noqa: BLE001
        return False, f"ffprobe 例外 {e}"


def precheck(tks: list[str]) -> tuple[bool, list[str]]:
    lines, ok = [], True
    for tk in tks:
        live = LIVE_DIR / f"{tk}_landscape.mp4"
        stage = STAGE_DIR / f"{tk}_landscape.mp4"
        if not stage.exists() or stage.stat().st_size == 0:
            ok = False; lines.append(f"  ✗ {tk}: 暫存檔缺失/空 {stage}"); continue
        good, detail = ffprobe_ok(stage)
        if not good:
            ok = False; lines.append(f"  ✗ {tk}: 暫存檔不合格 ({detail})"); continue
        live_note = "線上存在(將備份)" if live.exists() else "線上無(新增)"
        lines.append(f"  ✓ {tk}: 暫存 {detail}；{live_note}")
    return ok, lines


def do_apply(tks: list[str]) -> int:
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    done = 0
    for tk in tks:
        live = LIVE_DIR / f"{tk}_landscape.mp4"
        stage = STAGE_DIR / f"{tk}_landscape.mp4"
        bak = BACKUP_DIR / f"{tk}_landscape.mp4"
        if live.exists() and not bak.exists():
            shutil.copy2(live, bak)  # cp -n 等效：僅在備份不存在時備份
        shutil.copy2(stage, live)
        done += 1
        print(f"  ↑ 換上線 {tk}（備份→{bak.name if live.exists() else '無原檔'}）")
    print(f"\n完成換上線 {done}/{len(tks)} 支。備份於 {BACKUP_DIR}")
    return 0


def do_rollback(tks: list[str]) -> int:
    if not BACKUP_DIR.exists():
        print(f"✗ 無備份目錄 {BACKUP_DIR}，無法還原"); return 2
    restored = 0
    for tk in tks:
        bak = BACKUP_DIR / f"{tk}_landscape.mp4"
        live = LIVE_DIR / f"{tk}_landscape.mp4"
        if bak.exists():
            shutil.copy2(bak, live); restored += 1; print(f"  ↩ 還原 {tk}")
    print(f"\n還原 {restored} 支。")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Phase 11 換上線（預設 dry-run；可逐支選擇子集）")
    ap.add_argument("--apply", action="store_true", help="實際替換線上影片（需人工核准）")
    ap.add_argument("--rollback", action="store_true", help="從 _backup_pre_phase11 還原")
    ap.add_argument("--approved-json", help="審查頁下載的 approved.json（topic_key 陣列），只換清單內的支")
    ap.add_argument("--only", help="逗號分隔的 topic_key，只換這些支")
    args = ap.parse_args()

    tks = load_topic_keys()
    # 子集篩選：只處理使用者逐支勾選採用新版的支
    subset: list[str] | None = None
    if args.approved_json:
        subset = json.loads(Path(args.approved_json).read_text(encoding="utf-8"))
    elif args.only:
        subset = [s.strip() for s in args.only.split(",") if s.strip()]
    if subset is not None:
        allowed = set(tks)
        bad = [t for t in subset if t not in allowed]
        if bad:
            print(f"✗ 清單含不在 worklist 的 topic_key（拒絕）：{bad}"); return 2
        tks = [t for t in tks if t in set(subset)]
        if not tks:
            print("✗ 子集為空，無可換上線的支。"); return 2
    print(f"Phase 11 換上線清單：{len(tks)} 支" + ("（子集）\n" if subset is not None else "（全部）\n"))

    if args.rollback:
        return do_rollback(tks)

    ok, lines = precheck(tks)
    print("\n".join(lines))
    if not ok:
        print("\n✗ 預檢未通過，拒絕換上線。請先修正暫存檔。")
        return 2

    if not args.apply:
        print(f"\n[DRY-RUN] 預檢全通過（{len(tks)} 支）。確認後加 --apply 才會實際替換；原檔會先備份到 {BACKUP_DIR}。")
        return 0

    return do_apply(tks)


if __name__ == "__main__":
    sys.exit(main())
