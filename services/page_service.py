import uuid
import json
import re
import logging
from dataclasses import dataclass, field
from typing import List, Dict, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from models.html_page import HtmlPage
from models.chat_message import ChatMessage
from models.member import Member
from schemas.page import PageDto
from services.file_parse_service import collect_reference, ReferenceData
from schemas.chat import ChatRequest

log = logging.getLogger(__name__)


@dataclass
class StreamContext:
    history: List[Dict]
    reference_text: Optional[str]
    images: Optional[List[str]]
    new_images: List[str]
    session_id: Optional[str]
    page_id: Optional[int]


async def build_stream_context(db: AsyncSession, request: ChatRequest, member: Member) -> StreamContext:
    ref: ReferenceData = await collect_reference(db, request.file_ids, member)
    history = []
    session_id = request.session_id
    page_id = request.page_id
    new_images = list(request.images or [])
    page_ref_images = []

    if page_id:
        result = await db.execute(
            select(HtmlPage).where(HtmlPage.id == page_id, HtmlPage.member_id == member.id)
        )
        page = result.scalar_one_or_none()
        if not page:
            raise ValueError("페이지를 찾을 수 없습니다.")

        msgs_result = await db.execute(
            select(ChatMessage)
            .where(ChatMessage.html_page_id == page_id)
            .order_by(ChatMessage.created_at)
        )
        all_msgs = msgs_result.scalars().all()
        text_msgs = [m for m in all_msgs if m.msg_type != "HTML"]
        start = max(0, len(text_msgs) - 8)
        for m in text_msgs[start:]:
            history.append({"role": m.role.lower(), "content": m.content})

        if page.html_content and page.html_content.strip() and page.html_content != "<!-- 빈 페이지 -->":
            preview = page.html_content[:3000]
            if len(page.html_content) > 3000:
                preview += "\n<!-- ... (이하 생략) -->"
            history.append({"role": "assistant", "content": preview})

        page_ref_images = _parse_ref_images(page.reference_images)
    else:
        if not session_id:
            session_id = str(uuid.uuid4())
        msgs_result = await db.execute(
            select(ChatMessage)
            .where(ChatMessage.session_id == session_id)
            .order_by(ChatMessage.created_at)
        )
        for m in msgs_result.scalars().all():
            if m.msg_type != "HTML":
                history.append({"role": m.role.lower(), "content": m.content})

    user_message = request.message or "[이전 대화와 첨부 이미지를 바탕으로 HTML을 다시 생성해주세요]"

    # 프로젝트 컨텍스트 추가
    ref_text = ref.text
    if page_id:
        result = await db.execute(select(HtmlPage).where(HtmlPage.id == page_id))
        pg = result.scalar_one_or_none()
        if pg and pg.project_id:
            from models.project import Project
            proj_result = await db.execute(select(Project).where(Project.id == pg.project_id))
            proj = proj_result.scalar_one_or_none()
            if proj:
                if proj.design_tokens:
                    token_note = _build_design_token_note(proj.design_tokens)
                    if token_note:
                        ref_text = (ref_text or "") + token_note
                pages = proj.pages
                if pages and len(pages) > 1:
                    sb = ["\n\n=== 프로젝트 페이지 목록 (페이지 간 링크 생성 시 사용) ==="]
                    for p in pages:
                        name = p.page_name or p.title or "페이지"
                        line = f"- {name}: /page/{p.uuid}"
                        if p.id == page_id:
                            line += " ← 현재 페이지"
                        sb.append(line)
                    sb.append('다른 페이지 링크: <a href="/page/{UUID}">링크텍스트</a>')
                    ref_text = (ref_text or "") + "\n".join(sb)

    if request.design_system_context:
        ds_note = (
            "\n\n=== UI/UX 디자인 시스템 (반드시 준수) ===\n"
            + request.design_system_context
            + "\n위 디자인 시스템을 Bootstrap CSS로 구현하세요. Tailwind 대신 Bootstrap 사용.\n"
        )
        ref_text = (ref_text or "") + ds_note

    history.append({"role": "user", "content": user_message})

    all_images = list(ref.images or []) + new_images

    return StreamContext(
        history=history,
        reference_text=ref_text,
        images=all_images if all_images else None,
        new_images=new_images,
        session_id=session_id,
        page_id=page_id,
    )


