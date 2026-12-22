"""Phase 77：目標族群過濾測試（12/22 粉瘤跑偏教訓）。全部離線，注入假 HTTP 與假 LLM。"""

from __future__ import annotations

import json
import unittest
import urllib.parse

from src.research.allowlist import ResearchAllowlist
from src.research.context import ResearchContext
from src.research.extract import extract_learnings
from src.research.models import ResearchBudget, ResearchQuery
from src.research.planner import plan_queries
from src.research.population import PopulationFilter
from src.research.providers import PubMedProvider, build_pubmed_term
from tests.research_fakes import CONTENT_A, make_doc

SKIN_ARTICLE = """<PubmedArticle><MedlineCitation><PMID>11111111</PMID>
 <Article><Journal><Title>J Dermatol</Title><JournalIssue><PubDate><Year>2023</Year></PubDate></JournalIssue></Journal>
  <ArticleTitle>Management of cutaneous epidermoid cysts</ArticleTitle>
  <Abstract><AbstractText>Epidermoid cysts of the skin are common. Excision of the cyst wall is recommended.</AbstractText></Abstract>
  <PublicationTypeList><PublicationType>Practice Guideline</PublicationType></PublicationTypeList>
 </Article></MedlineCitation></PubmedArticle>"""

INTRADIPLOE_ARTICLE = """<PubmedArticle><MedlineCitation><PMID>22222222</PMID>
 <Article><Journal><Title>Neurosurg Rev</Title><JournalIssue><PubDate><Year>2025</Year></PubDate></JournalIssue></Journal>
  <ArticleTitle>Intradiploic epidermoid cysts: a systematic review</ArticleTitle>
  <Abstract><AbstractText>Subtotal resection carried a recurrence rate of 57% in intradiploic lesions.</AbstractText></Abstract>
  <PublicationTypeList><PublicationType>Systematic Review</PublicationType></PublicationTypeList>
 </Article></MedlineCitation></PubmedArticle>"""

NO_SKIN_WORD_ARTICLE = """<PubmedArticle><MedlineCitation><PMID>33333333</PMID>
 <Article><Journal><Title>Gynecol Obstet</Title><JournalIssue><PubDate><Year>2024</Year></PubDate></JournalIssue></Journal>
  <ArticleTitle>Epidermoid cyst of the vulva after surgery</ArticleTitle>
  <Abstract><AbstractText>Vulvar epidermoid cysts were managed with excision.</AbstractText></Abstract>
  <PublicationTypeList><PublicationType>Case Reports</PublicationType></PublicationTypeList>
 </Article></MedlineCitation></PubmedArticle>"""

EFETCH_XML = '<?xml version="1.0"?><PubmedArticleSet>' + SKIN_ARTICLE + INTRADIPLOE_ARTICLE + NO_SKIN_WORD_ARTICLE + "</PubmedArticleSet>"

SKIN_POP = PopulationFilter.from_dict(
    {
        "include": ["skin", "cutaneous", "subcutaneous", "sebaceous"],
        "exclude": ["intradiploic", "intracranial", "vulvar", "vulva", "板障", "陰蒂"],
    }
)


