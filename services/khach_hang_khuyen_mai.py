from datetime import date, datetime, time, timedelta, timezone
from decimal import ROUND_DOWN, ROUND_HALF_UP, Decimal, InvalidOperation

GIO_VIET_NAM = timezone(timedelta(hours=7))


def get_customer_by_id(conn, ma_kh):
    row = conn.execute(
        "SELECT ma_kh, ho_ten, so_dien_thoai, dia_chi FROM KHACH_HANG WHERE ma_kh = ?",
        (ma_kh,),
    ).fetchone()
    if row is None:
        return None
    return dict(zip(("ma_kh", "ho_ten", "so_dien_thoai", "dia_chi"), row))


def _khong_ap_dung(ly_do):
    return {"hop_le": False, "tien_giam": 0, "ly_do": ly_do}


def _moc_thoi_gian(gia_tri, cuoi_ngay=False):
    chuoi = str(gia_tri).strip()
    if len(chuoi) == 10:
        moc = datetime.combine(date.fromisoformat(chuoi), time.max if cuoi_ngay else time.min)
    else:
        moc = datetime.fromisoformat(chuoi)
    return moc if moc.tzinfo else moc.replace(tzinfo=GIO_VIET_NAM)


def validate_promotion(conn, ma_km, gio_hang):

    if not isinstance(gio_hang, list) or not gio_hang:
        return _khong_ap_dung("Giỏ hàng trống hoặc sai định dạng.")

    km = conn.execute(
        """SELECT loai_giam, gia_tri_giam, ngay_bat_dau, ngay_ket_thuc
           FROM KHUYEN_MAI WHERE ma_km = ?""",
        (ma_km,),
    ).fetchone()
    if km is None:
        return _khong_ap_dung("Không tìm thấy chương trình khuyến mãi.")

    loai, gia_tri, bat_dau, ket_thuc = km
    if loai in ("1_tang_1", "2_tang_1"):
        from services.khach_hang_tich_diem import today

        ids = {
            r[0]
            for r in conn.execute(
                "SELECT ma_sp FROM SP_KHUYEN_MAI JOIN KHUYEN_MAI USING(ma_km) WHERE ma_km=? AND bat=1 AND ? BETWEEN ngay_bat_dau AND ngay_ket_thuc",
                (ma_km, str(today())),
            )
        }
        gifts = {
            x["ma_sp"]: x["so_luong"] // int(loai[0])
            for x in gio_hang
            if x["ma_sp"] in ids and x["so_luong"] >= int(loai[0])
        }
        return dict(
            hop_le=bool(gifts),
            tien_giam=0,
            tang=gifts,
            thong_bao="Chương trình chưa áp dụng hoặc chưa đủ số lượng."
            if not gifts
            else "Được tặng kèm",
        )
    try:
        hien_tai = datetime.now(GIO_VIET_NAM)
        if not _moc_thoi_gian(bat_dau) <= hien_tai <= _moc_thoi_gian(ket_thuc, cuoi_ngay=True):
            return _khong_ap_dung("Chương trình ngoài thời gian áp dụng.")
        muc_giam = Decimal(str(gia_tri))
    except (ValueError, TypeError, InvalidOperation):
        return _khong_ap_dung("Ngày áp dụng hoặc mức giảm không hợp lệ.")

    if not muc_giam.is_finite() or muc_giam <= 0:
        return _khong_ap_dung("Mức giảm không hợp lệ.")

    tong_duoc_giam = Decimal(0)
    for dong in gio_hang:
        if not isinstance(dong, dict):
            return _khong_ap_dung("Dòng giỏ hàng sai định dạng.")
        ma_sp, so_luong = dong.get("ma_sp"), dong.get("so_luong")
        if type(ma_sp) is not int or ma_sp <= 0:
            return _khong_ap_dung("Mã sản phẩm phải là số nguyên dương.")
        if type(so_luong) is not int or so_luong <= 0:
            return _khong_ap_dung("Số lượng phải là số nguyên dương.")

        sp = conn.execute(
            """SELECT sp.gia_ban, sp.trang_thai,
                      EXISTS(SELECT 1 FROM SP_KHUYEN_MAI sk
                             WHERE sk.ma_sp = sp.ma_sp AND sk.ma_km = ?)
               FROM SAN_PHAM sp WHERE sp.ma_sp = ?""",
            (ma_km, ma_sp),
        ).fetchone()
        if sp is None:
            return _khong_ap_dung("Sản phẩm trong giỏ không tồn tại.")
        if str(sp[1]).strip().lower() not in ("dang_ban", "1"):
            return _khong_ap_dung("Sản phẩm trong giỏ đã ngừng bán.")
        if sp[2]:
            try:
                gia = Decimal(str(sp[0]))
            except (TypeError, InvalidOperation):
                return _khong_ap_dung("Giá sản phẩm không hợp lệ.")
            if not gia.is_finite() or gia < 0:
                return _khong_ap_dung("Giá sản phẩm không hợp lệ.")
            tong_duoc_giam += gia * so_luong

    if tong_duoc_giam <= 0:
        return _khong_ap_dung("Giỏ không có sản phẩm thuộc chương trình khuyến mãi.")

    loai_chuan = str(loai).strip().casefold()
    if loai_chuan in ("phan_tram", "phần trăm", "phan tram"):
        if muc_giam > 100:
            return _khong_ap_dung("Mức giảm phần trăm vượt 100%.")
        tien_giam = tong_duoc_giam * muc_giam / 100
    elif loai_chuan in ("so_tien", "số tiền cố định", "so tien co dinh"):
        tien_giam = muc_giam
    else:
        return _khong_ap_dung("Loại giảm giá chưa được hỗ trợ.")

    tien_giam = min(
        tien_giam.to_integral_value(rounding=ROUND_HALF_UP),
        tong_duoc_giam.to_integral_value(rounding=ROUND_DOWN),
    )
    if tien_giam <= 0:
        return _khong_ap_dung("Số tiền giảm sau làm tròn bằng 0 đồng.")
    return {"hop_le": True, "tien_giam": int(tien_giam), "ly_do": "Áp dụng thành công."}


