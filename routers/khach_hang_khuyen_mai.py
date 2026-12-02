

from contextlib import closing
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
import sqlite3

from fastapi import APIRouter, HTTPException, Request
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field
from pathlib import Path

from database import get_connection
from services.phan_quyen_tsa import kiem_tra_quyen
from services.khach_hang_tich_diem import (
    tao_khach, sua_khach, bat_dau_tham_gia, ngung_tham_gia,
    thong_tin_tich_diem, doi_qua, danh_sach_khach
)

router = APIRouter(prefix='/admin', tags=['Khách hàng và khuyến mãi'])
ROOT = Path(__file__).resolve().parents[1]
templates = Jinja2Templates(directory=str(ROOT / 'templates'))


class KhachInput(BaseModel):
    ho_ten: str = Field(min_length=1, max_length=80)
    so_dien_thoai: str = Field(default='', max_length=24)
    dia_chi: str = Field(default='', max_length=255)
    tham_gia_tich_diem: bool = False
    dong_y: bool = False


class KhuyenMaiInput(BaseModel):
    ten_km: str = Field(min_length=1, max_length=150)
    loai_giam: str
    gia_tri_giam: float = Field(gt=0, le=1_000_000_000)
    ngay_bat_dau: date
    ngay_ket_thuc: date
    san_pham: list[int] = Field(min_length=1, max_length=200)


def _error(exc):
    if isinstance(exc, LookupError):
        return HTTPException(404, str(exc))
    return HTTPException(422, str(exc))


@router.get('/customers')
def customers_page(request: Request):
    with closing(get_connection()) as conn:
        kiem_tra_quyen(request, conn)
    return templates.TemplateResponse(request=request, name='admin/khach_hang.html')


@router.get('/api/customers')
def customers_list(request: Request, keyword: str = ''):
    with closing(get_connection()) as conn:
        kiem_tra_quyen(request, conn)
        return danh_sach_khach(conn, keyword)


@router.post('/api/customers', status_code=201)
def customers_add(request: Request, form: KhachInput):
    with closing(get_connection()) as conn:
        kiem_tra_quyen(request, conn)
        try:
            with conn:
                conn.execute('BEGIN IMMEDIATE')
                ma_kh = tao_khach(conn, form.ho_ten, form.so_dien_thoai,
                                  form.dia_chi, form.tham_gia_tich_diem, form.dong_y)
            return {'ma_kh': ma_kh}
        except (ValueError, LookupError, sqlite3.IntegrityError) as exc:
            raise _error(exc) from exc


@router.put('/api/customers/{ma_kh}')
def customers_update(request: Request, ma_kh: int, form: KhachInput):
    with closing(get_connection()) as conn:
        kiem_tra_quyen(request, conn)
        try:
            with conn:
                conn.execute('BEGIN IMMEDIATE')
                sua_khach(conn, ma_kh, form.ho_ten, form.so_dien_thoai, form.dia_chi)
            return {'ok': True}
        except (ValueError, LookupError, sqlite3.IntegrityError) as exc:
            raise _error(exc) from exc


@router.delete('/api/customers/{ma_kh}')
def customers_delete(request: Request, ma_kh: int):
    """Không xóa hồ sơ đã có hóa đơn hoặc lịch sử đổi quà."""
    with closing(get_connection()) as conn:
        kiem_tra_quyen(request, conn, chi_chu=True)
        try:
            with conn:
                conn.execute('BEGIN IMMEDIATE')
                if conn.execute('SELECT 1 FROM DON_HANG WHERE ma_kh=? LIMIT 1', (ma_kh,)).fetchone():
                    raise ValueError('Khách đã có hóa đơn. Không thể xóa vì phải giữ lịch sử giao dịch.')
                row = conn.execute('SELECT tham_gia_tich_diem,so_qua_da_doi FROM KHACH_HANG WHERE ma_kh=?', (ma_kh,)).fetchone()
                if not row:
                    raise LookupError('Không tìm thấy khách hàng.')
                if row[1]:
                    raise ValueError('Khách đã đổi quà; không thể xóa lịch sử.')
                conn.execute('DELETE FROM KHACH_HANG WHERE ma_kh=?', (ma_kh,))
            return {'ok': True}
        except (ValueError, LookupError, sqlite3.IntegrityError) as exc:
            raise _error(exc) from exc


