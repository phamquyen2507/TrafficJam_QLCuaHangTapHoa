
from datetime import date, timedelta


def _danh_sach(cursor):
   
    ten_cot = [cot[0] for cot in cursor.description]
    return [dict(zip(ten_cot, dong)) for dong in cursor.fetchall()]


def lay_lich_su_kho(conn):
   
    nhap = _danh_sach(conn.execute("""
        SELECT pn.ngay_nhap AS thoi_gian, pn.ma_phieu_nhap AS ma_chung_tu,
               sp.ten_sp, ct.so_luong, 'Nhập' AS loai
        FROM PHIEU_NHAP AS pn
        JOIN CT_PHIEU_NHAP AS ct ON ct.ma_phieu_nhap = pn.ma_phieu_nhap
        JOIN SAN_PHAM AS sp ON sp.ma_sp = ct.ma_sp
        WHERE pn.trang_thai = 'da_xac_nhan'
    """))

    
    xuat = _danh_sach(conn.execute("""
        SELECT CASE WHEN dh.loai_don='online' THEN COALESCE(dh.xac_nhan_luc,dh.ngay_dat)
                    ELSE dh.ngay_dat END AS thoi_gian,
               dh.ma_don_hang AS ma_chung_tu,
               sp.ten_sp, ct.so_luong, 'Xuất' AS loai
        FROM DON_HANG AS dh
        JOIN CT_DON_HANG AS ct ON ct.ma_don_hang = dh.ma_don_hang
        JOIN SAN_PHAM AS sp ON sp.ma_sp = ct.ma_sp
        WHERE (dh.loai_don='tai_quay' AND dh.trang_thai='da_thanh_toan'
           AND EXISTS (SELECT 1 FROM THANH_TOAN tt WHERE tt.ma_don_hang=dh.ma_don_hang AND tt.trang_thai='thanh_cong'))
           OR (dh.loai_don='online' AND dh.trang_thai IN ('da_xac_nhan','dang_giao','da_giao','san_sang_nhan','da_nhan'))
    """))

    lich_su = nhap + xuat
    lich_su.sort(key=lambda dong: str(dong['thoi_gian']), reverse=True)
    return lich_su


def lay_thong_ke_ton(conn):
    dong = conn.execute("""
        SELECT COUNT(*) AS tong_mat_hang,
               COALESCE(SUM(tk.so_luong_ton), 0) AS tong_so_luong,
               COALESCE(SUM(CASE WHEN tk.so_luong_ton = 0
                                  THEN 1 ELSE 0 END), 0) AS het_hang,
               COALESCE(SUM(CASE WHEN tk.so_luong_ton > 0
                                      AND tk.so_luong_ton <= tk.muc_canh_bao
                                  THEN 1 ELSE 0 END), 0) AS sap_het
        FROM TON_KHO AS tk
        JOIN SAN_PHAM AS sp ON sp.ma_sp = tk.ma_sp
    """).fetchone()
    return {
        'tong_mat_hang': int(dong[0]),
        'tong_so_luong': int(dong[1]),
        'het_hang': int(dong[2]),
        'sap_het': int(dong[3]),
    }


def lay_bao_cao_ton(conn):
    return _danh_sach(conn.execute("""
        SELECT sp.ma_sp, sp.ten_sp, dm.ten_danh_muc,
               tk.so_luong_ton, tk.muc_canh_bao
        FROM SAN_PHAM AS sp
        JOIN TON_KHO AS tk ON tk.ma_sp = sp.ma_sp
        JOIN DANH_MUC AS dm ON dm.ma_danh_muc = sp.ma_danh_muc
        ORDER BY sp.ma_sp
    """))


def _lay_so(bao_cao, cac_ten):
    """Hỗ trợ một vài tên khóa phổ biến của hai hàm thống kê đã bàn giao."""
    if not isinstance(bao_cao, dict):
        raise TypeError('Hàm thống kê phải trả về dict. Hãy kiểm tra lại file Người 2/3.')
    for ten in cac_ten:
        if ten in bao_cao:
            return int(bao_cao[ten] or 0)
    raise KeyError(f"Không thấy khóa {cac_ten} trong kết quả: {list(bao_cao)}")


def lay_dashboard(conn, hom_nay=None):
   
    from services.purchase_service import get_purchase_summary
    from services.sales_service import get_sales_summary

    hom_nay = hom_nay or date.today()
    ngay = hom_nay.isoformat()
    ban = get_sales_summary(conn, ngay, ngay)
    nhap = get_purchase_summary(conn, ngay, ngay)
    ton = lay_thong_ke_ton(conn)

    doanh_thu = _lay_so(ban, ('tong_doanh_thu', 'doanh_thu', 'tong_tien_ban'))
    hoa_don = _lay_so(ban, ("tong_hoa_don", "so_hoa_don", "so_don_hang", "so_don"))
    tien_nhap = _lay_so(nhap, ('tong_tien_nhap',))
    so_phieu_nhap = _lay_so(nhap, ('so_phieu_nhap',))

   
    bieu_do = []
    for i in range(6, -1, -1):
        ngay_xem = (hom_nay - timedelta(days=i)).isoformat()
        thong_ke = get_sales_summary(conn, ngay_xem, ngay_xem)
        tien = _lay_so(thong_ke, ('tong_doanh_thu', 'doanh_thu', 'tong_tien_ban'))
        bieu_do.append({'ngay': ngay_xem[-5:], 'doanh_thu': tien})

    cao_nhat = max([dong['doanh_thu'] for dong in bieu_do] + [1])
    for dong in bieu_do:
        dong['phan_tram'] = round(dong['doanh_thu'] * 100 / cao_nhat)

    return {
        'ngay': ngay,
        'doanh_thu': doanh_thu,
        'hoa_don': hoa_don,
        'tien_nhap': tien_nhap,
        'so_phieu_nhap': so_phieu_nhap,
        'ton': ton,
        'bieu_do': bieu_do,
    }
