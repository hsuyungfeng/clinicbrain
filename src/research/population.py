"""Phase 77：目標族群過濾（避免跑偏到別的解剖部位或疾病）。

12/22 粉瘤試跑教訓：英文 PubMed 的 "epidermoid cyst" 會同時命中頭骨內（板障型）、
陰蒂旁、脊髓圓錐、牙根囊腫等文獻，LLM 還把板障型數字標成「粉瘤」。
因此每個題目可指定：
- include：來源題名＋摘要必須含其中至少一詞（皮膚／皮下病灶）；
- exclude：來源或萃取出的說法含任一詞即排除（英文與中文都要列）。

比對採整字邊界（\\b），避免 "dermoid" 誤中 "epidermoid"。
"""

from __future__ import annotations

from dataclasses import dataclass, field
import re
from typing import Any, Iterable, Optional


_ASCII_TERM_RE = re.compile(r"[A-Za-z][A-Za-z \-]*")


def _is_ascii_term(term: str) -> bool:
    return bool(_ASCII_TERM_RE.fullmatch(term.strip()))


def _term_regex(term: str) -> str:
    # 英文詞加整字邊界（避免 dermoid 誤中 epidermoid）；中文詞 \b 無效，改用子字串比對
    if _is_ascii_term(term):
        return r"\b" + re.escape(term.strip()) + r"\b"
    return re.escape(term.strip())


def _pattern(terms: Iterable[str]) -> Optional["re.Pattern[str]"]:
    cleaned = [_term_regex(t.strip()) for t in terms if t and t.strip()]
    if not cleaned:
        return None
    return re.compile("(?:" + "|".join(cleaned) + ")", re.IGNORECASE)


@dataclass(frozen=True)
class PopulationFilter:
    include: tuple[str, ...] = field(default_factory=tuple)
    exclude: tuple[str, ...] = field(default_factory=tuple)

    @classmethod
    def from_dict(cls, data: Optional[dict[str, Any]]) -> Optional["PopulationFilter"]:
        if not data:
            return None
        inc = tuple(str(t).strip() for t in (data.get("include") or []) if str(t).strip())
        exc = tuple(str(t).strip() for t in (data.get("exclude") or []) if str(t).strip())
        if not inc and not exc:
            return None
        return cls(include=inc, exclude=exc)

    def _include_re(self) -> Optional["re.Pattern[str]"]:
        return _pattern(self.include)

    def _exclude_re(self) -> Optional["re.Pattern[str]"]:
        return _pattern(self.exclude)

    def pubmed_clause(self) -> str:
        """PubMed 查詢片段（只限題名與摘要）。只放英文詞：中文詞對 PubMed 無意義，留給萃取階段檢查。"""
        inc = [t for t in self.include if _is_ascii_term(t)]
        exc = [t for t in self.exclude if _is_ascii_term(t)]
        parts = []
        if inc:
            parts.append("(" + " OR ".join(f"{t}[tiab]" for t in inc) + ")")
        if exc:
            parts.append("NOT (" + " OR ".join(f"{t}[tiab]" for t in exc) + ")")
        return " AND ".join(parts)

    def accepts_source(self, text: str) -> bool:
        """來源（題名＋摘要）是否符合目標族群。"""
        inc = self._include_re()
        exc = self._exclude_re()
        if inc is not None and not inc.search(text or ""):
            return False
        if exc is not None and exc.search(text or ""):
            return False
        return True

    def rejects_text(self, text: str) -> bool:
        """萃取出的說法或摘錄是否含排除詞（只看排除，不要求包含）。"""
        exc = self._exclude_re()
        return bool(exc is not None and exc.search(text or ""))
