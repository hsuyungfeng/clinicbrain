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


# ---------------------------------------------------------------------------
# Phase 59 T4: 失敗原因記錄、重試、fallback_reason 與真·原文接地率測試
# ---------------------------------------------------------------------------


def test_enrich_with_llm_retry_succeeds_on_third_attempt():
    """Phase 59 T4(b): max_attempts=3 下前兩次失敗、第三次成功回傳 llm，且記錄失敗 code。"""
    from src.visual.icd10_enrichment import enrich_with_llm

    catalog = load_icd10_catalog()
    entry = copy.deepcopy(next(item for item in catalog if item["topic_key"] == "icd-j45909-asthma"))

    valid_json = json.dumps({
        "pathophysiology": "氣道慢性發炎使黏膜腫脹與平滑肌收縮，造成氣流進出受阻。",
        "clinical_presentation": "常見反覆喘鳴、胸悶、呼吸不順與夜間咳嗽等症狀。",
        "management_care": "依醫囑規律進行長期控制並減少接觸過敏原與二手菸刺激。",
        "red_flags_prevention": "若出現嚴重呼吸困難、嘴唇發紫或說話困難，請立即前往急診。",
    }, ensure_ascii=False)
    forbidden_json = json.dumps({
        "pathophysiology": "氣道慢性發炎使黏膜腫脹與平滑肌收縮，造成氣流進出受阻。",
        "clinical_presentation": "常見反覆喘鳴、胸悶、呼吸不順與夜間咳嗽等症狀。",
        "management_care": "規律吸藥並配合生活調整就可以完全根治不再發作。",
        "red_flags_prevention": "若出現嚴重呼吸困難、嘴唇發紫或說話困難，請立即前往急診。",
    }, ensure_ascii=False)

    responses = iter(["非 JSON 格式", forbidden_json, valid_json])
    recorded_codes = []

    out, source = enrich_with_llm(
        entry,
        lambda _p: next(responses),
        max_attempts=3,
        on_attempt_fail=recorded_codes.append,
    )
    assert source == "llm"
    assert recorded_codes == ["parse_error", "forbidden_phrase"]
    assert out["clinical_summary"]["management_care"].startswith("依醫囑規律")


def test_enrich_with_llm_all_fail_records_reason_and_fallbacks():
    """Phase 59 T4(c): max_attempts=3 全失敗回 offline_fallback，並收集 3 次失敗 code。"""
    from src.visual.icd10_enrichment import enrich_with_llm

    catalog = load_icd10_catalog()
    entry = copy.deepcopy(next(item for item in catalog if item["topic_key"] == "icd-j45909-asthma"))
    digit_json = json.dumps({
        "pathophysiology": "氣道慢性發炎使黏膜腫脹與平滑肌收縮，造成氣流進出受阻。",
        "clinical_presentation": "常見反覆喘鳴、胸悶、呼吸不順與夜間咳嗽等症狀。",
        "management_care": "每天配合醫師檢查 2 次並維持室內通風與清潔。",
        "red_flags_prevention": "若出現嚴重呼吸困難、嘴唇發紫或說話困難，請立即前往急診。",
    }, ensure_ascii=False)

    recorded = []
    _out, source = enrich_with_llm(
        entry,
        lambda _p: digit_json,
        max_attempts=3,
        on_attempt_fail=recorded.append,
    )
    assert source == "offline_fallback"
    assert recorded == ["arabic_digit", "arabic_digit", "arabic_digit"]


