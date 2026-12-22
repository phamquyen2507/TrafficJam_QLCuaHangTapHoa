import hmac
import re
import secrets
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Form, HTTPException, Query, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field, StrictInt

from database import get_connection
from services import khach_hang_tich_diem as rewards, group_buy, customer_notifications, group_campaigns
from services.catalog_service import list_catalog_page
from services.dang_nhap import get_current_user, hash_password
from services.khach_hang_tich_diem import _phone, bat_dau_tham_gia
from services.online_order_service import dat_hang_online, lay_danh_sach_don, customer_cancel
from services.product_image_service import cover_images
from services.sales_service import calculate_cart, get_pos_products

router = APIRouter(tags=["Khách hàng"])
templates = Jinja2Templates(directory=str(Path(__file__).resolve().parents[1] / "templates"))


def _session_token(request):
    if not request.session.get("khach_csrf"):
        request.session["khach_csrf"] = secrets.token_urlsafe(24)
    return request.session["khach_csrf"]


def _check_token(request, token):
    expected = request.session.get("khach_csrf", "")
    if not token or not expected or not hmac.compare_digest(token, expected):
        raise HTTPException(403, "Biểu mẫu không hợp lệ. Vui lòng tải lại trang.")


def _current_customer(request, conn):
    user = get_current_user(conn, request.session.get("ma_tai_khoan"))
    if user is None or user.get("vai_tro") != "Khách hàng" or not user.get("ma_kh"):
        raise HTTPException(401, "Bạn cần đăng nhập bằng tài khoản khách hàng.")
    return user


def _render_auth(request, page, error=None):
    return templates.TemplateResponse(
        request=request,
        name="customer/auth.html",
        context={"page": page, "error": error, "csrf_token": _session_token(request)},
    )


def public_customer(request, conn):
    user = get_current_user(conn, request.session.get("ma_tai_khoan"))
    return user if user and user["vai_tro"] == "Khách hàng" else None


def catalog_categories(conn):
    return [
        dict(row)
        for row in conn.execute("""
        SELECT d.ma_danh_muc, d.ten_danh_muc, COUNT(p.ma_sp) AS so_san_pham
        FROM DANH_MUC d LEFT JOIN SAN_PHAM p
          ON p.ma_danh_muc=d.ma_danh_muc AND p.trang_thai='dang_ban'
        GROUP BY d.ma_danh_muc, d.ten_danh_muc ORDER BY d.ten_danh_muc
    """)
    ]


def catalog_products(conn, keyword="", ma_danh_muc=None):
    covers = cover_images(conn)
    return [
        {**p, "anh_dai_dien": covers.get(p["ma_sp"])}
        for p in get_pos_products(conn, keyword)
        if ma_danh_muc is None or p["ma_danh_muc"] == ma_danh_muc
    ]


@router.get("/khach")
def customer_home(request: Request):
    with closing(get_connection()) as conn:
        user = public_customer(request, conn)
        categories = catalog_categories(conn)
        products = catalog_products(conn)
        featured = sorted(
            (p for p in products if p["so_luong_ton"] > 0),
            key=lambda p: (not bool(p["anh_dai_dien"]), p["ma_sp"]),
        )[:8]
    return templates.TemplateResponse(
        request=request,
        name="customer/home.html",
        context={
            "customer": user,
            "csrf_token": _session_token(request),
            "categories": categories,
            "featured": featured,
        },
    )


@router.get("/khach/san-pham")
def customer_shop(request: Request, keyword: str = "", ma_danh_muc: int | None = None):
    with closing(get_connection()) as conn:
        user = public_customer(request, conn)
        categories = catalog_categories(conn)
    if ma_danh_muc not in {c["ma_danh_muc"] for c in categories}:
        ma_danh_muc = None
    return templates.TemplateResponse(
        request=request,
        name="customer/shop.html",
        context={
            "customer": user,
            "csrf_token": _session_token(request),
            "categories": categories,
            "keyword": keyword[:150],
            "selected_category": ma_danh_muc,
        },
    )


@router.get("/khach/dang-ky")
def registration_form(request: Request):
    return _render_auth(request, "dang-ky")


