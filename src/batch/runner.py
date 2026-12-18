"""
夜間批次執行器核心模組。

串接主題來源 (topic_sources)、FAQ 預生成 (faq_generator) 與臨床推理樹重建 (tree_rebuild)，
提供具備成本防禦、失敗隔離、LLM 狀態優雅跳過與審核閘門防護的夜間批次排程流程。
注意：本模組保證不直接呼叫外部行程、不直接 import 本地 LLM 呼叫函式、不調用退出行程函式。
"""

from collections import Counter
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
import sqlite3
import time
from typing import Any, Callable, Optional

from src.batch.faq_generator import (
    TopicGenResult,
    existing_questions,
    generate_topic_faqs,
    settle_regen_flags,
    write_topic_faqs,
)
from src.batch.run_log import RunLogger, content_loggers_silenced
from src.batch.topic_sources import SelectedTopic, load_seed_file, select_topics
from src.batch.tree_rebuild import find_marked_trees
from src.batch.tree_regen_queue import propose_tree_regen, tree_regen_table_exists
from src.pageindex.faq_review import (
    count_by_status,
    has_review_status,
    regen_marked_rows,
)
from src.pageindex.llm_client import LocalLLMUnavailableError


def _utc_now() -> datetime:
    """提供標準 UTC 時間，為全專案階段 8 唯一呼叫 datetime.now 之處。"""
    return datetime.now(timezone.utc)


class BatchPreflightError(Exception):
    """批次前置檢查失敗（例如資料庫尚未遷移審核欄位）。"""


@dataclass
class BatchConfig:
    """夜間批次組態參數。"""

    seed_path: Path
    snapshot_dir: Path
    dry_run: bool = False
    skip_faq: bool = False
    skip_trees: bool = False
    enable_soap_distill: bool = True
    soap_clinic_id: str = "3503190424"
    soap_min_occurrences: int = 2
    soap_only: bool = False
    soap_sync_url: Optional[str] = None
    soap_sync_api_key: Optional[str] = field(default=None, repr=False)
    general_only: bool = False
    skip_general: bool = False
    max_faq_topics: int = 5
    max_trees: int = 3
    since_days: int = 14
    min_miss_count: int = 3
    max_pending: int = 200
    time_budget_seconds: float = 3600.0
    enable_autofill_answers: bool = True
    enable_patient_prefill: bool = True
    include_pending_web: bool = False
    prefill_seed_path: Optional[Path] = None
    now_fn: Optional[Callable[[], datetime]] = None
    prefill_llm_call: Optional[Callable[[str], str]] = None
    skip_video_render: bool = True
    video_render_limit: Optional[int] = None
    video_render_aspect: str = "landscape"
    enable_gap_check: bool = True
    gap_icd_json_path: Optional[Path] = None
    gap_trend_urls: tuple[str, ...] = ()
    gap_allowlist_path: Optional[Path] = None
    gap_max_topics: int = 10
    gap_max_trend_items: Optional[int] = None
    enable_visual_autodraft: bool = False
    max_visual_autodraft: int = 5
    visual_reserved_seconds: float = 600.0
    enable_web_discovery: bool = False
    web_stage_owner: str = "nightly"
    web_daily_slice: int = 25

    def __post_init__(self) -> None:
        # 互斥旗標防護（CLI 之外的程式化呼叫同樣適用；矛盾組合直接拒絕，不靜默擇一）
        if self.general_only and self.soap_only:
            raise ValueError("general_only 與 soap_only 互斥")
        if self.general_only and self.skip_general:
            raise ValueError("general_only 與 skip_general 互斥")
        if self.general_only and self.skip_faq:
            raise ValueError("general_only 與 skip_faq 矛盾（general_only 僅執行 FAQ 預生成）")


