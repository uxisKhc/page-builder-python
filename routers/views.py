import json
from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse, Response, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.ext.asyncio import AsyncSession
from database import get_db
from auth.session import get_current_member
from models.member import Member
import services.page_service as page_svc
import services.project_service as project_svc
import services.file_parse_service as file_svc

router = APIRouter()
templates = Jinja2Templates(directory="templates")

NOT_FOUND_HTML = """<!DOCTYPE html><html lang='ko'><head><meta charset='UTF-8'><title>404</title>
<link href='https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css' rel='stylesheet'>
</head><body class='d-flex align-items-center justify-content-center vh-100'>
<div class='text-center'><h1 class='display-1 text-muted'>404</h1>
<p class='text-muted'>페이지를 찾을 수 없습니다.</p>
<a href='/' class='btn btn-primary'>홈으로</a></div></body></html>"""


@router.get("/", response_class=HTMLResponse)
async def index(request: Request):
    if request.session.get("member_id"):
        return RedirectResponse(url="/dashboard", status_code=302)
    return RedirectResponse(url="/login", status_code=302)


@router.get("/dashboard", response_class=HTMLResponse)
async def dashboard(
    request: Request,
    db: AsyncSession = Depends(get_db),
    member: Member = Depends(get_current_member),
):
    pages = await page_svc.get_my_pages(db, member)
    files = await file_svc.get_my_files(db, member)
    projects = await project_svc.get_my_projects(db, member)
    return templates.TemplateResponse("dashboard.html", {
        "request": request,
        "pages": pages,
        "files": files,
        "projects": projects,
        "username": member.username,
    })


@router.get("/editor", response_class=HTMLResponse)
async def editor_new(
    request: Request,
    db: AsyncSession = Depends(get_db),
    member: Member = Depends(get_current_member),
):
    files = await file_svc.get_my_files(db, member)
    return templates.TemplateResponse("editor.html", {
        "request": request,
        "files": files,
        "username": member.username,
        "page_id": None,
        "page": None,
    })


@router.get("/editor/{page_id}", response_class=HTMLResponse)
async def editor_edit(
    page_id: int,
    request: Request,
    db: AsyncSession = Depends(get_db),
    member: Member = Depends(get_current_member),
):
    page = await page_svc.get_my_page(db, page_id, member)
    files = await file_svc.get_my_files(db, member)
    return templates.TemplateResponse("editor.html", {
        "request": request,
        "page": page,
        "files": files,
        "username": member.username,
        "page_id": page_id,
    })


@router.get("/project/{project_id}", response_class=HTMLResponse)
async def project_editor(
    project_id: int,
    request: Request,
    db: AsyncSession = Depends(get_db),
    member: Member = Depends(get_current_member),
):
    project = await project_svc.get_my_project(db, project_id, member)
    files = await file_svc.get_my_files(db, member)
    project_json = json.loads(project.model_dump_json())
    return templates.TemplateResponse("project-editor.html", {
        "request": request,
        "project": project,
        "project_json": project_json,
        "files": files,
        "username": member.username,
    })


@router.get("/docs", response_class=HTMLResponse)
async def docs(
    request: Request,
    member: Member = Depends(get_current_member),
):
    return templates.TemplateResponse("docs.html", {
        "request": request,
        "username": member.username,
    })


@router.get("/p/{project_uuid}", response_class=HTMLResponse)
async def public_project_view(
    project_uuid: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    try:
        project = await project_svc.get_public_project(db, project_uuid)
        project_json = json.loads(project.model_dump_json())
        return templates.TemplateResponse("project-view.html", {
            "request": request, "project": project, "project_json": project_json,
        })
    except Exception as e:
        return templates.TemplateResponse("project-view.html", {
            "request": request, "error": str(e), "project": None, "project_json": None,
        })


@router.get("/page/{uuid}")
async def public_page(uuid: str, db: AsyncSession = Depends(get_db)):
    try:
        page = await page_svc.get_public_page(db, uuid)
        return Response(content=page.html_content, media_type="text/html; charset=utf-8")
    except Exception:
        return Response(content=NOT_FOUND_HTML, media_type="text/html; charset=utf-8", status_code=404)
