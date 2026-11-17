-- ============================================================
-- DU LIEU MAU CHO 17 BANG
-- Co the chay lai nhieu lan ma khong tao ban ghi trung.
-- Mat khau hash ben duoi chi la DU LIEU MINH HOA, khong dung dang nhap that.
-- ============================================================

INSERT OR IGNORE INTO VAI_TRO (ma_vai_tro, ten_vai_tro) VALUES
(1, 'Quan tri vien'),
(2, 'Nhan vien');

INSERT OR IGNORE INTO TAI_KHOAN
(ma_tai_khoan, ma_vai_tro, ten_dang_nhap, mat_khau_hash, trang_thai) VALUES
(1, 1, 'admin', 'demo_hash_admin', 'hoat_dong'),
(2, 2, 'nhanvien01', 'demo_hash_nv01', 'hoat_dong');

INSERT OR IGNORE INTO NHAN_VIEN
(ma_nv, ma_tai_khoan, ho_ten, so_dien_thoai, chuc_vu) VALUES
(1, 1, 'Nguyen Van An', '0901000001', 'Quan tri vien'),
(2, 2, 'Tran Thi Binh', '0901000002', 'Nhan vien ban hang');

INSERT OR IGNORE INTO KHACH_HANG
(ma_kh, ma_tai_khoan, ho_ten, so_dien_thoai, dia_chi) VALUES
(1, NULL, 'Le Minh Chau', '0912000001', 'Quan 5, TP Ho Chi Minh'),
(2, NULL, 'Pham Gia Han', '0912000002', 'Quan 10, TP Ho Chi Minh');

INSERT OR IGNORE INTO NHA_CUNG_CAP
(ma_ncc, ten_ncc, so_dien_thoai, dia_chi) VALUES
(1, 'Cong ty TNHH Thuc pham An Tam', '02830000001', 'Quan 6, TP Ho Chi Minh'),
(2, 'Nha phan phoi Nuoc giai khat Minh Phat', '02830000002', 'Quan Binh Tan, TP Ho Chi Minh');

INSERT OR IGNORE INTO DANH_MUC (ma_danh_muc, ten_danh_muc, mo_ta) VALUES
(1, 'Thuc pham', 'Mi, gao, banh keo va thuc pham dong goi'),
(2, 'Do uong', 'Nuoc uong va sua'),
(3, 'Gia dung', 'San pham phuc vu sinh hoat gia dinh');

INSERT OR IGNORE INTO SAN_PHAM
(ma_sp, ma_danh_muc, ten_sp, ma_vach, don_vi_tinh, gia_ban, trang_thai) VALUES
(1, 2, 'Sua tuoi hop 1 lit', '893000000001', 'Hop', 32000, 'dang_ban'),
(2, 1, 'Banh quy goi 200g', '893000000002', 'Goi', 18000, 'dang_ban'),
(3, 2, 'Nuoc suoi chai 500ml', '893000000003', 'Chai', 7000, 'dang_ban'),
(4, 1, 'Tao do', '893000000004', 'Kg', 45000, 'dang_ban'),
(5, 3, 'Nuoc rua chen 750ml', '893000000005', 'Chai', 28000, 'dang_ban');

INSERT OR IGNORE INTO TON_KHO (ma_sp, so_luong_ton, muc_canh_bao, cap_nhat_luc) VALUES
(1, 48, 10, '2026-11-17 08:00:00'),
(2, 37, 10, '2026-11-17 08:00:00'),
(3, 60, 15, '2026-11-17 08:00:00'),
(4, 20, 5, '2026-11-17 08:00:00'),
(5, 20, 5, '2026-11-17 08:00:00');

INSERT OR IGNORE INTO PHIEU_NHAP
(ma_phieu_nhap, ma_ncc, ma_nv, ngay_nhap, tong_tien, ghi_chu) VALUES
(1, 1, 2, '2026-11-15 08:30:00', 2520000, 'Nhap hang dau ky'),
(2, 2, 2, '2026-11-16 09:15:00', 560000, 'Nhap nuoc uong va do gia dung');

INSERT OR IGNORE INTO CT_PHIEU_NHAP
(ma_phieu_nhap, ma_sp, so_luong, don_gia_nhap) VALUES
(1, 1, 50, 26000),
(1, 2, 40, 13000),
(1, 4, 20, 35000),
(2, 3, 60, 5000),
(2, 5, 20, 13000);

INSERT OR IGNORE INTO PHIEU_KIEM_KHO
(ma_phieu_kiem, ma_nv, ngay_kiem, ghi_chu) VALUES
(1, 2, '2026-11-17 10:00:00', 'Kiem ke thu mot so mat hang');

INSERT OR IGNORE INTO CT_KIEM_KHO
(ma_phieu_kiem, ma_sp, sl_he_thong, sl_thuc_te, ly_do) VALUES
(1, 1, 48, 48, 'So luong trung khop'),
(1, 2, 37, 36, 'Thieu mot goi, can kiem tra');

INSERT OR IGNORE INTO KHUYEN_MAI
(ma_km, ten_km, loai_giam, gia_tri_giam, ngay_bat_dau, ngay_ket_thuc) VALUES
(1, 'Giam gia sua tuoi', 'phan_tram', 10, '2026-11-01 00:00:00', '2026-11-30 23:59:59'),
(2, 'Uu dai banh quy', 'so_tien', 10000, '2026-11-10 00:00:00', '2026-11-25 23:59:59');

INSERT OR IGNORE INTO SP_KHUYEN_MAI (ma_sp, ma_km) VALUES
(1, 1),
(2, 2);

INSERT OR IGNORE INTO DON_HANG
(ma_don_hang, ma_kh, ma_nv, loai_don, ngay_dat, dia_chi_giao, trang_thai, tong_tien) VALUES
(1, 1, 2, 'tai_quay', '2026-11-17 11:30:00', NULL, 'da_thanh_toan', 108000);

INSERT OR IGNORE INTO CT_DON_HANG
(ma_don_hang, ma_sp, so_luong, don_gia_ban, giam_gia) VALUES
(1, 1, 2, 32000, 0),
(1, 2, 3, 18000, 10000);

INSERT OR IGNORE INTO THANH_TOAN
(ma_thanh_toan, ma_don_hang, phuong_thuc, so_tien, thoi_diem, trang_thai) VALUES
(1, 1, 'tien_mat', 108000, '2026-11-17 11:31:00', 'thanh_cong');
