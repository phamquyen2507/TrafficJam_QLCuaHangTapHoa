"""Mua chung: chỉ tạo đơn khi đủ người, giữ hàng logic, không trừ kho hai lần.
Caller phải mở BEGIN IMMEDIATE trước mọi thao tác ghi.
"""
from datetime import datetime, timedelta, timezone
import secrets
from services.batch_stock import available
from services.sales_service import _money
from services.khach_hang_tich_diem import _phone

RATE = 5

def customer_info(c, k):
    r = c.execute("""SELECT k.ho_ten,k.so_dien_thoai,k.dong_y_chinh_sach
        FROM KHACH_HANG k JOIN TAI_KHOAN t USING(ma_tai_khoan)
        WHERE k.ma_kh=? AND t.trang_thai='hoat_dong'""",(k,)).fetchone()
    if not r or not r[2]:
        raise ValueError("Cần tài khoản đang hoạt động và đồng ý chính sách quyền riêng tư.")
    if not r[0] or not _phone(r[1]):
        raise ValueError("Cần họ tên và số điện thoại hợp lệ trong hồ sơ.")
    return r[0], _phone(r[1])

def price(c, pid):
    r=c.execute("SELECT gia_ban,trang_thai FROM SAN_PHAM WHERE ma_sp=?",(pid,)).fetchone()
    if not r or r[1]!='dang_ban' or _money(r[0])<=0:
        raise ValueError("Sản phẩm không còn bán hoặc chưa có giá.")
    return _money(r[0])

def expire(c):
    c.execute("""UPDATE NHOM_MUA_CHUNG SET trang_thai='het_han'
        WHERE trang_thai='dang_mo' AND gia_chot IS NOT NULL
          AND julianday(han_tham_gia)<=julianday('now')""")

def list_groups(c,k,code=None):
    return [dict(r) for r in c.execute("""SELECT g.ma_nhom,g.ma_sp,g.ma_moi,g.gia_chot,
      g.so_thanh_vien_toi_thieu,g.giam_gia_pct,g.han_tham_gia,s.ten_sp,
      CASE WHEN g.gia_chot IS NULL AND g.trang_thai='dang_mo' THEN 'nhom_cu'
           WHEN g.trang_thai='dang_mo' AND julianday(g.han_tham_gia)<=julianday('now') THEN 'het_han'
           ELSE g.trang_thai END AS trang_thai,
      (SELECT count(*) FROM THANH_VIEN_NHOM_MUA m WHERE m.ma_nhom=g.ma_nhom) AS so_thanh_vien,
      EXISTS(SELECT 1 FROM THANH_VIEN_NHOM_MUA m WHERE m.ma_nhom=g.ma_nhom AND m.ma_kh=?) AS da_tham_gia,
      g.ma_chu_nhom=? AS la_chu_nhom,
      (SELECT ma_don_hang FROM DON_HANG d WHERE d.ma_nhom_mua=g.ma_nhom AND d.ma_kh=? LIMIT 1) AS ma_don_hang
      FROM NHOM_MUA_CHUNG g JOIN SAN_PHAM s USING(ma_sp)
      WHERE (? IS NULL OR g.ma_moi=?) AND
      ((g.trang_thai='dang_mo' AND g.gia_chot IS NOT NULL AND julianday(g.han_tham_gia)>julianday('now'))
       OR EXISTS(SELECT 1 FROM THANH_VIEN_NHOM_MUA m WHERE m.ma_nhom=g.ma_nhom AND m.ma_kh=?))
      ORDER BY g.ma_nhom DESC LIMIT 100""",(k,k,k,code,code,k))]

def products(c):
    result=[]
    for r in c.execute("SELECT ma_sp,ten_sp,gia_ban FROM SAN_PHAM WHERE trang_thai='dang_ban' AND gia_ban>0 ORDER BY ten_sp"):
        stock=available(c,r[0])
        if stock>=2:
            base=_money(r[2])
            result.append(dict(ma_sp=r[0],ten_sp=r[1],gia_ban=base,gia_nhom=base-_money(base*RATE/100),ton=stock))
    return result

def _limit(c,k):
    n=c.execute("""SELECT count(*) FROM THANH_VIEN_NHOM_MUA m JOIN NHOM_MUA_CHUNG g USING(ma_nhom)
      WHERE m.ma_kh=? AND g.trang_thai='dang_mo' AND g.gia_chot IS NOT NULL
        AND julianday(g.han_tham_gia)>julianday('now')""",(k,)).fetchone()[0]
    if n>=2: raise ValueError("Chỉ tham gia tối đa 2 nhóm đang mở.")

