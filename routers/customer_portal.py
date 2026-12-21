
import hmac
import secrets
import sqlite3
import re
from contextlib import closing
from pathlib import Path

from fastapi import APIRouter, Form, HTTPException, Query, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field
from typing import Literal

from database import get_connection
from services.dang_nhap import hash_password, get_current_user
from services.khach_hang_tich_diem import _phone, bat_dau_tham_gia, thong_tin_tich_diem
from services.sales_service import get_pos_products, calculate_cart
from services.online_order_service import (dat_hang_online, lay_danh_sach_don, khach_huy_don, tao_nhom_mua, tham_gia_nhom_mua, danh_sach_nhom_mua)
from services.product_image_service import cover_images
from services.catalog_service import list_catalog_page

router = APIRouter(tags=['Khách hàng'])
templates = Jinja2Templates(directory=str(Path(__file__).resolve().parents[1] / 'templates'))


def _session_token(request):
    if not request.session.get('khach_csrf'):
        request.session['khach_csrf'] = secrets.token_urlsafe(24)
    return request.session['khach_csrf']


def _check_token(request, token):
    expected = request.session.get('khach_csrf', '')
    if not token or not expected or not hmac.compare_digest(token, expected):
        raise HTTPException(403, 'Biểu mẫu không hợp lệ. Vui lòng tải lại trang.')


def _current_customer(request, conn):
    user = get_current_user(conn, request.session.get('ma_tai_khoan'))
    if user is None or user.get('vai_tro') != 'Khách hàng' or not user.get('ma_kh'):
        raise HTTPException(401, 'Bạn cần đăng nhập bằng tài khoản khách hàng.')
    return user


def _render_auth(request, page, error=None):
    return templates.TemplateResponse(request=request, name='customer/auth.html',
        context={'page': page, 'error': error, 'csrf_token': _session_token(request)})


def public_customer(request, conn):
    user = get_current_user(conn, request.session.get('ma_tai_khoan'))
    return user if user and user['vai_tro'] == 'Khách hàng' else None


def catalog_categories(conn):
    return [dict(row) for row in conn.execute("""
        SELECT d.ma_danh_muc, d.ten_danh_muc, COUNT(p.ma_sp) AS so_san_pham
        FROM DANH_MUC d LEFT JOIN SAN_PHAM p
          ON p.ma_danh_muc=d.ma_danh_muc AND p.trang_thai='dang_ban'
        GROUP BY d.ma_danh_muc, d.ten_danh_muc ORDER BY d.ten_danh_muc
    """)]


def catalog_products(conn, keyword='', ma_danh_muc=None):
    covers = cover_images(conn)
    return [
        {**p, 'anh_dai_dien': covers.get(p['ma_sp'])}
        for p in get_pos_products(conn, keyword)
        if ma_danh_muc is None or p['ma_danh_muc'] == ma_danh_muc
    ]


@router.get('/khach')
def customer_home(request: Request):
    with closing(get_connection()) as conn:
        user = public_customer(request, conn)
        categories = catalog_categories(conn)
        products = catalog_products(conn)
        featured = sorted(
            (p for p in products if p['so_luong_ton'] > 0),
            key=lambda p: (not bool(p['anh_dai_dien']), p['ma_sp'])
        )[:8]
    return templates.TemplateResponse(
        request=request, name='customer/home.html',
        context={'customer': user, 'csrf_token': _session_token(request),
                 'categories': categories, 'featured': featured}
    )


@router.get('/khach/san-pham')
def customer_shop(request: Request, keyword: str = '', ma_danh_muc: int | None = None):
    with closing(get_connection()) as conn:
        user = public_customer(request, conn)
        categories = catalog_categories(conn)
    if ma_danh_muc not in {c['ma_danh_muc'] for c in categories}:
        ma_danh_muc = None
    return templates.TemplateResponse(
        request=request, name='customer/shop.html',
        context={'customer': user, 'csrf_token': _session_token(request),
                 'categories': categories, 'keyword': keyword[:150], 'selected_category': ma_danh_muc}
    )


@router.get('/khach/dang-ky')
def registration_form(request: Request):
    return _render_auth(request, 'dang-ky')


