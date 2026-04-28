from fastapi import APIRouter, Depends, Request, Form
from fastapi.responses import RedirectResponse, HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.ext.asyncio import AsyncSession
from database import get_db
import services.member_service as member_svc

router = APIRouter()
templates = Jinja2Templates(directory="templates")


@router.get("/login", response_class=HTMLResponse)
async def login_page(request: Request):
    if request.session.get("member_id"):
        return RedirectResponse(url="/dashboard", status_code=302)
    error = request.query_params.get("error")
    logout = request.query_params.get("logout")
    return templates.TemplateResponse("login.html", {
        "request": request, "error": error, "logout": logout,
    })


@router.post("/login")
async def login(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    db: AsyncSession = Depends(get_db),
):
    member = await member_svc.find_by_username(db, username)
    if not member or not member_svc.verify_password(password, member.password):
        return RedirectResponse(url="/login?error=true", status_code=302)
    request.session["member_id"] = member.id
    return RedirectResponse(url="/dashboard", status_code=302)


@router.get("/register", response_class=HTMLResponse)
async def register_page(request: Request):
    return templates.TemplateResponse("register.html", {"request": request})


@router.post("/register")
async def register(
    request: Request,
    username: str = Form(...),
    email: str = Form(...),
    password: str = Form(...),
    password_confirm: str = Form(...),
    db: AsyncSession = Depends(get_db),
):
    if password != password_confirm:
        return templates.TemplateResponse("register.html", {
            "request": request, "error": "비밀번호가 일치하지 않습니다.",
        })
    try:
        await member_svc.register(db, username, email, password)
        return RedirectResponse(url="/login?registered=true", status_code=302)
    except ValueError as e:
        return templates.TemplateResponse("register.html", {
            "request": request, "error": str(e),
        })
    except Exception as e:
        return templates.TemplateResponse("register.html", {
            "request": request, "error": f"회원가입 중 오류가 발생했습니다: {e}",
        })


@router.get("/logout")
async def logout(request: Request):
    request.session.clear()
    return RedirectResponse(url="/login?logout=true", status_code=302)
