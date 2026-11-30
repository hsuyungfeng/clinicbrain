"""Phase 62 T7: medispa_safety_gate 五類規則、Track B 雙診所抓取快取與 no_source_medispa 全 mock 測試。"""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock

from scripts.run_nhi_edu_grounding_batch import run_nhi_grounding_batch
from src.visual.medispa_safety import check_medispa_safety_gate


def _base_medispa_edu(topic_key: str = "tree-botox-injection", title: str = "肉毒桿菌素注射") -> dict:
    return {
        "topic_key": topic_key,
        "title": title,
        "definition": {"summary": "透過神經肌肉傳導調節改善動態紋路。", "anatomy_note": "作用於表情肌群。", "key_point": "實際效果因個人體質而異，須由專科醫師親自評估。"},
        "comparison": {
            "left_title": "動態皺紋",
            "right_title": "靜態細紋",
            "rows": [
                {"aspect": "成因", "left_value": "肌肉收縮", "right_value": "膠原流失"},
                {"aspect": "評估", "left_value": "醫師評估施打部位", "right_value": "視膚況綜合規劃"},
            ],
        },
        "causes_risks": {"flow_steps": ["表情收縮", "訊號阻斷", "肌肉放鬆"], "risk_factors": ["過敏體質", "懷孕哺乳", "神經肌肉疾患"]},
        "symptoms_complications": {"symptoms": ["表情紋明顯", "抬頭紋"], "complications": [{"name": "局部瘀青紅腫", "description": "短期反應通常數日消退"}, {"name": "不對稱風險", "description": "需回診由專科醫師評估"}]},
        "diagnosis": {"methods": [{"method": "術前門診評估", "purpose": "評估肌肉動態與個人體質差異"}, {"method": "病史確認", "purpose": "排除禁忌症"}]},
        "prevention_myth": {"tips": ["術後避免搓揉施打部位", "依醫囑回診追蹤", "了解個人體質差異與可能副作用"], "myth_buster": "療程效果因人而異，並非施打越多越好。"},
        "red_flags_takeaway": {"red_flags": ["吞嚥或呼吸困難", "嚴重眼瞼下垂或視力模糊"], "takeaway": "效果因個人體質而異，術後可能紅腫瘀青，須由專科醫師親自評估。"},
        "animation_hints": {
            "s1_trigger_label": "表情肌肉收縮",
            "s1_lesion_label": "動態紋路加深",
            "s1_defense_label": "專科醫師評估",
            "s1_step_labels": ["術前專業評估", "精準部位施作", "術後溫和照護"],
            "s1_caption": "療程實際效果因個人體質而異，須由專科醫師親自評估施作範圍。",
            "s2_left_title": "動態表情紋",
            "s2_left_note": "肌肉收縮造成紋路",
            "s2_right_title": "術後短期反應",
            "s2_right_note": "可能紅腫或局部瘀青",
            "s2_caption": "術後可能出現局部紅腫或瘀青等短期反應，需依專科醫師指示照護。",
            "s3_care_items": ["避免用力搓揉", "依醫囑定期回診", "留意異常反應"],
            "s3_red_flags": ["呼吸吞嚥困難", "嚴重過敏腫脹"],
            "s3_myth_note": "療程效果因個人體質與膚況而異",
            "s3_takeaway": "術前與專科醫師充分溝通評估風險",
            "s3_caption": "若出現紅腫加劇或吞嚥困難等併發症警訊，請立即回診就醫評估。",
        },
    }


def test_medispa_safety_gate_passes_compliant_content():
    res = check_medispa_safety_gate(_base_medispa_edu())
    assert res["passed"] is True
    assert res["status"] == "PASS"


