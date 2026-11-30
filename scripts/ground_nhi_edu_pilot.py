#!/usr/bin/env python3
"""Phase 61: nhi 動畫旁白 (visual_assets.edu_json) 權威內容接地 Pilot 工具。

嚴格遵守唯讀紅線：
- 正式 clinic.db 全程以 ?mode=ro 開啟，絕不寫入或修改 edu_json 本體。
- 候選統一寫入 data/icd10/_nhi_edu_candidates/<topic_key>.json（status='candidate', applied=false）。
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sqlite3
import sys
from typing import Any, Callable, Dict, List, Optional

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.visual.firecrawl_grounding import (
    DEFAULT_ALLOWLIST_PATH,
    DEFAULT_FIRECRAWL_URL,
    _acquire_cross_process_llm_lock,
    scrape_authoritative_markdown,
)

DEFAULT_CLINIC_DB = PROJECT_ROOT / "clinic.db"
DEFAULT_PILOT_LIST_PATH = (
    PROJECT_ROOT / ".planning" / "phases" / "61-nhi-content-grounding-pilot" / "61-PILOT-LIST.json"
)
DEFAULT_NHI_CANDIDATES_DIR = PROJECT_ROOT / "data" / "icd10" / "_nhi_edu_candidates"
DEFAULT_REPORT_PATH = (
    PROJECT_ROOT / ".planning" / "phases" / "61-nhi-content-grounding-pilot" / "61-QUALITY-REPORT.md"
)

DOSAGE_RE = re.compile(
    r"(建議服用|可服用|口服\s*\d+|每日[一二三四\d]+次|每次\s*\d+|毫克|mg\b|處方藥|開立處方|保證根治|一定會好|百分之百|立即停藥)",
    flags=re.IGNORECASE,
)
DISCLAIMER_MARKERS = ("就醫", "急診", "醫師", "評估")

PILOT_TOPICS: List[Dict[str, str]] = [
    {"topic_key": "nhi-w001-j06-9", "icd10": "J06.9", "disease_name": "急性上呼吸道感染（感冒）", "source_name": "nhs", "source_url": "https://www.nhs.uk/conditions/common-cold/"},
    {"topic_key": "nhi-w002-j02-9", "icd10": "J02.9", "disease_name": "急性咽喉炎", "source_name": "nhs", "source_url": "https://www.nhs.uk/conditions/sore-throat/"},
    {"topic_key": "nhi-w003-j0390", "icd10": "J03.90", "disease_name": "急性扁桃腺炎", "source_name": "nhs", "source_url": "https://www.nhs.uk/conditions/tonsillitis/"},
    {"topic_key": "nhi-w004-j01-90", "icd10": "J01.90", "disease_name": "急性鼻竇炎", "source_name": "nhs", "source_url": "https://www.nhs.uk/conditions/sinusitis-sinus-infection/"},
    {"topic_key": "nhi-w005-j11-1", "icd10": "J11.1", "disease_name": "流行性感冒（流感）", "source_name": "nhs", "source_url": "https://www.nhs.uk/conditions/flu/"},
    {"topic_key": "nhi-w008-j20-9", "icd10": "J20.9", "disease_name": "急性支氣管炎", "source_name": "nhs", "source_url": "https://www.nhs.uk/conditions/bronchitis/"},
    {"topic_key": "nhi-w010-j18-9", "icd10": "J18.9", "disease_name": "社區型肺炎（輕症）", "source_name": "nhs", "source_url": "https://www.nhs.uk/conditions/pneumonia/"},
    {"topic_key": "nhi-w011-j30-9", "icd10": "J30.9", "disease_name": "過敏性鼻炎", "source_name": "nhs", "source_url": "https://www.nhs.uk/conditions/allergic-rhinitis/"},
    {"topic_key": "nhi-w201-j05-0", "icd10": "J05.0", "disease_name": "急性喉氣管炎與哮吼（Croup）", "source_name": "nhs", "source_url": "https://www.nhs.uk/conditions/croup/"},
    {"topic_key": "nhi-w210-k21-9", "icd10": "K21.9", "disease_name": "慢性咽喉反流症（LPRD 梅核氣）", "source_name": "nhs", "source_url": "https://www.nhs.uk/conditions/heartburn-and-acid-reflux/"},
]


def write_pilot_list(out_path: Path | str = DEFAULT_PILOT_LIST_PATH) -> Path:
    """T1: 寫出 61-PILOT-LIST.json（明確紀錄 soap_records=0 與 manifest 選題來源）。"""
    payload = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "selection_basis": "soap_records=0 in clinic.db; selected 10 high-frequency general/ENT/pediatric nhi topics from nhi200_v2 & nhi400 manifests present in visual_assets",
        "count": len(PILOT_TOPICS),
        "topics": PILOT_TOPICS,
    }
    p = Path(out_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return p


def check_edu_safety_gate(edu_dict: Dict[str, Any]) -> Dict[str, Any]:
    """檢查 EduContent 旁白候選是否無劑量／療效保證字樣且含就醫免責提醒。"""
    serialized = json.dumps(edu_dict, ensure_ascii=False)
    violations: List[str] = []
    if DOSAGE_RE.search(serialized):
        violations.append("dosage_or_forbidden_phrase")
    has_disclaimer = any(m in serialized for m in DISCLAIMER_MARKERS)
    if not has_disclaimer:
        violations.append("missing_medical_disclaimer")
    return {"passed": len(violations) == 0, "status": "PASS" if not violations else "FAIL", "violations": violations}


def _default_locked_edu_llm(prompt: str) -> str:
    import src.api.app  # noqa: F401 - break circular import before edu_generator
    from src.visual.edu_generator import _default_edu_llm

    with _acquire_cross_process_llm_lock():
        return _default_edu_llm(prompt)


def ground_nhi_edu_candidate(
    topic_key: str,
    icd10: str,
    title: str,
    existing_ir: Dict[str, Any],
    source_url: str,
    *,
    source_name: str = "nhs",
    track: str = "A",
    scraped_cache: Optional[Dict[str, Dict[str, Any]]] = None,
    base_url: str = DEFAULT_FIRECRAWL_URL,
    allowlist_path: Path | str = DEFAULT_ALLOWLIST_PATH,
    candidates_dir: Path | str = DEFAULT_NHI_CANDIDATES_DIR,
    check_robots: bool = True,
    robots_fn: Optional[Callable[[str], bool]] = None,
    http_post: Optional[Callable[..., Any]] = None,
    llm_call: Optional[Callable[[str], str]] = None,
    max_attempts: int = 3,
) -> Dict[str, Any]:
    """T2: 薄包裝 firecrawl_grounding.scrape_authoritative_markdown -> edu_generator 產旁白接地候選。"""
    import src.api.app  # noqa: F401 - break circular import before edu_generator
    from src.visual.edu_generator import generate_edu_content
    from src.visual.medispa_safety import (
        build_medispa_compliance_instruction,
        check_medispa_safety_gate,
    )

    if scraped_cache is not None and source_url in scraped_cache:
        scraped = scraped_cache[source_url]
    else:
        scraped = scrape_authoritative_markdown(
            source_url,
            base_url=base_url,
            allowlist_path=allowlist_path,
            check_robots=check_robots,
            robots_fn=robots_fn,
            http_post=http_post,
        )
        if scraped_cache is not None:
            scraped_cache[source_url] = scraped

    markdown = scraped["markdown"]
    provenance = dict(scraped["provenance"])
    provenance["source_name"] = source_name

    caller = llm_call or _default_locked_edu_llm
    is_medispa = str(track).upper() == "B"
    safety_fn = check_medispa_safety_gate if is_medispa else check_edu_safety_gate

    def _grounded_edu_caller(base_prompt: str) -> str:
        excerpt = markdown[:3200]
        extra_rules = f"\n\n{build_medispa_compliance_instruction()}" if is_medispa else ""
        grounded_prompt = (
            f"{base_prompt}\n\n"
            "【權威醫學參考原文（請僅依據下方內容翻譯並精煉為台灣繁體中文衛教與動畫旁白，"
            "勿自行編造未提及之數據與藥名，勿開立劑量或處方，並包含就醫警訊提醒）】：\n"
            f"{excerpt}\n\n"
            "嚴禁出現「根治／保證／百分之」等療效保證字樣，animation_hints 數字一律用國字。"
            f"{extra_rules}"
        )
        return caller(grounded_prompt)

    edu_dict: Optional[Dict[str, Any]] = None
    last_err = ""
    for _attempt in range(max_attempts):
        try:
            edu_obj = generate_edu_content(topic_key, title, existing_ir, llm_call=_grounded_edu_caller)
            candidate_dict = edu_obj.model_dump()
            safety = safety_fn(candidate_dict)
            if not safety["passed"]:
                last_err = ",".join(safety["violations"])
                continue
            edu_dict = candidate_dict
            break
        except Exception as exc:
            last_err = str(exc)

    if edu_dict is None:
        raise RuntimeError(f"接地 EduContent 生成失敗 ({topic_key}): {last_err}")

    safety_res = safety_fn(edu_dict)
    payload: Dict[str, Any] = {
        "topic_key": topic_key,
        "icd10_code": icd10,
        "track": "B" if is_medispa else "A",
        "status": "candidate",
        "applied": False,
        "provenance": provenance,
        "safety": safety_res,
        "source_markdown_excerpt": markdown[:4000],
        "edu_json": edu_dict,
    }

    out_dir = Path(candidates_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / f"{topic_key}.json"
    out_file.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    return {
        "ok": True,
        "topic_key": topic_key,
        "candidate_path": str(out_file),
        "safety": safety_res,
        "provenance": provenance,
    }


def evaluate_pilot_candidates(
    *,
    clinic_db_path: Path | str = DEFAULT_CLINIC_DB,
    candidates_dir: Path | str = DEFAULT_NHI_CANDIDATES_DIR,
    report_path: Path | str = DEFAULT_REPORT_PATH,
) -> Dict[str, Any]:
    """T3: 唯讀比對現有 visual_assets.edu_json 與 _nhi_edu_candidates/ 候選，產出品質與改善點報告。"""
    c_dir = Path(candidates_dir)
    files = sorted(c_dir.glob("*.json")) if c_dir.exists() else []

    conn = sqlite3.connect(f"file:{Path(clinic_db_path)}?mode=ro", uri=True)
    existing_map: Dict[str, Dict[str, Any]] = {}
    try:
        for tk, edu_raw in conn.execute("SELECT topic_key, edu_json FROM visual_assets WHERE topic_key LIKE 'nhi-%'"):
            if edu_raw:
                try:
                    existing_map[str(tk)] = json.loads(edu_raw)
                except Exception:
                    pass
    finally:
        conn.close()

    rows: List[Dict[str, Any]] = []
    grounded_cnt = 0
    safety_pass_cnt = 0

    for fp in files:
        cand = json.loads(fp.read_text(encoding="utf-8"))
        tk = cand["topic_key"]
        prov = cand.get("provenance") or {}
        grounded = all(bool(str(prov.get(k) or "").strip()) for k in ("source_url", "fetched_at_utc", "markdown_sha256", "license"))
        safety = check_edu_safety_gate(cand.get("edu_json") or {})
        if grounded:
            grounded_cnt += 1
        if safety["passed"]:
            safety_pass_cnt += 1

        old_edu = existing_map.get(tk) or {}
        new_edu = cand.get("edu_json") or {}
        improvements: List[str] = ["新增權威醫學原文 provenance (NHS OGL + SHA-256)"]
        old_rf = (old_edu.get("red_flags_takeaway") or {}).get("red_flags") or []
        new_rf = (new_edu.get("red_flags_takeaway") or {}).get("red_flags") or []
        if len(new_rf) > len(old_rf):
            improvements.append(f"擴充急診紅旗警訊 ({len(old_rf)} -> {len(new_rf)} 項)")
        old_caps = " ".join((old_edu.get("animation_hints") or {}).get(k, "") for k in ("s1_caption", "s2_caption", "s3_caption"))
        new_caps = " ".join((new_edu.get("animation_hints") or {}).get(k, "") for k in ("s1_caption", "s2_caption", "s3_caption"))
        improvements.append(f"旁白長度 {len(old_caps)} 字 -> {len(new_caps)} 字（原文接地更新）")

        rows.append({
            "topic_key": tk,
            "icd10": cand.get("icd10_code", ""),
            "grounded": grounded,
            "safety": safety["status"],
            "source_url": prov.get("source_url", ""),
            "improvements": improvements,
        })

    total = len(rows)
    lines = [
        "# 61-QUALITY-REPORT：nhi 內容接地 Pilot 品質與改善點報告",
        "",
        f"- **產出時間 (UTC)**：{datetime.now(timezone.utc).isoformat(timespec='seconds')}",
        f"- **候選總數**：{total} 筆（全數維持 `applied: false`，未寫入 `clinic.db`）",
        f"- **接地率**：{grounded_cnt}/{total} ({(grounded_cnt / total * 100) if total else 0:.1f}%)",
        f"- **安全 Gate 通過率**：{safety_pass_cnt}/{total} ({(safety_pass_cnt / total * 100) if total else 0:.1f}%)",
        "",
        "## 各主題對照與可改善點（現有 `edu_json` vs 接地候選）",
        "",
        "| `topic_key` | ICD-10 | 接地 | 安全 Gate | 可改善點 | 來源 |",
        "| :--- | :--- | :--- | :--- | :--- | :--- |",
    ]
    for r in rows:
        g_str = "✅" if r["grounded"] else "❌"
        imp_str = "；".join(r["improvements"])
        lines.append(f"| `{r['topic_key']}` | `{r['icd10']}` | {g_str} | **{r['safety']}** | {imp_str} | {r['source_url']} |")

    rep_file = Path(report_path)
    rep_file.parent.mkdir(parents=True, exist_ok=True)
    rep_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return {"total": total, "grounded_count": grounded_cnt, "safety_pass_count": safety_pass_cnt, "report_path": str(rep_file)}
