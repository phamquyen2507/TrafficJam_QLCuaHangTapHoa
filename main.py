import os
from starlette.middleware.sessions import SessionMiddleware
from routers.auth import router as auth_router
from contextlib import asynccontextmanager
from services.khach_hang_tich_diem import khoi_tao_tich_diem
from services.dang_nhap import hash_password, _dung_mat_khau, check_permission
from fastapi import FastAPI, Request
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from fastapi.responses import RedirectResponse
from routers.imports import router as imports_router
from database import init_db
from routers.inventory import router as inventory_router
from routers.products import router as products_router
from routers.khach_hang_khuyen_mai import router as quan_ly_mo_rong_router
from contextlib import closing
from fastapi.responses import JSONResponse
from database import get_connection
from services.dang_nhap import get_current_user
from routers.sales import router as sales_router
from routers.reports import router as reports_router
from services.reports import lay_dashboard
from khoi_tao_online import init_online_accounts
@asynccontextmanager
async def lifespan(app: FastAPI):
    
    init_db()
    init_online_accounts()
  
    with closing(get_connection()) as conn:
        with conn:
            khoi_tao_tich_diem(conn)

    yield
# Chi khoi tao FastAPI mot lan
app = FastAPI(lifespan=lifespan)

# Dang ky router quan ly ton kho
app.include_router(inventory_router)
app.include_router(products_router)
app.include_router(imports_router)
app.include_router(auth_router)
app.include_router(sales_router)
app.include_router(reports_router)
app.include_router(quan_ly_mo_rong_router)
# Chuyen trang chu den Dashboard
from contextlib import closing
from database import get_connection

@app.get("/khach/dang-ky", include_in_schema=False)
def chuyen_huong_dang_ky_cu():
    return RedirectResponse(
        url="/admin/login",
        status_code=303
    )

@app.get("/admin/dashboard")
def admin_dashboard(request: Request):
    with closing(get_connection()) as conn:
        dashboard = lay_dashboard(conn)

    return templates.TemplateResponse(
        request=request,
        name="admin/dashboard1.html",
        context={"dashboard": dashboard}
    )


# Cau hinh static va templates
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")




# Kiem tra dang nhap truoc khi vao trang quan tri
@app.middleware("http")
async def kiem_tra_dang_nhap(request: Request, call_next):
    duong_dan = request.url.path

    # Bao ve cac trang /admin, tru trang dang nhap va dang xuat
    can_dang_nhap = (
        (duong_dan == "/admin" or duong_dan.startswith("/admin/"))
        and duong_dan not in ("/admin/login", "/admin/logout")
    )

    if can_dang_nhap:
        ma_tai_khoan = request.session.get("ma_tai_khoan")
        nguoi_dung = None

        if ma_tai_khoan is not None:
            with closing(get_connection()) as conn:
                nguoi_dung = get_current_user(conn, ma_tai_khoan)

        if nguoi_dung is None:
            request.session.clear()

            # API tra loi 401 thay vi chuyen huong sang HTML
            if duong_dan.startswith("/admin/api/"):
                return JSONResponse(
                    {"detail": "Ban chua dang nhap"},
                    status_code=401
                )

            return RedirectResponse(
                url="/admin/login",
                status_code=303
            )

        request.state.current_user = nguoi_dung

    return await call_next(request)

app.add_middleware(
    SessionMiddleware,
    secret_key=os.environ["TRAFFICJAM_SESSION_SECRET"],
    max_age=8 * 60 * 60,
    same_site="lax",
    https_only=os.environ.get("TRAFFICJAM_HTTPS_ONLY") == "1"
)
@app.get("/", include_in_schema=False)
def home():
    return RedirectResponse(url="/admin/dashboard")
