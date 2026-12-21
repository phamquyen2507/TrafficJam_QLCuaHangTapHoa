
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date
import re
from decimal import Decimal, InvalidOperation
from services.product_service import get_product_by_id, search_products
from services.ton_kho import increase_stock, get_stock


def _date_range(tu_ngay, den_ngay):
    start, end = date.fromisoformat(tu_ngay), date.fromisoformat(den_ngay)
    if start > end:
        raise ValueError("Ngày bắt đầu phải trước hoặc bằng ngày kết thúc.")
    return start.isoformat(), end.isoformat()


def get_purchase_summary(conn, tu_ngay, den_ngay, ma_ncc=None):
    start, end = _date_range(tu_ngay, den_ngay)
    rows = conn.execute("""SELECT pn.*, n.ten_ncc, nv.ho_ten
        FROM PHIEU_NHAP pn JOIN NHA_CUNG_CAP n ON n.ma_ncc=pn.ma_ncc
        JOIN NHAN_VIEN nv ON nv.ma_nv=pn.ma_nv
        WHERE pn.trang_thai='da_xac_nhan' AND date(pn.ngay_nhap) BETWEEN ? AND ?
        AND (? IS NULL OR pn.ma_ncc=?) ORDER BY pn.ngay_nhap DESC, pn.ma_phieu_nhap DESC
        """, (start, end, ma_ncc, ma_ncc)).fetchall()

    cursor = conn.execute("SELECT * FROM PHIEU_NHAP LIMIT 0")
    fields = [d[0] for d in cursor.description] + ["ten_ncc", "ho_ten"]
    items = [dict(zip(fields, r)) for r in rows]
    return {"tu_ngay": start, "den_ngay": end, "so_phieu_nhap": len(items),
            "tong_tien_nhap": float(sum(Decimal(str(r["tong_tien"])) for r in items)),
            "phieu_nhap": items}


def _create_purchase(conn, form, ma_nv):
    if not isinstance(form.ngay_nhap, date):
        raise ValueError("Ngày nhập phải là datetime.date.")
    if len(form.ghi_chu) > 1000:
        raise ValueError("Ghi chú tối đa 1.000 ký tự.")
    supplier = conn.execute("SELECT trang_thai FROM NHA_CUNG_CAP WHERE ma_ncc=?", (form.ma_ncc,)).fetchone()
    if supplier is None or supplier[0] != 'hoat_dong':
        raise ValueError("Nhà cung cấp không tồn tại hoặc đã ngừng hoạt động.")
    if not form.san_pham:
        raise ValueError("Phiếu nhập cần ít nhất một sản phẩm.")
    if conn.execute("SELECT 1 FROM NHAN_VIEN WHERE ma_nv=?", (ma_nv,)).fetchone() is None:
        raise ValueError("Nhân viên không tồn tại.")
    rows, seen, total = [], set(), Decimal(0)
    for line in form.san_pham:
        if type(line.ma_sp) is not int or line.ma_sp <= 0 or type(line.so_luong) is not int or not 0 < line.so_luong <= 1000000:
            raise ValueError("Mã sản phẩm và số lượng phải là số nguyên dương, số lượng tối đa 1 triệu.")
        product = get_product_by_id(conn, line.ma_sp)
        if product is None or product['trang_thai'] != 'dang_ban':
            raise ValueError("Sản phẩm không tồn tại hoặc đã ngừng kinh doanh.")
        if line.ma_sp in seen:
            raise ValueError("Mỗi sản phẩm chỉ xuất hiện một dòng trong phiếu.")
        seen.add(line.ma_sp)
        try:
            price = Decimal(str(line.don_gia_nhap))
        except InvalidOperation:
            raise ValueError("Đơn giá không hợp lệ.")
        if not price.is_finite() or price < 0 or price > 10**10 or price.as_tuple().exponent < -2:
            raise ValueError("Đơn giá phải không âm, tối đa 2 chữ số thập phân và không vượt 10 tỷ.")
        total += price * line.so_luong
        if total > 10**12:
            raise ValueError("Tổng phiếu vượt giới hạn 1.000 tỷ.")
        required = conn.execute("SELECT yeu_cau_hsd FROM SAN_PHAM WHERE ma_sp=?", (line.ma_sp,)).fetchone()[0]
        if required and not line.han_su_dung:
            raise ValueError("Sản phẩm yêu cầu hạn sử dụng.")
        if line.ngay_san_xuat and line.ngay_san_xuat > form.ngay_nhap:
            raise ValueError("Ngày sản xuất không được sau ngày nhập.")
        if line.ngay_san_xuat and line.han_su_dung and line.ngay_san_xuat > line.han_su_dung:
            raise ValueError("Ngày sản xuất không được sau hạn sử dụng.")
        if line.han_su_dung and line.han_su_dung < form.ngay_nhap:
            raise ValueError("Hạn sử dụng trước ngày nhập.")
        rows.append((line.ma_sp, line.so_luong, str(price),str(line.han_su_dung) if line.han_su_dung else None,
                     str(line.ngay_san_xuat) if line.ngay_san_xuat else None))
    cursor = conn.execute("""INSERT INTO PHIEU_NHAP(ma_ncc,ma_nv,ngay_nhap,tong_tien,ghi_chu,trang_thai)
        VALUES (?,?,?, ?,?,'nhap')""", (form.ma_ncc, ma_nv, form.ngay_nhap.isoformat(), str(total), form.ghi_chu.strip()))
    receipt_id = cursor.lastrowid
    conn.executemany(
        """INSERT INTO CT_PHIEU_NHAP
           (ma_phieu_nhap, ma_sp, so_luong, don_gia_nhap,han_su_dung,ngay_san_xuat) VALUES (?,?,?,?,?,?)""",
        [(receipt_id, *r) for r in rows],
    )
    return receipt_id


