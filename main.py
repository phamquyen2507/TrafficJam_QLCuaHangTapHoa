
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from fastapi.responses import RedirectResponse

from database import init_db
from routers.inventory import router as inventory_router
from routers.products import router as products_router

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Tao cac bang SQLite neu chua ton tai
    init_db()
    yield


# Chi khoi tao FastAPI mot lan
app = FastAPI(lifespan=lifespan)

# Dang ky router quan ly ton kho
app.include_router(inventory_router)

app.include_router(products_router)
# Chuyen trang chu den Dashboard
@app.get("/")
def home():
    return RedirectResponse(url="/admin/dashboard")


# Cau hinh static va templates
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")


# Trang tong quan quan tri
@app.get("/admin/dashboard")
def admin_dashboard(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="admin/dashboard.html"
    )
