from pathlib import Path
import sqlite3

BASE_DIR = Path(__file__).resolve().parent
import os

DATABASE_DIR = BASE_DIR / "database"

DB_PATH = Path(
    os.environ.get(
        "TRAFFICJAM_DB_PATH",
        str(DATABASE_DIR / "cuahang.db")
    )
)
SCHEMA_PATH = DATABASE_DIR / "schema.sql"
SAMPLE_DATA_PATH = DATABASE_DIR / "data_mau.sql"

DATABASE_PATH = DB_PATH
DB_PATH.parent.mkdir(parents=True, exist_ok=True)
def get_connection():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(str(DB_PATH), timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA busy_timeout = 5000")
    return connection


def get_db_connection():
    return get_connection()


def get_db():
    connection = get_connection()
    try:
        yield connection
    finally:
        connection.close()


def migrate_product_schema(conn):
    """Bổ sung các cột thông tin sản phẩm còn thiếu trên CSDL cũ."""
    columns = {
        row[1]
        for row in conn.execute("PRAGMA table_info(SAN_PHAM)")
    }
    new_columns = {
        "mo_ta_chi_tiet": "TEXT",
        "quy_cach_dong_goi": "TEXT",
        "huong_dan_bao_quan": "TEXT",
        "thuong_hieu": "TEXT",
        "thanh_phan": "TEXT",
        "xuat_xu": "TEXT",
    }

    for name, data_type in new_columns.items():
        if name not in columns:
            conn.execute(
                f"ALTER TABLE SAN_PHAM ADD COLUMN {name} {data_type}"
            )

    image_columns = {row[1] for row in conn.execute("PRAGMA table_info(HINH_ANH_SP)")}
    for name in ("nguon_trang", "loai_anh"):
        if name not in image_columns:
            conn.execute(f"ALTER TABLE HINH_ANH_SP ADD COLUMN {name} TEXT")


def _columns(conn, table):
    return {row[1] for row in conn.execute(f"PRAGMA table_info({table})")}


def _execute_schema(conn, script):
    # executescript would commit implicitly. Keep the DDL in the transaction.
    sql = ""
    for line in script.splitlines(True):
        sql += line
        if sqlite3.complete_statement(sql):
            conn.execute(sql)
            sql = ""
    if sql.strip():
        raise ValueError("schema.sql không hoàn chỉnh.")


def _prepare_lot_layout(conn):
    columns = _columns(conn, "XUAT_LO")
    if not columns or {"ma_don", "ma_lo", "so_luong", "da_hoan"} <= columns:
        return False
    if not {"ma_don_hang", "ma_phieu_nhap", "ma_sp", "sl"} <= columns:
        raise ValueError("Cấu trúc XUAT_LO chưa được nhận diện.")
    if _columns(conn, "XUAT_LO_BAN_GIAO_CU"):
        raise ValueError("Đã có bảng lưu XUAT_LO cũ; cần kiểm tra trước khi chuyển.")
    # Retain the original table instead of deleting historical allocations.
    conn.execute("ALTER TABLE XUAT_LO RENAME TO XUAT_LO_BAN_GIAO_CU")
    return True


def _copy_legacy_allocations(conn):
    # Only convert when the physical lot already has an explicit receipt link.
    # Unknown provenance cannot be reconstructed safely from a total count.
    missing = conn.execute("""
        SELECT COUNT(*) FROM XUAT_LO_BAN_GIAO_CU x
        LEFT JOIN LO_HANG l ON l.ma_sp=x.ma_sp AND l.ma_phieu_nhap=x.ma_phieu_nhap
        WHERE l.ma_lo IS NULL
    """).fetchone()[0]
    if missing:
        raise ValueError(
            "Có lịch sử xuất lô cũ chưa xác định được lô gốc. "
            "Dừng nâng cấp, giữ nguyên dữ liệu; cần đối soát các phiếu nhập này."
        )
    conn.execute("""
        INSERT INTO XUAT_LO(ma_don,ma_lo,so_luong,da_hoan)
        SELECT x.ma_don_hang,l.ma_lo,x.sl,
               CASE WHEN d.trang_thai='da_huy' THEN 1 ELSE 0 END
        FROM XUAT_LO_BAN_GIAO_CU x
        JOIN LO_HANG l ON l.ma_sp=x.ma_sp AND l.ma_phieu_nhap=x.ma_phieu_nhap
        JOIN DON_HANG d ON d.ma_don_hang=x.ma_don_hang
    """)


def _warehouse_columns(conn):
    from services.import_schema import initialize_import_schema
    from services.batch_stock import migrate as migrate_batch
    initialize_import_schema(conn)
    migrate_product_schema(conn)
    migrate_batch(conn)
    if "gia_chot" not in _columns(conn, "NHOM_MUA_CHUNG"):
        conn.execute("ALTER TABLE NHOM_MUA_CHUNG ADD COLUMN gia_chot INTEGER")
    for name, field in {
        "ly_do_huy": "TEXT", "huy_luc": "TEXT", "ma_nhom_mua": "INTEGER"
    }.items():
        if name not in _columns(conn, "DON_HANG"):
            conn.execute(f"ALTER TABLE DON_HANG ADD COLUMN {name} {field}")


def _backup_before_upgrade(conn):
    from datetime import datetime
    if not _columns(conn, "SAN_PHAM"):
        return
    # Backup once before first warehouse schema upgrade on an existing database.
    marker = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='TSA_SCHEMA_UPGRADE'"
    ).fetchone()
    if marker and conn.execute(
        "SELECT 1 FROM TSA_SCHEMA_UPGRADE WHERE name='warehouse_v1'"
    ).fetchone():
        return
    path = DB_PATH.with_name(DB_PATH.name + datetime.now().strftime(".%Y%m%d_%H%M%S_%f.pre_warehouse.bak"))
    with sqlite3.connect(path) as dst:
        conn.backup(dst)


