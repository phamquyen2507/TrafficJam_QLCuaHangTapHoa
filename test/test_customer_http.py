import sys,os,tempfile,asyncio,json,base64
from pathlib import Path
from urllib.parse import urlencode
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
temp=tempfile.TemporaryDirectory()
os.environ.update(TRAFFICJAM_DB_PATH=str(Path(temp.name)/'test.db'),TRAFFICJAM_SESSION_SECRET='test-only-secret',TRAFFICJAM_PRODUCT_IMAGE_DIR=str(Path(temp.name)/'images'))
from database import initialize_database,get_connection
from main import app
from itsdangerous import TimestampSigner
from script.seed_catalog import seed
initialize_database()
with get_connection() as c:
    role=c.execute("INSERT INTO VAI_TRO(ten_vai_tro) VALUES('Khách hàng')").lastrowid
    acc=c.execute("INSERT INTO TAI_KHOAN(ma_vai_tro,ten_dang_nhap,mat_khau_hash) VALUES(?,?,?)",(role,'testcustomer','test')).lastrowid
    cust=c.execute("INSERT INTO KHACH_HANG(ma_tai_khoan,ho_ten,dong_y_chinh_sach) VALUES(?,'Test',1)",(acc,)).lastrowid
    seed(c)
    c.execute("INSERT INTO HINH_ANH_SP(ma_sp,duong_dan,la_anh_dai_dien) VALUES(1,'/media/products/test.webp',1),(1,'/media/products/test2.webp',0)")
async def req(path,account=None,form=None,payload=None):
    url,_,query=path.partition('?')
    session={'khach_csrf':'test-token'}
    if account: session['ma_tai_khoan']=account
    cookie=TimestampSigner('test-only-secret').sign(base64.b64encode(json.dumps(session).encode()))
    headers=[(b'cookie',b'session='+cookie)]
    body=b'' if form is None else urlencode(form).encode()
    if payload is not None:
        body=json.dumps(payload).encode()
        headers.extend([(b'content-type',b'application/json'),(b'x-requested-with',b'XMLHttpRequest'),(b'content-length',str(len(body)).encode())])
    if form is not None: headers.extend([(b'content-type',b'application/x-www-form-urlencoded'),(b'content-length',str(len(body)).encode())])
    scope={'type':'http','asgi':{'version':'3.0'},'http_version':'1.1','method':'GET' if form is None and payload is None else 'POST','scheme':'http','path':url,'raw_path':url.encode(),'query_string':query.encode(),'root_path':'','headers':headers,'client':('127.0.0.1',12345),'server':('test',80)}
    events=[]; sent=False
    async def receive():
        nonlocal sent
        if not sent: sent=True; return {'type':'http.request','body':body,'more_body':False}
        await asyncio.sleep(10)
        return {'type':'http.disconnect'}
    async def send(m): events.append(m)
    await app(scope,receive,send)
    status=next(e['status'] for e in events if e['type']=='http.response.start')
    content=b''.join(e.get('body',b'') for e in events if e['type']=='http.response.body').decode()
    print(status,path)
    return status,content
async def main():
    async with app.router.lifespan_context(app):
        assert (await req('/khach/san-pham'))[0]==200
        status,body=await req('/khach/san-pham/1',acc)
        assert status==200 and 'data-image="/media/products/test2.webp"' in body and 'Gửi đánh giá' not in body
        with get_connection() as c:
            stock=c.execute('SELECT so_luong_ton FROM TON_KHO WHERE ma_sp=1').fetchone()[0]
        order_data={'items':[{'ma_sp':1,'so_luong':1}],'ten_nguoi_nhan':'Khach Test','so_dien_thoai':'0900000000','dia_chi':'Dia chi gia lap','phuong_thuc':'cod','hinh_thuc_nhan':'giao_tan_noi'}
        status,body=await req('/khach/api/dat-hang',acc,payload=order_data)
        assert status==201
        order=json.loads(body)['ma_don_hang']
        action=f'/admin/api/online-orders/{order}/action'
        review={'csrf_token':'test-token','so_sao':5,'binh_luan':'Test review'}
        assert (await req('/khach/san-pham/1/danh-gia',acc,review))[0] in (303,403)
        with get_connection() as c:
            assert c.execute('SELECT COUNT(*) FROM DANH_GIA_SP').fetchone()[0]==0
        assert (await req(action,acc,payload={'hanh_dong':'xac_nhan'}))[0]==403
        assert (await req(action,1,payload={'hanh_dong':'da_giao'}))[0]==400
        for step in ('xac_nhan','dang_giao','da_giao'):
            assert (await req(action,1,payload={'hanh_dong':step}))[0]==200
        with get_connection() as c:
            assert c.execute('SELECT trang_thai FROM THANH_TOAN WHERE ma_don_hang=?',(order,)).fetchone()[0]=='thanh_cong'
            assert c.execute('SELECT so_luong_ton FROM TON_KHO WHERE ma_sp=1').fetchone()[0]==stock-1
        status,body=await req('/khach/san-pham/1',acc)
        assert status==200 and 'Gửi đánh giá' in body
        assert (await req('/khach/san-pham/99999'))[0]==404
        assert (await req('/khach/san-pham/1/danh-gia',acc,{'csrf_token':'bad','so_sao':5,'binh_luan':'ok'}))[0]==403
        assert (await req('/khach/san-pham/1/danh-gia',acc,{'csrf_token':'test-token','so_sao':5,'binh_luan':'Test review'}))[0]==303
        assert (await req('/admin/feedback',2))[0]==403
        status,body=await req('/admin/feedback',1);assert status==200 and 'Test review' in body
        assert (await req('/admin/feedback/review/1',1,{'csrf_token':'test-token','trang_thai':'hien_thi'}))[0]==303
        status,body=await req('/khach/san-pham/1');assert status==200 and 'Test review' in body and 'Khách đã mua' in body
        assert (await req('/khach/gop-y',acc,{'csrf_token':'test-token','chu_de':'Test topic','noi_dung':'Test private'}))[0]==303
        status,body=await req('/admin/feedback?tab=feedback',1);assert status==200 and 'Test private' in body
        assert (await req('/admin/feedback/message/1',1,{'csrf_token':'test-token','trang_thai':'da_xu_ly','phan_hoi':'Test reply'}))[0]==303
        status,body=await req('/khach/gop-y',acc);assert status==200 and 'Test reply' in body
        status,body=await req('/khach/gop-y');assert status==200 and 'Test private' not in body
        status,body=await req('/khach/api/danh-sach?page=11');assert status==200 and json.loads(body)['total']==291
        print('HTTP integration passed')
asyncio.run(main())
