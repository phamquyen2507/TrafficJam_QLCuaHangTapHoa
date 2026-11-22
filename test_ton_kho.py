from database import get_connection
from services.ton_kho import get_stock, increase_stock, decrease_stock


def main():
    conn = get_connection()
    try:
        # BEGIN IMMEDIATE giup giu quyen ghi cho mot giao dich nghiep vu.
        conn.execute("BEGIN IMMEDIATE")
        san_pham = conn.execute(
            "SELECT ma_sp FROM TON_KHO ORDER BY ma_sp LIMIT 1"
        ).fetchone()
        nha_cung_cap = conn.execute("SELECT ma_ncc FROM NHA_CUNG_CAP LIMIT 1").fetchone()
        nhan_vien = conn.execute("SELECT ma_nv FROM NHAN_VIEN LIMIT 1").fetchone()
        assert san_pham and nha_cung_cap and nhan_vien, "Chua nap du lieu mau!"

        ma_sp, ma_ncc, ma_nv = san_pham[0], nha_cung_cap[0], nhan_vien[0]
        ton_dau = get_stock(conn, ma_sp)
        print(f"Ton ban dau: {ton_dau}")

        phieu = conn.execute(
            "INSERT INTO PHIEU_NHAP (ma_ncc, ma_nv, tong_tien) VALUES (?, ?, ?)",
            (ma_ncc, ma_nv, 100000),
        )
        ma_phieu = phieu.lastrowid
        conn.execute(
            """INSERT INTO CT_PHIEU_NHAP
               (ma_phieu_nhap, ma_sp, so_luong, don_gia_nhap)
               VALUES (?, ?, ?, ?)""",
            (ma_phieu, ma_sp, 10, 10000),
        )
        assert increase_stock(conn, ma_sp, 10, ma_phieu) == ton_dau + 10
        print(f"PASS: Nhap 10, ton = {get_stock(conn, ma_sp)}")

        don_hang = conn.execute(
            """INSERT INTO DON_HANG
               (ma_nv, loai_don, trang_thai, tong_tien)
               VALUES (?, 'tai_quay', 'da_thanh_toan', 50000)""",
            (ma_nv,),
        )
        ma_don = don_hang.lastrowid
        conn.execute(
            """INSERT INTO CT_DON_HANG
               (ma_don_hang, ma_sp, so_luong, don_gia_ban)
               VALUES (?, ?, ?, ?)""",
            (ma_don, ma_sp, 5, 10000),
        )
        assert decrease_stock(conn, ma_sp, 5, ma_don) == ton_dau + 5
        print(f"PASS: Ban 5, ton = {get_stock(conn, ma_sp)}")

        # Thu ban qua so ton: sua so luong tren chi tiet trong giao dich thu nghiem.
        so_luong_qua_ton = get_stock(conn, ma_sp) + 1
        conn.execute(
            "UPDATE CT_DON_HANG SET so_luong = ? WHERE ma_don_hang = ? AND ma_sp = ?",
            (so_luong_qua_ton, ma_don, ma_sp),
        )
        try:
            decrease_stock(conn, ma_sp, so_luong_qua_ton, ma_don)
            raise AssertionError("FAIL: Cho phep ton kho am!")
        except ValueError as exc:
            if "Khong du hang" not in str(exc):
                raise
            print("PASS: Tu choi ban qua so ton")

        # Thu so luong khong hop le.
        try:
            increase_stock(conn, ma_sp, -1, ma_phieu)
            raise AssertionError("FAIL: Cho phep so luong am!")
        except ValueError as exc:
            if "so_nguyen" not in str(exc) and "so nguyen" not in str(exc):
                raise
            print("PASS: Tu choi so luong am")

        print("\nKIEM THU TON KHO THANH CONG (du lieu duoc hoan tac).")
    finally:
        # ROLLBACK ke ca khi test that bai.
        conn.rollback()
        conn.close()


if __name__ == "__main__":
    main()