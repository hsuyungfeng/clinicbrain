#!/usr/bin/env python3
"""
Taiwan Clinic Medical PageIndex RAG System - FAQ Cache 單一權威寫入模組 (faq_writer)
Phase 03 Document Ingestion Stage 1: TASK-00

架構原則（見 AGENTS.md 2.2 與 Phase 03 TASK-PLAN.md）：
- 本模組是 faq_cache 的唯一權威寫入函式，任何文件擷取管線、批次生成或後續維護
  皆必須呼叫 upsert_faqs()，嚴禁各自重複實作 INSERT/UPDATE 邏輯。
- 寫入規則：增量 UPSERT，以 (clinic_id, topic_key, question) 為唯一識別。
  - 新資料 INSERT（content_version=1）
  - 內容變更 UPDATE（遞增 content_version，更新 updated_at，清除 needs_regeneration）
  - 內容一致跳過（保留原始 created_at 與 content_version，不觸發無謂 FTS 重建）
- 嚴格合規：category='special' 項目必須具備非空 clinic_id，否則拋出 ValueError。
"""

import sqlite3
from typing import Any, Iterable, Optional

try:
    from .faq_dedup import group_semantic_duplicates, trigram_jaccard
    from .faq_review import REVIEW_GATED_SOURCES, has_review_status
except ImportError:
    from src.pageindex.faq_dedup import group_semantic_duplicates, trigram_jaccard
    from src.pageindex.faq_review import REVIEW_GATED_SOURCES, has_review_status

CONTENT_FIELDS = ("question", "answer", "category", "topic_key")
VALID_CATEGORIES = ("special", "general")
VALID_SOURCE_TYPES = ("manual", "llm_generated", "clinic_upload", "soap_distilled", "web_upload")


def has_metadata_column(conn: sqlite3.Connection) -> bool:
    """檢查 faq_cache 資料表是否已具備 metadata 欄位。"""
    cur = conn.cursor()
    cur.execute("PRAGMA table_info(faq_cache)")
    cols = {row[1] for row in cur.fetchall()}
    return "metadata" in cols


