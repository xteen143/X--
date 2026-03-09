from fastapi import APIRouter, Request, UploadFile, File, Form
from fastapi.templating import Jinja2Templates
from fastapi.responses import RedirectResponse
from app.database import SessionLocal
from app.models import Memorial
import uuid
import os

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")

@router.get("/")
async def submit_form(request: Request):
    return templates.TemplateResponse("submit.html", {"request": request})

@router.post("/")
async def submit_report(
    request: Request,
    name: str = Form(...),
    x_handle: str = Form(""),
    summary: str = Form(...),
    detail: str = Form(""),
    submitted_by: str = Form("익명"),
    profile_image: UploadFile = File(None),
    screenshot: UploadFile = File(None),
):
    db = SessionLocal()

    profile_path = None
    if profile_image and profile_image.filename:
        ext = os.path.splitext(profile_image.filename)[1]
        profile_path = f"uploads/{uuid.uuid4().hex}{ext}"
        with open(profile_path, "wb") as f:
            f.write(await profile_image.read())

    screenshot_path = None
    if screenshot and screenshot.filename:
        ext = os.path.splitext(screenshot.filename)[1]
        screenshot_path = f"uploads/{uuid.uuid4().hex}{ext}"
        with open(screenshot_path, "wb") as f:
            f.write(await screenshot.read())

    memorial = Memorial(
        name=name,
        x_handle=x_handle,
        summary=summary,
        detail=detail,
        submitted_by=submitted_by,
        profile_image=f"/{profile_path}" if profile_path else None,
        screenshot=f"/{screenshot_path}" if screenshot_path else None,
    )
    db.add(memorial)
    db.commit()
    db.close()

    return templates.TemplateResponse("submit_done.html", {"request": request})