@dataclass
class BatchSummary:
    """夜間批次執行結果摘要。"""

    status: str = "completed"
    soap_distilled_count: int = 0
    soap_conditions: list[str] = field(default_factory=list)
    soap_sync_status: str = "skipped"
    general_generated_count: int = 0
    general_skipped_count: int = 0
    autofill_answers_count: int = 0
    faq_topics_planned: int = 0
    faq_topics_processed: int = 0
    faq_inserted: int = 0
    faq_rejected: int = 0
    faq_skipped_existing: int = 0
    faq_regen_regenerated: int = 0
    faq_regen_unchanged: int = 0
    faq_regen_failed: int = 0
    trees_planned: int = 0
    trees_rebuilt: int = 0
    trees_unchanged: int = 0
    trees_rejected: int = 0
    trees_skipped: int = 0
    trees_proposed: int = 0
    trees_already_pending: int = 0
    trees_overwrote_handwritten: int = 0
    prefill_topics_planned: int = 0
    prefill_generated: int = 0
    prefill_refreshed: int = 0
    prefill_rejected: int = 0
    prefill_rejected_warning: int = 0
    prefill_rejected_insufficient: int = 0
    prefill_protected_skipped: int = 0
    prefill_skipped_budget: int = 0
    prefill_skipped_no_title: int = 0
    prefill_backlog: int = 0
    videos_rendered: int = 0
    videos_skipped: int = 0
    videos_failed: int = 0
    gap_topics_checked: int = 0
    gap_covered: int = 0
    gap_partial: int = 0
    gap_uncovered: int = 0
    gap_inserted_pending: int = 0
    visual_autodraft_planned: int = 0
    visual_autodraft_generated: int = 0
    visual_autodraft_failed: int = 0
    errors: int = 0

    def as_dict(self) -> dict:
        return asdict(self)


@dataclass
class BatchContext:
    """批次管線共享執行上下文。"""

    conn: sqlite3.Connection
    cfg: BatchConfig
    llm_call: Callable[[str], str]
    health_check: Callable[[], Optional[str]]
    logger: RunLogger
    clock: Callable[[], float]
    start_time: float
    summary: BatchSummary = field(default_factory=BatchSummary)
    seed: Any = None
    planned_topics: list[tuple[SelectedTopic, list[str]]] = field(default_factory=list)
    gap_uncovered_topics: list[str] = field(default_factory=list)
    planned_trees: list[tuple[dict, Optional[str]]] = field(default_factory=list)
    pre_visual_budget_reached: bool = False

    def budget_exhausted(self) -> bool:
        return (self.clock() - self.start_time) >= self.cfg.time_budget_seconds

    def llm_budget_exhausted(self) -> bool:
        """前置 LLM 階段預算檢查：啟用 visual_autodraft 時保留時間窗，否則等價 budget_exhausted()。"""
        if not self.cfg.enable_visual_autodraft:
            return self.budget_exhausted()
        reserved = min(max(0.0, self.cfg.visual_reserved_seconds), self.cfg.time_budget_seconds * 0.25)
        return (self.clock() - self.start_time) >= (self.cfg.time_budget_seconds - reserved)


@dataclass(frozen=True)
class BatchStage:
    """標準化批次階段定義；回傳 True 表示已完成並應提前結束管線。"""

    name: str
    run: Callable[[BatchContext], bool]
    always_run: bool = False


def _stage_soap(ctx: BatchContext) -> bool:
    """0. SOAP 臨床居家照護衛教提煉與前置同步階段。"""
    cfg, conn, summary, logger = ctx.cfg, ctx.conn, ctx.summary, ctx.logger
    soap_stage = (cfg.enable_soap_distill or cfg.soap_only) and not cfg.general_only

    if soap_stage and cfg.soap_sync_url and not cfg.dry_run:
        try:
            from src.sync.soap_sync_runner import sync_soap_records_before_batch

            sync_res = sync_soap_records_before_batch(
                conn,
                cfg.soap_clinic_id,
                remote_url=cfg.soap_sync_url,
                api_key=cfg.soap_sync_api_key,
            )
            summary.soap_sync_status = sync_res.status
            if sync_res.status != "completed":
                summary.errors += 1
            logger.info(
                "soap_presync_done",
                status=sync_res.status,
                inserted=sync_res.inserted,
                updated=sync_res.updated,
                unchanged=sync_res.unchanged,
                skipped_unsafe=sync_res.skipped_unsafe,
            )
        except Exception as e:
            conn.rollback()
            summary.soap_sync_status = "failed"
            summary.errors += 1
            logger.error("soap_presync_failed", error_type=type(e).__name__)

    if soap_stage:
        try:
            from src.soap.distiller import distill_soap_records

            distill_res = distill_soap_records(
                conn,
                clinic_id=cfg.soap_clinic_id,
                min_occurrences=cfg.soap_min_occurrences,
                dry_run=cfg.dry_run,
            )
            summary.soap_distilled_count = distill_res.get("distilled_count", 0)
            summary.soap_conditions = distill_res.get("conditions", [])
            logger.info(
                "soap_distill_done",
                distilled_count=summary.soap_distilled_count,
                conditions=summary.soap_conditions,
                dry_run=cfg.dry_run,
            )
        except Exception as e:
            conn.rollback()
            summary.errors += 1
            logger.error("soap_distill_failed", error_type=type(e).__name__)

    if cfg.soap_only:
        logger.info("soap_only_complete", **summary.as_dict())
        return True

    ctx.seed = load_seed_file(cfg.seed_path)
    return False


