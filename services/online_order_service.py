from services.khach_hang_tich_diem import _phone
from services.sales_service import calculate_cart, credit_order, save_lines, today
from services.ton_kho import export_lots, return_lots
from services.batch_stock import check_order_expiry
from services.customer_notifications import notify

TRANG_THAI = {
    "cho_xac_nhan": "Chờ xác nhận",
    "da_xac_nhan": "Đã xác nhận",
    "dang_giao": "Đang giao",
    "da_giao": "Đã giao",
    "san_sang_nhan": "Sẵn sàng đến nhận",
    "da_nhan": "Đã nhận tại cửa hàng",
    "da_huy": "Đã hủy",
}


def init_online_orders(conn):
    conn.execute("INSERT OR IGNORE INTO VAI_TRO(ten_vai_tro) VALUES('Khách hàng')")
    cols = {row[1] for row in conn.execute("PRAGMA table_info(DON_HANG)")}
    for field, sqltype in {
        "ten_nguoi_nhan": "TEXT",
        "so_dien_thoai_giao": "TEXT",
        "xac_nhan_luc": "TEXT",
        "da_giao_luc": "TEXT",
        "hinh_thuc_nhan": "TEXT NOT NULL DEFAULT 'giao_tan_noi'",
        "hoan_tat_luc": "TEXT",
    }.items():
        if field not in cols:
            conn.execute(f"ALTER TABLE DON_HANG ADD COLUMN {field} {sqltype}")


def dat_hang_online(
    conn,
    *,
    ma_kh,
    items,
    ten_nguoi_nhan,
    so_dien_thoai,
    dia_chi,
    phuong_thuc,
    ma_km=None,
    hinh_thuc_nhan="giao_tan_noi",
    voucher=None,
):
    if not conn.execute(
        "SELECT 1 FROM KHACH_HANG WHERE ma_kh=? AND dong_y_chinh_sach=1", (ma_kh,)
    ).fetchone():
        raise ValueError("Vui lòng đồng ý chính sách bảo mật trước khi đặt hàng.")
    if hinh_thuc_nhan not in {"giao_tan_noi", "nhan_tai_cua_hang"}:
        raise ValueError("Hình thức nhận hàng không hợp lệ.")
    if phuong_thuc not in {"cod", "chuyen_khoan"}:
        raise ValueError("Chọn thanh toán khi nhận hoặc chuyển khoản.")
    ten_nguoi_nhan = (ten_nguoi_nhan or "").strip()
    dia_chi = (dia_chi or "").strip()
    phone = _phone(so_dien_thoai)
    if not 2 <= len(ten_nguoi_nhan) <= 100:
        raise ValueError("Họ tên người nhận phải dài từ 2 đến 100 ký tự.")
    if not phone:
        raise ValueError("Cần cung cấp số điện thoại giao hàng hợp lệ.")
    if hinh_thuc_nhan == "giao_tan_noi":
        if not 5 <= len(dia_chi) <= 255:
            raise ValueError("Địa chỉ giao hàng phải dài từ 5 đến 255 ký tự.")
    else:
        # Nhận tại cửa hàng: không lưu địa chỉ riêng tư không cần thiết.
        dia_chi = None
    if conn.execute("SELECT 1 FROM KHACH_HANG WHERE ma_kh=?", (ma_kh,)).fetchone() is None:
        raise ValueError("Không tìm thấy hồ sơ khách hàng.")
    summary = calculate_cart(conn, items, ma_km, ma_kh, voucher)
    if ma_km and not (summary.get("khuyen_mai") or {}).get("hop_le"):
        raise ValueError(
            (summary.get("khuyen_mai") or {}).get("thong_bao", "Mã khuyến mãi không hợp lệ.")
        )
    cur = conn.execute(
        """INSERT INTO DON_HANG
        (ma_kh, ma_nv, loai_don, trang_thai, tong_tien, dia_chi_giao,
         ten_nguoi_nhan, so_dien_thoai_giao, hinh_thuc_nhan)
        VALUES (?, NULL, 'online', 'cho_xac_nhan', ?, ?, ?, ?, ?)""",
        (ma_kh, summary["tong_thanh_toan"], dia_chi, ten_nguoi_nhan, phone, hinh_thuc_nhan),
    )
    ma_don = cur.lastrowid
    save_lines(conn, ma_don, summary, voucher, ma_kh)
    # Cho thanh toan. Ghi phuong thuc, KHONG coi nhu da nhan tien.
    conn.execute(
        """INSERT INTO THANH_TOAN(ma_don_hang, phuong_thuc, so_tien, trang_thai)
        VALUES (?, ?, ?, 'cho_xac_nhan')""",
        (ma_don, phuong_thuc, summary["tong_thanh_toan"]),
    )
    return {
        "ma_don_hang": ma_don,
        "trang_thai": "cho_xac_nhan",
        "tong_thanh_toan": summary["tong_thanh_toan"],
        "phuong_thuc": phuong_thuc,
        "hinh_thuc_nhan": hinh_thuc_nhan,
    }


