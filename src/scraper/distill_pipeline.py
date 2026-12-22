"""Phase 38 Step 3：站點內文 → 本地 LLM 提煉 FAQ 與四段式推理樹（全部寫入 pending）。

流程（固定順序）：
1. 防禦性清洗：opencc 台灣正體 → deep_mask_prices 價格遮蔽（即使上游已清洗，入口仍再做一次）。
2. FAQ 提煉：單次呼叫本地 LLM 要求 5～10 筆 JSON 問答；逐筆經 validate_single_faq（劑量／價格／
   簡體／禁詞／就醫警訊）與 text_harness.score_faq_answer_alignment（passed_threshold）驗證；
   缺就醫警訊收尾句者強制補上標準收尾句後再驗證。
3. 推理樹提煉：對前 max_trees 段內容呼叫 tree_distiller.distill_tree_from_text（內含 k 候選的
   score_tree_distillation_alignment 選優與 validate_tree_segment 合規檢驗）。
4. 寫入：FAQ 經 faq_writer.upsert_faqs(source_type='web_upload')；推理樹經 db_writer.upsert_trees
   （透過 distill_tree_from_text）。兩者皆強制 review_status='pending'，絕不自動核准。

LLM 可注入（llm_call）；未注入時使用本地 llama-server（local_llm_call）。
"""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from dataclasses import dataclass, field
from typing import Any, Callable, Optional, Sequence

from src.ingestion.convert_chinese import to_traditional
from src.ingestion.generate_faq import validate_single_faq
from src.ingestion.medical_safety import has_doctor_warning
from src.pageindex.faq_writer import upsert_faqs
from src.pageindex.text_harness import (
    TEXT_ALIGNMENT_THRESHOLD,
    score_faq_answer_alignment,
)
from src.pageindex.tree_distiller import (
    NoProcedureContentError,
    TreeConflictError,
    TreeValidationError,
    distill_tree_from_text,
)
from src.scraper.site_crawler import deep_mask_prices

MAX_SOURCE_CHARS = 3500
TREE_CHUNK_CHARS = 1500
FAQ_MIN_CHARS = 100
FAQ_MAX_CHARS = 600
MAX_FAQ_ITEMS = 10
# Phase 67-06：67-05 實測 1536 全數截斷、67-04 在 6144 亦曾因思考 token 共用上限截斷，故關閉思考並設為 4096
OFFICIAL_MAX_TOKENS = 4096
WARNING_SENTENCE = "若出現持續高燒不退、呼吸困難或胸痛等情形，請立即就醫或前往急診評估。"

FAQ_PROMPT_TEMPLATE = """思考過程請保持簡潔（不超過 100 字），直接輸出 JSON。
你是台灣{clinic_name}的衛教內容編輯。請閱讀下列診所網站內文，提煉 5 至 10 筆民眾常見問題與衛教回答。

# 網站內文
{text}

# 規則（必須全部遵守）
1. 只輸出 JSON 陣列，每項為 {{"question": "……？", "answer": "……"}}，不要任何其他文字或 Markdown。
2. 全文使用台灣正體中文，嚴禁簡體字。
3. 答案 150 至 300 字，至少三句，內容僅限一般性衛教，不下診斷、不開處方。
4. 嚴禁任何金額、價格、折扣、促銷字樣；嚴禁具體藥品名稱與劑量。
5. 嚴禁「保證」「根治」「百分之百」「一定有效」等療效保證用語。
6. 每則答案最後必須包含就醫警訊（具體症狀加就醫動作）。
"""

TREE_TITLE_TEMPLATE = "{clinic_name}核心療程{index}"

