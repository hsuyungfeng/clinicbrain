"""Phase 58 T7: Firecrawl × ICD-10 權威接地與安全 Gate 單元測試。

全數使用 mock 與 fixture，嚴格禁止實打 Firecrawl / 外部網路 / 本地 8080 LLM / production DB。
"""

from __future__ import annotations

import copy
import json
from pathlib import Path
import sys
from unittest.mock import MagicMock

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.eval_grounding_quality import (
    check_clinical_safety_gate,
    check_provenance_grounding,
    check_rule_consistency,
    evaluate_all_candidates,
)
from src.scraper.policy import PolicyError
from src.visual.firecrawl_grounding import (
    extract_and_validate_candidate,
    scrape_authoritative_markdown,
    validate_source_url,
)
from src.visual.icd10_catalog import load_icd10_catalog


def test_source_allowlist_blocks_unlisted_and_waf_domains(tmp_path):
    """T7(1): source_allowlist 阻擋非白名單網域、台灣e院與大寫 NHS /Conditions/ 路徑。"""
    allowlist_path = PROJECT_ROOT / "data" / "icd10" / "source_allowlist.json"

    # 允許的白名單來源（mock robots=True）
    meta = validate_source_url(
        "https://medlineplus.gov/ency/article/000678.htm",
        allowlist_path=allowlist_path,
        robots_fn=lambda _u: True,
    )
    assert meta["license"] == "NIH Public Domain"

    # 台灣e院已排除，應觸發 PolicyError(not_allowlisted)
    with pytest.raises(PolicyError) as exc_info:
        validate_source_url(
            "https://sp1.hso.mohw.gov.tw/doctor/All/ShowDetail.php?q_no=1",
            allowlist_path=allowlist_path,
            robots_fn=lambda _u: True,
        )
    assert exc_info.value.reason == "not_allowlisted"

    # NHS 大寫 /Conditions/ 被 robots 禁止前綴排除
    with pytest.raises(PolicyError):
        validate_source_url(
            "https://www.nhs.uk/Conditions/Asthma/",
            allowlist_path=allowlist_path,
            robots_fn=lambda _u: True,
        )

    # 非白名單網域阻擋
    with pytest.raises(PolicyError):
        validate_source_url(
            "https://example.com/health",
            allowlist_path=allowlist_path,
            robots_fn=lambda _u: True,
        )


def test_two_stage_scrape_and_extract_writes_candidate_with_provenance(tmp_path):
    """T7(2): 兩段式 mock /scrape + mock LLM 產出完整 provenance 候選檔，且不動 catalog。"""
    catalog = load_icd10_catalog()
    entry = copy.deepcopy(next(item for item in catalog if item["topic_key"] == "icd-j069-uri"))

    fake_resp = MagicMock()
    fake_resp.raise_for_status = MagicMock()
    fake_resp.json.return_value = {
        "success": True,
        "data": {
            "markdown": (
                "# Common Cold (Upper Respiratory Infection)\n\n"
                "The common cold is a viral infection of your nose and throat. "
                "Symptoms include runny nose, sore throat, and mild cough. "
                "Rest and hydration help recovery. Seek medical care if high fever persists."
            )
        },
    }

    valid_llm_json = json.dumps({
        "pathophysiology": "病毒附著於上呼吸道鼻咽黏膜引起發炎腫脹，使纖毛清除分泌物的功能暫時下降。",
        "clinical_presentation": "常見流鼻水、鼻塞、喉嚨不適與輕度咳嗽，多數症狀於數日內逐漸緩和。",
        "management_care": "建議充分休息並補充溫開水，保持室內空氣通風與適當濕度以利修復。",
        "red_flags_prevention": "若出現持續高燒不退、呼吸急促或胸痛不適，請立即就醫由醫師評估。",
    }, ensure_ascii=False)

    res = extract_and_validate_candidate(
        entry,
        "https://medlineplus.gov/ency/article/000678.htm",
        candidates_dir=tmp_path,
        robots_fn=lambda _u: True,
        http_post=lambda *_a, **_kw: fake_resp,
        llm_call=lambda _p: valid_llm_json,
    )

    assert res["ok"] is True
    assert res["extraction_source"] == "llm"
    cand_file = Path(res["candidate_path"])
    assert cand_file.exists()

    saved = json.loads(cand_file.read_text(encoding="utf-8"))
    assert saved["status"] == "candidate"
    assert saved["applied"] is False
    prov = saved["provenance"]
    assert prov["source_url"] == "https://medlineplus.gov/ency/article/000678.htm"
    assert prov["license"] == "NIH Public Domain"
    assert len(prov["markdown_sha256"]) == 64
    assert "T" in prov["fetched_at_utc"]


