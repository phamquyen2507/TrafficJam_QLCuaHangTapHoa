"""Chuẩn hóa dữ liệu mẫu local; chỉ điền metadata đã biết, không thay đổi giá/tồn."""
import argparse
import os
import sqlite3
import sys
from contextlib import closing
from datetime import datetime
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from database import DB_PATH,get_connection
from services.catalog_quality import catalog_rows,reference_map

ORIGINAL = {
    'Sữa tươi hộp 1 lít': ('1 lít/hộp','Sữa dạng hộp dung tích 1 lít. Kiểm tra loại sữa và thành phần trên nhãn.','Theo hướng dẫn trên bao bì; kiểm tra sản phẩm có yêu cầu giữ lạnh hay không.'),
    'Bánh quy gói 200g': ('200 g/gói','Bánh quy đóng gói 200 g dùng ăn nhẹ. Thành phần cần đối chiếu bao bì.','Nơi khô ráo, tránh ẩm; đóng kín sau khi mở.'),
    'Nước suối chai 500ml': ('500 ml/chai','Nước uống đóng chai 500 ml. Nguồn nước cần đối chiếu nhãn.','Bảo quản theo nhãn, tránh ánh nắng trực tiếp.'),
    'Táo đỏ': ('Bán theo kg','Táo đỏ bán theo khối lượng. Chưa xác định giống và nơi trồng.','Bảo quản theo hướng dẫn nhà cung cấp; kiểm tra tình trạng quả trước khi bán.'),
    'Nước rửa chén 750ml': ('750 ml/chai','Nước rửa chén dung tích 750 ml. Sử dụng theo hướng dẫn trên nhãn.','Đậy kín, tránh xa trẻ em và thực phẩm.'),
}
ORIGINAL_CATEGORIES = {
    'Sữa tươi hộp 1 lít': 'Sữa và sản phẩm từ sữa',
    'Bánh quy gói 200g': 'Bánh kẹo',
    'Táo đỏ': 'Trái cây',
    'Nước rửa chén 750ml': 'Vệ sinh nhà cửa',
}
VERIFIED = {
    'Trà đen Lipton nhãn vàng 50 g': ('Việt Nam','Trà đen 100%.','https://www.bachhoaxanh.com/tra-kho-tui-loc/tra-lipton-nhan-vang-25-bags'),
    'Sữa tươi tiệt trùng Vinamilk vị dừa 4 hộp x 180 ml': ('Việt Nam','Sữa tươi (95,6%), đường, chất ổn định 471/407/412, bột sữa dừa (0,1%) và hương liệu. Có sữa và dừa.','https://www.bachhoaxanh.com/sua-tuoi/loc-4-hop-sua-tuoi-tiet-trung-vi-dua-vinamilk-100-sua-tuoi-180ml'),
    'Sữa chua Vinamilk Happy Star có đường 4 hộp x 100 g': ('Việt Nam','Sữa 87%, đường 9%, dầu thực vật, gelatin, chất ổn định 1422/471, men sữa chua và vitamin A, D3.','https://www.bachhoaxanh.com/sua-chua-an/thung-48-hop-sua-chua-co-duong-happy-star-vinamilk-100g'),
}

def normalize(conn):
    total=0
    for item in catalog_rows(conn):
        name=item['ten_sp']; changes={}
        unit=(item['don_vi_tinh'] or '').strip().lower()
        if unit and unit!=item['don_vi_tinh']: changes['don_vi_tinh']=unit
        if name in ORIGINAL_CATEGORIES:
            category = conn.execute('SELECT ma_danh_muc FROM DANH_MUC WHERE ten_danh_muc=?', (ORIGINAL_CATEGORIES[name],)).fetchone()
            if category and category[0] != item['ma_danh_muc']:
                changes['ma_danh_muc'] = category[0]
        if name in ORIGINAL:
            for field,value in zip(('quy_cach_dong_goi','mo_ta_chi_tiet','huong_dan_bao_quan'),ORIGINAL[name]):
                if not item[field]: changes[field]=value
        if name in VERIFIED:
            origin,ingredients,_=VERIFIED[name]
            for field,value in [('xuat_xu',origin),('thanh_phan',ingredients)]:
                if not item[field]: changes[field]=value
        if changes:
            conn.execute('UPDATE SAN_PHAM SET '+','.join(k+'=?' for k in changes)+' WHERE ma_sp=?',(*changes.values(),item['ma_sp']))
            total+=1
    return total

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply',action='store_true')
    args=parser.parse_args()
    if not os.environ.get('TRAFFICJAM_DB_PATH') or DB_PATH.name!='hai_dev.db' or not DB_PATH.is_file():
        parser.error('Chỉ sử dụng DB phát triển hai_dev.db đã có.')
    with closing(get_connection()) as conn:
        if args.apply:
            backup=DB_PATH.with_name(f'hai_dev_before_normalize_{datetime.now():%Y%m%d_%H%M%S_%f}.db')
            with closing(sqlite3.connect(backup)) as dest: conn.backup(dest)
            print('Backup:', backup)
        conn.execute('BEGIN IMMEDIATE')
        try:
            print('Số sản phẩm cập nhật:',normalize(conn))
            if conn.execute('PRAGMA foreign_key_check').fetchall(): raise ValueError('Lỗi khóa ngoại.')
            if args.apply: conn.commit()
            else: conn.rollback()
        except Exception:
            conn.rollback()
            raise
