from fastapi import APIRouter, Request
from fastapi.templating import Jinja2Templates
from app.database import SessionLocal
from app.models import Memorial

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")

@router.get("/grave/{grave_id}")
async def grave_detail(request: Request, grave_id: int):
    db = SessionLocal()
    grave = db.query(Memorial).filter(Memorial.id == grave_id, Memorial.approved == True).first()
    db.close()
    if not grave:
        return templates.TemplateResponse("404.html", {"request": request}, status_code=404)
    return templates.TemplateResponse("detail.html", {"request": request, "grave": grave})