@router.get('/api/customers/{ma_kh}/loyalty')
def customers_loyalty(request: Request, ma_kh: int):
    with closing(get_connection()) as conn:
        kiem_tra_quyen(request, conn)
        try:
            return thong_tin_tich_diem(conn, ma_kh)
        except LookupError as exc:
            raise _error(exc) from exc


@router.post('/api/customers/{ma_kh}/join')
def customers_join(request: Request, ma_kh: int, form: dict):
    with closing(get_connection()) as conn:
        kiem_tra_quyen(request, conn)
        if form.get('dong_y') is not True:
            raise HTTPException(422, 'Cần khách đồng ý tham gia tích điểm trước khi kích hoạt.')
        try:
            with conn:
                conn.execute('BEGIN IMMEDIATE')
                bat_dau_tham_gia(conn, ma_kh)
            return {'ok': True}
        except (ValueError, LookupError) as exc:
            raise _error(exc) from exc


@router.post('/api/customers/{ma_kh}/stop')
def customers_stop(request: Request, ma_kh: int):
    with closing(get_connection()) as conn:
        kiem_tra_quyen(request, conn)
        try:
            with conn:
                conn.execute('BEGIN IMMEDIATE')
                ngung_tham_gia(conn, ma_kh)
            return {'ok': True}
        except LookupError as exc:
            raise _error(exc) from exc


@router.post('/api/customers/{ma_kh}/redeem')
def customers_redeem(request: Request, ma_kh: int):
    with closing(get_connection()) as conn:
        kiem_tra_quyen(request, conn)
        try:
            with conn:
                conn.execute('BEGIN IMMEDIATE')
                state = doi_qua(conn, ma_kh)
            return {'ok': True, 'message': 'Đã trừ 10 điểm và ghi nhận trao 1 cuốn sổ tay.', 'loyalty': state}
        except (ValueError, LookupError) as exc:
            raise _error(exc) from exc


def _km_columns(conn):
    cols = {r[1] for r in conn.execute('PRAGMA table_info(KHUYEN_MAI)')}
    if not {'ma_km', 'ten_km', 'gia_tri_giam', 'ngay_bat_dau', 'ngay_ket_thuc'} <= cols:
        raise HTTPException(500, 'Cấu trúc bảng KHUYEN_MAI chưa tương thích, cần đối chiếu schema.sql.')
    if 'loai_giam' not in cols and 'ma_loai_giam' not in cols:
        raise HTTPException(500, 'Không tìm thấy loại giảm giá trong bảng KHUYEN_MAI.')
    return cols


def _loai_luu(conn, kind, cols):
    if kind not in ('phan_tram', 'so_tien'):
        raise ValueError('Loại giảm chỉ nhận phan_tram hoặc so_tien.')
    if 'loai_giam' in cols:
        return ('loai_giam', kind)
    rows = conn.execute('SELECT ma_loai_giam,ten_loai_giam FROM LOAI_GIAM_GIA').fetchall()
    for val, label in rows:
        label = str(label).lower()
        if (kind == 'phan_tram' and ('trăm' in label or 'tram' in label)) or (kind == 'so_tien' and ('tiền' in label or 'tien' in label)):
            return ('ma_loai_giam', val)
    raise ValueError('Không tìm thấy loại giảm tương ứng trong LOAI_GIAM_GIA.')