FAQ_PROMPT_TEMPLATE_CONCEPT = """思考過程請保持簡潔（不超過 100 字），直接輸出 JSON。
你是台灣衛教內容編輯。請閱讀下列官方衛生機構原文，提煉 3 至 5 筆民眾常見的「疾病概念衛教」問題與回答（焦點：是什麼、常見症狀、一般照護、何時就醫）。

# 官方原文
{text}

# 規則（必須全部遵守）
1. 只輸出 JSON 陣列，每項為 {{"question": "……？", "answer": "……"}}，不要任何其他文字或 Markdown。
2. 全文使用台灣正體中文，嚴禁簡體字；詞彙只能取自上方官方原文，嚴禁補入原文沒有的醫學詞彙或診所名稱。
3. 答案 150 至 300 字，至少三句，內容僅限一般性概念衛教，不下診斷、不開處方。
4. 嚴禁任何金額、價格、折扣、促銷字樣；嚴禁具體藥品名稱與劑量。
5. 嚴禁「保證」「根治」「百分之百」「一定有效」等療效保證用語。
6. 每則答案最後必須包含就醫警訊（具體症狀加就醫動作）。
7. 不得包含手術操作步驟。"""

FAQ_PROMPT_TEMPLATE_GENERAL = """思考過程請保持簡潔（不超過 100 字），直接輸出 JSON。
你是台灣一般醫學衛教內容編輯。請閱讀下列醫療說明內文，提煉 5 至 10 筆聚焦於疾病治療原理或手術步驟的常見問題與衛教回答。

# 來源內文
{text}

# 規則（必須全部遵守）
1. 只輸出 JSON 陣列，每項為 {{"question": "……？", "answer": "……"}}，不要任何其他文字或 Markdown。
2. 全文使用台灣正體中文，嚴禁簡體字。
3. 答案 150 至 300 字，至少三句，內容僅限一般性衛教，不下診斷、不開處方。
4. 嚴禁出現任何個別診所名稱、醫院名稱、醫師姓名、地址、電話或分院資訊。
5. 嚴禁任何金額、價格、折扣、促銷字樣；嚴禁具體藥品名稱與劑量。
6. 嚴禁「保證」「根治」「百分之百」「一定有效」等療效保證用語。
7. 每則答案最後必須包含就醫警訊（具體症狀加就醫動作）。
"""

PROCEDURE_EXTRACT_PROMPT = """請判斷下列醫療文本是否實際包含「具體疾病之醫療療程原理或手術／治療操作步驟」（而非僅有診所地址、看診時間、科別或機構簡介）。
只輸出合法 JSON 物件：{{"has_procedure": true/false, "procedure_title": "純疾病或療程名稱（不含任何診所或醫院名稱，若 has_procedure 為 false 則留空字串）"}}

# 文本
{text}
"""


def _build_forbidden_terms(clinic_name: str) -> tuple[str, ...]:
    name = (clinic_name or "").strip()
    if not name:
        return ()
    core = re.sub(r"(中醫|牙醫|整形外科|皮膚科|眼科|耳鼻喉科|婦產科)?(診所|醫院|醫療中心)$", "", name).strip()
    terms = [name]
    if core and len(core) >= 2 and core != name:
        terms.append(core)
    return tuple(terms)


def _procedure_gate(text: str, llm_call: Callable[[str], str], forbidden_terms: Sequence[str]) -> tuple[str, str]:
    """回傳 (狀態, 療程標題)；狀態為 passed / skipped_no_procedure / gate_llm_error。"""
    try:
        raw = llm_call(PROCEDURE_EXTRACT_PROMPT.format(text=text[:MAX_SOURCE_CHARS]))
    except Exception:  # noqa: BLE001 — LLM 失效不等同於「非療程頁」，需保留重試機會
        return "gate_llm_error", ""
    cleaned = re.sub(r"<think>.*?</think>", "", raw or "", flags=re.DOTALL | re.IGNORECASE).strip()
    cleaned = re.sub(r"^```[a-zA-Z]*\s*|\s*```$", "", cleaned).strip()
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start == -1 or end <= start:
        return "skipped_no_procedure", ""
    try:
        obj = json.loads(cleaned[start : end + 1])
    except ValueError:
        return "skipped_no_procedure", ""
    if not isinstance(obj, dict) or not bool(obj.get("has_procedure")):
        return "skipped_no_procedure", ""
    title = _sanitize(str(obj.get("procedure_title") or "")).strip()[:30]
    if not title or any(t in title for t in forbidden_terms if len(t) >= 2):
        return "skipped_no_procedure", ""
    return "passed", title


