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


def init_db():
    if not SCHEMA_PATH.exists():
        raise FileNotFoundError(
            f"Khong tim thay file schema.sql tai: {SCHEMA_PATH}"
        )

    connection = get_connection()
    try:
        schema_script = SCHEMA_PATH.read_text(encoding="utf-8")
        connection.executescript(schema_script)
        connection.execute("BEGIN IMMEDIATE")
        migrate_product_schema(connection)
        from services.import_schema import initialize_import_schema
        from services.batch_stock import migrate
        initialize_import_schema(connection)
        migrate(connection)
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
        connection.executescript(data_script)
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
    path = initialize_database(include_sample_data=True)
    print("Da khoi tao CSDL thanh cong!")
    print(f"Duong dan: {path}")
    print("Ket qua kiem tra:", check_database())