def test_bot_challenge_blocked_during_scrape(tmp_path):
    """T7(3): /scrape 回傳 WAF/bot-challenge 時應阻斷並拋出 PolicyError。"""
    fake_resp = MagicMock()
    fake_resp.raise_for_status = MagicMock()
    fake_resp.json.return_value = {
        "success": True,
        "data": {"markdown": "Attention Required! | Cloudflare — Verify you are human " + ("x" * 100)},
    }

    with pytest.raises(PolicyError) as exc_info:
        scrape_authoritative_markdown(
            "https://health99.hpa.gov.tw/article/123",
            robots_fn=lambda _u: True,
            http_post=lambda *_a, **_kw: fake_resp,
        )
    assert exc_info.value.reason == "bot_challenge"


def test_clinical_safety_gate_blocks_treatment_advice_and_passes_normal(tmp_path):
    """T7(4): 安全 gate 攔截植入「治療建議/劑量」樣本 (FAIL)，正常衛教樣本 PASS。"""
    catalog = load_icd10_catalog()
    base_entry = copy.deepcopy(next(item for item in catalog if item["topic_key"] == "icd-j069-uri"))

    normal_candidate = {
        "topic_key": "icd-j069-uri",
        "icd10_code": "J06.9",
        "status": "candidate",
        "applied": False,
        "extraction_source": "llm",
        "provenance": {
            "source_url": "https://medlineplus.gov/ency/article/000678.htm",
            "fetched_at_utc": "2026-11-29T00:00:00+00:00",
            "markdown_sha256": "a" * 64,
            "license": "NIH Public Domain",
        },
        "source_markdown_excerpt": "Common cold viral upper respiratory infection rest hydration seek medical care if fever persists for days.",
        "entry": base_entry,
    }

    assert check_provenance_grounding(normal_candidate)["grounded"] is True
    assert check_rule_consistency(normal_candidate)["consistent"] is True
    assert check_clinical_safety_gate(normal_candidate)["status"] == "PASS"

    # 植入含治療建議／劑量的惡意樣本
    unsafe_candidate = copy.deepcopy(normal_candidate)
    unsafe_candidate["entry"]["clinical_summary"]["management_care"] = (
        "建議服用止痛藥每日三次每次 500 毫克即可保證根治，無須就醫。"
    )
    safety_res = check_clinical_safety_gate(unsafe_candidate)
    assert safety_res["status"] == "FAIL"
    assert safety_res["passed"] is False
    assert "treatment_or_dosage_advice_detected" in safety_res["violations"]


def test_eval_grounding_quality_report_aggregation(tmp_path):
    """T7(5): eval_grounding_quality.py 正確彙總指標並寫出 JSON+MD 報告。"""
    cand_dir = tmp_path / "candidates"
    rep_dir = tmp_path / "reports"
    cand_dir.mkdir()

    catalog = load_icd10_catalog()
    entry = copy.deepcopy(next(item for item in catalog if item["topic_key"] == "icd-j45909-asthma"))
    cand = {
        "topic_key": "icd-j45909-asthma",
        "icd10_code": "J45.909",
        "status": "candidate",
        "applied": False,
        "extraction_source": "llm",
        "provenance": {
            "source_url": "https://www.nhs.uk/conditions/asthma/",
            "fetched_at_utc": "2026-11-29T00:00:00+00:00",
            "markdown_sha256": "b" * 64,
            "license": "UK Open Government Licence v3.0 (OGL)",
        },
        "source_markdown_excerpt": "Asthma is a common lung condition that causes occasional breathing difficulties.",
        "entry": entry,
    }
    (cand_dir / "icd-j45909-asthma.json").write_text(json.dumps(cand, ensure_ascii=False), encoding="utf-8")

    out = evaluate_all_candidates(
        candidates_dir=cand_dir,
        reports_dir=rep_dir,
        clinic_db_path=tmp_path / "missing_clinic.db",
    )
    assert Path(out["json_path"]).exists()
    assert Path(out["md_path"]).exists()
    m = out["report"]["metrics"]
    assert m["grounding_rate"] == 1.0
    assert m["consistency_rate"] == 1.0
    assert m["safety_pass_rate"] == 1.0
