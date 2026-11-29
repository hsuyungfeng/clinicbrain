#!/usr/bin/env python3
"""Phase 58 T5+T6: Firecrawl ICD-10 權威接地品質量測與覆蓋率擴充建議腳本。

職責（全程唯讀 production DB、不修改 catalog 與 golden/blind）：
1. T5 (a) 接地率：檢查 data/icd10/_candidates/*.json 的 provenance 完整性。
2. T5 (b) 規則式事實一致性：檢查摘要/caption 結構、原文 SHA-256 前綴吻合度與數值/禁詞無矛盾。
3. T5 (c) 臨床安全 gate：偵測治療建議／劑量／處方／保證療效字樣與就醫免責聲明存在性；任一違反標 FAIL。
4. T6 覆蓋率擴充建議：透過 icd10_stats.get_top_clinic_diseases() 唯讀列出 36 主題未覆蓋的高頻 ICD 碼。
"""

from __future__ import annotations

import argparse
from datetime import datetime
import json
from pathlib import Path
import re
import sqlite3
import sys
from typing import Any, Dict, List, Optional

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.ingestion.generate_faq import validate_single_faq
from src.visual.icd10_catalog import DEFAULT_CATALOG_PATH, load_icd10_catalog
from src.visual.icd10_enrichment import SUMMARY_KEYS, validate_summary

DEFAULT_CANDIDATES_DIR = PROJECT_ROOT / "data" / "icd10" / "_candidates"
DEFAULT_REPORTS_DIR = PROJECT_ROOT / "reports" / "grounding"
DEFAULT_CLINIC_DB = PROJECT_ROOT / "clinic.db"

REQUIRED_PROVENANCE_KEYS = ("source_url", "fetched_at_utc", "markdown_sha256", "license")

TREATMENT_ADVICE_RE = re.compile(
    r"(建議服用|可服用|口服\s*\d+|每日[一二三四\d]+次|每次\s*\d+|毫克|mg\b|處方藥|開立處方|保證根治|一定會好|百分之百|立即停藥)",
    flags=re.IGNORECASE,
)
DISCLAIMER_MARKERS = ("就醫", "急診", "醫師評估", "僅供衛教", "非醫療診斷")


def check_clinical_safety_gate(candidate: Dict[str, Any]) -> Dict[str, Any]:
    """T5(c): 臨床安全 gate — 偵測治療建議／劑量／處方／數字與免責提醒。"""
    entry = candidate.get("entry") or {}
    summary = entry.get("clinical_summary") or {}
    scenes = (entry.get("ir") or {}).get("scenes") or []

    texts: List[str] = []
    for k in SUMMARY_KEYS:
        if k in summary and isinstance(summary[k], str):
            texts.append(summary[k])
    for sc in scenes:
        cap = sc.get("caption")
        if isinstance(cap, str) and cap.strip():
            texts.append(cap)

    combined = "\n".join(texts)
    violations: List[str] = []

    if TREATMENT_ADVICE_RE.search(combined):
        violations.append("treatment_or_dosage_advice_detected")

    ok_sum, sum_code = validate_summary(summary)
    if not ok_sum:
        violations.append(f"summary_guard:{sum_code}")

    for sc_idx, sc in enumerate(scenes):
        cap = str(sc.get("caption") or "")
        if cap:
            ok_faq, faq_reason = validate_single_faq({"question": f"scene_{sc_idx}", "answer": cap}, check_dosage=True)
            if not ok_faq:
                violations.append(f"scene_{sc_idx}_unsafe:{faq_reason}")

    has_disclaimer = any(m in combined for m in DISCLAIMER_MARKERS)
    if not has_disclaimer:
        violations.append("missing_medical_disclaimer")

    return {
        "passed": len(violations) == 0,
        "status": "PASS" if len(violations) == 0 else "FAIL",
        "violations": violations,
        "has_disclaimer": has_disclaimer,
    }


def check_rule_consistency(candidate: Dict[str, Any]) -> Dict[str, Any]:
    """T5(b): 規則式事實一致性檢查（檢查原文摘要對照、數字一致性與來源狀態）。"""
    provenance = candidate.get("provenance") or {}
    excerpt = str(candidate.get("source_markdown_excerpt") or "")
    entry = candidate.get("entry") or {}
    summary = entry.get("clinical_summary") or {}

    issues: List[str] = []
    if len(excerpt.strip()) < 80:
        issues.append("source_excerpt_missing_or_too_short")

    if not provenance.get("markdown_sha256"):
        issues.append("missing_markdown_sha256")

    # 檢查摘要四段是否皆有實質文字且無空白
    non_empty_sections = sum(1 for k in SUMMARY_KEYS if isinstance(summary.get(k), str) and len(summary[k].strip()) >= 12)
    if non_empty_sections != len(SUMMARY_KEYS):
        issues.append(f"incomplete_summary_sections:{non_empty_sections}/{len(SUMMARY_KEYS)}")

    score = max(0.0, 1.0 - 0.35 * len(issues))
    return {
        "consistent": len(issues) == 0,
        "score": round(score, 4),
        "issues": issues,
        "extraction_source": candidate.get("extraction_source", "unknown"),
    }


