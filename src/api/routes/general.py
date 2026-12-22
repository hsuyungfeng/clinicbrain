"""一般醫療諮詢 API 路由模組。

提供 /api/v1/general/query 匿名對外端點：
- 僅支援 POST 方法，問句不進入 URL。
- 自動掛載存取日誌過濾器，確保問句與呼叫端 IP 不被 uvicorn 記錄。
- 匿名端點：不要求金鑰認證，不綁定特定診所代碼。
- 隱私防禦：自訂 AnonymousRoute 攔截驗證錯誤，回傳固定文字 422，絕不回顯問句或錯誤細節。
"""

import dataclasses
import sqlite3
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute

from ..access_log_filter import install_access_log_filter
from ..config import config
from ..dependencies import get_read_db, get_write_db
from ..models.general import GeneralConsultResponse, GeneralQueryRequest, VisualEventRequest
from .query import deep_mask_prices
from ...general.consult import consult_general
from ...general.consult_jobs import get_job_result, submit_job
from ...general.disclaimer import AI_DISCLOSURE_TEXT
from ...general.patient_clinic import resolve_patient_clinic
from ...general.patient_consult import (
    BOOKING_URL,
    default_patient_compose_llm,
    default_patient_llm,
    patient_consult,
)
from ...visual.match import get_public_video_info
from ...visual.stats import record_event

# 模組載入時自動安裝日誌過濾器（具冪等性）
install_access_log_filter()

INVALID_REQUEST_DETAIL = "請求格式不正確"
AI_DISCLOSURE_COOKIE = "cb_ai_disclosed"


def _ai_disclosure_delivered(request: Request) -> bool:
    return request.cookies.get(AI_DISCLOSURE_COOKIE) == "1"


def _mark_ai_disclosure_delivered(response: Response) -> None:
    response.set_cookie(
        AI_DISCLOSURE_COOKIE,
        "1",
        httponly=True,
        secure=config.cookie_secure,
        samesite="lax",
        path="/",
    )


class AnonymousRoute(APIRoute):
    """自訂 APIRoute 子類：封裝驗證錯誤以防止使用者輸入反射洩漏。"""

    def get_route_handler(self):
        original = super().get_route_handler()

        async def handler(request: Request) -> Response:
            try:
                return await original(request)
            except RequestValidationError:
                return JSONResponse({"detail": INVALID_REQUEST_DETAIL}, status_code=422)

        return handler


router = APIRouter(
    prefix="/api/v1/general",
    tags=["一般醫療諮詢（匿名）"],
    route_class=AnonymousRoute,
)


@router.post(
    "/query",
    response_model=GeneralConsultResponse,
    summary="一般醫療衛教諮詢（匿名對外入口）",
    description=(
        "提供公眾匿名進行一般醫療與衛教諮詢之對外入口：\n"
        "- 匿名設計：無須登入或提供金鑰，系統不記錄問句原文或提問歷史。\n"
        "- 安全傳輸：僅接受 POST 請求（問句置於請求主體，不進入 URL 與存取日誌）。\n"
        "- 醫療防禦：自動辨識急重症徵候並提供緊急就醫指示，絕不捏造診斷。\n"
        "- 法定免責：所有回覆皆附帶法定醫療免責宣告，無法取代醫師親自診察。"
    ),
)
def post_general_query(
    request: GeneralQueryRequest,
    http_request: Request,
    response: Response,
    conn: sqlite3.Connection = Depends(get_read_db),
) -> GeneralConsultResponse:
    """執行一般諮詢查詢並回傳已清洗結果。"""
    result = consult_general(conn, request.query, request.limit)
    raw_dict = dataclasses.asdict(result)
    clean_dict = deep_mask_prices(raw_dict)
    if not _ai_disclosure_delivered(http_request):
        clean_dict["ai_disclosure"] = AI_DISCLOSURE_TEXT
        _mark_ai_disclosure_delivered(response)
    return GeneralConsultResponse(**clean_dict)


