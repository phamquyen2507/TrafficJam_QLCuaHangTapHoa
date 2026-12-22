"""Quản lý lô. Mọi thao tác ghi chạy trong transaction BEGIN IMMEDIATE của caller."""
from datetime import datetime, timedelta, timezone

def today():
    return datetime.now(timezone(timedelta(hours=7))).date()

def migrate(conn):
    for table, columns in {
        'SAN_PHAM': {'yeu_cau_hsd':'INTEGER NOT NULL DEFAULT 0'},
        'CT_PHIEU_NHAP': {'ngay_san_xuat':'TEXT','han_su_dung':'TEXT'},
        'PHIEU_KIEM_KHO': {'trang_thai':"TEXT NOT NULL DEFAULT 'nhap'"},
    }.items():
        existing = {r[1] for r in conn.execute(f'PRAGMA table_info({table})')}
        for col, spec in columns.items():
            if col not in existing:
                conn.execute(f'ALTER TABLE {table} ADD COLUMN {col} {spec}')
    # Không suy đoán HSD hay phân bổ lịch sử. Chỉ đưa tồn hiện có vào lô tồn cũ.
    conn.execute("""INSERT INTO LO_HANG(ma_sp,nguon,so_luong_ton)
        SELECT t.ma_sp,'ton_cu',t.so_luong_ton FROM TON_KHO t
        WHERE t.so_luong_ton>0 AND NOT EXISTS(SELECT 1 FROM LO_HANG l WHERE l.ma_sp=t.ma_sp)""")

def physical_stock(conn, sp):
    row = conn.execute('SELECT so_luong_ton FROM TON_KHO WHERE ma_sp=?',(sp,)).fetchone()
    if row is None: raise LookupError('Không tìm thấy tồn kho sản phẩm.')
    return int(row[0])

def ensure(conn, sp):
    total = physical_stock(conn, sp)
    n, batch = conn.execute('SELECT COUNT(*),COALESCE(SUM(so_luong_ton),0) FROM LO_HANG WHERE ma_sp=?',(sp,)).fetchone()
    if not n:
        conn.execute("INSERT INTO LO_HANG(ma_sp,nguon,so_luong_ton) VALUES (?,'ton_cu',?)",(sp,total))
    elif total != batch:
        raise ValueError(f'Tồn tổng và tồn theo lô không khớp (SP {sp}: {total}/{batch}). Cần kiểm tra dữ liệu.')

def available(conn, sp, *, exclude_order=None, exclude_group=None):
    total = physical_stock(conn, sp)
    required = conn.execute('SELECT yeu_cau_hsd FROM SAN_PHAM WHERE ma_sp=?',(sp,)).fetchone()[0]
    rows = conn.execute("""SELECT l.so_luong_ton,l.han_su_dung,
       COALESCE((SELECT SUM(h.so_luong) FROM HUY_HANG h WHERE h.ma_lo=l.ma_lo AND h.trang_thai='cho_huy'),0)
       FROM LO_HANG l WHERE l.ma_sp=?""",(sp,)).fetchall()
    if not rows:
        sellable = 0 if required else total
    elif sum(r[0] for r in rows)!=total:
        return 0
    else:
        sellable = sum(max(0,q-hold) for q,expiry,hold in rows if (expiry and expiry>=today().isoformat()) or (not expiry and not required))
    # Reserve only pending online orders (confirmed orders have already been deducted).
    pending = conn.execute("""SELECT COALESCE(SUM(c.so_luong),0)
      FROM CT_DON_HANG c JOIN DON_HANG d USING(ma_don_hang)
      WHERE c.ma_sp=? AND d.loai_don='online' AND d.trang_thai='cho_xac_nhan'
      AND d.ma_don_hang<>COALESCE(?,-1)""",(sp,exclude_order)).fetchone()[0]
    # New groups reserve the target quantity; legacy records lack a committed price.
    if conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='TSA_GROUP_BASKET'").fetchone():
        # A basket reserves one unit of each distinct product per target member.
        groups = conn.execute("""SELECT COALESCE(SUM(g.so_thanh_vien_toi_thieu),0)
            FROM NHOM_MUA_CHUNG g WHERE g.trang_thai='dang_mo' AND g.gia_chot IS NOT NULL
            AND julianday(g.han_tham_gia)>julianday('now') AND g.ma_nhom<>COALESCE(?,-1)
            AND (EXISTS(SELECT 1 FROM TSA_GROUP_BASKET b WHERE b.ma_nhom=g.ma_nhom AND b.ma_sp=?)
            OR (g.ma_sp=? AND NOT EXISTS(SELECT 1 FROM TSA_GROUP_BASKET b WHERE b.ma_nhom=g.ma_nhom)))""",
            (exclude_group,sp,sp)).fetchone()[0]
    else:
        groups = conn.execute("""SELECT COALESCE(SUM(so_thanh_vien_toi_thieu),0)
            FROM NHOM_MUA_CHUNG WHERE ma_sp=? AND trang_thai='dang_mo' AND gia_chot IS NOT NULL
            AND julianday(han_tham_gia)>julianday('now') AND ma_nhom<>COALESCE(?,-1)""",
            (sp,exclude_group)).fetchone()[0]
    return max(0,sellable-pending-groups)