def create(c,k,pid,size,hours,expected):
    customer_info(c,k); expire(c); _limit(c,k)
    base=price(c,pid)
    if expected!=base-_money(base*RATE/100): raise ValueError("Giá đã thay đổi. Vui lòng tải lại.")
    if not 2<=size<=10 or not 1<=hours<=24: raise ValueError("Nhóm 2–10 người, thời hạn 1–24 giờ.")
    if available(c,pid)<size: raise ValueError("Không đủ tồn có thể bán cho cả nhóm.")
    code=secrets.token_hex(6).upper()
    deadline=(datetime.now(timezone.utc)+timedelta(hours=hours)).isoformat(timespec='seconds')
    gid=c.execute("""INSERT INTO NHOM_MUA_CHUNG(ma_sp,ma_chu_nhom,ma_moi,so_thanh_vien_toi_thieu,giam_gia_pct,han_tham_gia,gia_chot)
       VALUES(?,?,?,?,?,?,?)""",(pid,k,code,size,RATE,deadline,base)).lastrowid
    c.execute("INSERT INTO THANH_VIEN_NHOM_MUA(ma_nhom,ma_kh) VALUES(?,?)",(gid,k))
    return list_groups(c,k,code)[0]

def join(c,k,code,expected):
    customer_info(c,k); expire(c)
    g=c.execute("SELECT * FROM NHOM_MUA_CHUNG WHERE ma_moi=?",(code,)).fetchone()
    if not g or g['trang_thai']!='dang_mo' or g['gia_chot'] is None:
        raise ValueError("Nhóm không còn mở hoặc là nhóm cũ.")
    gid,pid,base,size=g['ma_nhom'],g['ma_sp'],g['gia_chot'],g['so_thanh_vien_toi_thieu']
    discount=_money(base*g['giam_gia_pct']/100)
    if expected!=base-discount: raise ValueError("Hãy xác nhận lại giá nhóm.")
    if c.execute("SELECT 1 FROM THANH_VIEN_NHOM_MUA WHERE ma_nhom=? AND ma_kh=?",(gid,k)).fetchone():
        raise ValueError("Bạn đã tham gia nhóm này.")
    _limit(c,k); price(c,pid)
    if available(c,pid,exclude_group=gid)<size: raise ValueError("Tồn kho thay đổi, hiện không đủ hàng cho nhóm.")
    c.execute("INSERT INTO THANH_VIEN_NHOM_MUA(ma_nhom,ma_kh) VALUES(?,?)",(gid,k))
    members=[r[0] for r in c.execute("SELECT ma_kh FROM THANH_VIEN_NHOM_MUA WHERE ma_nhom=?",(gid,))]
    if len(members)==size:
        # Convert the group hold into individual pending order holds atomically.
        for member in members:
            name,phone=customer_info(c,member)
            order=c.execute("""INSERT INTO DON_HANG(ma_kh,loai_don,trang_thai,tong_tien,ten_nguoi_nhan,so_dien_thoai_giao,hinh_thuc_nhan,ma_nhom_mua)
              VALUES(?,'online','cho_xac_nhan',?,?,?,'nhan_tai_cua_hang',?)""",(member,base-discount,name,phone,gid)).lastrowid
            c.execute("INSERT INTO CT_DON_HANG(ma_don_hang,ma_sp,so_luong,don_gia_ban,giam_gia,tang) VALUES(?,?,1,?,?,0)",(order,pid,base,discount))
            c.execute("INSERT INTO THANH_TOAN(ma_don_hang,phuong_thuc,so_tien,trang_thai) VALUES(?,'cod',?,'cho_xac_nhan')",(order,base-discount))
        c.execute("UPDATE NHOM_MUA_CHUNG SET trang_thai='dat_dieu_kien' WHERE ma_nhom=?",(gid,))
    return list_groups(c,k,code)[0]

def leave(c,k,code):
    expire(c)
    g=c.execute("SELECT * FROM NHOM_MUA_CHUNG WHERE ma_moi=?",(code,)).fetchone()
    if not g or g['trang_thai']!='dang_mo' or g['gia_chot'] is None: raise ValueError("Nhóm không còn mở.")
    if not c.execute("SELECT 1 FROM THANH_VIEN_NHOM_MUA WHERE ma_nhom=? AND ma_kh=?",(g['ma_nhom'],k)).fetchone(): raise ValueError("Bạn không thuộc nhóm.")
    if g['ma_chu_nhom']==k:
        c.execute("UPDATE NHOM_MUA_CHUNG SET trang_thai='da_huy' WHERE ma_nhom=?",(g['ma_nhom'],))
    else:
        c.execute("DELETE FROM THANH_VIEN_NHOM_MUA WHERE ma_nhom=? AND ma_kh=?",(g['ma_nhom'],k))
    return {"message":"Đã hủy nhóm hoặc rời nhóm."}
