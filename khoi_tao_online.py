import os
from contextlib import closing

from database import get_connection
from services.dang_nhap import hash_password


def init_online_accounts():
    accounts = [
        ("Quản trị viên", "admin",
         "TRAFFICJAM_ADMIN_PASSWORD", "Chủ cửa hàng"),
        ("Nhân viên", "nhanvien01",
         "TRAFFICJAM_STAFF_PASSWORD", "Nhân viên bán hàng"),
    ]

    with closing(get_connection()) as conn:
        with conn:
            for role, username, env_name, employee_name in accounts:
                password = os.environ.get(env_name)

                if not password:
                    continue

                conn.execute(
                    "INSERT OR IGNORE INTO VAI_TRO (ten_vai_tro) VALUES (?)",
                    (role,)
                )

                role_id = conn.execute(
                    "SELECT ma_vai_tro FROM VAI_TRO WHERE ten_vai_tro = ?",
                    (role,)
                ).fetchone()[0]

                existing = conn.execute(
                    "SELECT ma_tai_khoan FROM TAI_KHOAN WHERE ten_dang_nhap = ?",
                    (username,)
                ).fetchone()

                if existing:
                    continue

                cursor = conn.execute(
                    """INSERT INTO TAI_KHOAN
                       (ma_vai_tro, ten_dang_nhap, mat_khau_hash)
                       VALUES (?, ?, ?)""",
                    (role_id, username, hash_password(password))
                )

                conn.execute(
                    """INSERT INTO NHAN_VIEN
                       (ma_tai_khoan, ho_ten, chuc_vu)
                       VALUES (?, ?, ?)""",
                    (cursor.lastrowid, employee_name, role)
                )