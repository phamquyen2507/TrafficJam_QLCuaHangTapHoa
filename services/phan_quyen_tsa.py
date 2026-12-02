

from fastapi import HTTPException


def vai_tro_hien_tai(conn, ma_tai_khoan):
    if not ma_tai_khoan:
        return None
    row = conn.execute(
        """SELECT vt.ten_vai_tro, tk.trang_thai
           FROM TAI_KHOAN tk JOIN VAI_TRO vt ON vt.ma_vai_tro=tk.ma_vai_tro
           WHERE tk.ma_tai_khoan=?""", (ma_tai_khoan,)
    ).fetchone()
    if not row:
        return None
    trang_thai = str(row[1]).casefold().replace('_', ' ')
    if trang_thai not in ('hoat dong', 'hoạt động', 'active', '1'):
        return None
    ten = str(row[0]).strip().casefold()
    if any(x in ten for x in ('quản trị', 'quan tri', 'chủ cửa hàng', 'chu cua hang', 'admin')):
        return 'chu'
    if any(x in ten for x in ('nhân viên', 'nhan vien', 'employee', 'staff')):
        return 'nhan_vien'
    return None


def la_chu_cua_hang(conn, ma_tai_khoan):
    return vai_tro_hien_tai(conn, ma_tai_khoan) == 'chu'


def kiem_tra_quyen(request, conn, chi_chu=False):
    
    if request.method not in ('GET', 'HEAD', 'OPTIONS') and request.headers.get('x-requested-with') != 'XMLHttpRequest':
        raise HTTPException(status_code=403, detail='Yêu cầu thay đổi dữ liệu không hợp lệ.')
    ma_tai_khoan = request.session.get('ma_tai_khoan')
    vai_tro = vai_tro_hien_tai(conn, ma_tai_khoan)
    if vai_tro is None:
        raise HTTPException(status_code=401, detail='Vui lòng đăng nhập bằng tài khoản nhân viên.')
    if chi_chu and vai_tro != 'chu':
        raise HTTPException(status_code=403, detail='Chỉ chủ cửa hàng được quản lý chức năng này.')
    return vai_tro
