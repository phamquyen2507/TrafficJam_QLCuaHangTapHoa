
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from fastapi.responses import RedirectResponse

from database import init_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Tao cac bang SQLite neu chua ton tai
    init_db()
    yield


app = FastAPI(lifespan=lifespan)
@app.get("/")
def home():
    return RedirectResponse(url="/admin/dashboard")

app.mount("/static", StaticFiles(directory="static"), name="static")

templates = Jinja2Templates(directory="templates")


# Trang tổng quan quản trị
@app.get("/admin/dashboard")
def admin_dashboard(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="admin/dashboard.html"
    )

