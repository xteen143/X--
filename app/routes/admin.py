from fastapi import APIRouter, Request, Form, Depends
from fastapi.templating import Jinja2Templates
from fastapi.responses import RedirectResponse
from app.database import SessionLocal
from app.models import Memorial
from datetime import datetime, timezone
import os

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")

ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "admin1234")

@router.get("/")
async def admin_login(request: Request):
    return templates.TemplateResponse("admin_login.html", {"request": request})

@router.post("/login")
async def admin_auth(request: Request, password: str = Form(...)):
    if password != ADMIN_PASSWORD:
        return templates.TemplateResponse("admin_login.html", {"request": request, "error": "비밀번호가 틀렸습니다"})
    response = RedirectResponse(url="/admin/dashboard", status_code=303)
    response.set_cookie("admin_token", ADMIN_PASSWORD, httponly=True)
    return response

@router.get("/dashboard")
async def admin_dashboard(request: Request):
    if request.cookies.get("admin_token") != ADMIN_PASSWORD:
        return RedirectResponse(url="/admin/")
    db = SessionLocal()
    pending = db.query(Memorial).filter(Memorial.approved == False).all()
    approved = db.query(Memorial).filter(Memorial.approved == True).all()
    db.close()
    return templates.TemplateResponse("admin.html", {"request": request, "pending": pending, "approved": approved})

@router.post("/approve/{memorial_id}")
async def approve(request: Request, memorial_id: int, epitaph: str = Form("")):
    if request.cookies.get("admin_token") != ADMIN_PASSWORD:
        return RedirectResponse(url="/admin/")
    db = SessionLocal()
    m = db.query(Memorial).filter(Memorial.id == memorial_id).first()
    if m:
        m.approved = True
        m.approved_at = datetime.now(timezone.utc)
        if epitaph:
            m.epitaph = epitaph
        db.commit()
    db.close()
    return RedirectResponse(url="/admin/dashboard", status_code=303)

@router.post("/reject/{memorial_id}")
async def reject(request: Request, memorial_id: int):
    if request.cookies.get("admin_token") != ADMIN_PASSWORD:
        return RedirectResponse(url="/admin/")
    db = SessionLocal()
    m = db.query(Memorial).filter(Memorial.id == memorial_id).first()
    if m:
        if m.profile_image:
            path = m.profile_image.lstrip("/")
            if os.path.exists(path):
                os.remove(path)
        if m.screenshot:
            path = m.screenshot.lstrip("/")
            if os.path.exists(path):
                os.remove(path)
        db.delete(m)
        db.commit()
    db.close()
    return RedirectResponse(url="/admin/dashboard", status_code=303)