def change(conn, lot, delta, reason, ref, employee=None):
    row = conn.execute('SELECT ma_sp,so_luong_ton FROM LO_HANG WHERE ma_lo=?',(lot,)).fetchone()
    if not row: raise ValueError('Không tìm thấy lô hàng.')
    sp, before = row
    ensure(conn,sp)
    after = before+delta
    if after<0: raise ValueError('Không đủ tồn lô.')
    conn.execute('UPDATE LO_HANG SET so_luong_ton=? WHERE ma_lo=?',(after,lot))
    conn.execute('UPDATE TON_KHO SET so_luong_ton=so_luong_ton+?,cap_nhat_luc=CURRENT_TIMESTAMP WHERE ma_sp=?',(delta,sp))
    conn.execute('INSERT INTO LICH_SU_DIEU_CHINH(ma_lo,ma_nv,truoc,sau,ly_do,tham_chieu) VALUES(?,?,?,?,?,?)',(lot,employee,before,after,reason,ref))

def receive(conn, sp, quantity, receipt):
    if type(quantity) is not int or quantity <= 0:
        raise ValueError('Số lượng nhập phải là số nguyên dương.')
    if conn.execute("SELECT 1 FROM LO_HANG WHERE ma_sp=? AND ma_phieu_nhap=?", (sp,receipt)).fetchone():
        raise ValueError('Phiếu đã nhập lô này.')
    ensure(conn,sp)
    nsx, hsd = conn.execute('SELECT ngay_san_xuat,han_su_dung FROM CT_PHIEU_NHAP WHERE ma_phieu_nhap=? AND ma_sp=?',(receipt,sp)).fetchone()
    required = conn.execute('SELECT yeu_cau_hsd FROM SAN_PHAM WHERE ma_sp=?',(sp,)).fetchone()[0]
    if nsx and nsx > today().isoformat(): raise ValueError('Ngày sản xuất không được ở tương lai.')
    if nsx and hsd and nsx > hsd: raise ValueError('Ngày sản xuất sau hạn sử dụng.')
    if required and not hsd: raise ValueError('Sản phẩm yêu cầu hạn sử dụng.')
    if hsd and hsd<today().isoformat(): raise ValueError('Không xác nhận nhập lô đã hết hạn.')
    lot=conn.execute('INSERT INTO LO_HANG(ma_sp,ma_phieu_nhap,ngay_san_xuat,han_su_dung,so_luong_ton) VALUES(?,?,?,?,0)',(sp,receipt,nsx,hsd)).lastrowid
    employee=conn.execute('SELECT ma_nv FROM PHIEU_NHAP WHERE ma_phieu_nhap=?',(receipt,)).fetchone()[0]
    change(conn,lot,quantity,'Nhập hàng',f'PN{receipt}',employee)

