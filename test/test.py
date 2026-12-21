
from datetime import date, timedelta
from pathlib import Path
import sqlite3
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from services.dang_nhap import (hash_password, login, get_current_user,
                               get_current_employee_id, check_permission, logout)
from services.khach_hang_khuyen_mai import get_customer_by_id, validate_promotion


def test():
    with sqlite3.connect(":memory:") as conn:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.executescript("""
            CREATE TABLE VAI_TRO(ma_vai_tro INTEGER PRIMARY KEY, ten_vai_tro TEXT);
            CREATE TABLE TAI_KHOAN(ma_tai_khoan INTEGER PRIMARY KEY, ma_vai_tro INTEGER,
                ten_dang_nhap TEXT, mat_khau_hash TEXT, trang_thai TEXT);
            CREATE TABLE NHAN_VIEN(ma_nv INTEGER PRIMARY KEY, ma_tai_khoan INTEGER);
            CREATE TABLE KHACH_HANG(ma_kh INTEGER PRIMARY KEY, ho_ten TEXT, so_dien_thoai TEXT, dia_chi TEXT, ma_tai_khoan INTEGER);
            CREATE TABLE DANH_MUC(ma_danh_muc INTEGER PRIMARY KEY, ten_danh_muc TEXT);
            CREATE TABLE SAN_PHAM(ma_sp INTEGER PRIMARY KEY, ma_danh_muc INTEGER, ten_sp TEXT,
                gia_ban INTEGER, trang_thai TEXT);
            CREATE TABLE KHUYEN_MAI(ma_km INTEGER PRIMARY KEY, ten_km TEXT, loai_giam TEXT,
                gia_tri_giam INTEGER, ngay_bat_dau TEXT, ngay_ket_thuc TEXT);
            CREATE TABLE SP_KHUYEN_MAI(ma_sp INTEGER, ma_km INTEGER);
        """)
        conn.executemany("INSERT INTO VAI_TRO VALUES (?, ?)",
                         [(1, "Quan tri vien"), (2, "Nhan vien"), (3, "Nhan vien kho")])
        conn.executemany("INSERT INTO TAI_KHOAN VALUES (?, ?, ?, ?, ?)", [
            (1, 1, "admin", hash_password("Demo12345!"), "hoat_dong"),
            (2, 2, "banhang", hash_password("Demo12345!"), "hoat_dong"),
            (3, 3, "kho", hash_password("Demo12345!"), "hoat_dong"),
            (4, 2, "khoa", hash_password("Demo12345!"), "tam_khoa"),
        ])
        conn.executemany("INSERT INTO NHAN_VIEN VALUES (?, ?)", [(101,1),(102,2),(103,3)])
        conn.execute("INSERT INTO KHACH_HANG VALUES (1, 'Nguyễn An', '0900000000', 'Đồng Tháp', NULL)")
        conn.execute("INSERT INTO DANH_MUC VALUES (1, 'Đồ uống')")
        conn.executemany("INSERT INTO SAN_PHAM VALUES (?, 1, ?, ?, ?)", [
            (1, "Sữa", 32000, "dang_ban"),
            (2, "Mì", 5000, "dang_ban"),
            (3, "Hàng ngừng", 10000, "ngung_ban"),
        ])
        start, end = (date.today()-timedelta(days=1)).isoformat(), (date.today()+timedelta(days=1)).isoformat()
        conn.executemany("INSERT INTO KHUYEN_MAI VALUES (?, ?, ?, ?, ?, ?)", [
            (1, "Sữa giảm 10%", "phan_tram", 10, start, end),
            (2, "Mì giảm 3000đ", "so_tien", 3000, start, end),
            (3, "KM hết hạn", "phan_tram", 10, "2020-01-01", "2020-12-31"),
        ])
        conn.executemany("INSERT INTO SP_KHUYEN_MAI VALUES (?, ?)", [(1,1),(2,2),(1,3)])
        user = login(conn, "admin", "Demo12345!")
        assert user and user["ma_tai_khoan"] == 1 and user["ma_nv"] == 101
        assert login(conn, "admin", "sai") is None
        assert login(conn, "khoa", "Demo12345!") is None
        assert get_current_user(conn, 2)["ma_nv"] == 102
        assert get_current_employee_id(conn, 3) == 103
        assert check_permission(conn, 1, "PHIEU_NHAP_LAP")
        assert check_permission(conn, 2, "HOA_DON_LAP")
        assert not check_permission(conn, 2, "PHIEU_NHAP_LAP")
        assert check_permission(conn, 3, "PHIEU_NHAP_LAP")
        assert not check_permission(conn, 999, "HOA_DON_LAP")
        session = {"ma_tai_khoan": 1}
        logout(session)
        assert not session
        assert get_customer_by_id(conn, 1)["ho_ten"] == "Nguyễn An"
        assert get_customer_by_id(conn, 999) is None
        result = validate_promotion(conn, 1, [{"ma_sp":1,"so_luong":2},{"ma_sp":2,"so_luong":1}])
        assert result["hop_le"] and result["tien_giam"] == 6400, result
        assert validate_promotion(conn, 2, [{"ma_sp":2,"so_luong":1}])["tien_giam"] == 3000
        assert not validate_promotion(conn, 3, [{"ma_sp":1,"so_luong":1}])["hop_le"]
        assert not validate_promotion(conn, 1, [{"ma_sp":2,"so_luong":1}])["hop_le"]
        assert not validate_promotion(conn, 1, [{"ma_sp":3,"so_luong":1}])["hop_le"]
        assert not validate_promotion(conn, 1, [{"ma_sp":1,"so_luong":-1}])["hop_le"]
    print("PASS: login, session, phan quyen, ma_nv, khach hang, khuyen mai")


if __name__ == "__main__":
    test()
