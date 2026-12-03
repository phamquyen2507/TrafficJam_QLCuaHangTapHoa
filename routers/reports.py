
from contextlib import closing
from fastapi import APIRouter, HTTPException, Request
from fastapi.templating import Jinja2Templates

from database import get_connection
from services.dang_nhap import check_permission
from services.reports import (
    lay_lich_su_kho, lay_thong_ke_ton, lay_bao_cao_ton
)

router = APIRouter()
templates = Jinja2Templates(directory='templates')

def check_report_access(request: Request, conn):
    if not check_permission(conn, request.session.get("ma_tai_khoan"), "BAO_CAO_XEM"):
        raise HTTPException(403, "Chỉ chủ cửa hàng có quyền xem báo cáo và lịch sử kho.")


@router.get('/admin/ton-kho/lich-su')
def trang_lich_su(request: Request):
    with closing(get_connection()) as conn:
        check_report_access(request, conn)
        lich_su = lay_lich_su_kho(conn)
    return templates.TemplateResponse(
        request=request,
        name='admin/lichsukho.html',
        context={'lich_su': lich_su}
    )


@router.get('/admin/bao-cao-ton-kho')
def trang_bao_cao_ton(request: Request):
    with closing(get_connection()) as conn:
        check_report_access(request, conn)
        thong_ke = lay_thong_ke_ton(conn)
        san_pham = lay_bao_cao_ton(conn)
    return templates.TemplateResponse(
        request=request,
        name='admin/reports.html',
        context={'thong_ke': thong_ke, 'san_pham': san_pham}
    )
