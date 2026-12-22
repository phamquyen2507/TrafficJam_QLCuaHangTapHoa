import secrets, sqlite3
from contextlib import closing
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from pathlib import Path
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field
from database import get_connection
from services.dang_nhap import get_current_user, check_permission, get_current_employee_id
from services.group_buy_service import init_group_buy, campaign_list, group_details, notify_group_members, process_expired_groups, create_group_orders
from services.online_order_service import TRANG_THAI

router=APIRouter(tags=['Mua chung'])
templates=Jinja2Templates(directory=str(Path(__file__).resolve().parents[1]/'templates'))

class CampaignInput(BaseModel):
    ten_ct:str=Field(min_length=3,max_length=150)
    mo_ta:str=''
    giam_phan_tram:float=Field(gt=0,le=100)
    so_thanh_vien_toi_thieu:int=Field(ge=2,le=1000)
    bat_dau:str
    ket_thuc:str
    san_pham:list[int]=Field(min_length=1)

class GroupInput(BaseModel):
    ma_ct:int=Field(gt=0)
    items:list[dict]=Field(min_length=1)

class JoinInput(BaseModel):
    ma_moi:str
    items:list[dict]=Field(min_length=1)

class CancelInput(BaseModel):
    ly_do:str=Field(min_length=3,max_length=500)


def _customer(conn, request):
    user=get_current_user(conn,request.session.get('ma_tai_khoan'))
    if not user or user.get('vai_tro')!='Khách hàng' or not user.get('ma_kh'):
        raise HTTPException(401,'Vui lòng đăng nhập bằng tài khoản khách hàng.')
    return user

def _staff(conn,request):
    user=get_current_user(conn,request.session.get('ma_tai_khoan'))
    if not user or not user.get('ma_nv') or not check_permission(conn,user['ma_tai_khoan'],'HOA_DON_LAP'):
        raise HTTPException(403,'Chỉ nhân viên hoặc quản trị viên được thực hiện thao tác này.')
    return user

def _save_items(conn, ma_nhom, ma_kh, items, ma_ct):
    allowed={r[0] for r in conn.execute('SELECT ma_sp FROM CT_MUA_CHUNG_SP WHERE ma_ct=?',(ma_ct,))}
    normalized={}
    for item in items:
        try: pid=int(item.get('ma_sp')); qty=int(item.get('so_luong'))
        except Exception: raise ValueError('Sản phẩm hoặc số lượng không hợp lệ.')
        if pid not in allowed or qty<1 or qty>999: raise ValueError('Sản phẩm không thuộc chương trình hoặc số lượng không hợp lệ.')
        normalized[pid]=normalized.get(pid,0)+qty
    # Kiểm tra tổng cam kết tồn kho của tất cả nhóm còn hiệu lực.
    for pid,qty in normalized.items():
        stock=conn.execute('SELECT so_luong_ton FROM TON_KHO WHERE ma_sp=?',(pid,)).fetchone()
        committed=conn.execute('''SELECT COALESCE(SUM(s.so_luong),0) FROM SP_TV_NHOM_MUA_CHUNG s
          JOIN NHOM_MUA_CHUNG g ON g.ma_nhom=s.ma_nhom JOIN CT_MUA_CHUNG c ON c.ma_ct=g.ma_ct
          WHERE s.ma_sp=? AND g.trang_thai IN ('dang_cho','du_dieu_kien')
            AND c.trang_thai='hoat_dong' AND datetime(c.ket_thuc)>datetime('now')
            AND NOT (s.ma_nhom=? AND s.ma_kh=?)''',(pid,ma_nhom,ma_kh)).fetchone()[0]
        if not stock or committed+qty>stock[0]:
            available=max(0,(stock[0] if stock else 0)-committed)
            raise ValueError(f'Sản phẩm {pid} không đủ tồn kho cho tổng số lượng các nhóm đang tham gia (còn khả dụng {available}).')
    conn.execute('DELETE FROM SP_TV_NHOM_MUA_CHUNG WHERE ma_nhom=? AND ma_kh=?',(ma_nhom,ma_kh))
    conn.executemany('INSERT INTO SP_TV_NHOM_MUA_CHUNG(ma_nhom,ma_kh,ma_sp,so_luong) VALUES(?,?,?,?)',
      [(ma_nhom,ma_kh,pid,qty) for pid,qty in normalized.items()])

