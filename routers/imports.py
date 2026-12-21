from contextlib import contextmanager
from datetime import date
from pathlib import Path
import sqlite3

from fastapi import APIRouter, HTTPException, Request
from fastapi.templating import Jinja2Templates
from fastapi.responses import Response
from services.purchase_pdf import render_purchase_pdf, money
from pydantic import BaseModel, Field

from database import get_connection
from services.dang_nhap import check_permission, get_current_employee_id
from services.purchase_service import (
    DongNhap, PhieuNhap, chi_tiet_phieu_nhap, danh_sach_phieu_nhap,
    get_purchase_summary, lap_phieu_nhap, lay_ton_hien_tai,
    luu_nha_cung_cap, tim_nha_cung_cap, tim_san_pham_nhap,
    xac_nhan_phieu_nhap, xoa_nha_cung_cap,
)

router = APIRouter(prefix='/admin', tags=['Nhà cung cấp và nhập hàng'])
templates = Jinja2Templates(directory=str(Path(__file__).resolve().parents[1] / 'templates'))


@contextmanager
def authorized_connection(request):
    conn = get_connection()
    try:
        account_id = request.session.get('ma_tai_khoan')
        if not account_id:
            raise HTTPException(401, 'Vui lòng đăng nhập.')
        if not check_permission(conn, account_id, 'PHIEU_NHAP_LAP'):
            raise HTTPException(403, 'Bạn không có quyền quản lý nhập hàng.')
        employee_id = get_current_employee_id(conn, account_id)
        if employee_id is None:
            raise HTTPException(403, 'Tài khoản chưa liên kết với nhân viên.')
        yield conn, employee_id
    except (ValueError, LookupError) as exc:
        raise HTTPException(422, str(exc)) from exc
    except sqlite3.IntegrityError as exc:
        raise HTTPException(409, 'Dữ liệu đang được sử dụng hoặc liên kết không hợp lệ.') from exc
    except sqlite3.OperationalError as exc:
        if 'locked' in str(exc).lower():
            raise HTTPException(409, 'Dữ liệu đang được cập nhật. Vui lòng thử lại.') from exc
        raise
    finally:
        conn.close()


class SupplierInput(BaseModel):
    ten_ncc: str = Field(min_length=1, max_length=150)
    so_dien_thoai: str = Field(min_length=1, max_length=24)
    dia_chi: str = Field(default='', max_length=255)
    email: str = Field(min_length=1, max_length=254)
    ghi_chu: str = Field(default='', max_length=1000)
    trang_thai: str = 'hoat_dong'


class ImportLine(BaseModel):
    ma_sp: int = Field(gt=0, strict=True)
    so_luong: int = Field(gt=0, le=1000000, strict=True)
    don_gia_nhap: str = Field(min_length=1, max_length=30)
    han_su_dung: date | None = None
    ngay_san_xuat: date | None = None


class ImportInput(BaseModel):
    ma_ncc: int = Field(gt=0, strict=True)
    ngay_nhap: date
    ghi_chu: str = Field(default='', max_length=1000)
    san_pham: list[ImportLine] = Field(min_length=1, max_length=200)


@router.get('/suppliers')
@router.get('/imports')
@router.get('/imports/report')
def import_page(request: Request):
    with authorized_connection(request):
        pass
    return templates.TemplateResponse(request=request, name='admin/imports.html')


@router.get('/api/suppliers')
def list_suppliers(request: Request, keyword: str = ''):
    with authorized_connection(request) as (conn, _):
        return tim_nha_cung_cap(conn, keyword)


@router.post('/api/suppliers', status_code=201)
def create_supplier(request: Request, form: SupplierInput):
    with authorized_connection(request) as (conn, _):
        return {'ma_ncc': luu_nha_cung_cap(conn, **form.model_dump())}


@router.put('/api/suppliers/{supplier_id}')
def edit_supplier(supplier_id: int, request: Request, form: SupplierInput):
    with authorized_connection(request) as (conn, _):
        return {'ma_ncc': luu_nha_cung_cap(conn, **form.model_dump(), ma_ncc=supplier_id)}


@router.delete('/api/suppliers/{supplier_id}')
def delete_supplier(supplier_id: int, request: Request):
    with authorized_connection(request) as (conn, _):
        xoa_nha_cung_cap(conn, supplier_id)
        return {'ok': True}


