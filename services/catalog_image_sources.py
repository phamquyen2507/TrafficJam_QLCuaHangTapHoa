"""Nhập liên kết ảnh tham khảo từ bộ CSV đã đối soát; không tải URL phía server."""
import csv
import io
from pathlib import Path
from urllib.parse import urlsplit
from services.product_image_service import MAX_IMAGES
from services.catalog_identity import product_index, product_identity, normalize_key

SOURCE_FILE = Path(__file__).resolve().parents[1] / "database" / "catalog_image_sources.csv"
MAX_CSV = 2 * 1024 * 1024
COLS = ('ma_sp','ten_sp','thuong_hieu','quy_cach_dong_goi','nguon','ten_nguon',
        'nguon_trang','anh_url','loai_doi_chieu','chon_nhap','ghi_chu')
IMPORTABLE = {'khop','minh_hoa'}

def check_https(url):
    try:
        p = urlsplit(url)
        if p.scheme != 'https' or not p.hostname or p.username or p.password or p.port not in (None,443):
            raise ValueError
        if any(ord(c)<33 for c in url) or '\\' in url or not p.path or len(url)>4000:
            raise ValueError
        return url
    except ValueError as exc:
        raise ValueError('Liên kết ảnh phải sử dụng HTTPS hợp lệ.') from exc

def read_rows(raw):
    if not raw or len(raw)>MAX_CSV:
        raise ValueError('CSV ảnh phải dưới 2 MB.')
    try:
        reader=csv.DictReader(io.StringIO(raw.decode('utf-8-sig'),newline=''),strict=True)
        if not reader.fieldnames or len(set(reader.fieldnames))!=len(reader.fieldnames) or not set(COLS).issubset(reader.fieldnames):
            raise ValueError('CSV ảnh không đúng mẫu. Tải lại tệp từ hệ thống.')
        rows=[]; seen=set()
        for i,row in enumerate(reader,2):
            if i>5001 or None in row or any(row.get(k) is None for k in COLS):
                raise ValueError(f'Dòng {i}: không hợp lệ.')
            try: code=int(row['ma_sp'])
            except ValueError: raise ValueError(f'Dòng {i}: mã sản phẩm không hợp lệ.')
            if code<=0 or code in seen or row['chon_nhap'] not in ('0','1'):
                raise ValueError(f'Dòng {i}: mã trùng hoặc sai lựa chọn nhập.')
            seen.add(code);row['ma_sp']=code;rows.append(row)
        return rows
    except (UnicodeDecodeError,csv.Error) as exc:
        raise ValueError('CSV phải là UTF-8 hợp lệ.') from exc

def plan_sources(conn,raw):
    master={r['ma_sp']:r for r in read_rows(SOURCE_FILE.read_bytes())}
    rows=read_rows(raw); changes=[]; skipped=0
    index=product_index(conn); targets=set()
    for row in rows:
        if row['chon_nhap']=='0':
            skipped+=1;continue
        code=row['ma_sp']; known=master.get(code)
        if not known or known['loai_doi_chieu'] not in IMPORTABLE or any(
            row[k]!=known[k] for k in ('ten_sp','thuong_hieu','quy_cach_dong_goi','nguon_trang','anh_url','loai_doi_chieu')):
            raise ValueError(f'SP{code}: chỉ nhập dòng đã đối soát trong bộ CSV của hệ thống.')
        matches=[item for item in index.get(normalize_key(row['ten_sp']), [])
                 if product_identity(item)==product_identity(row)]
        if len(matches)!=1:
            raise ValueError(f'SP{code}: không tìm thấy duy nhất sản phẩm khớp tên, nhãn và quy cách trong DB đích.')
        item=matches[0]; target=item['ma_sp']
        if target in targets:
            raise ValueError(f'SP{code}: trùng sản phẩm đích.')
        targets.add(target)
        img=check_https(row['anh_url']); page=check_https(row['nguon_trang'])
        existing=conn.execute('SELECT duong_dan,thu_tu,la_anh_dai_dien FROM HINH_ANH_SP WHERE ma_sp=?',(target,)).fetchall()
        if any(x['duong_dan']==img for x in existing) or len(existing)>=MAX_IMAGES:
            skipped+=1;continue
        changes.append(dict(ma_sp=target,ma_sp_nguon=code,ten_sp=item['ten_sp'],anh_url=img,nguon_trang=page,
            loai_doi_chieu=known['loai_doi_chieu'],nguon=known['nguon'],
            thu_tu=max((x['thu_tu'] for x in existing),default=-1)+1,
            la_anh_dai_dien=int(not any(x['la_anh_dai_dien'] for x in existing))))
    return changes,skipped

def apply_sources(conn,changes):
    for c in changes:
        alt=c['ten_sp']+(' — ảnh minh họa, bao bì và quy cách có thể khác' if c['loai_doi_chieu']=='minh_hoa' else ' — ảnh tham khảo')
        conn.execute("""INSERT INTO HINH_ANH_SP(ma_sp,duong_dan,mo_ta_alt,la_anh_dai_dien,thu_tu,nguon_trang,loai_anh)
            VALUES(?,?,?,?,?,?,?)""",(c['ma_sp'],c['anh_url'],alt,c['la_anh_dai_dien'],c['thu_tu'],c['nguon_trang'],c['loai_doi_chieu']))
