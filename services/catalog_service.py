"""Tra cứu danh mục sản phẩm dành riêng cho website khách hàng."""
from services.product_service import _search_text
from services.batch_stock import available
from services.khach_hang_khuyen_mai import validate_promotion

SORTS = {
    "default": "p.ma_sp ASC",
    "price_asc": "p.gia_ban ASC, p.ma_sp ASC",
    "price_desc": "p.gia_ban DESC, p.ma_sp ASC",
    "name_asc": "product_search_text(p.ten_sp) ASC, p.ma_sp ASC",
    "name_desc": "product_search_text(p.ten_sp) DESC, p.ma_sp ASC",
}


def product_promotions(conn, products):
    """Chỉ trả chương trình hợp lệ; giá trong danh sách vẫn là giá niêm yết."""
    ids = [p["ma_sp"] for p in products]
    promos = {i: [] for i in ids}
    if not ids:
        return promos
    placeholders = ",".join("?" for _ in ids)
    rows = conn.execute(
        f"""SELECT sk.ma_sp, k.ma_km, k.ten_km, k.loai_giam, k.gia_tri_giam
            FROM SP_KHUYEN_MAI sk JOIN KHUYEN_MAI k ON k.ma_km = sk.ma_km
            WHERE sk.ma_sp IN ({placeholders}) ORDER BY k.ma_km""", ids
    )
    for row in rows:
        item = dict(row)
        if validate_promotion(conn, item["ma_km"], [{"ma_sp": item["ma_sp"], "so_luong": 2}])["hop_le"]:
            promos[item["ma_sp"]].append(item)
    return promos


def list_catalog_page(conn, *, keyword="", ma_danh_muc=None, gia_min=None,
                      gia_max=None, sort="default", page=1, page_size=20):
    if sort not in SORTS:
        raise ValueError("Cách sắp xếp không hợp lệ.")
    if page < 1 or not 1 <= page_size <= 40:
        raise ValueError("Thông số phân trang không hợp lệ.")
    if gia_min is not None and gia_min < 0 or gia_max is not None and gia_max < 0:
        raise ValueError("Giá không được âm.")
    if gia_min is not None and gia_max is not None and gia_min > gia_max:
        raise ValueError("Giá tối thiểu không được lớn hơn giá tối đa.")
    conn.create_function("product_search_text", 1, _search_text, deterministic=True)
    term = _search_text(keyword.strip())
    where = ["p.trang_thai = 'dang_ban'"]
    args = []
    if term:
        where.append("""(instr(CAST(p.ma_sp AS TEXT), ?) > 0
                     OR instr(product_search_text(p.ten_sp), ?) > 0
                     OR instr(product_search_text(COALESCE(p.ma_vach, '')), ?) > 0)""")
        args.extend([term, term, term])
    if ma_danh_muc is not None:
        where.append("p.ma_danh_muc = ?")
        args.append(ma_danh_muc)
    if gia_min is not None:
        where.append("p.gia_ban >= ?")
        args.append(gia_min)
    if gia_max is not None:
        where.append("p.gia_ban <= ?")
        args.append(gia_max)
    conditions = " AND ".join(where)
    total = conn.execute(f"SELECT COUNT(*) FROM SAN_PHAM p WHERE {conditions}", args).fetchone()[0]
    total_pages = max(1, (total + page_size - 1) // page_size)
    page = min(page, total_pages)
    order = SORTS[sort]
    order_args = []
    if sort == "default" and term:
        order = "(CAST(p.ma_sp AS TEXT) = ? OR product_search_text(COALESCE(p.ma_vach, '')) = ?) DESC, " + order
        order_args = [term, term]
    rows = conn.execute(
        f"""SELECT p.ma_sp, p.ten_sp, p.ma_danh_muc, p.don_vi_tinh, p.gia_ban,
                   p.thuong_hieu, p.quy_cach_dong_goi, d.ten_danh_muc,
                   COALESCE(t.so_luong_ton, 0) AS so_luong_ton,
                   h.duong_dan AS anh_dai_dien,
                   COALESCE(r.so_danh_gia,0) AS so_danh_gia, r.diem_trung_binh
            FROM SAN_PHAM p
            JOIN DANH_MUC d ON d.ma_danh_muc = p.ma_danh_muc
            LEFT JOIN TON_KHO t ON t.ma_sp = p.ma_sp
            LEFT JOIN HINH_ANH_SP h ON h.ma_sp = p.ma_sp AND h.la_anh_dai_dien = 1
            LEFT JOIN (SELECT ma_sp,COUNT(*) AS so_danh_gia,AVG(so_sao) AS diem_trung_binh
                       FROM DANH_GIA_SP WHERE trang_thai='hien_thi' GROUP BY ma_sp) r ON r.ma_sp=p.ma_sp
            WHERE {conditions}
            ORDER BY {order} LIMIT ? OFFSET ?""",
        [*args, *order_args, page_size, (page - 1) * page_size],
    ).fetchall()
    products = [dict(row) for row in rows]
    promos = product_promotions(conn, products)
    for product in products:
        try:
            product["so_luong_ton"] = available(conn, product["ma_sp"])
        except LookupError:
            product["so_luong_ton"] = 0
        product["khuyen_mai"] = promos[product["ma_sp"]]
    return {"items": products, "total": total, "page": page,
            "page_size": page_size, "total_pages": total_pages}