class TestPopulationFilter(unittest.TestCase):
    def test_empty_config_means_no_filter(self):
        self.assertIsNone(PopulationFilter.from_dict(None))
        self.assertIsNone(PopulationFilter.from_dict({}))
        self.assertIsNone(PopulationFilter.from_dict({"include": [], "exclude": ["  "]}))

    def test_source_must_contain_an_include_term(self):
        self.assertTrue(SKIN_POP.accepts_source("Cutaneous cysts: a guideline"))
        self.assertFalse(SKIN_POP.accepts_source("Epidermoid cysts of the brain"))

    def test_exclude_terms_reject_even_when_include_matches(self):
        self.assertFalse(SKIN_POP.accepts_source("Skin-like intradiploic epidermoid cyst"))
        self.assertFalse(SKIN_POP.accepts_source("板障型表皮囊腫的 skin 相關研究"))

    def test_english_terms_use_word_boundaries(self):
        pop = PopulationFilter(include=("skin",), exclude=("dermoid",))
        # "epidermoid" 不應被 "dermoid" 排除
        self.assertTrue(pop.accepts_source("skin epidermoid cyst excision"))
        self.assertFalse(pop.accepts_source("skin dermoid cyst excision"))

    def test_chinese_exclude_is_substring_match(self):
        self.assertTrue(SKIN_POP.rejects_text("板障型表皮囊腫的復發率較高"))
        self.assertFalse(SKIN_POP.rejects_text("粉瘤手術後需要注意傷口"))

    def test_pubmed_clause_is_restricted_to_title(self):
        clause = SKIN_POP.pubmed_clause()
        self.assertEqual(clause, "(skin[ti] OR cutaneous[ti] OR subcutaneous[ti] OR sebaceous[ti])")
        # 不放 NOT：PubMed 會靜默丟掉含 NOT 的族群條件，排除改在 Python 端做
        self.assertNotIn("NOT", clause)
        self.assertNotIn("intradiploic", clause)
        self.assertEqual(PopulationFilter().pubmed_clause(), "")

    def test_build_term_adds_population_clause(self):
        t = build_pubmed_term("epidermoid cyst", recent_years=0, evidence_filter=False, population_clause=SKIN_POP.pubmed_clause())
        self.assertIn("(epidermoid cyst)", t)
        self.assertIn("skin[ti]", t)
        self.assertNotIn("NOT", t)
        self.assertEqual(build_pubmed_term("epidermoid cyst", recent_years=0, evidence_filter=False), "(epidermoid cyst) AND english[la]")

    def test_chinese_terms_stay_out_of_the_pubmed_query(self):
        clause = SKIN_POP.pubmed_clause()
        self.assertNotIn("板障", clause)
        self.assertNotIn("陰蒂", clause)


class TestTitleInclude(unittest.TestCase):
    def test_include_must_be_in_title(self):
        pop = PopulationFilter(include=("gout",), exclude=())
        # 只在摘要提到痛風的研究不應通過
        self.assertFalse(pop.accepts_record("Hyperuricemia and heart failure trial", "Gout prevalence was 49%."))
        self.assertTrue(pop.accepts_record("Gout flares: a guideline", "Colchicine is used."))

    def test_exclude_checks_title_and_abstract(self):
        pop = PopulationFilter(include=("asthma",), exclude=("COPD",))
        self.assertTrue(pop.accepts_record("Asthma in children", "no mention"))
        self.assertFalse(pop.accepts_record("Asthma and COPD overlap", ""))
        self.assertFalse(pop.accepts_record("Asthma in adults", "patients with COPD were excluded"))


class TestPubMedPopulation(unittest.TestCase):
    def _provider(self, seen_terms: list[str]):
        def fake_get(url, timeout):
            if "esearch" in url:
                seen_terms.append(urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)["term"][0])
                return json.dumps({"esearchresult": {"idlist": ["11111111", "22222222", "33333333"]}})
            return EFETCH_XML

        return PubMedProvider(ResearchAllowlist(), http_get=fake_get, sleep=lambda s: None)

    def test_only_target_population_survives_and_drops_are_counted(self):
        terms: list[str] = []
        p = self._provider(terms)
        rq = ResearchQuery("epidermoid cyst", "粉瘤", "目標", population=SKIN_POP)
        docs = p.search(rq, 3)
        self.assertEqual([d.url for d in docs], ["https://pubmed.ncbi.nlm.nih.gov/11111111/"])
        self.assertEqual(p.last_dropped, 2)
        self.assertIn("skin[ti]", terms[0])
        self.assertNotIn("NOT", terms[0])

    def test_without_population_nothing_is_filtered(self):
        p = self._provider([])
        docs = p.search(ResearchQuery("epidermoid cyst", "粉瘤", "目標"), 3)
        self.assertEqual(len(docs), 3)
        self.assertEqual(p.last_dropped, 0)


def _ctx(llm_json: dict, population):
    def llm(prompt: str) -> str:
        return json.dumps(llm_json, ensure_ascii=False)

    return ResearchContext(
        llm_call=llm,
        providers=[],
        allowlist=ResearchAllowlist(),
        budget=ResearchBudget(reserve_llm_calls=0),
        logger=lambda m: None,
        population=population,
    )


