"""Phase 62 T3: 台灣《醫療法》§85/§86 醫美衛教合規安全閘（獨立模組）。

五類擋關與強制正向揭露：
1. 誇大療效／最高級／零風險詞彙（無痛、零恢復期、逆齡、回春、永不復發、唯一、最強…）
2. 價格／促銷／不當招徠誘導（特價、優惠、體驗價、買一送一、團購、折扣、免費體驗、分期…）
3. 絕對化保證結果與無副作用宣稱（保證變美、保證有效、絕對安全、無副作用、百分百滿意…）
4. 外泌體／PDRN 等逾越衛福部核准適應症宣稱（幹細胞治療、注射回春、再生修復療效…）
5. 強制正向揭露：必須同時包含「個人體質／效果因人而異」與「術後風險（紅腫／瘀青／併發症）及專科醫師評估」
"""

from __future__ import annotations

import json
import re
from typing import Any, Dict, List

EXAGGERATION_RE = re.compile(
    r"(無痛|零恢復期|立即見效|一次到位|逆齡|回春|奇蹟|完全無疤|永不復發|永久有效|頂級|唯一|第一品牌|最強|權威首選)"
)
PROMO_PRICE_RE = re.compile(
    r"(特價|優惠|體驗價|折扣|買一送一|團購|免費體驗|限時免費|分期零利率|原價|特惠|CP值|只要\s*\d+|NT\$|\$\d+)",
    flags=re.IGNORECASE,
)
GUARANTEE_RE = re.compile(
    r"(保證變美|保證有效|保證根治|一定會好|絕對安全|無副作用|零副作用|百分百滿意|百分之百|年輕十歲|建議服用|每日[一二三四\d]+次|毫克|\bmg\b)",
    flags=re.IGNORECASE,
)
OFFLABEL_REGEN_RE = re.compile(
    r"(幹細胞治療|幹細胞再生療效|注射回春|外泌體治療疾病|細胞回春|逆轉老化基因)"
)

INDIVIDUAL_VARIANCE_MARKERS = ("因人而異", "個人體質", "體質差異", "個別差異")
RISK_AND_DOCTOR_MARKERS = ("紅腫", "瘀青", "併發症", "風險", "副作用")
PHYSICIAN_EVAL_MARKERS = ("專科醫師", "醫師親自評估", "醫師評估", "就醫")


def build_medispa_compliance_instruction() -> str:
    """供 Track B 醫美衛教 grounded prompt 附加之台灣醫療廣告法合規要求（D2）。"""
    return (
        "【台灣醫療法 §85/§86 醫美衛教合規要求（必須嚴格遵守）】\n"
        "1. 嚴禁誇大療效、最高級或零風險用語（如：無痛、零恢復期、逆齡、回春、永不復發、完全無疤、唯一、最強）。\n"
        "2. 嚴禁任何價格、折扣或促銷誘導（如：特價、優惠、體驗價、團購、買一送一、分期）。\n"
        "3. 嚴禁保證結果或無副作用宣稱（如：保證變美、絕對安全、無副作用、百分百滿意），且禁止藥品劑量建議。\n"
        "4. 若涉及外泌體／PDRN／光電儀器，僅作客觀原理說明，嚴禁逾越衛福部核准適應症宣稱（如幹細胞治療、注射回春）。\n"
        "5. 必須在內容中明確寫出：「實際效果因個人體質而異，術後可能出現紅腫、瘀青等短期反應或併發症風險，須由專科醫師親自評估」。"
    )


def check_medispa_safety_gate(edu_dict: Dict[str, Any]) -> Dict[str, Any]:
    """對醫美／外科 EduContent 候選執行五類合規檢查。"""
    text = json.dumps(edu_dict, ensure_ascii=False)
    violations: List[str] = []

    m1 = EXAGGERATION_RE.search(text)
    if m1:
        violations.append(f"exaggeration_or_superlative:{m1.group(1)}")

    m2 = PROMO_PRICE_RE.search(text)
    if m2:
        violations.append(f"price_or_promo_inducement:{m2.group(1)}")

    m3 = GUARANTEE_RE.search(text)
    if m3:
        violations.append(f"guaranteed_outcome_or_dosage:{m3.group(1)}")

    m4 = OFFLABEL_REGEN_RE.search(text)
    if m4:
        violations.append(f"offlabel_regenerative_claim:{m4.group(1)}")

    has_variance = any(m in text for m in INDIVIDUAL_VARIANCE_MARKERS)
    has_risk = any(m in text for m in RISK_AND_DOCTOR_MARKERS)
    has_doctor = any(m in text for m in PHYSICIAN_EVAL_MARKERS)
    if not (has_variance and has_risk and has_doctor):
        missing = []
        if not has_variance:
            missing.append("individual_variance")
        if not has_risk:
            missing.append("postop_risk")
        if not has_doctor:
            missing.append("physician_eval")
        violations.append(f"missing_required_disclosure:{'+'.join(missing)}")

    return {
        "passed": len(violations) == 0,
        "status": "PASS" if not violations else "FAIL",
        "violations": violations,
        "gate_type": "medispa_safety_gate",
    }
