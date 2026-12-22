"""推理樹重建候選佇列（Phase 70）。

設計：
1. 夜間（propose）只產生候選稿，寫入 tree_regen_proposals（status=pending），不改 page_index_trees 的文字欄位。
2. 醫師核准（approve）才覆寫 live 內容、遞增 content_version、保留 *_physician_notes，並標記 approved 可見。
3. 駁回（reject）live 內容不變。
4. 候選產生時的 base_content_version 與目前不符（stale）時，核准一律拒絕。
5. 核准與駁回的寫入邏輯只在本模組實作一次，CLI 與網頁 API 共用。

注意：本模組不會自行建立資料表。表不存在時 propose 會拋出 RuntimeError，
由遷移腳本 scripts/migrate_tree_regen_proposals.py（經使用者確認後）建立。
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import json
from pathlib import Path
import sqlite3
from typing import Any, Callable, Optional

from src.batch.tree_rebuild import (
    PHYSICIAN_NOTE_FIELDS,
    TREE_TEXT_FIELDS,
    classify_tree_error,
)
from src.pageindex.db_writer import CONTENT_FIELDS, set_needs_regeneration, upsert_trees
from src.pageindex.faq_review import get_review_physician
from src.pageindex.llm_client import LocalLLMUnavailableError
from src.pageindex.prompt_template import TreeValidationError, generate_tree, to_upsert_row

PROPOSAL_STATUSES = ("pending", "approved", "rejected")
MIN_REJECT_REASON_LEN = 4

_SCHEMA = """
CREATE TABLE IF NOT EXISTS tree_regen_proposals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    doc_id TEXT NOT NULL,
    clinic_id TEXT,
    base_content_version INTEGER NOT NULL,
    proposed_json TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending', 'approved', 'rejected')),
    reviewer TEXT,
    reason TEXT NOT NULL DEFAULT '',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    reviewed_at TIMESTAMP
);
CREATE UNIQUE INDEX IF NOT EXISTS ux_tree_regen_one_pending
    ON tree_regen_proposals(doc_id) WHERE status = 'pending';
