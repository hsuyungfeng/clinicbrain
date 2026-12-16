"""第一場景（scene 1）版型規則測試（2026-12-16 帶狀皰疹／癬動畫第一場景被駁回後修正）。

1. 推理樹對得上基層 36 病目錄：第一場景版型與參數照目錄。
2. 目錄沒有、但可從 doc_id 解析 ICD：用 pathology_mechanism，器官依 ICD 章節。
3. 無效的 organ_system：回傳 invalid_organ_system 請模型重寫，不再默默套用呼吸道。
4. 生成後強制：目錄主題鎖定參數；ICD 主題版型不符回傳 scene1_mismatch。
"""

from __future__ import annotations

import copy
import json

from src.visual.autodraft import (
    _PATHOLOGY_ORGAN_DEFAULT_LABEL,
    _PATHOLOGY_ORGAN_SYSTEMS,
    build_self_healing_feedback,
    enforce_scene1,
    infer_scene1_blueprint,
    parse_and_build_tree_ir,
)
from tests.test_visual_autodraft import VALID_MODEL_JSON


def _with_red_flag(ir: dict) -> dict:
    """第一場景測試用：補上第三場景就醫警訊，避免被警訊檢查擋下。"""
    ir["scenes"][2]["labels"] = list(ir["scenes"][2]["labels"]) + [{"text": "惡化請就醫", "tone": "warning"}]
    ir["scenes"][2].setdefault("params", {})["red_flags"] = ["惡化請就醫"]
    return ir


def _tree(doc_id: str, title: str = "") -> dict:
    return {"doc_id": doc_id, "title": title or doc_id, "summary_text": ""}


def _pathology_json(organ_system: str) -> str:
    data = json.loads(VALID_MODEL_JSON)
    data["scenes"][0] = {
        "blueprint": "pathology_mechanism",
        "title": "病原侵犯黏膜",
        "caption": "病原體侵入黏膜表層後引發局部發炎反應，組織逐漸出現紅腫與分泌增加的情形。",
        "labels": [{"text": "黏膜發炎", "tone": "warning"}],
        "params": {"organ_system": organ_system, "organ_label": "黏膜", "step_labels": ["病原侵入", "局部發炎", "逐步修復"]},
    }
    return json.dumps(data, ensure_ascii=False)


def test_catalog_topic_uses_catalog_scene1():
    bp, info = infer_scene1_blueprint(_tree("icd-b029-herpes-zoster", "帶狀皰疹與神經痛"))
    assert bp == "nerve_pathway"
    assert info["params_template"]["nerve"] == "dermatome_thoracic"
    assert info["params_template"]["origin_label"] == "脊髓神經節"


def test_icd_topic_outside_catalog_infers_organ_by_chapter():
    bp, info = infer_scene1_blueprint(_tree("icd-k35-appendicitis", "急性闌尾炎"))
    assert bp == "pathology_mechanism"
    assert info["params_template"]["organ_system"] == "gi_tract"


def test_non_icd_topic_keeps_legacy_fallback():
    bp, _ = infer_scene1_blueprint(_tree("prp-hair", "自體血小板組織純化"))
    assert bp == "process_diagram"


def test_invalid_organ_system_requests_rewrite():
    ir, code = parse_and_build_tree_ir(_pathology_json("intestine"), topic_key="tree-x", fallback_title="測試")
    assert ir is None
    assert code == "invalid_organ_system"
    feedback = build_self_healing_feedback("invalid_organ_system")
    assert "gi_tract" in feedback and "skin_barrier" in feedback


def test_every_organ_system_has_default_label():
    assert set(_PATHOLOGY_ORGAN_SYSTEMS) <= set(_PATHOLOGY_ORGAN_DEFAULT_LABEL)


def test_enforce_locks_catalog_params_even_if_model_used_process_diagram():
    ir, code = parse_and_build_tree_ir(VALID_MODEL_JSON, topic_key="tree-icd-b353-tinea", fallback_title="足癬")
    assert code == "ok" and ir["scenes"][0]["blueprint"] == "process_diagram"
    locked, code = enforce_scene1(_with_red_flag(copy.deepcopy(ir)), _tree("icd-b353-tinea", "足癬與股癬"))
    assert code == "ok"
    s1 = locked["scenes"][0]
    assert s1["blueprint"] == "pathology_mechanism"
    assert s1["params"]["organ_system"] == "skin_barrier"
    assert s1["params"]["organ_label"] == "角質層"
    # 說明文字仍由模型撰寫
    assert s1["caption"] == ir["scenes"][0]["caption"]


