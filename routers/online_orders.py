
import sqlite3
from contextlib import closing
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from database import get_connection
from services.dang_nhap import check_permission, get_current_employee_id
from services.online_order_service import lay_danh_sach_don, xu_ly_don_online

router = APIRouter(prefix='/admin/api/online-orders', tags=['Xử lý đơn online tại POS'])


def _auth(request, conn):
    account = request.session.get('ma_tai_khoan')
    if not check_permission(conn, account, 'HOA_DON_LAP'):
        raise HTTPException(403, 'Tài khoản không có quyền xử lý đơn.')
    employee = get_current_employee_id(conn, account)
    if not employee:
        raise HTTPException(403, 'Không xác định được nhân viên xử lý.')
    return employee


@router.get('')
def list_orders(request: Request):
    with closing(get_connection()) as conn:
        _auth(request, conn)
        return lay_danh_sach_don(conn)


class OrderAction(BaseModel):
    hanh_dong: str


@router.post('/{ma_don_hang}/action')
def handle_order(request: Request, ma_don_hang: int, data: OrderAction):
    if request.headers.get('x-requested-with') != 'XMLHttpRequest':
        raise HTTPException(403, 'Yêu cầu không hợp lệ.')
    with closing(get_connection()) as conn:
        employee = _auth(request, conn)
        try:
            conn.execute('BEGIN IMMEDIATE')
            result = xu_ly_don_online(conn, ma_don=ma_don_hang,
                                     ma_nv=employee, hanh_dong=data.hanh_dong)
            conn.commit()
            return result
        except (ValueError, LookupError, sqlite3.IntegrityError) as exc:
            conn.rollback()
            raise HTTPException(400, str(exc)) from exc
        except Exception:
            conn.rollback()
            raise