def test_candidate_writes_fallback_reason_on_failure(tmp_path):
    """Phase 59 T4(d): 全失敗時候選檔寫入 fallback_reason，成功時為 None。"""
    catalog = load_icd10_catalog()
    entry = copy.deepcopy(next(item for item in catalog if item["topic_key"] == "icd-j45909-asthma"))

    fake_resp = MagicMock()
    fake_resp.raise_for_status = MagicMock()
    fake_resp.json.return_value = {
        "success": True,
        "data": {"markdown": "Asthma is a common long-term condition of the airways causing wheezing and coughing."},
    }

    res = extract_and_validate_candidate(
        entry,
        "https://www.nhs.uk/conditions/asthma/",
        candidates_dir=tmp_path,
        robots_fn=lambda _u: True,
        http_post=lambda *_a, **_kw: fake_resp,
        llm_call=lambda _p: "無法解析的非JSON輸出",
        max_attempts=3,
    )
    assert res["extraction_source"] == "offline_fallback"
    assert res["fallback_reason"] == "parse_error"

    saved = json.loads(Path(res["candidate_path"]).read_text(encoding="utf-8"))
    assert saved["fallback_reason"] == "parse_error"


def test_eval_report_distinguishes_llm_and_fallback_counts(tmp_path):
    """Phase 59 T4(e): 報告正確區分真·原文接地 (llm) 與 offline_fallback 計數。"""
    cand_dir = tmp_path / "candidates"
    rep_dir = tmp_path / "reports"
    cand_dir.mkdir()

    catalog = load_icd10_catalog()
    e1 = copy.deepcopy(next(item for item in catalog if item["topic_key"] == "icd-j069-uri"))
    e2 = copy.deepcopy(next(item for item in catalog if item["topic_key"] == "icd-j45909-asthma"))

    for fname, entry, src, fb in [
        ("icd-j069-uri.json", e1, "llm", None),
        ("icd-j45909-asthma.json", e2, "offline_fallback", "forbidden_phrase"),
    ]:
        (cand_dir / fname).write_text(json.dumps({
            "topic_key": entry["topic_key"],
            "icd10_code": entry.get("icd10_code", ""),
            "status": "candidate",
            "applied": False,
            "extraction_source": src,
            "fallback_reason": fb,
            "provenance": {
                "source_url": "https://www.nhs.uk/conditions/asthma/",
                "fetched_at_utc": "2026-11-29T00:00:00+00:00",
                "markdown_sha256": "c" * 64,
                "license": "UK Open Government Licence v3.0 (OGL)",
            },
            "source_markdown_excerpt": "Long enough authoritative medical markdown excerpt for consistency validation check.",
            "entry": entry,
        }, ensure_ascii=False), encoding="utf-8")

    out = evaluate_all_candidates(
        candidates_dir=cand_dir,
        reports_dir=rep_dir,
        clinic_db_path=tmp_path / "missing_clinic.db",
    )
    m = out["report"]["metrics"]
    assert m["llm_grounded_count"] == 1
    assert m["fallback_count"] == 1
    assert m["llm_grounding_rate"] == 0.5
    md_text = Path(out["md_path"]).read_text(encoding="utf-8")
    assert "真·原文接地率" in md_text
    assert "forbidden_phrase" in md_text


def test_grounded_prompt_reinforced_without_touching_shared_prompt():
    """Phase 59 T3: 強化禁詞句僅加在 58 grounded prompt，不動共享 build_llm_prompt。"""
    from src.visual.firecrawl_grounding import _build_grounded_prompt
    from src.visual.icd10_enrichment import build_llm_prompt

    catalog = load_icd10_catalog()
    entry = catalog[0]
    shared = build_llm_prompt(entry)
    grounded = _build_grounded_prompt(entry, "Some authoritative medical text.")
    assert "數字一律用中文" not in shared
    assert "數字一律用中文" in grounded


# ---------------------------------------------------------------------------
# Phase 60 T5: 多來源擷取、繁中免翻譯、URL 對照表與跨來源彙總測試
# ---------------------------------------------------------------------------


