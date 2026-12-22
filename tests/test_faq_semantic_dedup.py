from __future__ import annotations

import sqlite3
from pathlib import Path

from src.pageindex.faq_dedup import (
    group_semantic_duplicates,
    normalize_question,
    trigram_jaccard,
)
from src.pageindex.faq_writer import upsert_faqs


def _init_memory_db() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    schema_path = Path(__file__).resolve().parents[1] / "src" / "db" / "clinic_schema.sql"
    conn.executescript(schema_path.read_text(encoding="utf-8"))
    return conn


def test_normalize_and_trigram_jaccard_positive_and_negative() -> None:
    q1 = "人工植牙是什麼？"
    q2 = "人工植牙是什麼"
    assert normalize_question(q1) != ""
    assert trigram_jaccard(q1, q2) >= 0.8

    # D3 反例：「洗牙後」vs「洗牙原理」不應同群
    assert trigram_jaccard("洗牙後牙齒變敏感正常嗎？", "洗牙後出血腫脹多久會好？") < 0.8
    assert trigram_jaccard("洗牙後注意事項有哪些？", "洗牙原理是什麼？") < 0.8


def test_dental_synonyms_positive_and_rework_negatives() -> None:
    # 正例：牙醫同義詞（齒列矯正/牙齒矯正、齒色/牙色）應合併
    assert trigram_jaccard("牙齒矯正的原理是什麼？", "齒列矯正的原理是什麼？") >= 0.8
    assert trigram_jaccard("牙齒美白是如何改善牙色？", "牙齒美白是如何改善齒色？") >= 0.8

    # C 點反例：答案與審核意義不同，不得合併
    assert trigram_jaccard("牙齒矯正是如何移動牙齒的？", "牙齒矯正是如何讓牙齒排列整齊的？") < 0.8
    assert (
        trigram_jaccard(
            "全口重建適合什麼情況？治療原理為何？",
            "全口重建適合什麼情況？治療內容包含哪些？",
        )
        < 0.8
    )


def test_group_semantic_duplicates_keeps_longer_answer() -> None:
    items = [
        {"question": "人工植牙是什麼？", "answer": "短答案。", "topic_key": "implant"},
        {"question": "人工植牙是什麼", "answer": "這是一個比較完整且詳細的人工植牙衛教說明。", "topic_key": "implant"},
        {"question": "洗牙後牙齒變敏感正常嗎？", "answer": "屬正常現象。", "topic_key": "scaling"},
    ]
    kept, skipped = group_semantic_duplicates(items, threshold=0.8)
    assert len(kept) == 2
    assert skipped == 1
    assert any("比較完整且詳細" in item["answer"] for item in kept)


def test_upsert_faqs_default_returns_3_tuple_and_return_stats_returns_dedup_skipped() -> None:
    conn = _init_memory_db()
    res_default = upsert_faqs(
        conn,
        [
            {
                "question": "洗牙後牙齒變敏感正常嗎？",
                "answer": "洗牙後短期內牙齒對冷熱敏感屬常見現象，通常數天內會改善。",
                "category": "general",
                "clinic_id": None,
                "topic_key": "scaling",
            }
        ],
        source_type="manual",
    )
    assert isinstance(res_default, tuple)
    assert len(res_default) == 3
    assert res_default == (1, 0, 0)

    # 第二批：同 topic_key 的相似問題不跳過入庫，改記錄為分群連結
    res_stats = upsert_faqs(
        conn,
        [
            {
                "question": "洗牙後牙齒變敏感正常嗎",
                "answer": "短答案。",
                "category": "general",
                "clinic_id": None,
                "topic_key": "scaling",
            },
            {
                "question": "洗牙原理是什麼？",
                "answer": "洗牙是利用超音波震動清除牙結石與牙菌斑。",
                "category": "general",
                "clinic_id": None,
                "topic_key": "scaling",
            },
        ],
        source_type="web_upload",
        return_stats=True,
    )
    assert isinstance(res_stats, dict)
    assert res_stats["inserted"] == 2
    assert res_stats["dedup_skipped"] == 0
    clusters = conn.execute("SELECT faq_id_a, faq_id_b, method FROM faq_cluster_link").fetchall()
    assert clusters == [(clusters[0][0], clusters[0][1], "trigram")]
    assert clusters[0][0] < clusters[0][1]


def test_group_semantic_duplicates_does_not_merge_across_clinics() -> None:
    items = [
        {
            "question": "肉毒施打後多久有效？",
            "answer": "診所專屬回答。",
            "category": "special",
            "clinic_id": "3503190424",
            "topic_key": "botox",
        },
        {
            "question": "肉毒施打後多久有效？",
            "answer": "一般衛教回答。",
            "category": "general",
            "clinic_id": None,
            "topic_key": "botox",
        },
    ]
    kept, skipped = group_semantic_duplicates(items, threshold=0.8)
    assert len(kept) == 2
    assert skipped == 0
