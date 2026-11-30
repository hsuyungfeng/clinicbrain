"""Phase 61 T4: nhi 內容接地 Pilot 單元測試（全 mock，不打網路/LLM 與不動正式 DB）。"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from unittest.mock import MagicMock

from scripts.ground_nhi_edu_pilot import (
    PILOT_TOPICS,
    check_edu_safety_gate,
    evaluate_pilot_candidates,
    ground_nhi_edu_candidate,
    write_pilot_list,
)


def _valid_edu_json_str(topic_key: str, title: str) -> str:
    return json.dumps({
        "topic_key": topic_key,
        "title": title,
        "definition": {"summary": "上呼吸道急性病毒感染，常見於換季與飛沫傳播。", "anatomy_note": "主要影響鼻腔與咽喉黏膜。", "key_point": "多數為自限性感染，適度休息即可改善。"},
        "comparison": {
            "left_title": "一般病毒性感冒",
            "right_title": "細菌性併發症",
            "rows": [
                {"aspect": "常見表現", "left_value": "流鼻水、喉嚨癢", "right_value": "持續高燒、單側劇痛"},
                {"aspect": "處置原則", "left_value": "支持性照護與補水", "right_value": "需由醫師親自評估"},
            ],
        },
        "causes_risks": {"flow_steps": ["飛沫接觸", "黏膜發炎腫脹", "產生分泌物"], "risk_factors": ["免疫力較低", "密閉空間", "未勤洗手"]},
        "symptoms_complications": {"symptoms": ["鼻塞流涕", "喉嚨痛"], "complications": [{"name": "急性鼻竇炎", "description": "黏膜腫脹阻礙引流"}, {"name": "中耳炎", "description": "耳咽管逆流感染"}]},
        "diagnosis": {"methods": [{"method": "理學檢查", "purpose": "觀察咽喉與鼻腔黏膜"}, {"method": "病史詢問", "purpose": "區分病程與警訊"}]},
        "prevention_myth": {"tips": ["勤洗手戴口罩", "適度補充水分", "保持室內通風"], "myth_buster": "一般感冒多為病毒引起，不需自行使用抗生素。"},
        "red_flags_takeaway": {"red_flags": ["持續高燒不退", "呼吸急促困難"], "takeaway": "多休息補水分，遇呼吸困難請立即就醫。"},
        "animation_hints": {
            "s1_trigger_label": "飛沫病毒入侵",
            "s1_lesion_label": "咽喉黏膜腫脹",
            "s1_defense_label": "免疫細胞清除",
            "s1_step_labels": ["病毒附著黏膜", "局部發炎反應", "逐步修復恢復"],
            "s1_caption": "當感冒病毒進入鼻咽部後，黏膜會產生發炎與分泌物反應。",
            "s2_left_title": "一般病毒感冒",
            "s2_left_note": "以流鼻水輕咳為主",
            "s2_right_title": "需就醫警訊",
            "s2_right_note": "高燒不退或呼吸急促",
            "s2_caption": "觀察病程變化，若出現高燒或呼吸困難應盡速就醫評估。",
            "s3_care_items": ["勤洗手戴口罩", "多休息補水分", "避免二手菸"],
            "s3_red_flags": ["持續高燒不退", "呼吸急促困難"],
            "s3_myth_note": "感冒多為病毒引起，勿自行服藥",
            "s3_takeaway": "充足休息與就醫警訊不可輕忽",
            "s3_caption": "日常落實手部清潔與充足休息，有異常警訊請立即就醫。",
        },
    }, ensure_ascii=False)


def test_write_pilot_list(tmp_path):
    p = write_pilot_list(tmp_path / "61-PILOT-LIST.json")
    data = json.loads(p.read_text(encoding="utf-8"))
    assert data["count"] == 10
    assert len(data["topics"]) == 10
    assert data["topics"][0]["topic_key"] == PILOT_TOPICS[0]["topic_key"]


def test_ground_nhi_edu_candidate_with_provenance_and_safety(tmp_path):
    cand_dir = tmp_path / "_nhi_edu_candidates"
    allowlist_path = Path(__file__).resolve().parents[1] / "data" / "icd10" / "source_allowlist.json"

    def fake_post(endpoint, json=None, timeout=45.0):
        resp = MagicMock()
        resp.json.return_value = {
            "success": True,
            "data": {"markdown": "NHS common cold guidance: rest, stay hydrated, see a doctor if breathing difficulty occurs. " * 4},
        }
        return resp

    res = ground_nhi_edu_candidate(
        "nhi-w001-j06-9",
        "J06.9",
        "急性上呼吸道感染（感冒）",
        {"scenes": [{"params": {"organ_system": "respiratory", "anatomy_target": "咽喉"}}]},
        "https://www.nhs.uk/conditions/common-cold/",
        allowlist_path=allowlist_path,
        candidates_dir=cand_dir,
        robots_fn=lambda _u: True,
        http_post=fake_post,
        llm_call=lambda _p: _valid_edu_json_str("nhi-w001-j06-9", "急性上呼吸道感染（感冒）"),
    )
    assert res["ok"] is True
    assert res["safety"]["status"] == "PASS"
    saved = json.loads(Path(res["candidate_path"]).read_text(encoding="utf-8"))
    assert saved["applied"] is False
    assert saved["status"] == "candidate"
    assert saved["provenance"]["source_url"] == "https://www.nhs.uk/conditions/common-cold/"
    assert len(saved["provenance"]["markdown_sha256"]) == 64


def test_safety_gate_blocks_dosage_advice():
    unsafe = json.loads(_valid_edu_json_str("nhi-w001-j06-9", "感冒"))
    unsafe["prevention_myth"]["tips"] = ["建議服用止痛藥 500 mg 每日三次"]
    res = check_edu_safety_gate(unsafe)
    assert res["passed"] is False
    assert "dosage_or_forbidden_phrase" in res["violations"]


def test_evaluate_pilot_candidates_readonly_comparison(tmp_path):
    db_file = tmp_path / "clinic.db"
    conn = sqlite3.connect(str(db_file))
    conn.execute("CREATE TABLE visual_assets (topic_key TEXT PRIMARY KEY, edu_json TEXT)")
    old_edu = json.loads(_valid_edu_json_str("nhi-w001-j06-9", "感冒"))
    old_edu["red_flags_takeaway"]["red_flags"] = ["持續高燒"]
    conn.execute("INSERT INTO visual_assets VALUES ('nhi-w001-j06-9', ?)", (json.dumps(old_edu, ensure_ascii=False),))
    conn.commit()
    conn.close()

    cand_dir = tmp_path / "cands"
    cand_dir.mkdir()
    new_edu = json.loads(_valid_edu_json_str("nhi-w001-j06-9", "感冒"))
    (cand_dir / "nhi-w001-j06-9.json").write_text(json.dumps({
        "topic_key": "nhi-w001-j06-9",
        "icd10_code": "J06.9",
        "status": "candidate",
        "applied": False,
        "provenance": {
            "source_url": "https://www.nhs.uk/conditions/common-cold/",
            "fetched_at_utc": "2026-11-30T00:00:00+00:00",
            "markdown_sha256": "a" * 64,
            "license": "UK OGL",
        },
        "edu_json": new_edu,
    }, ensure_ascii=False), encoding="utf-8")

    rep = evaluate_pilot_candidates(
        clinic_db_path=db_file,
        candidates_dir=cand_dir,
        report_path=tmp_path / "61-QUALITY-REPORT.md",
    )
    assert rep["total"] == 1
    assert rep["grounded_count"] == 1
    assert rep["safety_pass_count"] == 1
    assert "擴充急診紅旗警訊 (1 -> 2 項)" in Path(rep["report_path"]).read_text(encoding="utf-8")
