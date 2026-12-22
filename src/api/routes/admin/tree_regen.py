"""推理樹重建候選審核 API（Phase 70 T10）。

認證由 admin 套件統一套用 verify_admin_key。核准與駁回的寫入邏輯只呼叫
src/batch/tree_regen_queue.py，與 CLI 共用同一套實作。
"""

from pathlib import Path
import sqlite3
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, Field

from src.api.dependencies import get_read_db, get_write_db
from src.batch.tree_regen_queue import (
    PROPOSAL_STATUSES,
    approve_tree_proposal,
    get_tree_proposal,
    list_tree_proposals,
    reject_tree_proposal,
)

PROJECT_ROOT = Path(__file__).resolve().parents[4]
SNAPSHOT_DIR = PROJECT_ROOT / "logs" / "tree_regen_snapshots"

router = APIRouter()


class TreeRegenRejectRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    reason: str = Field(..., min_length=4, max_length=500, description="駁回原因（至少 4 字元）")


@router.get("/review/trees/regen", summary="列出推理樹重建候選（預設待審）")
def list_tree_regen_proposals(
    status_filter: Optional[str] = Query("pending", alias="status", description="pending/approved/rejected/all"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    conn: sqlite3.Connection = Depends(get_read_db),
):
    if status_filter not in PROPOSAL_STATUSES + ("all",):
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="未知的 status")
    try:
        rows = list_tree_proposals(
            conn,
            status=None if status_filter == "all" else status_filter,
            limit=limit,
            offset=offset,
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
    return {"items": rows, "limit": limit, "offset": offset}


@router.get("/review/trees/regen/{proposal_id}", summary="檢視單筆推理樹候選與逐欄差異")
def get_tree_regen_proposal(
    proposal_id: int,
    conn: sqlite3.Connection = Depends(get_read_db),
):
    try:
        return get_tree_proposal(conn, proposal_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc


@router.post("/review/trees/regen/{proposal_id}/approve", summary="醫師核准推理樹候選（覆寫 live 並遞增版本）")
def approve_tree_regen_proposal(
    proposal_id: int,
    conn: sqlite3.Connection = Depends(get_write_db),
):
    try:
        res = approve_tree_proposal(conn, proposal_id, snapshot_dir=SNAPSHOT_DIR)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc

    if res.status == "approved":
        return {"status": "ok", "id": proposal_id, "message": f"候選 {proposal_id} 已核准並生效"}
    if res.status in ("stale", "not_pending"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"候選 {proposal_id} 無法核准：{res.status}（{res.reason or ''}）",
        )
    raise HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail=f"候選 {proposal_id} 核准失敗：{res.reason}",
    )


@router.post("/review/trees/regen/{proposal_id}/reject", summary="醫師駁回推理樹候選（live 內容不變）")
def reject_tree_regen_proposal(
    proposal_id: int,
    payload: TreeRegenRejectRequest,
    conn: sqlite3.Connection = Depends(get_write_db),
):
    try:
        result = reject_tree_proposal(conn, proposal_id, reason=payload.reason)
    except ValueError as exc:  # 原因已由 pydantic 驗證，此處僅可能是找不到候選
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc

    if result == "rejected":
        return {"status": "ok", "id": proposal_id, "message": f"候選 {proposal_id} 已駁回"}
    raise HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail=f"候選 {proposal_id} 無法駁回：{result}",
    )