@router.get('/api/imports/products')
def search_import_products(request: Request, keyword: str = ''):
    with authorized_connection(request) as (conn, _):
        products = tim_san_pham_nhap(conn, keyword)
        result = []
        for product in products:
            last_price = conn.execute("""SELECT c.don_gia_nhap
                FROM CT_PHIEU_NHAP c JOIN PHIEU_NHAP p ON p.ma_phieu_nhap=c.ma_phieu_nhap
                WHERE c.ma_sp=? AND p.trang_thai='da_xac_nhan'
                ORDER BY date(p.ngay_nhap) DESC, p.ma_phieu_nhap DESC LIMIT 1""",
                (product['ma_sp'],)).fetchone()
            result.append({**product,
                           'so_luong_ton': lay_ton_hien_tai(conn, product['ma_sp']),
                           'gia_nhap_gan_nhat': last_price[0] if last_price else None})
        return result


@router.get('/api/imports/summary')
def purchase_summary(request: Request, tu_ngay: str, den_ngay: str, ma_ncc: int | None = None):
    with authorized_connection(request) as (conn, _):
        return get_purchase_summary(conn, tu_ngay, den_ngay, ma_ncc)


@router.get('/api/imports')
def list_imports(request: Request, tu_ngay: str, den_ngay: str,
                 ma_ncc: int | None = None, trang_thai: str | None = None, keyword: str = ''):
    with authorized_connection(request) as (conn, _):
        receipts = danh_sach_phieu_nhap(conn, tu_ngay, den_ngay, ma_ncc, trang_thai)
        suppliers = {row['ma_ncc']: row['ten_ncc'] for row in conn.execute('SELECT ma_ncc,ten_ncc FROM NHA_CUNG_CAP')}
        employees = {row['ma_nv']: row['ho_ten'] for row in conn.execute('SELECT ma_nv,ho_ten FROM NHAN_VIEN')}
        result = [{**receipt, 'ten_ncc': suppliers.get(receipt['ma_ncc'], ''),
                   'ho_ten': employees.get(receipt['ma_nv'], '')} for receipt in receipts]
        term = keyword.strip().casefold()
        return [r for r in result if any(term in str(r[key]).casefold()
                for key in ('ma_phieu_nhap', 'ten_ncc', 'ho_ten'))]


@router.post('/api/imports', status_code=201)
def create_import(request: Request, form: ImportInput):
    with authorized_connection(request) as (conn, employee_id):
        receipt = PhieuNhap(form.ma_ncc, form.ngay_nhap,
                           [DongNhap(**line.model_dump()) for line in form.san_pham], form.ghi_chu)
        return {'ma_phieu_nhap': lap_phieu_nhap(conn, receipt, employee_id)}


@router.get('/api/imports/{receipt_id}')
def import_detail(receipt_id: int, request: Request):
    with authorized_connection(request) as (conn, _):
        receipt = chi_tiet_phieu_nhap(conn, receipt_id)
        if receipt is None:
            raise HTTPException(404, 'Không tìm thấy phiếu nhập.')
        return receipt


@router.post('/api/imports/{receipt_id}/confirm')
def confirm_import(receipt_id: int, request: Request):
    with authorized_connection(request) as (conn, employee_id):
        changed = xac_nhan_phieu_nhap(conn, receipt_id, employee_id)
        return {'ok': True, 'da_cap_nhat': changed,
                'message': 'Đã xác nhận phiếu và cập nhật tồn kho.' if changed
                else 'Phiếu đã được xác nhận trước đó, tồn kho đã được ghi nhận.'}


@router.get('/imports/{receipt_id}/print')
def print_import(receipt_id: int, request: Request):
    with authorized_connection(request) as (conn, _):
        receipt = chi_tiet_phieu_nhap(conn, receipt_id)
        if receipt is None:
            raise HTTPException(404, 'Không tìm thấy phiếu nhập.')
    return templates.TemplateResponse(
        request=request, name='admin/import_print.html',
        context={'receipt': receipt, 'money': money},
        headers={'Cache-Control': 'no-store'},
    )


@router.get('/imports/{receipt_id}/pdf')
def pdf_import(receipt_id: int, request: Request):
    with authorized_connection(request) as (conn, _):
        receipt = chi_tiet_phieu_nhap(conn, receipt_id)
        if receipt is None:
            raise HTTPException(404, 'Không tìm thấy phiếu nhập.')
    return Response(render_purchase_pdf(receipt), media_type='application/pdf',
                    headers={'Content-Disposition': f'attachment; filename="phieu-nhap-{receipt_id}.pdf"',
                             'Cache-Control': 'no-store'})