def _stage_web_discovery(ctx: BatchContext) -> bool:
    """執行網路發現階段（預設關閉，需 --with-web-discovery 啟用）。"""
    from src.batch.web_discovery_stage import run_web_discovery_stage

    run_web_discovery_stage(ctx)
    # 回傳 False 表示繼續後續階段；回傳 True 會讓 run_batch 提早結束並略過 batch_summary。
    return False


def _stage_plan_faq(ctx: BatchContext) -> bool:
    """1. FAQ 規劃階段。"""
    cfg, conn, summary, logger = ctx.cfg, ctx.conn, ctx.summary, ctx.logger
    if cfg.skip_faq:
        return False

    has_review = has_review_status(conn)
    if not has_review:
        if not cfg.dry_run:
            raise BatchPreflightError(
                "資料庫尚未完成審核欄位遷移，請先執行 scripts/migrate_faq_review_status.py"
            )
        logger.warning("unmigrated_database_dry_run", reason="missing_review_status")

    pending_count = count_by_status(conn).get("pending", 0) if has_review else 0
    if pending_count >= cfg.max_pending:
        logger.warning("faq_backlog_skip", pending_count=pending_count, max_pending=cfg.max_pending)
        summary.faq_topics_planned = len(ctx.planned_topics)
        return False

    selection = select_topics(
        ctx.seed,
        conn,
        since_days=cfg.since_days,
        min_miss_count=cfg.min_miss_count,
        max_topics=None,
    )
    logger.info(
        "topic_selection_info",
        stats_available=selection.stats_available,
        unmapped_count=len(selection.unmapped_keywords),
    )
    if selection.unmapped_keywords:
        logger.info("unmapped_keywords", keywords=[kw for kw, _ in selection.unmapped_keywords[:10]])

    marked_rows = regen_marked_rows(conn) if has_review else []
    marked_keys = {(r["clinic_id"], r["topic_key"]) for r in marked_rows}
    seed_topic_map = {(t.clinic_id, t.topic_key): t for t in ctx.seed.topics}

    unmatched_marked_count = 0
    marked_selected_topics = []
    for clinic_id, topic_key in marked_keys:
        if (clinic_id, topic_key) in seed_topic_map:
            marked_selected_topics.append(
                SelectedTopic(topic=seed_topic_map[(clinic_id, topic_key)], reason="regen_marked", hot_count=0)
            )
        else:
            unmatched_marked_count += 1
    if unmatched_marked_count > 0:
        logger.warning("unmatched_regen_marked_topics", count=unmatched_marked_count)

    seen_topic_idents = set()
    all_candidate_topics = []
    for st in (*marked_selected_topics, *selection.topics):
        ident = (st.topic.clinic_id, st.topic.topic_key)
        if ident not in seen_topic_idents:
            seen_topic_idents.add(ident)
            all_candidate_topics.append(st)

    if cfg.general_only:
        all_candidate_topics = [st for st in all_candidate_topics if st.topic.category == "general"]
    elif cfg.skip_general:
        all_candidate_topics = [st for st in all_candidate_topics if st.topic.category != "general"]

    cache_misses = list(selection.unmapped_keywords or []) if cfg.enable_web_discovery else []
    gap_uncovered: list[str] = []
    if cfg.enable_gap_check or getattr(ctx, "gap_uncovered_topics", None):
        import json as _json

        gap_uncovered = list(getattr(ctx, "gap_uncovered_topics", []) or [])
        if not gap_uncovered and cfg.snapshot_dir:
            gap_file = Path(cfg.snapshot_dir) / "gap_uncovered_topics.json"
            if gap_file.is_file():
                try:
                    loaded = _json.loads(gap_file.read_text(encoding="utf-8"))
                    if isinstance(loaded, list):
                        gap_uncovered = [str(x) for x in loaded if x]
                except Exception:
                    gap_uncovered = []

    if cache_misses or gap_uncovered:
        from src.batch.topic_sources import SeedTopic
        from src.batch.patient_prefill_plan import merge_topic_sources

        merged_keys = merge_topic_sources(
            cache_misses,
            gap_uncovered,
            max_topics=cfg.max_faq_topics,
        )
        existing_keys = {st.topic.topic_key for st in all_candidate_topics}
        for mk in merged_keys:
            if mk in existing_keys:
                continue
            existing_keys.add(mk)
            all_candidate_topics.append(
                SelectedTopic(
                    topic=SeedTopic(
                        clinic_id=None,
                        topic_key=mk,
                        category="general",
                        title=mk,
                        keywords=[mk],
                        always=False,
                        tree_doc_id=None,
                        questions=[f"請問{mk}的適應症、流程與注意事項為何？"],
                    ),
                    reason="demand_merged",
                    hot_count=0,
                )
            )
        all_candidate_topics = all_candidate_topics[: cfg.max_faq_topics]

    for st in all_candidate_topics:
        topic = st.topic
        existing = existing_questions(conn, topic.clinic_id, topic.topic_key, exclude_regen_marked=True)
        pending_q = [q for q in topic.questions if q.strip() not in existing]
        if topic.category == "general":
            summary.general_skipped_count += len(topic.questions) - len(pending_q)
        if not pending_q:
            continue
        ctx.planned_topics.append((st, pending_q))
        logger.info(
            "faq_plan",
            topic_key=topic.topic_key,
            reason=st.reason,
            pending_questions_count=len(pending_q),
        )
        if len(ctx.planned_topics) >= cfg.max_faq_topics:
            break

    summary.faq_topics_planned = len(ctx.planned_topics)
    return False


