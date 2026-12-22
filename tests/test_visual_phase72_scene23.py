"""Phase 72 T1-T4 單元測試（先寫測試再修）。"""

from __future__ import annotations

from src.visual import autodraft, autodraft_ir, blueprints


def test_t1_contrast_points_and_icons_shaping():
    valid = {
        "right": {
            "title": "正確做法",
            "note": "溫和清潔",
            "footnote": "遵從醫囑",
            "points": ["少量多次喝電解質水", "避免油膩刺激飲食"],
            "icons": ["water_cup", "diet"],
        },
        "left": {
            "title": "錯誤做法",
            "note": "用力抓",
            "core_label": "傷口惡化",
            "footnote": "易感染",
            "icon": "no_scratch",
        },
    }
    shaped = autodraft_ir.shape_scene2_contrast_params(valid)
    assert shaped is not None
    assert shaped["right"]["points"] == ["少量多次喝電解質水", "避免油膩刺激飲食"]
    assert shaped["right"]["icons"] == ["water_cup", "diet"]
    assert shaped["left"]["icon"] == "no_scratch"

    # 超過 12 字必須退回 None，不得截斷
    too_long = {
        "left": {"title": "錯誤", "note": "抓", "core_label": "惡化", "footnote": "危險"},
        "right": {"title": "正確", "note": "擦", "footnote": "安全", "points": ["這是一段超過十二個字的做法說明文字", "第二句"]},
    }
    assert autodraft_ir.shape_scene2_contrast_params(too_long) is None

    # 非法 icon 必須退回 None
    bad_icon = {
        "left": {"title": "錯誤", "note": "抓", "core_label": "惡化", "footnote": "危險", "icon": "unknown_icon"},
        "right": {"title": "正確", "note": "擦", "footnote": "安全", "points": ["多喝水", "多休息"]},
    }
    assert autodraft_ir.shape_scene2_contrast_params(bad_icon) is None


def test_t1_old_ir_without_points_compatible():
    old = {
        "left": {"title": "錯誤做法", "note": "用力抓", "core_label": "傷口惡化", "footnote": "易感染"},
        "right": {"title": "正確做法", "note": "溫和清潔", "footnote": "遵從醫囑"},
    }
    shaped = autodraft_ir.shape_scene2_contrast_params(old)
    assert shaped is not None
    assert "points" not in shaped["right"]


def test_t2_timeline_red_flags_and_stage_notes_in_blueprints():
    bp = blueprints.BLUEPRINTS["timeline"]
    assert "red_flags" in bp["optional_params"]
    assert "stage_notes" in bp["optional_params"]


def test_t2_enforce_scene1_requires_red_flags_for_disease():
    ir = {
        "title": "急性腸胃炎",
        "scenes": [
            {"id": "s1", "blueprint": "organ_zoom", "params": {"organ": "stomach", "label": "胃腸"}},
            {"id": "s2", "blueprint": "contrast", "params": {"left": {"label": "錯", "items": ["a"]}, "right": {"label": "對", "items": ["b"]}}},
            {"id": "s3", "blueprint": "timeline", "params": {"connectors": "none", "steps": [{"label": "1"}, {"label": "2"}, {"label": "3"}]}},
        ],
    }
    tree = {"doc_id": "icd-a09-gastroenteritis", "category": "general"}
    fixed, code = autodraft.enforce_scene1(ir, tree)
    assert fixed is None
    assert code == "missing_red_flag"

    ir["scenes"][2]["params"]["red_flags"] = ["持續高燒", "嚴重脫水"]
    fixed_ok, code_ok = autodraft.enforce_scene1(ir, tree)
    assert fixed_ok is not None
    assert code_ok == "ok"


def test_t2_disease_prompt_includes_points_icons_and_red_flags():
    prompt = autodraft.build_tree_visual_prompt({"doc_id": "icd-a09-gastroenteritis", "title": "急性腸胃炎"})
    assert "points" in prompt
    assert "icons" in prompt
    assert "red_flags" in prompt
    assert "stage_notes" in prompt


def test_t4_nerve_pathway_registered_and_shingles_catalog():
    assert "nerve_pathway" in autodraft_ir.VALID_SCENE1_BLUEPRINTS
    assert "nerve_pathway" in blueprints.BLUEPRINTS
    catalog = autodraft._scene1_catalog()
    shingles = catalog.get("icd-b029-herpes-zoster") or catalog.get("tree-icd-b029-herpes-zoster")
    assert shingles is not None
    assert (shingles.get("scene1_blueprint") or shingles.get("blueprint")) == "nerve_pathway"
    params = shingles.get("scene1_params") or shingles.get("params") or {}
    assert params.get("nerve") == "dermatome_thoracic"