@router.post("/khach/dang-ky")
def registration(
    request: Request,
    ho_ten: str = Form(...),
    so_dien_thoai: str = Form(...),
    ten_dang_nhap: str = Form(...),
    email: str = Form(...),
    dong_y_chinh_sach: bool = Form(False),
    dia_chi: str = Form(...),
    mat_khau: str = Form(...),
    nhap_lai: str = Form(...),
    dong_y_tich_diem: bool = Form(False),
    csrf_token: str = Form(...),
):
    _check_token(request, csrf_token)
    try:
        if not dong_y_chinh_sach:
            raise ValueError("Bạn cần đồng ý với chính sách bảo mật và quyền riêng tư để đăng ký.")
        name = ho_ten.strip()
        phone = _phone(so_dien_thoai)
        addr = dia_chi.strip()
        email = email.strip().lower()
        if len(email) > 254 or not re.fullmatch(r"[^\s@]+@[^\s@.]+(?:\.[^\s@.]+)+", email):
            raise ValueError("Email không hợp lệ.")
        username = ten_dang_nhap.strip()
        if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{3,29}", username):
            raise ValueError(
                "Tên đăng nhập phải từ 4 đến 30 ký tự, bắt đầu bằng chữ và chỉ gồm chữ không dấu, số hoặc dấu gạch dưới."
            )
        if (
            not 2 <= len(name) <= 100
            or not phone
            or not 5 <= len(addr) <= 255
            or not any(a.isalpha() for a in name)
        ):
            raise ValueError("Họ tên, số điện thoại hoặc địa chỉ chưa hợp lệ.")
        if len(mat_khau.strip()) < 8 or len(mat_khau) > 128:
            raise ValueError("Mật khẩu phải có từ 8 đến 128 ký tự.")
        if mat_khau != nhap_lai:
            raise ValueError("Hai mật khẩu không trùng nhau.")
        with closing(get_connection()) as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                if conn.execute("SELECT 1 FROM KHACH_HANG WHERE so_dien_thoai=?", (phone,)).fetchone():
                    raise ValueError(
                        "Số điện thoại đã có hồ sơ. Vui lòng liên hệ cửa hàng để xác minh liên kết."
                    )
                if conn.execute(
                    "SELECT 1 FROM TAI_KHOAN WHERE lower(ten_dang_nhap)=lower(?)", (username,)
                ).fetchone():
                    raise ValueError("Tên đăng nhập đã được sử dụng. Vui lòng chọn tên khác.")
                if conn.execute("SELECT 1 FROM TAI_KHOAN WHERE ten_dang_nhap=?", (phone,)).fetchone():
                    raise ValueError("Số điện thoại đang được dùng làm tên đăng nhập của tài khoản cũ.")
                role = conn.execute(
                    "SELECT ma_vai_tro FROM VAI_TRO WHERE ten_vai_tro='Khách hàng'"
                ).fetchone()
                if not role:
                    raise ValueError("Hệ thống chưa khởi tạo vai trò Khách hàng.")
                acct = conn.execute(
                    """INSERT INTO TAI_KHOAN(ma_vai_tro,ten_dang_nhap,mat_khau_hash,trang_thai)
                    VALUES(?,?,?,'hoat_dong')""",
                    (role[0], username, hash_password(mat_khau)),
                )
                row = conn.execute(
                    """INSERT INTO KHACH_HANG(ma_tai_khoan,ho_ten,so_dien_thoai,dia_chi)
                    VALUES(?,?,?,?)""",
                    (acct.lastrowid, name, phone, addr),
                )
                conn.execute(
                    "UPDATE KHACH_HANG SET email=?,dong_y_chinh_sach=?,thoi_gian_dong_y=CASE WHEN ? THEN CURRENT_TIMESTAMP END WHERE ma_kh=?",
                    (email, dong_y_chinh_sach, dong_y_chinh_sach, row.lastrowid),
                )
                if dong_y_tich_diem:
                    bat_dau_tham_gia(conn, row.lastrowid)
                conn.commit()
            except Exception:
                conn.rollback()
                raise
    except (ValueError, sqlite3.IntegrityError) as exc:
        return templates.TemplateResponse(
            request=request,
            name="customer/auth.html",
            context={"page": "dang-ky", "error": str(exc), "csrf_token": _session_token(request)},
            status_code=400,
        )
    return RedirectResponse("/dang-nhap?registered=1", status_code=303)


