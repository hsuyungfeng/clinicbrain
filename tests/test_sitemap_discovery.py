"""單元測試：src/scraper/sitemap_discovery.py"""

from __future__ import annotations

import httpx

from src.scraper.sitemap_discovery import discover_urls, parse_sitemap_xml


def test_parse_sitemap_xml_urlset() -> None:
    xml = """<?xml version="1.0" encoding="UTF-8"?>
    <urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
      <url><loc>https://clinic.example.com/a</loc></url>
      <url><loc>https://clinic.example.com/b</loc></url>
    </urlset>"""
    urls, subs = parse_sitemap_xml(xml)
    assert urls == ["https://clinic.example.com/a", "https://clinic.example.com/b"]
    assert subs == []


def test_parse_sitemap_xml_malformed_returns_empty() -> None:
    urls, subs = parse_sitemap_xml("<urlset><url><loc>broken")
    assert urls == []
    assert subs == []


def test_discover_urls_sitemapindex_and_cross_domain_filter() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if url.endswith("/robots.txt"):
            return httpx.Response(200, text="User-agent: *\nSitemap: https://clinic.example.com/idx.xml\n")
        if url.endswith("/idx.xml"):
            return httpx.Response(
                200,
                text="""<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
                  <sitemap><loc>https://clinic.example.com/sub.xml</loc></sitemap>
                  <sitemap><loc>https://evil.other.com/sub.xml</loc></sitemap>
                </sitemapindex>""",
            )
        if url.endswith("/sub.xml"):
            return httpx.Response(
                200,
                text="""<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
                  <url><loc>https://clinic.example.com/p1</loc></url>
                  <url><loc>https://other.example.com/p2</loc></url>
                </urlset>""",
            )
        return httpx.Response(404, text="not found")

    transport = httpx.MockTransport(handler)
    found = discover_urls("https://clinic.example.com", transport=transport)
    assert found == ["https://clinic.example.com/p1"]


def test_discover_urls_fallback_when_no_sitemap() -> None:
    transport = httpx.MockTransport(lambda req: httpx.Response(404, text=""))
    found = discover_urls("https://clinic.example.com", transport=transport)
    assert found == []
