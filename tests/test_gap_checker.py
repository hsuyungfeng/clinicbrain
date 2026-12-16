"""Phase 48-02 單元測試：每日趨勢與 Gap Checker 覆蓋率盤點及待審寫入。"""

import json
import sqlite3

import pytest

from src.batch.gap_checker import (
    TrendTopic,
    check_topic_coverage,
    derive_patient_questions,
    fetch_daily_health_trends,
    run_gap_check,
    validate_url_safety,
)
from src.scraper.policy import PolicyError


def _make_gap_db() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    conn.execute(
        """
        CREATE TABLE faq_cache (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            clinic_id TEXT,
            topic_key TEXT,
            question TEXT NOT NULL,
            answer TEXT NOT NULL,
            category TEXT NOT NULL,
            source_type TEXT DEFAULT 'manual',
            content_version INTEGER DEFAULT 1,
            needs_regeneration INTEGER DEFAULT 0,
            review_status TEXT DEFAULT 'approved',
            reviewed_at TEXT,
            metadata TEXT,
            created_at TEXT DEFAULT (datetime('now')),
            updated_at TEXT DEFAULT (datetime('now')),
            UNIQUE(clinic_id, topic_key, question)
        )
        """
    )
    conn.execute(
        """
        CREATE VIRTUAL TABLE faq_cache_fts USING fts5(
            question,
            answer,
            content='faq_cache',
            content_rowid='id',
            tokenize='trigram'
        )
        """
    )
    conn.execute(
        """
        CREATE TRIGGER faq_cache_ai AFTER INSERT ON faq_cache BEGIN
            INSERT INTO faq_cache_fts(rowid, question, answer)
            VALUES (new.id, new.question, new.answer);
        END;
        """
    )
    conn.execute(
        """
        CREATE TABLE page_index_trees (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            clinic_id TEXT,
            doc_id TEXT NOT NULL,
            title TEXT NOT NULL,
            source_type TEXT DEFAULT 'manual',
            review_status TEXT DEFAULT 'approved'
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE nhi_catalog_1_400 (
            index_no INTEGER PRIMARY KEY,
            id TEXT,
            system TEXT,
            category TEXT,
            name TEXT,
            icd10 TEXT,
            alias TEXT,
            keywords TEXT,
            clinical_feature TEXT,
            topic_key TEXT,
            visual_available INTEGER DEFAULT 0
        )
        """
    )
    conn.execute(
        """
        INSERT INTO nhi_catalog_1_400
        (index_no, id, system, category, name, icd10, alias, keywords, clinical_feature, topic_key, visual_available)
        VALUES (89, 'w001', 'western', '呼吸道', '感冒', 'J06.9', '[]', '[]', '上呼吸道感染', 'nhi-w001-j06-9', 1)
        """
    )
    conn.commit()
    return conn


def test_validate_url_safety_rejects_non_https_and_private_ip():
    with pytest.raises(PolicyError):
        validate_url_safety("http://example.com/feed.xml")
    with pytest.raises(PolicyError):
        validate_url_safety("https://127.0.0.1/feed.xml")


def test_fetch_daily_health_trends_sanitizes_simplified_and_prices(monkeypatch):
    monkeypatch.setenv("CLINICBRAIN_DEID_KEY", "test-deid-key-for-unit-test-only")
    rss_xml = """<?xml version="1.0" encoding="UTF-8"?>
    <rss><channel>
      <item><title>流行性感冒预防指南 挂号费500元</title></item>
    </channel></rss>"""

    topics = fetch_daily_health_trends(
        ["https://example.org/rss.xml"],
        fetcher=lambda _u: rss_xml,
        resolver=lambda _h: ["93.184.216.34"],
    )
    assert len(topics) == 1
    assert "預防" in topics[0].title
    assert "500元" not in topics[0].title


