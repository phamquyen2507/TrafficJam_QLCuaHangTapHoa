"""Kiểm thử CSV nguồn ảnh trên DB tạm, không ghi vào DB đang chạy."""
import os, sys, sqlite3, tempfile, unittest, csv, io
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
class SourceTests(unittest.TestCase):
    def test_import(self):
        from services.catalog_image_sources import SOURCE_FILE, read_rows, plan_sources, apply_sources
        with tempfile.TemporaryDirectory() as tmp:
            testdb=Path(tmp)/'test.db'
            conn=sqlite3.connect(testdb);conn.row_factory=sqlite3.Row
            conn.executescript((ROOT/'database/schema.sql').read_text(encoding='utf-8'))
            raw=SOURCE_FILE.read_bytes(); rows=read_rows(raw)
            conn.execute("INSERT INTO DANH_MUC(ma_danh_muc,ten_danh_muc) VALUES(1,'Test')")
            conn.executemany("INSERT INTO SAN_PHAM(ma_sp,ma_danh_muc,ten_sp,thuong_hieu,quy_cach_dong_goi,gia_ban) VALUES(?,1,?,?,?,1000)",
                [(r['ma_sp'],r['ten_sp'],r['thuong_hieu'],r['quy_cach_dong_goi']) for r in rows])
            self.assertEqual(len(rows),291)
            self.assertEqual(len({r['ma_sp'] for r in rows}),291)
            self.assertTrue(all(r['nguon_trang'] and r['anh_url'] for r in rows))
            original=conn.execute('SELECT COUNT(*) FROM HINH_ANH_SP').fetchone()[0]
            products=conn.execute('SELECT COUNT(*) FROM SAN_PHAM').fetchone()[0]
            changes,skipped=plan_sources(conn,raw)
            self.assertEqual(len(changes)+skipped,291)
            self.assertEqual(len(changes),291)
            self.assertEqual(conn.execute('SELECT COUNT(*) FROM HINH_ANH_SP').fetchone()[0],original)
            apply_sources(conn,changes)
            self.assertEqual(conn.execute('SELECT COUNT(*) FROM HINH_ANH_SP').fetchone()[0],original+len(changes))
            self.assertEqual(len(plan_sources(conn,raw)[0]),0)
            self.assertEqual(conn.execute('SELECT COUNT(*) FROM SAN_PHAM').fetchone()[0],products)
            self.assertFalse(conn.execute('PRAGMA foreign_key_check').fetchall())
            row=next(r.copy() for r in rows if r['chon_nhap']=='1');row['anh_url']='http://127.0.0.1/secret'
            out=io.StringIO();writer=csv.DictWriter(out,fieldnames=rows[0].keys());writer.writeheader();writer.writerow(row)
            with self.assertRaises(ValueError):plan_sources(conn,out.getvalue().encode('utf-8-sig'))
            conn.close()
if __name__=='__main__': unittest.main()