@router.post('/khach/dang-ky')
def registration(request: Request,
    ho_ten: str = Form(...), so_dien_thoai: str = Form(...),
    ten_dang_nhap: str = Form(...),
    dia_chi: str = Form(''), mat_khau: str = Form(...),
    nhap_lai: str = Form(...), dong_y_tich_diem: bool = Form(False),
    csrf_token: str = Form(...)):
    _check_token(request, csrf_token)
    try:
        name = ho_ten.strip()
        phone = _phone(so_dien_thoai)
        addr = dia_chi.strip()
        username = ten_dang_nhap.strip()
        if not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{3,29}', username):
            raise ValueError('Tên đăng nhập phải từ 4 đến 30 ký tự, bắt đầu bằng chữ và chỉ gồm chữ không dấu, số hoặc dấu gạch dưới.')
        if not 2 <= len(name) <= 100 or not phone or len(addr) > 255:
            raise ValueError('Họ tên, số điện thoại hoặc địa chỉ chưa hợp lệ.')
        if len(mat_khau) < 8 or len(mat_khau) > 128:
            raise ValueError('Mật khẩu phải có từ 8 đến 128 ký tự.')
        if mat_khau != nhap_lai:
            raise ValueError('Hai mật khẩu không trùng nhau.')
        with closing(get_connection()) as conn:
            conn.execute('BEGIN IMMEDIATE')
            try:
                
                if conn.execute('SELECT 1 FROM KHACH_HANG WHERE so_dien_thoai=?', (phone,)).fetchone():
                    raise ValueError('Số điện thoại đã có hồ sơ. Vui lòng liên hệ cửa hàng để xác minh liên kết.')
                if conn.execute('SELECT 1 FROM TAI_KHOAN WHERE lower(ten_dang_nhap)=lower(?)', (username,)).fetchone():
                    raise ValueError('Tên đăng nhập đã được sử dụng. Vui lòng chọn tên khác.')
                if conn.execute('SELECT 1 FROM TAI_KHOAN WHERE ten_dang_nhap=?', (phone,)).fetchone():
                    raise ValueError('Số điện thoại đang được dùng làm tên đăng nhập của tài khoản cũ.')
                role = conn.execute("SELECT ma_vai_tro FROM VAI_TRO WHERE ten_vai_tro='Khách hàng'").fetchone()
                if not role:
                    raise ValueError('Hệ thống chưa khởi tạo vai trò Khách hàng.')
                acct = conn.execute('''INSERT INTO TAI_KHOAN(ma_vai_tro,ten_dang_nhap,mat_khau_hash,trang_thai)
                    VALUES(?,?,?,'hoat_dong')''', (role[0], username, hash_password(mat_khau)))
                row = conn.execute('''INSERT INTO KHACH_HANG(ma_tai_khoan,ho_ten,so_dien_thoai,dia_chi)
                    VALUES(?,?,?,?)''', (acct.lastrowid, name, phone, addr))
                if dong_y_tich_diem:
                    bat_dau_tham_gia(conn, row.lastrowid)
                conn.commit()
            except Exception:
                conn.rollback()
                raise
    except (ValueError, sqlite3.IntegrityError) as exc:
        return templates.TemplateResponse(request=request, name='customer/auth.html',
            context={'page': 'dang-ky', 'error': str(exc), 'csrf_token': _session_token(request)},
            status_code=400)
    return RedirectResponse('/dang-nhap?registered=1', status_code=303)


@router.get('/khach/dang-nhap', include_in_schema=False)
def legacy_customer_login(request: Request, registered: int = 0):
    # Keep old customer links valid while using one shared login page.
    dest = '/dang-nhap?registered=1' if registered == 1 else '/dang-nhap'
    return RedirectResponse(dest, status_code=303)


@router.post('/khach/dang-xuat')
def customer_logout(request: Request, csrf_token: str = Form(...)):
    _check_token(request, csrf_token)
    request.session.clear()
    return RedirectResponse('/khach', status_code=303)


@router.get('/khach/mua-chung')
def group_buy_page(request: Request):
    with closing(get_connection()) as conn:
        user = get_current_user(conn, request.session.get('ma_tai_khoan'))
        if not user or user['vai_tro'] != 'Khách hàng':
            return RedirectResponse('/dang-nhap', status_code=303)
    return templates.TemplateResponse(request=request, name='customer/group_buy.html',
        context={'customer': user, 'csrf_token': _session_token(request)})


