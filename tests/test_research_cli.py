"""Phase 77：run_topic_research 端到端測試（假 LLM／假來源；驗證唯讀、不寫資料庫、報告內容）。"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest

from scripts.run_topic_research import main
from src.research.existing_faq import find_approved_faqs, open_readonly
from tests.research_fakes import CONTENT_B, FakeLLM, FakeProvider, make_doc

ML = "https://medlineplus.gov/ency/article/000842.htm"
PM = "https://pubmed.ncbi.nlm.nih.gov/12345678/"


def _make_db(path: Path) -> None:
    conn = sqlite3.connect(path)
    conn.executescript(
        """
        CREATE TABLE faq_cache (id INTEGER PRIMARY KEY, clinic_id TEXT, topic_key TEXT, question TEXT, answer TEXT,
            category TEXT, source_type TEXT, review_status TEXT);
        CREATE VIRTUAL TABLE faq_cache_fts USING fts5(question, answer, content='faq_cache', content_rowid='id', tokenize='trigram');
        """
    )
    rows = [
        (44, None, "doc-Lipoma", "粉瘤什麼情況下需要考慮手術切除？", "發炎反覆或影響外觀時可考慮手術。", "general", "llm_generated", "approved"),
        (45, None, "doc-Lipoma", "粉瘤可以自己擠嗎？", "不建議自行擠壓。", "general", "llm_generated", "pending"),
        (46, None, "hifu", "海菲秀痛不痛？", "多數人可忍受。", "general", "llm_generated", "approved"),
    ]
    conn.executemany("INSERT INTO faq_cache VALUES (?,?,?,?,?,?,?,?)", rows)
    conn.execute("INSERT INTO faq_cache_fts(rowid, question, answer) SELECT id, question, answer FROM faq_cache")
    conn.commit()
    conn.close()


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class TestCli(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.db = self.dir / "clinic_copy.db"
        _make_db(self.db)
        self.out = self.dir / "out"

    def tearDown(self):
        self.tmp.cleanup()

    def _run(self, llm, providers, *extra):
        argv = ["--topic", "粉瘤", "--topic-en", "epidermoid cyst", "--db", str(self.db), "--out", str(self.out),
                "--breadth", "1", "--depth", "1", *extra]
        return main(argv, llm_call=llm, providers=providers)

    def test_end_to_end_writes_reports_not_db(self):
        before = _sha(self.db)
        llm = FakeLLM(compare={
            "items": [{"learning_id": "L1", "status": "conflict", "faq_id": 44, "note_zh": "FAQ 歸在脂肪瘤主題，粉瘤是表皮囊腫"}],
            "suggested_questions": ["粉瘤和脂肪瘤有什麼不同？"],
        })
        rc = self._run(llm, [FakeProvider(default_docs=[make_doc(ML)])])
        self.assertEqual(rc, 0)
        self.assertEqual(_sha(self.db), before, "資料庫不得有任何寫入")
        mds = list(self.out.glob("*.md"))
        jsons = list(self.out.glob("*.json"))
        self.assertEqual(len(mds), 1)
        self.assertEqual(len(jsons), 1)
        md = mds[0].read_text(encoding="utf-8")
        pack = json.loads(jsons[0].read_text(encoding="utf-8"))
        self.assertIn("未經醫師審核", md)
        self.assertIn("可能與現有 FAQ 衝突", md)
        self.assertIn("FAQ #44", md)
        self.assertIn("判讀：☐ 正確有用", md)
        self.assertIn(ML, md)
        self.assertEqual(pack["db_writes"], 0)
        self.assertEqual(pack["learnings"][0]["faq_status"], "conflict")
        self.assertEqual(pack["learnings"][0]["faq_id"], 44)
        # 只拿已核准 FAQ 比對（#45 是待審）
        self.assertEqual([f["id"] for f in pack["existing_faqs"]], [44])
        self.assertEqual(pack["suggested_questions"], ["粉瘤和脂肪瘤有什麼不同？"])
        self.assertEqual(llm.kinds.count("compare"), 1)

    def test_compare_rejects_unknown_faq_id(self):
        llm = FakeLLM(compare={"items": [{"learning_id": "L1", "status": "consistent", "faq_id": 999, "note_zh": ""}]})
        self.assertEqual(self._run(llm, [FakeProvider(default_docs=[make_doc(ML)])]), 0)
        pack = json.loads(next(self.out.glob("*.json")).read_text(encoding="utf-8"))
        self.assertIsNone(pack["learnings"][0]["faq_id"])

    def test_compare_call_is_reserved_within_budget(self):
        llm = FakeLLM()
        rc = self._run(llm, [FakeProvider(default_docs=[make_doc(ML)])], "--max-llm-calls", "3")
        self.assertEqual(rc, 0)
        self.assertEqual(llm.kinds, ["plan", "extract", "compare"])

    def test_without_db_no_compare(self):
        llm = FakeLLM()
        rc = main(["--topic", "粉瘤", "--out", str(self.out), "--breadth", "1", "--depth", "1"], llm_call=llm,
                  providers=[FakeProvider(default_docs=[make_doc(ML)])])
        self.assertEqual(rc, 0)
        self.assertNotIn("compare", llm.kinds)

    def test_topics_file_and_bad_args(self):
        tf = self.dir / "topics.json"
        tf.write_text(json.dumps([{"topic": "粉瘤", "topic_en": "epidermoid cyst"}, {"topic": "海菲秀"}], ensure_ascii=False), encoding="utf-8")
        rc = main(["--topics-file", str(tf), "--out", str(self.out), "--breadth", "1", "--depth", "1"], llm_call=FakeLLM(),
                  providers=[FakeProvider(default_docs=[make_doc(ML), make_doc(PM, CONTENT_B, level="guideline")])])
        self.assertEqual(rc, 0)
        self.assertEqual(len(list(self.out.glob("*.md"))), 2)
        self.assertEqual(main(["--topic", "x", "--providers", "google"], llm_call=FakeLLM()), 2)
        self.assertEqual(main(["--topic", "x", "--db", str(self.dir / "nope.db")], llm_call=FakeLLM(), providers=[]), 2)

    def test_prices_are_masked_in_reports(self):
        items = [{"source_id": "S1", "claim_zh": "多數粉瘤不需要治療，手術費用約 3000 元。", "quote": "Most epidermoid cysts do not need treatment", "category": "治療選項"}]
        self.assertEqual(self._run(FakeLLM(extract_items=items), [FakeProvider(default_docs=[make_doc(ML)])]), 0)
        md = next(self.out.glob("*.md")).read_text(encoding="utf-8")
        self.assertNotIn("3000 元", md)


class TestNoWritePath(unittest.TestCase):
    """第一階段紅線：研究模組不得出現任何資料庫寫入路徑（比照 ocr_draft 的 AST／文字把關）。"""

    def test_no_db_write_code(self):
        root = Path(__file__).resolve().parents[1]
        files = sorted((root / "src" / "research").glob("*.py")) + [root / "scripts" / "run_topic_research.py"]
        banned = ("faq_writer", "db_writer", "faq_review", "custom_notes", "INSERT ", "UPDATE ", "DELETE ", "REPLACE ", ".commit(", "executescript")
        for f in files:
            text = f.read_text(encoding="utf-8")
            for b in banned:
                self.assertNotIn(b, text, f"{f.name} 含禁止的寫入字樣：{b}")


class TestReadOnly(unittest.TestCase):
    def test_readonly_connection_rejects_writes(self):
        with tempfile.TemporaryDirectory() as d:
            db = Path(d) / "c.db"
            _make_db(db)
            conn = open_readonly(db)
            try:
                with self.assertRaises(sqlite3.OperationalError):
                    conn.execute("DELETE FROM faq_cache")
                faqs = find_approved_faqs(conn, ["粉瘤", "海菲秀痛"])
                self.assertEqual(sorted(f["id"] for f in faqs), [44, 46])
            finally:
                conn.close()


if __name__ == "__main__":
    unittest.main()
