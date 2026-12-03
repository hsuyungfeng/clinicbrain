"""正式 clinic.db 的前後比對守衛。

守衛目的：確保測試本身沒有改寫正式庫。不使用固定基準雜湊，因為 clinic.db 由排程持續寫入，
固定基準必然失效（見 .planning/phases/65-ai-disclosure-and-prior-failures/KNOWN-FAILURES.md）。

規則：
- 整個 pytest session 開始時記錄一次雜湊（conftest 的 autouse fixture 呼叫 take_session_snapshot）。
- 測試中呼叫 assert_prod_db_unchanged()：與 session 起點比對，不同即失敗。
- 夜間批次持有 clinic.db.nightly.lock 時略過比對並標示原因，避免排程寫入造成誤報。
- prod.sha256 僅作歷史紀錄，不再用於比對。
"""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
PROD_DB_PATH = PROJECT_ROOT / "clinic.db"
NIGHTLY_LOCK_PATH = PROJECT_ROOT / "clinic.db.nightly.lock"

_SNAPSHOT: dict[str, str | None] = {"sha256": None}


def _sha256_of(path: Path) -> str:
    hasher = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(65536):
            hasher.update(chunk)
    return hasher.hexdigest()


def take_session_snapshot() -> None:
    """於 session 開始時記錄正式庫雜湊；若正式庫不存在則記為 None（比對時會報告）。"""
    _SNAPSHOT["sha256"] = _sha256_of(PROD_DB_PATH) if PROD_DB_PATH.exists() else None


def assert_prod_db_unchanged() -> None:
    """測試期間正式 clinic.db 未被改動。夜間批次持鎖時略過並說明原因。"""
    if not PROD_DB_PATH.exists():
        pytest.fail(f"正式資料庫檔案不存在：{PROD_DB_PATH}")
    if NIGHTLY_LOCK_PATH.exists():
        pytest.skip("夜間批次持有 clinic.db.nightly.lock，略過前後比對（排程寫入屬預期）")
    if _SNAPSHOT["sha256"] is None:
        pytest.fail("session 起點未記錄正式庫雜湊（snapshot 缺失）")
    current = _sha256_of(PROD_DB_PATH)
    assert current == _SNAPSHOT["sha256"], (
        "正式 clinic.db 於本次測試執行期間被改動（測試不應寫入正式庫）。"
        f"起點：{_SNAPSHOT['sha256'][:16]}…，現有：{current[:16]}…"
    )
