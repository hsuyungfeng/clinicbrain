"""單元測試：src/scraper/source_signals.py"""

from __future__ import annotations

import json
import sqlite3

from src.scraper.source_signals import beta_score, epsilon_slice, label_from_faq_row


def test_label_from_faq_row_parses_and_handles_unknown() -> None:
    row_proc = {
        "metadata": json.dumps({"source_url": "https://clinic.tw/treatment/botox"}),
        "topic_key": "botox",
    }
    assert label_from_faq_row(row_proc) == ("clinic.tw", "procedure", "botox")

    row_dir = {
        "metadata": json.dumps({"url": "https://dir.tw/clinics/123"}),
        "topic_key": None,
    }
    assert label_from_faq_row(row_dir) == ("dir.tw", "directory", "general")

    row_unknown = {"metadata": None, "topic_key": "laser"}
    assert label_from_faq_row(row_unknown) == ("unknown", "unknown", "laser")


def test_beta_score_prior_fallback_and_ordering() -> None:
    proc_score = beta_score(18, 2)
    dir_score = beta_score(2, 18)
    assert proc_score > dir_score

    # 樣本數 < 5 回退至先驗
    assert beta_score(1, 0, prior=0.42) == 0.42
    # 樣本數 >= 5 使用自身平滑分數
    assert beta_score(4, 1, prior=0.42) == (4 + 1) / (5 + 2)


def test_epsilon_slice_returns_requested_size_without_duplicates() -> None:
    conn = sqlite3.connect(":memory:")
    conn.execute(
        """
        CREATE TABLE web_discovery_queue (
            url TEXT PRIMARY KEY,
            clinic_name TEXT NOT NULL DEFAULT '',
            source TEXT NOT NULL DEFAULT 'candidate',
            discovered_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            last_attempted_at TIMESTAMP,
            attempts INTEGER NOT NULL DEFAULT 0,
            priority REAL NOT NULL DEFAULT 0.0
        )
        """
    )
    for i in range(50):
        conn.execute(
            "INSERT INTO web_discovery_queue (url, clinic_name, priority) VALUES (?, ?, ?)",
            (f"https://c{i}.tw/p", f"Clinic {i}", float(i)),
        )
    conn.commit()

    picked = epsilon_slice(conn, 25, epsilon=0.2, seed_date="2026-12-04")
    assert len(picked) == 25
    assert len({u for _, u in picked}) == 25
