from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal, InvalidOperation, ROUND_DOWN, ROUND_HALF_UP
import unicodedata

GIO_VIET_NAM = timezone(timedelta(hours=7))


def get_customer_by_id(conn, ma_kh):
    # Giữ nguyên ý tưởng và các cột đúng với schema gốc.
    row = conn.execute(
        """SELECT ma_kh, ho_ten, so_dien_thoai, dia_chi
           FROM KHACH_HANG WHERE ma_kh = ?""", (ma_kh,),
    ).fetchone()
    if row is None:
        return None
    return dict(zip(("ma_kh", "ho_ten", "so_dien_thoai", "dia_chi"), row))


def _khong_ap_dung(ly_do):
    return {"hop_le": False, "tien_giam": 0, "ly_do": ly_do, "thong_bao": ly_do}


def _moc_thoi_gian(gia_tri, cuoi_ngay=False):
    chuoi = str(gia_tri)
    if len(chuoi) == 10:
        moc = datetime.combine(date.fromisoformat(chuoi), time.max if cuoi_ngay else time.min)
    else:
        moc = datetime.fromisoformat(chuoi)
    return moc if moc.tzinfo else moc.replace(tzinfo=GIO_VIET_NAM)


def _loai_chuan(loai):
    text = unicodedata.normalize("NFD", str(loai or "").casefold().replace("đ", "d"))
    return "".join(c for c in text if not unicodedata.combining(c)).replace(" ", "_").strip()


def validate_promotion(conn, ma_km, gio_hang):
    """Giảm cho hàng đủ điều kiện qua SP_KHUYEN_MAI; trả dict.

    Giữ các khóa hop_le/tien_giam/ly_do gốc của Người 4.
    thong_bao bổ sung để thuận tiện tích hợp với giao diện của nhóm.
    """
    if not isinstance(gio_hang, list) or not gio_hang:
        return _khong_ap_dung("Giỏ hàng trống hoặc sai định dạng.")

    km = conn.execute(
        """SELECT loai_giam, gia_tri_giam, ngay_bat_dau, ngay_ket_thuc
           FROM KHUYEN_MAI WHERE ma_km = ?""", (ma_km,),
    ).fetchone()
    if km is None:
        return _khong_ap_dung("Không tìm thấy chương trình khuyến mãi.")
    loai, gia_tri, bat_dau, ket_thuc = km
    try:
        if not _moc_thoi_gian(bat_dau) <= datetime.now(GIO_VIET_NAM) <= _moc_thoi_gian(ket_thuc, cuoi_ngay=True):
            return _khong_ap_dung("Chương trình ngoài thời gian áp dụng.")
        muc_giam = Decimal(str(gia_tri))
    except (ValueError, InvalidOperation, OverflowError):
        return _khong_ap_dung("Ngày áp dụng hoặc mức giảm không hợp lệ.")
    if not muc_giam.is_finite() or muc_giam <= 0:
        return _khong_ap_dung("Mức giảm không hợp lệ.")

    tong_duoc_giam = Decimal(0)
    for dong in gio_hang:
        if not isinstance(dong, dict):
            return _khong_ap_dung("Dòng giỏ hàng sai định dạng.")
        ma_sp, so_luong = dong.get("ma_sp"), dong.get("so_luong")
        if type(ma_sp) is not int or not 0 < ma_sp < 2**63:
            return _khong_ap_dung("Mã sản phẩm phải là số nguyên dương.")
        if type(so_luong) is not int or so_luong <= 0:
            return _khong_ap_dung("Số lượng phải là số nguyên dương.")
        sp = conn.execute(
            """SELECT sp.gia_ban, sp.trang_thai,
                      EXISTS (SELECT 1 FROM SP_KHUYEN_MAI AS sk
                              WHERE sk.ma_sp = sp.ma_sp AND sk.ma_km = ?)
               FROM SAN_PHAM AS sp WHERE sp.ma_sp = ?""",
            (ma_km, ma_sp),
        ).fetchone()
        if sp is None:
            return _khong_ap_dung("Sản phẩm trong giỏ không tồn tại.")
        if str(sp[1]).casefold() != "dang_ban":
            return _khong_ap_dung("Sản phẩm trong giỏ đã ngừng bán.")
        if sp[2]:
            try:
                gia = Decimal(str(sp[0]))
            except InvalidOperation:
                return _khong_ap_dung("Giá sản phẩm không hợp lệ.")
            if not gia.is_finite() or gia < 0:
                return _khong_ap_dung("Giá sản phẩm không hợp lệ.")
            tong_duoc_giam += gia * so_luong

    if tong_duoc_giam <= 0:
        return _khong_ap_dung("Giỏ không có sản phẩm được áp dụng khuyến mãi.")
    loai = _loai_chuan(loai)
    if loai in {"phan_tram", "phan_tram_gia"}:
        if muc_giam > 100:
            return _khong_ap_dung("Mức giảm phần trăm vượt 100%.")
        tien_giam = tong_duoc_giam * muc_giam / 100
    elif loai in {"so_tien", "so_tien_co_dinh"}:
        tien_giam = muc_giam
    else:
        return _khong_ap_dung("Loại giảm giá chưa được hỗ trợ.")
    tien_giam = min(tien_giam.to_integral_value(ROUND_HALF_UP),
                    tong_duoc_giam.to_integral_value(ROUND_DOWN))
    if tien_giam <= 0:
        return _khong_ap_dung("Số tiền giảm sau khi làm tròn bằng 0 đồng.")
    return {"hop_le": True, "tien_giam": int(tien_giam),
            "ly_do": "Áp dụng thành công.", "thong_bao": "Áp dụng thành công."}