@router.get('/khach/mua-chung')
def customer_groups_page(request:Request):
    with closing(get_connection()) as conn:
        user=get_current_user(conn,request.session.get('ma_tai_khoan'))
        campaigns=campaign_list(conn,True)
    return templates.TemplateResponse(request=request,name='customer/group_buy.html',context={'customer':user if user and user['vai_tro']=='Khách hàng' else None,'campaigns':campaigns})


@router.get('/khach/api/thong-bao')
def customer_notifications(request:Request):
    with closing(get_connection()) as conn:
        user=_customer(conn,request)
        process_expired_groups(conn)
        conn.commit()
        return [dict(r) for r in conn.execute('''SELECT ma_tb,loai,tieu_de,noi_dung,ma_nhom,ma_don_hang,da_doc,tao_luc
          FROM THONG_BAO_KHACH_HANG WHERE ma_kh=? ORDER BY ma_tb DESC LIMIT 50''',(user['ma_kh'],))]

@router.post('/khach/api/thong-bao/{ma_tb}/da-doc')
def mark_notification_read(request:Request,ma_tb:int):
    with closing(get_connection()) as conn:
        user=_customer(conn,request)
        cur=conn.execute('UPDATE THONG_BAO_KHACH_HANG SET da_doc=1 WHERE ma_tb=? AND ma_kh=?',(ma_tb,user['ma_kh']))
        if not cur.rowcount: raise HTTPException(404,'Không tìm thấy thông báo.')
        return {'ok':True}

@router.get('/khach/api/mua-chung')
def customer_campaigns():
    with closing(get_connection()) as conn: return campaign_list(conn,True)

@router.post('/khach/api/mua-chung/tao')
def create_group(request:Request,data:GroupInput):
    with closing(get_connection()) as conn:
        user=_customer(conn,request)
        try:
            conn.execute('BEGIN IMMEDIATE')
            c=conn.execute("SELECT ma_ct FROM CT_MUA_CHUNG WHERE ma_ct=? AND trang_thai='hoat_dong' AND datetime('now') BETWEEN bat_dau AND ket_thuc",(data.ma_ct,)).fetchone()
            if not c: raise ValueError('Chương trình không còn hoạt động.')
            code=secrets.token_urlsafe(6).replace('-','').replace('_','')[:10].upper()
            gid=conn.execute("INSERT INTO NHOM_MUA_CHUNG(ma_ct,ma_chu_nhom,ma_moi) VALUES(?,?,?)",(data.ma_ct,user['ma_kh'],code)).lastrowid
            conn.execute('INSERT INTO TV_NHOM_MUA_CHUNG(ma_nhom,ma_kh) VALUES(?,?)',(gid,user['ma_kh']))
            _save_items(conn,gid,user['ma_kh'],data.items,data.ma_ct)
            conn.commit(); return {'ok':True,'ma_nhom':gid,'ma_moi':code}
        except (ValueError,sqlite3.IntegrityError) as e:
            conn.rollback(); raise HTTPException(400,str(e))

@router.get('/khach/api/mua-chung/ma/{ma_moi}')
def group_by_code(request:Request,ma_moi:str):
    with closing(get_connection()) as conn:
        _customer(conn,request)
        row=conn.execute('''SELECT g.ma_nhom,g.ma_ct,c.ten_ct,c.giam_phan_tram,c.so_thanh_vien_toi_thieu,c.ket_thuc
          FROM NHOM_MUA_CHUNG g JOIN CT_MUA_CHUNG c ON c.ma_ct=g.ma_ct
          WHERE g.ma_moi=? AND g.trang_thai='dang_cho' ''',(ma_moi.strip().upper(),)).fetchone()
        if not row: raise HTTPException(404,'Không tìm thấy nhóm đang nhận thành viên.')
        products=[dict(r) for r in conn.execute('''SELECT p.ma_sp,p.ten_sp,p.gia_ban,COALESCE(t.so_luong_ton,0) so_luong_ton
          FROM CT_MUA_CHUNG_SP cp JOIN SAN_PHAM p ON p.ma_sp=cp.ma_sp LEFT JOIN TON_KHO t ON t.ma_sp=p.ma_sp WHERE cp.ma_ct=?''',(row['ma_ct'],))]
        return {'group':dict(row),'products':products}