@dataclass
class DistillationResult:
    faq_candidates: int = 0
    faq_accepted: int = 0
    faq_rejected: list[str] = field(default_factory=list)
    faq_written: tuple[int, int, int] = (0, 0, 0)
    trees_attempted: int = 0
    trees_written: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    tree_gate: str = "not_run"


def _classify_faq_llm_error(exc: Exception) -> str:
    """將 FAQ LLM 呼叫例外分類為 timeout / connect / bad_response。"""
    name = type(exc).__name__.lower()
    msg = str(exc).lower()
    if isinstance(exc, TimeoutError) or "timeout" in name or "timed out" in msg:
        return "faq_llm:timeout"
    if isinstance(exc, (ConnectionError, OSError)) or "connect" in name or "unavailable" in name:
        return "faq_llm:connect"
    return "faq_llm:bad_response"


def _digest(*parts: str) -> str:
    return hashlib.sha1("|".join(parts).encode("utf-8")).hexdigest()[:10]


def _split_chunks(text: str, size: int) -> list[str]:
    """依段落切分為約 size 字的區塊（不切斷段落；單段超長時硬切）。"""
    chunks: list[str] = []
    buf = ""
    for para in text.split("\n"):
        while len(para) > size:
            if buf:
                chunks.append(buf)
                buf = ""
            chunks.append(para[:size])
            para = para[size:]
        if len(buf) + len(para) + 1 > size and buf:
            chunks.append(buf)
            buf = para
        else:
            buf = f"{buf}\n{para}" if buf else para
    if buf.strip():
        chunks.append(buf)
    return [c for c in chunks if c.strip()]


def _parse_faq_items(raw: str) -> list[dict[str, str]]:
    """自模型輸出擷取 JSON 陣列；格式不符的項目略過（不拋例外）。"""
    text = re.sub(r"<think>.*?</think>", "", raw or "", flags=re.DOTALL | re.IGNORECASE).strip()
    text = re.sub(r"^```[a-zA-Z]*\s*|\s*```$", "", text).strip()
    data = None
    start, end = text.find("["), text.rfind("]")
    if start != -1 and end > start:
        try:
            data = json.loads(text[start : end + 1])
        except ValueError:
            data = None
    if data is None:
        b_start, b_end = text.find("{"), text.rfind("}")
        if b_start == -1 or b_end <= b_start:
            return []
        try:
            data = json.loads(f"[{text[b_start : b_end + 1]}]")
        except ValueError:
            return []
    items: list[dict[str, str]] = []
    for entry in data if isinstance(data, list) else []:
        if isinstance(entry, dict) and isinstance(entry.get("question"), str) and isinstance(entry.get("answer"), str):
            items.append({"question": entry["question"].strip(), "answer": entry["answer"].strip()})
    return items[:MAX_FAQ_ITEMS]


def _record_official_parse_failure(
    error_type: str,
    raw: str,
    source_url: str,
    *,
    finish_reason: str = "",
    completion_tokens: int = 0,
    reasoning_len: int = 0,
    content_len: int = 0,
    elapsed_seconds: float = 0.0,
) -> None:
    """僅供 official_web 診斷用：將解析失敗或 LLM 例外之原始輸出寫入 scratch/p67_diag/parse_failures.jsonl。"""
    try:
        from pathlib import Path

        out_path = Path("scratch/p67_diag/parse_failures.jsonl")
        out_path.parent.mkdir(parents=True, exist_ok=True)
        rec = {
            "error_type": error_type,
            "source_url": source_url,
            "raw_len": len(raw),
            "head": raw[:2000],
            "tail": raw[-500:] if len(raw) > 2000 else "",
            "finish_reason": finish_reason,
            "completion_tokens": completion_tokens,
            "reasoning_len": reasoning_len,
            "content_len": content_len,
            "elapsed_seconds": round(elapsed_seconds, 2),
        }
        with out_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    except Exception:  # noqa: BLE001 — 診斷寫入失敗不得影響主流程
        pass


