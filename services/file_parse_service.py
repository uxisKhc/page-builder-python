import base64
import logging
from typing import Optional, List
from dataclasses import dataclass, field
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from fastapi import UploadFile
from models.uploaded_file import UploadedFile
from models.member import Member
from schemas.file import FileDto

log = logging.getLogger(__name__)


@dataclass
class ReferenceData:
    text: Optional[str] = None
    images: Optional[List[str]] = field(default_factory=list)

    def is_empty(self) -> bool:
        return not self.text and not self.images

    @classmethod
    def empty(cls):
        return cls()


def _detect_mime(filename: str) -> str:
    ext = filename.lower()
    if ext.endswith(".jpg") or ext.endswith(".jpeg"):
        return "image/jpeg"
    if ext.endswith(".gif"):
        return "image/gif"
    if ext.endswith(".webp"):
        return "image/webp"
    return "image/png"


async def _parse_excel(data: bytes) -> str:
    import openpyxl
    import io
    sb = []
    wb = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    for sheet in wb.worksheets:
        sb.append(f"[시트: {sheet.title}]")
        for row in sheet.iter_rows(values_only=True):
            vals = [str(c) for c in row if c is not None and str(c).strip()]
            if vals:
                sb.append("\t".join(vals))
        sb.append("")
    return "\n".join(sb)


async def _parse_pptx(data: bytes) -> str:
    from pptx import Presentation
    import io
    sb = []
    prs = Presentation(io.BytesIO(data))
    for i, slide in enumerate(prs.slides, 1):
        sb.append(f"[슬라이드 {i}]")
        for shape in slide.shapes:
            if hasattr(shape, "text") and shape.text.strip():
                sb.append(shape.text.strip())
        sb.append("")
    return "\n".join(sb)


async def upload_and_parse(db: AsyncSession, file: UploadFile, member: Member) -> FileDto:
    filename = file.filename or ""
    ext = filename.lower()
    data = await file.read()

    if ext.endswith(".xlsx") or ext.endswith(".xls"):
        file_type = "EXCEL"
        extracted_text = await _parse_excel(data)
        image_data = None

    elif ext.endswith(".pptx") or ext.endswith(".ppt"):
        file_type = "PPT"
        extracted_text = await _parse_pptx(data)
        image_data = None

    elif any(ext.endswith(e) for e in [".png", ".jpg", ".jpeg", ".gif", ".webp"]):
        file_type = "IMAGE"
        image_data = base64.b64encode(data).decode()
        mime = _detect_mime(filename)
        extracted_text = f"data:{mime};base64,{image_data}"

    else:
        raise ValueError(
            "지원하지 않는 파일 형식입니다.\n"
            "- 이미지: PNG, JPG, GIF, WEBP\n"
            "- 문서: PPTX, XLSX, XLS"
        )

    entity = UploadedFile(
        member_id=member.id,
        original_filename=filename,
        file_type=file_type,
        file_size=len(data),
        extracted_text=extracted_text,
        image_data=image_data,
    )
    db.add(entity)
    await db.commit()
    await db.refresh(entity)
    return FileDto.from_orm(entity)


async def get_my_files(db: AsyncSession, member: Member) -> List[FileDto]:
    result = await db.execute(
        select(UploadedFile)
        .where(UploadedFile.member_id == member.id)
        .order_by(UploadedFile.created_at.desc())
    )
    return [FileDto.from_orm(f) for f in result.scalars().all()]


async def get_file_with_content(db: AsyncSession, file_id: int, member: Member) -> Optional[FileDto]:
    result = await db.execute(
        select(UploadedFile).where(
            UploadedFile.id == file_id,
            UploadedFile.member_id == member.id,
        )
    )
    f = result.scalar_one_or_none()
    return FileDto.from_orm(f, include_image=True) if f else None


async def delete_file(db: AsyncSession, file_id: int, member: Member):
    result = await db.execute(
        select(UploadedFile).where(
            UploadedFile.id == file_id,
            UploadedFile.member_id == member.id,
        )
    )
    f = result.scalar_one_or_none()
    if not f:
        raise ValueError("파일을 찾을 수 없습니다.")
    await db.delete(f)
    await db.commit()


async def collect_reference(db: AsyncSession, file_ids: Optional[List[int]], member: Member) -> ReferenceData:
    if not file_ids:
        return ReferenceData.empty()
    text_parts = []
    images = []
    for fid in file_ids:
        result = await db.execute(
            select(UploadedFile).where(
                UploadedFile.id == fid,
                UploadedFile.member_id == member.id,
            )
        )
        f = result.scalar_one_or_none()
        if not f:
            continue
        if f.file_type == "IMAGE" and f.image_data:
            images.append(f.image_data)
        elif f.extracted_text:
            text_parts.append(f"=== {f.original_filename} ===\n{f.extracted_text[:3000]}")
    return ReferenceData(
        text="\n\n".join(text_parts) if text_parts else None,
        images=images if images else None,
    )
