"""Thông báo theo tài khoản; không thay đổi nghiệp vụ kho."""
def init_notifications(conn):
    conn.execute("""CREATE TABLE IF NOT EXISTS THONG_BAO_KHACH_HANG (
        ma_tb INTEGER PRIMARY KEY AUTOINCREMENT,
        ma_kh INTEGER NOT NULL REFERENCES KHACH_HANG(ma_kh),
        loai TEXT NOT NULL, tieu_de TEXT NOT NULL, noi_dung TEXT NOT NULL,
        ma_nhom INTEGER, ma_don_hang INTEGER,
        da_doc INTEGER NOT NULL DEFAULT 0 CHECK(da_doc IN (0,1)),
        tao_luc TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    )""")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_tb_khach ON THONG_BAO_KHACH_HANG(ma_kh, da_doc, tao_luc)")


def notify(conn, k, kind, title, message, group=None, order=None):
    conn.execute("""INSERT INTO THONG_BAO_KHACH_HANG
        (ma_kh,loai,tieu_de,noi_dung,ma_nhom,ma_don_hang)
        VALUES(?,?,?,?,?,?)""", (k,kind,title,message,group,order))


def notify_group_members(conn, group, title, message):
    for row in conn.execute("SELECT ma_kh FROM THANH_VIEN_NHOM_MUA WHERE ma_nhom=?", (group,)).fetchall():
        notify(conn,row[0],"mua_chung",title,message,group=group)


def list_notifications(conn, k):
    return [dict(row) for row in conn.execute("""SELECT ma_tb,loai,tieu_de,noi_dung,
        ma_nhom,ma_don_hang,da_doc,tao_luc FROM THONG_BAO_KHACH_HANG
        WHERE ma_kh=? ORDER BY ma_tb DESC LIMIT 50""", (k,))]


def mark_read(conn, k, notification):
    cur=conn.execute("UPDATE THONG_BAO_KHACH_HANG SET da_doc=1 WHERE ma_tb=? AND ma_kh=?", (notification,k))
    if not cur.rowcount:
        raise ValueError("Không tìm thấy thông báo của bạn.")
    return {"ok":True}
