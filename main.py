import os
from contextlib import asynccontextmanager, closing

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware

from database import get_connection, init_db
from khoi_tao_online import init_online_accounts
from services.dang_nhap import get_current_user
from services.khach_hang_tich_diem import khoi_tao_tich_diem
from services.online_order_service import init_online_orders
from services.customer_notifications import init_notifications
from services.group_campaigns import init_campaigns
from services.reports import lay_dashboard
from services.batch_stock import expiry_alerts, list_lots, today
from services.product_image_service import PRODUCT_IMAGE_DIR

from routers.auth import router as auth_router
from routers.imports import router as imports_router
from routers.inventory import router as inventory_router
from routers.products import router as products_router
from routers.khach_hang_khuyen_mai import router as management_router
from routers.sales import router as sales_router
from routers.reports import router as reports_router
from routers.chucnang import router as chucnang_router
from routers.customer_portal import router as customer_router
from routers.online_orders import router as online_orders_router
from routers.customer_feedback import router as feedback_router
from routers.catalog_tools import router as catalog_tools_router
from routers.batch_inventory import router as batch_inventory_router
from routers.group_campaigns import router as group_campaign_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()  # CREATE TABLE IF NOT EXISTS: khong xoa du lieu
    with closing(get_connection()) as conn:
        with conn:
            khoi_tao_tich_diem(conn)
            init_online_orders(conn)
            init_notifications(conn)
            init_campaigns(conn)
    init_online_accounts()  # chi tao admin/nhan vien neu co bien moi truong va chua ton tai
    yield


app = FastAPI(lifespan=lifespan)
app.mount('/static', StaticFiles(directory='static'), name='static')
PRODUCT_IMAGE_DIR.mkdir(parents=True, exist_ok=True)
app.mount('/media/products', StaticFiles(directory=str(PRODUCT_IMAGE_DIR)), name='product_images')
templates = Jinja2Templates(directory='templates')

# Router cua khach KHONG nam duoi /admin.
for router in (inventory_router, products_router, imports_router,
               auth_router, sales_router, reports_router, management_router,
               chucnang_router, customer_router, online_orders_router, feedback_router, catalog_tools_router, batch_inventory_router, group_campaign_router):
    app.include_router(router)


@app.middleware('http')
async def admin_guard(request: Request, call_next):
    path = request.url.path
    protected = (path == '/admin' or path.startswith('/admin/')) and path not in ('/admin/login', '/admin/logout')
    if protected:
        account = request.session.get('ma_tai_khoan')
        with closing(get_connection()) as conn:
            user = get_current_user(conn, account) if account is not None else None
        if not user:
            request.session.clear()
            if path.startswith('/admin/api/'):
                return JSONResponse({'detail': 'Bạn chưa đăng nhập.'}, status_code=401)
            return RedirectResponse('/admin/login', status_code=303)
        if user['vai_tro'] == 'Khách hàng' or not user.get('ma_nv'):
            if path.startswith('/admin/api/'):
                return JSONResponse({'detail': 'Không có quyền quản trị.'}, status_code=403)
            return RedirectResponse('/khach', status_code=303)
        request.state.current_user = user
    return await call_next(request)


app.add_middleware(SessionMiddleware,
    secret_key=os.environ['TRAFFICJAM_SESSION_SECRET'],
    max_age=8 * 60 * 60, same_site='lax',
    https_only=os.environ.get('TRAFFICJAM_HTTPS_ONLY') == '1')

@app.get('/', include_in_schema=False)
def home():
    return RedirectResponse('/khach', status_code=303)


@app.get('/admin/dashboard')
def admin_dashboard(request: Request):
    with closing(get_connection()) as conn:
        dashboard = lay_dashboard(conn)

        dashboard["can_han"] = expiry_alerts(conn)

        dashboard["cho_huy"] = conn.execute(
            "SELECT COUNT(*) FROM HUY_HANG WHERE trang_thai='cho_huy'"
        ).fetchone()[0]

        dashboard["het_han"] = [
            r for r in list_lots(conn)
            if r["so_luong_ton"]
            and r["han_su_dung"]
            and r["han_su_dung"] < today().isoformat()
        ]

    return templates.TemplateResponse(
        request=request,
        name='admin/dashboard1.html',
        context={'dashboard': dashboard}
    )