def _stage_plan_trees(ctx: BatchContext) -> bool:
    """2. 樹重建規劃階段。"""
    cfg, conn, summary, logger = ctx.cfg, ctx.conn, ctx.summary, ctx.logger
    if cfg.skip_trees or cfg.general_only:
        return False
    marked_trees = find_marked_trees(conn, limit=cfg.max_trees)
    summary.trees_planned = len(marked_trees)
    for tree_info in marked_trees:
        doc_id = tree_info["doc_id"]
        proc_name = ctx.seed.tree_procedure_names.get(doc_id)
        logger.info("tree_plan", doc_id=doc_id, has_procedure_name=proc_name is not None)
        ctx.planned_trees.append((tree_info, proc_name))
    return False


def _stage_dry_run_check(ctx: BatchContext) -> bool:
    """3. Dry-Run 判定階段。"""
    cfg, summary, logger = ctx.cfg, ctx.summary, ctx.logger
    if not cfg.dry_run:
        return False
    if cfg.enable_patient_prefill and not cfg.soap_only and not cfg.general_only:
        from src.batch.patient_prefill import run_prefill_stage

        effective_now = (cfg.now_fn or _utc_now)()
        prefill_seed = cfg.prefill_seed_path or cfg.seed_path
        prefill_res = run_prefill_stage(
            ctx.conn,
            cfg,
            ctx.llm_call,
            now=effective_now,
            clock=ctx.clock,
            logger=logger,
            seed_path=prefill_seed,
            start_time=ctx.start_time,
        )
        summary.prefill_topics_planned = prefill_res.topics_planned
        summary.prefill_backlog = prefill_res.backlog
        summary.prefill_skipped_no_title = prefill_res.skipped_no_title
        summary.prefill_protected_skipped = prefill_res.protected_skipped

    logger.info("dry_run_done", llm_status="dry-run 未檢查")
    summary.status = "dry_run"
    logger.info("batch_summary", **summary.as_dict())
    return True


def _stage_health_check(ctx: BatchContext) -> bool:
    """4. 非 dry-run：LLM 健康檢查。"""
    try:
        ctx.health_check()
        return False
    except LocalLLMUnavailableError as e:
        ctx.logger.warning("llm_unavailable", error_type=type(e).__name__)
        ctx.summary.status = "llm_unavailable"
        ctx.logger.info("batch_summary", **ctx.summary.as_dict())
        return True


