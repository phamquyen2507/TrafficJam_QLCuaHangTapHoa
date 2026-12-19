"""Định danh hàng hóa không phụ thuộc ID SQLite; không suy đoán theo tên gần giống."""
import unicodedata
from collections import defaultdict


def normalize_key(value):
    return ' '.join(unicodedata.normalize('NFC', str(value or '')).split()).casefold()


def product_identity(item):
    return tuple(normalize_key(item[k]) for k in ('ten_sp', 'thuong_hieu', 'quy_cach_dong_goi'))


def product_index(conn):
    index = defaultdict(list)
    for row in conn.execute('SELECT * FROM SAN_PHAM'):
        index[normalize_key(row['ten_sp'])].append(row)
    return index