def test_check_topic_coverage_covered_partial_uncovered():
    conn = _make_gap_db()
    qs = derive_patient_questions("流感")
    assert len(qs) == 5

    # 1. uncovered
    t_uncovered = TrendTopic(title="流感", topic_key="nhi-w005-j11-1", questions=qs)
    rep_u = check_topic_coverage(conn, t_uncovered)
    assert rep_u.status == "uncovered"
    assert len(rep_u.missing_questions) == 5

    # 2. partial（寫入 2 題 general pending/approved，且測 <3 字標題 LIKE fallback）
    conn.execute(
        "INSERT INTO faq_cache (clinic_id, topic_key, question, answer, category, review_status) VALUES (NULL, 'nhi-w005-j11-1', ?, '說明', 'general', 'approved')",
        (qs[0],),
    )
    conn.execute(
        "INSERT INTO faq_cache (clinic_id, topic_key, question, answer, category, review_status) VALUES (NULL, 'nhi-w005-j11-1', ?, '說明', 'general', 'pending')",
        (qs[1],),
    )
    conn.commit()
    rep_p = check_topic_coverage(conn, t_uncovered)
    assert rep_p.status == "partial"
    assert len(rep_p.missing_questions) == 3

    # 3. covered（補齊剩餘 3 題）
    for q in qs[2:]:
        conn.execute(
            "INSERT INTO faq_cache (clinic_id, topic_key, question, answer, category, review_status) VALUES (NULL, 'nhi-w005-j11-1', ?, '說明', 'general', 'approved')",
            (q,),
        )
    conn.commit()
    rep_c = check_topic_coverage(conn, t_uncovered)
    assert rep_c.status == "covered"
    assert rep_c.missing_questions == []


def test_run_gap_check_dry_run_and_pending_queue_write():
    conn = _make_gap_db()
    agg = [{"icd10": "J06.9", "count": 25}]

    dry_rep = run_gap_check(conn, aggregated_icd10=agg, dry_run=True)
    assert dry_rep.total_topics == 1
    assert dry_rep.uncovered == 1
    assert dry_rep.inserted_pending == 0
    assert conn.execute("SELECT COUNT(*) FROM faq_cache").fetchone()[0] == 0

    real_rep = run_gap_check(conn, aggregated_icd10=agg, dry_run=False)
    assert real_rep.uncovered == 1
    assert real_rep.inserted_pending == 5

    rows = conn.execute(
        "SELECT clinic_id, topic_key, category, source_type, review_status, metadata FROM faq_cache"
    ).fetchall()
    assert len(rows) == 5
    for clinic_id, topic_key, category, source_type, review_status, metadata_str in rows:
        assert clinic_id is None
        assert topic_key == "nhi-w001-j06-9"
        assert category == "general"
        assert source_type == "llm_generated"
        assert review_status == "pending"
        meta = json.loads(metadata_str)
        assert meta["icd10"] == "J06.9"
        assert meta["clinic_rank"] == 1
        assert meta["gap_status"] == "uncovered"
        assert meta["needs_answer"] is True


def test_runner_stage_gap_check_integration(tmp_path):
    from src.batch.run_log import RunLogger
    from src.batch.runner import BatchConfig, BatchContext, _BATCH_STAGES, _stage_gap_check

    assert any(s.name == "gap_check" for s in _BATCH_STAGES)
    stage_names = [s.name for s in _BATCH_STAGES]
    assert stage_names.index("gap_check") < stage_names.index("autofill_answers")

    conn = _make_gap_db()
    icd_file = tmp_path / "icd.json"
    icd_file.write_text(json.dumps([{"icd10": "J06.9", "count": 12}]), encoding="utf-8")

    cfg = BatchConfig(
        seed_path=tmp_path / "seeds.json",
        snapshot_dir=tmp_path / "snaps",
        enable_gap_check=True,
        gap_icd_json_path=icd_file,
    )
    ctx = BatchContext(
        conn=conn,
        cfg=cfg,
        llm_call=lambda _p: "",
        health_check=lambda: None,
        logger=RunLogger(),
        clock=lambda: 0.0,
        start_time=0.0,
    )
    should_stop = _stage_gap_check(ctx)
    assert should_stop is False
    assert ctx.summary.gap_topics_checked == 1
    assert ctx.summary.gap_uncovered == 1
    assert ctx.summary.gap_inserted_pending == 5



# --- 2026-12-12 agy PLANCHECK D1／D3／D4 的修正 ---------------------------------


def _insert_general_faq(conn, topic_key, question, answer="說明", status="approved"):
    conn.execute(
        "INSERT INTO faq_cache (clinic_id, topic_key, question, answer, category, review_status) "
        "VALUES (NULL, ?, ?, ?, 'general', ?)",
        (topic_key, question, answer, status),
    )
    conn.commit()


