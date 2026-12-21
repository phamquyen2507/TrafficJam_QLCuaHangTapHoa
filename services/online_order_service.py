from services.batch_stock import allocate, restore, check_order_expiry

from services.sales_service import calculate_cart
from services.khach_hang_tich_diem import _phone

TRANG_THAI = {
    'cho_xac_nhan': 'Chờ xác nhận',
    'da_xac_nhan': 'Đã xác nhận',
    'dang_giao': 'Đang giao',
    'da_giao': 'Đã giao',
    'san_sang_nhan': 'Sẵn sàng đến nhận',
    'da_nhan': 'Đã nhận tại cửa hàng',
    'da_huy': 'Đã hủy',
}


def init_online_orders(conn):
    conn.execute("INSERT OR IGNORE INTO VAI_TRO(ten_vai_tro) VALUES('Khách hàng')")
    cols = {row[1] for row in conn.execute('PRAGMA table_info(DON_HANG)')}
    for field, sqltype in {
        'ten_nguoi_nhan': 'TEXT',
        'so_dien_thoai_giao': 'TEXT',
        'xac_nhan_luc': 'TEXT',
        'da_giao_luc': 'TEXT',
        'hinh_thuc_nhan': "TEXT NOT NULL DEFAULT 'giao_tan_noi'",
        'hoan_tat_luc': 'TEXT',
        'ly_do_huy': 'TEXT',
        'huy_luc': 'TEXT',
        'ma_nhom_mua': 'INTEGER',
    }.items():
        if field not in cols:
            conn.execute(f'ALTER TABLE DON_HANG ADD COLUMN {field} {sqltype}')
    conn.execute('''CREATE TABLE IF NOT EXISTS NHOM_MUA_CHUNG (
        ma_nhom INTEGER PRIMARY KEY AUTOINCREMENT, ma_sp INTEGER NOT NULL, ma_chu_nhom INTEGER NOT NULL,
        ma_moi TEXT NOT NULL UNIQUE, so_thanh_vien_toi_thieu INTEGER NOT NULL CHECK(so_thanh_vien_toi_thieu BETWEEN 2 AND 50),
        giam_gia_pct REAL NOT NULL CHECK(giam_gia_pct BETWEEN 0 AND 50),
        han_tham_gia TEXT NOT NULL, trang_thai TEXT NOT NULL DEFAULT 'dang_mo',
        tao_luc TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(ma_sp) REFERENCES SAN_PHAM(ma_sp), FOREIGN KEY(ma_chu_nhom) REFERENCES KHACH_HANG(ma_kh)
    )''')
    conn.execute('''CREATE TABLE IF NOT EXISTS THANH_VIEN_NHOM_MUA (
        ma_nhom INTEGER NOT NULL, ma_kh INTEGER NOT NULL, tham_gia_luc TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        PRIMARY KEY(ma_nhom, ma_kh), FOREIGN KEY(ma_nhom) REFERENCES NHOM_MUA_CHUNG(ma_nhom) ON DELETE CASCADE,
        FOREIGN KEY(ma_kh) REFERENCES KHACH_HANG(ma_kh) ON DELETE CASCADE
    )''')
    conn.execute('CREATE INDEX IF NOT EXISTS idx_nhom_mua_han ON NHOM_MUA_CHUNG(trang_thai, han_tham_gia)')


