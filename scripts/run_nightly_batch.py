#!/usr/bin/env python3
"""
夜間批次排程 CLI 命令列工具（Phase 09 BATCH-03 Task 2）。

提供夜間自動化執行 FAQ 預生成與臨床推理樹重建之主進入點。
具備正式資料庫寫入防禦、非阻塞檔案鎖互斥、唯讀 dry-run 預演與結構化日誌記錄。
"""

import argparse
import fcntl
from functools import partial
from pathlib import Path
import sqlite3
import os
import sys
from typing import Callable, Optional

# 將專案根目錄加入搜尋路徑
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.batch.run_log import RunLogger
from src.batch.runner import (
    BatchConfig,
    BatchPreflightError,
    BatchSummary,
    run_batch,
)
from src.batch.topic_sources import SeedFileError
from scripts.clinic_db_dump import export_default_dump

PROD_DB_PATH = PROJECT_ROOT / "clinic.db"
DEFAULT_SEED_PATH = PROJECT_ROOT / "data" / "batch" / "faq_seeds.json"


def resolve_log_dir(arg: Optional[str]) -> Path:
    """解析日誌目錄：未指定時依序採用環境變數 CLINICBRAIN_LOG_DIR，否則為專案根目錄下的 logs/nightly_batch。

    環境變數僅供測試隔離使用；正式環境未設定時行為不變。
    """
    if arg is None:
        override = os.environ.get("CLINICBRAIN_LOG_DIR")
        if override:
            return Path(override).resolve()
        return PROJECT_ROOT / "logs" / "nightly_batch"
    return Path(arg).resolve()


def lock_path_for(db_path: Path | str) -> Path:
    """取得資料庫專屬的非阻塞檔案鎖路徑（與資料庫位於同目錄）。"""
    resolved_db = Path(db_path).resolve()
    return resolved_db.with_name(f"{resolved_db.name}.nightly.lock")


def _positive_int(val: str) -> int:
    try:
        ival = int(val)
        if ival <= 0:
            raise ValueError()
        return ival
    except ValueError:
        raise argparse.ArgumentTypeError(f"必須為正整數: '{val}'")


def _positive_float(val: str) -> float:
    try:
        fval = float(val)
        if fval <= 0.0:
            raise ValueError()
        return fval
    except ValueError:
        raise argparse.ArgumentTypeError(f"必須為正浮點數: '{val}'")