@router.get('/khach/don-hang')
def my_order_page(request: Request):
    with closing(get_connection()) as conn:
        user = get_current_user(conn, request.session.get('ma_tai_khoan'))
        if not user or user['vai_tro'] != 'Khách hàng':
            return RedirectResponse('/dang-nhap', status_code=303)
        profile = conn.execute('SELECT ho_ten FROM KHACH_HANG WHERE ma_kh=?', (user['ma_kh'],)).fetchone()
        points = thong_tin_tich_diem(conn, user['ma_kh'])
    return templates.TemplateResponse(request=request, name='customer/orders.html',
        context={'customer': user, 'profile': profile, 'points': points,
                 'csrf_token': _session_token(request)})


@router.get('/khach/api/ho-so')
def my_profile(request: Request):
    with closing(get_connection()) as conn:
        user = _current_customer(request, conn)
        row = conn.execute('SELECT ho_ten, so_dien_thoai, dia_chi FROM KHACH_HANG WHERE ma_kh=?', (user['ma_kh'],)).fetchone()
        return dict(row) if row else {}


@router.get('/khach/api/san-pham')
def public_products(keyword: str = '', ma_danh_muc: int | None = None):
    with closing(get_connection()) as conn:
        return catalog_products(conn, keyword[:150], ma_danh_muc)


@router.get('/khach/api/danh-sach')
def public_catalog_page(
    keyword: str = Query('', max_length=150),
    ma_danh_muc: int | None = Query(None, gt=0),
    gia_min: int | None = Query(None, ge=0, le=9999999999),
    gia_max: int | None = Query(None, ge=0, le=9999999999),
    sort: Literal['default', 'price_asc', 'price_desc', 'name_asc', 'name_desc'] = 'default',
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=40),
):
    with closing(get_connection()) as conn:
        try:
            return list_catalog_page(
                conn, keyword=keyword, ma_danh_muc=ma_danh_muc,
                gia_min=gia_min, gia_max=gia_max,
                sort=sort, page=page, page_size=page_size,
            )
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc


class CartLine(BaseModel):
    ma_sp: int = Field(gt=0)
    so_luong: int = Field(gt=0)


class OnlineCart(BaseModel):
    items: list[CartLine] = Field(min_length=1)
    ma_km: int | None = Field(default=None, gt=0)
    ma_nhom_mua: str | None = Field(default=None, max_length=20)


class OnlineOrderInput(OnlineCart):
    ten_nguoi_nhan: str = Field(min_length=2, max_length=100)
    so_dien_thoai: str = Field(min_length=9, max_length=18)
    dia_chi: str = Field(default='', max_length=255)
    phuong_thuc: str
    hinh_thuc_nhan: Literal['giao_tan_noi', 'nhan_tai_cua_hang'] = 'giao_tan_noi'


def _check_ajax(request):
    if request.headers.get('x-requested-with') != 'XMLHttpRequest':
        raise HTTPException(403, 'Yêu cầu không hợp lệ.')


@router.post('/khach/api/gio-hang/tinh-tien')
def cart_preview(request: Request, data: OnlineCart):
    _check_ajax(request)
    with closing(get_connection()) as conn:
        try:
            summary = calculate_cart(conn, [i.model_dump() for i in data.items], data.ma_km)
            if data.ma_nhom_mua:
                user = _current_customer(request, conn)
                group = conn.execute("SELECT ma_nhom,ma_sp,giam_gia_pct,trang_thai FROM NHOM_MUA_CHUNG WHERE ma_moi=?", (data.ma_nhom_mua.strip().upper(),)).fetchone()
                if not group or group['trang_thai'] != 'dat_dieu_kien' or not conn.execute('SELECT 1 FROM THANH_VIEN_NHOM_MUA WHERE ma_nhom=? AND ma_kh=?', (group['ma_nhom'], user['ma_kh'])).fetchone():
                    raise ValueError('Mã nhóm chưa đủ điều kiện hoặc bạn chưa tham gia nhóm.')
                target = next((x for x in summary['items'] if x['ma_sp'] == group['ma_sp']), None)
                if not target: raise ValueError('Giỏ hàng cần có sản phẩm thuộc nhóm mua chung.')
                discount = int(max(0, target['thanh_tien'] - target['giam_gia']) * float(group['giam_gia_pct']) / 100)
                target['giam_gia'] += discount; summary['tien_giam'] += discount
                summary['tong_thanh_toan'] = max(0, summary['tong_thanh_toan'] - discount)
            return summary
        except (LookupError, ValueError) as exc:
            raise HTTPException(400, str(exc)) from exc


