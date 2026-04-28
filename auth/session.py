from fastapi import Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from database import get_db
from models.member import Member


async def get_current_member(request: Request, db: AsyncSession = Depends(get_db)) -> Member:
    member_id = request.session.get("member_id")
    if not member_id:
        raise HTTPException(status_code=401, detail="로그인이 필요합니다.")
    result = await db.execute(select(Member).where(Member.id == member_id))
    member = result.scalar_one_or_none()
    if not member:
        raise HTTPException(status_code=401, detail="사용자를 찾을 수 없습니다.")
    return member


async def get_optional_member(request: Request, db: AsyncSession = Depends(get_db)):
    member_id = request.session.get("member_id")
    if not member_id:
        return None
    result = await db.execute(select(Member).where(Member.id == member_id))
    return result.scalar_one_or_none()


def login_required_redirect(request: Request):
    member_id = request.session.get("member_id")
    if not member_id:
        return RedirectResponse(url="/login", status_code=302)
    return None
