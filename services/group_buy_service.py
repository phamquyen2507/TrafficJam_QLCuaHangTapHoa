from datetime import datetime


def init_group_buy(conn):
    conn.executescript('''
    CREATE TABLE IF NOT EXISTS CT_MUA_CHUNG (
      ma_ct INTEGER PRIMARY KEY AUTOINCREMENT,
      ten_ct TEXT NOT NULL,
      mo_ta TEXT NOT NULL DEFAULT '',
      giam_phan_tram REAL NOT NULL CHECK(giam_phan_tram > 0 AND giam_phan_tram <= 100),
      so_thanh_vien_toi_thieu INTEGER NOT NULL CHECK(so_thanh_vien_toi_thieu >= 2),
      bat_dau TEXT NOT NULL,
      ket_thuc TEXT NOT NULL,
      trang_thai TEXT NOT NULL DEFAULT 'hoat_dong',
      tao_luc TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS CT_MUA_CHUNG_SP (
      ma_ct INTEGER NOT NULL,
      ma_sp INTEGER NOT NULL,
      PRIMARY KEY(ma_ct, ma_sp),
      FOREIGN KEY(ma_ct) REFERENCES CT_MUA_CHUNG(ma_ct) ON DELETE CASCADE,
      FOREIGN KEY(ma_sp) REFERENCES SAN_PHAM(ma_sp) ON DELETE RESTRICT
    );
    CREATE TABLE IF NOT EXISTS NHOM_MUA_CHUNG (
      ma_nhom INTEGER PRIMARY KEY AUTOINCREMENT,
      ma_ct INTEGER NOT NULL,
      ma_chu_nhom INTEGER NOT NULL,
      ma_moi TEXT NOT NULL UNIQUE,
      trang_thai TEXT NOT NULL DEFAULT 'dang_cho',
      tao_luc TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
      FOREIGN KEY(ma_ct) REFERENCES CT_MUA_CHUNG(ma_ct),
      FOREIGN KEY(ma_chu_nhom) REFERENCES KHACH_HANG(ma_kh)
    );
    CREATE TABLE IF NOT EXISTS TV_NHOM_MUA_CHUNG (
      ma_nhom INTEGER NOT NULL,
      ma_kh INTEGER NOT NULL,
      tham_gia_luc TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
      PRIMARY KEY(ma_nhom, ma_kh),
      FOREIGN KEY(ma_nhom) REFERENCES NHOM_MUA_CHUNG(ma_nhom) ON DELETE CASCADE,
      FOREIGN KEY(ma_kh) REFERENCES KHACH_HANG(ma_kh)
    );
    CREATE TABLE IF NOT EXISTS SP_TV_NHOM_MUA_CHUNG (
      ma_nhom INTEGER NOT NULL,
      ma_kh INTEGER NOT NULL,
      ma_sp INTEGER NOT NULL,
      so_luong INTEGER NOT NULL CHECK(so_luong > 0),
      PRIMARY KEY(ma_nhom, ma_kh, ma_sp),
      FOREIGN KEY(ma_nhom, ma_kh) REFERENCES TV_NHOM_MUA_CHUNG(ma_nhom, ma_kh) ON DELETE CASCADE,
      FOREIGN KEY(ma_sp) REFERENCES SAN_PHAM(ma_sp)
    );
    CREATE TABLE IF NOT EXISTS THONG_BAO_KHACH_HANG (
      ma_tb INTEGER PRIMARY KEY AUTOINCREMENT,
      ma_kh INTEGER NOT NULL,
      loai TEXT NOT NULL,
      tieu_de TEXT NOT NULL,
      noi_dung TEXT NOT NULL,
      ma_nhom INTEGER,
      ma_don_hang INTEGER,
      da_doc INTEGER NOT NULL DEFAULT 0,
      tao_luc TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
      FOREIGN KEY(ma_kh) REFERENCES KHACH_HANG(ma_kh)
    );
    CREATE INDEX IF NOT EXISTS idx_tb_khach ON THONG_BAO_KHACH_HANG(ma_kh, da_doc, tao_luc);
    CREATE TABLE IF NOT EXISTS LY_DO_HUY_DON (
      ma_don_hang INTEGER PRIMARY KEY,
      ma_kh INTEGER NOT NULL,
      ly_do TEXT NOT NULL,
      huy_luc TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
      FOREIGN KEY(ma_don_hang) REFERENCES DON_HANG(ma_don_hang),
      FOREIGN KEY(ma_kh) REFERENCES KHACH_HANG(ma_kh)
    );
    CREATE TABLE IF NOT EXISTS DON_MUA_CHUNG (
      ma_nhom INTEGER NOT NULL,
      ma_kh INTEGER NOT NULL,
      ma_don_hang INTEGER NOT NULL UNIQUE,
      tao_luc TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
      PRIMARY KEY(ma_nhom, ma_kh),
      FOREIGN KEY(ma_nhom) REFERENCES NHOM_MUA_CHUNG(ma_nhom) ON DELETE CASCADE,
      FOREIGN KEY(ma_kh) REFERENCES KHACH_HANG(ma_kh),
      FOREIGN KEY(ma_don_hang) REFERENCES DON_HANG(ma_don_hang)
    );
    CREATE INDEX IF NOT EXISTS idx_nhom_mua_ct ON NHOM_MUA_CHUNG(ma_ct, trang_thai);
    ''')


