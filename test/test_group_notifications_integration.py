"""Run: python test/test_step4_integration.py
Optional TSA_TEST_SOURCE_DB points to a source DB; tests always write a temporary copy.
"""
import base64
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
from contextlib import closing
from datetime import timedelta

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
def test_step4():
    with tempfile.TemporaryDirectory() as tmp:
        target=Path(tmp)/'test.db'
        source=os.environ.get('TSA_TEST_SOURCE_DB')
        if source:
            shutil.copy2(source,target)
        os.environ.update(TRAFFICJAM_DB_PATH=str(target),TRAFFICJAM_SESSION_SECRET='test-only',
                          TRAFFICJAM_PRODUCT_IMAGE_DIR=str(Path(tmp)/'images'))
        from database import get_connection,initialize_database
        from main import app
        from fastapi.testclient import TestClient
        from itsdangerous import TimestampSigner
        from services.batch_stock import available,physical_stock,mismatches,today
        from services.sales_service import calculate_cart
        from services.group_buy import RATE
        from services.khach_hang_tich_diem import issue
        if not source: initialize_database()
        def account(c,client,tag,consent=1):
            role=c.execute("SELECT ma_vai_tro FROM VAI_TRO WHERE ten_vai_tro='Khách hàng'").fetchone()[0]
            acc=c.execute("INSERT INTO TAI_KHOAN(ma_vai_tro,ten_dang_nhap,mat_khau_hash,trang_thai) VALUES(?,?,?,'hoat_dong')",(role,'step4test'+str(tag),'test')).lastrowid
            kid=c.execute("INSERT INTO KHACH_HANG(ma_tai_khoan,ho_ten,so_dien_thoai,dong_y_chinh_sach,tham_gia_tich_diem) VALUES(?,?,?,?,?)",(acc,'Khách kiểm thử','09876543'+str(tag).zfill(2),consent,consent)).lastrowid
            c.commit();return acc,kid
        def login(client,a):
            client.cookies.set('session',TimestampSigner('test-only').sign(base64.b64encode(json.dumps({'ma_tai_khoan':a,'khach_csrf':'test-token'}).encode())).decode())
        headers={'X-Requested-With':'XMLHttpRequest','X-CSRF-Token':'test-token'}
        with TestClient(app) as client, closing(get_connection()) as c:
            before=[tuple(r) for r in c.execute("SELECT * FROM SAN_PHAM ORDER BY ma_sp")]
            assert not mismatches(c)
            admin=c.execute("SELECT t.ma_tai_khoan FROM TAI_KHOAN t JOIN VAI_TRO v USING(ma_vai_tro) JOIN NHAN_VIEN n USING(ma_tai_khoan) WHERE v.ten_vai_tro='Quản trị viên' LIMIT 1").fetchone()[0]
            a,k=account(c,client,81); b,j=account(c,client,82); no,kn=account(c,client,83,0)
            def post(path,data=None,expected=200):
                r=client.post(path,json=data,headers=headers)
                assert r.status_code==expected,(path,r.status_code,r.text[:400]);return r.json()
            assert client.get('/khach/api/mua-chung').status_code==401
            assert client.get('/khach/api/thong-bao').status_code==401
            login(client,a)
            assert client.get('/khach/mua-chung').status_code==200
            rows=client.get('/khach/api/mua-chung/san-pham').json()
            p=next(x for x in rows if x['ton']>=5)
            pid,price=p['ma_sp'],p['gia_nhom']; stock=available(c,pid); physical=physical_stock(c,pid)
            data=dict(ma_sp=pid,so_thanh_vien=2,so_gio=1,gia_xac_nhan=price,dong_y=True)
            assert client.post('/khach/api/mua-chung',json=data).status_code==403
            post('/khach/api/mua-chung',dict(data,gia_xac_nhan=price-1),400)
            login(client,no)
            post('/khach/api/mua-chung',data,400)
            login(client,a)
            g=post('/khach/api/mua-chung',data,201); code=g['ma_moi']
            assert available(c,pid)==stock-2 and physical_stock(c,pid)==physical
            join=dict(ma_moi=code,gia_xac_nhan=price,dong_y=True)
            post('/khach/api/mua-chung/tham-gia',join,400)
            login(client,b)
            assert client.get('/khach/api/mua-chung?ma_moi='+code).json()
            g=post('/khach/api/mua-chung/tham-gia',join)
            assert g['trang_thai']=='dat_dieu_kien' and g['ma_don_hang']
            orders=c.execute("SELECT ma_don_hang,ma_kh,tong_tien FROM DON_HANG WHERE ma_nhom_mua=? ORDER BY ma_don_hang",(g['ma_nhom'],)).fetchall()
            assert len(orders)==2 and all(r[2]==price for r in orders)
            assert available(c,pid)==stock-2 and physical_stock(c,pid)==physical
            post('/khach/api/mua-chung/tham-gia',join,400)
            own=next(r[0] for r in orders if r[1]==j); other=next(r[0] for r in orders if r[1]==k)
            post(f'/khach/api/don-hang/{other}/huy',expected=400)
            notices=client.get('/khach/api/thong-bao').json()
            assert len(notices)==1 and notices[0]['ma_don_hang']==own
            my_notice=notices[0]['ma_tb']
            assert client.post(f'/khach/api/thong-bao/{my_notice}/da-doc').status_code==403
            post(f'/khach/api/thong-bao/{my_notice}/da-doc')
            assert client.get('/khach/api/thong-bao').json()[0]['da_doc']==1
            login(client,a)
            post(f'/khach/api/thong-bao/{my_notice}/da-doc',expected=400)
            assert all(n['ma_tb']!=my_notice for n in client.get('/khach/api/thong-bao').json())
            login(client,b)
            post(f'/khach/api/don-hang/{own}/huy',{'ly_do':'   '},400)
            post(f'/khach/api/don-hang/{own}/huy',{'ly_do':'Không còn nhu cầu'})
            assert c.execute('SELECT ly_do_huy FROM DON_HANG WHERE ma_don_hang=?',(own,)).fetchone()[0]=='Không còn nhu cầu'
            assert any(n['loai']=='huy_don' and n['ma_don_hang']==own for n in client.get('/khach/api/thong-bao').json())
            post(f'/khach/api/don-hang/{own}/huy',expected=400)
            assert sum(n['loai']=='huy_don' for n in client.get('/khach/api/thong-bao').json())==1
            assert available(c,pid)==stock-1
            assert c.execute("SELECT trang_thai FROM THANH_TOAN WHERE ma_don_hang=?",(own,)).fetchone()[0]=='da_huy'
            login(client,admin)
            path=f'/admin/api/online-orders/{other}/action'
            post(path,{'hanh_dong':'xac_nhan'})
            assert physical_stock(c,pid)==physical-1 and available(c,pid)==stock-1
            post(path,{'hanh_dong':'xac_nhan'},400)
            post(path,{'hanh_dong':'san_sang_nhan'});post(path,{'hanh_dong':'da_nhan'})
            assert c.execute("SELECT trang_thai FROM THANH_TOAN WHERE ma_don_hang=?",(other,)).fetchone()[0]=='thanh_cong'
            assert c.execute("SELECT count(*) FROM SO_DIEM WHERE ma_kh=? AND nguon=?",(k,'Hóa đơn #'+str(other))).fetchone()[0]==1
            login(client,a)
            g=post('/khach/api/mua-chung',data,201)
            c.execute("UPDATE NHOM_MUA_CHUNG SET han_tham_gia='2000-01-01T00:00:00+00:00' WHERE ma_nhom=?",(g['ma_nhom'],));c.commit()
            assert available(c,pid)==stock-1
            assert next(r for r in client.get('/khach/api/mua-chung').json() if r['ma_nhom']==g['ma_nhom'])['trang_thai']=='het_han'
            assert sum(n['ma_nhom']==g['ma_nhom'] for n in client.get('/khach/api/thong-bao').json())==1
            assert sum(n['ma_nhom']==g['ma_nhom'] for n in client.get('/khach/api/thong-bao').json())==1
            g=post('/khach/api/mua-chung',data,201); post('/khach/api/mua-chung/roi-nhom',{'ma_moi':g['ma_moi']})
            assert any(n['ma_nhom']==g['ma_nhom'] and 'hủy' in n['tieu_de'] for n in client.get('/khach/api/thong-bao').json())
            print('PASS notifications: ownership, CSRF, read, expiry once, cancel reason, no duplicates')
            assert available(c,pid)==stock-1
            print('PASS group creation, consent, server price, membership, expiration, conversion, cancel, stock and points')
            # Normal orders reserve until confirmation/cancellation and voucher cannot be reused.
            v=issue(c,k,dict(loai_giam='phan_tram',gia_tri_giam=10,giam_toi_da_vnd=10000,don_toi_thieu_vnd=0),today());c.commit()
            payload=dict(items=[dict(ma_sp=pid,so_luong=1)],ten_nguoi_nhan='Khách kiểm thử',
                         so_dien_thoai='0987654381',hinh_thuc_nhan='nhan_tai_cua_hang',phuong_thuc='cod',voucher=v)
            order=post('/khach/api/dat-hang',payload,201)['ma_don_hang']
            assert available(c,pid)==stock-2
            post('/khach/api/dat-hang',payload,400)
            post(f'/khach/api/don-hang/{order}/huy')
            assert available(c,pid)==stock-1 and c.execute("SELECT trang_thai FROM VI_VOUCHER WHERE ma=?",(v,)).fetchone()[0]=='chua_dung'
            login(client,no)
            post('/khach/api/thanh-vien/diem-danh',{},400)
            login(client,a)
            post('/khach/api/thanh-vien/diem-danh',{})
            post('/khach/api/thanh-vien/diem-danh',{},400)
            print('PASS pending stock, voucher single-use/restore, daily rewards')
            # Gift campaigns are canonical only Jan/June/December; fixture on current valid month when possible.
            d=today()
            if d.month in (1,6,12):
                campaign=c.execute("INSERT INTO KHUYEN_MAI(ten_km,loai_giam,gia_tri_giam,ngay_bat_dau,ngay_ket_thuc,thang_dot) VALUES('Test','1_tang_1',0,?,?,?)",(str(d),str(d),d.month)).lastrowid
                c.execute("INSERT INTO SP_KHUYEN_MAI VALUES(?,?)",(pid,campaign));c.commit()
                quote=calculate_cart(c,[dict(ma_sp=pid,so_luong=1)],campaign,k)
                assert quote['khuyen_mai']['hop_le'] and sum(x['so_luong'] for x in quote['items'])==2
                print('PASS gift promotion')
            for path in ['/khach','/khach/san-pham','/khach/hom-nay-mua-gi','/khach/wrapped','/khach/tai-khoan','/khach/mini-game','/khach/don-hang','/khach/gop-y']:
                r=client.get(path);assert r.status_code==200,(path,r.status_code)
            login(client,admin)
            for path in ['/admin/dashboard','/admin/kho-lo','/admin/imports','/admin/products']:
                r=client.get(path);assert r.status_code==200,(path,r.status_code)
            assert before==[tuple(r) for r in c.execute("SELECT * FROM SAN_PHAM ORDER BY ma_sp")]
            assert not mismatches(c) and not c.execute('PRAGMA foreign_key_check').fetchall()
            print('PASS main page smoke tests, full product snapshot, stock reconciliation and foreign keys')

if __name__=="__main__":
    test_step4()
