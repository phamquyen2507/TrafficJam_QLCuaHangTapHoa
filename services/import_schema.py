
def initialize_import_schema(conn):
    columns = {r[1] for r in conn.execute("PRAGMA table_info(PHIEU_NHAP)")}
    if "trang_thai" not in columns:
        # Mặc định phiếu mới là nháp; phiếu cũ giả định đã được tính vào tồn kho.
        conn.execute("ALTER TABLE PHIEU_NHAP ADD COLUMN trang_thai TEXT NOT NULL DEFAULT 'nhap'")
        conn.execute("UPDATE PHIEU_NHAP SET trang_thai='da_xac_nhan'")
    columns = {r[1] for r in conn.execute("PRAGMA table_info(NHA_CUNG_CAP)")}
    for name in ("email", "ghi_chu"):
        if name not in columns:
            conn.execute(f"ALTER TABLE NHA_CUNG_CAP ADD COLUMN {name} TEXT NOT NULL DEFAULT ''")
    if "trang_thai" not in columns:
        conn.execute("ALTER TABLE NHA_CUNG_CAP ADD COLUMN trang_thai TEXT NOT NULL DEFAULT 'hoat_dong'")



def main():
    from database import get_connection, init_db

    init_db()
    conn = get_connection()
    try:
        conn.execute("BEGIN IMMEDIATE")
        initialize_import_schema(conn)
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    print("Đã chuẩn bị CSDL cho phân hệ nhập hàng.")


if __name__ == "__main__":
    main()
