from typing import Optional, List
from datetime import datetime
from pydantic import BaseModel, computed_field
from schemas.page import PageDto


class ProjectDto(BaseModel):
    id: int
    uuid: str
    name: str
    description: Optional[str] = None
    design_tokens: Optional[str] = None
    is_public: bool = False
    pages: List[PageDto] = []
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    model_config = {"from_attributes": True}

    @computed_field
    @property
    def page_count(self) -> int:
        return len(self.pages)

    @classmethod
    def from_orm(cls, project):
        return cls(
            id=project.id,
            uuid=project.uuid,
            name=project.name,
            description=project.description,
            design_tokens=project.design_tokens,
            is_public=project.is_public,
            pages=[PageDto.from_orm(p) for p in (project.pages or [])],
            created_at=project.created_at,
            updated_at=project.updated_at,
        )


class CreateProjectRequest(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None


class UpdateProjectRequest(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None


class AddPageRequest(BaseModel):
    page_name: Optional[str] = None


class RenamePageRequest(BaseModel):
    page_name: str


class DesignTokensRequest(BaseModel):
    tokens_json: str


class VisibilityRequest(BaseModel):
    is_public: bool