def notify_group_members(conn, ma_nhom, loai, tieu_de, noi_dung):
    members = conn.execute('SELECT ma_kh FROM TV_NHOM_MUA_CHUNG WHERE ma_nhom=?', (ma_nhom,)).fetchall()
    conn.executemany('''INSERT INTO THONG_BAO_KHACH_HANG(ma_kh,loai,tieu_de,noi_dung,ma_nhom)
      VALUES(?,?,?,?,?)''', [(r[0], loai, tieu_de, noi_dung, ma_nhom) for r in members])



def create_group_orders(conn, ma_nhom):
    """Tạo đơn riêng cho từng thành viên khi nhóm đủ điều kiện.
    Caller phải chạy trong transaction để việc tạo đơn và trừ kho là nguyên tử.
    """
    group = conn.execute("""SELECT g.ma_nhom,g.trang_thai,c.giam_phan_tram,c.so_thanh_vien_toi_thieu
        FROM NHOM_MUA_CHUNG g JOIN CT_MUA_CHUNG c ON c.ma_ct=g.ma_ct
        WHERE g.ma_nhom=?""", (ma_nhom,)).fetchone()
    if not group or group['trang_thai'] not in ('du_dieu_kien', 'dang_cho'):
        return []
    members = conn.execute("""SELECT t.ma_kh,k.ho_ten,k.so_dien_thoai
        FROM TV_NHOM_MUA_CHUNG t JOIN KHACH_HANG k ON k.ma_kh=t.ma_kh
        WHERE t.ma_nhom=? ORDER BY t.tham_gia_luc""", (ma_nhom,)).fetchall()
    if len(members) < group['so_thanh_vien_toi_thieu']:
        return []
    created = []
    for member in members:
        existing = conn.execute("SELECT ma_don_hang FROM DON_MUA_CHUNG WHERE ma_nhom=? AND ma_kh=?",
                                (ma_nhom, member['ma_kh'])).fetchone()
        if existing:
            created.append(existing['ma_don_hang'])
            continue
        items = conn.execute("""SELECT s.ma_sp,s.so_luong,p.ten_sp,p.gia_ban
            FROM SP_TV_NHOM_MUA_CHUNG s JOIN SAN_PHAM p ON p.ma_sp=s.ma_sp
            WHERE s.ma_nhom=? AND s.ma_kh=? ORDER BY s.ma_sp""",
            (ma_nhom, member['ma_kh'])).fetchall()
        if not items:
            raise ValueError('Thành viên trong nhóm chưa chọn sản phẩm.')
        total = 0
        line_rows = []
        for item in items:
            qty = int(item['so_luong'])
            price = int(round(float(item['gia_ban'])))
            line_total = price * qty
            discount = int(round(line_total * float(group['giam_phan_tram']) / 100))
            total += line_total - discount
            line_rows.append((item['ma_sp'], qty, price, discount))
        # Giữ và trừ tồn kho ngay trong cùng transaction để tránh bán vượt tồn.
        for pid, qty, _, _ in line_rows:
            changed = conn.execute("""UPDATE TON_KHO SET so_luong_ton=so_luong_ton-?,
                cap_nhat_luc=CURRENT_TIMESTAMP WHERE ma_sp=? AND so_luong_ton>=?""",
                (qty, pid, qty)).rowcount
            if changed != 1:
                raise ValueError('Tồn kho thay đổi, không thể xác nhận toàn bộ đơn mua chung. Vui lòng liên hệ cửa hàng.')
        order_id = conn.execute("""INSERT INTO DON_HANG
            (ma_kh,ma_nv,loai_don,trang_thai,tong_tien,ten_nguoi_nhan,so_dien_thoai_giao,hinh_thuc_nhan,xac_nhan_luc,da_giu_kho)
            VALUES (?,NULL,'online','cho_xac_nhan',?,?,?,'nhan_tai_cua_hang',NULL,1)""",
            (member['ma_kh'], total, member['ho_ten'], member['so_dien_thoai'])).lastrowid
        conn.executemany("""INSERT INTO CT_DON_HANG
            (ma_don_hang,ma_sp,so_luong,don_gia_ban,giam_gia) VALUES (?,?,?,?,?)""",
            [(order_id, pid, qty, price, discount) for pid, qty, price, discount in line_rows])
        conn.execute("""INSERT INTO THANH_TOAN(ma_don_hang,phuong_thuc,so_tien,trang_thai)
            VALUES (?,'cod',?,'cho_xac_nhan')""", (order_id, total))
        conn.execute("INSERT INTO DON_MUA_CHUNG(ma_nhom,ma_kh,ma_don_hang) VALUES(?,?,?)",
                     (ma_nhom, member['ma_kh'], order_id))
        conn.execute("""INSERT INTO THONG_BAO_KHACH_HANG(ma_kh,loai,tieu_de,noi_dung,ma_nhom,ma_don_hang)
            VALUES(?,'mua_chung','Đơn mua chung đã được tạo',?,?,?)""",
            (member['ma_kh'], f'Nhóm đã đủ điều kiện. Đơn hàng #{order_id} đã được tạo với ưu đãi {group["giam_phan_tram"]}%, tồn kho đã được giữ và đơn đang chờ cửa hàng xác nhận. Hình thức nhận tại cửa hàng, thanh toán khi nhận.', ma_nhom, order_id))
        created.append(order_id)
    conn.execute("UPDATE NHOM_MUA_CHUNG SET trang_thai='da_tao_don' WHERE ma_nhom=?", (ma_nhom,))
    return created


