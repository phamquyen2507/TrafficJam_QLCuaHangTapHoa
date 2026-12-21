from fastapi import APIRouter, Request, HTTPException
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from contextlib import contextmanager, closing
from database import get_connection
from services.dang_nhap import check_permission, get_current_employee_id
from services.purchase_service import giao_dich
from services import batch_stock as stock
from pydantic import BaseModel, Field
from datetime import date

router=APIRouter(prefix='/admin')
templates=Jinja2Templates(directory='templates')

@contextmanager
def authorized(request, write=False):
    with closing(get_connection()) as conn:
        account=request.session.get('ma_tai_khoan')
        if not check_permission(conn,account,'TON_KHO_XEM'):
            raise HTTPException(403,'Không có quyền xem kho.')
        employee=get_current_employee_id(conn,account)
        # Nhân viên bán hàng có thể báo và xác nhận hủy, kiểm kho; cấu hình SKU riêng cho quản trị.
        if write and request.headers.get('x-requested-with')!='XMLHttpRequest':
            raise HTTPException(403,'Yêu cầu không hợp lệ.')
        try:
            if write:
                with giao_dich(conn): yield conn,employee
            else: yield conn,employee
        except (ValueError,LookupError) as exc:
            raise HTTPException(422,str(exc)) from exc

class Count(BaseModel):
    ma_lo:int=Field(gt=0,strict=True)
    so_luong:int=Field(ge=0,le=1000000,strict=True)
    ly_do:str=Field(default='',max_length=255)

class Disposal(Count):
    so_luong:int=Field(gt=0,le=1000000,strict=True)

class LabelDates(BaseModel):
    ngay_san_xuat:date | None = None
    han_su_dung:date

class Packaging(BaseModel):
    don_vi_tinh:str=Field(min_length=1,max_length=30)
    quy_cach_dong_goi:str=Field(min_length=1,max_length=150)
    yeu_cau_hsd:bool=True

@router.get('/kho-lo')
def page(request:Request):
    with authorized(request) as (conn,_):
        lots=stock.list_lots(conn)
        products=[dict(r) for r in conn.execute('SELECT ma_sp,ten_sp,don_vi_tinh,quy_cach_dong_goi,yeu_cau_hsd FROM SAN_PHAM ORDER BY ten_sp')]
        disposal=[dict(r) for r in conn.execute('SELECT h.*,s.ten_sp FROM HUY_HANG h JOIN LO_HANG l USING(ma_lo) JOIN SAN_PHAM s USING(ma_sp) ORDER BY ma_huy DESC')]
        counts=[dict(r) for r in conn.execute('''SELECT p.*,c.ma_lo,c.sl_he_thong,c.sl_thuc_te,c.ly_do,s.ten_sp FROM PHIEU_KIEM_KHO p JOIN CT_KIEM_LO c USING(ma_phieu_kiem)
             JOIN LO_HANG l USING(ma_lo) JOIN SAN_PHAM s USING(ma_sp) ORDER BY ma_phieu_kiem DESC''')]
        history=[dict(r) for r in conn.execute('SELECT h.*,s.ten_sp,n.ho_ten FROM LICH_SU_DIEU_CHINH h JOIN LO_HANG l USING(ma_lo) JOIN SAN_PHAM s USING(ma_sp) LEFT JOIN NHAN_VIEN n ON n.ma_nv=h.ma_nv ORDER BY ma_lich_su DESC')]
        return templates.TemplateResponse(request=request,name='admin/batch_inventory.html',context=dict(
            lots=lots,products=products,disposal=disposal,counts=counts,history=history,mismatch=stock.mismatches(conn),
            near=stock.expiry_alerts(conn),today=stock.today().isoformat(),
            configure=check_permission(conn,request.session.get('ma_tai_khoan'),'SAN_PHAM_CAP_NHAT'),
            verify=check_permission(conn,request.session.get('ma_tai_khoan'),'PHIEU_NHAP_LAP')))

@router.get('/api/kho-lo/can-han')
def near(request:Request,days:int=7):
    if not 0<=days<=30: raise HTTPException(422,'Số ngày phải từ 0 đến 30.')
    with authorized(request) as (conn,_): return stock.near_expiry(conn,days)

@router.get('/api/kho-lo/doi-soat')
def reconciliation(request:Request):
    with authorized(request) as (conn,_): return stock.mismatches(conn)

