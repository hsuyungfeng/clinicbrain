from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest

from src.scraper.official_edu import (
    DAILY_SEARCH_LIMIT,
    is_allowed_gov_url,
    is_robots_allowed,
    record_search_usage,
    run_official_edu_pilot,
    search_gov_urls,
)


def _init_memory_db() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    schema_path = Path(__file__).resolve().parents[1] / "src" / "db" / "clinic_schema.sql"
    conn.executescript(schema_path.read_text(encoding="utf-8"))
    return conn


def test_is_allowed_gov_url() -> None:
    assert is_allowed_gov_url("https://www.mohw.gov.tw/cp-16-1.html") is True
    assert is_allowed_gov_url("http://www.cdc.gov.tw/Disease") is True
    assert is_allowed_gov_url("https://example.com/health") is False
    assert is_allowed_gov_url("ftp://www.mohw.gov.tw/file") is False
    assert is_allowed_gov_url("") is False


def test_is_robots_allowed_respects_disallow() -> None:
    robots_txt = "User-agent: *\nDisallow: /private/\n"
    assert is_robots_allowed("https://www.mohw.gov.tw/public/1", fetcher=lambda _: robots_txt) is True
    assert is_robots_allowed("https://www.mohw.gov.tw/private/1", fetcher=lambda _: robots_txt) is False


def test_search_gov_urls_and_daily_limit() -> None:
    conn = _init_memory_db()
    urls = search_gov_urls(
        conn,
        "急性上呼吸道感染 衛福部",
        search_fn=lambda _: [
            "https://www.mohw.gov.tw/cp-16-1.html",
            "https://med.example.com/cold",
        ],
    )
    assert urls == ["https://www.mohw.gov.tw/cp-16-1.html"]

    for i in range(DAILY_SEARCH_LIMIT - 1):
        record_search_usage(conn, f"q-{i}")

    with pytest.raises(RuntimeError, match="每日搜尋上限"):
        record_search_usage(conn, "over-limit")


def test_run_official_edu_pilot_writes_pending_with_official_web_metadata() -> None:
    conn = _init_memory_db()

    def fake_llm(prompt: str) -> str:
        return json.dumps(
            [
                {
                    "question": "什麼是急性上呼吸道感染（感冒）？",
                    "answer": (
                        "急性上呼吸道感染俗稱感冒，多由病毒引起，常見症狀包含鼻塞、流鼻水、喉嚨痛、打噴嚏與咳嗽。"
                        "一般照護以多休息、補充溫開水、保持室內空氣流通與適度症狀緩解為主，通常一週左右會逐漸改善。"
                        "請注意個人衛生並勤洗手，咳嗽或打噴嚏時掩住口鼻，避免傳染給家中長輩或幼童。"
                        "若出現持續高燒不退、呼吸困難或胸痛等情形，請立即就醫或前往急診評估。"
                    ),
                }
            ],
            ensure_ascii=False,
        )

    res = run_official_edu_pilot(
        conn,
        "急性上呼吸道感染（感冒）",
        "https://www.cdc.gov.tw/Category/Page/cold",
        page_fetcher=lambda _: (
            "<html><body><p>急性上呼吸道感染俗稱感冒，多由病毒引起，常見症狀包含鼻塞、流鼻水、喉嚨痛、打噴嚏與咳嗽。"
            "一般照護以多休息、補充溫開水、保持室內空氣流通與適度症狀緩解為主，通常一週左右會逐漸改善。"
            "請注意個人衛生並勤洗手，咳嗽或打噴嚏時掩住口鼻，避免傳染給家中長輩或幼童。"
            "若出現持續高燒不退、呼吸困難或胸痛等情形，請立即就醫或前往急診評估。</p></body></html>"
        ),
        robots_fetcher=lambda _: "User-agent: *\nAllow: /\n",
        llm_call=fake_llm,
    )
    assert res["status"] == "ok"
    assert res["url"] == "https://www.cdc.gov.tw/Category/Page/cold"
    assert "fetched_at" in res


