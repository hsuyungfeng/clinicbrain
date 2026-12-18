"""Phase 76B 測試：pending 視覺卡與 FAQ 雙軌綠／黃自動分流。"""

from unittest.mock import patch

import src.visual.triage as triage_mod
from src.visual.triage import classify_faq_triage, classify_visual_triage


def test_visual_triage_score_threshold_and_compliance(monkeypatch):
    valid_ir = {
        "schema_version": "1.0",
        "title": "術後照護衛教",
        "scenes": [{"id": "s1", "title": "保持乾燥清潔", "duration_sec": 8}],
    }
    monkeypatch.setattr(triage_mod, "validate_ir", lambda ir: [])
    monkeypatch.setattr(triage_mod, "validate_visual_text", lambda txt: (True, []))

    # 0.84 -> yellow
    monkeypatch.setattr(triage_mod, "score_visual_ir_alignment", lambda ir, topic: {"score": 0.84, "neg_hits": 0})
    r_84 = classify_visual_triage(valid_ir, "術後照護")
    assert r_84["triage_tier"] == "yellow"
    assert r_84["alignment_score_raw"] == 0.84
    assert r_84["alignment_score"] == 84

    # 0.85 + compliance_ok -> green
    monkeypatch.setattr(triage_mod, "score_visual_ir_alignment", lambda ir, topic: {"score": 0.85, "neg_hits": 0})
    r_85 = classify_visual_triage(valid_ir, "術後照護")
    assert r_85["triage_tier"] == "green"
    assert r_85["compliance_ok"] is True
    assert r_85["alignment_score"] == 85

    # 0.95 但 neg_hits > 0 -> yellow
    monkeypatch.setattr(triage_mod, "score_visual_ir_alignment", lambda ir, topic: {"score": 0.95, "neg_hits": 1})
    r_neg = classify_visual_triage(valid_ir, "術後照護")
    assert r_neg["triage_tier"] == "yellow"
    assert r_neg["compliance_ok"] is False

    # 0.95 但 validate_ir 失敗 -> yellow
    monkeypatch.setattr(triage_mod, "score_visual_ir_alignment", lambda ir, topic: {"score": 0.95, "neg_hits": 0})
    monkeypatch.setattr(triage_mod, "validate_ir", lambda ir: ["missing scenes"])
    r_ir_err = classify_visual_triage(valid_ir, "術後照護")
    assert r_ir_err["triage_tier"] == "yellow"
    assert r_ir_err["compliance_ok"] is False


def test_faq_triage_calls_validate_with_strict_flags():
    q = "術後傷口何時可以碰水？"
    a = "術後前三天請保持傷口乾燥清潔，避免直接淋浴或泡澡。若出現紅腫熱痛或異常滲液，請立即回診由醫師評估處理。"
    with patch("src.visual.triage.validate_single_faq", wraps=triage_mod.validate_single_faq) as spy:
        res = classify_faq_triage(q, a)
        spy.assert_called_once_with(
            {"question": q, "answer": a},
            check_dosage=True,
            require_doctor_warning=True,
        )
        assert res["triage_tier"] == "green"
        assert res["triage_reasons"] == []


def test_faq_triage_yellow_boundaries():
    # 1. 含用藥劑量句
    r_dosage = classify_faq_triage("術後怎麼吃藥？", "每天服用 500mg 抗生素三次，若有不適請回診由醫師評估。")
    assert r_dosage["triage_tier"] == "yellow"

    # 2. 缺就醫警訊
    r_no_warn = classify_faq_triage("術後可以洗臉嗎？", "術後二十四小時內建議使用生理食鹽水輕拭臉部肌膚即可，避免用力搓揉。")
    assert r_no_warn["triage_tier"] == "yellow"

    # 3. 含簡體字
    r_simp = classify_faq_triage("术后护理", "请保持伤口干燥清洁，若有红肿请尽速就医由医师评估。")
    assert r_simp["triage_tier"] == "yellow"

    # 4. 含價格
    r_price = classify_faq_triage("雷射費用多少？", "單次療程約 5000 元，實際請由醫師現場評估後說明。")
    assert r_price["triage_tier"] == "yellow"

    # 5. 含禁詞（保證）
    r_ban = classify_faq_triage("效果如何？", "本療程保證永久有效，若有疑問請回診由醫師評估。")
    assert r_ban["triage_tier"] == "yellow"

    # 6. 過短／佔位答案
    r_thin = classify_faq_triage("術後照護？", "請回診。")
    assert r_thin["triage_tier"] == "yellow"
