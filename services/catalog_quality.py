"""Đối soát dữ liệu sản phẩm, nhập CSV có kiểm tra phiên bản; không thay đổi tồn kho."""
import csv
import hashlib
import io
import json
import re
from decimal import Decimal, InvalidOperation
from pathlib import Path
from services.catalog_food_scope import missing_metadata

FIELDS = {'ten_sp':150, 'don_vi_tinh':30, 'gia_ban':None, 'thuong_hieu':120,
          'xuat_xu':120, 'quy_cach_dong_goi':200, 'mo_ta_chi_tiet':3000,
          'thanh_phan':2000, 'huong_dan_bao_quan':1000}
REQUIRED_METADATA = ('thuong_hieu','xuat_xu','quy_cach_dong_goi','mo_ta_chi_tiet','huong_dan_bao_quan')
CSV_COLUMNS = ['ma_sp','phien_ban','danh_muc',*FIELDS,'nguon_tham_khao','so_anh']
MAX_CSV = 2*1024*1024
MAX_ROWS = 5000

def reference_map():
    path = Path(__file__).resolve().parents[1] / 'database' / 'catalog_bhx_reference.json'
    if not path.exists():
        return {}
    return {f"{r['name']} {r['pack']}":r for r in json.loads(path.read_text(encoding='utf-8'))}

def version(row):
    data = {k:row[k] for k in FIELDS}
    return hashlib.sha256(json.dumps(data,ensure_ascii=False,sort_keys=True,default=str).encode()).hexdigest()

def catalog_rows(conn):
    refs=reference_map()
    result=[]
    for row in conn.execute("""SELECT p.*, d.ten_danh_muc AS danh_muc,
        (SELECT COUNT(*) FROM HINH_ANH_SP h WHERE h.ma_sp=p.ma_sp) AS so_anh
        FROM SAN_PHAM p JOIN DANH_MUC d USING(ma_danh_muc) ORDER BY p.ma_sp"""):
        item=dict(row)
        item['phien_ban']=version(item)
        item['nguon_tham_khao']=refs.get(item['ten_sp'],{}).get('metadata_source_url') or refs.get(item['ten_sp'],{}).get('source_url','')
        missing=missing_metadata(item,item['danh_muc'],REQUIRED_METADATA)
        item['thieu']=[k for k in missing if k!='thanh_phan']
        item['thieu_thanh_phan']='thanh_phan' in missing
        result.append(item)
    return result

def safe_cell(value):
    text='' if value is None else str(value)
    return "'" + text if text.lstrip().startswith(('=','+','-','@','\t','\r')) else text

def export_csv(conn):
    output=io.StringIO(newline='')
    writer=csv.DictWriter(output,fieldnames=CSV_COLUMNS)
    writer.writeheader()
    for item in catalog_rows(conn):
        writer.writerow({k:safe_cell(item.get(k)) for k in CSV_COLUMNS})
    return output.getvalue().encode('utf-8-sig')

def clean_value(field,value):
    if value.startswith("'") and value[1:].lstrip().startswith(('=','+','-','@','\t','\r')):
        value=value[1:]
    value=value.strip()
    if not value: return None # blank preserves existing data
    if field=='gia_ban':
        try:
            number=Decimal(value)
            if not number.is_finite() or number!=number.to_integral_value() or not 0<=number<=9999999999:
                raise ValueError
            return int(number)
        except (InvalidOperation, ValueError):
            raise ValueError('Giá phải là số nguyên VND từ 0 đến 9.999.999.999.')
    if len(value)>FIELDS[field] or '\x00' in value:
        raise ValueError(f'{field} vượt quá giới hạn hoặc chứa ký tự không hợp lệ.')
    return value

def parse_changes(conn, raw):
    if not raw or len(raw)>MAX_CSV: raise ValueError('Tệp CSV phải dưới 2 MB.')
    try:
        reader=csv.DictReader(io.StringIO(raw.decode('utf-8-sig'),newline=''),strict=True)
        if not reader.fieldnames or len(set(reader.fieldnames))!=len(reader.fieldnames) or not {'ma_sp','phien_ban',*FIELDS}.issubset(reader.fieldnames):
            raise ValueError('CSV thiếu hoặc trùng cột. Hãy xuất lại mẫu từ hệ thống.')
        changes=[]; seen=set()
        for index, row in enumerate(reader,2):
            if index>MAX_ROWS+1: raise ValueError('CSV vượt tối đa 5.000 dòng.')
            if None in row or any(row.get(k) is None for k in ('ma_sp','phien_ban',*FIELDS)):
                raise ValueError(f'Dòng {index}: sai số lượng cột.')
            try: ma_sp=int(row['ma_sp'])
            except ValueError: raise ValueError(f'Dòng {index}: mã sản phẩm không hợp lệ.')
            if ma_sp<=0 or ma_sp in seen: raise ValueError(f'Dòng {index}: mã sản phẩm không hợp lệ hoặc bị trùng.')
            seen.add(ma_sp)
            item=conn.execute('SELECT * FROM SAN_PHAM WHERE ma_sp=?',(ma_sp,)).fetchone()
            if item is None: raise ValueError(f'Dòng {index}: không tìm thấy sản phẩm {ma_sp}.')
            new={}
            for key in FIELDS:
                try: val=clean_value(key,row[key])
                except ValueError as exc: raise ValueError(f'Dòng {index}: {exc}') from exc
                if val is not None and val!=item[key]: new[key]=val
            if new:
                if row['phien_ban']!=version(item): raise ValueError(f'Dòng {index}: sản phẩm {ma_sp} đã thay đổi; hãy xuất CSV mới.')
                changes.append({'ma_sp':ma_sp,'ten_sp':item['ten_sp'],'fields':new})
        return changes
    except (UnicodeDecodeError,csv.Error) as exc:
        raise ValueError('Tệp CSV phải là UTF-8 hợp lệ.') from exc

def update_changes(conn,changes):
    for row in changes:
        fields=row['fields']
        conn.execute('UPDATE SAN_PHAM SET '+', '.join(k+'=?' for k in fields)+' WHERE ma_sp=?',
                    (*fields.values(),row['ma_sp']))