@router.post('/khach/api/dat-hang', status_code=201)
def place_order(request: Request, data: OnlineOrderInput):
    _check_ajax(request)
    with closing(get_connection()) as conn:
        user = _current_customer(request, conn)
        try:
            conn.execute('BEGIN IMMEDIATE')
            result = dat_hang_online(conn, ma_kh=user['ma_kh'],
                items=[i.model_dump() for i in data.items],
                ten_nguoi_nhan=data.ten_nguoi_nhan,
                so_dien_thoai=data.so_dien_thoai,
                dia_chi=data.dia_chi, phuong_thuc=data.phuong_thuc,
                hinh_thuc_nhan=data.hinh_thuc_nhan,
                ma_km=data.ma_km, ma_nhom_mua=data.ma_nhom_mua)
            conn.commit()
            return result
        except (ValueError, LookupError, sqlite3.IntegrityError) as exc:
            conn.rollback()
            raise HTTPException(400, str(exc)) from exc
        except Exception:
            conn.rollback()
            raise


@router.get('/khach/api/don-hang')
def my_orders(request: Request):
    with closing(get_connection()) as conn:
        user = _current_customer(request, conn)
        return lay_danh_sach_don(conn, ma_kh=user['ma_kh'])


class CancelOrderInput(BaseModel):
    ly_do: str = Field(min_length=3, max_length=500)

class CreateGroupInput(BaseModel):
    ma_sp: int = Field(gt=0)
    so_thanh_vien: int = Field(ge=2, le=50)
    giam_gia_pct: float = Field(ge=0, le=50)
    so_gio: int = Field(ge=1, le=168)

class JoinGroupInput(BaseModel):
    ma_moi: str = Field(min_length=4, max_length=20)

@router.post('/khach/api/don-hang/{ma_don}/huy')
def cancel_my_order(request: Request, ma_don: int, data: CancelOrderInput):
    _check_ajax(request)
    with closing(get_connection()) as conn:
        user = _current_customer(request, conn)
        try:
            conn.execute('BEGIN IMMEDIATE')
            result = khach_huy_don(conn, ma_don=ma_don, ma_kh=user['ma_kh'], ly_do=data.ly_do)
            conn.commit()
            return result
        except (ValueError, LookupError, sqlite3.IntegrityError) as exc:
            conn.rollback()
            raise HTTPException(400, str(exc)) from exc

@router.get('/khach/api/mua-chung')
def get_group_buys(request: Request):
    with closing(get_connection()) as conn:
        user = _current_customer(request, conn)
        return danh_sach_nhom_mua(conn, user['ma_kh'])

@router.post('/khach/api/mua-chung')
def create_group_buy(request: Request, data: CreateGroupInput):
    _check_ajax(request)
    with closing(get_connection()) as conn:
        user = _current_customer(request, conn)
        try:
            conn.execute('BEGIN IMMEDIATE')
            group_id, code = tao_nhom_mua(conn, ma_kh=user['ma_kh'], ma_sp=data.ma_sp,
                so_thanh_vien=data.so_thanh_vien, giam_gia_pct=data.giam_gia_pct, so_gio=data.so_gio)
            conn.commit()
            return {'ma_nhom': group_id, 'ma_moi': code, 'thong_bao': 'Đã tạo nhóm mua chung.'}
        except (ValueError, sqlite3.IntegrityError) as exc:
            conn.rollback()
            raise HTTPException(400, str(exc)) from exc

@router.post('/khach/api/mua-chung/tham-gia')
def join_group_buy(request: Request, data: JoinGroupInput):
    _check_ajax(request)
    with closing(get_connection()) as conn:
        user = _current_customer(request, conn)
        try:
            conn.execute('BEGIN IMMEDIATE')
            result = tham_gia_nhom_mua(conn, ma_kh=user['ma_kh'], ma_moi=data.ma_moi)
            conn.commit()
            return result
        except (ValueError, sqlite3.IntegrityError) as exc:
            conn.rollback()
            raise HTTPException(400, str(exc)) from exc