@router.get("/khach/dang-nhap", include_in_schema=False)
def legacy_customer_login(request: Request, registered: int = 0):
    # Keep old customer links valid while using one shared login page.
    dest = "/dang-nhap?registered=1" if registered == 1 else "/dang-nhap"
    return RedirectResponse(dest, status_code=303)


@router.post("/khach/dang-xuat")
def customer_logout(request: Request, csrf_token: str = Form(...)):
    _check_token(request, csrf_token)
    request.session.clear()
    return RedirectResponse("/khach", status_code=303)


@router.get("/khach/tai-khoan")
@router.get("/khach/mini-game")
def member_page(request: Request):
    game = request.url.path == "/khach/mini-game"
    with closing(get_connection()) as conn:
        user = get_current_user(conn, request.session.get("ma_tai_khoan"))
        if not user or user["vai_tro"] != "Khách hàng" or not user.get("ma_kh"):
            return RedirectResponse("/dang-nhap", status_code=303)
        key = user["ma_kh"]
        context = {"customer": user, "csrf_token": _session_token(request)}
        if game:
            consent = conn.execute("SELECT dong_y_chinh_sach,tham_gia_tich_diem FROM KHACH_HANG WHERE ma_kh=?",(key,)).fetchone()
            if not consent or not all(consent):
                return RedirectResponse("/khach/tai-khoan", status_code=303)
            context.update(rewards.card_state(conn, key))
        else:
            context["profile"] = conn.execute(
                "SELECT ho_ten,so_dien_thoai,email,dia_chi FROM KHACH_HANG WHERE ma_kh=?", (key,)
            ).fetchone()
    return templates.TemplateResponse(
        request=request,
        name="customer/cards.html" if game else "customer/account.html",
        context=context,
        headers={"Cache-Control": "no-store"},
    )


@router.get("/khach/don-hang")
def my_order_page(request: Request):
    with closing(get_connection()) as conn:
        user = get_current_user(conn, request.session.get("ma_tai_khoan"))
        if not user or user["vai_tro"] != "Khách hàng":
            return RedirectResponse("/dang-nhap", status_code=303)
        profile = conn.execute(
            "SELECT ho_ten FROM KHACH_HANG WHERE ma_kh=?", (user["ma_kh"],)
        ).fetchone()
    return templates.TemplateResponse(
        request=request,
        name="customer/orders.html",
        context={
            "customer": user,
            "profile": profile,
            "csrf_token": _session_token(request),
        },
    )


@router.get("/khach/api/ho-so")
def my_profile(request: Request):
    with closing(get_connection()) as conn:
        user = _current_customer(request, conn)
        row = conn.execute(
            "SELECT ho_ten, so_dien_thoai, dia_chi FROM KHACH_HANG WHERE ma_kh=?", (user["ma_kh"],)
        ).fetchone()
        return dict(row) if row else {}


@router.get("/khach/api/san-pham")
def public_products(keyword: str = "", ma_danh_muc: int | None = None):
    with closing(get_connection()) as conn:
        return catalog_products(conn, keyword[:150], ma_danh_muc)


@router.get("/khach/api/danh-sach")
def public_catalog_page(
    keyword: str = Query("", max_length=150),
    ma_danh_muc: int | None = Query(None, gt=0),
    gia_min: int | None = Query(None, ge=0, le=9999999999),
    gia_max: int | None = Query(None, ge=0, le=9999999999),
    sort: Literal["default", "price_asc", "price_desc", "name_asc", "name_desc"] = "default",
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=40),
):
    with closing(get_connection()) as conn:
        try:
            return list_catalog_page(
                conn,
                keyword=keyword,
                ma_danh_muc=ma_danh_muc,
                gia_min=gia_min,
                gia_max=gia_max,
                sort=sort,
                page=page,
                page_size=page_size,
            )
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc


class CartLine(BaseModel):
    ma_sp: int = Field(gt=0)
    so_luong: int = Field(gt=0)


class OnlineCart(BaseModel):
    voucher: str | None = Field(None, max_length=64)
    items: list[CartLine] = Field(min_length=1)
    ma_km: int | None = Field(default=None, gt=0)


class OnlineOrderInput(OnlineCart):
    ten_nguoi_nhan: str = Field(min_length=2, max_length=100)
    so_dien_thoai: str = Field(min_length=9, max_length=18)
    dia_chi: str = Field(default="", max_length=255)
    phuong_thuc: str
    hinh_thuc_nhan: Literal["giao_tan_noi", "nhan_tai_cua_hang"] = "giao_tan_noi"


