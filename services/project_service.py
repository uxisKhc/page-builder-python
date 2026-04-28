from typing import List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from models.project import Project
from models.html_page import HtmlPage
from models.member import Member
from schemas.project import ProjectDto


async def create_project(db: AsyncSession, name: Optional[str], description: Optional[str],
                          member: Member) -> ProjectDto:
    project = Project(
        member_id=member.id,
        name=name or "새 프로젝트",
        description=description,
    )
    db.add(project)
    await db.commit()
    await db.refresh(project, ["pages"])
    return ProjectDto.from_orm(project)


async def get_my_projects(db: AsyncSession, member: Member) -> List[ProjectDto]:
    result = await db.execute(
        select(Project).where(Project.member_id == member.id).order_by(Project.created_at.desc())
    )
    projects = result.scalars().all()
    dtos = []
    for p in projects:
        await db.refresh(p, ["pages"])
        dtos.append(ProjectDto.from_orm(p))
    return dtos


async def get_my_project(db: AsyncSession, project_id: int, member: Member) -> ProjectDto:
    project = await _find_owned(db, project_id, member)
    await db.refresh(project, ["pages"])
    return ProjectDto.from_orm(project)


async def update_project(db: AsyncSession, project_id: int, name: Optional[str],
                          description: Optional[str], member: Member) -> ProjectDto:
    project = await _find_owned(db, project_id, member)
    if name:
        project.name = name
    project.description = description
    await db.commit()
    await db.refresh(project, ["pages"])
    return ProjectDto.from_orm(project)


async def delete_project(db: AsyncSession, project_id: int, member: Member):
    project = await _find_owned(db, project_id, member)
    await db.delete(project)
    await db.commit()


async def add_page(db: AsyncSession, project_id: int, page_name: Optional[str],
                   member: Member) -> ProjectDto:
    project = await _find_owned(db, project_id, member)
    await db.refresh(project, ["pages"])
    name = page_name or f"페이지 {len(project.pages) + 1}"
    page = HtmlPage(
        member_id=member.id,
        project_id=project_id,
        page_name=name,
        title=name,
        html_content="<!-- 빈 페이지 -->",
    )
    db.add(page)
    await db.commit()
    await db.refresh(project, ["pages"])
    return ProjectDto.from_orm(project)


async def remove_page(db: AsyncSession, project_id: int, page_id: int, member: Member) -> ProjectDto:
    project = await _find_owned(db, project_id, member)
    result = await db.execute(
        select(HtmlPage).where(HtmlPage.id == page_id, HtmlPage.member_id == member.id)
    )
    page = result.scalar_one_or_none()
    if not page:
        raise ValueError("페이지를 찾을 수 없습니다.")
    if page.project_id != project_id:
        raise ValueError("해당 프로젝트의 페이지가 아닙니다.")
    await db.delete(page)
    await db.commit()
    await db.refresh(project, ["pages"])
    return ProjectDto.from_orm(project)


async def rename_page(db: AsyncSession, page_id: int, page_name: str, member: Member):
    result = await db.execute(
        select(HtmlPage).where(HtmlPage.id == page_id, HtmlPage.member_id == member.id)
    )
    page = result.scalar_one_or_none()
    if not page:
        raise ValueError("페이지를 찾을 수 없습니다.")
    page.page_name = page_name
    await db.commit()


async def get_public_project(db: AsyncSession, project_uuid: str) -> ProjectDto:
    result = await db.execute(select(Project).where(Project.uuid == project_uuid))
    project = result.scalar_one_or_none()
    if not project:
        raise ValueError("프로젝트를 찾을 수 없습니다.")
    if not project.is_public:
        raise ValueError("비공개 프로젝트입니다.")
    await db.refresh(project, ["pages"])
    return ProjectDto.from_orm(project)


async def set_visibility(db: AsyncSession, project_id: int, is_public: bool, member: Member):
    project = await _find_owned(db, project_id, member)
    project.is_public = is_public
    await db.commit()


async def get_design_tokens(db: AsyncSession, project_id: int, member: Member) -> Optional[str]:
    return (await _find_owned(db, project_id, member)).design_tokens


async def update_design_tokens(db: AsyncSession, project_id: int, tokens_json: str, member: Member):
    project = await _find_owned(db, project_id, member)
    project.design_tokens = tokens_json
    await db.commit()


async def import_page(db: AsyncSession, target_project_id: int, source_page_id: int,
                      member: Member) -> HtmlPage:
    target = await _find_owned(db, target_project_id, member)
    result = await db.execute(
        select(HtmlPage).where(HtmlPage.id == source_page_id, HtmlPage.member_id == member.id)
    )
    src = result.scalar_one_or_none()
    if not src:
        raise ValueError("원본 페이지에 접근 권한이 없습니다.")
    copy = HtmlPage(
        member_id=member.id,
        project_id=target.id,
        title=(src.title or "복사된 페이지") + " (복사)",
        page_name=(src.page_name or "복사된 페이지") + "_copy",
        html_content=src.html_content,
        reference_images=src.reference_images,
    )
    db.add(copy)
    await db.commit()
    await db.refresh(copy)
    return copy


async def _find_owned(db: AsyncSession, project_id: int, member: Member) -> Project:
    result = await db.execute(
        select(Project).where(Project.id == project_id, Project.member_id == member.id)
    )
    project = result.scalar_one_or_none()
    if not project:
        raise ValueError("프로젝트를 찾을 수 없습니다.")
    return project