def _stage_generate_faq(ctx: BatchContext) -> bool:
    """5. FAQ 生成與寫入階段。"""
    cfg, conn, summary, logger = ctx.cfg, ctx.conn, ctx.summary, ctx.logger
    if cfg.skip_faq or ctx.pre_visual_budget_reached:
        return False

    for st, _ in ctx.planned_topics:
        if ctx.llm_budget_exhausted():
            if ctx.budget_exhausted():
                logger.warning("budget_exhausted", stage="faq", topic_key=st.topic.topic_key)
                summary.status = "budget_exhausted"
                logger.info("batch_summary", **summary.as_dict())
                return True
            ctx.pre_visual_budget_reached = True
            logger.info("llm_budget_reserved_for_visual", stage="faq", topic_key=st.topic.topic_key)
            return False

        topic = st.topic
        try:
            gen_res = generate_topic_faqs(conn, topic, ctx.llm_call)
            ins, upd, _unc = write_topic_faqs(conn, gen_res.valid)
            summary.faq_topics_processed += 1
            summary.faq_inserted += ins
            summary.faq_rejected += len(gen_res.rejected)
            summary.faq_skipped_existing += gen_res.skipped_existing

            if topic.category == "general":
                summary.general_generated_count += ins + upd

            settle_details: dict = {}
            settle = settle_regen_flags(conn, topic, gen_res, details=settle_details)
            summary.faq_regen_regenerated += settle["regenerated"]
            summary.faq_regen_unchanged += settle["unchanged"]
            summary.faq_regen_failed += settle["failed"]

            reason_counts = dict(Counter(rej.get("code", "other") for rej in gen_res.rejected))
            logger.info(
                "faq_topic_done",
                topic_key=topic.topic_key,
                inserted=ins,
                rejected_count=len(gen_res.rejected),
                rejected_reasons=reason_counts,
                skipped_existing=gen_res.skipped_existing,
                faq_regen_regenerated=settle["regenerated"],
                faq_regen_unchanged=settle["unchanged"],
                faq_regen_failed=settle["failed"],
                faq_regen_unchanged_ids=settle_details.get("unchanged_ids", []),
                faq_regen_failed_ids=settle_details.get("failed_ids", []),
            )
        except LocalLLMUnavailableError as e:
            logger.warning("llm_unavailable", error_type=type(e).__name__, topic_key=topic.topic_key)
            summary.status = "llm_unavailable"
            logger.info("batch_summary", **summary.as_dict())
            return True
        except Exception as e:
            summary.errors += 1
            logger.error("faq_topic_failed", topic_key=topic.topic_key, error_type=type(e).__name__)
            try:
                marked_for_this_topic = [
                    r["question"]
                    for r in regen_marked_rows(conn)
                    if r["clinic_id"] == topic.clinic_id and r["topic_key"] == topic.topic_key
                ]
                if marked_for_this_topic:
                    dummy_res = TopicGenResult(
                        topic_key=topic.topic_key,
                        requested=len(topic.questions),
                        skipped_existing=0,
                        valid=[],
                        rejected=[],
                        regen_questions=marked_for_this_topic,
                    )
                    settle = settle_regen_flags(conn, topic, dummy_res)
                    summary.faq_regen_failed += settle["failed"]
            except Exception:
                pass
    return False


