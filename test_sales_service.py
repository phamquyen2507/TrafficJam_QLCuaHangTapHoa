import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from services import sales_service

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = ROOT / "database" / "schema.sql"
SAMPLE = ROOT / "database" / "data_mau.sql"


class SalesServiceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp.name) / "test.db"
        self.conn = sqlite3.connect(self.db_path)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.executescript(SCHEMA.read_text(encoding="utf-8"))
        self.conn.executescript(SAMPLE.read_text(encoding="utf-8"))
        # Gia lap khuyen mai 1 dang con hieu luc, khong phu thuoc ngay chay test.
        from datetime import date, timedelta
        today = date.today()
        start = (today - timedelta(days=1)).isoformat() + " 00:00:00"
        end = (today + timedelta(days=10)).isoformat() + " 23:59:59"
        self.conn.execute(
            "UPDATE KHUYEN_MAI SET ngay_bat_dau=?, ngay_ket_thuc=? WHERE ma_km=1",
            (start, end),
        )
        self.conn.commit()

    def tearDown(self):
        self.conn.close()
        self.temp.cleanup()

    def test_search_product_and_stock(self):
        rows = sales_service.get_pos_products(self.conn, "893000000003")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["ma_sp"], 3)
        self.assertEqual(rows[0]["so_luong_ton"], 60)

    def test_cart_preview_with_promotion(self):
        result = sales_service.calculate_cart(
            self.conn,
            [{"ma_sp": 1, "so_luong": 2}, {"ma_sp": 2, "so_luong": 1}],
            ma_km=1,
        )
        self.assertEqual(result["tong_tien_hang"], 82000)
        self.assertEqual(result["tien_giam"], 6400)
        self.assertEqual(result["tong_thanh_toan"], 75600)
        self.assertEqual(result["items"][0]["giam_gia"], 6400)
        self.assertEqual(result["items"][1]["giam_gia"], 0)

    def test_checkout_success_and_stock_decrease(self):
        before = sales_service.get_pos_products(self.conn, "1")[0]["so_luong_ton"]
        self.conn.execute("BEGIN IMMEDIATE")
        result = sales_service.checkout(
            self.conn,
            cart=[{"ma_sp": 1, "so_luong": 1}],
            ma_nv=2,
            ma_kh=1,
            tien_khach_dua=40000,
            phuong_thuc="tien_mat",
        )
        self.conn.commit()
        after = sales_service.get_pos_products(self.conn, "1")[0]["so_luong_ton"]
        self.assertEqual(result["tong_thanh_toan"], 32000)
        self.assertEqual(result["tien_thua"], 8000)
        self.assertEqual(after, before - 1)
        detail = sales_service.get_invoice_detail(self.conn, result["ma_don_hang"])
        self.assertEqual(detail["invoice"]["trang_thai"], "da_thanh_toan")
        self.assertEqual(len(detail["items"]), 1)

    def test_checkout_insufficient_cash_does_not_write(self):
        order_count = self.conn.execute("SELECT COUNT(*) FROM DON_HANG").fetchone()[0]
        stock_before = self.conn.execute("SELECT so_luong_ton FROM TON_KHO WHERE ma_sp=1").fetchone()[0]
        self.conn.execute("BEGIN IMMEDIATE")
        with self.assertRaises(ValueError):
            sales_service.checkout(
                self.conn,
                cart=[{"ma_sp": 1, "so_luong": 1}],
                ma_nv=2,
                tien_khach_dua=1000,
                phuong_thuc="tien_mat",
            )
        self.conn.rollback()
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM DON_HANG").fetchone()[0], order_count)
        self.assertEqual(self.conn.execute("SELECT so_luong_ton FROM TON_KHO WHERE ma_sp=1").fetchone()[0], stock_before)

    def test_checkout_rollback_when_stock_service_fails(self):
        order_count = self.conn.execute("SELECT COUNT(*) FROM DON_HANG").fetchone()[0]
        payment_count = self.conn.execute("SELECT COUNT(*) FROM THANH_TOAN").fetchone()[0]
        stock_before = self.conn.execute("SELECT so_luong_ton FROM TON_KHO WHERE ma_sp=1").fetchone()[0]
        self.conn.execute("BEGIN IMMEDIATE")
        with patch.object(sales_service, "decrease_stock", side_effect=ValueError("test fail")):
            with self.assertRaises(ValueError):
                sales_service.checkout(
                    self.conn,
                    cart=[{"ma_sp": 1, "so_luong": 1}],
                    ma_nv=2,
                    tien_khach_dua=32000,
                    phuong_thuc="tien_mat",
                )
        self.conn.rollback()
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM DON_HANG").fetchone()[0], order_count)
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM THANH_TOAN").fetchone()[0], payment_count)
        self.assertEqual(self.conn.execute("SELECT so_luong_ton FROM TON_KHO WHERE ma_sp=1").fetchone()[0], stock_before)

    def test_sales_summary_counts_paid_orders(self):
        self.conn.execute("BEGIN IMMEDIATE")
        result = sales_service.checkout(
            self.conn,
            cart=[{"ma_sp": 3, "so_luong": 2}],
            ma_nv=2,
            tien_khach_dua=14000,
            phuong_thuc="tien_mat",
        )
        self.conn.commit()
        today = sales_service.date.today().isoformat()
        summary = sales_service.get_sales_summary(self.conn, today, today)
        self.assertEqual(summary["tong_doanh_thu"], result["tong_thanh_toan"])
        self.assertEqual(summary["tong_hoa_don"], 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