def dat_hang_online(conn, *, ma_kh, items, ten_nguoi_nhan, so_dien_thoai,
                    dia_chi, phuong_thuc, ma_km=None, ma_nhom_mua=None, hinh_thuc_nhan='giao_tan_noi'):
    if hinh_thuc_nhan not in {'giao_tan_noi', 'nhan_tai_cua_hang'}:
        raise ValueError('Hình thức nhận hàng không hợp lệ.')
    if phuong_thuc not in {'cod', 'chuyen_khoan'}:
        raise ValueError('Chọn thanh toán khi nhận hoặc chuyển khoản.')
    ten_nguoi_nhan = (ten_nguoi_nhan or '').strip()
    dia_chi = (dia_chi or '').strip()
    phone = _phone(so_dien_thoai)
    if not 2 <= len(ten_nguoi_nhan) <= 100:
        raise ValueError('Họ tên người nhận phải dài từ 2 đến 100 ký tự.')
    if not phone:
        raise ValueError('Cần cung cấp số điện thoại giao hàng hợp lệ.')
    if hinh_thuc_nhan == 'giao_tan_noi':
        if not 5 <= len(dia_chi) <= 255:
            raise ValueError('Địa chỉ giao hàng phải dài từ 5 đến 255 ký tự.')
    else:
        # Nhận tại cửa hàng: không lưu địa chỉ riêng tư không cần thiết.
        dia_chi = None
    if conn.execute('SELECT 1 FROM KHACH_HANG WHERE ma_kh=?', (ma_kh,)).fetchone() is None:
        raise ValueError('Không tìm thấy hồ sơ khách hàng.')
    summary = calculate_cart(conn, items, ma_km)
    group_id = None
    if ma_nhom_mua:
        group = conn.execute("SELECT ma_nhom,ma_sp,giam_gia_pct,trang_thai,han_tham_gia FROM NHOM_MUA_CHUNG WHERE ma_moi=?", (str(ma_nhom_mua).strip().upper(),)).fetchone()
        if not group or group['trang_thai'] != 'dat_dieu_kien':
            raise ValueError('Mã nhóm chưa đạt điều kiện ưu đãi hoặc không tồn tại.')
        if not conn.execute('SELECT 1 FROM THANH_VIEN_NHOM_MUA WHERE ma_nhom=? AND ma_kh=?', (group['ma_nhom'], ma_kh)).fetchone():
            raise ValueError('Bạn chưa tham gia nhóm mua chung này.')
        target = next((x for x in summary['items'] if x['ma_sp'] == group['ma_sp']), None)
        if not target:
            raise ValueError('Giỏ hàng cần có sản phẩm thuộc nhóm mua chung.')
        discount_group = int(max(0, target['thanh_tien'] - target['giam_gia']) * float(group['giam_gia_pct']) / 100)
        target['giam_gia'] += discount_group
        summary['tien_giam'] += discount_group
        summary['tong_thanh_toan'] = max(0, summary['tong_thanh_toan'] - discount_group)
        group_id = group['ma_nhom']
    if ma_km and not (summary.get('khuyen_mai') or {}).get('hop_le'):
        raise ValueError((summary.get('khuyen_mai') or {}).get('thong_bao', 'Mã khuyến mãi không hợp lệ.'))
    cur = conn.execute('''INSERT INTO DON_HANG
        (ma_kh, ma_nv, loai_don, trang_thai, tong_tien, dia_chi_giao,
         ten_nguoi_nhan, so_dien_thoai_giao, hinh_thuc_nhan, ma_nhom_mua)
        VALUES (?, NULL, 'online', 'cho_xac_nhan', ?, ?, ?, ?, ?, ?)''',
        (ma_kh, summary['tong_thanh_toan'], dia_chi, ten_nguoi_nhan, phone, hinh_thuc_nhan, group_id))
    ma_don = cur.lastrowid
    for row in summary['items']:
        conn.execute('''INSERT INTO CT_DON_HANG
            (ma_don_hang, ma_sp, so_luong, don_gia_ban, giam_gia)
            VALUES (?, ?, ?, ?, ?)''',
            (ma_don, row['ma_sp'], row['so_luong'], row['don_gia'], row['giam_gia']))
    # Cho thanh toan. Ghi phuong thuc, KHONG coi nhu da nhan tien.
    conn.execute('''INSERT INTO THANH_TOAN(ma_don_hang, phuong_thuc, so_tien, trang_thai)
        VALUES (?, ?, ?, 'cho_xac_nhan')''',
        (ma_don, phuong_thuc, summary['tong_thanh_toan']))
    return {'ma_don_hang': ma_don, 'trang_thai': 'cho_xac_nhan',
            'tong_thanh_toan': summary['tong_thanh_toan'], 'phuong_thuc': phuong_thuc,
            'hinh_thuc_nhan': hinh_thuc_nhan}


def lay_danh_sach_don(conn, ma_kh=None):
    sql = '''SELECT d.ma_don_hang, d.ma_kh, k.ho_ten AS ten_khach,
        d.ten_nguoi_nhan, d.so_dien_thoai_giao, d.dia_chi_giao, d.hinh_thuc_nhan,
        d.ngay_dat, d.trang_thai, d.ly_do_huy, d.huy_luc, d.tong_tien, t.phuong_thuc,
        t.trang_thai AS trang_thai_thanh_toan, d.xac_nhan_luc, d.da_giao_luc
        FROM DON_HANG d JOIN KHACH_HANG k ON k.ma_kh=d.ma_kh
        JOIN THANH_TOAN t ON t.ma_don_hang=d.ma_don_hang
        WHERE d.loai_don='online' '''
    args = ()
    if ma_kh is not None:
        sql += ' AND d.ma_kh=?'
        args = (ma_kh,)
    sql += ' ORDER BY d.ma_don_hang DESC LIMIT 200'
    orders = [dict(r) for r in conn.execute(sql, args).fetchall()]
    for order in orders:
        order['items'] = [dict(r) for r in conn.execute('''
          SELECT ct.ma_sp, sp.ten_sp, ct.so_luong, ct.don_gia_ban, ct.giam_gia
          FROM CT_DON_HANG ct JOIN SAN_PHAM sp ON sp.ma_sp=ct.ma_sp
          WHERE ct.ma_don_hang=? ORDER BY ct.ma_sp''', (order['ma_don_hang'],))]
        order['nhan_trang_thai'] = TRANG_THAI.get(order['trang_thai'], order['trang_thai'])
    return orders


