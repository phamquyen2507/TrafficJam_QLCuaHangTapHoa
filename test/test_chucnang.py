import sqlite3
import unittest
from services.chucnang import summary,record_line,suggest,capacity

def fixture():
    db=sqlite3.connect(':memory:')
    db.executescript("""
    CREATE TABLE DON_HANG(ma_don_hang,ma_kh,trang_thai,loai_don,ngay_dat,hoan_tat_luc,da_giao_luc);
    CREATE TABLE CT_DON_HANG(ma_don_hang,ma_sp,so_luong,don_gia_ban,giam_gia,PRIMARY KEY(ma_don_hang,ma_sp));
    CREATE TABLE SAN_PHAM(ma_sp,ten_sp);
    CREATE TABLE THANH_TOAN(ma_don_hang,trang_thai);
    INSERT INTO SAN_PHAM VALUES(2,'Bánh quy');
    INSERT INTO DON_HANG VALUES(1,3,'da_giao','online','2025-10-01','2025-12-31 17:00:00',NULL),
    (2,3,'da_huy','online','2026-01-01',NULL,NULL),(3,4,'da_nhan','online','2026-01-01',NULL,NULL),
    (4,3,'da_thanh_toan','tai_quay','2026-01-02',NULL,NULL);
    INSERT INTO CT_DON_HANG SELECT ma_don_hang,2,4,20000,8000 FROM DON_HANG;
    INSERT INTO THANH_TOAN VALUES(1,'thanh_cong'),(1,'thanh_cong'),(2,'thanh_cong'),(3,'thanh_cong'),(4,'cho');
    """)
    return db

class QuyenTest(unittest.TestCase):
    def setUp(self):
        self.db=fixture()
        self.addCleanup(self.db.close)

    def test_period(self):
        self.assertEqual(summary(self.db,3,'2025')['n'],0)
        a=summary(self.db,3,'2026-01')
        self.assertEqual((a['n'],a['spent'],a['fav'],a['unknown']),(1,72000,None,1))

    def test_return(self):
        for i in range(2):
            record_line(self.db,1,2,1,18000,3)
        a=summary(self.db,3,'2026')
        self.assertEqual((a['spent'],a['saved'],a['rescue']),(54000,6000,3))
        record_line(self.db,1,2,4,72000,0)
        self.assertEqual(summary(self.db,3,'2026')['n'],0)
        with self.assertRaises(ValueError):
            record_line(self.db,1,2,5,72000,0)

    def test_favourite(self):
        self.db.execute("UPDATE THANH_TOAN SET trang_thai='thanh_cong'")
        self.assertEqual(summary(self.db,3,'2026')['fav'],'Bánh quy')

    def test_budget(self):
        self.assertEqual(capacity('sữa 4 hộp x 180 ml','ml'),720)
        items=[dict(ma_sp=1,ten_sp='Cháo ăn liền 50 g',gia_ban=5000,so_luong_ton=3)]
        self.assertEqual(suggest(items,14999,3,'nhanh'),([],15000))
        self.assertEqual(suggest(items,15000,3,'nhanh')[0][0]['total'],15000)
        self.assertEqual(suggest(items,50000,4,'nhanh'),([],None))

class IntegrationRules(unittest.TestCase):
    def test_above_200_and_isolation(self):
        db=fixture()
        self.addCleanup(db.close)
        for n in range(10,211):
            db.execute("INSERT INTO DON_HANG VALUES(?,3,'da_thanh_toan','tai_quay','2026-02-01',NULL,NULL)",(n,))
            db.execute("INSERT INTO CT_DON_HANG VALUES(?,2,1,1000,0)",(n,))
            db.execute("INSERT INTO THANH_TOAN VALUES(?,'thanh_cong')",(n,))
        self.assertEqual(summary(db,3,'2026-02')['n'],201)
        self.assertEqual(summary(db,4,'2026-02')['n'],0)
        self.assertEqual(summary(db,3,'2026')['spent'],273000)
        self.assertEqual(summary(db,3,'2026')['times'],202)

    def test_badge_and_refund(self):
        db=fixture()
        self.addCleanup(db.close)
        record_line(db,1,2,0,0,3)
        self.assertEqual(summary(db,3,'2026')['badge'],'Người giải cứu')
        record_line(db,1,2,1,18000,2)
        self.assertEqual(summary(db,3,'2026')['badge'],'Tay săn ưu đãi')
        self.assertEqual(summary(db,3,'2026')['saved'],6000)

    def test_pack_rounding_and_alternatives(self):
        goods=[dict(ma_sp=i,ten_sp=name,so_luong_ton=stock,gia_ban=price)
               for i,(name,stock,price) in enumerate([('Bánh quy 90 g',5,9000),('Sữa tươi 1 lít',1,30000),
                         ('Sữa tiệt trùng 180 ml',2,8000),('Sữa tươi 200 ml',0,1000)])]
        out,low=suggest(goods,34000,2,'sang')
        self.assertEqual(low,34000)
        self.assertEqual([r['qty'] for r in out[0]['lines']],[2,2])
        self.assertEqual(len(out[0]['options'][1]),2)
        self.assertFalse(suggest(goods,33999,2,'sang')[0])

class NhuCauTest(unittest.TestCase):
    def setUp(self):
        import json
        from pathlib import Path
        source=Path(__file__).resolve().parents[1]/'script/danh_muc_demo.json'
        rows=json.loads(source.read_text(encoding='utf-8'))['products']
        self.items=[dict(row,ma_sp=i,so_luong_ton=50) for i,row in enumerate(rows,1)]

    def test_coverage(self):
        from services.nhu_cau import KINDS
        out,_=suggest(self.items,10000000,2,'tat-ca')
        self.assertEqual({o['pool'] for o in out},set(KINDS)-{'tat-ca'})
        for o in out:
            self.assertEqual(len(o['lines']),len(set(x['id'] for x in o['lines'])))
            self.assertEqual(o['total'],sum(x['cost'] for x in o['lines']))

    def test_shared(self):
        for kind in ('rua','chuyen','giat','lau'):
            small,_=suggest(self.items,1000000,1,kind)
            large,_=suggest(self.items,1000000,8,kind)
            self.assertTrue(small)
            self.assertEqual(small,large)

    def test_mix(self):
        offers,_=suggest(self.items,1000000,4,'rang')
        self.assertEqual([x['qty'] for x in offers[0]['lines']],[4,1])

    def test_relevance(self):
        from services.chucnang import extras
        offers,_=suggest(self.items,1000000,2,'rua')
        picks=extras(self.items,offers)['rua']
        self.assertTrue(picks)
        self.assertFalse(any('bánh' in p['name'].lower() for p in picks))