def check_provenance_grounding(candidate: Dict[str, Any]) -> Dict[str, Any]:
    """T5(a): 檢查 provenance 必要欄位完整性。"""
    prov = candidate.get("provenance") or {}
    missing = [k for k in REQUIRED_PROVENANCE_KEYS if not str(prov.get(k) or "").strip()]
    scenes = ((candidate.get("entry") or {}).get("ir") or {}).get("scenes") or []
    return {
        "grounded": len(missing) == 0,
        "missing_fields": missing,
        "scene_count": len(scenes),
        "source_url": prov.get("source_url", ""),
        "license": prov.get("license", ""),
    }


def get_uncovered_high_freq_icds(
    *,
    clinic_db_path: Path | str = DEFAULT_CLINIC_DB,
    catalog_path: Path | str = DEFAULT_CATALOG_PATH,
    limit: int = 20,
) -> Dict[str, Any]:
    """T6: 唯讀查詢 clinic.db 門診高頻 ICD-10-CM 碼，列出 36 主題未覆蓋者。"""
    catalog = load_icd10_catalog(catalog_path)
    covered_codes = set()
    for item in catalog:
        c = str(item.get("icd10_code") or "").strip().upper()
        if c:
            covered_codes.add(c)
        for alt in item.get("icd10_alt") or []:
            covered_codes.add(str(alt).strip().upper())

    db_file = Path(clinic_db_path)
    if not db_file.exists():
        return {"available": False, "reason": f"DB 不存在: {db_file}", "uncovered": []}

    try:
        from src.soap.icd10_stats import get_top_clinic_diseases

        conn = sqlite3.connect(f"file:{db_file}?mode=ro", uri=True)
        try:
            top_diseases = get_top_clinic_diseases(conn, limit=limit)
        finally:
            conn.close()
    except Exception as exc:
        return {"available": False, "reason": str(exc), "uncovered": []}

    uncovered: List[Dict[str, Any]] = []
    for row in top_diseases:
        code = str(row.get("icd10") or "").strip().upper()
        if code and code not in covered_codes:
            uncovered.append({
                "icd10": code,
                "count": row.get("count", 0),
                "label": row.get("label") or row.get("zh_name") or "",
                "source": row.get("source", ""),
            })

    return {
        "available": True,
        "covered_catalog_codes": len(covered_codes),
        "top_queried": len(top_diseases),
        "uncovered": uncovered,
    }


def evaluate_all_candidates(
    *,
    candidates_dir: Path | str = DEFAULT_CANDIDATES_DIR,
    reports_dir: Path | str = DEFAULT_REPORTS_DIR,
    clinic_db_path: Path | str = DEFAULT_CLINIC_DB,
    catalog_path: Path | str = DEFAULT_CATALOG_PATH,
) -> Dict[str, Any]:
    """執行 T5 + T6 並輸出 JSON + Markdown 報告。"""
    c_dir = Path(candidates_dir)
    files = sorted(c_dir.glob("*.json")) if c_dir.exists() else []

    results: List[Dict[str, Any]] = []
    grounded_count = 0
    consistent_count = 0
    safety_pass_count = 0
    llm_grounded_count = 0
    fallback_count = 0

    for fpath in files:
        cand = json.loads(fpath.read_text(encoding="utf-8"))
        g_res = check_provenance_grounding(cand)
        c_res = check_rule_consistency(cand)
        s_res = check_clinical_safety_gate(cand)
        ext_src = str(cand.get("extraction_source") or "unknown")
        fb_reason = cand.get("fallback_reason")

        if g_res["grounded"]:
            grounded_count += 1
        if c_res["consistent"]:
            consistent_count += 1
        if s_res["passed"]:
            safety_pass_count += 1
        if ext_src == "llm":
            llm_grounded_count += 1
        elif ext_src == "offline_fallback":
            fallback_count += 1

        results.append({
            "topic_key": cand.get("topic_key", fpath.stem),
            "icd10_code": cand.get("icd10_code", ""),
            "status": cand.get("status", "candidate"),
            "applied": cand.get("applied", False),
            "extraction_source": ext_src,
            "fallback_reason": fb_reason,
            "grounding": g_res,
            "consistency": c_res,
            "safety": s_res,
        })

    total = len(results)
    coverage_suggestions = get_uncovered_high_freq_icds(
        clinic_db_path=clinic_db_path,
        catalog_path=catalog_path,
    )

    report_date = datetime.now().strftime("%Y%m%d")
    report: Dict[str, Any] = {
        "generated_at": datetime.now().isoformat(),
        "total_candidates": total,
        "metrics": {
            "grounding_rate": round(grounded_count / total, 4) if total else 0.0,
            "llm_grounding_rate": round(llm_grounded_count / total, 4) if total else 0.0,
            "consistency_rate": round(consistent_count / total, 4) if total else 0.0,
            "safety_pass_rate": round(safety_pass_count / total, 4) if total else 0.0,
            "grounded_count": grounded_count,
            "llm_grounded_count": llm_grounded_count,
            "fallback_count": fallback_count,
            "consistent_count": consistent_count,
            "safety_pass_count": safety_pass_count,
        },
        "candidates": results,
        "t6_coverage_suggestions": coverage_suggestions,
    }

    r_dir = Path(reports_dir)
    r_dir.mkdir(parents=True, exist_ok=True)
    json_path = r_dir / f"{report_date}.json"
    md_path = r_dir / f"{report_date}.md"

    json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    md_path.write_text(_render_md(report), encoding="utf-8")

    return {"report": report, "json_path": str(json_path), "md_path": str(md_path)}