def test_partial_topics_are_not_written_to_pending_by_default():
    """D1b：partial（已有內容）題目預設只出報表，不自動塞進待審隊列。"""
    conn = _make_gap_db()
    agg = [{"icd10": "J06.9", "count": 25}]
    qs = derive_patient_questions("急性上呼吸道感染")
    # 先寫入 1 題，使該題目成為 partial（topic_key 直接命中）
    _insert_general_faq(conn, "nhi-w001-j06-9", qs[0])

    rep = run_gap_check(conn, aggregated_icd10=agg, dry_run=False)
    assert rep.partial == 1
    assert rep.skipped_partial_topics == 1
    assert rep.inserted_pending == 0
    # 僅有先前手動寫入的那 1 列
    assert conn.execute("SELECT COUNT(*) FROM faq_cache").fetchone()[0] == 1

    # 明確要求時才寫入
    rep2 = run_gap_check(conn, aggregated_icd10=agg, dry_run=False, write_partial=True)
    assert rep2.skipped_partial_topics == 0
    assert rep2.inserted_pending > 0


def test_pending_total_cap_blocks_writes_and_reports_skipped():
    """D1a：寫入前先查既有 pending 總量，超出額度的列不寫入。"""
    conn = _make_gap_db()
    agg = [{"icd10": "J06.9", "count": 25}]
    # 既有 2 列 pending，額度設 4 → 本次只能寫 2 列（缺 5 題）
    for i in range(2):
        _insert_general_faq(conn, "other-topic", f"既有待審問題 {i}？", status="pending")

    rep = run_gap_check(conn, aggregated_icd10=agg, dry_run=False, max_pending_total=4)
    assert rep.pending_existing == 2
    assert rep.pending_budget == 2
    assert rep.inserted_pending == 2
    assert rep.skipped_by_cap == 3

    # 額度用罄時完全不寫入。注意：上一次已寫入 2 列，該題目已變成 partial，
    # 故需 write_partial=True 才會走到額度判斷（否則會先被 partial 閘門擋下）。
    rep2 = run_gap_check(
        conn, aggregated_icd10=agg, dry_run=False, max_pending_total=1, write_partial=True
    )
    assert rep2.pending_budget == 0
    assert rep2.inserted_pending == 0
    assert rep2.skipped_by_cap > 0


def test_wide_terms_are_dropped_and_answer_only_hits_excluded():
    """D3：寬詞依命中數捨棄；僅答案命中不計入既有問題。"""
    conn = _make_gap_db()
    # 「發燒」在 60 列出現 → 超過 _WIDE_TERM_MAX_HITS(50)，應被捨棄
    for i in range(60):
        _insert_general_faq(conn, f"unrelated-{i}", f"發燒問題 {i}？", answer="說明")

    topic = TrendTopic(title="流感", topic_key="nhi-w005-j11-1", keywords=["發燒"])
    rep = check_topic_coverage(conn, topic)
    assert "發燒" in rep.dropped_wide_terms
    # 寬詞被捨棄後不應把那 60 列當成既有問題
    assert rep.existing_questions == []
    assert rep.status == "uncovered"

    # 僅答案命中：問題不含該詞，答案含之
    conn2 = _make_gap_db()
    _insert_general_faq(conn2, "x-1", "這題問別的事？", answer="內文提到梅尼爾氏症的成因")
    t2 = TrendTopic(title="梅尼爾氏症", topic_key="nhi-w019-h81-0")
    rep2 = check_topic_coverage(conn2, t2)
    assert rep2.answer_only_matches == 1
    assert rep2.existing_questions == []
    assert rep2.status == "uncovered"


def test_coverage_match_is_order_stable():
    """D3：LIMIT 取樣加上 ORDER BY，重複執行結果一致。"""
    conn = _make_gap_db()
    for i in range(40):
        _insert_general_faq(conn, f"t-{i}", f"梅尼爾氏症問題 {i}？")
    topic = TrendTopic(title="梅尼爾氏症", topic_key="nhi-w019-h81-0")
    first = check_topic_coverage(conn, topic).existing_questions
    second = check_topic_coverage(conn, topic).existing_questions
    assert first == second
    assert first  # 非空，確認確實有比對到


