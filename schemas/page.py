import json
from typing import Optional, List
from datetime import datetime
from pydantic import BaseModel


class PageDto(BaseModel):
    id: int
    uuid: str
    title: Optional[str] = None
    description: Optional[str] = None
    page_name: Optional[str] = None
    html_content: Optional[str] = None
    reference_images: Optional[List[str]] = None
    generation_meta: Optional[str] = None
    project_id: Optional[int] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    model_config = {"from_attributes": True}

    @classmethod
    def from_orm(cls, page):
        ref_images = None
        if page.reference_images:
            try:
                ref_images = json.loads(page.reference_images)
            except Exception:
                ref_images = None
        return cls(
            id=page.id,
            uuid=page.uuid,
            title=page.title,
            description=page.description,
            page_name=page.page_name,
            html_content=page.html_content,
            reference_images=ref_images,
            generation_meta=page.generation_meta,
            project_id=page.project_id,
            created_at=page.created_at,
            updated_at=page.updated_at,
        )


class SavePageRequest(BaseModel):
    session_id: Optional[str] = None
    title: Optional[str] = None
    description: Optional[str] = None
    html_content: Optional[str] = None


class UpdateHtmlRequest(BaseModel):
    html_content: str
    generation_meta: Optional[str] = None


class UpdateMetaRequest(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
