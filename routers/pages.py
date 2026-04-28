from typing import List, Optional
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from database import get_db
from auth.session import get_current_member
from models.member import Member
from schemas.page import PageDto, SavePageRequest, UpdateHtmlRequest, UpdateMetaRequest
import services.page_service as page_svc

router = APIRouter(prefix="/api/pages")


@router.get("", response_model=List[PageDto])
async def list_pages(
    db: AsyncSession = Depends(get_db),
    member: Member = Depends(get_current_member),
):
    return await page_svc.get_my_pages(db, member)


@router.post("", response_model=PageDto)
async def save_page(
    body: SavePageRequest,
    db: AsyncSession = Depends(get_db),
    member: Member = Depends(get_current_member),
):
    return await page_svc.save_page(
        db, body.session_id, body.title, body.description, body.html_content, member,
    )


@router.get("/{page_id}", response_model=PageDto)
async def get_page(
    page_id: int,
    db: AsyncSession = Depends(get_db),
    member: Member = Depends(get_current_member),
):
    return await page_svc.get_my_page(db, page_id, member)


@router.put("/{page_id}/html")
async def update_html(
    page_id: int,
    body: UpdateHtmlRequest,
    db: AsyncSession = Depends(get_db),
    member: Member = Depends(get_current_member),
):
    await page_svc.update_html_content(db, page_id, body.html_content, body.generation_meta, member)
    return {"success": True}


@router.put("/{page_id}/meta", response_model=PageDto)
async def update_meta(
    page_id: int,
    body: UpdateMetaRequest,
    db: AsyncSession = Depends(get_db),
    member: Member = Depends(get_current_member),
):
    return await page_svc.update_page_meta(db, page_id, body.title, body.description, member)


@router.delete("/{page_id}")
async def delete_page(
    page_id: int,
    db: AsyncSession = Depends(get_db),
    member: Member = Depends(get_current_member),
):
    await page_svc.delete_page(db, page_id, member)
    return {"success": True}


@router.get("/{page_id}/history")
async def chat_history(
    page_id: int,
    db: AsyncSession = Depends(get_db),
    member: Member = Depends(get_current_member),
):
    return await page_svc.get_chat_history(db, page_id, member)


@router.get("/session/{session_id}/history")
async def session_history(
    session_id: str,
    db: AsyncSession = Depends(get_db),
    member: Member = Depends(get_current_member),
):
    return await page_svc.get_session_chat_history(db, session_id)


@router.get("/{page_id}/versions")
async def version_list(
    page_id: int,
    db: AsyncSession = Depends(get_db),
    member: Member = Depends(get_current_member),
):
    return await page_svc.get_version_list(db, page_id, member)


@router.get("/{page_id}/versions/{msg_id}")
async def version_html(
    page_id: int,
    msg_id: int,
    db: AsyncSession = Depends(get_db),
    member: Member = Depends(get_current_member),
):
    html = await page_svc.get_version_html(db, page_id, msg_id, member)
    return {"html": html}


@router.post("/{page_id}/versions/{msg_id}/publish")
async def publish_version(
    page_id: int,
    msg_id: int,
    db: AsyncSession = Depends(get_db),
    member: Member = Depends(get_current_member),
):
    await page_svc.publish_version(db, page_id, msg_id, member)
    return {"success": True}


@router.put("/{page_id}/reference-images")
async def update_ref_images(
    page_id: int,
    body: dict,
    db: AsyncSession = Depends(get_db),
    member: Member = Depends(get_current_member),
):
    await page_svc.update_reference_images(db, page_id, body.get("images"), member)
    return {"success": True}


@router.delete("/{page_id}/reference-images/{index}")
async def remove_ref_image(
    page_id: int,
    index: int,
    db: AsyncSession = Depends(get_db),
    member: Member = Depends(get_current_member),
):
    await page_svc.remove_reference_image(db, page_id, index, member)
    return {"success": True}


@router.post("/{page_id}/duplicate", response_model=PageDto)
async def duplicate_page(
    page_id: int,
    db: AsyncSession = Depends(get_db),
    member: Member = Depends(get_current_member),
):
    return await page_svc.duplicate_page(db, page_id, member)
