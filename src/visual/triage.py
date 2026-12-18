"""Phase 76B: pending 視覺卡與 FAQ 雙軌綠／黃自動分流邏輯（純檢核，絕不自動 approve）。"""

from __future__ import annotations

import json
from typing import Any

from src.ingestion.generate_faq import validate_single_faq
from src.pageindex.answer_generator import is_answer_thin
from src.visual.harness_optimizer import ALIGNMENT_THRESHOLD, score_visual_ir_alignment
from src.visual.ir import validate_ir, validate_visual_text


def _extract_visual_texts(ir_dict: dict[str, Any]) -> list[str]:
    texts: list[str] = []
    if isinstance(ir_dict.get("title"), str):
        texts.append(ir_dict["title"])
    for scene in ir_dict.get("scenes") or []:
        if not isinstance(scene, dict):
            continue
        for key in ("title", "subtitle", "caption", "label"):
            val = scene.get(key)
            if isinstance(val, str) and val.strip():
                texts.append(val)
        for item in scene.get("items") or scene.get("bullets") or []:
            if isinstance(item, str) and item.strip():
                texts.append(item)
            elif isinstance(item, dict):
                for k in ("label", "title", "text", "value"):
                    v = item.get(k)
                    if isinstance(v, str) and v.strip():
                        texts.append(v)
    return texts


def classify_visual_triage(
    ir_json: str | dict[str, Any] | None,
    topic_name: str = "",
    *,
    tree: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """對單張視覺解說卡進行綠／黃分流。

    綠燈條件：compliance_ok is True 且 alignment_score_raw >= ALIGNMENT_THRESHOLD (0.85)。
    """
    reasons: list[str] = []
    if isinstance(ir_json, str):
        try:
            ir_dict = json.loads(ir_json) if ir_json.strip() else {}
        except Exception as e:
            return {
                "triage_tier": "yellow",
                "triage_reasons": [f"IR JSON 解析失敗: {e}"],
                "compliance_ok": False,
                "alignment_score_raw": 0.0,
                "alignment_score": 0,
            }
    elif isinstance(ir_json, dict):
        ir_dict = ir_json
    else:
        ir_dict = {}

    if not ir_dict:
        ir_ok = False
        reasons.append("IR 內容為空")
    else:
        ir_res = validate_ir(ir_dict)
        if isinstance(ir_res, tuple) and len(ir_res) >= 1 and isinstance(ir_res[0], bool):
            ir_ok = ir_res[0]
            if not ir_ok:
                err_msg = ir_res[1] if len(ir_res) > 1 else "格式不符"
                reasons.append(f"IR 結構錯誤: {err_msg}")
        elif isinstance(ir_res, list):
            ir_ok = len(ir_res) == 0
            if not ir_ok:
                reasons.extend([f"IR 結構錯誤: {err}" for err in ir_res[:3]])
        else:
            ir_ok = bool(ir_res)
            if not ir_ok:
                reasons.append("IR 結構錯誤")

    resolved_title = topic_name or str(ir_dict.get("title") or "")
    tree_ctx = dict(tree) if isinstance(tree, dict) else {"title": resolved_title, "procedure_name": resolved_title}
    align = score_visual_ir_alignment(tree_ctx, ir_dict)
    raw_score = float(align.get("score", 0.0))
    neg_hits = int(align.get("neg_hits", 0))
    if neg_hits > 0:
        reasons.append(f"對齊檢核命中負向詞 ({neg_hits} 處)")

    text_ok = True
    for txt in _extract_visual_texts(ir_dict):
        res = validate_visual_text(txt)
        is_ok = bool(res[0]) if isinstance(res, tuple) else bool(getattr(res, "ok", res))
        if not is_ok:
            text_ok = False
            reasons.append("視覺文案未通過合規檢核")
            break

    compliance_ok = ir_ok and (neg_hits == 0) and text_ok
    if raw_score < ALIGNMENT_THRESHOLD:
        penalties = [str(p) for p in (align.get("penalties") or [])[:2]]
        suffix = f"（{'；'.join(penalties)}）" if penalties else ""
        reasons.append(f"對齊分數 {raw_score:.2f} 低於門檻 {ALIGNMENT_THRESHOLD:.2f}{suffix}")

    tier = "green" if (compliance_ok and raw_score >= ALIGNMENT_THRESHOLD) else "yellow"
    return {
        "triage_tier": tier,
        "triage_reasons": reasons,
        "compliance_ok": compliance_ok,
        "alignment_score_raw": round(raw_score, 4),
        "alignment_score": int(round(raw_score * 100)),
    }


def classify_faq_triage(question: str, answer: str) -> dict[str, Any]:
    """對單筆 FAQ 進行綠／黃分流（固定帶入 check_dosage=True, require_doctor_warning=True）。"""
    reasons: list[str] = []
    ok, err_reason = validate_single_faq(
        {"question": question or "", "answer": answer or ""},
        check_dosage=True,
        require_doctor_warning=True,
    )
    if not ok:
        reasons.append(err_reason or "未通過醫療合規檢核")
    if is_answer_thin(question or "", answer or ""):
        reasons.append("回答過短或屬佔位內容")

    tier = "green" if not reasons else "yellow"
    return {
        "triage_tier": tier,
        "triage_reasons": reasons,
    }
