"""Sitemap 探索與 XML 解析模組（無外部服務依賴）。"""

from __future__ import annotations

import logging
import xml.etree.ElementTree as ET
from urllib.parse import urljoin, urlparse

import httpx

logger = logging.getLogger(__name__)

DEFAULT_MAX_URLS = 2000
DEFAULT_MAX_DEPTH = 2


def _local_name(tag: str) -> str:
    """去除 XML 命名空間前綴，取得標籤名稱。"""
    if "}" in tag:
        return tag.rsplit("}", 1)[-1].lower()
    return tag.lower()


def _same_host(url: str, base_host: str) -> bool:
    """檢查 URL 是否與基準網站同 host（忽略大小寫與預設埠）。"""
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        return False
    return (parsed.hostname or "").lower() == base_host.lower()


def parse_sitemap_xml(
    xml_text: str,
    *,
    max_urls: int = DEFAULT_MAX_URLS,
) -> tuple[list[str], list[str]]:
    """解析 sitemap XML，回傳 (頁面 URL 清單, 子 sitemap URL 清單)。

    若 XML 格式錯誤則回傳 ([], [])。
    """
    if not xml_text or not xml_text.strip():
        return [], []
    try:
        root = ET.fromstring(xml_text.strip())
    except ET.ParseError:
        return [], []

    root_name = _local_name(root.tag)
    urls: list[str] = []
    sub_sitemaps: list[str] = []

    if root_name == "urlset":
        for elem in root:
            if _local_name(elem.tag) != "url":
                continue
            for child in elem:
                if _local_name(child.tag) == "loc" and child.text:
                    loc = child.text.strip()
                    if loc:
                        urls.append(loc)
                        if len(urls) >= max_urls:
                            return urls, sub_sitemaps
    elif root_name == "sitemapindex":
        for elem in root:
            if _local_name(elem.tag) != "sitemap":
                continue
            for child in elem:
                if _local_name(child.tag) == "loc" and child.text:
                    loc = child.text.strip()
                    if loc:
                        sub_sitemaps.append(loc)

    return urls, sub_sitemaps


def _extract_sitemaps_from_robots(robots_text: str, site_base: str) -> list[str]:
    """從 robots.txt 解析 Sitemap: 指示行。"""
    found: list[str] = []
    for line in robots_text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if stripped.lower().startswith("sitemap:"):
            raw_url = stripped.split(":", 1)[1].strip()
            if raw_url:
                found.append(urljoin(site_base, raw_url))
    return found


def discover_urls(
    site_base: str,
    timeout: float = 15.0,
    *,
    max_urls: int = DEFAULT_MAX_URLS,
    max_depth: int = DEFAULT_MAX_DEPTH,
    transport: httpx.BaseTransport | None = None,
) -> list[str]:
    """依序嘗試 robots.txt 的 Sitemap: 與 /sitemap.xml，回傳同 host 的 URL 清單。"""
    parsed_base = urlparse(site_base)
    base_host = (parsed_base.hostname or "").lower()
    if not base_host:
        return []

    origin = f"{parsed_base.scheme or 'https'}://{parsed_base.netloc}"
    results: list[str] = []
    seen_urls: set[str] = set()
    visited_sitemaps: set[str] = set()

    client_kwargs: dict = {"timeout": timeout, "follow_redirects": True}
    if transport is not None:
        client_kwargs["transport"] = transport

    with httpx.Client(**client_kwargs) as client:
        sitemap_candidates: list[str] = []
        try:
            robots_resp = client.get(urljoin(origin, "/robots.txt"))
            if robots_resp.status_code == 200:
                sitemap_candidates.extend(
                    _extract_sitemaps_from_robots(robots_resp.text, origin)
                )
        except Exception as exc:
            logger.debug("讀取 robots.txt 失敗 (%s): %s", origin, exc)

        default_sitemap = urljoin(origin, "/sitemap.xml")
        if default_sitemap not in sitemap_candidates:
            sitemap_candidates.append(default_sitemap)

        def _fetch_sitemap(sm_url: str, depth: int) -> None:
            if depth > max_depth or sm_url in visited_sitemaps or len(results) >= max_urls:
                return
            visited_sitemaps.add(sm_url)
            try:
                resp = client.get(sm_url)
                if resp.status_code != 200:
                    return
                urls, sub_sitemaps = parse_sitemap_xml(resp.text, max_urls=max_urls)
                for u in urls:
                    if _same_host(u, base_host) and u not in seen_urls:
                        seen_urls.add(u)
                        results.append(u)
                        if len(results) >= max_urls:
                            return
                if depth < max_depth:
                    for sub in sub_sitemaps:
                        if _same_host(sub, base_host):
                            _fetch_sitemap(sub, depth + 1)
                            if len(results) >= max_urls:
                                return
            except Exception as exc:
                logger.debug("讀取 sitemap 失敗 (%s): %s", sm_url, exc)

        for sm in sitemap_candidates:
            if _same_host(sm, base_host):
                _fetch_sitemap(sm, 1)
            if len(results) >= max_urls:
                break

    if not results:
        logger.info("discovery_fallback site=%s reason=no_sitemap_urls", site_base)

    return results