def _stage_rebuild_trees(ctx: BatchContext) -> bool:
    """6. 樹重建階段。"""
    cfg, conn, summary, logger = ctx.cfg, ctx.conn, ctx.summary, ctx.logger
    if cfg.skip_trees:
        return False

    for tree_info, proc_name in ctx.planned_trees:
        doc_id = tree_info["doc_id"]
        if not proc_name:
            summary.trees_skipped += 1
            logger.info("tree_skipped", doc_id=doc_id, reason="missing_procedure_name")
            continue

        if not tree_regen_table_exists(conn):
            # 夜間批次不自行建表；遷移未經確認執行前，樹重建階段整段略過。
            summary.errors += 1
            logger.error("tree_regen_table_missing", hint="run scripts/migrate_tree_regen_proposals.py after confirmation")
            return False

        if ctx.pre_visual_budget_reached:
            return False
        if ctx.llm_budget_exhausted():
            if ctx.budget_exhausted():
                logger.warning("budget_exhausted", stage="trees", doc_id=doc_id)
                summary.status = "budget_exhausted"
                logger.info("batch_summary", **summary.as_dict())
                return True
            ctx.pre_visual_budget_reached = True
            logger.info("llm_budget_reserved_for_visual", stage="trees", doc_id=doc_id)
            return False

        # Phase 70：所有待重建的樹只產生候選稿，醫師核准後才更新 live（見 tree_regen_queue）。
        try:
            res = propose_tree_regen(conn, doc_id, proc_name, ctx.llm_call)
            if res.status == "proposed":
                summary.trees_proposed += 1
            elif res.status == "already_pending":
                summary.trees_already_pending += 1
            elif res.status == "unchanged":
                summary.trees_unchanged += 1
            elif res.status == "rejected":
                summary.trees_rejected += 1
            elif res.status == "skipped":
                summary.trees_skipped += 1
            elif res.status == "error":
                summary.errors += 1

            logger.info(
                "tree_done",
                doc_id=doc_id,
                status=res.status,
                reason=res.reason,
                proposal_id=res.proposal_id,
            )
        except LocalLLMUnavailableError as e:
            logger.warning("llm_unavailable", error_type=type(e).__name__, doc_id=doc_id)
            summary.status = "llm_unavailable"
            logger.info("batch_summary", **summary.as_dict())
            return True
        except Exception as e:
            summary.errors += 1
            logger.error("tree_failed", doc_id=doc_id, error_type=type(e).__name__)
    return False


def _stage_autofill_answers(ctx: BatchContext) -> bool:
    """7. 自動補齊待審答案階段。"""
    cfg, conn, summary, logger = ctx.cfg, ctx.conn, ctx.summary, ctx.logger
    if not (cfg.enable_autofill_answers and not cfg.soap_only and not cfg.dry_run):
        return False

    from ..pageindex.answer_generator import GenerationError, generate_answer_for_faq
    from ..pageindex.batch_answer_job import get_pending_unanswered_ids

    if ctx.pre_visual_budget_reached:
        return False

    for u_id in get_pending_unanswered_ids(conn, limit=cfg.max_pending):
        if ctx.llm_budget_exhausted():
            if ctx.budget_exhausted():
                logger.warning("budget_exhausted", stage="autofill", faq_id=u_id)
                summary.status = "budget_exhausted"
                logger.info("batch_summary", **summary.as_dict())
                return True
            ctx.pre_visual_budget_reached = True
            logger.info("llm_budget_reserved_for_visual", stage="autofill", faq_id=u_id)
            return False
        try:
            generate_answer_for_faq(conn, u_id, ctx.llm_call)
            summary.autofill_answers_count += 1
            logger.info("autofill_faq_done", faq_id=u_id)
        except LocalLLMUnavailableError as e:
            logger.warning("llm_unavailable", error_type=type(e).__name__, faq_id=u_id)
            summary.status = "llm_unavailable"
            logger.info("batch_summary", **summary.as_dict())
            return True
        except GenerationError as ge:
            logger.info("autofill_faq_skipped", faq_id=u_id, reason=str(ge))
        except Exception as e:
            summary.errors += 1
            logger.warning("autofill_faq_failed", faq_id=u_id, error=str(e))
    return False


def _stage_patient_prefill(ctx: BatchContext) -> bool:
    """8. 24 小時預先生成主體醫學資訊階段。"""
    cfg, summary, logger = ctx.cfg, ctx.summary, ctx.logger
    if not (cfg.enable_patient_prefill and not cfg.soap_only and not cfg.general_only):
        return False

    from src.batch.patient_prefill import run_prefill_stage

    effective_now = (cfg.now_fn or _utc_now)()
    effective_prefill_llm = cfg.prefill_llm_call or ctx.llm_call
    prefill_seed = cfg.prefill_seed_path or cfg.seed_path

    prefill_res = run_prefill_stage(
        ctx.conn,
        cfg,
        effective_prefill_llm,
        now=effective_now,
        clock=ctx.clock,
        logger=logger,
        seed_path=prefill_seed,
        start_time=ctx.start_time,
    )

    summary.prefill_topics_planned = prefill_res.topics_planned
    summary.prefill_generated = prefill_res.generated
    summary.prefill_refreshed = prefill_res.refreshed_unchanged
    summary.prefill_rejected = prefill_res.rejected
    summary.prefill_rejected_warning = prefill_res.rejected_warning
    summary.prefill_rejected_insufficient = prefill_res.rejected_insufficient
    summary.prefill_protected_skipped = prefill_res.protected_skipped
    summary.prefill_skipped_budget = prefill_res.skipped_budget
    summary.prefill_skipped_no_title = prefill_res.skipped_no_title
    summary.prefill_backlog = prefill_res.backlog
    summary.errors += prefill_res.errors

    if prefill_res.status == "budget_exhausted" and cfg.enable_visual_autodraft and not ctx.budget_exhausted():
        ctx.pre_visual_budget_reached = True
        logger.info("llm_budget_reserved_for_visual", stage="patient_prefill")
        return False
    if prefill_res.status in ("llm_unavailable", "budget_exhausted"):
        summary.status = prefill_res.status
        logger.info("batch_summary", **summary.as_dict())
        return True
    return False