"""


def ensure_tree_regen_schema(conn: sqlite3.Connection) -> None:
    """建立候選佇列資料表（冪等）。僅供遷移腳本與測試呼叫，夜間批次不得呼叫。"""
    conn.executescript(_SCHEMA)


def tree_regen_table_exists(conn: sqlite3.Connection) -> bool:
    row = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'tree_regen_proposals'"
    ).fetchone()
    return row is not None


def _require_table(conn: sqlite3.Connection) -> None:
    if not tree_regen_table_exists(conn):
        raise RuntimeError(
            "tree_regen_proposals 尚未建立，請先經使用者確認後執行 scripts/migrate_tree_regen_proposals.py"
        )


@dataclass
class ProposalResult:
    doc_id: str
    status: str  # proposed | already_pending | unchanged | rejected | error | skipped
    proposal_id: Optional[int] = None
    reason: Optional[str] = None


@dataclass
class ApproveResult:
    proposal_id: int
    status: str  # approved | stale | not_pending | error
    reason: Optional[str] = None


def _load_live(conn: sqlite3.Connection, doc_id: str) -> Optional[dict[str, Any]]:
    cols = ["clinic_id", "category", "content_version", "needs_regeneration"] + list(CONTENT_FIELDS)
    row = conn.execute(
        f"SELECT {', '.join(cols)} FROM page_index_trees WHERE doc_id = ?",
        (doc_id,),
    ).fetchone()
    return dict(zip(cols, row)) if row else None


def propose_tree_regen(
    conn: sqlite3.Connection,
    doc_id: str,
    procedure_name: str,
    llm_call: Callable[[str], str],
) -> ProposalResult:
    """夜間階段：為待重建的樹產生候選稿。不改 page_index_trees 的文字欄位。"""
    _require_table(conn)

    live = _load_live(conn, doc_id)
    if live is None:
        return ProposalResult(doc_id=doc_id, status="skipped", reason="not_found")

    pending = conn.execute(
        "SELECT id FROM tree_regen_proposals WHERE doc_id = ? AND status = 'pending'",
        (doc_id,),
    ).fetchone()
    if pending:
        set_needs_regeneration(conn, [doc_id], False)
        conn.commit()
        return ProposalResult(doc_id=doc_id, status="already_pending", proposal_id=pending[0])

    try:
        tree = generate_tree(procedure_name, llm_call)
    except TreeValidationError as e:
        # 驗證失敗維持 needs_regeneration=1，下次夜間再試（與既有行為一致）
        return ProposalResult(doc_id=doc_id, status="rejected", reason=classify_tree_error(str(e)))
    except LocalLLMUnavailableError:
        raise
    except Exception:
        return ProposalResult(doc_id=doc_id, status="error", reason="rebuild_error")

    upsert_row = to_upsert_row(
        doc_id=doc_id,
        clinic_id=live["clinic_id"],
        category=live["category"],
        tree=tree,
    )
    changed = [f for f in TREE_TEXT_FIELDS if live.get(f) != upsert_row.get(f)]
    if not changed:
        set_needs_regeneration(conn, [doc_id], False)
        conn.commit()
        return ProposalResult(doc_id=doc_id, status="unchanged")

    proposed = {f: upsert_row[f] for f in TREE_TEXT_FIELDS}
    cur = conn.execute(
        "INSERT INTO tree_regen_proposals (doc_id, clinic_id, base_content_version, proposed_json, status) "
        "VALUES (?, ?, ?, ?, 'pending')",
        (doc_id, live["clinic_id"], live["content_version"], json.dumps(proposed, ensure_ascii=False)),
    )
    set_needs_regeneration(conn, [doc_id], False)
    conn.commit()
    return ProposalResult(doc_id=doc_id, status="proposed", proposal_id=cur.lastrowid)


def _load_proposal(conn: sqlite3.Connection, proposal_id: int) -> dict[str, Any]:
    row = conn.execute(
        "SELECT id, doc_id, clinic_id, base_content_version, proposed_json, status "
        "FROM tree_regen_proposals WHERE id = ?",
        (proposal_id,),
    ).fetchone()
    if row is None:
        raise ValueError(f"找不到候選稿 id={proposal_id}")
    cols = ["id", "doc_id", "clinic_id", "base_content_version", "proposed_json", "status"]
    rec = dict(zip(cols, row))
    rec["proposed"] = json.loads(rec.pop("proposed_json"))
    return rec


def approve_tree_proposal(
    conn: sqlite3.Connection,
    proposal_id: int,
    snapshot_dir: Path,
) -> ApproveResult:
    """醫師核准：覆寫 live 文字欄位、保留手寫註記、遞增版本、標記 approved。"""
    if snapshot_dir is None:
        raise ValueError("snapshot_dir 為必填參數，不得為 None")
    reviewer = get_review_physician()  # 未設定 REVIEW_PHYSICIAN 時拋出 RuntimeError
    _require_table(conn)
    prop = _load_proposal(conn, proposal_id)
    if prop["status"] != "pending":
        return ApproveResult(proposal_id=proposal_id, status="not_pending", reason=prop["status"])

    live = _load_live(conn, prop["doc_id"])
    if live is None:
        return ApproveResult(proposal_id=proposal_id, status="error", reason="not_found")
    if live["content_version"] != prop["base_content_version"]:
        return ApproveResult(proposal_id=proposal_id, status="stale", reason="base_version_mismatch")

    notes_before = tuple(live[f] for f in PHYSICIAN_NOTE_FIELDS)

    try:
        snap_dir = Path(snapshot_dir)
        snap_dir.mkdir(parents=True, exist_ok=True)
        ts = datetime.now().strftime("%Y%m%d-%H%M%S")
        snap_file = snap_dir / f"{prop['doc_id']}-proposal{proposal_id}-{ts}.json"
        snap_file.write_text(
            json.dumps(
                {
                    "doc_id": prop["doc_id"],
                    "proposal_id": proposal_id,
                    "created_at": datetime.now().isoformat(),
                    "old": {f: live[f] for f in TREE_TEXT_FIELDS},
                    "new": prop["proposed"],
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
    except Exception:
        return ApproveResult(proposal_id=proposal_id, status="error", reason="snapshot_failed")

    row = {f: live[f] for f in CONTENT_FIELDS}  # 含 physician_notes 原值
    row.update(prop["proposed"])
    row["doc_id"] = prop["doc_id"]
    row["clinic_id"] = live["clinic_id"]
    row["review_status"] = "approved"

    try:
        upsert_trees(conn, [row], source_type="llm_generated", review_status="approved", commit=False)
        conn.execute(
            "UPDATE page_index_trees SET needs_regeneration = 0, reviewed_at = CURRENT_TIMESTAMP, "
            "reviewed_by = ? WHERE doc_id = ?",
            (reviewer, prop["doc_id"]),
        )
        after = conn.execute(
            f"SELECT {', '.join(PHYSICIAN_NOTE_FIELDS)} FROM page_index_trees WHERE doc_id = ?",
            (prop["doc_id"],),
        ).fetchone()
        if tuple(after) != notes_before:
            conn.rollback()
            return ApproveResult(proposal_id=proposal_id, status="error", reason="physician_notes_mismatch")
        conn.execute(
            "UPDATE tree_regen_proposals SET status = 'approved', reviewer = ?, "
            "reviewed_at = CURRENT_TIMESTAMP WHERE id = ?",
            (reviewer, proposal_id),
        )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    return ApproveResult(proposal_id=proposal_id, status="approved")


def reject_tree_proposal(conn: sqlite3.Connection, proposal_id: int, reason: str) -> str:
    """醫師駁回：live 內容不變，候選標為 rejected。"""
    reason = (reason or "").strip()
    if len(reason) < MIN_REJECT_REASON_LEN:
        raise ValueError(f"駁回原因至少 {MIN_REJECT_REASON_LEN} 個字元")
    reviewer = get_review_physician()
    _require_table(conn)
    prop = _load_proposal(conn, proposal_id)
    if prop["status"] != "pending":
        return "not_pending"
    conn.execute(
        "UPDATE tree_regen_proposals SET status = 'rejected', reason = ?, reviewer = ?, "
        "reviewed_at = CURRENT_TIMESTAMP WHERE id = ?",
        (reason, reviewer, proposal_id),
    )
    conn.commit()
    return "rejected"


def list_tree_proposals(conn: sqlite3.Connection, status: Optional[str] = "pending", limit: int = 50, offset: int = 0) -> list[dict[str, Any]]:
    """分批列出候選（不含全文差異，差異請用 get_tree_proposal）。"""
    _require_table(conn)
    if status is not None and status not in PROPOSAL_STATUSES:
        raise ValueError(f"未知狀態：{status}")
    if status is None:
        rows = conn.execute(
            "SELECT id, doc_id, clinic_id, base_content_version, status, reviewer, reason, created_at "
            "FROM tree_regen_proposals ORDER BY id LIMIT ? OFFSET ?",
            (limit, offset),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT id, doc_id, clinic_id, base_content_version, status, reviewer, reason, created_at "
            "FROM tree_regen_proposals WHERE status = ? ORDER BY id LIMIT ? OFFSET ?",
            (status, limit, offset),
        ).fetchall()
    cols = ["id", "doc_id", "clinic_id", "base_content_version", "status", "reviewer", "reason", "created_at"]
    return [dict(zip(cols, r)) for r in rows]


def get_tree_proposal(conn: sqlite3.Connection, proposal_id: int) -> dict[str, Any]:
    """單筆候選的逐欄差異（現行 vs 候選），並標示是否已 stale。"""
    _require_table(conn)
    prop = _load_proposal(conn, proposal_id)
    live = _load_live(conn, prop["doc_id"]) or {}
    diff = {
        f: {"current": live.get(f), "proposed": prop["proposed"].get(f)}
        for f in TREE_TEXT_FIELDS
    }
    return {
        "id": prop["id"],
        "doc_id": prop["doc_id"],
        "clinic_id": prop["clinic_id"],
        "status": prop["status"],
        "base_content_version": prop["base_content_version"],
        "current_content_version": live.get("content_version"),
        # 僅待審候選需要比對版本；已核准／駁回者不再有「過期」意義
        "stale": prop["status"] == "pending" and live.get("content_version") != prop["base_content_version"],
        "diff": diff,
    }
