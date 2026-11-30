#!/usr/bin/env python3
"""Phase 62 T6: 全量內容接地品質報告與雙組預審索引產生器（純讀，不動 clinic.db）。"""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
import sys
from typing import Any, Dict, List

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.ground_nhi_edu_pilot import check_edu_safety_gate
from src.visual.medispa_safety import check_medispa_safety_gate

DEFAULT_URL_MAP = PROJECT_ROOT / ".planning" / "phases" / "62-nhi-full-content-grounding" / "62-URL-MAP.json"
DEFAULT_CANDIDATES_DIR = PROJECT_ROOT / "data" / "icd10" / "_nhi_edu_candidates"
DEFAULT_CHECKPOINT_PATH = DEFAULT_CANDIDATES_DIR / "_checkpoint.json"
DEFAULT_CLINIC_DB = PROJECT_ROOT / "clinic.db"
DEFAULT_REPORT_MD = PROJECT_ROOT / ".planning" / "phases" / "62-nhi-full-content-grounding" / "62-QUALITY-REPORT.md"
DEFAULT_REPORT_JSON = PROJECT_ROOT / ".planning" / "phases" / "62-nhi-full-content-grounding" / "62-QUALITY-REPORT.json"


def build_phase62_quality_report(
    *,
    url_map_path: Path | str = DEFAULT_URL_MAP,
    candidates_dir: Path | str = DEFAULT_CANDIDATES_DIR,
    checkpoint_path: Path | str = DEFAULT_CHECKPOINT_PATH,
    clinic_db_path: Path | str = DEFAULT_CLINIC_DB,
    report_md_path: Path | str = DEFAULT_REPORT_MD,
    report_json_path: Path | str = DEFAULT_REPORT_JSON,
) -> Dict[str, Any]:
    umap = json.loads(Path(url_map_path).read_text(encoding="utf-8"))
    mappings: List[Dict[str, Any]] = umap.get("mappings", [])
    c_dir = Path(candidates_dir)
    ckpt = json.loads(Path(checkpoint_path).read_text(encoding="utf-8")) if Path(checkpoint_path).exists() else {"records": {}}
    records: Dict[str, Any] = ckpt.get("records", {})

    existing_edu: Dict[str, Dict[str, Any]] = {}
    if Path(clinic_db_path).exists():
        conn = sqlite3.connect(f"file:{Path(clinic_db_path)}?mode=ro", uri=True)
        try:
            for tk, raw in conn.execute("SELECT topic_key, edu_json FROM visual_assets"):
                if raw:
                    try:
                        existing_edu[str(tk)] = json.loads(raw)
                    except Exception:
                        pass
        finally:
            conn.close()

    status_counts: Counter = Counter()
    track_a_review: List[Dict[str, Any]] = []
    track_b_review: List[Dict[str, Any]] = []
    failures: List[Dict[str, Any]] = []

    grounded_ok = 0
    safety_ok = 0
    total_candidates = 0

    for item in mappings:
        tk = item["topic_key"]
        track = str(item.get("track") or "A").upper()
        tier = item.get("tier")
        cand_file = c_dir / f"{tk}.json"
        rec = records.get(tk) or {}

        if cand_file.is_file():
            total_candidates += 1
            cand = json.loads(cand_file.read_text(encoding="utf-8"))
            prov = cand.get("provenance") or {}
            g_ok = all(bool(str(prov.get(k) or "").strip()) for k in ("source_url", "fetched_at_utc", "markdown_sha256", "license"))
            edu = cand.get("edu_json") or {}
            s_res = check_medispa_safety_gate(edu) if track == "B" else check_edu_safety_gate(edu)
            if g_ok:
                grounded_ok += 1
            if s_res["passed"]:
                safety_ok += 1
            status_counts["done"] += 1

            old = existing_edu.get(tk) or {}
            old_rf = len((old.get("red_flags_takeaway") or {}).get("red_flags") or [])
            new_rf = len((edu.get("red_flags_takeaway") or {}).get("red_flags") or [])
            imp = f"NHS OGL+SHA256 provenance; 紅旗警訊 {old_rf}->{new_rf} 項"
            entry = {
                "topic_key": tk,
                "title": item.get("title", tk),
                "icd10": item.get("icd10", ""),
                "track": track,
                "tier": tier,
                "grounded": g_ok,
                "safety_status": s_res["status"],
                "safety_gate": s_res.get("gate_type", "edu_safety_gate"),
                "source_url": prov.get("source_url", ""),
                "improvement": imp,
                "candidate_file": str(cand_file),
            }
            if track == "B":
                track_b_review.append(entry)
            else:
                track_a_review.append(entry)
        else:
            st = rec.get("status") or item.get("skip_reason") or "pending"
            status_counts[st] += 1
            if st in ("safety_fail", "scrape_fail", "llm_fail"):
                failures.append({"topic_key": tk, "track": track, "status": st, "error": rec.get("error")})

    groundable_total = sum(1 for x in mappings if x.get("source_url"))
    report: Dict[str, Any] = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "total_topics": len(mappings),
        "groundable_total": groundable_total,
        "total_candidates": total_candidates,
        "completion_rate": round(total_candidates / groundable_total, 4) if groundable_total else 0.0,
        "grounding_rate": round(grounded_ok / total_candidates, 4) if total_candidates else 0.0,
        "safety_pass_rate": round(safety_ok / total_candidates, 4) if total_candidates else 0.0,
        "status_counts": dict(status_counts),
        "failures": failures,
        "prereview_groups": {
            "track_a_nhi_single_prereview": {
                "governance": "一般醫學衛教：權威來源＋使用者一次預審後入庫",
                "count": len(track_a_review),
                "items": track_a_review,
            },
            "track_b_medispa_strict_review": {
                "governance": "醫美／外科衛教：涉台灣醫療廣告法，須過 medispa_safety_gate 並較嚴審核",
                "count": len(track_b_review),
                "items": track_b_review,
            },
        },
    }

    Path(report_json_path).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    lines = [
        "# 62-QUALITY-REPORT：Phase 62 全量內容接地品質與雙組預審報告",
        "",
        f"- **產出時間 (UTC)**：{report['generated_at_utc']}",
        f"- **總主題數**：{report['total_topics']} 支（可接地目標：{groundable_total} 支）",
        f"- **已產出候選**：{total_candidates} 支（全數維持 `applied: false`，未寫入 `clinic.db`）",
        f"- **可接地完成率**：{report['completion_rate']:.2%}（{total_candidates}/{groundable_total}）",
        f"- **權威接地率**：{report['grounding_rate']:.2%}（{grounded_ok}/{total_candidates}）",
        f"- **安全 Gate 通過率**：{report['safety_pass_rate']:.2%}（{safety_ok}/{total_candidates}）",
        "",
        "## 1. 狀態統計",
        "",
        "| 狀態 | 筆數 |",
        "| :--- | ---: |",
    ]
    for st, cnt in sorted(status_counts.items()):
        lines.append(f"| `{st}` | {cnt} |")

    lines.extend([
        "",
        f"## 2. 預審清單 A 組：nhi 一般醫學（一次預審，共 {len(track_a_review)} 支）",
        "",
        "| `topic_key` | ICD-10 | 接地 | 安全 Gate | 可改善點 | 來源 |",
        "| :--- | :--- | :--- | :--- | :--- | :--- |",
    ])
    for r in track_a_review[:30]:
        lines.append(f"| `{r['topic_key']}` | `{r['icd10']}` | {'✅' if r['grounded'] else '❌'} | **{r['safety_status']}** | {r['improvement']} | {r['source_url']} |")
    if len(track_a_review) > 30:
        lines.append(f"\n> （完整 {len(track_a_review)} 支清單見同目錄 `62-QUALITY-REPORT.json` 的 `prereview_groups.track_a_nhi_single_prereview`）")

    lines.extend([
        "",
        f"## 3. 預審清單 B 組：醫美／外科療程（較嚴審核，全數過 `medispa_safety_gate`，共 {len(track_b_review)} 支）",
        "",
        "| `topic_key` | Tier | 接地 | 合規閘 (`medispa_safety_gate`) | 可改善點 | 來源 |",
        "| :--- | :--- | :--- | :--- | :--- | :--- |",
    ])
    for r in track_b_review:
        lines.append(f"| `{r['topic_key']}` | Tier {r['tier']} | {'✅' if r['grounded'] else '❌'} | **{r['safety_status']}** | {r['improvement']} | {r['source_url']} |")

    if failures:
        lines.extend(["", "## 4. 失敗項目清單", ""])
        for f in failures:
            lines.append(f"- `{f['topic_key']}` (`{f['track']}` / `{f['status']}`): {f['error']}")

    Path(report_md_path).write_text("\n".join(lines) + "\n", encoding="utf-8")
    return report


if __name__ == "__main__":
    rep = build_phase62_quality_report()
    print(json.dumps({k: v for k, v in rep.items() if k != "prereview_groups"}, ensure_ascii=False, indent=2))