def _confirm_purchase(conn, receipt_id, ma_nv):
   
    row = conn.execute("SELECT trang_thai FROM PHIEU_NHAP WHERE ma_phieu_nhap=?", (receipt_id,)).fetchone()
    if row is None:
        raise ValueError("Không tìm thấy phiếu nhập.")
    if row[0] == 'da_xac_nhan':
        return False
    if row[0] != 'nhap':
        raise ValueError("Trạng thái phiếu không hợp lệ.")
    lines = conn.execute("SELECT ma_sp,so_luong,don_gia_nhap FROM CT_PHIEU_NHAP WHERE ma_phieu_nhap=?", (receipt_id,)).fetchall()
    if not lines:
        raise ValueError("Phiếu nhập chưa có sản phẩm.")
    # Cập nhật tồn kho; lịch sử được lưu ngay trong PHIEU_NHAP + CT_PHIEU_NHAP.
    total = Decimal(0)
    for product_id, quantity, price in lines:
        product = get_product_by_id(conn, product_id)
        if product is None or product['trang_thai'] != 'dang_ban':
            raise ValueError("Sản phẩm trong phiếu không còn kinh doanh.")
        amount = Decimal(str(price))
        if not amount.is_finite() or amount < 0 or type(quantity) is not int or quantity <= 0:
            raise ValueError("Chi tiết phiếu có số lượng hoặc giá không hợp lệ.")
        total += amount * quantity
        increase_stock(conn, product_id, quantity, receipt_id)
    conn.execute("UPDATE PHIEU_NHAP SET trang_thai='da_xac_nhan', tong_tien=? WHERE ma_phieu_nhap=?", (str(total), receipt_id))
    return True


@dataclass
class DongNhap:
    ma_sp: int
    so_luong: int
    don_gia_nhap: str
    han_su_dung: date | None = None
    ngay_san_xuat: date | None = None


@dataclass
class PhieuNhap:
    ma_ncc: int
    ngay_nhap: date
    san_pham: list[DongNhap]
    ghi_chu: str = ""


@contextmanager
def giao_dich(conn):
    """Dùng kết nối chưa có transaction. Hàm tự commit hoặc rollback."""
    if conn.in_transaction:
        raise ValueError("Hãy hoàn tất transaction hiện tại trước khi gọi thao tác ghi.")
    conn.execute("BEGIN IMMEDIATE")
    try:
        yield
        conn.commit()
    except Exception:
        conn.rollback()
        raise


def lap_phieu_nhap(conn, phieu, ma_nv):
    with giao_dich(conn):
        return _create_purchase(conn, phieu, ma_nv)


def xac_nhan_phieu_nhap(conn, ma_phieu_nhap, ma_nv):
    with giao_dich(conn):
        if conn.execute("SELECT 1 FROM NHAN_VIEN WHERE ma_nv=?", (ma_nv,)).fetchone() is None:
            raise ValueError("Nhân viên không tồn tại.")
        return _confirm_purchase(conn, ma_phieu_nhap, ma_nv)


def _ncc_values(ten_ncc, so_dien_thoai, dia_chi, email, ghi_chu, trang_thai):
    values = [str(v).strip() for v in (ten_ncc, so_dien_thoai, dia_chi, email, ghi_chu)]
    name, phone, address, mail, note = values
    if not name or len(name) > 150:
        raise ValueError("Tên nhà cung cấp cần từ 1 đến 150 ký tự.")
    phone = re.sub(r"[\s().-]", "", phone)
    if not phone:
        raise ValueError("Vui lòng nhập số điện thoại nhà cung cấp.")
    if not re.fullmatch(r"(?:0[35789]\d{8}|\+84[35789]\d{8})", phone):
        raise ValueError("Số điện thoại không hợp lệ. Nhập số di động Việt Nam 10 chữ số hoặc dạng +84.")
    values[1] = phone
    if not mail:
        raise ValueError("Vui lòng nhập email nhà cung cấp.")
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", mail):
        raise ValueError("Email không đúng định dạng.")
    if len(address)>255 or len(mail)>254 or len(note)>1000:
        raise ValueError("Thông tin nhà cung cấp vượt độ dài cho phép.")
    if trang_thai not in ('hoat_dong', 'ngung_hoat_dong'):
        raise ValueError("Trạng thái nhà cung cấp không hợp lệ.")
    return *values, trang_thai


