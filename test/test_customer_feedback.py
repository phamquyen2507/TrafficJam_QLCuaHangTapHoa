"""Kiểm thử độc lập: không sử dụng CSDL đang chạy."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from datetime import date
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
tmp=tempfile.TemporaryDirectory()
os.environ['TRAFFICJAM_DB_PATH']=str(Path(tmp.name)/'test.db')
from database import initialize_database,get_connection
from services.customer_feedback import save_review,detail_context
from services.catalog_service import list_catalog_page
from script.seed_catalog import seed, rows
from script.export_catalog import export

class FeedbackTests(unittest.TestCase):
    def setUp(self):
        initialize_database()
        self.conn=get_connection()
    def tearDown(self):
        self.conn.rollback()
        self.conn.close()
    def test_workflow(self):
        c=self.conn
        with self.assertRaises(PermissionError): save_review(c,2,1,5,'Chưa mua')
        order=c.execute("INSERT INTO DON_HANG(ma_kh,loai_don,trang_thai,tong_tien) VALUES(2,'online','cho_xac_nhan',32000)").lastrowid
        c.execute("INSERT INTO CT_DON_HANG(ma_don_hang,ma_sp,so_luong,don_gia_ban) VALUES(?,1,1,32000)",(order,))
        c.execute("INSERT INTO THANH_TOAN(ma_don_hang,phuong_thuc,so_tien,trang_thai) VALUES(?,'cod',32000,'thanh_cong')",(order,))
        with self.assertRaises(PermissionError): save_review(c,2,1,5,'Chưa giao')
        c.execute("UPDATE DON_HANG SET trang_thai='da_giao' WHERE ma_don_hang=?",(order,))
        save_review(c,2,1,5,'Tốt')
        self.assertEqual(detail_context(c,1,{'ma_kh':2})['stats']['total'],0)
        c.execute("UPDATE DANH_GIA_SP SET trang_thai='hien_thi' WHERE ma_sp=1 AND ma_kh=2")
        data=detail_context(c,1,{'ma_kh':2})
        self.assertEqual(data['stats']['average'],5)
        self.assertEqual(data['reviews'][0]['binh_luan'],'Tốt')
        self.assertEqual(list_catalog_page(c)['items'][0]['so_danh_gia'],1)
        save_review(c,2,1,4,'Sửa')
        self.assertEqual(c.execute('SELECT COUNT(*) FROM DANH_GIA_SP').fetchone()[0],1)
        self.assertEqual(detail_context(c,1,None)['stats']['total'],0)
        self.assertIsNone(detail_context(c,99999,None))
    def test_catalog(self):
        c=self.conn
        expected = len(list(rows()))
        self.assertEqual(seed(c),(13,expected))
        self.assertEqual(seed(c),(0,0))
        self.assertEqual(c.execute('SELECT COUNT(*) FROM DANH_MUC').fetchone()[0],16)
        exported=export(c)
        self.assertEqual(len(exported),expected+5)
        self.assertTrue(all(not item['co_the_goi_y_theo_ton_kho'] or (item['con_hang'] and item['nhom_nguyen_lieu_tiem_nang']) for item in exported))
        self.assertTrue(all(not item['can_xac_minh_thanh_phan'] for item in exported if not item['la_thuc_pham']))
        self.assertTrue(all('thanh_phan' not in item['truong_con_thieu'] for item in exported if item['ten_danh_muc'] in ('Rau củ','Trái cây')))
        self.assertEqual(list_catalog_page(c)['total_pages'],(expected+5+19)//20)
        self.assertFalse(c.execute("SELECT 1 FROM DANH_MUC WHERE ten_danh_muc IN ('Thịt cá và trứng','Thực phẩm đông lạnh')").fetchone())
        self.assertEqual(c.execute('SELECT COUNT(*) FROM TON_KHO WHERE so_luong_ton>0').fetchone()[0],5)
        self.assertEqual(c.execute('PRAGMA foreign_key_check').fetchall(),[])

    @patch("services.khach_hang_tich_diem.today",return_value=date(2026,12,15))
    def test_search_filters_promotions(self,_today):
        c=self.conn
        seed(c)
        from script.normalize_catalog import normalize
        normalize(c)
        dairy=c.execute("SELECT ma_danh_muc FROM DANH_MUC WHERE ten_danh_muc='Sữa và sản phẩm từ sữa'").fetchone()[0]
        result=list_catalog_page(c,keyword='sua',ma_danh_muc=dairy,gia_min=10000,gia_max=100000,sort='price_asc')
        products=result['items']
        self.assertTrue(products)
        self.assertTrue(all(p['ma_danh_muc']==dairy and 10000<=p['gia_ban']<=100000 for p in products))
        self.assertEqual([p['gia_ban'] for p in products],sorted(p['gia_ban'] for p in products))
        self.assertEqual(list_catalog_page(c,page=999)['page'],15)
        self.assertTrue(any(p['so_luong_ton']==0 for p in products))
        with self.assertRaises(ValueError): list_catalog_page(c,gia_min=50000,gia_max=1000)
        km=c.execute("INSERT INTO KHUYEN_MAI(ten_km,loai_giam,gia_tri_giam,ngay_bat_dau,ngay_ket_thuc,thang_dot) VALUES('Test','1_tang_1',0,'2026-12-01','2026-12-31',12)").lastrowid
        c.execute("INSERT INTO SP_KHUYEN_MAI(ma_sp,ma_km) VALUES(1,?)",(km,))
        item=list_catalog_page(c)['items'][0]
        self.assertTrue(any(p['ma_km']==km for p in item['khuyen_mai']))
        c.execute("UPDATE KHUYEN_MAI SET ngay_ket_thuc='2026-12-01' WHERE ma_km=?",(km,))
        self.assertFalse(any(p['ma_km']==km for p in list_catalog_page(c)['items'][0]['khuyen_mai']))

if __name__=='__main__':
    unittest.main()
