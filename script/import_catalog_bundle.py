"""Nhập danh mục tham khảo độc lập với ID, mặc định xem trước và rollback.

Không nhập mã vạch, số lượng tồn, tài khoản hay giao dịch. Giá của sản phẩm
đã tồn tại không đổi. Đối chiếu thủ công các trường hợp tên/nhãn/quy cách xung đột.
"""
import argparse
import json
import sqlite3
import sys
from collections import defaultdict
from contextlib import closing
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from database import migrate_product_schema
from services.catalog_identity import normalize_key, product_index
from services.catalog_image_sources import SOURCE_FILE, plan_sources, apply_sources

BUNDLE = ROOT / 'database/catalog_bundle.json'
FIELDS = ('don_vi_tinh', 'mo_ta_chi_tiet', 'quy_cach_dong_goi',
          'huong_dan_bao_quan', 'thuong_hieu', 'thanh_phan', 'xuat_xu')


def empty(value):
    return not normalize_key(value)


def import_bundle(conn, *, with_images=False, reclassify=False):
    data = json.loads(BUNDLE.read_text(encoding='utf-8'))
    if data.get('version') != 1:
        raise ValueError('Phiên bản danh mục không hỗ trợ.')
    stats = dict(categories_added=0, products_added=0, products_enriched=0,
                 products_reclassified=0, existing_kept=0, images_added=0,
                 images_skipped=0, category_differences=[])
    cat_index = defaultdict(list)
    for row in conn.execute('SELECT * FROM DANH_MUC'):
        cat_index[normalize_key(row['ten_danh_muc'])].append(row['ma_danh_muc'])
    categories = {}
    for cat in data['categories']:
        name = cat['ten_danh_muc']
        key = normalize_key(name)
        matches = cat_index[key]
        if not key or key in categories or len(matches)>1:
            raise ValueError(f'Danh mục không duy nhất: {name}')
        if matches:
            categories[key] = matches[0]
        else:
            categories[key] = conn.execute(
                'INSERT INTO DANH_MUC(ten_danh_muc,mo_ta) VALUES(?,?)',
                (name,cat['mo_ta'])).lastrowid
            stats['categories_added'] += 1
    index = product_index(conn)
    seen = set()
    for product in data['products']:
        name = product['ten_sp']
        key = normalize_key(name)
        if not key or key in seen:
            raise ValueError(f'Tên sản phẩm trùng hoặc trống trong bộ dữ liệu: {name}')
        seen.add(key)
        target_category = categories[normalize_key(product['danh_muc'])]
        candidates = index.get(key, [])
        if len(candidates)>1:
            raise ValueError(f'Có nhiều sản phẩm cùng tên trong DB đích: {name}; cần đối chiếu thủ công.')
        if not candidates:
            columns=('ma_danh_muc','ten_sp','gia_ban',*FIELDS)
            target=conn.execute(
                f"INSERT INTO SAN_PHAM({','.join(columns)}) VALUES({','.join('?' for _ in columns)})",
                (target_category,name,product['gia_ban'],*(product[field] for field in FIELDS))).lastrowid
            conn.execute('INSERT INTO TON_KHO(ma_sp,so_luong_ton) VALUES(?,0)',(target,))
            stats['products_added']+=1
            continue
        existing=candidates[0]
        for field in ('thuong_hieu','quy_cach_dong_goi'):
            if not empty(existing[field]) and normalize_key(existing[field]) != normalize_key(product[field]):
                raise ValueError(f'Xung đột {field}: {name} (mã đích {existing["ma_sp"]}); không tự ghi đè.')
        updates={field:product[field] for field in FIELDS
                 if empty(existing[field]) and not empty(product[field])}
        if existing['ma_danh_muc'] != target_category:
            stats['category_differences'].append({'ma_sp':existing['ma_sp'],'ten_sp':name,'danh_muc_goi_y':product['danh_muc']})
            if reclassify:
                updates['ma_danh_muc']=target_category
                stats['products_reclassified']+=1
        if updates:
            conn.execute('UPDATE SAN_PHAM SET '+','.join(field+'=?' for field in updates)+' WHERE ma_sp=?',
                         (*updates.values(),existing['ma_sp']))
            stats['products_enriched']+=1
        else:
            stats['existing_kept']+=1
        # Do not manufacture or replace existing stock or other data.
    if with_images:
        changes, skipped=plan_sources(conn,SOURCE_FILE.read_bytes())
        apply_sources(conn,changes)
        stats['images_added']=len(changes)
        stats['images_skipped']=skipped
    if conn.execute('PRAGMA foreign_key_check').fetchall():
        raise ValueError('CSDL có lỗi khóa ngoại; hủy toàn bộ thay đổi.')
    return stats


def run(path, *, apply=False, with_images=False, reclassify=False):
    path = Path(path).expanduser().resolve()
    existed = path.is_file()
    if path.exists() and not existed:
        raise ValueError('Đường dẫn DB không phải tệp.')
    # A missing DB is previewed in memory; it is only created on explicit apply.
    if apply:
        path.parent.mkdir(parents=True,exist_ok=True)
    if existed and apply:
        backup=path.with_name(f'{path.stem}_before_catalog_bundle_{datetime.now():%Y%m%d_%H%M%S_%f}{path.suffix}')
        with closing(sqlite3.connect(path)) as source, closing(sqlite3.connect(backup)) as dest:
            source.backup(dest)
        print('Sao lưu:',backup)
    # Use a copy in memory for preview so even schema migration cannot touch target.
    with closing(sqlite3.connect(str(path) if apply else ':memory:',timeout=10)) as conn:
        if existed and not apply:
            with closing(sqlite3.connect(path.as_uri()+'?mode=ro', uri=True)) as source:
                source.backup(conn)
        conn.row_factory=sqlite3.Row
        conn.execute('PRAGMA foreign_keys=ON')
        conn.execute('PRAGMA busy_timeout=5000')
        if not existed:
            conn.executescript((ROOT/'database/schema.sql').read_text(encoding='utf-8'))
        conn.execute('BEGIN IMMEDIATE')
        try:
            migrate_product_schema(conn)
            stats=import_bundle(conn,with_images=with_images,reclassify=reclassify)
            if apply: conn.commit()
            else: conn.rollback()
        except Exception:
            conn.rollback()
            raise
    return stats

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db',required=True,help='Đường dẫn DB đích; không dùng DB mặc định.')
    parser.add_argument('--apply',action='store_true',help='Thực sự ghi; mặc định xem trước.')
    parser.add_argument('--with-images',action='store_true',help='Nhập liên kết ảnh tham khảo; chỉ chọn khi có quyền sử dụng.')
    parser.add_argument('--reclassify',action='store_true',help='Chuyển nhóm sản phẩm hiện có theo danh mục tham khảo; mặc định giữ nguyên.')
    args=parser.parse_args()
    try:
        stats=run(args.db,apply=args.apply,with_images=args.with_images,reclassify=args.reclassify)
        print('ĐÃ NHẬP' if args.apply else 'XEM TRƯỚC - KHÔNG GHI DB')
        print(json.dumps(stats,ensure_ascii=False,indent=2))
    except (ValueError,sqlite3.Error,OSError,KeyError) as exc:
        parser.exit(1,f'Lỗi: {exc}\n')