async def save_streamed_result(
    db: AsyncSession,
    ctx: StreamContext,
    generated_html: str,
    member: Member,
    model_name: str,
    elapsed_ms: int,
    token_count: int,
) -> Optional[str]:
    user_msg = ctx.history[-1]["content"]

    if ctx.page_id:
        result = await db.execute(
            select(HtmlPage).where(HtmlPage.id == ctx.page_id, HtmlPage.member_id == member.id)
        )
        page = result.scalar_one_or_none()
        if not page:
            raise ValueError("페이지를 찾을 수 없습니다.")
        page.html_content = generated_html

        if ctx.new_images:
            existing = _parse_ref_images(page.reference_images)
            existing.extend(ctx.new_images)
            page.reference_images = json.dumps(existing)

        user_req = user_msg[:300] + "..." if len(user_msg) > 300 else user_msg
        meta = {
            "model": model_name,
            "user_request": user_req,
            "ai_concept": _extract_concept_comment(generated_html),
            "token_count": token_count,
            "elapsed_ms": elapsed_ms,
            "generated_at": __import__("datetime").datetime.utcnow().isoformat(),
            "has_images": bool(ctx.new_images),
        }
        page.generation_meta = json.dumps(meta, ensure_ascii=False)
        await db.commit()

        await _save_message(db, None, page.id, "user", user_msg, "TEXT")
        await _save_message(db, None, page.id, "assistant", generated_html, "HTML",
                            model_name, elapsed_ms, token_count)
        return None
    else:
        await _save_message(db, ctx.session_id, None, "user", user_msg, "TEXT")
        await _save_message(db, ctx.session_id, None, "assistant", generated_html, "HTML",
                            model_name, elapsed_ms, token_count)
        return ctx.session_id


async def save_text_message(
    db: AsyncSession, ctx: StreamContext, user_msg: str, ai_text: str,
    member: Member, model_name: str,
):
    is_html = ai_text and ("<!DOCTYPE html" in ai_text or "<html" in ai_text.lower())
    msg_type = "HTML" if is_html else "TEXT"
    if ctx.page_id:
        await _save_message(db, None, ctx.page_id, "user", user_msg, "TEXT")
        await _save_message(db, None, ctx.page_id, "assistant", ai_text, msg_type, model_name)
    else:
        await _save_message(db, ctx.session_id, None, "user", user_msg, "TEXT")
        await _save_message(db, ctx.session_id, None, "assistant", ai_text, msg_type, model_name)


async def save_page(
    db: AsyncSession, session_id: Optional[str], title: Optional[str],
    description: Optional[str], html_content: Optional[str], member: Member,
) -> PageDto:
    page = HtmlPage(
        member_id=member.id,
        title=title or "제목 없음",
        description=description,
        html_content=html_content,
    )
    db.add(page)
    await db.flush()

    if session_id:
        msgs_result = await db.execute(
            select(ChatMessage).where(ChatMessage.session_id == session_id)
            .order_by(ChatMessage.created_at)
        )
        for msg in msgs_result.scalars().all():
            msg.html_page_id = page.id
            msg.session_id = None
    await db.commit()
    await db.refresh(page)
    return PageDto.from_orm(page)


async def get_my_pages(db: AsyncSession, member: Member) -> List[PageDto]:
    result = await db.execute(
        select(HtmlPage)
        .where(HtmlPage.member_id == member.id)
        .order_by(HtmlPage.created_at.desc())
    )
    return [PageDto.from_orm(p) for p in result.scalars().all()]


async def get_my_page(db: AsyncSession, page_id: int, member: Member) -> PageDto:
    result = await db.execute(
        select(HtmlPage).where(HtmlPage.id == page_id, HtmlPage.member_id == member.id)
    )
    page = result.scalar_one_or_none()
    if not page:
        raise ValueError("페이지를 찾을 수 없습니다.")
    return PageDto.from_orm(page)


async def get_public_page(db: AsyncSession, page_uuid: str) -> HtmlPage:
    result = await db.execute(select(HtmlPage).where(HtmlPage.uuid == page_uuid))
    page = result.scalar_one_or_none()
    if not page:
        raise ValueError("페이지를 찾을 수 없습니다.")
    return page