def create_parser() -> argparse.ArgumentParser:
    """建立命令列參數解析器。"""
    parser = argparse.ArgumentParser(
        description="clinicbrain 夜間批次自動化排程 CLI 工具",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "--db",
        type=str,
        default=str(PROD_DB_PATH),
        help="目標 SQLite 資料庫路徑",
    )
    parser.add_argument(
        "--seed-file",
        type=str,
        default=str(DEFAULT_SEED_PATH),
        help="FAQ 與樹主題種子清單 JSON 檔路徑",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="預演模式：唯讀開啟資料庫，不呼叫 LLM，僅輸出規劃",
    )
    parser.add_argument(
        "--allow-prod-db",
        action="store_true",
        help="允許對正式 clinic.db 執行寫入之安全確認旗標",
    )
    parser.add_argument(
        "--skip-faq",
        action="store_true",
        help="略過 FAQ 預生成階段",
    )
    parser.add_argument(
        "--skip-trees",
        action="store_true",
        help="略過臨床推理樹重建階段",
    )
    parser.add_argument(
        "--include-pending-web-prefill",
        action="store_true",
        help="允許爬蟲提煉之 pending 推理樹 (source_type='web_upload') 進入主體預生成草稿",
    )
    parser.add_argument(
        "--skip-patient-prefill",
        action="store_true",
        help="略過 24 小時預先生成主體醫學資訊階段",
    )
    parser.add_argument(
        "--skip-video-render",
        action="store_true",
        help="略過動態解說動畫影片佇列渲染階段",
    )
    parser.add_argument(
        "--enable-video-render",
        action="store_true",
        help="顯式開啟夜間動態解說動畫影片佇列渲染階段",
    )
    parser.add_argument(
        "--video-render-limit",
        type=_positive_int,
        default=None,
        help="單次批次渲染動畫數量上限（未指定則不限制）",
    )
    parser.add_argument(
        "--enable-visual-autodraft",
        action="store_true",
        help="（相容保留，預設已開啟）啟用夜間未建立視覺資產之已核准推理樹草擬階段",
    )
    parser.add_argument(
        "--disable-visual-autodraft",
        action="store_true",
        help="關閉夜間未建立視覺資產之已核准推理樹草擬階段",
    )
    parser.add_argument(
        "--max-visual-autodraft",
        type=_positive_int,
        default=5,
        help="單次批次草擬之最大視覺資產數量上限（預設 5）",
    )
    soap_mode = parser.add_mutually_exclusive_group()
    soap_mode.add_argument(
        "--skip-soap",
        action="store_true",
        help="略過 SOAP 臨床居家照護提煉階段",
    )
    soap_mode.add_argument(
        "--soap-only",
        action="store_true",
        help="僅執行 SOAP 臨床居家照護提煉階段",
    )
    general_mode = parser.add_mutually_exclusive_group()
    general_mode.add_argument(
        "--general-only",
        action="store_true",
        help="僅執行一般醫學常識 FAQ 預生成階段",
    )
    general_mode.add_argument(
        "--skip-general",
        action="store_true",
        help="略過一般醫學常識 FAQ 主題預生成",
    )
    parser.add_argument(
        "--soap-sync-url",
        type=str,
        default=None,
        help="提煉前先從此遠端端點增量拉取 SOAP 病歷（僅 https；金鑰由環境變數 CLINICBRAIN_SOAP_SYNC_API_KEY 提供，不接受命令列傳入）",
    )
    parser.add_argument(
        "--soap-clinic-id",
        type=str,
        default="3503190424",
        help="SOAP 提煉之診所機構代碼",
    )
    parser.add_argument(
        "--soap-min-occurrences",
        type=_positive_int,
        default=2,
        help="SOAP 居家照護出現頻率門檻",
    )
    parser.add_argument(
        "--max-faq-topics",
        type=_positive_int,
        default=5,
        help="單次批次處理之最大 FAQ 主題數量上限",
    )
    parser.add_argument(
        "--max-trees",
        type=_positive_int,
        default=3,
        help="單次批次重建之最大臨床推理樹數量上限",
    )
    parser.add_argument(
        "--since-days",
        type=_positive_int,
        default=14,
        help="統計未命中關鍵字之回溯天數",
    )
    parser.add_argument(
        "--min-miss-count",
        type=_positive_int,
        default=3,
        help="熱門未命中關鍵字選題門檻次數",
    )
    parser.add_argument(
        "--max-pending",
        type=_positive_int,
        default=200,
        help="待審核 pending 總數上限（達到時跳過 FAQ 預生成保護醫師審核負擔）",
    )
    parser.add_argument(
        "--time-budget-seconds",
        type=_positive_float,
        default=3600.0,
        help="批次整體時間預算秒數（超時優雅中斷）",
    )
    parser.add_argument(
        "--llm-timeout",
        type=_positive_int,
        default=120,
        help="單次呼叫本地 LLM 之逾時秒數",
    )
    parser.add_argument(
        "--log-dir",
        type=str,
        default=None,
        help="執行日誌儲存目錄（預設為 logs/nightly_batch）",
    )
    parser.add_argument(
        "--gap-icd-json",
        type=str,
        default=None,
        help="gap 檢查用的去識別化 ICD-10 聚合清單 JSON（[{icd10, count, label}]）",
    )
    parser.add_argument(
        "--gap-trend-url",
        action="append",
        default=[],
        help="gap 檢查用的每日趨勢 RSS 網址（可重複指定；依序擷取至題數上限）",
    )
    parser.add_argument(
        "--gap-allowlist",
        type=str,
        default=None,
        help="趨勢網址的網域白名單 JSON",
    )
    parser.add_argument(
        "--gap-max-topics",
        type=_positive_int,
        default=10,
        help="gap 檢查的診斷碼題數上限（未指定 --gap-max-trend-items 時亦為總題數上限）",
    )
    parser.add_argument(
        "--gap-max-trend-items",
        type=_positive_int,
        default=None,
        help="gap 檢查的趨勢題數上限（指定時總題數為兩者相加）",
    )
    parser.add_argument(
        "--with-web-discovery",
        action="store_true",
        default=False,
        help="於夜間批次中啟用網路發現階段（預設關閉）",
    )
    parser.add_argument(
        "--web-stage-owner",
        choices=["nightly", "prefect"],
        default="nightly",
        help="網路發現階段擁有者（prefect 時夜間階段略過）",
    )
    return parser