def _move_stock(conn, ma_don, amount, ma_nv=None):
    """amount=-1: tru kho; amount=1: hoan kho trong transaction.
    Chi goi sau khi da kiem tra TRANG THAI don (de tranh tru/hoan lap).
    """
    items = conn.execute('SELECT ma_sp, so_luong FROM CT_DON_HANG WHERE ma_don_hang=?', (ma_don,)).fetchall()
    if not items:
        raise ValueError('Đơn hàng chưa có sản phẩm.')
    for item in items:
        ma_sp, so_luong = int(item[0]), int(item[1])
        if amount < 0:
            allocate(conn, ma_sp, so_luong, ma_don, ma_nv)
        else:
            restore(conn, ma_sp, so_luong, ma_don, ma_nv)


def xu_ly_don_online(conn, *, ma_don, ma_nv, hanh_dong):
    """Caller phai BEGIN IMMEDIATE; khong tao hoa don moi."""
    order = conn.execute('''SELECT d.trang_thai, t.trang_thai, t.phuong_thuc, d.hinh_thuc_nhan
        FROM DON_HANG d JOIN THANH_TOAN t ON t.ma_don_hang=d.ma_don_hang
        WHERE d.ma_don_hang=? AND d.loai_don='online' ''', (ma_don,)).fetchone()
    if order is None:
        raise ValueError('Không tìm thấy đơn online.')
    status, paid, method, fulfillment = order
    if hanh_dong == 'xac_nhan':
        if status != 'cho_xac_nhan':
            raise ValueError('Chỉ xác nhận đơn đang chờ. Không thể trừ kho lần hai.')
        _move_stock(conn, ma_don, -1, ma_nv)
        conn.execute('''UPDATE DON_HANG SET trang_thai='da_xac_nhan', ma_nv=?,
            xac_nhan_luc=CURRENT_TIMESTAMP WHERE ma_don_hang=?''', (ma_nv, ma_don))
    elif hanh_dong == 'da_nhan_tien':
        if method != 'chuyen_khoan' or status not in {'da_xac_nhan', 'dang_giao', 'san_sang_nhan'}:
            raise ValueError('Chỉ xác nhận chuyển khoản cho đơn đã được chấp nhận.')
        if paid == 'thanh_cong':
            raise ValueError('Đơn này đã được ghi nhận thanh toán.')
        conn.execute("UPDATE THANH_TOAN SET trang_thai='thanh_cong', thoi_diem=CURRENT_TIMESTAMP WHERE ma_don_hang=?", (ma_don,))
    elif hanh_dong == 'dang_giao':
        check_order_expiry(conn, ma_don)
        if fulfillment != 'giao_tan_noi':
            raise ValueError('Đơn nhận tại cửa hàng không chuyển sang Đang giao.')
        if status != 'da_xac_nhan':
            raise ValueError('Phải xác nhận đơn trước khi giao.')
        if method == 'chuyen_khoan' and paid != 'thanh_cong':
            raise ValueError('Chưa xác minh đã nhận chuyển khoản.')
        conn.execute("UPDATE DON_HANG SET trang_thai='dang_giao' WHERE ma_don_hang=?", (ma_don,))
    elif hanh_dong == 'da_giao':
        check_order_expiry(conn, ma_don)
        if fulfillment != 'giao_tan_noi':
            raise ValueError('Đơn nhận tại cửa hàng không có trạng thái Đã giao.')
        if status != 'dang_giao':
            raise ValueError('Đơn chưa ở trạng thái Đang giao.')
        if method == 'chuyen_khoan' and paid != 'thanh_cong':
            raise ValueError('Chưa xác minh tiền chuyển khoản.')
        if method == 'cod':
           
            conn.execute("UPDATE THANH_TOAN SET trang_thai='thanh_cong', thoi_diem=CURRENT_TIMESTAMP WHERE ma_don_hang=?", (ma_don,))
        conn.execute('''UPDATE DON_HANG SET trang_thai='da_giao',
            da_giao_luc=CURRENT_TIMESTAMP, hoan_tat_luc=CURRENT_TIMESTAMP
            WHERE ma_don_hang=?''', (ma_don,))
    elif hanh_dong == 'san_sang_nhan':
        check_order_expiry(conn, ma_don)
        if fulfillment != 'nhan_tai_cua_hang' or status != 'da_xac_nhan':
            raise ValueError('Chỉ chuẩn bị nhận tại cửa hàng với đơn đã xác nhận.')
        conn.execute("UPDATE DON_HANG SET trang_thai='san_sang_nhan' WHERE ma_don_hang=?", (ma_don,))
    elif hanh_dong == 'da_nhan':
        check_order_expiry(conn, ma_don)
        if fulfillment != 'nhan_tai_cua_hang' or status != 'san_sang_nhan':
            raise ValueError('Đơn chưa sẵn sàng để khách đến nhận.')
        if method == 'chuyen_khoan' and paid != 'thanh_cong':
            raise ValueError('Cần xác minh đã nhận tiền chuyển khoản trước khi giao hàng.')
        if method == 'cod':
            
            conn.execute("UPDATE THANH_TOAN SET trang_thai='thanh_cong', thoi_diem=CURRENT_TIMESTAMP WHERE ma_don_hang=?", (ma_don,))
        conn.execute("UPDATE DON_HANG SET trang_thai='da_nhan', hoan_tat_luc=CURRENT_TIMESTAMP WHERE ma_don_hang=?", (ma_don,))
    elif hanh_dong == 'huy':
        if status not in {'cho_xac_nhan', 'da_xac_nhan'} and not (
            fulfillment == 'nhan_tai_cua_hang' and status == 'san_sang_nhan'
        ):
            raise ValueError('Đơn đã giao hoặc đã nhận không thể hủy tự động.')
        if paid == 'thanh_cong':
            raise ValueError('Đơn đã nhận tiền; cần hoàn tiền theo quy trình riêng trước khi hủy.')
        if status in {'da_xac_nhan', 'san_sang_nhan'}:
            _move_stock(conn, ma_don, 1, ma_nv)
        conn.execute("UPDATE DON_HANG SET trang_thai='da_huy' WHERE ma_don_hang=?", (ma_don,))
    else:
        raise ValueError('Hành động không hợp lệ.')
    return {'ma_don_hang': ma_don, 'hanh_dong': hanh_dong, 'thanh_cong': True}


