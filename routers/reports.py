
from contextlib import closing
from fastapi import APIRouter, Request
from fastapi.templating import Jinja2Templates

from database import get_connection
from services.reports import (
    lay_lich_su_kho, lay_thong_ke_ton, lay_bao_cao_ton
)

router = APIRouter()
templates = Jinja2Templates(directory='templates')


@router.get('/admin/ton-kho/lich-su')
def trang_lich_su(request: Request):
    with closing(get_connection()) as conn:
        lich_su = lay_lich_su_kho(conn)
    return templates.TemplateResponse(
        request=request,
        name='admin/lichsukho.html',
        context={'lich_su': lich_su}
    )


@router.get('/admin/bao-cao-ton-kho')
def trang_bao_cao_ton(request: Request):
    with closing(get_connection()) as conn:
        thong_ke = lay_thong_ke_ton(conn)
        san_pham = lay_bao_cao_ton(conn)
    return templates.TemplateResponse(
        request=request,
        name='admin/reports.html',
        context={'thong_ke': thong_ke, 'san_pham': san_pham}
    )
