"""Tien ich ket noi SQLite cho website quan ly cua hang tap hoa.

Cau truc du an:
    database.py
    database/
        schema.sql
        data_mau.sql
        cuahang.db  (tu dong tao khi chay)
"""

from pathlib import Path
import sqlite3

BASE_DIR = Path(__file__).resolve().parent
DATABASE_DIR = BASE_DIR / "database"
DB_PATH = DATABASE_DIR / "cuahang.db"
SCHEMA_PATH = DATABASE_DIR / "schema.sql"
SAMPLE_DATA_PATH = DATABASE_DIR / "data_mau.sql"

# Ten thay the de cac module co the dung mot trong hai cach goi.
DATABASE_PATH = DB_PATH


def get_connection():
    """Mo ket noi SQLite va bat kiem tra khoa ngoai cho ket noi nay."""
    DATABASE_DIR.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(str(DB_PATH), timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA busy_timeout = 5000")
    return connection


def get_db_connection():
    """Ten ham tuong thich, co the dung trong cac module khac."""
    return get_connection()


def get_db():
    """Generator dependency neu can dung voi FastAPI."""
    connection = get_connection()
    try:
        yield connection
    finally:
        connection.close()


def init_db():
    """Tao 17 bang va cac chi muc neu chua ton tai."""
    if not SCHEMA_PATH.exists():
        raise FileNotFoundError(
            f"Khong tim thay file schema.sql tai: {SCHEMA_PATH}"
        )

    connection = get_connection()
    try:
        schema_script = SCHEMA_PATH.read_text(encoding="utf-8")
        connection.executescript(schema_script)
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def load_sample_data():
    """Nap du lieu mau. INSERT OR IGNORE giup han che tao ban ghi trung."""
    if not SAMPLE_DATA_PATH.exists():
        raise FileNotFoundError(
            f"Khong tim thay file data_mau.sql tai: {SAMPLE_DATA_PATH}"
        )

    # Dam bao cac bang da duoc tao truoc khi nap du lieu.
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
    """Khoi tao CSDL; mac dinh tao bang va nap du lieu mau."""
    init_db()
    if include_sample_data:
        load_sample_data()
    return DB_PATH


def fetch_all(sql, params=()):
    """Truy van nhieu dong; tra ve danh sach sqlite3.Row."""
    connection = get_connection()
    try:
        cursor = connection.execute(sql, params)
        return cursor.fetchall()
    finally:
        connection.close()


def fetch_one(sql, params=()):
    """Truy van mot dong; tra ve sqlite3.Row hoac None."""
    connection = get_connection()
    try:
        cursor = connection.execute(sql, params)
        return cursor.fetchone()
    finally:
        connection.close()


def execute_query(sql, params=()):
    """Thuc hien INSERT/UPDATE/DELETE va tu dong commit.

    Tra ve so dong bi tac dong. Neu la INSERT, co the lay ma vua tao
    bang last_insert_id() ngay sau ham nay neu can, hoac tu dung cursor.
    """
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
