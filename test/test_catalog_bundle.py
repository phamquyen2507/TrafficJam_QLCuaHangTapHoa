"""Bộ danh mục phải nhập được dù ID sản phẩm khác, không đụng dữ liệu giao dịch."""
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from script.import_catalog_bundle import run, import_bundle
from services.catalog_image_sources import SOURCE_FILE, read_rows, plan_sources


def connect(path=':memory:'):
    conn=sqlite3.connect(path)
    conn.row_factory=sqlite3.Row
    conn.execute('PRAGMA foreign_keys=ON')
    return conn


class BundleTests(unittest.TestCase):
    def test_new_db_preview_apply_repeat(self):
        with tempfile.TemporaryDirectory() as tmp:
            target=Path(tmp)/'new.db'
            preview=run(target,with_images=True)
            self.assertFalse(target.exists())
            self.assertEqual(preview['products_added'],291)
            self.assertEqual(preview['images_added'],291)
            run(target,apply=True,with_images=True)
            with connect(target) as conn:
                self.assertEqual(conn.execute('SELECT COUNT(*) FROM DANH_MUC').fetchone()[0],16)
                self.assertEqual(conn.execute('SELECT COUNT(*) FROM SAN_PHAM').fetchone()[0],291)
                self.assertEqual(conn.execute('SELECT COUNT(DISTINCT ma_sp) FROM HINH_ANH_SP WHERE la_anh_dai_dien=1').fetchone()[0],291)
                self.assertEqual(conn.execute('SELECT SUM(so_luong_ton) FROM TON_KHO').fetchone()[0],0)
                self.assertEqual(conn.execute('SELECT COUNT(*) FROM SAN_PHAM WHERE ma_vach IS NOT NULL').fetchone()[0],0)
                self.assertFalse(conn.execute('PRAGMA foreign_key_check').fetchall())
                source={r['ma_sp']:r['ten_sp'] for r in read_rows(SOURCE_FILE.read_bytes())}
                different=conn.execute('SELECT ma_sp,ten_sp FROM SAN_PHAM').fetchall()
                self.assertTrue(any(source.get(r['ma_sp'])!=r['ten_sp'] for r in different))
            repeated=run(target,apply=True,with_images=True)
            self.assertEqual((repeated['products_added'],repeated['products_enriched'],repeated['images_added']),(0,0,0))

    def test_preserve_existing_sample_and_map_images(self):
        with tempfile.TemporaryDirectory() as tmp:
            target=Path(tmp)/'sample.db'
            with connect(target) as conn:
                conn.executescript((ROOT/'database/schema.sql').read_text(encoding='utf-8'))
                conn.executescript((ROOT/'database/data_mau.sql').read_text(encoding='utf-8'))
                conn.execute('UPDATE SAN_PHAM SET gia_ban=98765 WHERE ma_sp=1')
                conn.execute('UPDATE TON_KHO SET so_luong_ton=72 WHERE ma_sp=1')
                # Existing unrelated product occupies a source ID.
                conn.execute("INSERT INTO SAN_PHAM(ma_sp,ma_danh_muc,ten_sp,gia_ban) VALUES(280,1,'Sản phẩm của thành viên khác',12345)")
                conn.execute("INSERT INTO TON_KHO(ma_sp,so_luong_ton) VALUES(280,9)")
                orders=[tuple(x) for x in conn.execute('SELECT * FROM CT_DON_HANG')]
                stock=[tuple(x) for x in conn.execute('SELECT * FROM TON_KHO WHERE ma_sp IN (1,2,3,4,5,280) ORDER BY ma_sp')]
            stats=run(target,apply=True,with_images=True)
            self.assertEqual(stats['products_added'],286)
            self.assertEqual(stats['images_added'],291)
            self.assertTrue(stats['category_differences'])
            with connect(target) as conn:
                self.assertEqual(conn.execute('SELECT COUNT(*) FROM SAN_PHAM').fetchone()[0],292)
                self.assertEqual(conn.execute('SELECT gia_ban FROM SAN_PHAM WHERE ma_sp=1').fetchone()[0],98765)
                self.assertEqual([tuple(x) for x in conn.execute('SELECT * FROM CT_DON_HANG')],orders)
                self.assertEqual([tuple(x) for x in conn.execute('SELECT * FROM TON_KHO WHERE ma_sp IN (1,2,3,4,5,280) ORDER BY ma_sp')],stock)
                self.assertFalse(conn.execute('SELECT * FROM HINH_ANH_SP WHERE ma_sp=280').fetchall())
                self.assertEqual(conn.execute('SELECT COUNT(*) FROM HINH_ANH_SP').fetchone()[0],291)
                self.assertFalse(conn.execute('PRAGMA foreign_key_check').fetchall())
                self.assertEqual(len(plan_sources(conn,SOURCE_FILE.read_bytes())[0]),0)

    def test_conflict_rolls_back(self):
        with tempfile.TemporaryDirectory() as tmp:
            target=Path(tmp)/'conflict.db'
            with connect(target) as conn:
                conn.executescript((ROOT/'database/schema.sql').read_text(encoding='utf-8'))
                conn.execute("INSERT INTO DANH_MUC(ten_danh_muc) VALUES('Khác')")
                conn.execute("INSERT INTO SAN_PHAM(ma_danh_muc,ten_sp,gia_ban,quy_cach_dong_goi) VALUES(1,'Sữa tươi hộp 1 lít',30000,'khác')")
            with self.assertRaises(ValueError):
                run(target,apply=True,with_images=True)
            with connect(target) as conn:
                self.assertEqual(conn.execute('SELECT COUNT(*) FROM SAN_PHAM').fetchone()[0],1)
                self.assertEqual(conn.execute('SELECT COUNT(*) FROM DANH_MUC').fetchone()[0],1)
                self.assertEqual(conn.execute('SELECT COUNT(*) FROM HINH_ANH_SP').fetchone()[0],0)

if __name__=='__main__':
    unittest.main()
