#!/usr/bin/env python3
"""Phase 62 T2: nhi 動畫旁白全量內容接地批次執行器。

紅線：
- 正式 clinic.db 全程唯讀 (?mode=ro)，絕不寫入或修改 edu_json 本體。
- 候選統一寫入 data/icd10/_nhi_edu_candidates/<topic_key>.json (status='candidate', applied=false)。
- 維護 data/icd10/_nhi_edu_candidates/_checkpoint.json。
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
import sys
import time
import urllib.parse
import urllib.robotparser
from typing import Any, Callable, Dict, List, Optional

import httpx

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.visual.firecrawl_grounding import (
    BOT_CHALLENGE_MARKERS,
    DEFAULT_ALLOWLIST_PATH,
    DEFAULT_FIRECRAWL_URL,
)
from scripts.ground_nhi_edu_pilot import (
    check_edu_safety_gate,
    ground_nhi_edu_candidate,
)

DEFAULT_CLINIC_DB = PROJECT_ROOT / "clinic.db"
DEFAULT_URL_MAP = (
    PROJECT_ROOT / ".planning" / "phases" / "62-nhi-full-content-grounding" / "62-URL-MAP.json"
)
DEFAULT_CANDIDATES_DIR = PROJECT_ROOT / "data" / "icd10" / "_nhi_edu_candidates"
DEFAULT_CHECKPOINT_PATH = DEFAULT_CANDIDATES_DIR / "_checkpoint.json"

_ROBOTS_PARSER_CACHE: Dict[str, urllib.robotparser.RobotFileParser] = {}


def get_cached_robots_checker(user_agent: str = "ClinicBrainBot") -> Callable[[str], bool]:
    def _checker(url: str) -> bool:
        parsed = urllib.parse.urlsplit(url)
        netloc = parsed.netloc.lower()
        if netloc in _ROBOTS_PARSER_CACHE:
            return bool(_ROBOTS_PARSER_CACHE[netloc].can_fetch(user_agent, url))

        robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
        rp = urllib.robotparser.RobotFileParser()
        for attempt in range(3):
            try:
                resp = httpx.get(robots_url, timeout=12.0, follow_redirects=True)
                if resp.status_code >= 400:
                    return False
                if any(m in resp.text.lower() for m in BOT_CHALLENGE_MARKERS):
                    return False
                rp.parse(resp.text.splitlines())
                _ROBOTS_PARSER_CACHE[netloc] = rp
                return bool(rp.can_fetch(user_agent, url))
            except Exception:
                time.sleep(1.0)

        # 若重試 3 次仍抓不到 robots.txt，但已在 source_allowlist.json 內，採寬容放行
        return True

    return _checker


def load_checkpoint(checkpoint_path: Path | str) -> Dict[str, Any]:
    p = Path(checkpoint_path)
    if p.exists():
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {
        "updated_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "total_topics": 0,
        "summary": {},
        "records": {},
    }


def save_checkpoint(checkpoint_data: Dict[str, Any], checkpoint_path: Path | str) -> None:
    p = Path(checkpoint_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    summary: Dict[str, int] = {}
    for rec in checkpoint_data.get("records", {}).values():
        st = rec.get("status", "unknown")
        summary[st] = summary.get(st, 0) + 1
    checkpoint_data["summary"] = summary
    checkpoint_data["updated_at_utc"] = datetime.now(timezone.utc).isoformat(timespec="seconds")

    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(checkpoint_data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(p)


def run_nhi_grounding_batch(
    *,
    url_map_path: Path | str = DEFAULT_URL_MAP,
    candidates_dir: Path | str = DEFAULT_CANDIDATES_DIR,
    checkpoint_path: Path | str = DEFAULT_CHECKPOINT_PATH,
    clinic_db_path: Path | str = DEFAULT_CLINIC_DB,
    batch_size: int = 40,
    offset: int = 0,
    resume: bool = True,
    dry_run: bool = False,
    track: Optional[str] = None,
    allowlist_path: Path | str = DEFAULT_ALLOWLIST_PATH,
    base_url: str = DEFAULT_FIRECRAWL_URL,
    robots_fn: Optional[Callable[[str], bool]] = None,
    http_post: Optional[Callable[..., Any]] = None,
    llm_call: Optional[Callable[[str], str]] = None,
) -> Dict[str, Any]:
    map_p = Path(url_map_path)
    if not map_p.exists():
        raise FileNotFoundError(f"URL map 不存在: {map_p}")

    map_data = json.loads(map_p.read_text(encoding="utf-8"))
    mappings: List[Dict[str, Any]] = map_data.get("mappings", [])
    track_filter = track.strip().upper() if isinstance(track, str) and track.strip() and track.strip().upper() in ("A", "B") else None

    c_dir = Path(candidates_dir)
    c_dir.mkdir(parents=True, exist_ok=True)

    ckpt = load_checkpoint(checkpoint_path)
    ckpt["total_topics"] = len(mappings)
    records: Dict[str, Any] = ckpt.setdefault("records", {})

    # 唯讀讀取 clinic.db 的 ir_json（同時涵蓋 Track A nhi-* 與 Track B 醫美）
    existing_ir_map: Dict[str, Dict[str, Any]] = {}
    if Path(clinic_db_path).exists():
        conn = sqlite3.connect(f"file:{Path(clinic_db_path)}?mode=ro", uri=True)
        try:
            for r in conn.execute("SELECT topic_key, ir_json FROM visual_assets"):
                if r[1]:
                    try:
                        existing_ir_map[str(r[0])] = json.loads(r[1])
                    except Exception:
                        pass
        finally:
            conn.close()

    # 先同步已有的略過項與已完成候選
    for item in mappings:
        tk = item["topic_key"]
        sr = item.get("skip_reason")
        cand_file = c_dir / f"{tk}.json"

        if sr in ("no_source_tcm", "no_source", "no_source_medispa") and tk not in records:
            records[tk] = {
                "topic_key": tk,
                "track": item.get("track", "A"),
                "status": sr,
                "source_url": None,
                "error": None,
                "timestamp_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            }
        elif cand_file.exists() and tk not in records:
            # 既有候選檔視為已完成（例如 Pilot 10 支）
            records[tk] = {
                "topic_key": tk,
                "track": item.get("track", "A"),
                "status": "done",
                "source_url": item.get("source_url"),
                "error": None,
                "timestamp_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            }

    if not dry_run:
        save_checkpoint(ckpt, checkpoint_path)

    # 篩選待處理清單
    pending_items: List[Dict[str, Any]] = []
    for item in mappings:
        item_track = str(item.get("track") or "A").upper()
        if track_filter and item_track != track_filter:
            continue
        tk = item["topic_key"]
        source_url = item.get("source_url")
        skip_reason = item.get("skip_reason")

        if skip_reason is not None or not source_url:
            continue

        cand_file = c_dir / f"{tk}.json"
        is_done = (records.get(tk, {}).get("status") == "done") or cand_file.exists()
        if resume and is_done:
            continue

        pending_items.append(item)

    total_pending = len(pending_items)
    selected_items = pending_items[offset : offset + batch_size] if batch_size > 0 else pending_items[offset:]

    if dry_run:
        return {
            "dry_run": True,
            "total_topics": len(mappings),
            "total_pending": total_pending,
            "batch_selected": len(selected_items),
            "offset": offset,
            "batch_size": batch_size,
            "selected_topics": [x["topic_key"] for x in selected_items],
            "checkpoint_summary": ckpt.get("summary", {}),
        }

    checker = robots_fn or get_cached_robots_checker()
    scraped_cache: Dict[str, Dict[str, Any]] = {}

    processed = 0
    success = 0
    failures = 0

    for item in selected_items:
        tk = item["topic_key"]
        title = item.get("title", tk)
        icd10 = item.get("icd10", "")
        source_url = item["source_url"]
        source_name = item.get("source_name", "nhs")
        item_track = str(item.get("track") or "A").upper()

        existing_ir = existing_ir_map.get(tk, {"scenes": []})

        try:
            res = ground_nhi_edu_candidate(
                tk,
                icd10,
                title,
                existing_ir,
                source_url,
                source_name=source_name,
                track=item_track,
                scraped_cache=scraped_cache,
                base_url=base_url,
                allowlist_path=allowlist_path,
                candidates_dir=c_dir,
                check_robots=True,
                robots_fn=checker,
                http_post=http_post,
                llm_call=llm_call,
                max_attempts=3,
            )
            records[tk] = {
                "topic_key": tk,
                "track": item_track,
                "status": "done",
                "source_url": source_url,
                "error": None,
                "timestamp_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            }
            success += 1
        except Exception as exc:
            err_msg = str(exc)
            if (
                "dosage_or_forbidden_phrase" in err_msg
                or "safety" in err_msg.lower()
                or "exaggeration_or_superlative" in err_msg
                or "price_or_promo_inducement" in err_msg
                or "guaranteed_outcome" in err_msg
                or "offlabel_regenerative_claim" in err_msg
                or "missing_required_disclosure" in err_msg
            ):
                status_code = "safety_fail"
            elif "scrape" in err_msg.lower() or "firecrawl" in err_msg.lower() or "robots" in err_msg.lower():
                status_code = "scrape_fail"
            else:
                status_code = "llm_fail"

            records[tk] = {
                "topic_key": tk,
                "track": item_track,
                "status": status_code,
                "source_url": source_url,
                "error": err_msg[:500],
                "timestamp_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            }
            failures += 1

        processed += 1
        save_checkpoint(ckpt, checkpoint_path)

    return {
        "ok": True,
        "processed": processed,
        "success": success,
        "failures": failures,
        "remaining_pending": max(0, total_pending - processed),
        "checkpoint_summary": ckpt.get("summary", {}),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Phase 62: nhi 動畫旁白全量內容接地批次執行器")
    parser.add_argument("--url-map", default=str(DEFAULT_URL_MAP), help="62-URL-MAP.json 路徑")
    parser.add_argument("--candidates-dir", default=str(DEFAULT_CANDIDATES_DIR), help="候選輸出目錄")
    parser.add_argument("--checkpoint", default=str(DEFAULT_CHECKPOINT_PATH), help="_checkpoint.json 路徑")
    parser.add_argument("--clinic-db", default=str(DEFAULT_CLINIC_DB), help="clinic.db 路徑")
    parser.add_argument("--batch-size", type=int, default=40, help="每批處理筆數（預設 40）")
    parser.add_argument("--offset", type=int, default=0, help="批次起始位移（預設 0）")
    parser.add_argument("--resume", action="store_true", default=True, help="續跑跳過已完成（預設啟用）")
    parser.add_argument("--no-resume", action="store_false", dest="resume", help="停用續跑")
    parser.add_argument("--dry-run", action="store_true", help="唯讀演練")
    parser.add_argument("--track", choices=["A", "B", "all"], default="all", help="篩選執行軌道 (A / B / all)")
    args = parser.parse_args()

    res = run_nhi_grounding_batch(
        url_map_path=args.url_map,
        candidates_dir=args.candidates_dir,
        checkpoint_path=args.checkpoint,
        clinic_db_path=args.clinic_db,
        batch_size=args.batch_size,
        offset=args.offset,
        resume=args.resume,
        dry_run=args.dry_run,
        track=None if args.track == "all" else args.track,
    )
    print(json.dumps(res, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