def khach_huy_don(conn, *, ma_don, ma_kh, ly_do):
    """Huy don cua chinh khach; caller phai BEGIN IMMEDIATE."""
    ly_do = (ly_do or '').strip()
    if not 3 <= len(ly_do) <= 500:
        raise ValueError('Lý do hủy phải có từ 3 đến 500 ký tự.')
    row = conn.execute('''SELECT d.trang_thai, t.trang_thai, d.hinh_thuc_nhan
        FROM DON_HANG d JOIN THANH_TOAN t ON t.ma_don_hang=d.ma_don_hang
        WHERE d.ma_don_hang=? AND d.ma_kh=? AND d.loai_don="online"''', (ma_don, ma_kh)).fetchone()
    if row is None:
        raise ValueError('Không tìm thấy đơn hàng của bạn.')
    status, paid, fulfillment = row
    if status not in {'cho_xac_nhan', 'da_xac_nhan'} and not (fulfillment == 'nhan_tai_cua_hang' and status == 'san_sang_nhan'):
        raise ValueError('Đơn hàng hiện không còn ở trạng thái được phép hủy.')
    if status in {'da_xac_nhan', 'san_sang_nhan'}:
        _move_stock(conn, ma_don, 1)
    payment_status = 'cho_hoan_tien' if paid == 'thanh_cong' else 'da_huy'
    conn.execute('UPDATE THANH_TOAN SET trang_thai=? WHERE ma_don_hang=?', (payment_status, ma_don))
    conn.execute('''UPDATE DON_HANG SET trang_thai='da_huy', ly_do_huy=?, huy_luc=CURRENT_TIMESTAMP
        WHERE ma_don_hang=? AND ma_kh=?''', (ly_do, ma_don, ma_kh))
    return {'ma_don_hang': ma_don, 'trang_thai': 'da_huy', 'ly_do_huy': ly_do,
            'thanh_toan': payment_status, 'thong_bao': 'Đã ghi nhận yêu cầu hủy đơn.' if payment_status == 'da_huy' else 'Đơn đã hủy. Khoản thanh toán đã được chuyển sang trạng thái chờ hoàn tiền.'}