def main(
    argv: Optional[list[str]] = None,
    *,
    llm_call: Optional[Callable[[str], str]] = None,
    health_check: Optional[Callable[[], Optional[str]]] = None,
) -> int:
    """夜間批次 CLI 主進入點。"""
    parser = create_parser()
    args = parser.parse_args(argv)

    if args.general_only and args.soap_only:
        sys.stderr.write("錯誤：旗標 --general-only 與 --soap-only 互斥，不可同時指定。\n")
        return 2

    if args.general_only and args.skip_faq:
        sys.stderr.write("錯誤：旗標 --general-only 與 --skip-faq 矛盾（general-only 僅執行 FAQ 預生成）。\n")
        return 2

    db_path = Path(args.db).resolve()
    if not db_path.exists():
        sys.stderr.write(f"錯誤：找不到指定的目標資料庫檔案：{db_path}\n")
        return 2

    seed_path = Path(args.seed_file).resolve()
    if not seed_path.exists():
        sys.stderr.write(f"錯誤：找不到指定的種子清單檔案：{seed_path}\n")
        return 2

    is_prod = (db_path == PROD_DB_PATH.resolve())
    if not args.dry_run and is_prod and not args.allow_prod_db:
        sys.stderr.write(
            "====================================================================\n"
            "【安全性拒絕】目標為正式環境 clinic.db！\n"
            "非 dry-run 批次寫入具有覆蓋或異動資料風險。若確認要於正式庫執行：\n"
            "1. 請先手動建立備份：cp clinic.db clinic.db.bak-$(date +%Y%m%d)\n"
            "2. 於命令列明確帶入 --allow-prod-db 旗標。\n"
            "建議可先以 --dry-run 預演確認預計動作。\n"
            "====================================================================\n"
        )
        return 2

    log_dir = resolve_log_dir(args.log_dir)
    logger = RunLogger(log_dir, echo=True)

    lock_fd = None
    if not args.dry_run:
        lock_file = lock_path_for(db_path)
        try:
            lock_fd = open(lock_file, "a+")
            fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except (BlockingIOError, OSError):
            logger.warning("batch_locked_skip", lock_file=str(lock_file))
            print("已有另一個夜間批次行程執行中，本次執行安全略過。")
            if lock_fd is not None:
                lock_fd.close()
            logger.close()
            return 0

    conn = None
    try:
        if args.dry_run:
            conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
        else:
            conn = sqlite3.connect(str(db_path), timeout=30)
            conn.execute("PRAGMA foreign_keys = ON;")

        prefill_llm = None
        if not args.dry_run:
            if llm_call is None or health_check is None:
                from src.pageindex.llm_client import (
                    PATIENT_COMPOSE_SAMPLING,
                    check_llm_health,
                    local_llm_call,
                )
                if llm_call is None:
                    llm_call = partial(local_llm_call, timeout=args.llm_timeout)
                if health_check is None:
                    health_check = check_llm_health
                prefill_llm = partial(
                    local_llm_call,
                    timeout=240,
                    sampling=dict(PATIENT_COMPOSE_SAMPLING),
                )
        else:
            if llm_call is None:
                llm_call = lambda p: ""
            if health_check is None:
                health_check = lambda: None

        cfg = BatchConfig(
            seed_path=seed_path,
            snapshot_dir=log_dir / "tree_snapshots",
            dry_run=args.dry_run,
            skip_faq=args.skip_faq,
            skip_trees=args.skip_trees,
            enable_soap_distill=not args.skip_soap,
            soap_clinic_id=args.soap_clinic_id,
            soap_min_occurrences=args.soap_min_occurrences,
            soap_only=args.soap_only,
            soap_sync_url=args.soap_sync_url,
            soap_sync_api_key=os.environ.get("CLINICBRAIN_SOAP_SYNC_API_KEY") or None,
            general_only=args.general_only,
            skip_general=args.skip_general,
            max_faq_topics=args.max_faq_topics,
            max_trees=args.max_trees,
            since_days=args.since_days,
            min_miss_count=args.min_miss_count,
            max_pending=args.max_pending,
            time_budget_seconds=args.time_budget_seconds,
            enable_patient_prefill=not args.skip_patient_prefill,
            include_pending_web=args.include_pending_web_prefill,
            skip_video_render=args.skip_video_render or (not args.enable_video_render),
            video_render_limit=args.video_render_limit,
            enable_visual_autodraft=not args.disable_visual_autodraft,
            max_visual_autodraft=args.max_visual_autodraft,
            enable_web_discovery=args.with_web_discovery,
            web_stage_owner=args.web_stage_owner,
            gap_icd_json_path=Path(args.gap_icd_json) if args.gap_icd_json else None,
            gap_trend_urls=tuple(args.gap_trend_url),
            gap_allowlist_path=Path(args.gap_allowlist) if args.gap_allowlist else None,
            gap_max_topics=args.gap_max_topics,
            gap_max_trend_items=args.gap_max_trend_items,
            prefill_llm_call=prefill_llm,
        )

        summary: BatchSummary = run_batch(
            conn,
            cfg,
            llm_call=llm_call,
            health_check=health_check,
            logger=logger,
        )

        print("\n==================== 批次執行摘要 ====================")
        print(f"執行狀態：{summary.status}")
        print(f"SOAP 前置同步：{summary.soap_sync_status}")
        print(f"SOAP 提煉：產出 {summary.soap_distilled_count} 筆衛教草稿 (標的疾病: {', '.join(summary.soap_conditions) or '無'})")
        print(f"一般衛教 FAQ：新增 {summary.general_generated_count} 筆，略過既有 {summary.general_skipped_count} 筆")
        print(f"FAQ 主題：規劃 {summary.faq_topics_planned} 個，處理 {summary.faq_topics_processed} 個")
        print(f"FAQ 筆數：新增 {summary.faq_inserted} 筆，剔除 {summary.faq_rejected} 筆，略過既有 {summary.faq_skipped_existing} 筆")
        print(f"推理樹：規劃 {summary.trees_planned} 棵，重建 {summary.trees_rebuilt} 棵，未變 {summary.trees_unchanged} 棵，略過 {summary.trees_skipped} 棵")
        print(f"主體預生成：新增 {summary.prefill_generated} 筆，未變刷新 {summary.prefill_refreshed} 筆，略過受保護 {summary.prefill_protected_skipped} 筆，積壓 {summary.prefill_backlog} 個")
        if summary.visual_autodraft_planned > 0 or summary.visual_autodraft_generated > 0 or summary.visual_autodraft_failed > 0:
            print(f"視覺草稿：規劃 {summary.visual_autodraft_planned} 筆，草擬 {summary.visual_autodraft_generated} 筆，失敗 {summary.visual_autodraft_failed} 筆")
        if summary.trees_overwrote_handwritten > 0:
            print(f"⚠️ 注意：共有 {summary.trees_overwrote_handwritten} 棵手寫或上傳之推理樹被重建覆蓋")
        print(f"錯誤數：{summary.errors}")
        print("======================================================")
        try:
            from datetime import date as _date
            from scripts.report_pipeline_funnel import generate_funnel_report

            _, funnel_alerts = generate_funnel_report(
                log_dir=log_dir,
                out_dir=PROJECT_ROOT / "logs" / "funnel",
                report_date=_date.today().isoformat(),
            )
            if funnel_alerts:
                logger.warning("funnel_alert", stages=funnel_alerts)
        except Exception as exc:
            logger.warning("funnel_report_failed", error_type=type(exc).__name__)
        if not args.dry_run and export_default_dump(db_path) != 0:
            return 1
        return 0

    except SeedFileError as e:
        sys.stderr.write("清單檔案結構驗證失敗：\n")
        for err in e.errors:
            sys.stderr.write(f"- {err}\n")
        return 2
    except BatchPreflightError as e:
        sys.stderr.write(f"批次前置環境檢查未通過：{e}\n")
        return 2
    except Exception as e:
        logger.error("unexpected_error", error_type=type(e).__name__)
        sys.stderr.write(f"執行夜間批次時發生未預期異常：{type(e).__name__}\n")
        return 1
    finally:
        if conn is not None:
            conn.close()
        if lock_fd is not None:
            try:
                fcntl.flock(lock_fd, fcntl.LOCK_UN)
            except OSError:
                pass
            lock_fd.close()
        logger.close()


if __name__ == "__main__":
    sys.exit(main())
