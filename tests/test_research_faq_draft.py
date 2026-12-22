"""Phase 78 單元測試：src/research/faq_draft.py（假 LLM、無寫入）。"""

from __future__ import annotations

import json

from src.research.faq_draft import draft_faqs_from_evidence_pack, render_draft_markdown


def _sample_evidence_pack() -> dict:
    return {
        "topic_key": "icd-m179-knee-osteoarthritis",
        "topic": "膝關節退化性關節炎",
        "learnings": [
            {
                "summary": "適度低衝擊運動與減重有助於減輕膝關節負荷。",
                "source_url": "https://www.nhi.gov.tw/example-knee",
                "title": "健保署衛教資料",
                "published_date": "2025-05-01",
                "evidence_level": "guideline",
            }
        ],
    }


def test_draft_accepts_valid_faq_and_ignores_llm_url():
    pack = _sample_evidence_pack()

    def fake_llm(_prompt: str) -> str:
        return json.dumps(
            {
                "faqs": [
                    {
                        "question": "膝蓋退化可以做哪些運動？",
                        "answer": (
                            "建議選擇游泳、騎腳踏車等低衝擊運動，並配合適度減重減輕關節負擔。"
                            "若出現關節紅腫劇痛或無法負重，請盡速就醫。"
                        ),
                        "learning_indices": [1],
                        "source_url": "https://evil.example/fake",
                    }
                ]
            },
            ensure_ascii=False,
        )

    res = draft_faqs_from_evidence_pack(pack, llm_call=fake_llm)
    assert len(res["faqs"]) == 1
    assert len(res["discarded"]) == 0
    sources = res["faqs"][0]["metadata"]["sources"]
    assert len(sources) == 1
    assert sources[0]["url"] == "https://www.nhi.gov.tw/example-knee"
    assert res["faqs"][0]["category"] == "general"
    assert res["faqs"][0]["clinic_id"] is None

    md = render_draft_markdown(res)
    assert "https://www.nhi.gov.tw/example-knee" in md


def test_draft_discards_no_source_and_missing_warning():
    pack = _sample_evidence_pack()

    def fake_llm(_prompt: str) -> str:
        return json.dumps(
            {
                "faqs": [
                    {
                        "question": "沒有引用來源的問題？",
                        "answer": "這是一個測試答案。若出現紅腫熱痛，請盡速就醫。",
                        "learning_indices": [],
                    },
                    {
                        "question": "沒有就醫警訊的問題？",
                        "answer": "建議選擇游泳或散步等低衝擊運動。平時可以注意姿勢與保暖。",
                        "learning_indices": [1],
                    },
                ]
            },
            ensure_ascii=False,
        )

    res = draft_faqs_from_evidence_pack(pack, llm_call=fake_llm)
    assert len(res["faqs"]) == 0
    assert len(res["discarded"]) == 2
    reasons = [d["reason"] for d in res["discarded"]]
    assert any("learning" in r or "來源" in r for r in reasons)
    assert any("警訊" in r or "就醫" in r for r in reasons)