def _stage_visual_autodraft(ctx: BatchContext) -> bool:
    """8.5. 夜間動畫視覺解說卡草擬階段。"""
    cfg, conn, summary, logger = ctx.cfg, ctx.conn, ctx.summary, ctx.logger
    if not cfg.enable_visual_autodraft or cfg.soap_only or cfg.general_only or cfg.dry_run:
        return False

    from src.visual.autodraft import autodraft_tree_to_pending, find_trees_missing_visual_assets

    missing_trees = find_trees_missing_visual_assets(conn, limit=cfg.max_visual_autodraft)
    summary.visual_autodraft_planned = len(missing_trees)

    for tree in missing_trees:
        doc_id = tree.get("doc_id")
        if ctx.budget_exhausted():
            logger.warning("budget_exhausted", stage="visual_autodraft", doc_id=doc_id)
            summary.status = "budget_exhausted"
            logger.info("batch_summary", **summary.as_dict())
            return True

        try:
            res = autodraft_tree_to_pending(conn, tree, ctx.llm_call)
        except LocalLLMUnavailableError as e:
            summary.visual_autodraft_failed += 1
            logger.warning("llm_unavailable", stage="visual_autodraft", error_type=type(e).__name__, doc_id=doc_id)
            summary.status = "llm_unavailable"
            logger.info("batch_summary", **summary.as_dict())
            return True
        except Exception as e:
            summary.visual_autodraft_failed += 1
            summary.errors += 1
            logger.error("visual_autodraft_failed", doc_id=doc_id, error=str(e))
            continue

        status = res.get("status")
        code = res.get("code")

        if code == "llm_unavailable":
            summary.visual_autodraft_failed += 1
            logger.warning("llm_unavailable", stage="visual_autodraft", doc_id=doc_id)
            summary.status = "llm_unavailable"
            logger.info("batch_summary", **summary.as_dict())
            return True

        if status == "ok":
            summary.visual_autodraft_generated += 1
            logger.info("visual_autodraft_done", doc_id=doc_id, topic_key=res.get("topic_key"))
        elif status == "skipped":
            logger.info("visual_autodraft_skipped", doc_id=doc_id, code=code)
        else:
            summary.visual_autodraft_failed += 1
            logger.warning("visual_autodraft_failed", doc_id=doc_id, code=code)

    return False


def _stage_video_render(ctx: BatchContext) -> bool:
    """9. 動態醫學解說動畫影片佇列渲染階段。"""
    cfg, summary, logger = ctx.cfg, ctx.summary, ctx.logger
    if cfg.skip_video_render or cfg.soap_only or cfg.general_only or cfg.dry_run:
        return False

    try:
        from src.visual.video_queue import batch_render_queue

        v_res = batch_render_queue(
            ctx.conn,
            limit=cfg.video_render_limit,
            aspect=cfg.video_render_aspect,
            force=False,
        )
        summary.videos_rendered = v_res.get("rendered", 0)
        summary.videos_skipped = v_res.get("skipped", 0)
        summary.videos_failed = v_res.get("failed", 0)
        logger.info(
            "video_render_stage_completed",
            rendered=summary.videos_rendered,
            skipped=summary.videos_skipped,
            failed=summary.videos_failed,
        )
    except Exception as e:
        summary.videos_failed += 1
        logger.warning("video_render_stage_failed", error=str(e))
    return False


