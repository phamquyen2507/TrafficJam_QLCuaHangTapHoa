"""Xuất JSON UTF-8 cho nhóm tích hợp AI; không chứa dữ liệu khách hàng.
Chạy: TRAFFICJAM_DB_PATH=... python script/export_catalog.py > catalog.json
"""
import json
import sys
from pathlib import Path
from contextlib import closing
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from database import get_connection
from services.product_service import _search_text
from services.catalog_quality import reference_map, REQUIRED_METADATA

from services.catalog_food_scope import FOOD_CATEGORIES, COOKING_CATEGORIES, missing_metadata

def export(conn):
    rows = conn.execute("""SELECT p.ma_sp,p.ten_sp,d.ten_danh_muc,p.don_vi_tinh,p.gia_ban,
           p.thuong_hieu,p.xuat_xu,p.mo_ta_chi_tiet,p.quy_cach_dong_goi,p.thanh_phan,
           p.huong_dan_bao_quan,COALESCE(t.so_luong_ton,0) AS so_luong_ton,
           h.duong_dan AS anh_dai_dien,h.nguon_trang AS nguon_anh,h.loai_anh
           FROM SAN_PHAM p JOIN DANH_MUC d USING(ma_danh_muc)
           LEFT JOIN TON_KHO t USING(ma_sp)
           LEFT JOIN HINH_ANH_SP h ON p.ma_sp=h.ma_sp AND h.la_anh_dai_dien=1
           WHERE p.trang_thai='dang_ban' ORDER BY p.ma_sp""")
    result = []
    refs = reference_map()
    for row in rows:
        item = dict(row)
        item['gia_ban'] = float(item['gia_ban'])
        item['tien_te'] = 'VND'
        item['con_hang'] = item['so_luong_ton'] > 0
        item['nguon_tham_khao'] = refs.get(item['ten_sp'],{}).get('metadata_source_url') or refs.get(item['ten_sp'],{}).get('source_url')
        category=item['ten_danh_muc']
        item['truong_con_thieu'] = missing_metadata(item,category,REQUIRED_METADATA)
        item['la_thuc_pham'] = category in FOOD_CATEGORIES
        item['nhom_nguyen_lieu_tiem_nang'] = category in COOKING_CATEGORIES
        item['co_the_goi_y_theo_ton_kho'] = item['nhom_nguyen_lieu_tiem_nang'] and item['con_hang']
        item['can_xac_minh_thanh_phan'] = 'thanh_phan' in item['truong_con_thieu']
        item['luu_y_ai'] = 'Giá theo đơn vị bán; không suy diễn thành phần, dị ứng hay khả năng chế biến từ ảnh hoặc nhóm hàng. Kiểm tra tồn kho và giá lại khi đặt hàng.'
        item['tu_khoa_tim_kiem'] = _search_text(' '.join(str(item[f] or '') for f in
            ('ten_sp','ten_danh_muc','thuong_hieu','quy_cach_dong_goi','thanh_phan')))
        result.append(item)
    return result

if __name__ == '__main__':
    with closing(get_connection()) as conn:
        print(json.dumps(export(conn), ensure_ascii=False, indent=2))
