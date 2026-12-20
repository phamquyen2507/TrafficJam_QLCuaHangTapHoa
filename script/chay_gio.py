"""Chạy web thử trên localhost với SQLite tạm, tách khỏi dữ liệu cửa hàng."""
import os
import sys
import secrets
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))

def prepare(password,folder):
    from database import get_connection,init_db
    from services.online_order_service import init_online_orders
    from services.dang_nhap import hash_password
    from services.chucnang import record_line
    from database import DB_PATH
    if DB_PATH.resolve() != Path(folder).resolve() / "demo.db" or DB_PATH.exists():
        raise RuntimeError("Cần database tạm mới")
    init_db()
    with closing(get_connection()) as db, db:
        init_online_orders(db)
        db.execute("INSERT OR IGNORE INTO VAI_TRO(ten_vai_tro) VALUES('Khách hàng')")
        role=db.execute("SELECT ma_vai_tro FROM VAI_TRO WHERE ten_vai_tro='Khách hàng'").fetchone()[0]
        uid=db.execute("INSERT INTO TAI_KHOAN(ma_vai_tro,ten_dang_nhap,mat_khau_hash,trang_thai) VALUES(?,'demo_tsa',?,'hoat_dong')",(role,hash_password(password))).lastrowid
        cid=db.execute("INSERT INTO KHACH_HANG(ma_tai_khoan,ho_ten) VALUES(?,'Khách minh họa')",(uid,)).lastrowid
        from script.import_catalog_bundle import import_bundle
        # Chỉ dùng trong DB tạm vừa khởi tạo, không sửa dữ liệu cửa hàng.
        if db.execute('SELECT COUNT(*) FROM SAN_PHAM').fetchone()[0]:
            raise RuntimeError('Chỉ chạy với kho mẫu mới tạo')
        import_bundle(db)
        db.execute('UPDATE TON_KHO SET so_luong_ton=50')
        ids=[row[0] for row in db.execute('SELECT ma_sp FROM SAN_PHAM ORDER BY ma_sp')]
        def order(day,index,qty,discount=0,rescue=0,cancel=False):
            pid=ids[index]
            price=db.execute('SELECT gia_ban FROM SAN_PHAM WHERE ma_sp=?',(pid,)).fetchone()[0]
            total=qty*price-discount
            oid=db.execute("INSERT INTO DON_HANG(ma_kh,ngay_dat,trang_thai,tong_tien) VALUES(?,?,?,?)",
                           (cid,day+' 06:00:00','da_huy' if cancel else 'da_thanh_toan',total)).lastrowid
            db.execute('INSERT INTO CT_DON_HANG(ma_don_hang,ma_sp,so_luong,don_gia_ban,giam_gia) VALUES(?,?,?,?,?)',(oid,pid,qty,price,discount))
            db.execute("INSERT INTO THANH_TOAN(ma_don_hang,phuong_thuc,so_tien,trang_thai) VALUES(?,'tien_mat',?,?)",(oid,total,'da_huy' if cancel else 'thanh_cong'))
            record_line(db,oid,pid,0,0,rescue)
            return oid,pid
        order('2026-11-09',4,2)
        order('2026-12-02',8,1)
        order('2026-12-05',0,2)
        order('2026-12-08',8,2,4000)
        order('2026-12-11',2,2,2000)
        order('2026-12-12',4,10,cancel=True)
        return order('2026-12-14',10,3,6000,3)

def main():
    os.chdir(ROOT)
    for key in ("TRAFFICJAM_ADMIN_PASSWORD","TRAFFICJAM_STAFF_PASSWORD"):
        os.environ.pop(key,None)
    with TemporaryDirectory(prefix='tsa_demo_') as folder:
        os.environ.update(TRAFFICJAM_DB_PATH=str(Path(folder)/'demo.db'),
                          TRAFFICJAM_PRODUCT_IMAGE_DIR=str(Path(folder)/'img'),
                          TRAFFICJAM_SESSION_SECRET=secrets.token_hex(32),TRAFFICJAM_HTTPS_ONLY='0')
        password=secrets.token_hex(6)
        oid,pid=prepare(password,folder)
        from database import get_connection
        from services.chucnang import record_line
        from main import app
        import threading,uvicorn
        def control():
            while True:
                try:
                    cmd=input().strip().lower()
                except EOFError:
                    return
                if cmd in ('tra','reset'):
                    with closing(get_connection()) as db,db:
                        record_line(db,oid,pid,1,8000,2) if cmd=='tra' else record_line(db,oid,pid,0,0,3)
                    print('Đã cập nhật dữ liệu minh họa. Bấm Xem tổng kết lần nữa.',flush=True)
        print('CHỈ DEMO | http://127.0.0.1:8014/khach/hom-nay-mua-gi | demo_tsa | Mật khẩu:',password,flush=True)
        print('Wrapped tháng 12/2026. Gõ tra rồi Enter để mô phỏng hoàn 8.000 đ hoặc reset để khôi phục.',flush=True)
        threading.Thread(target=control,daemon=True).start()
        uvicorn.run(app,host='127.0.0.1',port=8014,log_level='warning')

if __name__=='__main__':
    main()