def eligible(c):
    from services.batch_stock import available, near_expiry
    near = {}
    for lot in near_expiry(c, 30):
        pid = lot["ma_sp"]
        near[pid] = min(near.get(pid, lot["han_su_dung"]), lot["han_su_dung"])
    result = []
    for row in c.execute("""SELECT p.ma_sp,p.ten_sp,t.muc_canh_bao
        FROM SAN_PHAM p JOIN TON_KHO t USING(ma_sp)
        WHERE p.trang_thai='dang_ban' AND t.so_luong_ton>0 ORDER BY p.ten_sp"""):
        qty = available(c, row["ma_sp"])
        if qty > 0 and (qty >= 3 * max(1, row["muc_canh_bao"]) or row["ma_sp"] in near):
            result.append(dict(ma_sp=row["ma_sp"], ten_sp=row["ten_sp"],
                               so_luong_ton=qty, han=near.get(row["ma_sp"])))
    return result


def save_campaign(c, x, key=None):
    start, end = map(date.fromisoformat, (x["ngay_bat_dau"], x["ngay_ket_thuc"]))
    month = x["thang_dot"]
    if (
        month not in (1, 6, 12)
        or start.month != month
        or end.month != month
        or start.year != end.year
        or end < start
    ):
        raise ValueError("Ngày phải nằm trong cùng đợt tháng 1, 6 hoặc 12.")
    ids = set(x["san_pham"])
    if not ids or not ids.issubset({r["ma_sp"] for r in eligible(c)}):
        raise ValueError("Chỉ áp dụng cho sản phẩm tồn cao hoặc cận hạn.")
    name = x["ten_km"].strip()
    if not name or len(name) > 120 or x["loai_giam"] not in ("1_tang_1", "2_tang_1"):
        raise ValueError("Tên hoặc cơ chế không hợp lệ.")
    args = (name, x["loai_giam"], str(start), str(end), month, x.get("bat", 1))
    if key is None:
        key = c.execute(
            "INSERT INTO KHUYEN_MAI(ten_km,loai_giam,gia_tri_giam,ngay_bat_dau,ngay_ket_thuc,thang_dot,bat) VALUES(?,?,0,?,?,?,?)",
            args,
        ).lastrowid
    else:
        if not c.execute(
            "UPDATE KHUYEN_MAI SET ten_km=?,loai_giam=?,ngay_bat_dau=?,ngay_ket_thuc=?,thang_dot=?,bat=? WHERE ma_km=?",
            args + (key,),
        ).rowcount:
            raise ValueError("Không tìm thấy đợt.")
        c.execute("DELETE FROM SP_KHUYEN_MAI WHERE ma_km=?", (key,))
    c.executemany("INSERT INTO SP_KHUYEN_MAI VALUES(?,?)", [(i, key) for i in ids])
    return key