def _record_provenance(cursor: sqlite3.Cursor, faq_id: int, source_url: Optional[str]) -> None:
    """若提供 source_url，寫入或更新 faq_provenance 來源追溯紀錄。"""
    if not source_url:
        return
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS faq_provenance (
            faq_id INTEGER PRIMARY KEY,
            first_source_url TEXT NOT NULL,
            last_touch_url TEXT NOT NULL,
            touch_count INTEGER NOT NULL DEFAULT 1,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    cursor.execute(
        """
        INSERT INTO faq_provenance (faq_id, first_source_url, last_touch_url, touch_count)
        VALUES (?, ?, ?, 1)
        ON CONFLICT(faq_id) DO UPDATE SET
            last_touch_url = excluded.last_touch_url,
            touch_count = faq_provenance.touch_count + 1,
            updated_at = CURRENT_TIMESTAMP
        """,
        (faq_id, source_url, source_url),
    )


def _link_faq_cluster(
    cursor: sqlite3.Cursor,
    faq_id: int,
    question: str,
    clinic_id: Optional[str],
    category: str,
    topic_key: Optional[str],
    threshold: float,
    enable_llm_dedup: bool,
    llm_judge: Optional[Any],
) -> int:
    """將寫入之 FAQ 與同 (clinic_id, category, topic_key) 既有列比對分群，不跳過入庫。"""
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS faq_cluster_link (
            cluster_id TEXT NOT NULL,
            faq_id INTEGER NOT NULL,
            similarity REAL NOT NULL DEFAULT 1.0,
            judge_method TEXT NOT NULL DEFAULT 'trigram',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY (cluster_id, faq_id)
        )
        """
    )
    rows = cursor.execute(
        """
        SELECT id, question FROM faq_cache
        WHERE id != ? AND clinic_id IS ? AND category = ? AND topic_key IS ?
        ORDER BY id ASC
        """,
        (faq_id, clinic_id, category, topic_key),
    ).fetchall()
    linked = 0
    for existing_id, existing_q in rows:
        sim = trigram_jaccard(question, existing_q)
        method: Optional[str] = None
        if sim >= threshold:
            method = "trigram"
        elif enable_llm_dedup and llm_judge is not None and sim >= 0.45:
            if llm_judge(question, existing_q):
                method = "llm_intent"
        if method is not None:
            cluster_id = f"cluster-{min(faq_id, existing_id)}"
            cursor.execute(
                """
                INSERT OR IGNORE INTO faq_cluster_link (cluster_id, faq_id, similarity, judge_method)
                VALUES (?, ?, ?, ?)
                """,
                (cluster_id, existing_id, 1.0, method),
            )
            cursor.execute(
                """
                INSERT OR IGNORE INTO faq_cluster_link (cluster_id, faq_id, similarity, judge_method)
                VALUES (?, ?, ?, ?)
                """,
                (cluster_id, faq_id, sim, method),
            )
            linked += 1
            break
    return linked


def upsert_faqs(
    conn: sqlite3.Connection,
    faqs: Iterable[dict[str, Any]],
    source_type: str,
    commit: bool = True,
    *,
    dedup_threshold: float = 0.8,
    return_stats: bool = False,
    source_url: Optional[str] = None,
    enable_llm_dedup: bool = False,
    llm_judge: Optional[Any] = None,
) -> tuple[int, int, int] | dict[str, int]:
    """增量寫入或更新 faq_cache 資料表記錄。

    faqs: list of dict，每個 dict 欄位規範：
        - question: str（必填，非空白）
        - answer: str（必填，非空白）
        - category: 'special' | 'general'（必填）
        - clinic_id: Optional[str]（category='special' 時必填非空；general 時可為 None）
        - topic_key: Optional[str]（對應之療程/主題 slug，可為 None）
        - metadata: Optional[str]（JSON 字串，可選）
    source_type: 'manual' | 'llm_generated' | 'clinic_upload' | 'soap_distilled'

    審核狀態規範（Phase 09 & Phase 15）：
        - source_type in ('llm_generated', 'soap_distilled') 寫入時 review_status 預設為 'pending'
        - 'manual' 與 'clinic_upload' 寫入時 review_status 預設為 'approved'
        - 若資料庫尚未遷移審核欄位且欲寫入 'llm_generated' / 'soap_distilled'，直接拋出 RuntimeError（Fail-Closed 原則）

    回傳: (inserted, updated, unchanged)
    """
    if source_type not in VALID_SOURCE_TYPES:
        raise ValueError(
            f"無效的 source_type: '{source_type}'，合法值為 {VALID_SOURCE_TYPES}"
        )

    has_review = has_review_status(conn)
    if source_type in REVIEW_GATED_SOURCES and not has_review:
        raise RuntimeError(
            "資料庫尚未建立審核欄位，禁止寫入待審核內容！請先執行 scripts/migrate_faq_review_status.py 遷移腳本。"
        )

    # 不在寫入路徑自動 ALTER（避免未經確認變更正式庫）；遷移請用 scripts/migrate_faq_metadata.py
    has_meta = has_metadata_column(conn)
    if source_type == "soap_distilled" and not has_meta:
        raise RuntimeError(
            "資料庫尚未建立 metadata 欄位，禁止寫入 soap_distilled 內容！請先執行 scripts/migrate_faq_metadata.py 遷移腳本。"
        )

    target_review_status = "pending" if source_type in REVIEW_GATED_SOURCES else "approved"

    cursor = conn.cursor()
    inserted = 0
    updated = 0
    unchanged = 0
    dedup_skipped = 0

    validated_faqs: list[dict[str, Any]] = []
    for idx, faq in enumerate(faqs):
        question = (faq.get("question") or "").strip()
        answer = (faq.get("answer") or "").strip()
        category = (faq.get("category") or "").strip()
        clinic_id: Optional[str] = faq.get("clinic_id")
        topic_key: Optional[str] = faq.get("topic_key")

        if not question:
            raise ValueError(f"第 {idx} 筆 FAQ 缺少必填欄位 'question' 或內容為空")
        if not answer:
            raise ValueError(f"第 {idx} 筆 FAQ (question='{question}') 缺少必填欄位 'answer' 或內容為空")
        if category not in VALID_CATEGORIES:
            raise ValueError(
                f"第 {idx} 筆 FAQ (question='{question}') 之 category='{category}' 無效，必須為 {VALID_CATEGORIES} 之一"
            )

        if category == "special":
            if not clinic_id or not str(clinic_id).strip():
                raise ValueError(
                    f"category='special' 之 FAQ (question='{question}') 必須包含非空之 'clinic_id'"
                )
            clinic_id = str(clinic_id).strip()
        else:
            clinic_id = str(clinic_id).strip() if clinic_id else None

        topic_key = str(topic_key).strip() if topic_key else None
        validated_faqs.append(
            {
                **faq,
                "question": question,
                "answer": answer,
                "category": category,
                "clinic_id": clinic_id,
                "topic_key": topic_key,
            }
        )

    for faq in validated_faqs:
        question = faq["question"]
        answer = faq["answer"]
        category = faq["category"]
        clinic_id = faq["clinic_id"]
        topic_key = faq["topic_key"]
        metadata = faq.get("metadata")

        # 以 (clinic_id, topic_key, question) 進行比對
        cursor.execute(
            """
            SELECT id, question, answer, category, topic_key, content_version
            FROM faq_cache
            WHERE clinic_id IS ? AND topic_key IS ? AND question = ?
            """,
            (clinic_id, topic_key, question),
        )
        existing = cursor.fetchone()

        if existing is None:
            if has_review and has_meta:
                cursor.execute(
                    """
                    INSERT INTO faq_cache (
                        clinic_id, topic_key, question, answer, category,
                        source_type, content_version, needs_regeneration, review_status, metadata
                    ) VALUES (?, ?, ?, ?, ?, ?, 1, 0, ?, ?)
                    """,
                    (
                        clinic_id,
                        topic_key,
                        question,
                        answer,
                        category,
                        source_type,
                        target_review_status,
                        metadata,
                    ),
                )
            elif has_review:
                cursor.execute(
                    """
                    INSERT INTO faq_cache (
                        clinic_id, topic_key, question, answer, category,
                        source_type, content_version, needs_regeneration, review_status
                    ) VALUES (?, ?, ?, ?, ?, ?, 1, 0, ?)
                    """,
                    (
                        clinic_id,
                        topic_key,
                        question,
                        answer,
                        category,
                        source_type,
                        target_review_status,
                    ),
                )
            else:
                cursor.execute(
                    """
                    INSERT INTO faq_cache (
                        clinic_id, topic_key, question, answer, category,
                        source_type, content_version, needs_regeneration
                    ) VALUES (?, ?, ?, ?, ?, ?, 1, 0)
                    """,
                    (
                        clinic_id,
                        topic_key,
                        question,
                        answer,
                        category,
                        source_type,
                    ),
                )
            if cursor.lastrowid is not None:
                new_id = int(cursor.lastrowid)
                _record_provenance(cursor, new_id, source_url)
                dedup_skipped += _link_faq_cluster(
                    cursor,
                    new_id,
                    question,
                    clinic_id,
                    category,
                    topic_key,
                    dedup_threshold,
                    enable_llm_dedup,
                    llm_judge,
                )
            inserted += 1
        else:
            existing_id, existing_q, existing_a, existing_cat, existing_topic, existing_version = existing
            existing_content = (existing_q, existing_a, existing_cat, existing_topic)
            new_content = (question, answer, category, topic_key)

            if existing_content == new_content:
                # 內容未變：不遞增版號、不重設審核狀態（避免已核准草稿被重跑打回 pending）
                if metadata and has_meta:
                    cursor.execute(
                        "UPDATE faq_cache SET metadata = ? WHERE id = ? AND metadata IS NOT ?",
                        (metadata, existing_id, metadata),
                    )
                _record_provenance(cursor, int(existing_id), source_url)
                unchanged += 1
                continue

            if has_review and has_meta:
                cursor.execute(
                    """
                    UPDATE faq_cache
                    SET answer = ?,
                        category = ?,
                        source_type = ?,
                        content_version = ?,
                        needs_regeneration = 0,
                        review_status = ?,
                        reviewed_at = NULL,
                        metadata = ?,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE id = ?
                    """,
                    (
                        answer,
                        category,
                        source_type,
                        existing_version + 1,
                        target_review_status,
                        metadata,
                        existing_id,
                    ),
                )
            elif has_review:
                cursor.execute(
                    """
                    UPDATE faq_cache
                    SET answer = ?,
                        category = ?,
                        source_type = ?,
                        content_version = ?,
                        needs_regeneration = 0,
                        review_status = ?,
                        reviewed_at = NULL,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE id = ?
                    """,
                    (
                        answer,
                        category,
                        source_type,
                        existing_version + 1,
                        target_review_status,
                        existing_id,
                    ),
                )
            else:
                cursor.execute(
                    """
                    UPDATE faq_cache
                    SET answer = ?,
                        category = ?,
                        source_type = ?,
                        content_version = ?,
                        needs_regeneration = 0,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE id = ?
                    """,
                    (
                        answer,
                        category,
                        source_type,
                        existing_version + 1,
                        existing_id,
                    ),
                )
            _record_provenance(cursor, int(existing_id), source_url)
            updated += 1

    if commit:
        conn.commit()
    if return_stats:
        return {
            "inserted": inserted,
            "updated": updated,
            "unchanged": unchanged,
            "dedup_skipped": dedup_skipped,
        }
    return inserted, updated, unchanged