def _km_rows(conn):
    cols = _km_columns(conn)
    select_kind = 'km.loai_giam' if 'loai_giam' in cols else 'lg.ten_loai_giam'
    join_kind = '' if 'loai_giam' in cols else ' LEFT JOIN LOAI_GIAM_GIA lg ON lg.ma_loai_giam=km.ma_loai_giam '
    select_status = 'km.trang_thai' if 'trang_thai' in cols else "'Theo thời gian'"
    cur = conn.execute(f'''SELECT km.ma_km,km.ten_km,{select_kind},km.gia_tri_giam,
                km.ngay_bat_dau,km.ngay_ket_thuc,{select_status}
                FROM KHUYEN_MAI km {join_kind} ORDER BY km.ma_km DESC''')
    result = []
    for ma_km, ten, loai, gia_tri, start, end, status in cur:
        normalized = str(loai or '').casefold()
        kind = 'phan_tram' if 'trăm' in normalized or 'tram' in normalized or normalized == 'phan_tram' else 'so_tien'
        product_ids = [r[0] for r in conn.execute('SELECT ma_sp FROM SP_KHUYEN_MAI WHERE ma_km=? ORDER BY ma_sp', (ma_km,))]
        result.append({'ma_km':ma_km, 'ten_km':ten, 'loai_giam':kind,
                       'gia_tri_giam':gia_tri, 'ngay_bat_dau':str(start)[:10],
                       'ngay_ket_thuc':str(end)[:10], 'trang_thai':status,
                       'san_pham':product_ids})
    return result


def _validate_promotion(conn, form: KhuyenMaiInput):
    if not form.ten_km.strip():
        raise ValueError('Tên chương trình không được để trống.')
    if form.ngay_bat_dau > form.ngay_ket_thuc:
        raise ValueError('Ngày kết thúc phải bằng hoặc sau ngày bắt đầu.')
    val = Decimal(str(form.gia_tri_giam))
    if not val.is_finite() or val <= 0 or (form.loai_giam == 'phan_tram' and val > 100):
        raise ValueError('Giá trị giảm không hợp lệ (phần trăm tối đa 100).')
    ids = form.san_pham
    if not ids or len(set(ids)) != len(ids) or any(type(i) is not int or i <= 0 for i in ids):
        raise ValueError('Chọn ít nhất một sản phẩm hợp lệ, không trùng mã.')
    found = conn.execute(f"SELECT COUNT(*) FROM SAN_PHAM WHERE ma_sp IN ({','.join(['?']*len(ids))})", ids).fetchone()[0]
    if found != len(ids):
        raise ValueError('Có sản phẩm không tồn tại.')


def _promotion_write(conn, form: KhuyenMaiInput, ma_km=None):
    cols = _km_columns(conn)
    _validate_promotion(conn, form)
    kind_col, kind_value = _loai_luu(conn, form.loai_giam, cols)
    data = {'ten_km': form.ten_km.strip(), kind_col: kind_value,
            'gia_tri_giam': form.gia_tri_giam,
            'ngay_bat_dau': form.ngay_bat_dau.isoformat() + ' 00:00:00',
            'ngay_ket_thuc': form.ngay_ket_thuc.isoformat() + ' 23:59:59'}
    if ma_km is None and 'trang_thai' in cols:
        # Ưu tiên DEFAULT sẵn có trong schema, để tương thích trạng thái của Người 4.
        state_col = next(r for r in conn.execute('PRAGMA table_info(KHUYEN_MAI)') if r[1] == 'trang_thai')
        if state_col[3] and state_col[4] is None:  # NOT NULL và không có DEFAULT
            row = conn.execute('SELECT trang_thai FROM KHUYEN_MAI WHERE trang_thai IS NOT NULL LIMIT 1').fetchone()
            is_upper = not row or str(row[0]).isupper()
            data['trang_thai'] = 'HOAT_DONG' if is_upper else 'hoat_dong'
    if ma_km is None:
        names = ','.join(data)
        placeholders = ','.join('?' for _ in data)
        ma_km = conn.execute(f'INSERT INTO KHUYEN_MAI({names}) VALUES ({placeholders})', tuple(data.values())).lastrowid
    else:
        set_clause = ', '.join(f'{k}=?' for k in data)
        updated = conn.execute(f'UPDATE KHUYEN_MAI SET {set_clause} WHERE ma_km=?',
                               (*data.values(), ma_km)).rowcount
        if not updated:
            raise LookupError('Không tìm thấy chương trình khuyến mãi.')
        conn.execute('DELETE FROM SP_KHUYEN_MAI WHERE ma_km=?', (ma_km,))
    conn.executemany('INSERT INTO SP_KHUYEN_MAI(ma_sp,ma_km) VALUES (?,?)',
                     [(i, ma_km) for i in form.san_pham])
    return ma_km


