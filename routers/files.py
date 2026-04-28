from typing import List
from fastapi import APIRouter, Depends, UploadFile, File
from sqlalchemy.ext.asyncio import AsyncSession
from database import get_db
from auth.session import get_current_member
from models.member import Member
from schemas.file import FileDto
import services.file_parse_service as file_svc

router = APIRouter(prefix="/api/files")


@router.post("", response_model=FileDto)
async def upload_file(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    member: Member = Depends(get_current_member),
):
    return await file_svc.upload_and_parse(db, file, member)


@router.get("", response_model=List[FileDto])
async def list_files(
    db: AsyncSession = Depends(get_db),
    member: Member = Depends(get_current_member),
):
    return await file_svc.get_my_files(db, member)


@router.get("/{file_id}")
async def get_file(
    file_id: int,
    db: AsyncSession = Depends(get_db),
    member: Member = Depends(get_current_member),
):
    result = await file_svc.get_file_with_content(db, file_id, member)
    if not result:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="파일을 찾을 수 없습니다.")
    return result


@router.delete("/{file_id}")
async def delete_file(
    file_id: int,
    db: AsyncSession = Depends(get_db),
    member: Member = Depends(get_current_member),
):
    await file_svc.delete_file(db, file_id, member)
    return {"success": True}