@router.post(
    "/consult",
    summary="病人諮詢（先答後導；沒有資料時一般醫學說明並提供預約方式）",
    description=(
        "匿名病人諮詢：紅旗優先；已核准資料直接回答；沒有資料時由本機模型生成一般醫學說明（標示未經醫師審核），"
        "並將問題存入一般草稿佇列供醫師審核。每則回覆附預約方式連結。不收集姓名、電話或身分證。\n"
        "診所範圍由伺服器設定決定，請求中的診所欄位一律忽略。"
    ),
)
def post_general_consult(
    request: GeneralQueryRequest,
    http_request: Request,
    response: Response,
    conn: sqlite3.Connection = Depends(get_write_db),
) -> dict:
    """寫入端點（僅在無資料時寫入一般草稿，狀態 pending）。"""
    resolved_clinic = resolve_patient_clinic(conn, config.patient_clinic_id)
    result = patient_consult(
        conn,
        request.query,
        default_patient_llm,
        compose_llm_call=default_patient_compose_llm,
        clinic_id=resolved_clinic,
    )
    videos = (
        get_public_video_info(result.visual["topic_key"])
        if result.visual and result.visual.get("topic_key")
        else None
    )
    body = {
        "status": result.status,
        "message": deep_mask_prices(result.message),
        "label": result.label,
        "disclaimer": result.disclaimer,
        "booking_url": BOOKING_URL,
        "visual": deep_mask_prices(result.visual),
        "videos": videos,
        "followup_chips": list(result.followup_chips),
    }
    if not _ai_disclosure_delivered(http_request):
        body["ai_disclosure"] = AI_DISCLOSURE_TEXT
        _mark_ai_disclosure_delivered(response)
    return body


@router.post(
    "/consult/jobs",
    summary="病人非同步諮詢作業（提交問句並取得 job_id）",
    description=(
        "提供病人端送出問句並取得非同步作業票券 (job_id)：\n"
        "- 隱私保證：問句置於請求主體，不落地儲存、不進入 URL 與存取日誌。\n"
        "- 紅旗優先：急重症徵候立即同步回傳緊急指示，不建立背景作業、不呼叫模型。\n"
        "- 快速回覆：正常問句送出後立即取得不可預測之安全票券，由前端輪詢。\n"
        "- 容量保護：worker 達到 4 或作業總數達 20 時直接回傳 busy，不無限排隊。\n"
        "診所範圍由伺服器設定決定，請求中的診所欄位一律忽略。"
    ),
)
def post_general_consult_jobs(
    request: GeneralQueryRequest,
    http_request: Request,
    response: Response,
) -> dict:
    """非同步諮詢作業提交端點（不依賴資料庫 Depends，由作業層自行開啟連線）。"""
    db_path = str(config.db_path)
    result = submit_job(
        db_path,
        request.query,
        configured_clinic_id=config.patient_clinic_id,
        include_ai_disclosure=not _ai_disclosure_delivered(http_request),
    )
    if "ai_disclosure" in result:
        _mark_ai_disclosure_delivered(response)
    return result


@router.get(
    "/consult/jobs/{job_id}",
    summary="輪詢病人諮詢作業結果",
    description=(
        "輪詢非同步諮詢作業狀態與結果：\n"
        "- 純記憶體讀取：絕不連線資料庫，無 Depends 連線開銷。\n"
        "- 處理中狀態：回傳 {\"status\": \"pending\"}。\n"
        "- 讀取即刪除：完成後第一次讀取回傳完整結果並立即清除記憶體；第二次讀取或已過期回傳 404。\n"
        "- 隱私保護：不存在、格式錯誤或超過 5 分鐘 TTL 統一回傳 404 固定錯誤訊息。"
    ),
)
def get_general_consult_job_result(
    job_id: str,
    response: Response,
) -> dict:
    """純記憶體輪詢端點（無 Depends）。"""
    res = get_job_result(job_id)
    if res is None:
        raise HTTPException(status_code=404, detail="找不到結果")
    if "ai_disclosure" in res:
        _mark_ai_disclosure_delivered(response)
    return res


@router.post(
    "/visual/event",
    summary="視覺解說卡匿名事件計數（僅收 shown 與 completed）",
    description=(
        "記錄視覺解說卡之匿名展示與完播日聚合計數：\n"
        "- 嚴格白名單：僅接受 shown 與 completed 事件，且僅對已核准之主題累加。\n"
        "- 隱私與防探測：不記錄 IP、標頭或問句；無論主題是否存在或資料庫是否遷移，一律回傳固定 200。"
    ),
)
def post_general_visual_event(
    request: VisualEventRequest,
) -> dict:
    """匿名視覺解說卡事件計數端點（所有例外全吞，固定回傳 200）。"""
    record_event(config.db_path, request.topic_key, request.event)
    return {"ok": True}