def luu_nha_cung_cap(conn, ten_ncc, so_dien_thoai='', dia_chi='', email='', ghi_chu='', trang_thai='hoat_dong', ma_ncc=None):
    values = _ncc_values(ten_ncc, so_dien_thoai, dia_chi, email, ghi_chu, trang_thai)
    with giao_dich(conn):
        if ma_ncc is None:
            cursor=conn.execute("INSERT INTO NHA_CUNG_CAP(ten_ncc,so_dien_thoai,dia_chi,email,ghi_chu,trang_thai) VALUES (?,?,?,?,?,?)",values)
            return cursor.lastrowid
        cursor=conn.execute("UPDATE NHA_CUNG_CAP SET ten_ncc=?,so_dien_thoai=?,dia_chi=?,email=?,ghi_chu=?,trang_thai=? WHERE ma_ncc=?",(*values,ma_ncc))
        if not cursor.rowcount:
            raise ValueError("Không tìm thấy nhà cung cấp.")
        return ma_ncc


def tim_nha_cung_cap(conn, keyword=''):
    cursor=conn.execute("SELECT * FROM NHA_CUNG_CAP ORDER BY ma_ncc")
    fields=[d[0] for d in cursor.description]
    rows=[dict(zip(fields,r)) for r in cursor]
    word=keyword.strip().casefold()
    return [r for r in rows if any(word in str(r[k]).casefold() for k in ('ma_ncc','ten_ncc','so_dien_thoai'))]


def xoa_nha_cung_cap(conn, ma_ncc):
    with giao_dich(conn):
        if conn.execute("SELECT 1 FROM PHIEU_NHAP WHERE ma_ncc=?",(ma_ncc,)).fetchone():
            raise ValueError("Nhà cung cấp đã có phiếu nhập. Hãy sửa trạng thái thành ngung_hoat_dong.")
        if not conn.execute("DELETE FROM NHA_CUNG_CAP WHERE ma_ncc=?",(ma_ncc,)).rowcount:
            raise ValueError("Không tìm thấy nhà cung cấp.")


def danh_sach_phieu_nhap(conn, tu_ngay, den_ngay, ma_ncc=None, trang_thai=None):
    start,end=_date_range(tu_ngay,den_ngay)
    if trang_thai not in (None,'nhap','da_xac_nhan'):
        raise ValueError("Trạng thái phiếu không hợp lệ.")
    cursor=conn.execute("""SELECT * FROM PHIEU_NHAP WHERE date(ngay_nhap) BETWEEN ? AND ?
        AND (? IS NULL OR ma_ncc=?) AND (? IS NULL OR trang_thai=?)
        ORDER BY ngay_nhap DESC, ma_phieu_nhap DESC""",(start,end,ma_ncc,ma_ncc,trang_thai,trang_thai))
    fields=[d[0] for d in cursor.description]
    return [dict(zip(fields,r)) for r in cursor]


def chi_tiet_phieu_nhap(conn, ma_phieu_nhap):
    cursor=conn.execute("""SELECT p.*,n.ten_ncc,nv.ho_ten FROM PHIEU_NHAP p
        JOIN NHA_CUNG_CAP n ON n.ma_ncc=p.ma_ncc JOIN NHAN_VIEN nv ON nv.ma_nv=p.ma_nv
        WHERE ma_phieu_nhap=?""",(ma_phieu_nhap,))
    row=cursor.fetchone()
    if row is None:
        return None
    receipt=dict(zip([d[0] for d in cursor.description],row))
    cursor=conn.execute("""SELECT c.*,s.ten_sp,s.don_vi_tinh,c.so_luong*c.don_gia_nhap AS thanh_tien
        FROM CT_PHIEU_NHAP c JOIN SAN_PHAM s ON s.ma_sp=c.ma_sp WHERE ma_phieu_nhap=?""",(ma_phieu_nhap,))
    fields=[d[0] for d in cursor.description]
    receipt['san_pham']=[dict(zip(fields,r)) for r in cursor]
    return receipt


def tim_san_pham_nhap(conn, keyword=""):
    return [product for product in search_products(conn, keyword)
            if product["trang_thai"] == "dang_ban"]


def lay_ton_hien_tai(conn, ma_sp):
    return get_stock(conn, ma_sp)
