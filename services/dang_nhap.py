import hashlib
import hmac
import secrets
import unicodedata

SO_VONG_BAM = 600_000


def _bam_mat_khau(mat_khau, muoi, so_vong=SO_VONG_BAM):
    return hashlib.pbkdf2_hmac(
        "sha256", mat_khau.encode("utf-8"), bytes.fromhex(muoi), so_vong
    ).hex()


def hash_password(mat_khau):
    """Giữ cơ chế PBKDF2-SHA256 (600.000 vòng) của Người 4."""
    if not isinstance(mat_khau, str) or len(mat_khau) < 8:
        raise ValueError("Mật khẩu phải có ít nhất 8 ký tự.")
    muoi = secrets.token_hex(16)
    return f"pbkdf2_sha256${SO_VONG_BAM}${muoi}${_bam_mat_khau(mat_khau, muoi)}"


def _dung_mat_khau(mat_khau, chuoi_bam):
    """Đối chiếu mật khẩu với hash từ SQLite, không dùng mật khẩu thuần."""
    if not isinstance(mat_khau, str) or not isinstance(chuoi_bam, str):
        return False
    try:
        loai, so_vong, muoi, ket_qua = chuoi_bam.split("$")
        vong = int(so_vong)
        if (
            loai != "pbkdf2_sha256"
            or not 100_000 <= vong <= 1_000_000
            or len(muoi) != 32
            or len(ket_qua) != 64
        ):
            return False
        # Kể cả khi chuỗi hash lỗi, hàm này cũng chỉ trả False.
        return hmac.compare_digest(_bam_mat_khau(mat_khau, muoi, vong), ket_qua)
    except (TypeError, ValueError):
        return False


def get_current_user(conn, ma_tai_khoan):
    """Lấy tài khoản, vai trò và mã nhân viên từ ID trong phiên HTTP.

    Thay cho bản gốc đọc token từ PHIEN_DANG_NHAP.
    """
    if type(ma_tai_khoan) is not int or ma_tai_khoan <= 0:
        return None
    dong = conn.execute(
        """SELECT tk.ma_tai_khoan, vt.ten_vai_tro, nv.ma_nv
           FROM TAI_KHOAN AS tk
           JOIN VAI_TRO AS vt ON tk.ma_vai_tro = vt.ma_vai_tro
           LEFT JOIN NHAN_VIEN AS nv ON nv.ma_tai_khoan = tk.ma_tai_khoan
           WHERE tk.ma_tai_khoan = ?
             AND lower(tk.trang_thai) = 'hoat_dong'""",
        (ma_tai_khoan,),
    ).fetchone()
    if dong is None:
        return None
    return {"ma_tai_khoan": dong[0], "vai_tro": dong[1], "ma_nv": dong[2]}


def login(conn, ten_dang_nhap, mat_khau):
    """Kiểm tra tài khoản. Thành công trả user; router tự lưu session."""
    if (not isinstance(ten_dang_nhap, str)
            or not isinstance(mat_khau, str)
            or not ten_dang_nhap.strip() or not mat_khau):
        return None
    dong = conn.execute(
        """SELECT ma_tai_khoan, mat_khau_hash
           FROM TAI_KHOAN
           WHERE ten_dang_nhap = ? AND lower(trang_thai) = 'hoat_dong'""",
        (ten_dang_nhap.strip(),),
    ).fetchone()
    if dong is None or not _dung_mat_khau(mat_khau, dong[1]):
        return None
    return get_current_user(conn, dong[0])


def _bo_dau(value):
    text = unicodedata.normalize("NFD", str(value or "").casefold().replace("đ", "d"))
    return "".join(c for c in text if not unicodedata.combining(c)).strip()

QUYEN_QUAN_TRI = frozenset({
    "TAI_KHOAN_QUAN_LY", "KHACH_HANG_XEM", "KHACH_HANG_SUA",
    "KHUYEN_MAI_QUAN_LY", "KHUYEN_MAI_THU", "HOA_DON_LAP",
    "PHIEU_NHAP_LAP", "SAN_PHAM_CAP_NHAT", "SAN_PHAM_XEM",
    "TON_KHO_XEM", "BAO_CAO_XEM",
})
QUYEN_BAN_HANG = frozenset({
    "HOA_DON_LAP", "KHACH_HANG_XEM", "KHACH_HANG_SUA",
    "KHUYEN_MAI_THU", "SAN_PHAM_XEM", "TON_KHO_XEM",
})
QUYEN_KHO = frozenset({"PHIEU_NHAP_LAP", "SAN_PHAM_XEM", "TON_KHO_XEM"})


def check_permission(conn, ma_tai_khoan, chuc_nang):
    """Kiểm tra quyền theo vai trò trên 17 bảng, mặc định từ chối."""
    user = get_current_user(conn, ma_tai_khoan)
    if user is None or not isinstance(chuc_nang, str):
        return False
    quyen = chuc_nang.strip().upper()
    role = _bo_dau(user["vai_tro"])
    if role in {"quan tri vien", "admin"}:
        return quyen in QUYEN_QUAN_TRI
    if role == "nhan vien kho":
        return quyen in QUYEN_KHO
    if role in {"nhan vien", "nhan vien ban hang"}:
        return quyen in QUYEN_BAN_HANG
    return False


def get_current_employee_id(conn, ma_tai_khoan):
    """Lấy ma_nv theo mã tài khoản """
    user = get_current_user(conn, ma_tai_khoan)
    return user["ma_nv"] if user else None


def logout(session):
    session.clear()