@router.post('/api/kho-lo/kiem-kho')
def count(request:Request, body:Count):
    with authorized(request,True) as (conn,employee):
        return {'ma_phieu':stock.create_count(conn,body.ma_lo,body.so_luong,body.ly_do,employee)}

@router.post('/api/kho-lo/kiem-kho/{id}/confirm')
def count_confirm(request:Request,id:int):
    with authorized(request,True) as (conn,employee): stock.confirm_count(conn,id,employee)
    return {'ok':True}

@router.post('/api/kho-lo/huy')
def disposal(request:Request,body:Disposal):
    with authorized(request,True) as (conn,employee):
        return {'ma_huy':stock.request_disposal(conn,body.ma_lo,body.so_luong,body.ly_do,employee)}

@router.post('/api/kho-lo/huy/{id}/confirm')
def disposal_confirm(request:Request,id:int):
    with authorized(request,True) as (conn,employee): stock.confirm_disposal(conn,id,employee)
    return {'ok':True}

@router.post('/api/kho-lo/san-pham/{sp}/ton-cu')
def legacy(request:Request,sp:int):
    with authorized(request,True) as (conn,_): stock.ensure(conn,sp)
    return {'ok':True}

@router.post('/api/kho-lo/san-pham/{sp}/quy-cach')
def packaging(request:Request,sp:int,body:Packaging):
    with authorized(request,True) as (conn,_):
        if not check_permission(conn,request.session.get('ma_tai_khoan'),'SAN_PHAM_CAP_NHAT'): raise HTTPException(403,'Chỉ quản trị được sửa quy cách.')
        if not body.don_vi_tinh.strip() or not body.quy_cach_dong_goi.strip(): raise ValueError('Nhập đơn vị và quy cách.')
        row=conn.execute('SELECT don_vi_tinh,quy_cach_dong_goi FROM SAN_PHAM WHERE ma_sp=?',(sp,)).fetchone()
        if not row: raise ValueError('Không tìm thấy sản phẩm.')
        # Không đổi đơn vị của lượng tồn hay chứng từ cũ.
        if (row[0] != body.don_vi_tinh.strip() or (row[1] or '') not in ('',body.quy_cach_dong_goi.strip())) and (
            stock.physical_stock(conn,sp)>0 or conn.execute('SELECT 1 FROM CT_DON_HANG WHERE ma_sp=? UNION SELECT 1 FROM CT_PHIEU_NHAP WHERE ma_sp=?',(sp,sp)).fetchone()):
            raise ValueError('SKU đã có tồn hoặc chứng từ: tạo SKU mới nếu muốn đổi quy cách.')
        conn.execute('UPDATE SAN_PHAM SET don_vi_tinh=?,quy_cach_dong_goi=?,yeu_cau_hsd=? WHERE ma_sp=?',(body.don_vi_tinh.strip(),body.quy_cach_dong_goi.strip(),int(body.yeu_cau_hsd),sp))
    return {'ok':True}

@router.post('/api/kho-lo/{lot}/xac-minh-hsd')
def verify_dates(request:Request,lot:int,body:LabelDates):
    with authorized(request,True) as (conn,employee):
        if not check_permission(conn,request.session.get('ma_tai_khoan'),'PHIEU_NHAP_LAP'): raise HTTPException(403,'Chỉ quản trị hoặc nhân viên kho được xác minh nhãn.')
        if body.ngay_san_xuat and (body.ngay_san_xuat>stock.today() or body.ngay_san_xuat>body.han_su_dung): raise ValueError('Ngày sản xuất không hợp lệ.')
        r=conn.execute("SELECT ma_sp,so_luong_ton,han_su_dung,nguon FROM LO_HANG WHERE ma_lo=?",(lot,)).fetchone()
        if not r or r[2] or r[3] not in ('ton_cu','hoan_cu') or not r[1]: raise ValueError('Chỉ xác minh HSD chưa rõ của lô tồn cũ còn hàng.')
        stock.ensure(conn,r[0])
        conn.execute('UPDATE LO_HANG SET ngay_san_xuat=?,han_su_dung=? WHERE ma_lo=?',(body.ngay_san_xuat.isoformat() if body.ngay_san_xuat else None,body.han_su_dung.isoformat(),lot))
        stock.change(conn,lot,0,'Xác minh nhãn thực tế: HSD '+body.han_su_dung.isoformat(),f'LO{lot}',employee)
    return {'ok':True}
