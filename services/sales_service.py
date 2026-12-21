from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from services.khach_hang_khuyen_mai import get_customer_by_id, validate_promotion
from services.khach_hang_tich_diem import credit_order, today
from services.product_service import get_product_by_id, search_products
from services.ton_kho import decrease_stock
from services.batch_stock import available


def _money(value):
    return int(Decimal(str(value or 0)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def get_pos_products(conn, keyword=""):

    products = search_products(conn, keyword)
    result = []
    for p in products:
        if p.get("trang_thai") != "dang_ban":
            continue
        try:
            stock = available(conn, p["ma_sp"])
        except LookupError:
            stock = 0
        p["so_luong_ton"] = stock
        result.append(p)
    return result


def get_customer_by_phone_or_name(conn, keyword=""):
    keyword = (keyword or "").strip()
    return [
        dict(row)
        for row in conn.execute(
            """SELECT ma_kh, ho_ten, so_dien_thoai, dia_chi
           FROM KHACH_HANG
           WHERE ? = '' OR ho_ten LIKE ? OR COALESCE(so_dien_thoai,'') LIKE ?
           ORDER BY ho_ten LIMIT 50""",
            (keyword, f"%{keyword}%", f"%{keyword}%"),
        ).fetchall()
    ]


def calculate_cart(conn, cart, ma_km=None, ma_kh=None, voucher=None):
    if not isinstance(cart, list) or not cart:
        raise ValueError("Giỏ hàng đang trống.")
    normalized = []
    seen = set()
    subtotal = 0
    for row in cart:
        ma_sp = row.get("ma_sp")
        sl = row.get("so_luong")
        if type(ma_sp) is not int or ma_sp <= 0 or type(sl) is not int or sl <= 0:
            raise ValueError("Mã sản phẩm và số lượng phải là số nguyên dương.")
        if ma_sp in seen:
            raise ValueError("Giỏ hàng có sản phẩm bị lặp. Hãy gộp số lượng.")
        seen.add(ma_sp)
        sp = get_product_by_id(conn, ma_sp)
        if sp is None or sp["trang_thai"] != "dang_ban":
            raise ValueError(f"Sản phẩm {ma_sp} không tồn tại hoặc đã ngừng bán.")
        stock = available(conn, ma_sp)
        if sl > stock:
            raise ValueError(f"Sản phẩm {sp['ten_sp']} chỉ còn {stock}.")
        price = _money(sp["gia_ban"])
        line_total = price * sl
        subtotal += line_total
        normalized.append(
            {
                "ma_sp": ma_sp,
                "ten_sp": sp["ten_sp"],
                "don_vi_tinh": sp.get("don_vi_tinh"),
                "so_luong": sl,
                "don_gia": price,
                "thanh_tien": line_total,
                "so_luong_ton": stock,
                "giam_gia": 0,
            }
        )

    promo = validate_promotion(conn, ma_km, cart) if ma_km else None
    gifts = (promo or {}).get("tang", {})
    free = []
    for line in normalized:
        count = gifts.get(line["ma_sp"], 0)
        line["xuat"] = line["so_luong"] + count
        if line["xuat"] > line["so_luong_ton"]:
            raise ValueError("Không đủ tồn kho cho cả hàng bán và hàng tặng.")
        if count:
            free.append(dict(line, tang=1, so_luong=count, don_gia=0, thanh_tien=0, xuat=0))
    discount = 0
    warning = ""
    if voucher:
        v = conn.execute(
            """SELECT * FROM VI_VOUCHER WHERE ma=? AND ma_kh=?
            AND trang_thai='chua_dung' AND han>=?""",
            (voucher, ma_kh, str(today())),
        ).fetchone()
        if not v or subtotal < v["don_toi_thieu_vnd"]:
            raise ValueError("Voucher không hợp lệ hoặc chưa đạt đơn tối thiểu.")
        if free and not v["ap_dung_cung_khuyen_mai_dot"]:
            raise ValueError("Voucher không dùng chung với hàng tặng.")
        n = v["gia_tri_giam"]
        best = max(normalized, key=lambda x: x["don_gia"])
        if v["loai_giam"] == "giam_100_1_mon":
            discount = best["don_gia"]
        elif v["loai_giam"] == "phan_tram":
            discount = (subtotal * n + 50) // 100
        else:
            discount = n
            if n > subtotal:
                warning = "Đơn thấp hơn mệnh giá. Phần dư không được hoàn lại."
        discount = min(discount, v["giam_toi_da_vnd"] or subtotal, subtotal)
        if v["loai_giam"] == "giam_100_1_mon":
            best["giam_gia"] = discount
        else:
            # Cumulative rounding keeps the sum exact even for very small lines.
            running = allocated = 0
            for line in normalized:
                running += line["thanh_tien"]
                target = running * discount // max(1, subtotal)
                line["giam_gia"] = target - allocated
                allocated = target
    return dict(
        items=normalized + free,
        tong_tien_hang=subtotal,
        tien_giam=discount,
        tong_thanh_toan=subtotal - discount,
        khuyen_mai=promo,
        canh_bao=warning,
    )


def save_lines(conn, order, summary, voucher, customer):
    if voucher:
        if not conn.execute(
            """UPDATE VI_VOUCHER SET trang_thai='da_dung'
            WHERE ma=? AND ma_kh=? AND trang_thai='chua_dung' AND han>=?""",
            (voucher, customer, str(today())),
        ).rowcount:
            raise ValueError("Voucher đã dùng hoặc hết hạn.")
        conn.execute(
            "UPDATE DON_HANG SET ma_voucher_khach_hang=?,so_tien_giam_voucher=? WHERE ma_don_hang=?",
            (voucher, summary["tien_giam"], order),
        )
    conn.executemany(
        "INSERT INTO CT_DON_HANG(ma_don_hang,ma_sp,so_luong,don_gia_ban,giam_gia,tang) VALUES(?,?,?,?,?,?)",
        [
            (order, i["ma_sp"], i["so_luong"], i["don_gia"], i["giam_gia"], i.get("tang", 0))
            for i in summary["items"]
        ],
    )


def checkout(
    conn,
    *,
    cart,
    ma_nv,
    ma_kh=None,
    ma_km=None,
    tien_khach_dua=None,
    phuong_thuc="tien_mat",
    voucher=None,
):
    """Lập đơn và trừ tồn; caller phải mở transaction BEGIN IMMEDIATE."""
    if not ma_nv:
        raise ValueError("Tài khoản hiện tại chưa được gắn mã nhân viên.")
    if phuong_thuc not in {"tien_mat", "chuyen_khoan", "the"}:
        raise ValueError("Phương thức thanh toán không hợp lệ.")
    if ma_kh:
        if get_customer_by_id(conn, ma_kh) is None:
            raise ValueError("Không tìm thấy khách hàng.")
    summary = calculate_cart(conn, cart, ma_km, ma_kh, voucher)
    if ma_km and not (summary.get("khuyen_mai") or {}).get("hop_le"):
        raise ValueError((summary.get("khuyen_mai") or {}).get("thong_bao", "Khuyến mãi không hợp lệ."))
    payable = summary["tong_thanh_toan"]
    cash = _money(tien_khach_dua) if tien_khach_dua is not None else payable
    if phuong_thuc == "tien_mat" and cash < payable:
        raise ValueError("Tiền khách đưa chưa đủ thanh toán.")
    if phuong_thuc != "tien_mat":
        cash = payable
    cursor = conn.execute(
        """INSERT INTO DON_HANG(ma_kh, ma_nv, loai_don, trang_thai, tong_tien)
           VALUES (?, ?, 'tai_quay', 'cho_thanh_toan', ?)""",
        (ma_kh, ma_nv, payable),
    )
    ma_don = cursor.lastrowid
    save_lines(conn, ma_don, summary, voucher, ma_kh)
    conn.execute("UPDATE DON_HANG SET trang_thai = 'da_thanh_toan' WHERE ma_don_hang = ?", (ma_don,))
    conn.execute(
        """INSERT INTO THANH_TOAN(ma_don_hang, phuong_thuc, so_tien, trang_thai)
           VALUES (?, ?, ?, 'thanh_cong')""",
        (ma_don, phuong_thuc, payable),
    )
    for item in summary["items"]:
        if item["xuat"]:
            decrease_stock(conn, item["ma_sp"], item["xuat"], ma_don)
    credit_order(conn, ma_don)
    return {
        "ma_don_hang": ma_don,
        "tong_tien_hang": summary["tong_tien_hang"],
        "tien_giam": summary["tien_giam"],
        "tong_thanh_toan": payable,
        "tien_khach_dua": cash,
        "tien_thua": max(0, cash - payable),
        "phuong_thuc": phuong_thuc,
        "items": summary["items"],
    }


def list_invoices(conn, tu_ngay=None, den_ngay=None, keyword=""):
    sql = """SELECT dh.ma_voucher_khach_hang,dh.so_tien_giam_voucher,dh.ma_don_hang, dh.ngay_dat, dh.tong_tien, dh.trang_thai,
                    nv.ho_ten AS ten_nv, kh.ho_ten AS ten_kh,
                    tt.phuong_thuc, tt.trang_thai AS trang_thai_thanh_toan
             FROM DON_HANG dh
             LEFT JOIN NHAN_VIEN nv ON nv.ma_nv = dh.ma_nv
             LEFT JOIN KHACH_HANG kh ON kh.ma_kh = dh.ma_kh
             LEFT JOIN THANH_TOAN tt ON tt.ma_don_hang = dh.ma_don_hang
             WHERE 1=1"""
    params = []
    if tu_ngay:
        sql += " AND date(dh.ngay_dat) >= date(?)"
        params.append(tu_ngay)
    if den_ngay:
        sql += " AND date(dh.ngay_dat) <= date(?)"
        params.append(den_ngay)
    if keyword:
        sql += " AND CAST(dh.ma_don_hang AS TEXT) LIKE ?"
        params.append(f"%{keyword.strip()}%")
    sql += " ORDER BY dh.ngay_dat DESC, dh.ma_don_hang DESC LIMIT 500"
    return [dict(row) for row in conn.execute(sql, params).fetchall()]


def get_invoice_detail(conn, ma_don_hang):
    header = conn.execute(
        """SELECT dh.ma_voucher_khach_hang,dh.so_tien_giam_voucher,dh.ma_don_hang, dh.ngay_dat, dh.tong_tien, dh.trang_thai,
                  nv.ho_ten AS ten_nv, kh.ho_ten AS ten_kh, kh.so_dien_thoai,
                  tt.phuong_thuc, tt.so_tien AS tien_thanh_toan, tt.trang_thai AS trang_thai_thanh_toan
           FROM DON_HANG dh LEFT JOIN NHAN_VIEN nv ON nv.ma_nv = dh.ma_nv
           LEFT JOIN KHACH_HANG kh ON kh.ma_kh = dh.ma_kh
           LEFT JOIN THANH_TOAN tt ON tt.ma_don_hang = dh.ma_don_hang
           WHERE dh.ma_don_hang = ?""",
        (ma_don_hang,),
    ).fetchone()
    if not header:
        return None
    items = [
        dict(row)
        for row in conn.execute(
            """SELECT ct.tang,ct.ma_sp, sp.ten_sp, sp.don_vi_tinh, ct.so_luong,
                  ct.don_gia_ban, ct.giam_gia,
                  ct.so_luong * ct.don_gia_ban - ct.giam_gia AS thanh_tien
           FROM CT_DON_HANG ct JOIN SAN_PHAM sp ON sp.ma_sp = ct.ma_sp
           WHERE ct.ma_don_hang = ? ORDER BY sp.ten_sp""",
            (ma_don_hang,),
        ).fetchall()
    ]
    return {"invoice": dict(header), "items": items}


def get_sales_summary(conn, tu_ngay, den_ngay):
    if not tu_ngay or not den_ngay:
        raise ValueError("Cần truyền ngày bắt đầu và ngày kết thúc.")
    date.fromisoformat(tu_ngay)
    date.fromisoformat(den_ngay)
    if tu_ngay > den_ngay:
        raise ValueError("Ngày bắt đầu không được sau ngày kết thúc.")
    row = conn.execute(
        """SELECT COALESCE(SUM(dh.tong_tien), 0), COUNT(DISTINCT dh.ma_don_hang)
           FROM DON_HANG dh
           WHERE dh.trang_thai IN ('da_thanh_toan', 'da_giao', 'da_nhan') AND EXISTS(SELECT 1 FROM THANH_TOAN tt WHERE tt.ma_don_hang=dh.ma_don_hang AND tt.trang_thai='thanh_cong')
             AND date(CASE WHEN dh.loai_don='online' THEN COALESCE(dh.hoan_tat_luc, dh.da_giao_luc, dh.ngay_dat)
                  ELSE dh.ngay_dat END) BETWEEN date(?) AND date(?)""",
        (tu_ngay, den_ngay),
    ).fetchone()
    return {"tong_doanh_thu": int(row[0] or 0), "tong_hoa_don": int(row[1] or 0)}