def _default_llm(prompt: str, *, sampling: Optional[dict] = None) -> str:
    from src.pageindex.llm_client import local_llm_call

    return local_llm_call(prompt, timeout=420, sampling=sampling)


def _sanitize(text: str) -> str:
    cleaned = deep_mask_prices(to_traditional(text))
    return cleaned if isinstance(cleaned, str) else str(cleaned)


def _official_concept_alignment_ok(question: str, answer: str) -> tuple[bool, float]:
    """官方概念衛教專用對齊判準：不計入臨床教訓規則（lesson_compliance）。"""
    report = score_faq_answer_alignment(question, "", answer)
    bd = report.get("breakdown", {})
    rel = float(bd.get("question_relevance", 0.0))
    struct = float(bd.get("structure_quality", 0.0))
    weighted = (0.35 * rel + 0.25 * struct) / 0.60
    return (rel >= 0.80 and weighted >= 0.85), round(weighted, 4)


def _accept_faq(
    question: str,
    answer: str,
    clinic_name: str,
    *,
    forbidden_terms: Sequence[str] = (),
    official: bool = False,
) -> tuple[Optional[tuple[str, str, float]], str]:
    """回傳 ((問題, 答案, 分數), "ok") 或 (None, 拒絕原因代碼)。"""
    q = _sanitize(question)
    a = _sanitize(answer)
    if any(t in q or t in a for t in forbidden_terms if len(t) >= 2):
        return None, "clinic_name"
    if not has_doctor_warning(a):
        a = f"{a} {WARNING_SENTENCE}"
    if not (FAQ_MIN_CHARS <= len(a) <= FAQ_MAX_CHARS):
        return None, "length"
    ok, _reason = validate_single_faq({"question": q, "answer": a}, check_dosage=True, require_doctor_warning=True)
    if not ok:
        return None, "compliance"
    if official:
        ok_off, score_off = _official_concept_alignment_ok(q, a)
        if not ok_off:
            return None, "alignment"
        return (q, a, score_off), "ok"
    # 主題僅以問題本身計分：診所名稱不是症狀答案會重述的詞彙，不應拉低相關度
    report = score_faq_answer_alignment(q, "", a)
    if not report["passed_threshold"]:
        return None, "alignment"
    return (q, a, report["score"]), "ok"


