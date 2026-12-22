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


def test_run_prefill_stage_skips_insufficient_and_injects_clause() -> None:
    import sqlite3
    from datetime import datetime, timezone
    from types import SimpleNamespace
    from unittest.mock import patch
    from src.batch.patient_prefill import run_prefill_stage

    now = datetime(2026, 12, 4, tzinfo=timezone.utc)

    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE faq_cache (clinic_id TEXT, topic_key TEXT, question TEXT, review_status TEXT)")
    conn.execute("CREATE TABLE page_index_trees (doc_id TEXT, review_status TEXT, source_type TEXT)")

    def _make_plan(reference: str) -> SimpleNamespace:
        item = SimpleNamespace(intent="indication", question="請問玻尿酸適應症？")
        topic = SimpleNamespace(
            clinic_id=None,
            topic_key="hyaluronic",
            category="general",
            reference=reference,
            ref_signature="sig1",
        )
        tp_plan = SimpleNamespace(topic=topic, items=[item])
        return SimpleNamespace(topics=[tp_plan], skipped_fresh=0, total_topics=1, backlog=0, protected_skipped=0)

    # (a) 來源不足時 LLM 呼叫次數 = 0，且計入 precheck_insufficient
    calls_short: list[str] = []
    with (
        patch("src.batch.patient_prefill.enumerate_prefill_topics", return_value=[]),
        patch("src.batch.patient_prefill.plan_prefill", return_value=_make_plan("太短了。")),
    ):
        res_short = run_prefill_stage(
            conn,
            "data/batch/faq_seeds.json",
            lambda p: calls_short.append(p) or "{}",
            now=now,
        )
    assert len(calls_short) == 0
    assert res_short.rejected_reasons.get("precheck_insufficient") == 1

    # (b) 來源充足時實際送出的 prompt 包含禁令條款
    calls_long: list[str] = []
    long_ref = (
        "玻尿酸是一種常見的醫美填充物，主要用於改善臉部凹陷與細紋。"
        "施打前醫師會先進行臉部評估，確認皮膚狀況與過敏史是否適合。"
        "術後一週內應避免高溫環境如三溫暖或烤箱，並依醫師指示進行保濕照護。"
        "若有任何紅腫不適，請立即回診由專業醫療團隊協助處理，切勿自行塗抹藥物。"
    )
    with (
        patch("src.batch.patient_prefill.enumerate_prefill_topics", return_value=[]),
        patch("src.batch.patient_prefill.plan_prefill", return_value=_make_plan(long_ref)),
    ):
        run_prefill_stage(
            conn,
            "data/batch/faq_seeds.json",
            lambda p: calls_long.append(p) or '{"answer": "ok"}',
            now=now,
        )
    assert len(calls_long) == 1
    assert DOSAGE_BAN_PROMPT_CLAUSE in calls_long[0]