def test_f1_e2e_tree73_parse_and_enforce_and_old_ir_compat():
    import json

    raw_json = json.dumps(
        {
            "title": "足癬",
            "keywords": ["足癬", "香港腳"],
            "scenes": [
                {
                    "title": "足癬機轉",
                    "blueprint": "pathology_mechanism",
                    "params": {
                        "organ_system": "skin_barrier",
                        "organ_label": "足部皮膚",
                        "mechanism_label": "黴菌感染",
                        "step_labels": ["潮濕悶熱", "角質受損", "規律塗藥"],
                    },
                    "caption": "潮濕悶熱環境容易讓足部角質受損並引發黴菌感染，需規律塗藥照護。",
                    "labels": [{"text": "重點說明", "tone": "neutral"}],
                },
                {
                    "title": "照護對比",
                    "blueprint": "contrast",
                    "params": {
                        "left": {"title": "錯誤做法", "note": "穿悶熱鞋", "core_label": "反覆發作", "footnote": "易傳染", "icon": "no_scratch"},
                        "right": {
                            "title": "正確做法",
                            "note": "透氣乾燥",
                            "footnote": "依指示完成療程",
                            "points": ["穿透氣鞋襪勤換襪", "不共用拖鞋與毛巾", "依指示完成藥物療程"],
                            "icons": ["breathable_wear", "wash_hands", "ointment"],
                        },
                    },
                    "caption": "日常應選擇透氣鞋襪並保持雙腳乾爽，避免與他人共用拖鞋或毛巾。",
                    "labels": [{"text": "重點說明", "tone": "neutral"}],
                },
                {
                    "title": "病程與警訊",
                    "blueprint": "timeline",
                    "params": {
                        "connectors": "none",
                        "milestones": ["初期", "中期", "後期"],
                        "red_flags": ["大範圍紅腫請就醫", "滲液化膿盡速回診", "疼痛加劇應就診"],
                        "stage_notes": ["保持足部乾燥清潔", "症狀改善仍須續擦", "完成整個抗黴菌療程"],
                    },
                    "caption": "即使症狀改善仍應完成抗黴菌療程，若出現大範圍紅腫或滲液化膿仍須由醫師評估。",
                    "labels": [{"text": "重點說明", "tone": "neutral"}],
                },
            ],
        },
        ensure_ascii=False,
    )
    ir, code = autodraft.parse_and_build_tree_ir(raw_json, "icd-b353-tinea", "足癬")
    assert ir is not None and code == "ok"
    enforced, e_code = autodraft.enforce_scene1(ir, {"doc_id": "icd-b353-tinea", "category": "general"})
    assert enforced is not None and e_code == "ok"

    # 舊 IR 相容性：不帶新參數仍通過 validate_params
    ok_c, _ = blueprints.validate_params(
        "contrast",
        {
            "left": {"title": "錯誤", "note": "抓", "core_label": "惡化", "footnote": "危險"},
            "right": {"title": "正確", "note": "擦", "footnote": "安全"},
        },
    )
    assert ok_c is True
    ok_t, _ = blueprints.validate_params(
        "timeline",
        {"milestones": ["初期", "中期", "後期"], "connectors": "none"},
    )
    assert ok_t is True


def test_round5_nerve_pathway_parse_and_enforce_for_shingles():
    import json

    raw_json = json.dumps(
        {
            "title": "帶狀皰疹",
            "keywords": ["帶狀皰疹", "皮蛇"],
            "scenes": [
                {
                    "title": "帶狀皰疹機轉",
                    "blueprint": "nerve_pathway",
                    "params": {
                        "nerve": "dermatome_thoracic",
                        "origin_label": "脊髓神經節",
                        "region_label": "單側胸腹皮節",
                        "lesion_label": "帶狀群聚水泡",
                        "step_labels": ["病毒潛伏神經節", "沿感覺神經擴散", "單側帶狀水泡"],
                    },
                    "caption": "水痘病毒潛伏於脊髓神經節，免疫力下降時沿單側感覺神經擴散成水泡。",
                    "labels": [{"text": "重點說明", "tone": "neutral"}],
                },
                {
                    "title": "照護對比",
                    "blueprint": "contrast",
                    "params": {
                        "left": {"title": "錯誤做法", "note": "抓破水泡", "core_label": "細菌感染", "footnote": "容易留疤", "icon": "no_scratch"},
                        "right": {
                            "title": "正確做法",
                            "note": "保持清潔",
                            "footnote": "依指示服完療程",
                            "points": ["保持患部清潔乾燥", "抗病毒藥依指示服完"],
                            "icons": ["wash_hands", "ointment"],
                        },
                    },
                    "caption": "切勿自行抓破水泡以免細菌感染留疤，應保持患部清潔乾燥並依指示完成療程。",
                    "labels": [{"text": "重點說明", "tone": "neutral"}],
                },
                {
                    "title": "病程與警訊",
                    "blueprint": "timeline",
                    "params": {
                        "connectors": "nerve_regeneration",
                        "milestones": ["水泡期", "結痂期", "追蹤期"],
                        "red_flags": ["水泡近眼睛速就醫", "劇烈疼痛請就醫"],
                        "stage_notes": ["保持患部清潔乾燥", "結痂後自然脫落", "持續疼痛應回診追蹤"],
                    },
                    "caption": "水泡結痂後應讓其自然脫落，若水泡靠近眼睛或疼痛持續仍須由醫師評估。",
                    "labels": [{"text": "重點說明", "tone": "neutral"}],
                },
            ],
        },
        ensure_ascii=False,
    )
    ir, code = autodraft.parse_and_build_tree_ir(raw_json, "icd-b029-herpes-zoster", "帶狀皰疹")
    assert ir is not None and code == "ok"
    enforced, e_code = autodraft.enforce_scene1(ir, {"doc_id": "icd-b029-herpes-zoster", "category": "general"})
    assert enforced is not None and e_code == "ok"
    assert enforced["scenes"][0]["blueprint"] == "nerve_pathway"
