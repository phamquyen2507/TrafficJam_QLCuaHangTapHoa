from contextlib import closing
from getpass import getpass
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from database import get_connection
from services.dang_nhap import hash_password


def main():
    if len(sys.argv) != 2:
        raise SystemExit("Cách chạy: python scripts/dat_mat_khau_mau.py admin")
    username = sys.argv[1]
    mat_khau = getpass("Nhập mật khẩu mới (tối thiểu 8 ký tự): ")
    nhap_lai = getpass("Nhập lại mật khẩu: ")
    if mat_khau != nhap_lai:
        raise SystemExit("Hai lần nhập không khớp, chưa thay đổi CSDL.")
    hashed = hash_password(mat_khau)
    with closing(get_connection()) as conn:
        try:
            cursor = conn.execute(
                "UPDATE TAI_KHOAN SET mat_khau_hash = ? WHERE ten_dang_nhap = ?",
                (hashed, username),
            )
            if cursor.rowcount != 1:
                raise ValueError("Không tìm thấy tài khoản. Kiểm tra tên đăng nhập.")
            conn.commit()
        except Exception:
            conn.rollback()
            raise
    print(f"Đã đặt mật khẩu cho tài khoản {username} trong CSDL cục bộ.")


if __name__ == "__main__":
    main()
