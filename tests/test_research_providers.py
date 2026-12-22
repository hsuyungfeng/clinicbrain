"""Phase 77：研究來源提供者與白名單測試（注入假 HTTP，不連網）。"""

from __future__ import annotations

import json
from pathlib import Path
import tempfile
import unittest
import urllib.parse

from src.research.allowlist import ResearchAllowlist
from src.research.models import ResearchQuery
from src.research.providers import (
    FirecrawlSiteSearchProvider,
    MedlinePlusProvider,
    PubMedProvider,
    _default_http_get,
    build_pubmed_term,
    level_from_publication_types,
    parse_medlineplus_wsearch,
)
from src.scraper.policy import PolicyError

EFETCH_XML = """<?xml version="1.0"?>
<PubmedArticleSet>
 <PubmedArticle><MedlineCitation><PMID>11111111</PMID>
  <Article><Journal><Title>J Dermatol</Title><JournalIssue><PubDate><Year>2023</Year><Month>Mar</Month></PubDate></JournalIssue></Journal>
   <ArticleTitle>Management of epidermoid cysts: a guideline</ArticleTitle>
   <Abstract><AbstractText Label="BACKGROUND">Epidermoid cysts are common.</AbstractText><AbstractText Label="RECOMMENDATION">Excision of the entire cyst wall is recommended.</AbstractText></Abstract>
   <PublicationTypeList><PublicationType>Journal Article</PublicationType><PublicationType>Practice Guideline</PublicationType></PublicationTypeList>
  </Article></MedlineCitation></PubmedArticle>
 <PubmedArticle><MedlineCitation><PMID>22222222</PMID>
  <Article><Journal><JournalIssue><PubDate><MedlineDate>2022 Jan-Feb</MedlineDate></PubDate></JournalIssue></Journal>
   <ArticleTitle>Minimal excision versus wide excision: randomized trial</ArticleTitle>
   <Abstract><AbstractText>Recurrence was similar between groups.</AbstractText></Abstract>
   <PublicationTypeList><PublicationType>Randomized Controlled Trial</PublicationType></PublicationTypeList>
  </Article></MedlineCitation></PubmedArticle>
 <PubmedArticle><MedlineCitation><PMID>33333333</PMID>
  <Article><ArticleTitle>No abstract letter</ArticleTitle>
   <PublicationTypeList><PublicationType>Letter</PublicationType></PublicationTypeList>
  </Article></MedlineCitation></PubmedArticle>
</PubmedArticleSet>"""

WSEARCH_XML = """<?xml version="1.0"?>
<nlmSearchResult><list num="2">
 <document rank="0" url="https://medlineplus.gov/skinconditions.html">
  <content name="title">Skin &lt;span class="qt0"&gt;Conditions&lt;/span&gt;</content>
  <content name="FullSummary">&lt;p&gt;Your skin is your body's largest organ. Cysts are closed pockets of tissue.&lt;/p&gt;</content>
 </document>
 <document rank="1" url="https://www.example.com/cyst">
  <content name="title">Not allowed</content>
  <content name="FullSummary">should be dropped</content>
 </document>
</list></nlmSearchResult>"""


class TestAllowlist(unittest.TestCase):
    def test_research_allowlist_loads_and_checks_paths(self):
        al = ResearchAllowlist()
        self.assertTrue(al.is_allowed("https://pubmed.ncbi.nlm.nih.gov/123/"))
        self.assertTrue(al.is_allowed("https://medlineplus.gov/ency/article/000842.htm"))
        self.assertTrue(al.is_allowed("https://www.nhs.uk/conditions/sebaceous-cysts/"))
        self.assertFalse(al.is_allowed("https://www.nhs.uk/shop/"))
        self.assertFalse(al.is_allowed("http://medlineplus.gov/"))
        self.assertFalse(al.is_allowed("https://sp1.hso.mohw.gov.tw/"))
        self.assertFalse(al.is_allowed("https://medlineplus.gov.evil.com/"))
        self.assertEqual(al.evidence_tier_name("https://health99.hpa.gov.tw/x"), "official_education")

    def test_open_access_allowlist_is_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "a.json"
            p.write_text(json.dumps({"open_access": True, "allowed_domains": []}), encoding="utf-8")
            with self.assertRaises(PolicyError):
                ResearchAllowlist(p)