def process_expired_groups(conn):
    # Đánh dấu hết hạn; nhóm đủ thành viên sẽ tạo đơn riêng cho từng thành viên.
    expired = conn.execute("""SELECT g.ma_nhom,c.so_thanh_vien_toi_thieu,
      (SELECT COUNT(*) FROM TV_NHOM_MUA_CHUNG t WHERE t.ma_nhom=g.ma_nhom) AS so_tv
      FROM NHOM_MUA_CHUNG g JOIN CT_MUA_CHUNG c ON c.ma_ct=g.ma_ct
      WHERE g.trang_thai='dang_cho' AND datetime(c.ket_thuc)<=datetime('now')""").fetchall()
    for row in expired:
        if row['so_tv'] >= row['so_thanh_vien_toi_thieu']:
            conn.execute("UPDATE NHOM_MUA_CHUNG SET trang_thai='du_dieu_kien' WHERE ma_nhom=? AND trang_thai='dang_cho'", (row['ma_nhom'],))
            conn.execute('SAVEPOINT group_order_conversion')
            try:
                create_group_orders(conn, row['ma_nhom'])
                conn.execute('RELEASE SAVEPOINT group_order_conversion')
                notify_group_members(conn, row['ma_nhom'], 'mua_chung', 'Nhóm đã đủ điều kiện', 'Nhóm đã đạt số thành viên tối thiểu và hệ thống đã tạo đơn hàng áp dụng ưu đãi.')
            except ValueError as err:
                conn.execute('ROLLBACK TO SAVEPOINT group_order_conversion')
                conn.execute('RELEASE SAVEPOINT group_order_conversion')
                conn.execute("UPDATE NHOM_MUA_CHUNG SET trang_thai='that_bai' WHERE ma_nhom=?", (row['ma_nhom'],))
                notify_group_members(conn, row['ma_nhom'], 'mua_chung', 'Nhóm không thể tạo đơn', str(err))
        else:
            conn.execute("UPDATE NHOM_MUA_CHUNG SET trang_thai='that_bai' WHERE ma_nhom=? AND trang_thai='dang_cho'", (row['ma_nhom'],))
            notify_group_members(conn, row['ma_nhom'], 'mua_chung', 'Nhóm mua chung chưa đủ thành viên', 'Chương trình đã hết hạn và nhóm chưa đủ số thành viên tối thiểu.')
    # Bù các nhóm đủ điều kiện trước đó nhưng chưa kịp tạo đơn.
    ready = conn.execute("SELECT ma_nhom FROM NHOM_MUA_CHUNG WHERE trang_thai='du_dieu_kien'").fetchall()
    for row in ready:
        conn.execute('SAVEPOINT retry_group_order_conversion')
        try:
            create_group_orders(conn, row['ma_nhom'])
            conn.execute('RELEASE SAVEPOINT retry_group_order_conversion')
        except ValueError as err:
            conn.execute('ROLLBACK TO SAVEPOINT retry_group_order_conversion')
            conn.execute('RELEASE SAVEPOINT retry_group_order_conversion')
            conn.execute("UPDATE NHOM_MUA_CHUNG SET trang_thai='that_bai' WHERE ma_nhom=?", (row['ma_nhom'],))
            notify_group_members(conn, row['ma_nhom'], 'mua_chung', 'Nhóm không thể tạo đơn', str(err))


