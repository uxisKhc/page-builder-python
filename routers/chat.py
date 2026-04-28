import asyncio
import json
import time
import logging
from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from database import get_db
from auth.session import get_current_member
from models.member import Member
from schemas.chat import ChatRequest
import services.page_service as page_svc
import services.gemini_service as gemini_svc
import services.gemini_usage_service as usage_svc

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api/chat")


def _sse(event: str, data: str) -> str:
    return f"event: {event}\ndata: {data}\n\n"


@router.post("/stream")
async def stream(
    request_body: ChatRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    member: Member = Depends(get_current_member),
):
    async def generator():
        start_ms = int(time.time() * 1000)
        try:
            ctx = await page_svc.build_stream_context(db, request_body, member)
            model_name = request_body.model_id or "gemini-2.5-flash"
            use_vision = bool(ctx.images)

            yield _sse("status", (
                f"이미지를 분석하여 HTML을 생성하고 있습니다... (모델: {model_name})"
                if use_vision
                else f"AI가 HTML 코드를 생성하고 있습니다... (모델: {model_name})"
            ))

            tokens = []
            complete_data = {}
            error_msg = None

            def on_token(token: str):
                tokens.append(token)

            def on_complete(html: str, token_count: int):
                complete_data["html"] = html
                complete_data["token_count"] = token_count

            await gemini_svc.stream_html(
                ctx.history, ctx.reference_text, ctx.images,
                request_body.model_id, on_token, on_complete,
            )

            # 토큰을 SSE로 전송
            for token in tokens:
                yield _sse("token", token)

            elapsed = int(time.time() * 1000) - start_ms
            saved_session_id = await page_svc.save_streamed_result(
                db, ctx, complete_data["html"], member, model_name,
                elapsed, complete_data.get("token_count", 0),
            )
            await usage_svc.increment_usage(db, request_body.model_id or model_name)

            payload = {
                "html": complete_data["html"],
                "token_count": complete_data.get("token_count", 0),
                "model_name": model_name,
                "elapsed_ms": elapsed,
                "session_id": saved_session_id or ctx.session_id or "",
            }
            yield _sse("complete", json.dumps(payload, ensure_ascii=False))

        except Exception as e:
            log.error(f"[stream] 오류: {e}", exc_info=True)
            yield _sse("error", str(e))

    return StreamingResponse(generator(), media_type="text/event-stream")


@router.post("/talk")
async def talk(
    request_body: ChatRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    member: Member = Depends(get_current_member),
):
    async def generator():
        try:
            ctx = await page_svc.build_stream_context(db, request_body, member)
            model_name = request_body.model_id or "gemini-2.5-flash"

            yield _sse("status", f"AI가 답변을 준비하고 있습니다... (모델: {model_name})")

            tokens = []
            complete_data = {}

            def on_token(token: str):
                tokens.append(token)

            def on_complete(text: str, token_count: int):
                complete_data["text"] = text
                complete_data["token_count"] = token_count

            await gemini_svc.stream_text(
                ctx.history, ctx.reference_text, ctx.images,
                request_body.model_id, on_token, on_complete,
            )

            for token in tokens:
                yield _sse("token", token)

            full_text = complete_data.get("text", "")
            await page_svc.save_text_message(
                db, ctx, request_body.message or "", full_text, member, model_name,
            )

            payload = {
                "text": full_text,
                "token_count": complete_data.get("token_count", 0),
                "model_name": model_name,
                "session_id": ctx.session_id or "",
            }
            yield _sse("complete", json.dumps(payload, ensure_ascii=False))

        except Exception as e:
            log.error(f"[talk] 오류: {e}", exc_info=True)
            yield _sse("error", str(e))

    return StreamingResponse(generator(), media_type="text/event-stream")


@router.get("/gemini-usage")
async def gemini_usage(
    db: AsyncSession = Depends(get_db),
    member: Member = Depends(get_current_member),
):
    return await usage_svc.get_today_usage(db)
