"""Phase 77：研究模組白名單（data/research/allowlist.json）。

沿用 src/scraper/policy.py 的檢查（https、443、無帳密、網域與路徑前綴），
另外提供每個網域的證據等級與標註文字。非白名單網址一律不抓、不引用。
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Optional
import urllib.parse

from src.scraper.policy import PolicyError, check_url_allowed, load_allowlist

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_RESEARCH_ALLOWLIST = PROJECT_ROOT / "data" / "research" / "allowlist.json"


class ResearchAllowlist:
    def __init__(self, path: Path | str = DEFAULT_RESEARCH_ALLOWLIST):
        self.path = Path(path)
        self._policy = load_allowlist(self.path)
        if self._policy.get("open"):
            # 研究模組不接受開放模式：醫療來源必須逐一列管
            raise PolicyError(reason="bad_allowlist", message="研究白名單不得設定 open_access=true")
        self._meta: dict[str, dict[str, Any]] = {
            str(e["host"]).strip().lower(): e for e in self._policy["allowed_domains"]
        }

    @property
    def policy(self) -> dict:
        return self._policy

    def is_allowed(self, url: str) -> bool:
        try:
            check_url_allowed(url, self._policy)
            return True
        except PolicyError:
            return False

    def host_of(self, url: str) -> str:
        return (urllib.parse.urlsplit(url).hostname or "").lower()

    def meta_for(self, url: str) -> Optional[dict[str, Any]]:
        return self._meta.get(self.host_of(url))

    def evidence_tier_name(self, url: str) -> str:
        meta = self.meta_for(url) or {}
        return str(meta.get("evidence_tier") or "other")

    def hosts(self) -> list[str]:
        return sorted(self._meta)