async def update_html_content(db: AsyncSession, page_id: int, html_content: str,
                               generation_meta: Optional[str], member: Member):
    result = await db.execute(
        select(HtmlPage).where(HtmlPage.id == page_id, HtmlPage.member_id == member.id)
    )
    page = result.scalar_one_or_none()
    if not page:
        raise ValueError("페이지를 찾을 수 없습니다.")
    page.html_content = html_content
    if generation_meta:
        page.generation_meta = generation_meta
    await db.commit()


async def update_page_meta(db: AsyncSession, page_id: int, title: Optional[str],
                            description: Optional[str], member: Member) -> PageDto:
    result = await db.execute(
        select(HtmlPage).where(HtmlPage.id == page_id, HtmlPage.member_id == member.id)
    )
    page = result.scalar_one_or_none()
    if not page:
        raise ValueError("페이지를 찾을 수 없습니다.")
    page.title = title
    page.description = description
    await db.commit()
    await db.refresh(page)
    return PageDto.from_orm(page)


async def delete_page(db: AsyncSession, page_id: int, member: Member):
    result = await db.execute(
        select(HtmlPage).where(HtmlPage.id == page_id, HtmlPage.member_id == member.id)
    )
    page = result.scalar_one_or_none()
    if not page:
        raise ValueError("페이지를 찾을 수 없습니다.")
    await db.delete(page)
    await db.commit()


async def get_chat_history(db: AsyncSession, page_id: int, member: Member) -> List[Dict]:
    result = await db.execute(
        select(HtmlPage).where(HtmlPage.id == page_id, HtmlPage.member_id == member.id)
    )
    if not result.scalar_one_or_none():
        raise ValueError("페이지를 찾을 수 없습니다.")
    msgs = await db.execute(
        select(ChatMessage).where(ChatMessage.html_page_id == page_id)
        .order_by(ChatMessage.created_at)
    )
    return [_to_history_map(m) for m in msgs.scalars().all()]


async def get_session_chat_history(db: AsyncSession, session_id: str) -> List[Dict]:
    msgs = await db.execute(
        select(ChatMessage).where(ChatMessage.session_id == session_id)
        .order_by(ChatMessage.created_at)
    )
    return [_to_history_map(m) for m in msgs.scalars().all()]


async def get_version_list(db: AsyncSession, page_id: int, member: Member) -> List[Dict]:
    result = await db.execute(
        select(HtmlPage).where(HtmlPage.id == page_id, HtmlPage.member_id == member.id)
    )
    page = result.scalar_one_or_none()
    if not page:
        raise ValueError("페이지를 찾을 수 없습니다.")
    msgs = await db.execute(
        select(ChatMessage).where(ChatMessage.html_page_id == page_id)
        .order_by(ChatMessage.created_at)
    )
    versions = []
    v_num = 0
    for m in msgs.scalars().all():
        if m.role.lower() == "assistant" and m.msg_type != "TEXT":
            v_num += 1
            versions.append({
                "id": m.id, "version_num": v_num,
                "created_at": m.created_at.isoformat() if m.created_at else "",
                "model_name": m.model_name, "elapsed_ms": m.elapsed_ms,
                "token_count": m.token_count,
            })
    versions.reverse()
    if not versions and page.html_content and page.html_content.strip() != "<!-- 빈 페이지 -->":
        versions.append({
            "id": -1, "version_num": 1,
            "created_at": page.created_at.isoformat() if page.created_at else "",
            "model_name": "직접 저장", "elapsed_ms": None, "token_count": None,
        })
    return versions


async def get_version_html(db: AsyncSession, page_id: int, msg_id: int, member: Member) -> str:
    result = await db.execute(
        select(HtmlPage).where(HtmlPage.id == page_id, HtmlPage.member_id == member.id)
    )
    page = result.scalar_one_or_none()
    if not page:
        raise ValueError("페이지를 찾을 수 없습니다.")
    if msg_id == -1:
        return page.html_content
    result2 = await db.execute(select(ChatMessage).where(ChatMessage.id == msg_id))
    msg = result2.scalar_one_or_none()
    if not msg or msg.html_page_id != page_id:
        raise ValueError("버전을 찾을 수 없습니다.")
    return msg.content


async def publish_version(db: AsyncSession, page_id: int, msg_id: int, member: Member):
    if msg_id == -1:
        return
    result = await db.execute(
        select(HtmlPage).where(HtmlPage.id == page_id, HtmlPage.member_id == member.id)
    )
    page = result.scalar_one_or_none()
    if not page:
        raise ValueError("페이지를 찾을 수 없습니다.")
    result2 = await db.execute(select(ChatMessage).where(ChatMessage.id == msg_id))
    msg = result2.scalar_one_or_none()
    if not msg or msg.html_page_id != page_id:
        raise ValueError("권한이 없습니다.")
    page.html_content = msg.content
    await db.commit()