def tao_nhom_mua(conn, *, ma_kh, ma_sp, so_thanh_vien, giam_gia_pct, so_gio):
    from datetime import datetime, timedelta
    import secrets
    if not 2 <= so_thanh_vien <= 50 or not 1 <= so_gio <= 168 or not 0 <= giam_gia_pct <= 50:
        raise ValueError('Thông tin nhóm mua không hợp lệ.')
    product = conn.execute("SELECT ma_sp FROM SAN_PHAM WHERE ma_sp=? AND trang_thai='dang_ban'", (ma_sp,)).fetchone()
    if not product:
        raise ValueError('Sản phẩm không tồn tại hoặc đã ngừng bán.')
    code = secrets.token_urlsafe(6).replace('-', '').replace('_', '')[:10].upper()
    deadline = (datetime.now() + timedelta(hours=so_gio)).isoformat(timespec='seconds')
    cur = conn.execute('''INSERT INTO NHOM_MUA_CHUNG(ma_sp,ma_chu_nhom,ma_moi,so_thanh_vien_toi_thieu,giam_gia_pct,han_tham_gia)
        VALUES(?,?,?,?,?,?)''', (ma_sp, ma_kh, code, so_thanh_vien, giam_gia_pct, deadline))
    conn.execute('INSERT INTO THANH_VIEN_NHOM_MUA(ma_nhom,ma_kh) VALUES(?,?)', (cur.lastrowid, ma_kh))
    return cur.lastrowid, code


def tham_gia_nhom_mua(conn, *, ma_kh, ma_moi):
    from datetime import datetime
    group = conn.execute('''SELECT ma_nhom, so_thanh_vien_toi_thieu, han_tham_gia, trang_thai
        FROM NHOM_MUA_CHUNG WHERE ma_moi=?''', (ma_moi.strip().upper(),)).fetchone()
    if not group:
        raise ValueError('Mã mời không tồn tại.')
    if group['trang_thai'] != 'dang_mo' or group['han_tham_gia'] <= datetime.now().isoformat(timespec='seconds'):
        conn.execute("UPDATE NHOM_MUA_CHUNG SET trang_thai='het_han' WHERE ma_nhom=? AND trang_thai='dang_mo'", (group['ma_nhom'],))
        raise ValueError('Nhóm đã hết thời hạn tham gia.')
    conn.execute('INSERT OR IGNORE INTO THANH_VIEN_NHOM_MUA(ma_nhom,ma_kh) VALUES(?,?)', (group['ma_nhom'], ma_kh))
    count = conn.execute('SELECT COUNT(*) FROM THANH_VIEN_NHOM_MUA WHERE ma_nhom=?', (group['ma_nhom'],)).fetchone()[0]
    if count >= group['so_thanh_vien_toi_thieu']:
        conn.execute("UPDATE NHOM_MUA_CHUNG SET trang_thai='dat_dieu_kien' WHERE ma_nhom=? AND trang_thai='dang_mo'", (group['ma_nhom'],))
    return {'ma_nhom': group['ma_nhom'], 'so_thanh_vien': count, 'so_thanh_vien_toi_thieu': group['so_thanh_vien_toi_thieu'], 'trang_thai': 'dat_dieu_kien' if count >= group['so_thanh_vien_toi_thieu'] else 'dang_mo'}


def danh_sach_nhom_mua(conn, ma_kh):
    from datetime import datetime
    conn.execute("UPDATE NHOM_MUA_CHUNG SET trang_thai='het_han' WHERE trang_thai='dang_mo' AND datetime(han_tham_gia)<=datetime('now','localtime')")
    rows = conn.execute('''SELECT n.*, s.ten_sp, s.gia_ban, k.ho_ten AS ten_chu_nhom,
        (SELECT COUNT(*) FROM THANH_VIEN_NHOM_MUA tv WHERE tv.ma_nhom=n.ma_nhom) AS so_thanh_vien,
        EXISTS(SELECT 1 FROM THANH_VIEN_NHOM_MUA tv WHERE tv.ma_nhom=n.ma_nhom AND tv.ma_kh=?) AS da_tham_gia
        FROM NHOM_MUA_CHUNG n JOIN SAN_PHAM s ON s.ma_sp=n.ma_sp JOIN KHACH_HANG k ON k.ma_kh=n.ma_chu_nhom
        WHERE n.trang_thai IN ('dang_mo','dat_dieu_kien','het_han') ORDER BY n.ma_nhom DESC LIMIT 100''', (ma_kh,)).fetchall()
    return [dict(r) for r in rows]
