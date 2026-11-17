
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent / "database" / "cuahang.db"

conn = sqlite3.connect(DB_PATH)
conn.execute("PRAGMA foreign_keys = ON")

try:
    conn.execute("BEGIN")

    # Lay danh muc hop le
    danh_muc = conn.execute(
        "SELECT ma_danh_muc FROM DANH_MUC LIMIT 1"
    ).fetchone()

    if danh_muc is None:
        raise Exception("Chua co danh muc de kiem thu!")

    ma_dm = danh_muc[0]

    # 1. Kiem tra khoa ngoai
    ma_dm_sai = conn.execute(
        "SELECT COALESCE(MAX(ma_danh_muc), 0) + 999 FROM DANH_MUC"
    ).fetchone()[0]

    try:
        conn.execute("""
            INSERT INTO SAN_PHAM
            (ma_danh_muc, ten_sp, ma_vach, gia_ban)
            VALUES (?, ?, ?, ?)
        """, (ma_dm_sai, "Test FK", "TEST-FK-001", 10000))

        print("FAIL: Khoa ngoai khong hoat dong")
    except sqlite3.IntegrityError:
        print("PASS: Khoa ngoai hoat dong")

    # 2. Kiem tra ma vach trung
    conn.execute("""
        INSERT INTO SAN_PHAM
        (ma_danh_muc, ten_sp, ma_vach, gia_ban)
        VALUES (?, ?, ?, ?)
    """, (ma_dm, "Test unique", "TEST-UNIQUE-001", 10000))

    try:
        conn.execute("""
            INSERT INTO SAN_PHAM
            (ma_danh_muc, ten_sp, ma_vach, gia_ban)
            VALUES (?, ?, ?, ?)
        """, (ma_dm, "Test trung", "TEST-UNIQUE-001", 15000))

        print("FAIL: Cho phep trung ma vach")
    except sqlite3.IntegrityError:
        print("PASS: Chan trung ma vach")

    # 3. Kiem tra gia ban am
    try:
        conn.execute("""
            INSERT INTO SAN_PHAM
            (ma_danh_muc, ten_sp, ma_vach, gia_ban)
            VALUES (?, ?, ?, ?)
        """, (ma_dm, "Test gia am", "TEST-PRICE-001", -1000))

        print("FAIL: Cho phep gia ban am")
    except sqlite3.IntegrityError:
        print("PASS: Chan gia ban am")

    # 4. Kiem tra ON DELETE RESTRICT
    danh_muc_dang_dung = conn.execute("""
        SELECT ma_danh_muc
        FROM SAN_PHAM
        LIMIT 1
    """).fetchone()

    if danh_muc_dang_dung:
        try:
            conn.execute(
                "DELETE FROM DANH_MUC WHERE ma_danh_muc = ?",
                (danh_muc_dang_dung[0],)
            )
            print("FAIL: Cho xoa danh muc dang duoc su dung")
        except sqlite3.IntegrityError:
            print("PASS: Chan xoa danh muc dang duoc su dung")
    else:
        print("SKIP: Khong co danh muc dang duoc su dung")

    print("\nHOAN TAT KIEM THU RANG BUOC!")

except Exception as e:
    print("LOI KIEM THU:", e)

finally:
    conn.rollback()
    conn.close()