class TestExtractPopulationGate(unittest.TestCase):
    QUOTE = "Complete surgical excision including the cyst wall"

    def test_claim_naming_another_site_is_dropped(self):
        items = {
            "learnings": [
                {"source_id": "S1", "claim_zh": "板障型表皮囊腫完整切除後復發率較低", "quote": self.QUOTE, "category": "療效"},
                {"source_id": "S1", "claim_zh": "粉瘤完整切除連同囊壁可降低復發機會", "quote": self.QUOTE, "category": "療效"},
            ],
            "follow_up_questions": [],
        }
        ctx = _ctx(items, SKIN_POP)
        got, _ = extract_learnings(ctx, topic="粉瘤", rq=ResearchQuery("q", "粉瘤", "g"), sources=[make_doc("https://pubmed.ncbi.nlm.nih.gov/1/", CONTENT_A)])
        self.assertEqual([l.claim_zh for l in got], ["粉瘤完整切除連同囊壁可降低復發機會"])
        self.assertEqual(ctx.dropped.get("非目標族群"), 1)

    def test_without_population_nothing_is_dropped(self):
        items = {
            "learnings": [{"source_id": "S1", "claim_zh": "板障型表皮囊腫完整切除後復發率較低", "quote": self.QUOTE, "category": "療效"}],
            "follow_up_questions": [],
        }
        ctx = _ctx(items, None)
        got, _ = extract_learnings(ctx, topic="粉瘤", rq=ResearchQuery("q", "粉瘤", "g"), sources=[make_doc("https://pubmed.ncbi.nlm.nih.gov/1/", CONTENT_A)])
        self.assertEqual(len(got), 1)


class TestPlannerAttachesPopulation(unittest.TestCase):
    def test_generated_queries_carry_the_population_filter(self):
        llm_json = {"queries": [{"query_en": "cutaneous cyst excision", "query_zh": "皮膚囊腫切除", "goal": "復發"}]}
        ctx = _ctx(llm_json, SKIN_POP)
        qs = plan_queries(ctx, topic="粉瘤", topic_en="cutaneous epidermoid cyst", research_question="q", known=[], breadth=2, depth_level=0)
        self.assertEqual(len(qs), 1)
        self.assertIs(qs[0].population, SKIN_POP)


class TestPubMedFallback(unittest.TestCase):
    def test_zero_hits_retry_once_with_topic_term(self):
        terms: list[str] = []

        def fake_get(url, timeout):
            if "esearch" in url:
                term = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)["term"][0]
                terms.append(term)
                # 長搜尋詞查無結果；只有主題詞能找到
                if "management treatment guidelines" in term:
                    return json.dumps({"esearchresult": {"idlist": []}})
                return json.dumps({"esearchresult": {"idlist": ["11111111"]}})
            return EFETCH_XML

        p = PubMedProvider(ResearchAllowlist(), http_get=fake_get, sleep=lambda s: None)
        rq = ResearchQuery("epidermoid cyst management treatment guidelines", "粉瘤", "g", population=SKIN_POP, fallback_en="cutaneous epidermoid cyst")
        docs = p.search(rq, 3)
        self.assertEqual(len(terms), 2)
        self.assertIn("management treatment guidelines", terms[0])
        self.assertIn("cutaneous epidermoid cyst", terms[1])
        self.assertTrue(p.last_fallback)
        self.assertEqual([d.url for d in docs], ["https://pubmed.ncbi.nlm.nih.gov/11111111/"])

    def test_no_retry_when_query_already_hit(self):
        terms: list[str] = []

        def fake_get(url, timeout):
            if "esearch" in url:
                terms.append(url)
                return json.dumps({"esearchresult": {"idlist": ["11111111"]}})
            return EFETCH_XML

        p = PubMedProvider(ResearchAllowlist(), http_get=fake_get, sleep=lambda s: None)
        p.search(ResearchQuery("epidermoid cyst", "粉瘤", "g", population=SKIN_POP, fallback_en="cutaneous epidermoid cyst"), 3)
        self.assertEqual(len(terms), 1)
        self.assertFalse(p.last_fallback)


class TestPackSerialization(unittest.TestCase):
    def test_pack_with_population_is_json_serializable(self):
        from src.research.evidence_pack import build_pack
        from src.research.recurse import ResearchResult

        rq = ResearchQuery("epidermoid cyst", "粉瘤", "目標", population=SKIN_POP)
        result = ResearchResult(topic="粉瘤", topic_en="cutaneous epidermoid cyst", breadth=2, depth=1, queries=[rq], learnings=[])
        pack = build_pack(_ctx({}, SKIN_POP), result, faqs=[], suggested_questions=[], params={"population": {"include": ["skin"]}}, model_id="m")
        dumped = json.dumps(pack, ensure_ascii=False)
        self.assertIn("epidermoid cyst", dumped)
        self.assertNotIn("PopulationFilter", dumped)


if __name__ == "__main__":
    unittest.main()
