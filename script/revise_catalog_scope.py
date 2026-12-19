"""Điều chỉnh danh mục mẫu đã nhập ở bước trước, chỉ cho hai_dev.db.
Không xóa hàng có tồn kho, lịch sử, khuyến mãi, ảnh hoặc đánh giá.
"""
import argparse
import json
import os
import sqlite3
import sys
from contextlib import closing
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from database import DB_PATH, get_connection
from script.seed_catalog import GROUPS, seed, rows

LEGACY = json.loads((Path(__file__).resolve().parents[1] / 'database/catalog_legacy_exclusions.json').read_text(encoding='utf-8'))
RENAME = {'Thịt cá và trứng': 'Đậu, nấm và đồ khô', 'Thực phẩm đông lạnh': 'Trà và cà phê'}

def quoted(name):
    return '"' + name.replace('"', '""') + '"'

def product_references(conn, ma_sp):
    """Kiểm tra tất cả FK thực tế tới SAN_PHAM, kể cả các bảng bổ sung về sau."""
    for (table,) in conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"):
        if table == 'TON_KHO':
            continue
        for fk in conn.execute(f"PRAGMA foreign_key_list({quoted(table)})"):
            if fk[2].upper()=='SAN_PHAM' and (fk[4] or 'ma_sp').lower()=='ma_sp':
                if conn.execute(f"SELECT 1 FROM {quoted(table)} WHERE {quoted(fk[3])}=? LIMIT 1",(ma_sp,)).fetchone():
                    return table
    return None

