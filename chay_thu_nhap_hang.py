
from datetime import date
from pathlib import Path
import sqlite3

from services.import_schema import initialize_import_schema
from services.purchase_service import (
    DongNhap,
    PhieuNhap,
    chi_tiet_phieu_nhap,
    get_purchase_summary,
    lap_phieu_nhap,
    lay_ton_hien_tai,
    luu_nha_cung_cap,
    tim_san_pham_nhap,
    xac_nhan_phieu_nhap,
)


def main():
    root = Path(__file__).resolve().parent
    schema = root / 'database' / 'schema.sql'
    sample = root / 'database' / 'data_mau.sql'
    if not schema.exists() or not sample.exists():
        raise FileNotFoundError(
            'Đặt file chạy thử ở thư mục gốc dự án, cạnh database.py và main.py.'
        )

    conn = sqlite3.connect(':memory:')
    conn.execute('PRAGMA foreign_keys=ON')
    try:
        conn.executescript(schema.read_text(encoding='utf-8-sig'))
        conn.executescript(sample.read_text(encoding='utf-8-sig'))
        with conn:
            initialize_import_schema(conn)

        employee = conn.execute('SELECT ma_nv FROM NHAN_VIEN ORDER BY ma_nv LIMIT 1').fetchone()
        products = tim_san_pham_nhap(conn, '')
        if employee is None or not products:
            raise ValueError('Dữ liệu mẫu cần có ít nhất một nhân viên và một sản phẩm đang bán.')
        product = next(
            (p for p in products if conn.execute(
                'SELECT 1 FROM TON_KHO WHERE ma_sp=?', (p['ma_sp'],)
            ).fetchone()),
            None,
        )
        if product is None:
            raise ValueError('Dữ liệu mẫu chưa có bản ghi tồn kho cho sản phẩm đang bán.')

        print('CHẠY THỬ PHẦN NGƯỜI 2 – NHẬP HÀNG\n')
        supplier = luu_nha_cung_cap(
            conn, 'Nhà cung cấp chạy thử', '0901234567',
            dia_chi='TP. Hồ Chí Minh', email='nhap@example.com',
        )
        print(f'1. Đã tạo nhà cung cấp, mã {supplier}.')
        print(f"2. Chọn sản phẩm {product['ma_sp']} – {product['ten_sp']}.")

        product_id = product['ma_sp']
        before = lay_ton_hien_tai(conn, product_id)
        today = date.today()
        receipt = lap_phieu_nhap(
            conn,
            PhieuNhap(
                ma_ncc=supplier,
                ngay_nhap=today,
                san_pham=[DongNhap(product_id, 3, '26000')],
                ghi_chu='Phiếu chạy thử nhập 3 sản phẩm',
            ),
            ma_nv=employee[0],
        )
        draft_stock = lay_ton_hien_tai(conn, product_id)
        if draft_stock != before:
            raise AssertionError('Lưu nháp đã làm thay đổi tồn kho.')
        print(f'3. Đã lưu phiếu nháp {receipt}. Tồn trước và sau lưu nháp đều là {before}.')

        confirmed = xac_nhan_phieu_nhap(conn, receipt, employee[0])
        after = lay_ton_hien_tai(conn, product_id)
        if not confirmed or after != before + 3:
            raise AssertionError('Xác nhận phiếu chưa tăng đúng tồn kho.')
        print(f'4. Đã xác nhận nhập 3 sản phẩm. Tồn kho từ {before} tăng lên {after}.')

        repeated = xac_nhan_phieu_nhap(conn, receipt, employee[0])
        if repeated or lay_ton_hien_tai(conn, product_id) != after:
            raise AssertionError('Xác nhận lại đã làm cộng kho trùng.')
        print(f'5. Xác nhận lại cùng phiếu. Tồn kho vẫn là {after}.')

        detail = chi_tiet_phieu_nhap(conn, receipt)
        print(f"6. Chi tiết phiếu {receipt}: {detail['trang_thai']}, tổng {detail['tong_tien']:,.0f} VND.")
        for line in detail['san_pham']:
            print(f"   {line['ten_sp']} | {line['so_luong']} × {line['don_gia_nhap']:,.0f} = {line['thanh_tien']:,.0f} VND")

        summary = get_purchase_summary(conn, today.isoformat(), today.isoformat(), supplier)
        if summary['so_phieu_nhap'] != 1 or summary['tong_tien_nhap'] != 78000:
            raise AssertionError('Thống kê phiếu đã xác nhận chưa đúng.')
        print(f"7. Thống kê hôm nay của nhà cung cấp chạy thử: {summary['so_phieu_nhap']} phiếu, tổng {summary['tong_tien_nhap']:,.0f} VND.")
        print('\nCHẠY THỬ THÀNH CÔNG.')
        print('Dữ liệu chạy thử được tạo trong bộ nhớ và kết thúc cùng chương trình.')
    finally:
        conn.close()


if __name__ == '__main__':
    main()