def test_enforce_rejects_wrong_blueprint_for_icd_topic_outside_catalog():
    ir, _ = parse_and_build_tree_ir(VALID_MODEL_JSON, topic_key="tree-icd-k35-appendicitis", fallback_title="闌尾炎")
    out, code = enforce_scene1(ir, _tree("icd-k35-appendicitis", "急性闌尾炎"))
    assert out is None
    assert code == "scene1_mismatch"
    assert "pathology_mechanism" in build_self_healing_feedback("scene1_mismatch")


def test_enforce_corrects_organ_for_icd_topic_outside_catalog():
    ir, code = parse_and_build_tree_ir(
        _pathology_json("respiratory_mucosa"), topic_key="tree-icd-k35-appendicitis", fallback_title="闌尾炎"
    )
    assert code == "ok"
    out, code = enforce_scene1(_with_red_flag(ir), _tree("icd-k35-appendicitis", "急性闌尾炎"))
    assert code == "ok"
    assert out["scenes"][0]["params"]["organ_system"] == "gi_tract"
    assert out["scenes"][0]["params"]["organ_label"] == _PATHOLOGY_ORGAN_DEFAULT_LABEL["gi_tract"]


def test_enforce_leaves_non_icd_topics_untouched():
    ir, _ = parse_and_build_tree_ir(VALID_MODEL_JSON, topic_key="tree-hifu", fallback_title="海芙音波")
    out, code = enforce_scene1(copy.deepcopy(ir), _tree("hifu-lifting", "海芙音波"))
    assert code == "ok"
    assert out == ir


# ---- 第二、第三場景（2026-12-16 討論 1、4A、5、6）----
from src.visual.autodraft import build_tree_visual_prompt  # noqa: E402
from src.visual.autodraft_ir import shape_scene2_contrast_params  # noqa: E402


def _contrast_params(footnote: str) -> dict:
    return {
        "left": {"title": "抓破水泡", "note": "易造成感染", "core_label": "屏障受損", "footnote": footnote},
        "right": {"title": "清潔保護", "note": "保持乾燥", "footnote": "保持清潔乾燥並及早就醫"},
    }


def test_contrast_footnote_over_limit_is_rejected_not_truncated():
    """超過十六字不再硬切成半句，而是回傳 None 讓模型重寫。"""
    assert shape_scene2_contrast_params(_contrast_params("抓破水泡易造成細菌二次感染與留下疤痕")) is None
    ok = shape_scene2_contrast_params(_contrast_params("抓破水泡易造成細菌感染"))
    assert ok["left"]["footnote"] == "抓破水泡易造成細菌感染"


def test_disease_prompt_asks_for_key_message_and_red_flags():
    prompt = build_tree_visual_prompt(_tree("icd-b029-herpes-zoster", "帶狀皰疹與神經痛"))
    assert "就醫警訊" in prompt and "warning" in prompt
    assert "最關鍵" in prompt


def test_non_disease_prompt_has_no_disease_rules():
    prompt = build_tree_visual_prompt(_tree("hifu-lifting", "海芙音波"))
    assert "就醫警訊" not in prompt


def test_disease_topic_requires_red_flag_label_in_scene3():
    ir, _ = parse_and_build_tree_ir(VALID_MODEL_JSON, topic_key="tree-icd-b353-tinea", fallback_title="足癬")
    ir["scenes"][2]["labels"] = [{"text": "角質修復", "tone": "optimal"}]
    out, code = enforce_scene1(copy.deepcopy(ir), _tree("icd-b353-tinea", "足癬與股癬"))
    assert out is None and code == "missing_red_flag"
    assert "warning" in build_self_healing_feedback("missing_red_flag")

    ir["scenes"][2]["params"]["red_flags"] = ["紅腫化膿請就醫"]
    out, code = enforce_scene1(copy.deepcopy(ir), _tree("icd-b353-tinea", "足癬與股癬"))
    assert code == "ok"