def test_source_url_map_consistent_with_allowlist():
    """Phase 60 T5(1): source_url_map.json 所有非 null URL 皆符合 source_allowlist.json。"""
    from src.scraper.policy import check_url_allowed, load_allowlist

    map_path = Path(__file__).resolve().parents[1] / "data" / "icd10" / "source_url_map.json"
    assert map_path.exists()
    url_map = json.loads(map_path.read_text(encoding="utf-8"))
    allowlist = load_allowlist(Path(__file__).resolve().parents[1] / "data" / "icd10" / "source_allowlist.json")

    topics = url_map.get("topics") or {}
    assert set(topics.keys()) >= {"J06.9", "J45.909", "H66.90"}
    non_null_count = 0
    for icd, info in topics.items():
        for src_name, url in (info.get("sources") or {}).items():
            if url is not None:
                non_null_count += 1
                check_url_allowed(url, allowlist)
    assert non_null_count >= 7


def test_extract_candidate_per_source_filename_and_no_overwrite(tmp_path):
    """Phase 60 T5(2): 分來源輸出 <topic_key>__<source>.json 不覆蓋，不傳維持原檔名。"""
    catalog = load_icd10_catalog()
    entry = copy.deepcopy(next(item for item in catalog if item["topic_key"] == "icd-j069-uri"))

    valid_json = json.dumps({
        "pathophysiology": "上呼吸道黏膜受常見病毒感染引發發炎與分泌物增加。",
        "clinical_presentation": "常見流鼻水、喉嚨痛、輕微咳嗽與鼻塞等表現。",
        "management_care": "多休息與補充水分並依醫師評估追蹤症狀變化。",
        "red_flags_prevention": "若出現高燒不退或呼吸困難，請盡速就醫評估。",
    }, ensure_ascii=False)

    def fake_post(endpoint, json=None, timeout=45.0):
        resp = MagicMock()
        resp.json.return_value = {
            "success": True,
            "data": {"markdown": "Authoritative medical content about common cold symptoms and care " * 5},
        }
        return resp

    r_nhs = extract_and_validate_candidate(
        entry,
        "https://www.nhs.uk/conditions/common-cold/",
        candidates_dir=tmp_path,
        robots_fn=lambda _u: True,
        http_post=fake_post,
        llm_call=lambda _p: valid_json,
        source_name="nhs",
    )
    r_mlp = extract_and_validate_candidate(
        entry,
        "https://medlineplus.gov/ency/article/000678.htm",
        candidates_dir=tmp_path,
        robots_fn=lambda _u: True,
        http_post=fake_post,
        llm_call=lambda _p: valid_json,
        source_name="medlineplus",
    )
    r_legacy = extract_and_validate_candidate(
        entry,
        "https://www.nhs.uk/conditions/common-cold/",
        candidates_dir=tmp_path,
        robots_fn=lambda _u: True,
        http_post=fake_post,
        llm_call=lambda _p: valid_json,
    )

    assert Path(r_nhs["candidate_path"]).name == "icd-j069-uri__nhs.json"
    assert Path(r_mlp["candidate_path"]).name == "icd-j069-uri__medlineplus.json"
    assert Path(r_legacy["candidate_path"]).name == "icd-j069-uri.json"
    assert Path(r_nhs["candidate_path"]).exists()
    assert Path(r_mlp["candidate_path"]).exists()
    assert r_nhs["provenance"]["source_name"] == "nhs"
    assert r_mlp["provenance"]["source_name"] == "medlineplus"