@router.post('/khach/api/mua-chung/tham-gia')
def join_group(request:Request,data:JoinInput):
    with closing(get_connection()) as conn:
        user=_customer(conn,request)
        try:
            conn.execute('BEGIN IMMEDIATE')
            g=conn.execute('''SELECT g.ma_nhom,g.ma_ct,c.trang_thai,c.bat_dau,c.ket_thuc FROM NHOM_MUA_CHUNG g
              JOIN CT_MUA_CHUNG c ON c.ma_ct=g.ma_ct WHERE g.ma_moi=? AND g.trang_thai='dang_cho' ''',(data.ma_moi.strip().upper(),)).fetchone()
            if not g or g['trang_thai']!='hoat_dong' or not (g['bat_dau']<=datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S')<=g['ket_thuc']): raise ValueError('Mã nhóm không hợp lệ hoặc chương trình đã kết thúc.')
            if conn.execute('SELECT 1 FROM TV_NHOM_MUA_CHUNG WHERE ma_nhom=? AND ma_kh=?',(g['ma_nhom'],user['ma_kh'])).fetchone():
                raise ValueError('Bạn đã là thành viên của nhóm này.')
            conn.execute('INSERT INTO TV_NHOM_MUA_CHUNG(ma_nhom,ma_kh) VALUES(?,?)',(g['ma_nhom'],user['ma_kh']))
            _save_items(conn,g['ma_nhom'],user['ma_kh'],data.items,g['ma_ct'])
            count=conn.execute('SELECT COUNT(*) FROM TV_NHOM_MUA_CHUNG WHERE ma_nhom=?',(g['ma_nhom'],)).fetchone()[0]
            minimum=conn.execute('SELECT so_thanh_vien_toi_thieu FROM CT_MUA_CHUNG WHERE ma_ct=?',(g['ma_ct'],)).fetchone()[0]
            order_ids=[]
            if count>=minimum:
                changed=conn.execute("UPDATE NHOM_MUA_CHUNG SET trang_thai='du_dieu_kien' WHERE ma_nhom=? AND trang_thai='dang_cho'",(g['ma_nhom'],)).rowcount
                if changed:
                    try:
                        order_ids=create_group_orders(conn,g['ma_nhom'])
                    except ValueError as err:
                        conn.execute("UPDATE NHOM_MUA_CHUNG SET trang_thai='that_bai' WHERE ma_nhom=?",(g['ma_nhom'],))
                        notify_group_members(conn,g['ma_nhom'],'mua_chung','Nhóm chưa thể tạo đơn',str(err))
                        raise
                    notify_group_members(conn,g['ma_nhom'],'mua_chung','Nhóm đã đủ điều kiện',f'Nhóm đã đạt {count}/{minimum} thành viên. Đơn mua chung đã được tạo cho các thành viên.')
            else:
                order_ids=[]
            conn.commit(); return {'ok':True,'ma_nhom':g['ma_nhom'],'du_dieu_kien':count>=minimum,'so_thanh_vien':count,'toi_thieu':minimum,'ma_don_hang':order_ids}
        except (ValueError,sqlite3.IntegrityError) as e:
            conn.rollback(); raise HTTPException(400,str(e))

@router.get('/khach/api/mua-chung/nhom-cua-toi')
def my_groups(request:Request):
    with closing(get_connection()) as conn:
        user=_customer(conn,request)
        ids=[r[0] for r in conn.execute('SELECT ma_nhom FROM TV_NHOM_MUA_CHUNG WHERE ma_kh=? ORDER BY tham_gia_luc DESC',(user['ma_kh'],))]
        return [group_details(conn,i,user['ma_kh']) for i in ids]

@router.get('/admin/mua-chung')
def admin_group_page(request:Request):
    with closing(get_connection()) as conn: _staff(conn,request)
    return templates.TemplateResponse(request=request,name='admin/group_buy.html',context={})

@router.get('/admin/api/mua-chung/san-pham')
def admin_products(request:Request):
    with closing(get_connection()) as conn:
        _staff(conn,request)
        return [dict(r) for r in conn.execute("SELECT p.ma_sp,p.ten_sp,p.gia_ban,COALESCE(t.so_luong_ton,0) so_luong_ton FROM SAN_PHAM p LEFT JOIN TON_KHO t ON t.ma_sp=p.ma_sp WHERE p.trang_thai='dang_ban' ORDER BY p.ten_sp")]

@router.get('/admin/api/mua-chung')
def admin_campaigns(request:Request):
    with closing(get_connection()) as conn:
        _staff(conn,request); return campaign_list(conn,False)

@router.post('/admin/api/mua-chung')
def save_campaign(request:Request,data:CampaignInput):
    with closing(get_connection()) as conn:
        _staff(conn,request)
        try:
            start=datetime.fromisoformat(data.bat_dau).replace(tzinfo=ZoneInfo('Asia/Ho_Chi_Minh')).astimezone(timezone.utc)
            end=datetime.fromisoformat(data.ket_thuc).replace(tzinfo=ZoneInfo('Asia/Ho_Chi_Minh')).astimezone(timezone.utc)
            if end<=start: raise ValueError('Thời hạn kết thúc phải sau thời gian bắt đầu.')
            if len(set(data.san_pham))!=len(data.san_pham) or any(i<=0 for i in data.san_pham): raise ValueError('Danh sách sản phẩm không hợp lệ.')
            conn.execute('BEGIN IMMEDIATE')
            for pid in data.san_pham:
                if not conn.execute("SELECT 1 FROM SAN_PHAM WHERE ma_sp=? AND trang_thai='dang_ban'",(pid,)).fetchone(): raise ValueError('Có sản phẩm không tồn tại hoặc ngừng bán.')
            cid=conn.execute('''INSERT INTO CT_MUA_CHUNG(ten_ct,mo_ta,giam_phan_tram,so_thanh_vien_toi_thieu,bat_dau,ket_thuc)
              VALUES(?,?,?,?,?,?)''',(data.ten_ct.strip(),data.mo_ta.strip(),data.giam_phan_tram,data.so_thanh_vien_toi_thieu,start.strftime('%Y-%m-%d %H:%M:%S'),end.strftime('%Y-%m-%d %H:%M:%S'))).lastrowid
            conn.executemany('INSERT INTO CT_MUA_CHUNG_SP(ma_ct,ma_sp) VALUES(?,?)',[(cid,p) for p in data.san_pham])
            conn.commit(); return {'ok':True,'ma_ct':cid}
        except (ValueError,sqlite3.IntegrityError) as e:
            conn.rollback(); raise HTTPException(400,str(e))

@router.get('/admin/api/mua-chung/nhom')
def admin_groups(request:Request):
    with closing(get_connection()) as conn:
        _staff(conn,request)
        ids=[r[0] for r in conn.execute('SELECT ma_nhom FROM NHOM_MUA_CHUNG ORDER BY ma_nhom DESC')]
        return [group_details(conn,i,user['ma_kh']) for i in ids]

@router.get('/admin/api/mua-chung/don-huy')
def admin_cancelled_orders(request:Request):
    with closing(get_connection()) as conn:
        _staff(conn,request)
        return [dict(r) for r in conn.execute('''SELECT d.ma_don_hang,d.ngay_dat,d.tong_tien,k.ho_ten,l.ly_do,l.huy_luc
          FROM LY_DO_HUY_DON l JOIN DON_HANG d ON d.ma_don_hang=l.ma_don_hang
          JOIN KHACH_HANG k ON k.ma_kh=l.ma_kh ORDER BY l.huy_luc DESC LIMIT 100''')]

@router.post('/admin/api/mua-chung/{ma_ct}/dong')
def close_campaign(request:Request,ma_ct:int):
    with closing(get_connection()) as conn:
        _staff(conn,request)
        conn.execute('BEGIN IMMEDIATE')
        conn.execute("UPDATE CT_MUA_CHUNG SET trang_thai='da_dong' WHERE ma_ct=?",(ma_ct,))
        rows=conn.execute('''SELECT g.ma_nhom,c.so_thanh_vien_toi_thieu,
          (SELECT COUNT(*) FROM TV_NHOM_MUA_CHUNG t WHERE t.ma_nhom=g.ma_nhom) so_tv
          FROM NHOM_MUA_CHUNG g JOIN CT_MUA_CHUNG c ON c.ma_ct=g.ma_ct
          WHERE g.ma_ct=? AND g.trang_thai='dang_cho' ''',(ma_ct,)).fetchall()
        for row in rows:
            status='du_dieu_kien' if row['so_tv']>=row['so_thanh_vien_toi_thieu'] else 'that_bai'
            conn.execute('UPDATE NHOM_MUA_CHUNG SET trang_thai=? WHERE ma_nhom=?',(status,row['ma_nhom']))
            if status=='du_dieu_kien':
                conn.execute('SAVEPOINT close_group_order')
                try:
                    create_group_orders(conn,row['ma_nhom'])
                    conn.execute('RELEASE SAVEPOINT close_group_order')
                except ValueError as err:
                    conn.execute('ROLLBACK TO SAVEPOINT close_group_order')
                    conn.execute('RELEASE SAVEPOINT close_group_order')
                    conn.execute("UPDATE NHOM_MUA_CHUNG SET trang_thai='that_bai' WHERE ma_nhom=?",(row['ma_nhom'],))
                    notify_group_members(conn,row['ma_nhom'],'mua_chung','Nhóm không thể tạo đơn',str(err))
                    continue
                notify_group_members(conn,row['ma_nhom'],'mua_chung','Nhóm đã đủ điều kiện','Chương trình đã đóng và hệ thống đã tạo đơn hàng cho các thành viên.')
            else:
                notify_group_members(conn,row['ma_nhom'],'mua_chung','Nhóm mua chung thất bại','Cửa hàng đã đóng chương trình khi nhóm chưa đủ thành viên tối thiểu.')
        conn.commit()
        return {'ok':True}

@router.post('/khach/api/don-hang/{ma_don}/huy')
def customer_cancel_order(request:Request,ma_don:int,data:CancelInput):
    with closing(get_connection()) as conn:
        user=_customer(conn,request)
        try:
            conn.execute('BEGIN IMMEDIATE')
            order=conn.execute("SELECT d.trang_thai,t.trang_thai,d.da_giu_kho FROM DON_HANG d JOIN THANH_TOAN t ON t.ma_don_hang=d.ma_don_hang WHERE d.ma_don_hang=? AND d.ma_kh=? AND d.loai_don='online'",(ma_don,user['ma_kh'])).fetchone()
            if not order: raise ValueError('Không tìm thấy đơn hàng.')
            if order['trang_thai']!='cho_xac_nhan': raise ValueError('Chỉ có thể tự hủy đơn đang chờ xác nhận.')
            if order['trang_thai']=='da_huy': raise ValueError('Đơn hàng đã được hủy.')
            if order['da_giu_kho']:
                for line in conn.execute('SELECT ma_sp,so_luong FROM CT_DON_HANG WHERE ma_don_hang=?',(ma_don,)).fetchall():
                    conn.execute('UPDATE TON_KHO SET so_luong_ton=so_luong_ton+?,cap_nhat_luc=CURRENT_TIMESTAMP WHERE ma_sp=?',
                                 (line['so_luong'],line['ma_sp']))
            conn.execute("UPDATE DON_HANG SET trang_thai='da_huy',da_giu_kho=0 WHERE ma_don_hang=?",(ma_don,))
            conn.execute("UPDATE THANH_TOAN SET trang_thai='da_huy' WHERE ma_don_hang=? AND trang_thai!='thanh_cong'",(ma_don,))
            conn.execute('INSERT OR REPLACE INTO LY_DO_HUY_DON(ma_don_hang,ma_kh,ly_do) VALUES(?,?,?)',(ma_don,user['ma_kh'],data.ly_do.strip()))
            conn.execute('''INSERT INTO THONG_BAO_KHACH_HANG(ma_kh,loai,tieu_de,noi_dung,ma_don_hang)
              VALUES(?,'huy_don','Đơn hàng đã được hủy',?,?)''',(user['ma_kh'],f'Đơn hàng #{ma_don} đã được hủy theo yêu cầu của bạn.',ma_don))
            conn.commit(); return {'ok':True,'message':'Đã hủy đơn hàng. Tồn kho đã được hoàn lại nếu đơn trước đó đã giữ hàng.'}
        except (ValueError,sqlite3.IntegrityError) as e:
            conn.rollback(); raise HTTPException(400,str(e))