def _stage_gap_check(ctx: BatchContext) -> bool:
    """7.5. 高頻診斷碼與每日趨勢衛教覆蓋率檢查階段（寫入 pending 待審）。"""
    cfg, summary, logger = ctx.cfg, ctx.summary, ctx.logger
    if not cfg.enable_gap_check or cfg.soap_only or cfg.skip_faq or cfg.dry_run:
        return False

    try:
        import json as _json
        from src.batch.gap_checker import run_gap_check

        agg_data = None
        if cfg.gap_icd_json_path and Path(cfg.gap_icd_json_path).is_file():
            agg_data = _json.loads(Path(cfg.gap_icd_json_path).read_text(encoding="utf-8"))

        g_rep = run_gap_check(
            ctx.conn,
            clinic_id=cfg.soap_clinic_id,
            aggregated_icd10=agg_data,
            trend_urls=cfg.gap_trend_urls,
            allowlist_path=cfg.gap_allowlist_path,
            llm_call=None,
            dry_run=False,
            max_topics=cfg.gap_max_topics,
            max_trend_items=cfg.gap_max_trend_items,
        )
        summary.gap_topics_checked = g_rep.total_topics
        summary.gap_covered = g_rep.covered
        summary.gap_partial = g_rep.partial
        summary.gap_uncovered = g_rep.uncovered
        summary.gap_inserted_pending = g_rep.inserted_pending
        ctx.gap_uncovered_topics = list(getattr(g_rep, "uncovered_topics", []) or [])
        if cfg.snapshot_dir:
            snap_dir = Path(cfg.snapshot_dir)
            snap_dir.mkdir(parents=True, exist_ok=True)
            (snap_dir / "gap_uncovered_topics.json").write_text(
                _json.dumps(ctx.gap_uncovered_topics, ensure_ascii=False),
                encoding="utf-8",
            )
        logger.info(
            "gap_check_stage_completed",
            checked=summary.gap_topics_checked,
            covered=summary.gap_covered,
            partial=summary.gap_partial,
            uncovered=summary.gap_uncovered,
            inserted_pending=summary.gap_inserted_pending,
        )
    except Exception as e:
        summary.errors += 1
        logger.warning("gap_check_stage_failed", error=str(e))
    return False


_BATCH_STAGES: tuple[BatchStage, ...] = (
    BatchStage("soap", _stage_soap),
    BatchStage("web_discovery", _stage_web_discovery),
    BatchStage("gap_check", _stage_gap_check),
    BatchStage("plan_faq", _stage_plan_faq),
    BatchStage("plan_trees", _stage_plan_trees),
    BatchStage("dry_run_check", _stage_dry_run_check),
    BatchStage("health_check", _stage_health_check),
    BatchStage("generate_faq", _stage_generate_faq),
    BatchStage("rebuild_trees", _stage_rebuild_trees),
    BatchStage("autofill_answers", _stage_autofill_answers),
    BatchStage("patient_prefill", _stage_patient_prefill),
    BatchStage("visual_autodraft", _stage_visual_autodraft),
    BatchStage("video_render", _stage_video_render, always_run=True),
)


def run_batch(
    conn: sqlite3.Connection,
    cfg: BatchConfig,
    *,
    llm_call: Callable[[str], str],
    health_check: Callable[[], Optional[str]],
    logger: RunLogger,
    clock: Callable[[], float] = time.monotonic,
) -> BatchSummary:
    """執行完整夜間批次流程。"""
    ctx = BatchContext(
        conn=conn,
        cfg=cfg,
        llm_call=llm_call,
        health_check=health_check,
        logger=logger,
        clock=clock,
        start_time=clock(),
    )

    with content_loggers_silenced():
        logger.info(
            "batch_start",
            dry_run=cfg.dry_run,
            skip_faq=cfg.skip_faq,
            skip_trees=cfg.skip_trees,
            enable_soap_distill=cfg.enable_soap_distill,
            soap_only=cfg.soap_only,
            max_faq_topics=cfg.max_faq_topics,
            max_trees=cfg.max_trees,
            max_pending=cfg.max_pending,
            time_budget_seconds=cfg.time_budget_seconds,
        )

        early_exit = False
        for stage in _BATCH_STAGES:
            if early_exit and not stage.always_run:
                continue
            if stage.run(ctx):
                early_exit = True

        if early_exit:
            return ctx.summary

        ctx.summary.status = "completed"
        logger.info("batch_summary", **ctx.summary.as_dict())
        return ctx.summary