def test_official_web_skips_procedure_gate_and_non_official_still_gated() -> None:
    from src.scraper.distill_pipeline import distill_site_content

    conn = _init_memory_db()
    prompts_official: list[str] = []

    def llm_official(prompt: str) -> str:
        prompts_official.append(prompt)
        return "[]"

    res_off = distill_site_content(
        "官方疾病概念衛教原文，介紹急性扁桃腺炎的症狀與照護。",
        clinic_id=None,
        clinic_name="衛福部官方衛教",
        conn=conn,
        llm_call=llm_official,
        max_trees=1,
        source_url="https://www.cdc.gov.tw/a",
        category="general",
        source_kind="official_web",
    )
    assert res_off.tree_gate == "skipped_official_web"
    assert all("has_procedure" not in p for p in prompts_official)

    prompts_normal: list[str] = []

    def llm_normal(prompt: str) -> str:
        prompts_normal.append(prompt)
        if len(prompts_normal) == 1:
            return "[]"
        return json.dumps({"has_procedure": False, "procedure_title": ""})

    res_norm = distill_site_content(
        "一般頁面原文。",
        clinic_id=None,
        clinic_name="一般診所",
        conn=conn,
        llm_call=llm_normal,
        max_trees=1,
        source_url="https://example.com/a",
        category="general",
        source_kind="",
    )
    assert res_norm.tree_gate == "skipped_no_procedure"
    assert any("has_procedure" in p for p in prompts_normal)


def test_official_edu_rejects_non_gov_and_empty_text() -> None:
    conn = _init_memory_db()
    with pytest.raises(ValueError, match="不允許的網域"):
        run_official_edu_pilot(conn, "急性扁桃腺炎", "https://example.com/a")

    with pytest.raises(ValueError, match="不可為空"):
        run_official_edu_pilot(
            conn,
            "急性扁桃腺炎",
            "https://www.cdc.gov.tw/empty",
            page_fetcher=lambda _: "<html><body>   </body></html>",
            robots_fetcher=lambda _: "User-agent: *\nAllow: /\n",
        )


def test_concept_prompt_branch_and_gate_constants_unchanged() -> None:
    from src.pageindex.text_harness import FAQ_LENGTH_MIN
    from src.scraper.distill_pipeline import (
        FAQ_MIN_CHARS,
        TEXT_ALIGNMENT_THRESHOLD,
        distill_site_content,
    )

    assert FAQ_MIN_CHARS == 100
    assert TEXT_ALIGNMENT_THRESHOLD == 0.85
    assert FAQ_LENGTH_MIN == 150

    conn = _init_memory_db()
    seen_official: list[str] = []
    distill_site_content(
        "官方疾病概念衛教原文。",
        clinic_id=None,
        clinic_name="衛福部官方衛教",
        conn=conn,
        llm_call=lambda p: (seen_official.append(p), "[]")[1],
        max_trees=0,
        source_url="https://www.cdc.gov.tw/a",
        category="general",
        source_kind="official_web",
    )
    assert seen_official and "疾病概念衛教" in seen_official[0]
    assert "手術步驟" not in seen_official[0]

    seen_general: list[str] = []
    distill_site_content(
        "一般頁面原文。",
        clinic_id=None,
        clinic_name="一般診所",
        conn=conn,
        llm_call=lambda p: (seen_general.append(p), json.dumps({"has_procedure": False}))[1],
        max_trees=0,
        source_url="https://example.com/a",
        category="general",
        source_kind="",
    )
    assert seen_general and "疾病概念衛教" not in seen_general[0]