def test_load_manifest_topics_populates_keywords(tmp_path):
    """D4：manifest → TrendTopic.keywords 的載入路徑。"""
    from src.batch.gap_checker import load_manifest_topics

    m1 = tmp_path / "m1.json"
    m1.write_text(
        json.dumps([
            {
                "topic_key": "nhi-w019-h81-0",
                "title": "梅尼爾氏症衛教圖解",
                "disease_name": "梅尼爾氏症",
                "icd10": "H81.0",
                "keywords": ["眩暈", "耳鳴"],
                "alias": ["內淋巴水腫"],
            },
            {"topic_key": "", "title": "缺 key 應略過"},
        ], ensure_ascii=False),
        encoding="utf-8",
    )
    m2 = tmp_path / "m2.json"
    m2.write_text(
        json.dumps([
            {"topic_key": "nhi-w019-h81-0", "title": "梅尼爾氏症衛教圖解", "keywords": ["聽力下降"]},
        ], ensure_ascii=False),
        encoding="utf-8",
    )

    topics = load_manifest_topics([m1, m2, tmp_path / "missing.json"])
    assert len(topics) == 1
    t = topics[0]
    assert t.topic_key == "nhi-w019-h81-0"
    assert t.icd10 == "H81.0"
    # 兩份 manifest 的關鍵詞取聯集，且去重
    assert "眩暈" in t.keywords and "內淋巴水腫" in t.keywords
    assert "聽力下降" in t.keywords
    assert len(t.keywords) == len(set(t.keywords))
    assert load_manifest_topics([m1], max_topics=0) == []


def test_topic_selection_is_deterministic_not_insertion_order():
    """D1c：題目截斷前先排序，不再依插入順序。"""
    conn = _make_gap_db()
    topics = [
        TrendTopic(title="乙題", topic_key="b", clinic_rank=2),
        TrendTopic(title="甲題", topic_key="a", clinic_rank=1),
        TrendTopic(title="丙題", topic_key="c", clinic_rank=None),
    ]
    rep = run_gap_check(conn, trend_topics=topics, dry_run=True, max_topics=2)
    picked = [i.topic_key for i in rep.items]
    assert picked == ["a", "b"]


def test_topic_own_subject_term_is_never_dropped_as_wide():
    """主題詞豁免：命中數再高也不得當寬詞捨棄（否則題目失去最關鍵的比對依據）。"""
    conn = _make_gap_db()
    # 「粉瘤」在 81 題出現，遠超 _WIDE_TERM_MAX_HITS(50)
    for i in range(81):
        _insert_general_faq(conn, f"doc-{i}", f"粉瘤該如何處理 {i}？")

    # 主題詞（出現在標題中）→ 必須保留
    own = TrendTopic(
        title="未感染粉瘤微創切除原理圖解",
        topic_key="tree-epidermal-cyst-excision",
        keywords=["粉瘤"],
        subject_terms=["未感染粉瘤微創切除"],
    )
    rep_own = check_topic_coverage(conn, own)
    assert "粉瘤" not in rep_own.dropped_wide_terms
    assert rep_own.existing_questions, "主題詞保留後應比對到既有問題"

    # 非主題詞（與本題目無關）→ 仍視為寬詞捨棄
    other = TrendTopic(title="流感", topic_key="nhi-w005-j11-1", keywords=["粉瘤"])
    rep_other = check_topic_coverage(conn, other)
    assert "粉瘤" in rep_other.dropped_wide_terms
    assert rep_other.existing_questions == []


def test_wide_term_guard_counts_question_hits_only():
    """寬詞門檻以 question 命中計算：只在答案出現的詞不應被誤殺。"""
    conn = _make_gap_db()
    # 60 列的答案含「化膿」，但沒有任何問題含該詞
    for i in range(60):
        _insert_general_faq(conn, f"doc-{i}", f"術後照護問題 {i}？", answer="傷口可能化膿")

    topic = TrendTopic(title="甲溝炎", topic_key="t-paronychia", keywords=["化膿"])
    rep = check_topic_coverage(conn, topic)
    # question 命中為 0，不構成寬詞，故不捨棄
    assert "化膿" not in rep.dropped_wide_terms
    # 但答案命中仍只計於 answer_only_matches，不算覆蓋
    assert rep.existing_questions == []
    assert rep.answer_only_matches == 60
    assert rep.status == "uncovered"


