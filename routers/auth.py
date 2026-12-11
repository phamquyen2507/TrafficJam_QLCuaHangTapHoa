
import hmac
import secrets
from contextlib import closing
from pathlib import Path

from fastapi import APIRouter, Form, HTTPException, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates

from database import get_connection
from services.dang_nhap import get_current_user, login, logout

router = APIRouter(tags=["Xác thực"])
templates = Jinja2Templates(directory=str(Path(__file__).resolve().parents[1] / "templates"))


def _login_csrf(request: Request):
 
    token = request.session.get("khach_csrf")
    if not token:
        token = secrets.token_urlsafe(24)
        request.session["khach_csrf"] = token
    return token


def _success_redirect(user):
    if user["vai_tro"] == "Khách hàng":
        return "/khach"
    if user.get("ma_nv") and user["vai_tro"] in (
        "Quản trị viên", "Nhân viên", "Nhân viên bán hàng", "Nhân viên kho"
    ):
        return "/admin/dashboard"
   
    return None


def _render_login(request: Request, *, error=None, registered=False, status_code=200):
    return templates.TemplateResponse(
        request=request, name="customer/auth.html",
        context={"page": "dang-nhap", "error": error, "registered": registered,
                 "csrf_token": _login_csrf(request)},
        status_code=status_code,
    )


@router.get("/dang-nhap", include_in_schema=False)
def shared_login_page(request: Request, registered: int = 0):
    account = request.session.get("ma_tai_khoan")
    if account:
        with closing(get_connection()) as conn:
            user = get_current_user(conn, account)
        if user:
            target = _success_redirect(user)
            if target:
                return RedirectResponse(target, status_code=303)
    return _render_login(request, registered=registered == 1)


@router.get("/admin/login", include_in_schema=False)
def legacy_admin_login(request: Request):
    
    return RedirectResponse("/dang-nhap", status_code=303)


@router.post("/dang-nhap", include_in_schema=False)
@router.post("/admin/login", include_in_schema=False)
def shared_login_submit(request: Request,
    ten_dang_nhap: str = Form(...), mat_khau: str = Form(...),
    csrf_token: str = Form(...)):
    expected = request.session.get("khach_csrf", "")
    if not csrf_token or not expected or not hmac.compare_digest(csrf_token, expected):
        raise HTTPException(status_code=403, detail="Biểu mẫu không hợp lệ. Hãy tải lại trang đăng nhập.")
    with closing(get_connection()) as conn:
        user = login(conn, ten_dang_nhap, mat_khau)
    target = _success_redirect(user) if user else None
    if target is None:
        return _render_login(request, error="Tên đăng nhập hoặc mật khẩu không chính xác.", status_code=401)
    request.session.clear()
    request.session["ma_tai_khoan"] = user["ma_tai_khoan"]
    return RedirectResponse(target, status_code=303)


@router.post("/admin/logout", include_in_schema=False)
def admin_logout(request: Request):
    logout(request.session)
    return RedirectResponse("/dang-nhap", status_code=303)