def lay_danh_sach_don(conn, ma_kh=None):
    sql = """SELECT d.ma_don_hang, d.ma_kh, k.ho_ten AS ten_khach,
        d.ten_nguoi_nhan, d.so_dien_thoai_giao, d.dia_chi_giao, d.hinh_thuc_nhan,
        d.so_tien_giam_voucher,d.ma_nhom_mua,d.ly_do_huy,d.ngay_dat, d.trang_thai, d.tong_tien, t.phuong_thuc,
        t.trang_thai AS trang_thai_thanh_toan, d.xac_nhan_luc, d.da_giao_luc
        FROM DON_HANG d JOIN KHACH_HANG k ON k.ma_kh=d.ma_kh
        JOIN THANH_TOAN t ON t.ma_don_hang=d.ma_don_hang
        WHERE d.loai_don='online' """
    args = ()
    if ma_kh is not None:
        sql += " AND d.ma_kh=?"
        args = (ma_kh,)
    sql += " ORDER BY d.ma_don_hang DESC LIMIT 200"
    orders = [dict(r) for r in conn.execute(sql, args).fetchall()]
    for order in orders:
        order["items"] = [
            dict(r)
            for r in conn.execute(
                """
          SELECT ct.tang,ct.ma_sp, sp.ten_sp, ct.so_luong, ct.don_gia_ban, ct.giam_gia
          FROM CT_DON_HANG ct JOIN SAN_PHAM sp ON sp.ma_sp=ct.ma_sp
          WHERE ct.ma_don_hang=? ORDER BY ct.ma_sp""",
                (order["ma_don_hang"],),
            )
        ]
        order["nhan_trang_thai"] = TRANG_THAI.get(order["trang_thai"], order["trang_thai"])
    return orders


def _move_stock(conn, ma_don, amount, employee):
    # Không UPDATE TON_KHO riêng: batch_stock đã thực hiện cả hai bảng.
    if amount == 1:
        return_lots(conn, ma_don, employee)
        return
    if amount != -1:
        raise ValueError("Hướng biến động kho không hợp lệ.")
    items = conn.execute(
        "SELECT ma_sp,SUM(so_luong) FROM CT_DON_HANG WHERE ma_don_hang=? GROUP BY ma_sp", (ma_don,)
    ).fetchall()
    if not items:
        raise ValueError("Đơn hàng chưa có sản phẩm.")
    for pid, qty in items:
        export_lots(conn, ma_don, pid, qty, employee)


