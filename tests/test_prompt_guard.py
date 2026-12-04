"""單元測試：生成前前置檢查（prompt guard）。"""

from __future__ import annotations

from src.batch.patient_prefill import DOSAGE_BAN_PROMPT_CLAUSE, has_sufficient_source


def test_has_sufficient_source_thresholds() -> None:
    short_text = "這是一段很短的文字。只有兩句。"
    assert has_sufficient_source(short_text) is False

    long_text = (
        "玻尿酸是一種常見的醫美填充物，主要用於改善臉部凹陷與細紋。"
        "施打前醫師會先進行臉部評估，確認皮膚狀況與過敏史是否適合。"
        "術後一週內應避免高溫環境如三溫暖或烤箱，並依醫師指示進行保濕照護。"
        "若有任何紅腫不適，請立即回診由專業醫療團隊協助處理，切勿自行塗抹藥物。"
    )
    assert has_sufficient_source(long_text) is True


def test_dosage_ban_prompt_clause_present() -> None:
    assert "劑量" in DOSAGE_BAN_PROMPT_CLAUSE
    assert "頻次" in DOSAGE_BAN_PROMPT_CLAUSE
    assert "處方" in DOSAGE_BAN_PROMPT_CLAUSE
    assert "允許句型範例" in DOSAGE_BAN_PROMPT_CLAUSE
