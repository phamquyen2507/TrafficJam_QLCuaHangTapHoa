"""Run: python test/test_group_campaigns_integration.py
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
            client.cookies.clear()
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
            # Campaign with two products, same locked basket for each member.
            from datetime import datetime, timezone
            import re
            login(client,admin)
            page=client.get('/admin/mua-chung')
            assert page.status_code==200,page.text[:400]
            token=re.search(r'id="gc-admin" data-token="([^"]+)"',page.text).group(1)
            ah=dict(headers, **{'X-CSRF-Token':token})
            def adminpost(path,data,expected=201):
                r=client.post(path,json=data,headers=ah)
                assert r.status_code==expected,(r.status_code,r.text)
                return r.json()
            login(client,a)
            pp=[x for x in client.get('/khach/api/mua-chung/san-pham').json() if x['ton']>=5][:2]
            assert len(pp)==2
            ids=[p['ma_sp'] for p in pp]
            stocks={x:available(c,x) for x in ids}
            phys={x:physical_stock(c,x) for x in ids}
            now=datetime.now(timezone.utc)
            cfg=dict(ten='Kiểm thử combo',mo_ta='Hai sản phẩm',giam_pct=13,min_people=2,
              start_at=(now-timedelta(minutes=1)).isoformat(),end_at=(now+timedelta(hours=4)).isoformat(),ma_sp=ids)
            assert client.post('/admin/api/mua-chung',json=cfg,headers=ah).status_code==403
            login(client,admin)
            page=client.get('/admin/mua-chung')
            ah['X-CSRF-Token']=re.search(r'id="gc-admin" data-token="([^"]+)"',page.text).group(1)
            assert client.post('/admin/api/mua-chung',json=cfg).status_code==403
            adminpost('/admin/api/mua-chung',dict(cfg,giam_pct=51),422)
            cid=adminpost('/admin/api/mua-chung',cfg)['id']
            assert client.get('/admin/api/mua-chung').status_code==200
            login(client,a)
            ct=next(x for x in client.get('/khach/api/mua-chung/chuong-trinh').json() if x['id']==cid)
            total=sum(p['gia_nhom'] for p in ct['products'])
            payload=dict(campaign_id=cid,product_ids=ids,so_thanh_vien=2,so_gio=24,gia_xac_nhan=total,dong_y=True)
            post('/khach/api/mua-chung',dict(payload,gia_xac_nhan=total-1),400)
            post('/khach/api/mua-chung',dict(payload,product_ids=[ids[0],9999999]),400)
            g=post('/khach/api/mua-chung',payload,201)
            assert len(g['items'])==2 and g['gia_nhom']==total
            assert datetime.fromisoformat(g['han_tham_gia'])<=datetime.fromisoformat(cfg['end_at'])
            for x in ids: assert available(c,x)==stocks[x]-2 and physical_stock(c,x)==phys[x]
            join=dict(ma_moi=g['ma_moi'],gia_xac_nhan=total,dong_y=True)
            login(client,b)
            g=post('/khach/api/mua-chung/tham-gia',join)
            assert g['trang_thai']=='dat_dieu_kien'
            orders2=c.execute('SELECT ma_don_hang,ma_kh,tong_tien FROM DON_HANG WHERE ma_nhom_mua=?',(g['ma_nhom'],)).fetchall()
            assert len(orders2)==2 and all(r[2]==total for r in orders2)
            for r in orders2:
                lines=c.execute('SELECT ma_sp,so_luong,don_gia_ban,giam_gia FROM CT_DON_HANG WHERE ma_don_hang=?',(r[0],)).fetchall()
                assert sorted(x[0] for x in lines)==sorted(ids) and all(x[1]==1 for x in lines)
                assert sum(x[2]-x[3] for x in lines)==total
            for x in ids: assert available(c,x)==stocks[x]-2 and physical_stock(c,x)==phys[x]
            post(f'/khach/api/don-hang/{next(r[0] for r in orders2 if r[1]==j)}/huy',{'ly_do':'Đổi ý'})
            for x in ids: assert available(c,x)==stocks[x]-1
            login(client,admin)
            post(f'/admin/api/online-orders/{next(r[0] for r in orders2 if r[1]==k)}/action',{'hanh_dong':'xac_nhan'})
            for x in ids: assert available(c,x)==stocks[x]-1 and physical_stock(c,x)==phys[x]-1
            login(client,a)
            waiting=post('/khach/api/mua-chung',payload,201)
            for x in ids: assert available(c,x)==stocks[x]-3
            login(client,admin)
            page=client.get('/admin/mua-chung')
            ah['X-CSRF-Token']=re.search(r'id="gc-admin" data-token="([^"]+)"',page.text).group(1)
            assert adminpost(f'/admin/api/mua-chung/{cid}/dong',{},200)['cancelled']==1
            assert adminpost(f'/admin/api/mua-chung/{cid}/dong',{},200)['cancelled']==0
            for x in ids: assert available(c,x)==stocks[x]-1
            assert c.execute('SELECT trang_thai FROM NHOM_MUA_CHUNG WHERE ma_nhom=?',(g['ma_nhom'],)).fetchone()[0]=='dat_dieu_kien'
            login(client,a)
            post('/khach/api/mua-chung',payload,400)
            assert any(n['ma_nhom']==waiting['ma_nhom'] for n in client.get('/khach/api/thong-bao').json())
            assert not any(x['id']==cid for x in client.get('/khach/api/mua-chung/chuong-trinh').json())
            assert before==[tuple(r) for r in c.execute("SELECT * FROM SAN_PHAM ORDER BY ma_sp")]
            assert not mismatches(c) and not c.execute('PRAGMA foreign_key_check').fetchall()
            print('PASS campaign permissions, flexible discount, multiple products, stock, cancel, confirm, close and immutable products')


if __name__=="__main__":
    test_step4()