def init_db():
    if not SCHEMA_PATH.exists():
        raise FileNotFoundError(f"Không tìm thấy schema.sql: {SCHEMA_PATH}")
    connection = get_connection()
    try:
        schema_script = SCHEMA_PATH.read_text(encoding="utf-8")
        _backup_before_upgrade(connection)
        from script.migrate_rewards import migrate as migrate_rewards
        # The rewards migration previously handled pre-rewards databases.
        # If such a DB already has canonical lots, that migration also uses
        # the combined schema; legacy allocation layout is dealt with below.
        migrate_rewards(connection, schema_script)
        connection.execute("BEGIN IMMEDIATE")
        legacy = _prepare_lot_layout(connection)
        # The handover used the same index name on a different table.
        index = connection.execute(
            "SELECT tbl_name FROM sqlite_master WHERE type='index' AND name='idx_lo_sp'"
        ).fetchone()
        if index and index[0].upper() == "CT_PHIEU_NHAP":
            connection.execute("CREATE INDEX IF NOT EXISTS idx_ct_nhap_sp ON CT_PHIEU_NHAP(ma_sp)")
            connection.execute("DROP INDEX idx_lo_sp")
        _execute_schema(connection, schema_script)
        _warehouse_columns(connection)
        if legacy:
            _copy_legacy_allocations(connection)
        if connection.execute("PRAGMA foreign_key_check").fetchone():
            raise ValueError("Lỗi khóa ngoại khi nâng cấp cấu trúc kho.")
        connection.execute("CREATE TABLE IF NOT EXISTS TSA_SCHEMA_UPGRADE(name TEXT PRIMARY KEY)")
        connection.execute("INSERT OR IGNORE INTO TSA_SCHEMA_UPGRADE(name) VALUES('warehouse_v1')")
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def load_sample_data():
    if not SAMPLE_DATA_PATH.exists():
        raise FileNotFoundError(
            f"Khong tim thay file data_mau.sql tai: {SAMPLE_DATA_PATH}"
        )

    
    init_db()

    connection = get_connection()
    try:
        data_script = SAMPLE_DATA_PATH.read_text(encoding="utf-8")
        connection.execute("BEGIN IMMEDIATE")
        _execute_schema(connection, data_script)
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def initialize_database(include_sample_data=True):
    
    init_db()
    if include_sample_data:
        load_sample_data()
    return DB_PATH


def fetch_all(sql, params=()):
    
    connection = get_connection()
    try:
        cursor = connection.execute(sql, params)
        return cursor.fetchall()
    finally:
        connection.close()


def fetch_one(sql, params=()):

    connection = get_connection()
    try:
        cursor = connection.execute(sql, params)
        return cursor.fetchone()
    finally:
        connection.close()


def execute_query(sql, params=()):
    
    connection = get_connection()
    try:
        cursor = connection.execute(sql, params)
        affected_rows = cursor.rowcount
        connection.commit()
        return affected_rows
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def check_database():
    """Kiem tra so bang va tinh trang khoa ngoai."""
    connection = get_connection()
    try:
        foreign_keys_enabled = connection.execute(
            "PRAGMA foreign_keys"
        ).fetchone()[0]

        table_count = connection.execute(
            """
            SELECT COUNT(*)
            FROM sqlite_master
            WHERE type = 'table'
              AND name NOT LIKE 'sqlite_%'
            """
        ).fetchone()[0]

        foreign_key_errors = connection.execute(
            "PRAGMA foreign_key_check"
        ).fetchall()

        return {
            "database_path": str(DB_PATH),
            "foreign_keys_enabled": bool(foreign_keys_enabled),
            "table_count": table_count,
            "foreign_key_errors": len(foreign_key_errors),
        }
    finally:
        connection.close()


if __name__ == "__main__":
    path = initialize_database(include_sample_data=False)
    print("Da khoi tao CSDL thanh cong!")
    print(f"Duong dan: {path}")
    print("Ket qua kiem tra:", check_database())