def test_official_web_item_cap_sampling_and_truncated_error() -> None:
    from src.pageindex.llm_client import LLMTruncatedError
    from src.scraper.distill_pipeline import OFFICIAL_MAX_TOKENS, distill_site_content

    conn = _init_memory_db()
    captured_sampling: list[object] = []

    def llm_with_sampling(prompt: str, *, sampling=None) -> str:
        captured_sampling.append((prompt, sampling))
        return "[]"

    distill_site_content(
        "官方衛教原文。",
        clinic_id=None,
        clinic_name="衛福部官方衛教",
        conn=conn,
        llm_call=llm_with_sampling,
        max_trees=0,
        source_url="https://www.cdc.gov.tw/a",
        category="general",
        source_kind="official_web",
    )
    assert "3 至 5 筆" in captured_sampling[0][0]
    assert "5 至 10 筆" not in captured_sampling[0][0]
    assert captured_sampling[0][1] == {
        "max_tokens": OFFICIAL_MAX_TOKENS,
        "chat_template_kwargs": {"enable_thinking": False},
    }

    # D1：單參數 mock 不得拋 TypeError
    distill_site_content(
        "官方衛教原文。",
        clinic_id=None,
        clinic_name="衛福部官方衛教",
        conn=conn,
        llm_call=lambda p: "[]",
        max_trees=0,
        source_url="https://www.cdc.gov.tw/b",
        category="general",
        source_kind="official_web",
    )

    # 模擬 LLMTruncatedError：記為 faq_llm 錯誤且不寫入
    def llm_truncated(prompt: str, *, sampling=None) -> str:
        raise LLMTruncatedError("truncated")

    res_trunc = distill_site_content(
        "官方衛教原文。",
        clinic_id=None,
        clinic_name="衛福部官方衛教",
        conn=conn,
        llm_call=llm_truncated,
        max_trees=0,
        source_url="https://www.cdc.gov.tw/c",
        category="general",
        source_kind="official_web",
    )
    assert any(e.startswith("faq_llm:") for e in res_trunc.errors)
    assert conn.execute("SELECT COUNT(*) FROM faq_cache").fetchone()[0] == 0


def test_parse_faq_items_bare_object_sequence_and_brackets_in_answer() -> None:
    from src.scraper.distill_pipeline import _parse_faq_items

    # 1. 合法陣列
    assert _parse_faq_items('[{"question":"Q1？","answer":"A1"}]') == [{"question": "Q1？", "answer": "A1"}]

    # 2. 無外層括號且答案含 [請致電診所確認]（D1）
    bare = '{"question":"Q1？","answer":"詳情[請致電診所確認]。"},{"question":"Q2？","answer":"A2"}'
    assert _parse_faq_items(bare) == [
        {"question": "Q1？", "answer": "詳情[請致電診所確認]。"},
        {"question": "Q2？", "answer": "A2"},
    ]

    # 3. 無法解析回傳 []
    assert _parse_faq_items("這不是JSON") == []


def test_official_alignment_rule_and_non_official_unchanged() -> None:
    from src.scraper.distill_pipeline import _accept_faq

    q = "什麼是急性扁桃腺炎？"
    good_a = (
        "急性扁桃腺炎是扁桃腺發炎引起的常見上呼吸道疾病，常見症狀包含喉嚨痛、吞嚥困難、發燒與倦怠。"
        "一般照護建議多休息、補充溫開水並保持口腔清潔，避免刺激性飲食。"
        "若出現持續高燒不退、呼吸困難或胸痛等情形，請立即就醫或前往急診評估。"
    )
    got_off, code_off = _accept_faq(q, good_a, "衛福部官方衛教", official=True)
    assert code_off == "ok" and got_off is not None

    # 預設 official=False 時，因缺少臨床教訓詞彙仍被 alignment 拒絕
    got_def, code_def = _accept_faq(q, good_a, "一般診所", official=False)
    assert got_def is None and code_def == "alignment"

    # 負例：相關度低（問題與答案無關），official=True 亦應拒絕
    bad_rel_a = (
        "每日規律運動與均衡飲食有助於維持心血管健康，建議每週至少進行一百五十分鐘中等強度活動。"
        "睡眠充足與適度減壓也能提升整體免疫力，維持良好生活品質。"
        "若出現持續高燒不退、呼吸困難或胸痛等情形，請立即就醫或前往急診評估。"
    )
    got_low, code_low = _accept_faq(q, bad_rel_a, "衛福部官方衛教", official=True)
    assert got_low is None and code_low == "alignment"


