from pydantic import BaseModel, Field


class TuKhoa(BaseModel):
    keyword: str = Field(max_length=100)


def tra_khach_tai_quay(conn, keyword):
    """Dữ liệu đủ để thu ngân chọn đúng hồ sơ khách trong một giao dịch."""
    keyword = keyword.strip()
    if len(keyword) < 2:
        return []
    if keyword.startswith("#") and keyword[1:].isascii() and keyword[1:].isdecimal():
        condition = "ma_kh = ?"
        keyword = keyword[1:]
    elif keyword.isdecimal():
        condition = "so_dien_thoai = ?"
    else:
        # instr tìm chuỗi theo nghĩa đen, kể cả khi từ khóa có dấu % hoặc _.
        condition = "instr(lower(ho_ten), lower(?)) > 0"
    rows = conn.execute(
        f"""SELECT ma_kh, ho_ten, so_dien_thoai FROM KHACH_HANG
            WHERE {condition} ORDER BY ho_ten, ma_kh LIMIT 10""",
        (keyword,),
    )
    result = []
    for ma_kh, ho_ten, phone in rows:
        suffix = phone[-4:] if phone and len(phone) > 4 else ""
        result.append({"ma_kh": ma_kh, "ho_ten": ho_ten, "duoi_dien_thoai": suffix})
    return result
