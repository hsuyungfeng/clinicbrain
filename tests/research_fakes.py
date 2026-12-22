"""Phase 77 測試用假 LLM 與假來源提供者（不連網、不呼叫本機 LLM）。"""

from __future__ import annotations

import json

from src.research.models import ResearchQuery, SourceDoc

CONTENT_A = (
    "Epidermoid cysts are common benign cysts of the skin. Most epidermoid cysts do not need treatment "
    "unless they become inflamed or bothersome. Complete surgical excision including the cyst wall "
    "reduces the chance of recurrence."
)
CONTENT_B = (
    "Inflamed cysts may be treated with incision and drainage. Antibiotics are not routinely required "
    "for uninfected inflamed cysts."
)


def make_doc(url: str, content: str = CONTENT_A, level: str = "official_education", published: str = "2024-05") -> SourceDoc:
    return SourceDoc(
        url=url,
        title=f"標題 {url}",
        domain=url.split("/")[2],
        provider="fake",
        evidence_level=level,
        published_at=published,
        fetched_at="2026-12-22T00:00:00+00:00",
        content=content,
    )


class FakeProvider:
    """依搜尋詞回傳預先設定的來源；可設定拋錯。"""

    def __init__(self, name: str = "fake", docs_by_query: dict | None = None, default_docs: list | None = None, raise_on: set | None = None):
        self.name = name
        self.docs_by_query = docs_by_query or {}
        self.default_docs = default_docs or []
        self.raise_on = raise_on or set()
        self.calls: list[str] = []

    def search(self, rq: ResearchQuery, limit: int) -> list[SourceDoc]:
        self.calls.append(rq.query_en)
        if rq.query_en in self.raise_on:
            raise RuntimeError("模擬來源失敗")
        docs = self.docs_by_query.get(rq.query_en, self.default_docs)
        # 每次回傳新物件，避免測試間共用狀態
        return [make_doc(d.url, d.content, d.evidence_level, d.published_at) for d in docs][:limit]


class FakeLLM:
    """依提示詞種類回傳 JSON。plan 依深度產生不同搜尋詞；extract 引用 S1 的原文。"""

    def __init__(self, *, extract_items=None, follow_ups=None, compare=None, plan_queries=None):
        self.prompts: list[str] = []
        self.kinds: list[str] = []
        self.extract_items = extract_items
        self.follow_ups = follow_ups if follow_ups is not None else ["何時需要手術？"]
        self.compare = compare
        self.plan_queries = plan_queries
        self._plan_n = 0

    def __call__(self, prompt: str) -> str:
        self.prompts.append(prompt)
        if "產生最多" in prompt and "組搜尋詞" in prompt:
            self.kinds.append("plan")
            self._plan_n += 1
            n = int(prompt.split("產生最多 ")[1].split(" ")[0])
            if self.plan_queries is not None:
                qs = self.plan_queries
            else:
                qs = [
                    {"query_en": f"epidermoid cyst q{self._plan_n}-{i}", "query_zh": f"粉瘤 {self._plan_n}-{i}", "goal": f"目標 {i}"}
                    for i in range(n)
                ]
            return "```json\n" + json.dumps({"queries": qs}, ensure_ascii=False) + "\n```"
        if "萃取最多" in prompt:
            self.kinds.append("extract")
            items = self.extract_items if self.extract_items is not None else [
                {
                    "source_id": "S1",
                    "claim_zh": "多數粉瘤若沒有發炎或造成困擾，通常不需要治療。",
                    "quote": "Most epidermoid cysts do not need treatment unless they become inflamed",
                    "category": "治療選項",
                }
            ]
            return json.dumps({"learnings": items, "follow_up_questions": self.follow_ups}, ensure_ascii=False)
        if "比對每條研究發現" in prompt:
            self.kinds.append("compare")
            data = self.compare or {"items": [{"learning_id": "L1", "status": "new", "faq_id": None, "note_zh": ""}], "suggested_questions": ["粉瘤一定要開刀嗎？"]}
            return json.dumps(data, ensure_ascii=False)
        self.kinds.append("unknown")
        return "{}"