def allocate(conn, sp, qty, order, employee=None):
    if type(qty) is not int or qty <= 0:
        raise ValueError('Số lượng xuất phải là số nguyên dương.')
    if employee is None:
        employee = conn.execute('SELECT ma_nv FROM DON_HANG WHERE ma_don_hang=?',(order,)).fetchone()[0]
    ensure(conn,sp)
    if available(conn,sp,exclude_order=order)<qty: raise ValueError(f'Khong du hang: sản phẩm {sp} không đủ tồn có thể bán.')
    if conn.execute('SELECT 1 FROM XUAT_LO x JOIN LO_HANG l USING(ma_lo) WHERE x.ma_don=? AND l.ma_sp=?',(order,sp)).fetchone():
        raise ValueError('Đơn đã được xuất lô.')
    required=conn.execute('SELECT yeu_cau_hsd FROM SAN_PHAM WHERE ma_sp=?',(sp,)).fetchone()[0]
    lots=conn.execute("""SELECT l.ma_lo,l.so_luong_ton-COALESCE((SELECT SUM(h.so_luong) FROM HUY_HANG h WHERE h.ma_lo=l.ma_lo AND h.trang_thai='cho_huy'),0)
       FROM LO_HANG l WHERE l.ma_sp=? AND (l.han_su_dung>=? OR (l.han_su_dung IS NULL AND ?=0))
       ORDER BY l.han_su_dung IS NULL,l.han_su_dung,l.ma_lo""",(sp,today().isoformat(),required)).fetchall()
    for lot, free in lots:
        take=min(qty,max(0,free))
        if take:
            change(conn,lot,-take,'Xuất bán',f'ĐH{order}',employee)
            conn.execute('INSERT INTO XUAT_LO(ma_don,ma_lo,so_luong) VALUES(?,?,?)',(order,lot,take))
            qty-=take
        if not qty: break
    if qty: raise ValueError("Không đủ tồn lô để xuất.")

def restore(conn,sp,qty,order,employee=None):
    if type(qty) is not int or qty <= 0:
        raise ValueError('Số lượng hoàn phải là số nguyên dương.')
    ensure(conn,sp)
    rows=conn.execute('SELECT x.ma_lo,x.so_luong,x.da_hoan FROM XUAT_LO x JOIN LO_HANG l USING(ma_lo) WHERE x.ma_don=? AND l.ma_sp=?',(order,sp)).fetchall()
    if not rows:
        # Đơn đã xuất trước khi nâng cấp: không biết lô gốc.
        lot=conn.execute("INSERT INTO LO_HANG(ma_sp,nguon,so_luong_ton) VALUES(?,'hoan_cu',0)",(sp,)).lastrowid
        change(conn,lot,qty,'Hoàn đơn cũ (không rõ lô)',f'ĐH{order}',employee)
        conn.execute('INSERT INTO XUAT_LO(ma_don,ma_lo,so_luong,da_hoan) VALUES(?,?,?,1)',(order,lot,qty))
        return
    if sum(r[1] for r in rows)!=qty or any(r[2] for r in rows): raise ValueError('Phân bổ lô không hợp lệ hoặc đã hoàn.')
    for lot,q,_ in rows:
        change(conn,lot,q,'Hoàn đơn',f'ĐH{order}',employee)
        conn.execute('UPDATE XUAT_LO SET da_hoan=1 WHERE ma_don=? AND ma_lo=?',(order,lot))

def check_order_expiry(conn,order):
    if conn.execute('''SELECT 1 FROM XUAT_LO x JOIN LO_HANG l USING(ma_lo)
       JOIN SAN_PHAM s ON s.ma_sp=l.ma_sp WHERE x.ma_don=? AND x.da_hoan=0 AND
       (l.han_su_dung<? OR (l.han_su_dung IS NULL AND s.yeu_cau_hsd=1))''',(order,today().isoformat())).fetchone():
        raise ValueError('Lô đã hết hạn hoặc thiếu HSD; cần xử lý đơn trước khi giao.')

def list_lots(conn):
    return [dict(r) for r in conn.execute("""SELECT l.*,s.ten_sp,s.don_vi_tinh,s.quy_cach_dong_goi,s.yeu_cau_hsd,
       COALESCE((SELECT SUM(h.so_luong) FROM HUY_HANG h WHERE h.ma_lo=l.ma_lo AND h.trang_thai='cho_huy'),0) AS cho_huy
       FROM LO_HANG l JOIN SAN_PHAM s USING(ma_sp) ORDER BY l.han_su_dung IS NULL,l.han_su_dung,l.ma_lo""")]

def expiry_alerts(conn, days=7):
    # Cảnh báo kho vật lý, kể cả SKU ngừng bán hoặc đang chờ hủy.
    start=today().isoformat()
    end=(today()+timedelta(days=days)).isoformat()
    return [r for r in list_lots(conn) if r['so_luong_ton']>0 and r['han_su_dung'] and start<=r['han_su_dung']<=end]

def near_expiry(conn,days=7):
    start=today().isoformat(); end=(today()+timedelta(days=days)).isoformat()
    return [{**r,'so_luong_co_the_ban':r['so_luong_ton']-r['cho_huy']} for r in list_lots(conn)
            if r['han_su_dung'] and start<=r['han_su_dung']<=end and r['so_luong_ton']>r['cho_huy']
            and available(conn,r['ma_sp'])>0 and conn.execute("SELECT trang_thai FROM SAN_PHAM WHERE ma_sp=?",(r['ma_sp'],)).fetchone()[0]=='dang_ban']

