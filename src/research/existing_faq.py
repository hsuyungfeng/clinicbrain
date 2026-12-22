"""Phase 77：以唯讀連線查詢某主題現有的已核准 FAQ（供證據包比對）。

連線以 `mode=ro` URI 開啟並設 `PRAGMA query_only = ON`，任何寫入都會被 SQLite 拒絕。
3 字以上關鍵字用 FTS5 trigram，少於 3 字用 LIKE（AGENTS §2.3）。
"""

from __future__ import annotations

from pathlib import Path
import sqlite3
import urllib.parse


def open_readonly(db_path: str | Path) -> sqlite3.Connection:
    p = Path(db_path).resolve()
    if not p.is_file():
        raise FileNotFoundError(f"找不到資料庫：{p}")
    uri = f"file:{urllib.parse.quote(str(p))}?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    conn.execute("PRAGMA query_only = ON")
    conn.row_factory = sqlite3.Row
    return conn


def _fts_phrase(term: str) -> str:
    return '"' + term.replace('"', '""') + '"'


def find_approved_faqs(conn: sqlite3.Connection, terms: list[str], *, limit: int = 15) -> list[dict]:
    ids: dict[int, dict] = {}
    for term in [t.strip() for t in terms if t and t.strip()]:
        try:
            if len(term) >= 3:
                rows = conn.execute(
                    "SELECT f.id, f.topic_key, f.question, f.answer FROM faq_cache_fts "
                    "JOIN faq_cache f ON f.id = faq_cache_fts.rowid "
                    "WHERE faq_cache_fts MATCH ? AND f.review_status = 'approved' LIMIT ?",
                    (_fts_phrase(term), limit),
                ).fetchall()
            else:
                like = f"%{term}%"
                rows = conn.execute(
                    "SELECT id, topic_key, question, answer FROM faq_cache "
                    "WHERE review_status = 'approved' AND (question LIKE ? OR answer LIKE ?) LIMIT ?",
                    (like, like, limit),
                ).fetchall()
        except sqlite3.OperationalError:
            continue
        for r in rows:
            ids.setdefault(int(r["id"]), dict(r))
        if len(ids) >= limit:
            break
    return list(ids.values())[:limit]