def _check_ajax(request):
    if request.headers.get("x-requested-with") != "XMLHttpRequest":
        raise HTTPException(403, "Yêu cầu không hợp lệ.")


@router.post("/khach/api/gio-hang/tinh-tien")
def cart_preview(request: Request, data: OnlineCart):
    _check_ajax(request)
    with closing(get_connection()) as conn:
        try:
            return calculate_cart(
                conn,
                [i.model_dump() for i in data.items],
                data.ma_km,
                _current_customer(request, conn)["ma_kh"] if data.voucher else None,
                data.voucher,
            )
        except (LookupError, ValueError) as exc:
            raise HTTPException(400, str(exc)) from exc


@router.post("/khach/api/dat-hang", status_code=201)
def place_order(request: Request, data: OnlineOrderInput):
    _check_ajax(request)
    with closing(get_connection()) as conn:
        user = _current_customer(request, conn)
        try:
            conn.execute("BEGIN IMMEDIATE")
            result = dat_hang_online(
                conn,
                ma_kh=user["ma_kh"],
                items=[i.model_dump() for i in data.items],
                ten_nguoi_nhan=data.ten_nguoi_nhan,
                so_dien_thoai=data.so_dien_thoai,
                dia_chi=data.dia_chi,
                phuong_thuc=data.phuong_thuc,
                hinh_thuc_nhan=data.hinh_thuc_nhan,
                ma_km=data.ma_km,
                voucher=data.voucher,
            )
            conn.commit()
            return result
        except (ValueError, LookupError, sqlite3.IntegrityError) as exc:
            conn.rollback()
            raise HTTPException(400, str(exc)) from exc
        except Exception:
            conn.rollback()
            raise


@router.get("/khach/api/don-hang")
def my_orders(request: Request):
    with closing(get_connection()) as conn:
        user = _current_customer(request, conn)
        return lay_danh_sach_don(conn, ma_kh=user["ma_kh"])


@router.get("/khach/api/thanh-vien")
def membership(request: Request):
    with closing(get_connection()) as c:
        k = _current_customer(request, c)["ma_kh"]
        result = rewards.state(c, k)
        # Only the account screen needs the rank boundaries and calendar.
        # Read-only presentation data; the existing reward rules stay unchanged.
        if request.query_params.get("view") == "account" and result["dong_y"] and result["tham_gia"]:
            ranks = rewards.rows(c, "SELECT ten_hang,nguong_tu_vnd,nguong_den_vnd FROM HANG ORDER BY thu_tu_hang")
            current = next((i for i, r in enumerate(ranks) if r["ten_hang"] == result["hang"]), None)
            result["account_display"] = {
                "today": str(rewards.today()),
                "rank_start": ranks[current]["nguong_tu_vnd"] if current is not None else None,
                "next_rank": ranks[current + 1] if current is not None and current + 1 < len(ranks) else None,
                "checkins": rewards.rows(c, "SELECT ngay_diem_danh,diem FROM DIEM_DANH WHERE ma_kh=? ORDER BY ngay_diem_danh", (k,)),
            }
        return result


@router.post("/khach/api/thanh-vien/{action}")
def reward_action(request: Request, action: str, data: dict):
    _check_ajax(request)
    with closing(get_connection()) as c, c:
        c.execute("BEGIN IMMEDIATE")
        k = _current_customer(request, c)["ma_kh"]
        if action == "dong-y" and data.get("dong_y") is True:
            c.execute(
                "UPDATE KHACH_HANG SET dong_y_chinh_sach=1,thoi_gian_dong_y=CURRENT_TIMESTAMP WHERE ma_kh=? AND dong_y_chinh_sach=0",
                (k,),
            )
            return {"message": "Đã ghi nhận đồng ý."}
        try:
            if action == "tham-gia" and data.get("dong_y") is True:
                if not c.execute("SELECT 1 FROM KHACH_HANG WHERE ma_kh=? AND dong_y_chinh_sach=1",(k,)).fetchone():
                    raise ValueError("Cần đồng ý chính sách quyền riêng tư trước.")
                rewards.bat_dau_tham_gia(c,k)
                return {"message":"Đã đồng ý tham gia tích điểm."}
            return {"message": rewards.play(c, k, action, data)}
        except (ValueError, sqlite3.IntegrityError, sqlite3.ProgrammingError, OverflowError) as e:
            raise HTTPException(400, str(e)) from e