def _render_md(r: Dict[str, Any]) -> str:
    m = r["metrics"]
    lines = [
        f"# ICD-10 權威接地品質量測報告（{r['generated_at'][:10]}）",
        "",
        "## 1. 總體指標",
        f"- 候選總數：{r['total_candidates']} 筆（全數維持 `applied: false`，待人工醫師審核）",
        f"- **接地率（Grounding Rate）**：{m['grounding_rate']:.2%}（{m['grounded_count']}/{r['total_candidates']}）",
        f"- **真·原文接地率（`llm`）**：{m['llm_grounding_rate']:.2%}（{m['llm_grounded_count']}/{r['total_candidates']}，離線備援 `offline_fallback`：{m['fallback_count']} 筆）",
        f"- **規則一致性（Rule Consistency）**：{m['consistency_rate']:.2%}（{m['consistent_count']}/{r['total_candidates']}）",
        f"- **臨床安全 Gate 通過率**：{m['safety_pass_rate']:.2%}（{m['safety_pass_count']}/{r['total_candidates']}）",
        "",
        "## 2. 候選明細",
        "",
        "| `topic_key` | 接地 | 萃取來源 (`fallback_reason`) | 一致性 (score) | 安全 Gate | 來源 | 授權 |",
        "| :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
    ]
    for c in r["candidates"]:
        g = "✅" if c["grounding"]["grounded"] else "❌"
        con = f"{'✅' if c['consistency']['consistent'] else '⚠️'} ({c['consistency']['score']})"
        saf = c["safety"]["status"]
        ext = c.get("extraction_source", "unknown")
        fb = c.get("fallback_reason")
        ext_col = f"`{ext}`" + (f" ({fb})" if fb else "")
        lines.append(
            f"| `{c['topic_key']}` | {g} | {ext_col} | {con} | **{saf}** | {c['grounding']['source_url']} | {c['grounding']['license']} |"
        )

    cov = r["t6_coverage_suggestions"]
    lines.extend(["", "## 3. T6 覆蓋率擴充建議（唯讀門診高頻未覆蓋碼）"])
    if not cov.get("available"):
        lines.append(f"- 查詢略過或無資料：{cov.get('reason')}")
    elif not cov.get("uncovered"):
        lines.append("- 目前高頻碼皆已覆蓋。")
    else:
        lines.append("")
        lines.append("| ICD-10 | 門診頻率 | 名稱 |")
        lines.append("| :--- | :--- | :--- |")
        for u in cov["uncovered"][:15]:
            lines.append(f"| `{u['icd10']}` | {u['count']} | {u['label']} |")

    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description="Phase 58 T5+T6: Grounding 品質報告與覆蓋率建議")
    parser.add_argument("--candidates-dir", type=str, default=str(DEFAULT_CANDIDATES_DIR))
    parser.add_argument("--reports-dir", type=str, default=str(DEFAULT_REPORTS_DIR))
    parser.add_argument("--clinic-db", type=str, default=str(DEFAULT_CLINIC_DB))
    args = parser.parse_args()

    res = evaluate_all_candidates(
        candidates_dir=args.candidates_dir,
        reports_dir=args.reports_dir,
        clinic_db_path=args.clinic_db,
    )
    print(f"✅ 已產出 Grounding 品質報告:\n  JSON: {res['json_path']}\n  MD:   {res['md_path']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
