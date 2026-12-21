"""Nghiệp vụ đánh giá đã mua và góp ý riêng tư."""
from services.product_image_service import list_product_images
from services.catalog_service import list_catalog_page, product_promotions


def eligible_order(conn, ma_kh, ma_sp):
    return conn.execute("""
        SELECT d.ma_don_hang FROM DON_HANG d JOIN CT_DON_HANG ct USING(ma_don_hang)
        WHERE d.ma_kh=? AND ct.ma_sp=?
        AND d.trang_thai IN ('da_thanh_toan','da_giao','da_nhan')
        AND EXISTS (SELECT 1 FROM THANH_TOAN t WHERE t.ma_don_hang=d.ma_don_hang
                    AND t.trang_thai='thanh_cong')
        ORDER BY d.ma_don_hang DESC LIMIT 1
    """, (ma_kh, ma_sp)).fetchone()


def save_review(conn, ma_kh, ma_sp, stars, comment):
    if not 1 <= stars <= 5 or len(comment.strip()) > 1000:
        raise ValueError('Đánh giá không hợp lệ.')
    if not conn.execute("SELECT 1 FROM SAN_PHAM WHERE ma_sp=? AND trang_thai='dang_ban'", (ma_sp,)).fetchone():
        raise ValueError('Sản phẩm không còn được bán.')
    order = eligible_order(conn, ma_kh, ma_sp)
    if not order:
        raise PermissionError('Chỉ khách đã mua và thanh toán thành công mới được đánh giá.')
    conn.execute("""
        INSERT INTO DANH_GIA_SP(ma_sp,ma_kh,ma_don_hang,so_sao,binh_luan)
        VALUES(?,?,?,?,?)
        ON CONFLICT(ma_sp,ma_kh) DO UPDATE SET
          ma_don_hang=excluded.ma_don_hang, so_sao=excluded.so_sao,
          binh_luan=excluded.binh_luan, trang_thai='cho_duyet', ngay_tao=CURRENT_TIMESTAMP
    """, (ma_sp, ma_kh, order[0], stars, comment.strip()))


def detail_context(conn, ma_sp, customer):
    row = conn.execute("""
        SELECT p.*,d.ten_danh_muc,COALESCE(t.so_luong_ton,0) AS so_luong_ton
        FROM SAN_PHAM p JOIN DANH_MUC d USING(ma_danh_muc)
        LEFT JOIN TON_KHO t USING(ma_sp)
        WHERE p.ma_sp=? AND p.trang_thai='dang_ban'
    """, (ma_sp,)).fetchone()
    if not row:
        return None
    p = dict(row)
    from services.batch_stock import available
    try:
        p["so_luong_ton"] = available(conn,ma_sp)
    except LookupError:
        p["so_luong_ton"] = 0
    images = sorted(list_product_images(conn, ma_sp), key=lambda i: (-i['la_anh_dai_dien'], i['thu_tu'], i['ma_hinh_anh']))
    reviews = conn.execute("""SELECT so_sao,binh_luan,ngay_tao FROM DANH_GIA_SP
        WHERE ma_sp=? AND trang_thai='hien_thi' ORDER BY ma_danh_gia DESC LIMIT 50""", (ma_sp,)).fetchall()
    stats = conn.execute("""SELECT COUNT(*) AS total, AVG(so_sao) AS average FROM DANH_GIA_SP
        WHERE ma_sp=? AND trang_thai='hien_thi'""", (ma_sp,)).fetchone()
    related = list_catalog_page(conn, ma_danh_muc=p['ma_danh_muc'], page_size=5)['items']
    own = None
    can_review = False
    if customer and customer.get('ma_kh'):
        can_review = bool(eligible_order(conn, customer['ma_kh'], ma_sp))
        own = conn.execute("SELECT * FROM DANH_GIA_SP WHERE ma_sp=? AND ma_kh=?", (ma_sp, customer['ma_kh'])).fetchone()
    return dict(product=p, images=images, reviews=reviews, stats=stats, own=own, can_review=can_review,
                promos=product_promotions(conn,[p])[ma_sp], related=[r for r in related if r['ma_sp'] != ma_sp][:4])
