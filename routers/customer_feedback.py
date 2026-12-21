from contextlib import closing
from typing import Literal
from fastapi import APIRouter, Request, Form, HTTPException, Query
from fastapi.responses import RedirectResponse
from database import get_connection
from routers.customer_portal import templates, public_customer, _current_customer, _session_token, _check_token
from services.customer_feedback import detail_context, save_review
from services.phan_quyen_tsa import la_chu_cua_hang

router = APIRouter(tags=['Đánh giá và góp ý'])


def flash(request, message, error=False):
    request.session['feedback_notice'] = {'message': message, 'error': error}


def context(request, **kwargs):
    return dict(csrf_token=_session_token(request), notice=request.session.pop('feedback_notice', None), **kwargs)


@router.get('/khach/san-pham/{ma_sp}')
def product_detail(request: Request, ma_sp: int):
    with closing(get_connection()) as conn:
        user = public_customer(request, conn)
        data = detail_context(conn, ma_sp, user)
    if data is None:
        return templates.TemplateResponse(request=request, name='customer/product_missing.html',
            context=context(request, customer=user), status_code=404)
    return templates.TemplateResponse(request=request, name='customer/detail.html',
        context=context(request, customer=user, **data))


@router.post('/khach/san-pham/{ma_sp}/danh-gia')
def review(request: Request, ma_sp: int, so_sao: int = Form(..., ge=1, le=5),
           binh_luan: str = Form('', max_length=1000), csrf_token: str = Form(...)):
    _check_token(request, csrf_token)
    with closing(get_connection()) as conn:
        user = _current_customer(request, conn)
        if not conn.execute("SELECT 1 FROM KHACH_HANG WHERE ma_kh=? AND dong_y_chinh_sach=1",(user["ma_kh"],)).fetchone():
            raise HTTPException(403,"Vui lòng đồng ý chính sách quyền riêng tư trước.")
        try:
            with conn:
                conn.execute('BEGIN IMMEDIATE')
                save_review(conn, user['ma_kh'], ma_sp, so_sao, binh_luan)
            flash(request, 'Đã gửi đánh giá. Cửa hàng sẽ kiểm duyệt trước khi hiển thị.')
        except (PermissionError, ValueError) as exc:
            flash(request, str(exc), True)
    return RedirectResponse(f'/khach/san-pham/{ma_sp}#danh-gia', status_code=303)


@router.get('/khach/gop-y')
def feedback_page(request: Request):
    with closing(get_connection()) as conn:
        user = public_customer(request, conn)
        rows = conn.execute('SELECT * FROM GOP_Y WHERE ma_kh=? ORDER BY ma_gop_y DESC LIMIT 100',
                             (user['ma_kh'],)).fetchall() if user and user.get('ma_kh') else []
    return templates.TemplateResponse(request=request, name='customer/feedback.html',
        context=context(request, customer=user, rows=rows))


@router.post('/khach/gop-y')
def feedback_submit(request: Request, chu_de: str = Form(..., max_length=120),
                    noi_dung: str = Form(..., max_length=2000), csrf_token: str = Form(...)):
    _check_token(request, csrf_token)
    with closing(get_connection()) as conn:
        user = _current_customer(request, conn)
        if not conn.execute("SELECT 1 FROM KHACH_HANG WHERE ma_kh=? AND dong_y_chinh_sach=1",(user["ma_kh"],)).fetchone():
            raise HTTPException(403,"Vui lòng đồng ý chính sách quyền riêng tư trước.")
        if not chu_de.strip() or not noi_dung.strip():
            flash(request, 'Vui lòng nhập chủ đề và nội dung.', True)
        else:
            with conn:
                conn.execute('INSERT INTO GOP_Y(ma_kh,chu_de,noi_dung) VALUES(?,?,?)',
                             (user['ma_kh'], chu_de.strip(), noi_dung.strip()))
            flash(request, 'Cửa hàng đã nhận góp ý của bạn.')
    return RedirectResponse('/khach/gop-y', status_code=303)


def owner(request, conn):
    if not la_chu_cua_hang(conn, request.session.get('ma_tai_khoan')):
        raise HTTPException(403, 'Chỉ chủ cửa hàng có quyền quản lý phản hồi.')


@router.get('/admin/feedback')
def admin_feedback(request: Request, tab: Literal['reviews','feedback']='reviews',
                   page: int = Query(1,ge=1,le=100000)):
    with closing(get_connection()) as conn:
        owner(request, conn)
        if tab == 'reviews':
            sql = """SELECT dg.*, p.ten_sp, k.ho_ten FROM DANH_GIA_SP dg
                    JOIN SAN_PHAM p USING(ma_sp) JOIN KHACH_HANG k USING(ma_kh)
                    ORDER BY (dg.trang_thai='cho_duyet') DESC, ma_danh_gia DESC"""
            total = conn.execute('SELECT COUNT(*) FROM DANH_GIA_SP').fetchone()[0]
        else:
            sql = """SELECT g.*,k.ho_ten FROM GOP_Y g JOIN KHACH_HANG k USING(ma_kh)
                     ORDER BY (g.trang_thai='moi') DESC, ma_gop_y DESC"""
            total = conn.execute('SELECT COUNT(*) FROM GOP_Y').fetchone()[0]
        pages = max(1,(total+19)//20)
        page = min(page,pages)
        rows = conn.execute(sql+' LIMIT 20 OFFSET ?', ((page-1)*20,)).fetchall()
    return templates.TemplateResponse(request=request, name='admin/feedback.html',
        context=context(request, tab=tab, rows=rows, page=page, pages=pages, total=total))


@router.post('/admin/feedback/review/{review_id}')
def moderate(request: Request, review_id: int, trang_thai: Literal['hien_thi','an','cho_duyet']=Form(...),
             csrf_token: str = Form(...)):
    _check_token(request, csrf_token)
    with closing(get_connection()) as conn:
        owner(request, conn)
        with conn:
            changed = conn.execute('UPDATE DANH_GIA_SP SET trang_thai=? WHERE ma_danh_gia=?',
                                   (trang_thai, review_id)).rowcount
    flash(request, 'Đã cập nhật đánh giá.' if changed else 'Không tìm thấy đánh giá.', not changed)
    return RedirectResponse('/admin/feedback', status_code=303)


@router.post('/admin/feedback/message/{message_id}')
def respond(request: Request, message_id: int,
            trang_thai: Literal['moi','dang_xu_ly','da_xu_ly']=Form(...),
            phan_hoi: str = Form('', max_length=2000), csrf_token: str = Form(...)):
    _check_token(request, csrf_token)
    with closing(get_connection()) as conn:
        owner(request, conn)
        with conn:
            changed = conn.execute('UPDATE GOP_Y SET trang_thai=?, phan_hoi=?, ngay_cap_nhat=CURRENT_TIMESTAMP WHERE ma_gop_y=?',
                                   (trang_thai, phan_hoi.strip(), message_id)).rowcount
    flash(request, 'Đã cập nhật góp ý.' if changed else 'Không tìm thấy góp ý.', not changed)
    return RedirectResponse('/admin/feedback?tab=feedback', status_code=303)
