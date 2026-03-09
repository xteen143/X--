from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from app.database import init_db
from app.routes.memorial import router as memorial_router
from app.routes.submit import router as submit_router
from app.routes.admin import router as admin_router
import os

app = FastAPI(title="X-납골당", description="공론화된 자들의 안식처")

os.makedirs("uploads", exist_ok=True)

app.mount("/static", StaticFiles(directory="app/static"), name="static")
app.mount("/uploads", StaticFiles(directory="uploads"), name="uploads")

templates = Jinja2Templates(directory="app/templates")

app.include_router(memorial_router)
app.include_router(submit_router, prefix="/submit")
app.include_router(admin_router, prefix="/admin")

@app.on_event("startup")
def startup():
    init_db()

@app.get("/")
async def home(request: Request):
    from sqlalchemy import desc
    from app.database import SessionLocal
    from app.models import Memorial
    db = SessionLocal()
    graves = db.query(Memorial).filter(Memorial.approved == True).order_by(desc(Memorial.created_at)).all()
    db.close()
    return templates.TemplateResponse("index.html", {"request": request, "graves": graves})
