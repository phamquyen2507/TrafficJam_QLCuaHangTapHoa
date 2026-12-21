"""Run with python -m script.migrate_rewards. No sample data is loaded."""

import json
import sqlite3
from datetime import datetime
from pathlib import Path


def migrate(c, schema):
    def cols(table):
        return {r[1] for r in c.execute(f"PRAGMA table_info({table})")}

    if not cols("KHACH_HANG") or "tang" in cols("CT_DON_HANG"):
        return
    path = c.execute("PRAGMA database_list").fetchone()[2]
    if path:
        backup = Path(path + datetime.now().strftime(".%Y%m%d%H%M%S%f.bak"))
        with sqlite3.connect(backup) as dest:
            c.backup(dest)
        dest.close()
    c.execute("PRAGMA foreign_keys=OFF")
    try:
        c.execute("BEGIN IMMEDIATE")
        if "tang" in cols("CT_DON_HANG"):
            c.rollback()
            return

        def archive(table, fields="*"):
            cur = c.execute(f"SELECT {fields} FROM {table}")
            names = [x[0] for x in cur.description]
            for row in cur:
                c.execute(
                    "INSERT INTO LUU_CU(bang,du_lieu) VALUES(?,?)",
                    (table, json.dumps(dict(zip(names, row)), ensure_ascii=False)),
                )

        rebuild = ["CT_DON_HANG", "KHUYEN_MAI", "SP_KHUYEN_MAI", "TSA_WRAPPED_LINE"]
        existing = [t for t in rebuild if cols(t)]
        for t in existing:
            c.execute(f"CREATE TEMP TABLE old_{t} AS SELECT * FROM {t}")
            c.execute(f"DROP TABLE {t}")
        # Avoid executescript's implicit commit during the migration.
        sql = ""
        for line in schema.splitlines(True):
            sql += line
            if sqlite3.complete_statement(sql):
                c.execute(sql)
                sql = ""
        for t in existing:
            if "KHUYEN_MAI" in t:
                archive("old_" + t)
            else:
                fields = ",".join(cols("old_" + t))
                c.execute(f"INSERT INTO {t}({fields}) SELECT {fields} FROM old_{t}")
            c.execute(f"DROP TABLE old_{t}")
        for t, fields in [
            (
                "KHACH_HANG",
                [
                    "email",
                    "dong_y_chinh_sach",
                    "thoi_gian_dong_y",
                    "tham_gia_tich_diem",
                    "tham_gia_tu_don",
                    "dong_y_luc",
                ],
            ),
            (
                "DON_HANG",
                [
                    "ma_voucher_khach_hang",
                    "so_tien_giam_voucher",
                    "ten_nguoi_nhan",
                    "so_dien_thoai_giao",
                    "xac_nhan_luc",
                    "da_giao_luc",
                    "hinh_thuc_nhan",
                    "hoan_tat_luc",
                ],
            ),
            ("CT_PHIEU_NHAP", ["han_su_dung", "con_lai"]),
        ]:
            for key in fields:
                if key not in cols(t):
                    definition = next(
                        l.strip().rstrip(",")
                        for l in schema.splitlines()
                        if l.startswith("    " + key + " ")
                    )
                    c.execute(f"ALTER TABLE {t} ADD COLUMN {definition}")
        old = [
            k for k in ("diem_da_doi", "so_qua_da_doi", "lan_doi_qua_cuoi") if k in cols("KHACH_HANG")
        ]
        if old:
            archive("KHACH_HANG", "ma_kh,tham_gia_tu_don," + ",".join(old))
            if "diem_da_doi" in old:
                c.execute("""INSERT INTO SO_DIEM(ma_kh,nguon,cong)
                SELECT k.ma_kh,'Chuyển số dư',max(0,coalesce((SELECT sum(cast(d.tong_tien/10000 AS INTEGER))
                FROM DON_HANG d WHERE d.ma_kh=k.ma_kh AND d.ma_don_hang>k.tham_gia_tu_don
                AND d.trang_thai IN ('da_thanh_toan','da_giao','da_nhan')
                AND EXISTS(SELECT 1 FROM THANH_TOAN t WHERE t.ma_don_hang=d.ma_don_hang AND t.trang_thai='thanh_cong')),0)-k.diem_da_doi)
                FROM KHACH_HANG k WHERE k.tham_gia_tich_diem=1""")
            for key in old:
                c.execute("ALTER TABLE KHACH_HANG DROP COLUMN " + key)
        if c.execute("PRAGMA foreign_key_check").fetchone():
            raise ValueError("Lỗi khóa ngoại khi nâng cấp")
        c.commit()
    except Exception:
        c.rollback()
        raise
    finally:
        c.execute("PRAGMA foreign_keys=ON")


if __name__ == "__main__":
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from database import check_database, init_db

    init_db()
    print(check_database())
