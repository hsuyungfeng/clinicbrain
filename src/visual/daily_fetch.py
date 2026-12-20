"""每日來源抓取排程模組（含白名單審核檢查、每日配額與背壓控制）。"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Callable

from src.scraper.policy import PolicyError, check_url_allowed, load_allowlist

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_ALLOWLIST_PATH = PROJECT_ROOT / "data" / "icd10" / "source_allowlist.json"
DEFAULT_CANDIDATES_DIR = PROJECT_ROOT / "data" / "icd10" / "_nhi_edu_candidates"

DAILY_FETCH_CAP = 30
BACKPRESSURE_THRESHOLD = 30


def count_pending_candidates(candidates_dir: Path | str = DEFAULT_CANDIDATES_DIR) -> int:
    """依 D1 口徑計算待預審候選數：僅統計 status == 'candidate' 的 JSON 檔。"""
    cdir = Path(candidates_dir)
    if not cdir.is_dir():
        return 0
    count = 0
    for p in cdir.glob("*.json"):
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        if isinstance(data, dict) and data.get("status") == "candidate":
            count += 1
    return count


def compute_daily_fetch_quota(
    pending_count: int,
    available_quota: int | None = None,
    daily_cap: int = DAILY_FETCH_CAP,
    backpressure_threshold: int = BACKPRESSURE_THRESHOLD,
) -> tuple[int, str]:
    """計算當日可抓取數量；若待預審數達背壓閾值則回傳 0。"""
    if pending_count >= backpressure_threshold:
        return 0, f"backpressure: pending={pending_count} >= {backpressure_threshold}"
    cap = max(0, daily_cap)
    if available_quota is not None:
        cap = min(cap, max(0, available_quota))
    return cap, "ok"


def run_daily_fetch(
    urls: list[str],
    *,
    dry_run: bool = True,
    candidates_dir: Path | str = DEFAULT_CANDIDATES_DIR,
    allowlist_path: Path | str = DEFAULT_ALLOWLIST_PATH,
    daily_cap: int = DAILY_FETCH_CAP,
    backpressure_threshold: int = BACKPRESSURE_THRESHOLD,
    available_quota: int | None = None,
    fetch_fn: Callable[[str], Any] | None = None,
) -> dict[str, Any]:
    """執行每日抓取流程（預設 dry_run=True，不發出網路請求）。"""
    pending = count_pending_candidates(candidates_dir)
    quota, reason = compute_daily_fetch_quota(
        pending,
        available_quota=available_quota,
        daily_cap=daily_cap,
        backpressure_threshold=backpressure_threshold,
    )
    if quota == 0:
        return {
            "pending": pending,
            "quota": 0,
            "reason": reason,
            "dry_run": dry_run,
            "planned": [],
            "fetched": [],
            "errors": [],
        }

    allowlist = load_allowlist(allowlist_path)
    planned: list[str] = []
    fetched: list[str] = []
    errors: list[dict[str, str]] = []

    for url in urls[:quota]:
        try:
            check_url_allowed(url, allowlist)
        except PolicyError as exc:
            errors.append({"url": url, "reason": exc.reason, "message": str(exc)})
            continue
        planned.append(url)
        if not dry_run and fetch_fn is not None:
            fetch_fn(url)
            fetched.append(url)

    return {
        "pending": pending,
        "quota": quota,
        "reason": reason,
        "dry_run": dry_run,
        "planned": planned,
        "fetched": fetched,
        "errors": errors,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="每日衛教來源抓取（預設 dry-run）")
    parser.add_argument("--dry-run", action="store_true", default=True, help="僅預演，不發出網路請求")
    args = parser.parse_args()
    res = run_daily_fetch([], dry_run=args.dry_run)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