async def update_reference_images(db: AsyncSession, page_id: int, images: Optional[List[str]], member: Member):
    result = await db.execute(
        select(HtmlPage).where(HtmlPage.id == page_id, HtmlPage.member_id == member.id)
    )
    page = result.scalar_one_or_none()
    if not page:
        raise ValueError("페이지를 찾을 수 없습니다.")
    page.reference_images = json.dumps(images) if images else None
    await db.commit()


async def remove_reference_image(db: AsyncSession, page_id: int, index: int, member: Member):
    result = await db.execute(
        select(HtmlPage).where(HtmlPage.id == page_id, HtmlPage.member_id == member.id)
    )
    page = result.scalar_one_or_none()
    if not page:
        raise ValueError("페이지를 찾을 수 없습니다.")
    images = _parse_ref_images(page.reference_images)
    if index < 0 or index >= len(images):
        raise ValueError("잘못된 인덱스입니다.")
    images.pop(index)
    page.reference_images = json.dumps(images) if images else None
    await db.commit()


async def duplicate_page(db: AsyncSession, page_id: int, member: Member) -> PageDto:
    result = await db.execute(
        select(HtmlPage).where(HtmlPage.id == page_id, HtmlPage.member_id == member.id)
    )
    src = result.scalar_one_or_none()
    if not src:
        raise ValueError("페이지를 찾을 수 없습니다.")
    src_name = src.page_name or src.title or "페이지"
    copy = HtmlPage(
        member_id=member.id,
        project_id=src.project_id,
        page_name=src_name + " (복사본)",
        title=src_name + " (복사본)",
        description=src.description,
        html_content=src.html_content,
        reference_images=src.reference_images,
    )
    db.add(copy)
    await db.commit()
    await db.refresh(copy)
    return PageDto.from_orm(copy)


# ── 내부 헬퍼 ──────────────────────────────────────────

def _parse_ref_images(json_str: Optional[str]) -> List[str]:
    if not json_str:
        return []
    try:
        return json.loads(json_str)
    except Exception:
        return []


def _build_design_token_note(json_str: str) -> Optional[str]:
    try:
        node = json.loads(json_str)
        sb = ["\n\n=== 프로젝트 디자인 토큰 (모든 페이지에 일관 적용, 반드시 준수) ==="]
        for key, label in [("primaryColor", "Primary Color"), ("secondaryColor", "Secondary Color"),
                           ("fontFamily", "Font Family"), ("borderRadius", "Border Radius"), ("style", "Style")]:
            if key in node:
                sb.append(f"{label}: {node[key]}")
        sb.append("위 색상/폰트/스타일을 CSS 변수(:root)로 정의하고 전체 페이지에 일관 적용하세요.")
        return "\n".join(sb)
    except Exception:
        return None


def _extract_concept_comment(html: str) -> Optional[str]:
    if not html:
        return None
    m = re.search(r"<!--\s*CONCEPT:\s*(.+?)\s*-->", html, re.DOTALL)
    if m:
        return re.sub(r"\s+", " ", m.group(1).strip())
    return None


def _to_history_map(msg: ChatMessage) -> Dict:
    d = {
        "role": msg.role,
        "content": msg.content,
        "msg_type": msg.msg_type,
    }
    if msg.model_name:
        d["model_name"] = msg.model_name
    if msg.elapsed_ms is not None:
        d["elapsed_ms"] = msg.elapsed_ms
    if msg.token_count is not None:
        d["token_count"] = msg.token_count
    return d


async def _save_message(
    db: AsyncSession,
    session_id: Optional[str],
    page_id: Optional[int],
    role: str,
    content: str,
    msg_type: str,
    model_name: Optional[str] = None,
    elapsed_ms: Optional[int] = None,
    token_count: Optional[int] = None,
):
    msg = ChatMessage(
        session_id=session_id,
        html_page_id=page_id,
        role=role,
        content=content,
        msg_type=msg_type,
        model_name=model_name,
        elapsed_ms=elapsed_ms,
        token_count=token_count,
    )
    db.add(msg)
    await db.commit()