def campaign_list(conn, active_only=False):
    process_expired_groups(conn)
    conn.commit()
    where = "WHERE c.trang_thai='hoat_dong' AND datetime('now') BETWEEN c.bat_dau AND c.ket_thuc" if active_only else ''
    rows = conn.execute(f'''SELECT c.*, COUNT(DISTINCT g.ma_nhom) AS so_nhom
      FROM CT_MUA_CHUNG c LEFT JOIN NHOM_MUA_CHUNG g ON g.ma_ct=c.ma_ct
      {where} GROUP BY c.ma_ct ORDER BY c.ma_ct DESC''').fetchall()
    result=[]
    for r in rows:
        item=dict(r)
        item['san_pham']=[dict(x) for x in conn.execute('''SELECT p.ma_sp,p.ten_sp,p.gia_ban,COALESCE(t.so_luong_ton,0) so_luong_ton
          FROM CT_MUA_CHUNG_SP cp JOIN SAN_PHAM p ON p.ma_sp=cp.ma_sp LEFT JOIN TON_KHO t ON t.ma_sp=p.ma_sp
          WHERE cp.ma_ct=? ORDER BY p.ten_sp''',(r['ma_ct'],))]
        result.append(item)
    return result


def group_details(conn, ma_nhom, ma_kh=None):
    row=conn.execute('''SELECT g.*,c.ten_ct,c.giam_phan_tram,c.so_thanh_vien_toi_thieu,c.ket_thuc,c.trang_thai AS trang_thai_ct
      FROM NHOM_MUA_CHUNG g JOIN CT_MUA_CHUNG c ON c.ma_ct=g.ma_ct WHERE g.ma_nhom=?''',(ma_nhom,)).fetchone()
    if not row: return None
    item=dict(row)
    item['thanh_vien']=[dict(x) for x in conn.execute('''SELECT k.ma_kh,k.ho_ten,tm.tham_gia_luc FROM TV_NHOM_MUA_CHUNG tm
      JOIN KHACH_HANG k ON k.ma_kh=tm.ma_kh WHERE tm.ma_nhom=? ORDER BY tm.tham_gia_luc''',(ma_nhom,)).fetchall()]
    item['so_thanh_vien']=len(item['thanh_vien'])
    if item['so_thanh_vien'] >= item['so_thanh_vien_toi_thieu'] and item['trang_thai']=='dang_cho':
        item['trang_thai']='du_dieu_kien'
    order_sql='''SELECT d.ma_don_hang,d.ma_kh,d.tong_tien,d.trang_thai
      FROM DON_MUA_CHUNG m JOIN DON_HANG d ON d.ma_don_hang=m.ma_don_hang
      WHERE m.ma_nhom=?'''
    order_args=[ma_nhom]
    if ma_kh is not None:
        order_sql+=' AND d.ma_kh=?'
        order_args.append(ma_kh)
    order_sql+=' ORDER BY d.ma_don_hang'
    item['don_hang']=[dict(x) for x in conn.execute(order_sql,order_args).fetchall()]
    item['san_pham']=[dict(x) for x in conn.execute('''SELECT p.ma_sp,p.ten_sp,p.gia_ban,SUM(s.so_luong) tong_so_luong
      FROM SP_TV_NHOM_MUA_CHUNG s JOIN SAN_PHAM p ON p.ma_sp=s.ma_sp
      WHERE s.ma_nhom=? GROUP BY p.ma_sp,p.ten_sp,p.gia_ban ORDER BY p.ten_sp''',(ma_nhom,)).fetchall()]
    return item