def distill_site_content(
    site_text: str,
    clinic_id: Optional[str],
    clinic_name: str,
    *,
    conn: Optional[sqlite3.Connection] = None,
    llm_call: Optional[Callable[[str], str]] = None,
    max_trees: int = 2,
    source_url: str = "",
    category: str = "special",
    source_kind: str = "",
) -> DistillationResult:
    """提煉站點內文為 FAQ 草稿與推理樹草稿；conn 為 None 時僅提煉不寫入（乾跑）。"""
    if not site_text or not site_text.strip():
        raise ValueError("site_text 不可為空")
    if category != "general" and not clinic_id:
        raise ValueError("clinic_id 與 clinic_name 為必填")
    if not clinic_name:
        raise ValueError("clinic_name 為必填")

    llm = llm_call or _default_llm
    text = _sanitize(site_text)
    condensed = text[:MAX_SOURCE_CHARS]
    result = DistillationResult()
    digest = _digest(clinic_id or category, clinic_name)

    is_general = category == "general"
    forbidden_terms = _build_forbidden_terms(clinic_name) if is_general else ()

    extracted_title = ""
    if is_general and source_kind != "official_web":
        gate_status, extracted_title = _procedure_gate(condensed, llm, forbidden_terms)
        result.tree_gate = gate_status
        if gate_status != "passed":
            result.errors.append(gate_status)
            return result

    # 1. FAQ 提煉與驗證
    import time

    t0 = time.monotonic()
    try:
        if is_general and source_kind == "official_web":
            faq_prompt = FAQ_PROMPT_TEMPLATE_CONCEPT.format(text=condensed)
            import inspect

            sig = inspect.signature(llm)
            accepts_sampling = "sampling" in sig.parameters or any(
                p.kind == inspect.Parameter.VAR_KEYWORD for p in sig.parameters.values()
            )
            raw = (
                llm(
                    faq_prompt,
                    sampling={
                        "max_tokens": OFFICIAL_MAX_TOKENS,
                        "chat_template_kwargs": {"enable_thinking": False},
                    },
                )
                if accepts_sampling
                else llm(faq_prompt)
            )
        elif is_general:
            faq_prompt = FAQ_PROMPT_TEMPLATE_GENERAL.format(text=condensed)
            raw = llm(faq_prompt)
        else:
            faq_prompt = FAQ_PROMPT_TEMPLATE.format(clinic_name=clinic_name, text=condensed)
            raw = llm(faq_prompt)
    except Exception as exc:  # noqa: BLE001 — LLM 離線不應使整段管線崩潰；記錄後仍嘗試推理樹
        elapsed = time.monotonic() - t0
        result.errors.append(_classify_faq_llm_error(exc))
        raw = ""
        if source_kind == "official_web":
            _record_official_parse_failure(
                type(exc).__name__,
                "",
                source_url,
                finish_reason="length" if type(exc).__name__ == "LLMTruncatedError" else "",
                completion_tokens=int(getattr(exc, "completion_tokens", 0) or 0),
                reasoning_len=int(getattr(exc, "reasoning_len", 0) or 0),
                content_len=int(getattr(exc, "content_len", 0) or 0),
                elapsed_seconds=elapsed,
            )
    items = _parse_faq_items(raw)
    if source_kind == "official_web" and not items and raw:
        _record_official_parse_failure("empty_parse", raw, source_url)
    result.faq_candidates = len(items)
    accepted: list[tuple[str, str, float]] = []
    for item in items:
        got, code = _accept_faq(
            item["question"],
            item["answer"],
            clinic_name,
            forbidden_terms=forbidden_terms,
            official=(source_kind == "official_web"),
        )
        if got is None:
            result.faq_rejected.append(code)
        else:
            accepted.append(got)
    result.faq_accepted = len(accepted)

    if conn is not None and accepted:
        rows = [
            {
                "question": q,
                "answer": a,
                "category": category,
                "clinic_id": clinic_id,
                "topic_key": f"site-{digest}",
                "metadata": json.dumps(
                    {"origin": "site_distill", "source_url": source_url, "harness_score": score, "source_kind": source_kind},
                    ensure_ascii=False,
                ),
            }
            for q, a, score in accepted
        ]
        result.faq_written = upsert_faqs(
            conn,
            rows,
            source_type="web_upload",
            commit=True,
            source_url=source_url or None,
        )

    # 2. 四段式推理樹提煉（distill_tree_from_text 內含 k 候選對齊評分與合規檢驗，寫入 pending）
    if source_kind == "official_web":
        result.tree_gate = "skipped_official_web"
    elif conn is not None and max_trees > 0:
        result.tree_gate = "passed"

        for index, chunk in enumerate(_split_chunks(text, TREE_CHUNK_CHARS)[:max_trees], start=1):
            result.trees_attempted += 1
            doc_id = f"site-{digest}-{index}"
            title = (
                extracted_title
                if is_general
                else TREE_TITLE_TEMPLATE.format(clinic_name=clinic_name, index=index)[:30]
            )
            try:
                row = distill_tree_from_text(
                    conn,
                    title=title,
                    text=chunk,
                    clinic_id=clinic_id,
                    doc_id=doc_id,
                    llm_call=llm,
                    category=category,
                    source_type="web_upload",
                    k_candidates=3,
                    recursion_mode="sequential",
                    forbidden_terms=forbidden_terms,
                )
                result.trees_written.append(row["doc_id"])
            except TreeConflictError:
                result.errors.append(f"tree_exists:{doc_id}")
            except NoProcedureContentError:
                result.errors.append(f"skipped_no_procedure:{doc_id}")
            except TreeValidationError as exc:
                result.errors.append(f"tree_invalid:{doc_id}:{str(exc)[:80]}")
            except Exception as exc:  # noqa: BLE001
                result.errors.append(f"tree_error:{doc_id}:{type(exc).__name__}")
    return result