@router.get('/promotions')
def promotions_page(request: Request):
    with closing(get_connection()) as conn:
        kiem_tra_quyen(request, conn, chi_chu=True)
    return templates.TemplateResponse(request=request, name='admin/khuyen_mai.html')


@router.get('/api/promotions')
def promotions_list(request: Request):
    with closing(get_connection()) as conn:
        kiem_tra_quyen(request, conn, chi_chu=True)
        return _km_rows(conn)


@router.get('/api/promotions/products')
def promotion_products(request: Request):
    with closing(get_connection()) as conn:
        kiem_tra_quyen(request, conn, chi_chu=True)
        return [{'ma_sp':r[0],'ten_sp':r[1]} for r in conn.execute('SELECT ma_sp,ten_sp FROM SAN_PHAM ORDER BY ten_sp LIMIT 500')]


@router.post('/api/promotions', status_code=201)
def promotions_add(request: Request, form: KhuyenMaiInput):
    with closing(get_connection()) as conn:
        kiem_tra_quyen(request, conn, chi_chu=True)
        try:
            with conn:
                conn.execute('BEGIN IMMEDIATE')
                ma_km = _promotion_write(conn, form)
            return {'ma_km': ma_km}
        except (ValueError, LookupError, sqlite3.IntegrityError, sqlite3.OperationalError) as exc:
            raise _error(exc) from exc


@router.put('/api/promotions/{ma_km}')
def promotions_update(request: Request, ma_km: int, form: KhuyenMaiInput):
    with closing(get_connection()) as conn:
        kiem_tra_quyen(request, conn, chi_chu=True)
        try:
            with conn:
                conn.execute('BEGIN IMMEDIATE')
                _promotion_write(conn, form, ma_km)
            return {'ok': True}
        except (ValueError, LookupError, sqlite3.IntegrityError, sqlite3.OperationalError) as exc:
            raise _error(exc) from exc


@router.post('/api/promotions/{ma_km}/stop')
def promotions_stop(request: Request, ma_km: int):
    """Kết thúc sớm chương trình; không xóa chứng từ hay sản phẩm liên kết."""
    with closing(get_connection()) as conn:
        kiem_tra_quyen(request, conn, chi_chu=True)
        cols = _km_columns(conn)
        try:
            with conn:
                conn.execute('BEGIN IMMEDIATE')
                row = conn.execute('SELECT ngay_bat_dau FROM KHUYEN_MAI WHERE ma_km=?', (ma_km,)).fetchone()
                if not row:
                    raise LookupError('Không tìm thấy chương trình.')
                # Dùng khoảng ngày đã hết hạn để tránh phụ thuộc mã trạng thái
                # khác nhau giữa các phiên bản schema; không xóa lịch sử.
                yesterday = (datetime.now() - timedelta(days=1)).strftime('%Y-%m-%d 23:59:59')
                old_start = str(row[0])
                if old_start > yesterday:
                    conn.execute('UPDATE KHUYEN_MAI SET ngay_bat_dau=?, ngay_ket_thuc=? WHERE ma_km=?',
                                 (yesterday[:10] + ' 00:00:00', yesterday, ma_km))
                else:
                    conn.execute('UPDATE KHUYEN_MAI SET ngay_ket_thuc=? WHERE ma_km=?',
                                 (yesterday, ma_km))
            return {'ok':True}
        except (LookupError, sqlite3.IntegrityError) as exc:
            raise _error(exc) from exc