def test_has_visible_tree_matches_stripped_doc_id_and_tree_title():
    """`tree-` 前綴與反向標題比對：原本兩個管道對本庫都失效（389 題全為 False）。"""
    conn = _make_gap_db()
    conn.execute(
        "INSERT INTO page_index_trees (clinic_id, doc_id, title, source_type, review_status) "
        "VALUES (NULL, 'laser-skin-resurfacing', '皮秒雷射', 'clinic_upload', 'approved')"
    )
    conn.commit()

    # topic_key 帶 tree- 前綴，doc_id 沒有 → 去前綴後應命中
    t = TrendTopic(title="皮秒雷射原理圖解", topic_key="tree-laser-skin-resurfacing")
    rep = check_topic_coverage(conn, t)
    assert rep.has_tree is True

    # 僅靠標題：題目標題（去樣板字尾後）包含較短的樹標題 → 應命中
    t_title_only = TrendTopic(title="皮秒雷射原理圖解", topic_key="unrelated-key")
    assert check_topic_coverage(conn, t_title_only).has_tree is True

    # 無關題目不得命中
    t_other = TrendTopic(title="梅尼爾氏症衛教圖解", topic_key="nhi-w019-h81-0")
    assert check_topic_coverage(conn, t_other).has_tree is False


def test_has_visible_tree_respects_review_gate():
    """未核准的受控來源仍須隔離（fail-closed），不得因本次比對放寬而外洩。"""
    conn = _make_gap_db()
    conn.execute(
        "INSERT INTO page_index_trees (clinic_id, doc_id, title, source_type, review_status) "
        "VALUES (NULL, 'rejected-topic', '被退件主題', 'llm_generated', 'rejected')"
    )
    conn.commit()
    t = TrendTopic(title="被退件主題原理圖解", topic_key="tree-rejected-topic")
    assert check_topic_coverage(conn, t).has_tree is False


def test_merge_separate_trend_cap_keeps_room_for_trends(monkeypatch):
    """max_trend_items 指定時：趨勢依此上限擷取，總題數為 ICD 上限＋趨勢上限，趨勢不被 ICD 擠掉。"""
    import src.batch.gap_checker as gc

    seen = {}

    def fake_fetch(urls, *, fetcher=None, allowlist_path=None, max_items=10, **_):
        seen["max_items"] = max_items
        return [TrendTopic(title=f"趨勢題目{i}", topic_key=f"trend-{i}") for i in range(max_items)]

    monkeypatch.setattr(gc, "fetch_daily_health_trends", fake_fetch)
    conn = _make_gap_db()
    items = [{"icd10": c, "count": 100 - i, "label": f"疾病{i}"} for i, c in enumerate(["J06.9", "I10", "E11.9"])]

    topics = gc._merge_clinic_and_trend_topics(
        conn, clinic_id=None, aggregated_icd10=items, trend_topics=None,
        trend_urls=["https://example.org/rss"], fetcher=None, allowlist_path=None,
        max_topics=3, max_trend_items=2,
    )
    assert seen["max_items"] == 2
    assert len(topics) == 5
    assert sum(1 for t in topics if t.topic_key.startswith("trend-")) == 2


def test_merge_without_trend_cap_keeps_legacy_limit(monkeypatch):
    """未指定 max_trend_items 時維持原行為：趨勢擷取與總題數皆以 max_topics 為上限。"""
    import src.batch.gap_checker as gc

    seen = {}

    def fake_fetch(urls, *, fetcher=None, allowlist_path=None, max_items=10, **_):
        seen["max_items"] = max_items
        return [TrendTopic(title=f"趨勢題目{i}", topic_key=f"trend-{i}") for i in range(max_items)]

    monkeypatch.setattr(gc, "fetch_daily_health_trends", fake_fetch)
    topics = gc._merge_clinic_and_trend_topics(
        _make_gap_db(), clinic_id=None, aggregated_icd10=None, trend_topics=None,
        trend_urls=["https://example.org/rss"], fetcher=None, allowlist_path=None, max_topics=4,
    )
    assert seen["max_items"] == 4
    assert len(topics) == 4