def test_native_zh_prompt_skips_translation(tmp_path):
    """Phase 60 T5(3): health99 (zh-TW) 自動切繁中免翻譯 prompt。"""
    from src.visual.firecrawl_grounding import _build_grounded_prompt

    catalog = load_icd10_catalog()
    entry = copy.deepcopy(next(item for item in catalog if item["topic_key"] == "icd-j45909-asthma"))

    zh_prompt = _build_grounded_prompt(entry, "氣喘是慢性氣道發炎疾病，應避免接觸過敏原。" * 5, native_zh=True)
    assert "請直接依據下方繁體中文權威原文精煉為衛教摘要，勿改寫臨床事實" in zh_prompt
    assert "翻譯並彙整" not in zh_prompt

    captured_prompts = []
    valid_json = json.dumps({
        "pathophysiology": "氣道長期慢性發炎導致黏膜腫脹與氣流受限。",
        "clinical_presentation": "常見反覆喘鳴、胸悶、呼吸不順與夜間咳嗽。",
        "management_care": "依醫囑規律追蹤並遠離過敏原與二手菸。",
        "red_flags_prevention": "若發生嚴重呼吸困難或嘴唇發紫，請立即就醫急診。",
    }, ensure_ascii=False)

    def fake_post(endpoint, json=None, timeout=45.0):
        resp = MagicMock()
        resp.json.return_value = {
            "success": True,
            "data": {"markdown": "國民健康署健康九九氣喘衛教資訊，定期追蹤與遠離過敏原。" * 6},
        }
        return resp

    def fake_llm(prompt: str) -> str:
        captured_prompts.append(prompt)
        return valid_json

    extract_and_validate_candidate(
        entry,
        "https://health99.hpa.gov.tw/health99/Contents?nodeId=97",
        candidates_dir=tmp_path,
        robots_fn=lambda _u: True,
        http_post=fake_post,
        llm_call=fake_llm,
        source_name="health99",
    )
    assert captured_prompts
    assert "請直接依據下方繁體中文權威原文精煉為衛教摘要" in captured_prompts[0]
    assert "翻譯並彙整" not in captured_prompts[0]


def test_eval_cross_source_summary_and_contradiction(tmp_path):
    """Phase 60 T5(4): 跨來源報告正確彙總分來源接地率、矛盾檢查與建議主來源。"""
    cand_dir = tmp_path / "candidates"
    rep_dir = tmp_path / "reports"
    cand_dir.mkdir()

    catalog = load_icd10_catalog()
    base = copy.deepcopy(next(item for item in catalog if item["topic_key"] == "icd-j45909-asthma"))

    for src, ext_src, url, lic in [
        ("nhs", "llm", "https://www.nhs.uk/conditions/asthma/", "UK OGL"),
        ("medlineplus", "offline_fallback", "https://medlineplus.gov/ency/article/000141.htm", "NIH Public Domain"),
        ("health99", "llm", "https://health99.hpa.gov.tw/health99/Contents?nodeId=97", "政府資料開放授權條款"),
    ]:
        e = copy.deepcopy(base)
        (cand_dir / f"icd-j45909-asthma__{src}.json").write_text(json.dumps({
            "topic_key": "icd-j45909-asthma",
            "icd10_code": "J45.909",
            "status": "candidate",
            "applied": False,
            "extraction_source": ext_src,
            "fallback_reason": "forbidden_phrase" if ext_src == "offline_fallback" else None,
            "provenance": {
                "source_name": src,
                "source_url": url,
                "fetched_at_utc": "2026-11-29T00:00:00+00:00",
                "markdown_sha256": "d" * 64,
                "license": lic,
            },
            "source_markdown_excerpt": "Long enough authoritative medical markdown excerpt for consistency validation check.",
            "entry": e,
        }, ensure_ascii=False), encoding="utf-8")

    out = evaluate_all_candidates(
        candidates_dir=cand_dir,
        reports_dir=rep_dir,
        clinic_db_path=tmp_path / "missing_clinic.db",
    )
    cs = out["report"]["cross_source_summary"]
    assert cs["source_metrics"]["health99"]["llm_grounding_rate"] == 1.0
    assert cs["source_metrics"]["nhs"]["llm_grounding_rate"] == 1.0
    assert cs["source_metrics"]["medlineplus"]["llm_grounding_rate"] == 0.0
    assert len(cs["topics"]) == 1
    t = cs["topics"][0]
    assert t["recommended_primary_source"] == "health99"
    assert t["auto_merged"] is False
    assert any("mixed_llm_and_fallback" in c for c in t["contradictions"])
    md_text = Path(out["md_path"]).read_text(encoding="utf-8")
    assert "跨來源彙總" in md_text
    assert "`health99`" in md_text