class TestPubMed(unittest.TestCase):
    def test_term_has_filters_and_rejects_numeric(self):
        t = build_pubmed_term("epidermoid cyst", recent_years=5, evidence_filter=True, now_year=2026)
        self.assertIn("(epidermoid cyst)", t)
        self.assertIn("systematic[sb]", t)
        self.assertIn('"2021"[dp]', t)
        self.assertEqual(build_pubmed_term("1001", recent_years=5, evidence_filter=True), "")
        self.assertEqual(build_pubmed_term("  ", recent_years=5, evidence_filter=True), "")
        t2 = build_pubmed_term("cyst AND (x OR y)", recent_years=0, evidence_filter=False)
        self.assertNotIn("[dp]", t2)
        self.assertNotIn("(x", t2)  # 使用者／LLM 的括號被移除，不能改寫查詢邏輯

    def test_publication_type_levels(self):
        self.assertEqual(level_from_publication_types(["Journal Article", "Practice Guideline"]), "guideline")
        self.assertEqual(level_from_publication_types(["Meta-Analysis"]), "systematic_review")
        self.assertEqual(level_from_publication_types(["Randomized Controlled Trial"]), "rct")
        self.assertEqual(level_from_publication_types(["Letter"]), "other")

    def test_provider_parses_and_maps(self):
        calls = []

        def fake_get(url, timeout):
            calls.append(url)
            host = urllib.parse.urlsplit(url).hostname
            self.assertEqual(host, "eutils.ncbi.nlm.nih.gov")
            if "esearch" in url:
                return json.dumps({"esearchresult": {"idlist": ["11111111", "22222222", "33333333"]}})
            return EFETCH_XML

        p = PubMedProvider(ResearchAllowlist(), http_get=fake_get, sleep=lambda s: None)
        docs = p.search(ResearchQuery("epidermoid cyst", "粉瘤", "目標"), 3)
        self.assertEqual(len(calls), 2)
        self.assertEqual([d.url for d in docs], ["https://pubmed.ncbi.nlm.nih.gov/11111111/", "https://pubmed.ncbi.nlm.nih.gov/22222222/"])
        self.assertEqual(docs[0].evidence_level, "guideline")
        self.assertEqual(docs[0].published_at, "2023-Mar")
        self.assertIn("RECOMMENDATION: Excision", docs[0].content)
        self.assertEqual(docs[1].evidence_level, "rct")
        self.assertEqual(docs[1].published_at, "2022")

    def test_numeric_query_makes_no_request(self):
        def boom(url, timeout):
            raise AssertionError("不應送出請求")

        p = PubMedProvider(ResearchAllowlist(), http_get=boom, sleep=lambda s: None)
        self.assertEqual(p.search(ResearchQuery("1001", "", ""), 3), [])

    def test_default_http_get_only_fixed_hosts(self):
        with self.assertRaises(ValueError):
            _default_http_get("https://example.com/x", 1.0)
        with self.assertRaises(ValueError):
            _default_http_get("http://eutils.ncbi.nlm.nih.gov/x", 1.0)


class TestMedlinePlus(unittest.TestCase):
    def test_parse_and_filter(self):
        recs = parse_medlineplus_wsearch(WSEARCH_XML)
        self.assertEqual(recs[0]["title"], "Skin Conditions")
        self.assertIn("Cysts are closed pockets", recs[0]["summary"])
        p = MedlinePlusProvider(ResearchAllowlist(), http_get=lambda u, t: WSEARCH_XML)
        docs = p.search(ResearchQuery("cyst", "", ""), 5)
        self.assertEqual([d.url for d in docs], ["https://medlineplus.gov/skinconditions.html"])
        self.assertEqual(docs[0].evidence_level, "official_education")

    def test_scrape_failure_falls_back_to_summary(self):
        def bad_scrape(url):
            raise RuntimeError("firecrawl down")

        p = MedlinePlusProvider(ResearchAllowlist(), http_get=lambda u, t: WSEARCH_XML, scrape_page=bad_scrape)
        docs = p.search(ResearchQuery("cyst", "", ""), 5)
        self.assertIn("Cysts are closed pockets", docs[0].content)


class TestFirecrawlSiteSearch(unittest.TestCase):
    def test_only_local_firecrawl(self):
        with self.assertRaises(ValueError):
            FirecrawlSiteSearchProvider(ResearchAllowlist(), base_url="https://api.firecrawl.dev")

    def test_filters_results(self):
        posted = []
        md_ok = "Sebaceous cysts are harmless and usually do not need treatment. " * 3

        def fake_post(url, payload, timeout):
            posted.append(payload["query"])
            return {
                "data": [
                    {"url": "https://www.nhs.uk/conditions/sebaceous-cysts/", "title": "Sebaceous cysts", "markdown": md_ok},
                    {"url": "https://www.nhs.uk/conditions/x/", "markdown": "Attention Required! | Cloudflare " * 5},
                    {"url": "https://clinic.example.com/cyst", "markdown": md_ok},
                ]
            }

        p = FirecrawlSiteSearchProvider(ResearchAllowlist(), hosts=("www.nhs.uk",), http_post=fake_post)
        docs = p.search(ResearchQuery("sebaceous cyst", "粉瘤", ""), 3)
        self.assertEqual(posted, ["site:www.nhs.uk sebaceous cyst"])
        self.assertEqual([d.url for d in docs], ["https://www.nhs.uk/conditions/sebaceous-cysts/"])


if __name__ == "__main__":
    unittest.main()
