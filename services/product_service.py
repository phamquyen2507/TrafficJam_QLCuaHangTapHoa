from typing import Any
import sqlite3
import unicodedata


def _search_text(value: Any) -> str:
    text = unicodedata.normalize("NFD", str(value).casefold().replace("đ", "d"))
    return "".join(char for char in text if not unicodedata.combining(char))


def _dict_rows(cursor: sqlite3.Cursor) -> sqlite3.Cursor:
    cursor.row_factory = lambda query, row: dict(
        zip((column[0] for column in query.description), row)
    )
    return cursor


def get_product_by_id(conn: sqlite3.Connection, ma_sp: int) -> dict | None:
    """Trả về thông tin SAN_PHAM theo mã chính xác, hoặc None."""
    cursor = _dict_rows(conn.cursor())
    return cursor.execute("SELECT * FROM SAN_PHAM WHERE ma_sp = ?", (ma_sp,)).fetchone()


def search_products(conn: sqlite3.Connection, keyword: str) -> list[dict]:
    """Tìm theo một phần mã, tên hoặc mã vạch. Từ khóa rỗng trả toàn bộ."""
    term = _search_text(keyword.strip())
    conn.create_function("product_search_text", 1, _search_text, deterministic=True)
    cursor = _dict_rows(conn.cursor())
    return cursor.execute(
        """
        SELECT * FROM SAN_PHAM
        WHERE ? = ''
            OR instr(CAST(ma_sp AS TEXT), ?) > 0
            OR instr(product_search_text(ten_sp), ?) > 0
            OR instr(product_search_text(COALESCE(ma_vach, '')), ?) > 0
        ORDER BY (CAST(ma_sp AS TEXT) = ? OR product_search_text(COALESCE(ma_vach, '')) = ?) DESC,
                 ma_sp
        """,
        (term, term, term, term, term, term),
    ).fetchall()