# Mua chung: same customer session/CSRF conventions as regular online orders.
class GroupCreate(BaseModel):
    ma_sp: int | None = Field(default=None,gt=0, strict=True)
    campaign_id: int | None = Field(default=None,gt=0,strict=True)
    product_ids: list[StrictInt] | None = Field(default=None,max_length=20)
    so_thanh_vien: int = Field(ge=2, le=10, strict=True)
    so_gio: int = Field(ge=1, le=24, strict=True)
    gia_xac_nhan: int = Field(ge=0, strict=True)
    dong_y: Literal[True]

class GroupJoin(BaseModel):
    ma_moi: str = Field(min_length=1,max_length=32)
    gia_xac_nhan: int = Field(ge=0, strict=True)
    dong_y: Literal[True]

class GroupCode(BaseModel):
    ma_moi: str = Field(min_length=1,max_length=32)

@router.get("/khach/mua-chung")
def group_page(request: Request):
    with closing(get_connection()) as c:
        user=public_customer(request,c)
    if not user:
        return RedirectResponse("/dang-nhap",status_code=303)
    return templates.TemplateResponse(request=request,name="customer/group_buy.html",
        context={"customer":user,"csrf_token":_session_token(request)})

@router.get("/khach/api/mua-chung")
def group_list(request: Request, ma_moi: str | None = Query(None,max_length=32)):
    with closing(get_connection()) as c:
        k=_current_customer(request,c)["ma_kh"]
        return group_buy.list_groups(c,k,ma_moi.strip().upper() if ma_moi else None)

@router.get("/khach/api/mua-chung/chuong-trinh")
def group_campaign_list(request: Request):
    with closing(get_connection()) as c:
        _current_customer(request,c)
        return group_campaigns.list_campaigns(c,public=True)


@router.get("/khach/api/mua-chung/san-pham")
def group_products(request: Request):
    with closing(get_connection()) as c:
        _current_customer(request,c)
        return group_buy.products(c)

def _group_write(request,action):
    _check_ajax(request)
    _check_token(request,request.headers.get("x-csrf-token"))
    with closing(get_connection()) as c:
        k=_current_customer(request,c)["ma_kh"]
        try:
            c.execute("BEGIN IMMEDIATE")
            result=action(c,k)
            c.commit()
            return result
        except (ValueError,LookupError,sqlite3.IntegrityError) as exc:
            c.rollback()
            raise HTTPException(400,str(exc)) from exc

@router.post("/khach/api/mua-chung",status_code=201)
def group_create(request: Request,data: GroupCreate):
    return _group_write(request,lambda c,k: group_buy.create(c,k,data.ma_sp,data.so_thanh_vien,data.so_gio,data.gia_xac_nhan,data.campaign_id,data.product_ids))

@router.post("/khach/api/mua-chung/tham-gia")
def group_join(request: Request,data: GroupJoin):
    return _group_write(request,lambda c,k: group_buy.join(c,k,data.ma_moi.strip().upper(),data.gia_xac_nhan))

@router.post("/khach/api/mua-chung/roi-nhom")
def group_leave(request: Request,data: GroupCode):
    return _group_write(request,lambda c,k: group_buy.leave(c,k,data.ma_moi.strip().upper()))

class CancelReason(BaseModel):
    ly_do: str = Field(default="Khách hàng hủy đơn",min_length=1,max_length=300)


@router.post("/khach/api/don-hang/{ma_don}/huy")
def cancel_customer_order(request: Request,ma_don: int,data: CancelReason | None = None):
    reason=data.ly_do if data else "Khách hàng hủy đơn"
    return _group_write(request,lambda c,k: customer_cancel(c,ma_don,k,reason))


@router.get("/khach/api/thong-bao")
def customer_notifications_list(request: Request):
    with closing(get_connection()) as c:
        k=_current_customer(request,c)["ma_kh"]
        with c:
            c.execute("BEGIN IMMEDIATE")
            group_buy.expire(c)
            return customer_notifications.list_notifications(c,k)


@router.post("/khach/api/thong-bao/{ma_tb}/da-doc")
def customer_notification_read(request: Request,ma_tb: int):
    return _group_write(request,lambda c,k: customer_notifications.mark_read(c,k,ma_tb))
