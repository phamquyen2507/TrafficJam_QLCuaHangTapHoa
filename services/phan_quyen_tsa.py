
from fastapi import HTTPException
from services.dang_nhap import check_permission, get_current_user


def vai_tro_hien_tai(conn, ma_tai_khoan):
    user = get_current_user(conn, ma_tai_khoan)
    if user is None:
        return None
    if check_permission(conn, ma_tai_khoan, "KHUYEN_MAI_QUAN_LY"):
        return "chu"
    if check_permission(conn, ma_tai_khoan, "KHACH_HANG_XEM"):
        return "nhan_vien"
    return None


def la_chu_cua_hang(conn, ma_tai_khoan):
    return vai_tro_hien_tai(conn, ma_tai_khoan) == "chu"


def kiem_tra_quyen(request, conn, chi_chu=False):
    # Preserve existing protection for modifying customer/promotion endpoints.
    if request.method not in ("GET", "HEAD", "OPTIONS") and request.headers.get("x-requested-with") != "XMLHttpRequest":
        raise HTTPException(403, "Yêu cầu thay đổi dữ liệu không hợp lệ.")

    ma_tai_khoan = request.session.get("ma_tai_khoan")
    if chi_chu:
        quyen = "KHUYEN_MAI_QUAN_LY"
    else:
        quyen = "KHACH_HANG_XEM" if request.method in ("GET", "HEAD", "OPTIONS") else "KHACH_HANG_SUA"

    if not check_permission(conn, ma_tai_khoan, quyen):
        raise HTTPException(403, "Bạn không có quyền thực hiện chức năng này.")
    return vai_tro_hien_tai(conn, ma_tai_khoan)
