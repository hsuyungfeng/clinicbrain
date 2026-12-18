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
    monkeypatch.setattr(triage_mod, "validate_ir", lambda ir: (True, "ok"))
    monkeypatch.setattr(triage_mod, "validate_visual_text", lambda txt: (True, "ok"))

    # 0.84 -> yellow
    monkeypatch.setattr(triage_mod, "score_visual_ir_alignment", lambda tree, ir: {"score": 0.84, "neg_hits": 0})
    r_84 = classify_visual_triage(valid_ir, "術後照護")
    assert r_84["triage_tier"] == "yellow"
    assert r_84["alignment_score_raw"] == 0.84
    assert r_84["alignment_score"] == 84

    # 0.85 + compliance_ok -> green
    monkeypatch.setattr(triage_mod, "score_visual_ir_alignment", lambda tree, ir: {"score": 0.85, "neg_hits": 0})
    r_85 = classify_visual_triage(valid_ir, "術後照護")
    assert r_85["triage_tier"] == "green"
    assert r_85["compliance_ok"] is True
    assert r_85["alignment_score"] == 85

    # 0.95 但 neg_hits > 0 -> yellow
    monkeypatch.setattr(triage_mod, "score_visual_ir_alignment", lambda tree, ir: {"score": 0.95, "neg_hits": 1})
    r_neg = classify_visual_triage(valid_ir, "術後照護")
    assert r_neg["triage_tier"] == "yellow"
    assert r_neg["compliance_ok"] is False

    # 0.95 但 validate_ir 失敗 -> yellow
    monkeypatch.setattr(triage_mod, "score_visual_ir_alignment", lambda tree, ir: {"score": 0.95, "neg_hits": 0})
    monkeypatch.setattr(triage_mod, "validate_ir", lambda ir: (False, "missing scenes"))
    r_ir_err = classify_visual_triage(valid_ir, "術後照護")
    assert r_ir_err["triage_tier"] == "yellow"
    assert r_ir_err["compliance_ok"] is False


def test_visual_triage_real_validate_ir_and_alignment_no_mock():
    """不 mock validate_ir / score_visual_ir_alignment，確認真實介面回傳正確分數與綠燈判定。"""
    from src.visual.blueprints import default_params

    real_ir = {
        "topic_key": "tree-icd-j0190-sinusitis",
        "title": "急性鼻竇炎原理圖解",
        "keywords": ["急性鼻竇炎", "鼻竇引流", "生理食鹽水洗鼻"],
        "scenes": [
            {
                "blueprint": "process_diagram",
                "title": "鼻竇引流受阻過程",
                "caption": "當病毒或細菌感染鼻竇黏膜時，黏膜充血腫脹導致鼻竇開口阻塞，纖毛清除功能下降，分泌物積聚於鼻竇腔內引發臉部悶痛。",
                "duration_sec": 8,
                "labels": [{"text": "鼻竇黏膜腫脹", "tone": "warning"}, {"text": "開口引流受阻", "tone": "neutral"}],
                "params": default_params("process_diagram"),
            },
            {
                "blueprint": "contrast",
                "title": "錯誤與正確照護對照",
                "caption": "鼻塞時用力擤鼻涕會加重鼻竇開口腫脹，正確做法是以溫生理食鹽水溫和沖洗鼻腔，保持黏膜濕潤與引流通暢。",
                "duration_sec": 8,
                "labels": [{"text": "避免用力擤鼻", "tone": "warning"}, {"text": "溫鹽水溫和洗鼻", "tone": "optimal"}],
                "params": default_params("contrast"),
            },
            {
                "blueprint": "timeline",
                "title": "照護與恢復階段",
                "caption": "急性鼻竇炎需經歷黏膜消腫、引流改善與屏障修復等階段，若出現眼眶腫脹或劇烈頭痛請立即就醫，恢復因人而異由醫師評估。",
                "duration_sec": 8,
                "labels": [{"text": "黏膜消腫", "tone": "neutral"}, {"text": "引流恢復", "tone": "optimal"}],
                "params": default_params("timeline"),
            },
        ],
    }
    res = classify_visual_triage(real_ir, "急性鼻竇炎原理圖解")
    assert res["compliance_ok"] is True
    assert res["alignment_score_raw"] >= 0.85
    assert res["triage_tier"] == "green"
    assert res["triage_reasons"] == []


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


def test_select_lessons_prevents_cross_specialty_false_positives():
    """外科手術樹在術前／術後提及糖尿病或消化時，不應誤觸內科 primary_care 禁用詞教訓；真正內科樹仍正常命中。"""
    from src.visual.harness_optimizer import select_lessons_for_tree

    facelift_tree = {
        "doc_id": "3503264627-full-deep-plane-facelift",
        "title": "高位深層筋膜全臉拉皮手術",
        "pre_op": "若有糖尿病或高血壓請提前告知醫師；術後請吃好消化的食物避免便秘。",
    }
    matched_facelift = {l["lesson_id"] for l in select_lessons_for_tree(facelift_tree)}
    assert "lesson-pc-gi-tract" not in matched_facelift
    assert "lesson-pc-vascular-metabolic" not in matched_facelift

    paronychia_tree = {
        "doc_id": "3503264627-paronychia-matrixectomy",
        "title": "甲溝炎嵌甲甲床重整手術",
        "pre_op": "糖尿病患者需特別留意傷口癒合與血糖控制。",
    }
    matched_paronychia = {l["lesson_id"] for l in select_lessons_for_tree(paronychia_tree)}
    assert "lesson-pc-vascular-metabolic" not in matched_paronychia

    htn_tree = {
        "doc_id": "icd-i10-hypertension",
        "title": "原發性高血壓",
        "summary_text": "血壓長期偏高對血管壁之影響。",
    }
    matched_htn = {l["lesson_id"] for l in select_lessons_for_tree(htn_tree)}
    assert "lesson-pc-vascular-metabolic" in matched_htn

