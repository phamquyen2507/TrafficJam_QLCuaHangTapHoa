INSERT OR IGNORE INTO VAI_TRO (ma_vai_tro, ten_vai_tro) VALUES
(1, 'Quản trị viên'),
(2, 'Nhân viên');

INSERT OR IGNORE INTO TAI_KHOAN
(ma_tai_khoan, ma_vai_tro, ten_dang_nhap, mat_khau_hash, trang_thai) VALUES
(1, 1, 'admin', 'demo_hash_admin', 'hoat_dong'),
(2, 2, 'nhanvien01', 'demo_hash_nv01', 'hoat_dong');

INSERT OR IGNORE INTO NHAN_VIEN
(ma_nv, ma_tai_khoan, ho_ten, so_dien_thoai, chuc_vu) VALUES
(1, 1, 'Nguyễn Văn An', '0901000001', 'Quản trị viên'),
(2, 2, 'Trần Thị Bình', '0901000002', 'Nhân viên bán hàng');

INSERT OR IGNORE INTO KHACH_HANG
(ma_kh, ma_tai_khoan, ho_ten, so_dien_thoai, dia_chi) VALUES
(1, NULL, 'Lê Minh Châu', '0912000001', 'Quận 5, TP. Hồ Chí Minh'),
(2, NULL, 'Phạm Gia Hân', '0912000002', 'Quận 10, TP. Hồ Chí Minh');

INSERT OR IGNORE INTO NHA_CUNG_CAP
(ma_ncc, ten_ncc, so_dien_thoai, dia_chi) VALUES
(1, 'Công ty TNHH An Tâm', '02830000001', 'Quận 6, TP Ho Chi Minh'),
(2, 'Nhà phân phối Nước giải khát Minh Phát', '02830000002', 'Quận Bình Tân, TP. Hồ Chí Minh');

INSERT OR IGNORE INTO DANH_MUC (ma_danh_muc, ten_danh_muc, mo_ta) VALUES
(1, 'Thực phẩm', 'Mì, gạo, bánh kẹo va thực phẩm đóng gói'),
(2, 'Đồ uống', 'Nước uống và sữa'),
(3, 'Gia dụng', 'Sản phẩm phục vụ sinh hoạt gia đình');

INSERT OR IGNORE INTO SAN_PHAM
(ma_sp, ma_danh_muc, ten_sp, ma_vach, don_vi_tinh, gia_ban, trang_thai) VALUES
(1, 2, 'Sữa tươi hộp 1 lít', '893000000001', 'Hộp', 32000, 'dang_ban'),
(2, 1, 'Bánh quy gói 200g', '893000000002', 'Gói', 18000, 'dang_ban'),
(3, 2, 'Nước suối chai 500ml', '893000000003', 'Chai', 7000, 'dang_ban'),
(4, 1, 'Táo đỏ', '893000000004', 'Kg', 45000, 'dang_ban'),
(5, 3, 'Nước rửa chén 750ml', '893000000005', 'Chai', 28000, 'dang_ban');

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
(1, 1, 48, 48, 'Số lượng trùng khớp'),
(1, 2, 37, 36, 'Thiếu một gói, cần kiểm tra');

INSERT OR IGNORE INTO KHUYEN_MAI
(ma_km, ten_km, loai_giam, gia_tri_giam, ngay_bat_dau, ngay_ket_thuc, thang_dot) VALUES
(1, 'Mua 2 tặng 1 sữa tươi', '2_tang_1', 0, '2026-12-01', '2026-12-31', 12),
(2, 'Mua 1 tặng 1 bánh quy', '1_tang_1', 0, '2026-12-01', '2026-12-31', 12);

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

-- Tồn mẫu là số dư thực tế; tạo lô tồn cũ nếu chưa có lô, không sửa tồn đã có.
INSERT INTO LO_HANG(ma_sp,nguon,so_luong_ton) SELECT t.ma_sp,'ton_cu',t.so_luong_ton FROM TON_KHO t WHERE t.so_luong_ton>0 AND NOT EXISTS(SELECT 1 FROM LO_HANG l WHERE l.ma_sp=t.ma_sp);