def revise(conn):
    removed=0
    for old in LEGACY:
        matches=conn.execute("""SELECT p.*,COALESCE(t.so_luong_ton,0) AS ton
            FROM SAN_PHAM p JOIN DANH_MUC d USING(ma_danh_muc)
            LEFT JOIN TON_KHO t USING(ma_sp)
            WHERE d.ten_danh_muc=? AND p.ten_sp=?""",(old['category'],old['name'])).fetchall()
        for p in matches:
            # Chỉ xóa đúng mặt hàng mẫu nguyên trạng do script trước tạo.
            expected = (old['description'],old['price'],old['unit'],old['pack'],old['storage'])
            actual = (p['mo_ta_chi_tiet'],p['gia_ban'],p['don_vi_tinh'],p['quy_cach_dong_goi'],p['huong_dan_bao_quan'])
            if expected != actual or p['ma_vach'] or p['thuong_hieu'] or p['thanh_phan'] or p['xuat_xu'] or p['ton'] != 0 or p['trang_thai'] != 'dang_ban':
                raise ValueError(f"Không xóa {old['name']}: sản phẩm đã được cập nhật hoặc có tồn kho.")
            ref=product_references(conn,p['ma_sp'])
            if ref:
                raise ValueError(f"Không xóa {old['name']}: có liên kết tại {ref}.")
            conn.execute('DELETE FROM TON_KHO WHERE ma_sp=?',(p['ma_sp'],))
            conn.execute('DELETE FROM SAN_PHAM WHERE ma_sp=?',(p['ma_sp'],))
            removed+=1
    for before,after in RENAME.items():
        found=conn.execute('SELECT ma_danh_muc FROM DANH_MUC WHERE ten_danh_muc=?',(before,)).fetchone()
        if not found:
            continue
        if conn.execute('SELECT 1 FROM SAN_PHAM WHERE ma_danh_muc=? LIMIT 1',(found[0],)).fetchone():
            raise ValueError(f"Danh mục {before} còn sản phẩm; hãy xử lý các sản phẩm này trước.")
        if conn.execute('SELECT 1 FROM DANH_MUC WHERE ten_danh_muc=?',(after,)).fetchone():
            conn.execute('DELETE FROM DANH_MUC WHERE ma_danh_muc=?',(found[0],))
        else:
            conn.execute('UPDATE DANH_MUC SET ten_danh_muc=?,mo_ta=? WHERE ma_danh_muc=?',(after,GROUPS[after][0],found[0]))
    # Làm rõ phạm vi bảo quản của các mặt hàng mẫu còn lại, không đụng dữ liệu người dùng.
    unchanged_specs={
        'Sữa và sản phẩm từ sữa': ('Sữa và sản phẩm từ sữa; kiểm tra điều kiện bảo quản cụ thể.', 'Theo nhãn sản phẩm; hàng lạnh phải giữ đúng nhiệt độ.'),
        'Rau củ': ('Rau củ tươi dùng chế biến món ăn.', 'Bảo quản phù hợp từng loại; rửa trước khi chế biến.'),
        'Đồ hộp': ('Thực phẩm đóng hộp, đóng lọ; dùng theo nhãn.', 'Không dùng bao bì phồng, móp bất thường hoặc hết hạn.'),
    }
    for cat,desc,name,pack,price,unit,storage in rows():
        if cat not in unchanged_specs: continue
        prev_desc,prev_storage=unchanged_specs[cat]
        conn.execute("""UPDATE SAN_PHAM SET mo_ta_chi_tiet=?,huong_dan_bao_quan=?
            WHERE ten_sp=? AND ma_danh_muc IN (SELECT ma_danh_muc FROM DANH_MUC WHERE ten_danh_muc=?)
            AND mo_ta_chi_tiet=? AND huong_dan_bao_quan=?""",
            (f'{name}. {desc} Quy cách tham khảo: {pack}.',storage,f'{name} {pack}',cat,
            f'{name}. {prev_desc} Quy cách tham khảo: {pack}.',prev_storage))
    for cat,(desc, *_rest) in GROUPS.items():
        if cat in unchanged_specs:
            conn.execute('UPDATE DANH_MUC SET mo_ta=? WHERE ten_danh_muc=? AND mo_ta=?',(desc,cat,unchanged_specs[cat][0]))
    conn.execute("UPDATE DANH_MUC SET mo_ta=? WHERE ten_danh_muc='Sữa và sản phẩm từ sữa' AND mo_ta IN (?,?)",
        ('Sữa tiệt trùng, sữa hạt, sữa bột, sữa đặc và sữa chua; bảo quản theo nhãn từng sản phẩm.',
         GROUPS['Sữa và sản phẩm từ sữa'][0], unchanged_specs['Sữa và sản phẩm từ sữa'][0]))
    cats,products=seed(conn)
    if conn.execute('PRAGMA foreign_key_check').fetchall():
        raise ValueError('Phát hiện lỗi khóa ngoại, hủy toàn bộ thay đổi.')
    return removed,cats,products

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply',action='store_true')
    args=parser.parse_args()
    if not os.environ.get('TRAFFICJAM_DB_PATH') or DB_PATH.name!='hai_dev.db' or not DB_PATH.is_file():
        parser.error('Đặt TRAFFICJAM_DB_PATH tới DB phát triển hai_dev.db đã có.')
    with closing(get_connection()) as conn:
        if args.apply:
            backup=DB_PATH.with_name(f'hai_dev_before_scope_{datetime.now():%Y%m%d_%H%M%S_%f}.db')
            with closing(sqlite3.connect(backup)) as dest:
                conn.backup(dest)
            print('Backup:',backup)
        conn.execute('BEGIN IMMEDIATE')
        try:
            result=revise(conn)
            print('Bỏ sản phẩm mẫu cũ / danh mục tạo mới / sản phẩm thêm:',result)
            print('Danh mục / sản phẩm:',conn.execute('SELECT COUNT(*) FROM DANH_MUC').fetchone()[0],conn.execute('SELECT COUNT(*) FROM SAN_PHAM').fetchone()[0])
            if args.apply: conn.commit()
            else:
                conn.rollback()
                print('Chạy thử: chưa ghi thay đổi.')
        except Exception:
            conn.rollback()
            raise