def test_official_web_records_parse_failures_and_general_does_not(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from src.scraper.distill_pipeline import distill_site_content

    monkeypatch.chdir(tmp_path)
    distill_site_content(
        "官方衛教原文。",
        clinic_id=None,
        clinic_name="衛福部官方衛教",
        conn=None,
        llm_call=lambda p: "這不是合法JSON輸出",
        max_trees=0,
        source_url="https://www.cdc.gov.tw/bad",
        category="general",
        source_kind="official_web",
    )
    diag_file = tmp_path / "scratch/p67_diag/parse_failures.jsonl"
    assert diag_file.exists()
    lines = diag_file.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1
    assert "empty_parse" in lines[0]

    # general 路徑不寫入
    distill_site_content(
        "一般頁面原文。",
        clinic_id=None,
        clinic_name="一般診所",
        conn=None,
        llm_call=lambda p: json.dumps({"has_procedure": False}),
        max_trees=0,
        source_url="https://example.com/bad",
        category="general",
        source_kind="",
    )
    assert len(diag_file.read_text(encoding="utf-8").splitlines()) == 1


def test_llm_truncated_error_carries_usage_and_lengths(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from src.pageindex.llm_client import LLMTruncatedError
    from src.scraper.distill_pipeline import distill_site_content

    monkeypatch.chdir(tmp_path)

    def raise_truncated(prompt: str, *, sampling=None) -> str:
        raise LLMTruncatedError(
            "本地 LLM 輸出達長度限制被截斷（finish_reason=length, usage={'completion_tokens': 4096}）",
            usage={"completion_tokens": 4096},
            completion_tokens=4096,
            content_len=0,
            reasoning_len=1234,
        )

    res = distill_site_content(
        "官方衛教原文。",
        clinic_id=None,
        clinic_name="衛福部官方衛教",
        conn=None,
        llm_call=raise_truncated,
        max_trees=0,
        source_url="https://www.cdc.gov.tw/trunc",
        category="general",
        source_kind="official_web",
    )
    assert "faq_llm:bad_response" in res.errors
    rec = json.loads((tmp_path / "scratch/p67_diag/parse_failures.jsonl").read_text(encoding="utf-8").splitlines()[0])
    assert rec["finish_reason"] == "length"
    assert rec["completion_tokens"] == 4096
    assert rec["reasoning_len"] == 1234
    assert rec["content_len"] == 0
    assert "elapsed_seconds" in rec


def test_default_llm_forwards_sampling_for_official_web(monkeypatch: pytest.MonkeyPatch) -> None:
    import src.pageindex.llm_client as llm_client
    from src.scraper.distill_pipeline import OFFICIAL_MAX_TOKENS, _default_llm, distill_site_content

    calls: list[dict] = []

    def fake_local_llm_call(prompt: str, timeout: int = 420, sampling: dict | None = None) -> str:
        calls.append({"prompt": prompt, "timeout": timeout, "sampling": sampling})
        return '[{"question": "什麼是皮秒雷射？", "answer": "皮秒雷射是一種短脈衝雷射。"}]'

    monkeypatch.setattr(llm_client, "local_llm_call", fake_local_llm_call)

    distill_site_content(
        "皮秒雷射是一種短脈衝雷射。",
        clinic_id=None,
        clinic_name="衛福部官方衛教",
        conn=None,
        llm_call=None,
        max_trees=0,
        source_url="https://ihealth.vghtc.gov.tw/media/758",
        category="general",
        source_kind="official_web",
    )
    assert len(calls) == 1
    assert calls[0]["sampling"] == {
        "max_tokens": OFFICIAL_MAX_TOKENS,
        "chat_template_kwargs": {"enable_thinking": False},
    }

    _default_llm("x")
    assert len(calls) == 2
    assert calls[1]["prompt"] == "x"
    assert calls[1]["sampling"] is None


def test_general_and_clinic_paths_call_llm_with_single_arg() -> None:
    from src.scraper.distill_pipeline import distill_site_content

    seen_calls: list[tuple[tuple, dict]] = []

    def spy_llm(*args, **kwargs) -> str:
        seen_calls.append((args, kwargs))
        if "療程" in args[0] and "JSON" in args[0] and "question" not in args[0]:
            return '{"is_procedure": true, "title": "皮秒雷射"}'
        return '[{"question": "問題？", "answer": "回答。"}]'

    distill_site_content(
        "皮秒雷射介紹內容。",
        clinic_id=None,
        clinic_name="衛福部官方衛教",
        conn=None,
        llm_call=spy_llm,
        max_trees=0,
        category="general",
        source_kind="web",
    )
    distill_site_content(
        "緻妍診所皮秒雷射介紹內容。",
        clinic_id="c1",
        clinic_name="緻妍診所",
        conn=None,
        llm_call=spy_llm,
        max_trees=0,
        category="clinic",
        source_kind="clinic_web",
    )
    assert len(seen_calls) >= 2
    for args, kwargs in seen_calls:
        assert len(args) == 1
        assert kwargs == {}
