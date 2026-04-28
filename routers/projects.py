from typing import List
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from database import get_db
from auth.session import get_current_member
from models.member import Member
from schemas.project import (
    ProjectDto, CreateProjectRequest, UpdateProjectRequest,
    AddPageRequest, RenamePageRequest, DesignTokensRequest, VisibilityRequest,
)
import services.project_service as project_svc

router = APIRouter(prefix="/api/projects")


@router.post("", response_model=ProjectDto)
async def create_project(
    body: CreateProjectRequest,
    db: AsyncSession = Depends(get_db),
    member: Member = Depends(get_current_member),
):
    return await project_svc.create_project(db, body.name, body.description, member)


@router.get("", response_model=List[ProjectDto])
async def list_projects(
    db: AsyncSession = Depends(get_db),
    member: Member = Depends(get_current_member),
):
    return await project_svc.get_my_projects(db, member)


@router.get("/{project_id}", response_model=ProjectDto)
async def get_project(
    project_id: int,
    db: AsyncSession = Depends(get_db),
    member: Member = Depends(get_current_member),
):
    return await project_svc.get_my_project(db, project_id, member)


@router.put("/{project_id}", response_model=ProjectDto)
async def update_project(
    project_id: int,
    body: UpdateProjectRequest,
    db: AsyncSession = Depends(get_db),
    member: Member = Depends(get_current_member),
):
    return await project_svc.update_project(db, project_id, body.name, body.description, member)


@router.delete("/{project_id}")
async def delete_project(
    project_id: int,
    db: AsyncSession = Depends(get_db),
    member: Member = Depends(get_current_member),
):
    await project_svc.delete_project(db, project_id, member)
    return {"success": True}


@router.post("/{project_id}/pages", response_model=ProjectDto)
async def add_page(
    project_id: int,
    body: AddPageRequest,
    db: AsyncSession = Depends(get_db),
    member: Member = Depends(get_current_member),
):
    return await project_svc.add_page(db, project_id, body.page_name, member)


@router.delete("/{project_id}/pages/{page_id}", response_model=ProjectDto)
async def remove_page(
    project_id: int,
    page_id: int,
    db: AsyncSession = Depends(get_db),
    member: Member = Depends(get_current_member),
):
    return await project_svc.remove_page(db, project_id, page_id, member)


@router.put("/{project_id}/pages/{page_id}/rename")
async def rename_page(
    project_id: int,
    page_id: int,
    body: RenamePageRequest,
    db: AsyncSession = Depends(get_db),
    member: Member = Depends(get_current_member),
):
    await project_svc.rename_page(db, page_id, body.page_name, member)
    return {"success": True}


@router.put("/{project_id}/visibility")
async def set_visibility(
    project_id: int,
    body: VisibilityRequest,
    db: AsyncSession = Depends(get_db),
    member: Member = Depends(get_current_member),
):
    await project_svc.set_visibility(db, project_id, body.is_public, member)
    return {"success": True}


@router.get("/{project_id}/design-tokens")
async def get_design_tokens(
    project_id: int,
    db: AsyncSession = Depends(get_db),
    member: Member = Depends(get_current_member),
):
    tokens = await project_svc.get_design_tokens(db, project_id, member)
    return {"tokens": tokens}


@router.put("/{project_id}/design-tokens")
async def update_design_tokens(
    project_id: int,
    body: DesignTokensRequest,
    db: AsyncSession = Depends(get_db),
    member: Member = Depends(get_current_member),
):
    await project_svc.update_design_tokens(db, project_id, body.tokens_json, member)
    return {"success": True}


@router.post("/{project_id}/import-page/{page_id}")
async def import_page(
    project_id: int,
    page_id: int,
    db: AsyncSession = Depends(get_db),
    member: Member = Depends(get_current_member),
):
    page = await project_svc.import_page(db, project_id, page_id, member)
    return {"success": True, "pageId": page.id}
