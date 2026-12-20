"""Chạy web thử trên localhost với SQLite tạm, tách khỏi dữ liệu cửa hàng."""
import os
import sys
import secrets
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))

def prepare(password):
    from database import get_connection,init_db
    from services.online_order_service import init_online_orders
    from services.dang_nhap import hash_password
    from services.chucnang import record_line
    init_db()
    with closing(get_connection()) as db, db:
        init_online_orders(db)
        db.execute("INSERT OR IGNORE INTO VAI_TRO(ten_vai_tro) VALUES('Khách hàng')")
        role=db.execute("SELECT ma_vai_tro FROM VAI_TRO WHERE ten_vai_tro='Khách hàng'").fetchone()[0]
        uid=db.execute("INSERT INTO TAI_KHOAN(ma_vai_tro,ten_dang_nhap,mat_khau_hash,trang_thai) VALUES(?,'demo_tsa',?,'hoat_dong')",(role,hash_password(password))).lastrowid
        cid=db.execute("INSERT INTO KHACH_HANG(ma_tai_khoan,ho_ten) VALUES(?,'Khách minh họa')",(uid,)).lastrowid
        stock={
            'Đồ uống':[('Nước khoáng 500 ml',7),('Nước suối 1,5 lít',14),('Nước cam 350 ml',12),('Nước táo 350 ml',15),('Sữa tươi 1 lít',32),('Sữa tiệt trùng 180 ml',9),('Sữa đặc 380 g',24),('Cà phê rang xay 250 g',50)],
            'Bánh kẹo':[('Bánh quy bơ 200 g',18),('Bánh quy sữa 100 g',13),('Bánh snack bắp 60 g',10),('Snack khoai 120 g',23),('Kẹo dẻo 100 g',15),('Sô cô la 50 g',16)],
            'Thực phẩm':[('Mì chay 75 g',5),('Mì ly chay 70 g',12),('Cháo ăn liền 50 g',8),('Yến mạch cán 500 g',52),('Gạo thơm 2 kg',55),('Nước tương 500 ml',18),('Dầu ăn 1 lít',42)]}
        ids=[]
        for category,products in stock.items():
            cat=db.execute('INSERT INTO DANH_MUC(ten_danh_muc) VALUES(?)',(category,)).lastrowid
            for name,price in products:
                pid=db.execute("INSERT INTO SAN_PHAM(ma_danh_muc,ten_sp,gia_ban,don_vi_tinh) VALUES(?,?,?,'đơn vị')",(cat,name,price*1000)).lastrowid
                ids.append(pid)
                db.execute('INSERT INTO TON_KHO(ma_sp,so_luong_ton) VALUES(?,50)',(pid,))
        # Danh mục đóng gói dùng riêng cho demo. Không tạo tồn trên DB thật.
        import json
        catalog_path=Path(__file__).with_name('danh_muc_demo.json')
        catalog=json.loads(catalog_path.read_text(encoding='utf-8'))
        for item in catalog['products']:
            category=item['danh_muc']
            name=item['ten_sp']
            if category in ('Rau củ','Trái cây') or db.execute('SELECT 1 FROM SAN_PHAM WHERE ten_sp=?',(name,)).fetchone():
                continue
            db.execute('INSERT OR IGNORE INTO DANH_MUC(ten_danh_muc) VALUES(?)',(category,))
            cat=db.execute('SELECT ma_danh_muc FROM DANH_MUC WHERE ten_danh_muc=?',(category,)).fetchone()[0]
            pid=db.execute('INSERT INTO SAN_PHAM(ma_danh_muc,ten_sp,gia_ban,don_vi_tinh) VALUES(?,?,?,?)',
                           (cat,name,item['gia_ban'],item['don_vi_tinh'])).lastrowid
            db.execute('INSERT INTO TON_KHO(ma_sp,so_luong_ton) VALUES(?,50)',(pid,))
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
        order('2026-10-09',4,2)
        order('2026-11-02',8,1)
        order('2026-11-05',0,2)
        order('2026-11-08',8,2,4000)
        order('2026-11-11',2,2,2000)
        order('2026-11-12',4,10,cancel=True)
        return order('2026-11-14',10,3,6000,3)

def main():
    os.chdir(ROOT)
    for key in ("TRAFFICJAM_ADMIN_PASSWORD","TRAFFICJAM_STAFF_PASSWORD"):
        os.environ.pop(key,None)
    with TemporaryDirectory(prefix='tsa_demo_') as folder:
        os.environ.update(TRAFFICJAM_DB_PATH=str(Path(folder)/'demo.db'),
                          TRAFFICJAM_PRODUCT_IMAGE_DIR=str(Path(folder)/'img'),
                          TRAFFICJAM_SESSION_SECRET=secrets.token_hex(32),TRAFFICJAM_HTTPS_ONLY='0')
        password=secrets.token_hex(6)
        oid,pid=prepare(password)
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
        print('CHỈ DEMO | http://127.0.0.1:8014/khach | demo_tsa | Mật khẩu:',password,flush=True)
        print('Wrapped tháng 11/2026. Gõ tra rồi Enter để mô phỏng hoàn 8.000 đ hoặc reset để khôi phục.',flush=True)
        threading.Thread(target=control,daemon=True).start()
        uvicorn.run(app,host='127.0.0.1',port=8014,log_level='warning')

if __name__=='__main__':
    main()