def xu_ly_don_online(conn, *, ma_don, ma_nv, hanh_dong):
    """Caller phai BEGIN IMMEDIATE; khong tao hoa don moi."""
    order = conn.execute(
        """SELECT d.trang_thai, t.trang_thai, t.phuong_thuc, d.hinh_thuc_nhan
        FROM DON_HANG d JOIN THANH_TOAN t ON t.ma_don_hang=d.ma_don_hang
        WHERE d.ma_don_hang=? AND d.loai_don='online' """,
        (ma_don,),
    ).fetchone()
    if order is None:
        raise ValueError("Không tìm thấy đơn online.")
    status, paid, method, fulfillment = order
    if hanh_dong == "xac_nhan":
        if status != "cho_xac_nhan":
            raise ValueError("Chỉ xác nhận đơn đang chờ. Không thể trừ kho lần hai.")
        _move_stock(conn, ma_don, -1, ma_nv)
        conn.execute(
            """UPDATE DON_HANG SET trang_thai='da_xac_nhan', ma_nv=?,
            xac_nhan_luc=CURRENT_TIMESTAMP WHERE ma_don_hang=?""",
            (ma_nv, ma_don),
        )
    elif hanh_dong == "da_nhan_tien":
        if method != "chuyen_khoan" or status not in {"da_xac_nhan", "dang_giao", "san_sang_nhan"}:
            raise ValueError("Chỉ xác nhận chuyển khoản cho đơn đã được chấp nhận.")
        if paid == "thanh_cong":
            raise ValueError("Đơn này đã được ghi nhận thanh toán.")
        conn.execute(
            "UPDATE THANH_TOAN SET trang_thai='thanh_cong', thoi_diem=CURRENT_TIMESTAMP WHERE ma_don_hang=?",
            (ma_don,),
        )
    elif hanh_dong == "dang_giao":
        check_order_expiry(conn, ma_don)
        if fulfillment != "giao_tan_noi":
            raise ValueError("Đơn nhận tại cửa hàng không chuyển sang Đang giao.")
        if status != "da_xac_nhan":
            raise ValueError("Phải xác nhận đơn trước khi giao.")
        if method == "chuyen_khoan" and paid != "thanh_cong":
            raise ValueError("Chưa xác minh đã nhận chuyển khoản.")
        conn.execute("UPDATE DON_HANG SET trang_thai='dang_giao' WHERE ma_don_hang=?", (ma_don,))
    elif hanh_dong == "da_giao":
        check_order_expiry(conn, ma_don)
        if fulfillment != "giao_tan_noi":
            raise ValueError("Đơn nhận tại cửa hàng không có trạng thái Đã giao.")
        if status != "dang_giao":
            raise ValueError("Đơn chưa ở trạng thái Đang giao.")
        if method == "chuyen_khoan" and paid != "thanh_cong":
            raise ValueError("Chưa xác minh tiền chuyển khoản.")
        if method == "cod":
            conn.execute(
                "UPDATE THANH_TOAN SET trang_thai='thanh_cong', thoi_diem=CURRENT_TIMESTAMP WHERE ma_don_hang=?",
                (ma_don,),
            )
        conn.execute(
            """UPDATE DON_HANG SET trang_thai='da_giao',
            da_giao_luc=CURRENT_TIMESTAMP, hoan_tat_luc=CURRENT_TIMESTAMP
            WHERE ma_don_hang=?""",
            (ma_don,),
        )
    elif hanh_dong == "san_sang_nhan":
        check_order_expiry(conn, ma_don)
        if fulfillment != "nhan_tai_cua_hang" or status != "da_xac_nhan":
            raise ValueError("Chỉ chuẩn bị nhận tại cửa hàng với đơn đã xác nhận.")
        conn.execute("UPDATE DON_HANG SET trang_thai='san_sang_nhan' WHERE ma_don_hang=?", (ma_don,))
    elif hanh_dong == "da_nhan":
        check_order_expiry(conn, ma_don)
        if fulfillment != "nhan_tai_cua_hang" or status != "san_sang_nhan":
            raise ValueError("Đơn chưa sẵn sàng để khách đến nhận.")
        if method == "chuyen_khoan" and paid != "thanh_cong":
            raise ValueError("Cần xác minh đã nhận tiền chuyển khoản trước khi giao hàng.")
        if method == "cod":
            conn.execute(
                "UPDATE THANH_TOAN SET trang_thai='thanh_cong', thoi_diem=CURRENT_TIMESTAMP WHERE ma_don_hang=?",
                (ma_don,),
            )
        conn.execute(
            "UPDATE DON_HANG SET trang_thai='da_nhan', hoan_tat_luc=CURRENT_TIMESTAMP WHERE ma_don_hang=?",
            (ma_don,),
        )
    elif hanh_dong == "huy":
        if status not in {"cho_xac_nhan", "da_xac_nhan"} and not (
            fulfillment == "nhan_tai_cua_hang" and status == "san_sang_nhan"
        ):
            raise ValueError("Đơn đã giao hoặc đã nhận không thể hủy tự động.")
        if paid == "thanh_cong":
            raise ValueError("Đơn đã nhận tiền; cần hoàn tiền theo quy trình riêng trước khi hủy.")
        if status in {"da_xac_nhan", "san_sang_nhan"}:
            _move_stock(conn, ma_don, 1, ma_nv)
        conn.execute(
            """UPDATE VI_VOUCHER SET trang_thai=CASE WHEN han>=? THEN 'chua_dung' ELSE 'het_han' END
            WHERE ma=(SELECT ma_voucher_khach_hang FROM DON_HANG WHERE ma_don_hang=?)""",
            (str(today()), ma_don),
        )
        conn.execute("UPDATE DON_HANG SET trang_thai='da_huy',huy_luc=CURRENT_TIMESTAMP,ly_do_huy=COALESCE(ly_do_huy,'Cửa hàng hủy đơn') WHERE ma_don_hang=?", (ma_don,))
        conn.execute("UPDATE THANH_TOAN SET trang_thai='da_huy' WHERE ma_don_hang=? AND trang_thai='cho_xac_nhan'",(ma_don,))
    else:
        raise ValueError("Hành động không hợp lệ.")
    if hanh_dong in ("da_giao", "da_nhan"):
        credit_order(conn, ma_don)
    return {"ma_don_hang": ma_don, "hanh_dong": hanh_dong, "thanh_cong": True}

def customer_cancel(conn,ma_don,ma_kh,ly_do="Khách hàng hủy đơn"):
    row=conn.execute("""SELECT d.trang_thai,t.trang_thai FROM DON_HANG d JOIN THANH_TOAN t USING(ma_don_hang)
      WHERE d.ma_don_hang=? AND d.ma_kh=? AND d.loai_don='online'""",(ma_don,ma_kh)).fetchone()
    if not row or row[0]!='cho_xac_nhan' or row[1]!='cho_xac_nhan':
        raise ValueError("Chỉ được hủy đơn của bạn đang chờ xác nhận và chưa thanh toán.")
    ly_do=ly_do.strip()
    if not ly_do or len(ly_do)>300:
        raise ValueError("Nhập lý do hủy từ 1 đến 300 ký tự.")
    conn.execute("UPDATE DON_HANG SET ly_do_huy=? WHERE ma_don_hang=?",(ly_do,ma_don))
    result=xu_ly_don_online(conn,ma_don=ma_don,ma_nv=None,hanh_dong='huy')
    notify(conn,ma_kh,"huy_don","Đơn hàng đã được hủy",f"Đơn #{ma_don} đã được hủy theo yêu cầu của bạn.",order=ma_don)
    return result
