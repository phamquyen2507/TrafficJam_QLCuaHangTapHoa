
import sqlite3
from pathlib import Path

# Duong dan den CSDL
DB_PATH = Path(__file__).resolve().parent / "database" / "cuahang.db"

conn = sqlite3.connect(DB_PATH)
conn.row_factory = sqlite3.Row

# Bat kiem tra khoa ngoai
conn.execute("PRAGMA foreign_keys = ON")

try:
    # Bat dau giao dich thu nghiem
    conn.execute("BEGIN")

    # Lay mot danh muc da ton tai
    danh_muc = conn.execute(
        "SELECT ma_danh_muc FROM DANH_MUC LIMIT 1"
    ).fetchone()

    if danh_muc is None:
        raise Exception("Chua co danh muc de kiem thu!")

    ma_danh_muc = danh_muc["ma_danh_muc"]

    # =================================
    # 1. CREATE - THEM SAN PHAM
    # =================================
    cursor = conn.execute("""
        INSERT INTO SAN_PHAM
        (ma_danh_muc, ten_sp, ma_vach, don_vi_tinh, gia_ban)
        VALUES (?, ?, ?, ?, ?)
    """, (
        ma_danh_muc,
        "San pham kiem thu CRUD",
        "TEST-CRUD-001",
        "Cai",
        10000
    ))

    ma_sp = cursor.lastrowid
    print("1. CREATE: Them san pham thanh cong!")

    # =================================
    # 2. READ - DOC SAN PHAM
    # =================================
    san_pham = conn.execute(
        "SELECT * FROM SAN_PHAM WHERE ma_sp = ?",
        (ma_sp,)
    ).fetchone()

    assert san_pham is not None
    print("2. READ:", dict(san_pham))

    # =================================
    # 3. UPDATE - SUA SAN PHAM
    # =================================
    conn.execute("""
        UPDATE SAN_PHAM
        SET ten_sp = ?, gia_ban = ?
        WHERE ma_sp = ?
    """, (
        "San pham da cap nhat",
        15000,
        ma_sp
    ))

    san_pham = conn.execute(
        "SELECT * FROM SAN_PHAM WHERE ma_sp = ?",
        (ma_sp,)
    ).fetchone()

    assert san_pham["gia_ban"] == 15000
    print("3. UPDATE: Cap nhat san pham thanh cong!")

    # =================================
    # 4. DELETE - XOA SAN PHAM
    # =================================
    conn.execute(
        "DELETE FROM SAN_PHAM WHERE ma_sp = ?",
        (ma_sp,)
    )

    kiem_tra = conn.execute(
        "SELECT * FROM SAN_PHAM WHERE ma_sp = ?",
        (ma_sp,)
    ).fetchone()

    assert kiem_tra is None
    print("4. DELETE: Xoa san pham thanh cong!")

    # Hoan tat kiem thu
    print("\nKIEM THU CRUD THANH CONG!")

    # Hoan tac de khong thay doi CSDL that
    conn.rollback()

except Exception as e:
    conn.rollback()
    print("KIEM THU THAT BAI:", e)

finally:
    conn.close()
