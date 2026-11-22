def _so_nguyen_duong(value, ten):
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError(f"{ten} phai la so nguyen duong (> 0).")

def _kiem_tra_dong_chi_tiet(conn, bang, truong_ma, ma_giao_dich, ma_sp, so_luong):
    dong = conn.execute(
        f"SELECT so_luong FROM {bang} WHERE {truong_ma} = ? AND ma_sp = ?",
        (ma_giao_dich, ma_sp),
    ).fetchone()
    if dong is None:
        raise ValueError(
            f"Giao dich {ma_giao_dich} chua co san pham {ma_sp} trong {bang}. "
        )
    if dong[0] != so_luong:
        raise ValueError(
            f"So luong {so_luong} khong khop voi chi tiet giao dich ({dong[0]})."
        )

def get_stock(conn, ma_sp):
    _so_nguyen_duong(ma_sp, "ma_sp")
    dong = conn.execute(
        "SELECT so_luong_ton FROM TON_KHO WHERE ma_sp = ?", (ma_sp,)
    ).fetchone()
    if dong is None:
        raise LookupError(
            f"Khong tim thay ton kho cho san pham {ma_sp}. "
            "Khi tao SAN_PHAM moi, phai tao TON_KHO voi so_luong_ton = 0."
        )
    return int(dong[0])


def increase_stock(conn, ma_sp, so_luong, ma_phieu_nhap):
    _so_nguyen_duong(ma_sp, "ma_sp")
    _so_nguyen_duong(so_luong, "so_luong")
    _so_nguyen_duong(ma_phieu_nhap, "ma_phieu_nhap")

    if conn.execute(
        "SELECT 1 FROM PHIEU_NHAP WHERE ma_phieu_nhap = ?", (ma_phieu_nhap,)
    ).fetchone() is None:
        raise ValueError(f"Khong ton tai phieu nhap {ma_phieu_nhap}.")

    _kiem_tra_dong_chi_tiet(
        conn, "CT_PHIEU_NHAP", "ma_phieu_nhap", ma_phieu_nhap, ma_sp, so_luong
    )

    cursor = conn.execute(
        """UPDATE TON_KHO
           SET so_luong_ton = so_luong_ton + ?,
               cap_nhat_luc = CURRENT_TIMESTAMP
           WHERE ma_sp = ?""",
        (so_luong, ma_sp),
    )
    if cursor.rowcount != 1:
        raise LookupError(f"San pham {ma_sp} chua co ban ghi TON_KHO.")
    return get_stock(conn, ma_sp)


def decrease_stock(conn, ma_sp, so_luong, ma_don_hang):
    _so_nguyen_duong(ma_sp, "ma_sp")
    _so_nguyen_duong(so_luong, "so_luong")
    _so_nguyen_duong(ma_don_hang, "ma_don_hang")

    don = conn.execute(
        "SELECT trang_thai FROM DON_HANG WHERE ma_don_hang = ?", (ma_don_hang,)
    ).fetchone()
    if don is None:
        raise ValueError(f"Khong ton tai don hang {ma_don_hang}.")
    if don[0] != "da_thanh_toan":
        raise ValueError(
            f"Don hang {ma_don_hang} chua o trang thai 'da_thanh_toan'. "
            "Can xac nhan thanh toan trong cung transaction truoc khi tru ton."
        )

    _kiem_tra_dong_chi_tiet(
        conn, "CT_DON_HANG", "ma_don_hang", ma_don_hang, ma_sp, so_luong
    )

    cursor = conn.execute(
        """UPDATE TON_KHO
           SET so_luong_ton = so_luong_ton - ?,
               cap_nhat_luc = CURRENT_TIMESTAMP
           WHERE ma_sp = ? AND so_luong_ton >= ?""",
        (so_luong, ma_sp, so_luong),
    )
    if cursor.rowcount != 1:
        # Phan biet san pham khong co ton voi khong du ton.
        ton = get_stock(conn, ma_sp)
        raise ValueError(f"Khong du hang: san pham {ma_sp} chi con {ton}.")
    return get_stock(conn, ma_sp)
