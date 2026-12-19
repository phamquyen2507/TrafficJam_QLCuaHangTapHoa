"""Integration tests against a disposable DB; never uses the working database."""
import asyncio, base64, csv, io, json, os, sys, tempfile
from pathlib import Path
from itsdangerous import TimestampSigner
from PIL import Image
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

async def run():
    with tempfile.TemporaryDirectory() as tmp:
        os.environ.update(TRAFFICJAM_DB_PATH=str(Path(tmp)/'test.db'),
                          TRAFFICJAM_SESSION_SECRET='test-only-secret',
                          TRAFFICJAM_PRODUCT_IMAGE_DIR=str(Path(tmp)/'images'))
        from database import initialize_database, get_connection
        from script.seed_catalog import seed, rows
        from services.catalog_quality import export_csv, parse_changes
        from main import app
        initialize_database()
        with get_connection() as conn:
            seed(conn)
            count=conn.execute('SELECT COUNT(*) FROM SAN_PHAM').fetchone()[0]
            original=conn.execute('SELECT gia_ban FROM SAN_PHAM WHERE ma_sp=1').fetchone()[0]
            stock=conn.execute('SELECT so_luong_ton FROM TON_KHO WHERE ma_sp=1').fetchone()[0]
            raw=export_csv(conn)
            assert not parse_changes(conn,raw)
        def csv_edit(**changes):
            reader=csv.DictReader(io.StringIO(raw.decode('utf-8-sig')))
            record=next(reader);record.update(changes)
            out=io.StringIO();writer=csv.DictWriter(out,fieldnames=reader.fieldnames)
            writer.writeheader();writer.writerow(record)
            return out.getvalue().encode('utf-8-sig')
        async def req(path,account=None,files=None,ajax=True,fields=None):
            url,_,query=path.partition('?')
            session={'ma_tai_khoan':account} if account else {}
            token=TimestampSigner('test-only-secret').sign(base64.b64encode(json.dumps(session).encode()))
            headers=[(b'cookie',b'session='+token)]
            if ajax: headers.append((b'x-requested-with',b'XMLHttpRequest'))
            body=b''
            if files is not None:
                boundary='----tsatest'
                for key,val in (fields or {}).items():
                    body+=f'--{boundary}\r\nContent-Disposition: form-data; name="{key}"\r\n\r\n{val}\r\n'.encode()
                for key,name,content in files:
                    body+=f'--{boundary}\r\nContent-Disposition: form-data; name="{key}"; filename="{name}"\r\nContent-Type: application/octet-stream\r\n\r\n'.encode()+content+b'\r\n'
                body+=f'--{boundary}--\r\n'.encode()
                headers.extend([(b'content-type',f'multipart/form-data; boundary={boundary}'.encode()),(b'content-length',str(len(body)).encode())])
            scope={'type':'http','asgi':{'version':'3.0'},'http_version':'1.1','method':'POST' if files is not None else 'GET','scheme':'http','path':url,'raw_path':url.encode(),'query_string':query.encode(),'root_path':'','headers':headers,'client':('127.0.0.1',12345),'server':('test',80)}
            events=[]; sent=False
            async def receive():
                nonlocal sent
                if not sent:
                    sent=True;return {'type':'http.request','body':body,'more_body':False}
                await asyncio.sleep(10)
                return {'type':'http.disconnect'}
            async def send(message):events.append(message)
            await app(scope,receive,send)
            status=next(x['status'] for x in events if x['type']=='http.response.start')
            content=b''.join(x.get('body',b'') for x in events if x['type']=='http.response.body')
            print(status,path)
            return status,content
        endpoint='/admin/api/catalog-tools/import'
        async with app.router.lifespan_context(app):
            status,body=await req('/khach')
            assert status==200 and b'storefront-hero.png' in body and body.count(b'class="home-category"')==16
            assert (await req('/admin/catalog-tools',2))[0]==403
            assert (await req('/admin/catalog-tools'))[0]==303
            status,body=await req('/admin/catalog-tools',1)
            assert status==200 and body.count(b'data-images=')==count
            assert (await req('/admin/catalog-tools/data.csv',1))[1]==raw
            from services.catalog_image_sources import SOURCE_FILE, read_rows
            source_download='/admin/catalog-tools/image-sources.csv'
            source_endpoint='/admin/api/catalog-tools/image-sources'
            source_raw=SOURCE_FILE.read_bytes()
            assert (await req(source_download,1))==(200,source_raw)
            assert (await req(source_download,2))[0]==403
            assert (await req(source_download))[0]==303
            source_rows=read_rows(source_raw)
            for row in source_rows: row['chon_nhap']='0'
            source_text=io.StringIO(); source_writer=csv.DictWriter(source_text,fieldnames=source_rows[0].keys())
            source_writer.writeheader(); source_writer.writerows(source_rows)
            source_files=[('file','catalog_image_sources.csv',source_text.getvalue().encode('utf-8-sig'))]
            assert (await req(source_endpoint,2,source_files))[0]==403
            assert (await req(source_endpoint,1,source_files,ajax=False))[0]==403
            status,body=await req(source_endpoint,1,source_files)
            assert status==200 and json.loads(body)['total']==0 and json.loads(body)['skipped']==291
            assert (await req(source_endpoint,1,source_files,fields={'apply':'true'}))[0]==422
            files=[('file','catalog.csv',csv_edit(gia_ban=str(original+1000),thuong_hieu='Test only'))]
            assert (await req(endpoint,1,files,ajax=False))[0]==403
            assert (await req(endpoint,2,files))[0]==403
            status,body=await req(endpoint,1,files)
            assert status==200 and json.loads(body)['total']==1
            with get_connection() as conn:
                assert conn.execute('SELECT gia_ban FROM SAN_PHAM WHERE ma_sp=1').fetchone()[0]==original
            assert (await req(endpoint,1,files,fields={'apply':'true'}))[0]==200
            stale=[('file','catalog.csv',csv_edit(gia_ban=str(original+2000)))]
            assert (await req(endpoint,1,stale,fields={'apply':'true'}))[0]==422
            invalid=[('file','catalog.csv',csv_edit(gia_ban='-10'))]
            assert (await req(endpoint,1,invalid,fields={'apply':'true'}))[0]==422
            with get_connection() as conn:
                assert conn.execute('SELECT gia_ban FROM SAN_PHAM WHERE ma_sp=1').fetchone()[0]==original+1000
                assert conn.execute('SELECT so_luong_ton FROM TON_KHO WHERE ma_sp=1').fetchone()[0]==stock
            buff=io.BytesIO();Image.new('RGB',(64,64),'red').save(buff,'PNG')
            image=('files','SP001.png',buff.getvalue())
            status,body=await req('/admin/api/products/1/images',1,[image,image])
            assert status==201 and len(json.loads(body))==2 and sum(x['la_anh_dai_dien'] for x in json.loads(body))==1
            assert (await req('/admin/api/products/1/images',1,[image]*4))[0]==422
            assert (await req('/admin/api/products/1/images',1,[('files','bad.png',b'not an image')]))[0]==422
            assert (await req('/admin/api/products/1/images',2,[image]))[0]==403
            with get_connection() as conn:
                assert not conn.execute('PRAGMA foreign_key_check').fetchall()
            print('PASS: catalog CSV, permission, image upload, storefront and integrity')
if __name__=='__main__':
    asyncio.run(run())
