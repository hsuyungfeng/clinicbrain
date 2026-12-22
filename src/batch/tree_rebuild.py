"""
Taiwan Clinic Medical PageIndex RAG System - PageIndex 臨床推理樹夜間批次重建引擎 (tree_rebuild)
Phase 09 Nightly Batch Maintenance: Task 2

注意（Phase 70）：本模組已不再直接寫入線上內容；重建改由 src/batch/tree_regen_queue.py 產生候選稿，醫師核准後才生效。
本檔僅保留候選查詢與錯誤代碼映射。

歷史設計原則（已由 Phase 70 取代）：
1. 僅重建人工標記（needs_regeneration=1）之臨床推理樹，不自行推論過期時間。
2. 絕對保護醫師權威指令：to_upsert_row 會預設將 physician_notes 清為 None，本引擎在寫入前
   強制以既有列原值覆寫，寫入後立即進行逐欄位後置校驗；若偵測到不一致自動執行快照還原。
3. 快照保護：重建寫庫前必須落盤 JSON 快照檔，支援人工稽核與版本回滾。
4. 樹重建結果不走 review_status 閘門（人工標記已為明確意圖，且觸碰面最小化），以 source_type='llm_generated' 誠實標記。
"""

import sqlite3
from typing import Any




PHYSICIAN_NOTE_FIELDS = (
    "pre_op_physician_notes",
    "procedure_physician_notes",
    "post_op_short_physician_notes",
    "maintenance_physician_notes",
)

TREE_TEXT_FIELDS = (
    "pre_op",
    "procedure",
    "post_op_short",
    "maintenance",
    "summary_text",
)

TREE_REASON_CODES = frozenset([
    "json_invalid",
    "missing_fields",
    "price_leak",
    "simplified",
    "forbidden",
    "political",
    "other",
    "not_found",
    "no_clinic_id",
    "snapshot_failed",
    "physician_notes_mismatch_restored",
    "physician_notes_restore_failed",
    "rebuild_error",
])


def classify_tree_error(message: str) -> str:
    """將 TreeValidationError 之錯誤訊息映射為固定代碼，防範原始字串洩漏至日誌。"""
    msg = message or ""
    if "不是合法 JSON" in msg or "json" in msg.lower():
        return "json_invalid"
    if "缺少必要欄位" in msg or "缺少" in msg:
        return "missing_fields"
    if "價格" in msg or "金額" in msg:
        return "price_leak"
    if "簡體" in msg:
        return "simplified"
    if "禁用詞彙" in msg or "保證" in msg:
        return "forbidden"
    if "政治立場" in msg:
        return "political"
    return "other"




def find_marked_trees(
    conn: sqlite3.Connection,
    limit: int = 10,
) -> list[dict[str, Any]]:
    """查詢當前被標記為待重建 (needs_regeneration=1) 的樹清單。"""
    cur = conn.cursor()
    cur.execute(
        """
        SELECT doc_id, clinic_id, category
        FROM page_index_trees
        WHERE needs_regeneration = 1
        ORDER BY updated_at ASC, id ASC
        LIMIT ?
        """,
        (limit,),
    )
    cols = ["doc_id", "clinic_id", "category"]
    return [dict(zip(cols, row)) for row in cur.fetchall()]