def test_medispa_safety_gate_blocks_all_five_categories():
    # 1. 誇大／最高級
    e1 = _base_medispa_edu()
    e1["definition"]["summary"] = "無痛且零恢復期，立即見效。"
    r1 = check_medispa_safety_gate(e1)
    assert not r1["passed"] and any("exaggeration_or_superlative" in v for v in r1["violations"])

    # 2. 價格／促銷誘導
    e2 = _base_medispa_edu()
    e2["prevention_myth"]["tips"].append("本月限時特價買一送一")
    r2 = check_medispa_safety_gate(e2)
    assert not r2["passed"] and any("price_or_promo_inducement" in v for v in r2["violations"])

    # 3. 保證結果／無副作用
    e3 = _base_medispa_edu()
    e3["definition"]["key_point"] = "保證變美且絕對安全無副作用。"
    r3 = check_medispa_safety_gate(e3)
    assert not r3["passed"] and any("guaranteed_outcome_or_dosage" in v for v in r3["violations"])

    # 4. 外泌體／再生逾越適應症
    e4 = _base_medispa_edu()
    e4["definition"]["summary"] = "採用幹細胞治療達成注射回春效果。"
    r4 = check_medispa_safety_gate(e4)
    assert not r4["passed"] and any("offlabel_regenerative_claim" in v for v in r4["violations"])

    # 5. 缺少強制正向風險／個體差異揭露
    e5 = {"definition": {"summary": "一般醫療原理說明。"}}
    r5 = check_medispa_safety_gate(e5)
    assert not r5["passed"] and any("missing_required_disclosure" in v for v in r5["violations"])


def test_track_b_batch_caches_shared_url_and_skips_tier3_medispa(tmp_path):
    url_map = tmp_path / "url_map.json"
    url_map.write_text(json.dumps({
        "mappings": [
            {
                "topic_key": "tree-3503264627-lipoma-aspiration",
                "title": "微創脂肪瘤抽吸",
                "icd10": "",
                "track": "B",
                "tier": 1,
                "source_name": "nhs",
                "source_url": "https://www.nhs.uk/conditions/lipoma/",
                "skip_reason": None,
            },
            {
                "topic_key": "tree-lipoma-aspiration",
                "title": "微創脂肪瘤切除",
                "icd10": "",
                "track": "B",
                "tier": 1,
                "source_name": "nhs",
                "source_url": "https://www.nhs.uk/conditions/lipoma/",
                "skip_reason": None,
            },
            {
                "topic_key": "tree-thermage-flx-rf",
                "title": "鳳凰電波",
                "icd10": "",
                "track": "B",
                "tier": 3,
                "source_name": None,
                "source_url": None,
                "skip_reason": "no_source_medispa",
            },
        ]
    }, ensure_ascii=False), encoding="utf-8")

    post_calls = []

    def fake_post(endpoint, json=None, timeout=45.0):
        post_calls.append(json["url"])
        resp = MagicMock()
        resp.json.return_value = {
            "success": True,
            "data": {"markdown": "NHS Lipoma medical overview: lipomas are harmless fatty lumps beneath the skin. " * 4},
        }
        return resp

    captured_prompts = []

    def fake_llm(prompt: str) -> str:
        captured_prompts.append(prompt)
        return json.dumps(_base_medispa_edu(), ensure_ascii=False)

    ckpt_path = tmp_path / "_checkpoint.json"
    res = run_nhi_grounding_batch(
        url_map_path=url_map,
        candidates_dir=tmp_path / "cands",
        checkpoint_path=ckpt_path,
        clinic_db_path=tmp_path / "missing.db",
        batch_size=10,
        track="B",
        robots_fn=lambda _u: True,
        http_post=fake_post,
        llm_call=fake_llm,
    )
    assert res["success"] == 2
    assert res["failures"] == 0
    # 雙診所共用同一 source_url，只應打 1 次 Firecrawl！
    assert len(post_calls) == 1
    assert "台灣醫療法" in captured_prompts[0]
    ckpt = json.loads(ckpt_path.read_text(encoding="utf-8"))
    assert ckpt["records"]["tree-thermage-flx-rf"]["status"] == "no_source_medispa"