def mismatches(conn):
    return [dict(r) for r in conn.execute("""SELECT t.ma_sp,s.ten_sp,t.so_luong_ton AS ton_tong,
       COALESCE(SUM(l.so_luong_ton),0) AS ton_lo FROM TON_KHO t JOIN SAN_PHAM s USING(ma_sp)
       LEFT JOIN LO_HANG l USING(ma_sp) GROUP BY t.ma_sp HAVING ton_tong<>ton_lo""")]

def request_disposal(conn,lot,qty,reason,employee):
    row=next((r for r in list_lots(conn) if r['ma_lo']==lot),None)
    if not row or type(qty) is not int or qty<=0 or qty>row['so_luong_ton']-row['cho_huy']: raise ValueError('Số lượng hủy không hợp lệ.')
    if reason not in ('Hết hạn','Hư hỏng','Hao hụt'): raise ValueError('Lý do không hợp lệ.')
    if reason=='Hết hạn' and (not row['han_su_dung'] or row['han_su_dung']>=today().isoformat()): raise ValueError('Lô chưa hết hạn.')
    ensure(conn,row['ma_sp'])
    return conn.execute('INSERT INTO HUY_HANG(ma_lo,so_luong,ly_do,ma_nv) VALUES(?,?,?,?)',(lot,qty,reason,employee)).lastrowid

def confirm_disposal(conn,id,employee):
    row=conn.execute('SELECT ma_lo,so_luong,ly_do,trang_thai FROM HUY_HANG WHERE ma_huy=?',(id,)).fetchone()
    if not row or row[3]!='cho_huy': raise ValueError('Phiếu không còn chờ hủy.')
    change(conn,row[0],-row[1],row[2],f'HUY{id}',employee)
    conn.execute("UPDATE HUY_HANG SET trang_thai='da_huy',ma_nv_xac_nhan=?,ngay_huy=CURRENT_TIMESTAMP WHERE ma_huy=?",(employee,id))

def create_count(conn,lot,actual,reason,employee):
    row=next((r for r in list_lots(conn) if r['ma_lo']==lot),None)
    if not row or type(actual) is not int or not 0<=actual<=1000000: raise ValueError('Số lượng kiểm kho không hợp lệ.')
    if row['cho_huy']: raise ValueError('Xử lý phiếu chờ hủy trước khi kiểm kho.')
    if actual!=row['so_luong_ton'] and not reason.strip(): raise ValueError('Cần lý do chênh lệch.')
    ensure(conn,row['ma_sp'])
    id=conn.execute('INSERT INTO PHIEU_KIEM_KHO(ma_nv,ghi_chu) VALUES(?,?)',(employee,reason)).lastrowid
    conn.execute('INSERT INTO CT_KIEM_LO VALUES(?,?,?,?,?)',(id,lot,row['so_luong_ton'],actual,reason))
    conn.execute('INSERT INTO CT_KIEM_KHO(ma_phieu_kiem,ma_sp,sl_he_thong,sl_thuc_te,ly_do) VALUES(?,?,?,?,?)',(id,row['ma_sp'],row['so_luong_ton'],actual,reason))
    return id

def confirm_count(conn,id,employee):
    row=conn.execute('''SELECT c.*,p.trang_thai,l.so_luong_ton FROM CT_KIEM_LO c JOIN PHIEU_KIEM_KHO p USING(ma_phieu_kiem)
       JOIN LO_HANG l USING(ma_lo) WHERE c.ma_phieu_kiem=?''',(id,)).fetchone()
    if not row or row['trang_thai']!='nhap': raise ValueError('Phiếu không còn là bản nháp.')
    if row['sl_he_thong']!=row['so_luong_ton']: raise ValueError('Tồn đã thay đổi; tạo phiếu kiểm kho mới.')
    if conn.execute("SELECT 1 FROM HUY_HANG WHERE ma_lo=? AND trang_thai='cho_huy'",(row['ma_lo'],)).fetchone(): raise ValueError('Lô đang chờ hủy.')
    change(conn,row['ma_lo'],row['sl_thuc_te']-row['sl_he_thong'],row['ly_do'] or 'Kiểm kho',f'KK{id}',employee)
    conn.execute("UPDATE PHIEU_KIEM_KHO SET trang_thai='da_xac_nhan' WHERE ma_phieu_kiem=?",(id,))
