
from contextlib import closing
from pathlib import Path

from fastapi import APIRouter, Form, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates

from database import get_connection
from services.dang_nhap import login, logout

router = APIRouter(tags=["Xác thực"])
templates = Jinja2Templates(directory=str(Path(__file__).resolve().parents[1] / "templates"))


@router.get("/admin/login", include_in_schema=False)
def trang_dang_nhap(request: Request):
    if request.session.get("ma_tai_khoan"):
        return RedirectResponse("/admin/dashboard", status_code=303)
    return templates.TemplateResponse(request=request, name="admin/login.html", context={"loi": None})


@router.post("/admin/login", include_in_schema=False)
def xu_ly_dang_nhap(
    request: Request,
    ten_dang_nhap: str = Form(...),
    mat_khau: str = Form(...),
):
    with closing(get_connection()) as conn:
        user = login(conn, ten_dang_nhap, mat_khau)
    if user is None:
        # Không tiết lộ tài khoản có tồn tại hay không.
        return templates.TemplateResponse(
            request=request, name="admin/login.html",
            context={"loi": "Tên đăng nhập hoặc mật khẩu không chính xác."},
            status_code=401,
        )
    request.session.clear()
    request.session["ma_tai_khoan"] = user["ma_tai_khoan"]
    return RedirectResponse("/admin/dashboard", status_code=303)


@router.post("/admin/logout", include_in_schema=False)
def xu_ly_dang_xuat(request: Request):
    logout(request.session)
    return RedirectResponse("/admin/login", status_code=303)
