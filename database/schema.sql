-- ============================================================
-- CSDL QUAN LY CUA HANG TAP HOA - PDM VA CAC BANG MO RONG
-- He quan tri: SQLite
-- Luu y: SQLite can bat PRAGMA foreign_keys tren moi ket noi.
-- ============================================================

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS VAI_TRO (
    ma_vai_tro INTEGER PRIMARY KEY AUTOINCREMENT,
    ten_vai_tro VARCHAR(40) NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS TAI_KHOAN (
    ma_tai_khoan INTEGER PRIMARY KEY AUTOINCREMENT,
    ma_vai_tro INTEGER NOT NULL,
    ten_dang_nhap VARCHAR(60) NOT NULL UNIQUE,
    mat_khau_hash VARCHAR(255) NOT NULL,
    trang_thai VARCHAR(20) NOT NULL DEFAULT 'hoat_dong',
    FOREIGN KEY (ma_vai_tro) REFERENCES VAI_TRO(ma_vai_tro)
        ON UPDATE CASCADE ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS NHAN_VIEN (
    ma_nv INTEGER PRIMARY KEY AUTOINCREMENT,
    ma_tai_khoan INTEGER NOT NULL UNIQUE,
    ho_ten VARCHAR(100) NOT NULL,
    so_dien_thoai VARCHAR(15),
    chuc_vu VARCHAR(50),
    FOREIGN KEY (ma_tai_khoan) REFERENCES TAI_KHOAN(ma_tai_khoan)
        ON UPDATE CASCADE ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS KHACH_HANG (
    ma_kh INTEGER PRIMARY KEY AUTOINCREMENT,
    ma_tai_khoan INTEGER UNIQUE,
    ho_ten VARCHAR(100) NOT NULL,
    so_dien_thoai VARCHAR(15),
    dia_chi VARCHAR(255),
    email TEXT,
    dong_y_chinh_sach INTEGER NOT NULL DEFAULT 0 CHECK(dong_y_chinh_sach IN (0,1)),
    thoi_gian_dong_y TEXT,
    tham_gia_tich_diem INTEGER NOT NULL DEFAULT 0,
    tham_gia_tu_don INTEGER NOT NULL DEFAULT 0,
    dong_y_luc TEXT,
    FOREIGN KEY (ma_tai_khoan) REFERENCES TAI_KHOAN(ma_tai_khoan)
        ON UPDATE CASCADE ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS NHA_CUNG_CAP (
    ma_ncc INTEGER PRIMARY KEY AUTOINCREMENT,
    ten_ncc VARCHAR(150) NOT NULL,
    so_dien_thoai VARCHAR(15),
    dia_chi VARCHAR(255),
    email TEXT NOT NULL DEFAULT '',
    ghi_chu TEXT NOT NULL DEFAULT '',
    trang_thai TEXT NOT NULL DEFAULT 'hoat_dong'
);

CREATE TABLE IF NOT EXISTS DANH_MUC (
    ma_danh_muc INTEGER PRIMARY KEY AUTOINCREMENT,
    ten_danh_muc VARCHAR(100) NOT NULL,
    mo_ta TEXT
);

CREATE TABLE IF NOT EXISTS SAN_PHAM (
    ma_sp INTEGER PRIMARY KEY AUTOINCREMENT,
    ma_danh_muc INTEGER NOT NULL,
    ten_sp VARCHAR(150) NOT NULL,
    ma_vach VARCHAR(50) UNIQUE,
    don_vi_tinh VARCHAR(30),
    gia_ban DECIMAL(12,2) NOT NULL DEFAULT 0 CHECK (gia_ban >= 0),
    trang_thai VARCHAR(20) NOT NULL DEFAULT 'dang_ban',

    mo_ta_chi_tiet TEXT,
    quy_cach_dong_goi TEXT,
    huong_dan_bao_quan TEXT,
    thuong_hieu TEXT,
    thanh_phan TEXT,
    xuat_xu TEXT,
    yeu_cau_hsd INTEGER NOT NULL DEFAULT 0,

    FOREIGN KEY (ma_danh_muc) REFERENCES DANH_MUC(ma_danh_muc)
        ON UPDATE CASCADE ON DELETE RESTRICT
);

-- Hinh anh san pham: mot san pham co the co nhieu anh.
CREATE TABLE IF NOT EXISTS HINH_ANH_SP (
    ma_hinh_anh INTEGER PRIMARY KEY AUTOINCREMENT,
    ma_sp INTEGER NOT NULL,
    duong_dan TEXT NOT NULL CHECK (length(trim(duong_dan)) > 0),
    mo_ta_alt TEXT NOT NULL DEFAULT '',
    la_anh_dai_dien INTEGER NOT NULL DEFAULT 0 CHECK (la_anh_dai_dien IN (0, 1)),
    thu_tu INTEGER NOT NULL DEFAULT 0 CHECK (thu_tu >= 0),
    ngay_tao DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    nguon_trang TEXT,
    loai_anh TEXT,
    UNIQUE (ma_sp, duong_dan),
    FOREIGN KEY (ma_sp) REFERENCES SAN_PHAM(ma_sp)
        ON UPDATE CASCADE ON DELETE CASCADE
);

-- Moi san pham co toi da mot anh dai dien.
CREATE UNIQUE INDEX IF NOT EXISTS idx_hinh_anh_sp_dai_dien
    ON HINH_ANH_SP(ma_sp) WHERE la_anh_dai_dien = 1;

CREATE INDEX IF NOT EXISTS idx_hinh_anh_sp_thu_tu
    ON HINH_ANH_SP(ma_sp, thu_tu, ma_hinh_anh);

CREATE TABLE IF NOT EXISTS TON_KHO (
    ma_sp INTEGER PRIMARY KEY,
    so_luong_ton INTEGER NOT NULL DEFAULT 0 CHECK (so_luong_ton >= 0),
    muc_canh_bao INTEGER NOT NULL DEFAULT 5 CHECK (muc_canh_bao >= 0),
    cap_nhat_luc DATETIME,
    FOREIGN KEY (ma_sp) REFERENCES SAN_PHAM(ma_sp)
        ON UPDATE CASCADE ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS PHIEU_NHAP (
    ma_phieu_nhap INTEGER PRIMARY KEY AUTOINCREMENT,
    ma_ncc INTEGER NOT NULL,
    ma_nv INTEGER NOT NULL,
    ngay_nhap DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    tong_tien DECIMAL(14,2) NOT NULL DEFAULT 0 CHECK (tong_tien >= 0),
    ghi_chu TEXT,
    trang_thai TEXT NOT NULL DEFAULT 'nhap',
    FOREIGN KEY (ma_ncc) REFERENCES NHA_CUNG_CAP(ma_ncc)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    FOREIGN KEY (ma_nv) REFERENCES NHAN_VIEN(ma_nv)
        ON UPDATE CASCADE ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS CT_PHIEU_NHAP (
    ma_phieu_nhap INTEGER NOT NULL,
    ma_sp INTEGER NOT NULL,
    so_luong INTEGER NOT NULL CHECK (so_luong > 0),
    don_gia_nhap DECIMAL(12,2) NOT NULL CHECK (don_gia_nhap >= 0),
    ngay_san_xuat TEXT,
    han_su_dung DATE,
    con_lai INTEGER NOT NULL DEFAULT 0 CHECK(con_lai>=0 AND con_lai<=so_luong),
    PRIMARY KEY (ma_phieu_nhap, ma_sp),
    FOREIGN KEY (ma_phieu_nhap) REFERENCES PHIEU_NHAP(ma_phieu_nhap)
        ON UPDATE CASCADE ON DELETE CASCADE,
    FOREIGN KEY (ma_sp) REFERENCES SAN_PHAM(ma_sp)
        ON UPDATE CASCADE ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS PHIEU_KIEM_KHO (
    ma_phieu_kiem INTEGER PRIMARY KEY AUTOINCREMENT,
    ma_nv INTEGER NOT NULL,
    ngay_kiem DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    ghi_chu TEXT,
    trang_thai TEXT NOT NULL DEFAULT 'nhap',
    FOREIGN KEY (ma_nv) REFERENCES NHAN_VIEN(ma_nv)
        ON UPDATE CASCADE ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS CT_KIEM_KHO (
    ma_phieu_kiem INTEGER NOT NULL,
    ma_sp INTEGER NOT NULL,
    sl_he_thong INTEGER NOT NULL CHECK (sl_he_thong >= 0),
    sl_thuc_te INTEGER NOT NULL CHECK (sl_thuc_te >= 0),
    ly_do VARCHAR(255),
    PRIMARY KEY (ma_phieu_kiem, ma_sp),
    FOREIGN KEY (ma_phieu_kiem) REFERENCES PHIEU_KIEM_KHO(ma_phieu_kiem)
        ON UPDATE CASCADE ON DELETE CASCADE,
    FOREIGN KEY (ma_sp) REFERENCES SAN_PHAM(ma_sp)
        ON UPDATE CASCADE ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS KHUYEN_MAI (
    ma_km INTEGER PRIMARY KEY AUTOINCREMENT,
    ten_km VARCHAR(120) NOT NULL,
    loai_giam VARCHAR(20) NOT NULL,
    gia_tri_giam INTEGER NOT NULL CHECK (gia_tri_giam >= 0),
    ngay_bat_dau DATETIME NOT NULL,
    ngay_ket_thuc DATETIME NOT NULL,
    thang_dot INTEGER NOT NULL CHECK(thang_dot IN (1,6,12)),
    bat INTEGER NOT NULL DEFAULT 1 CHECK(bat IN (0,1)),
    CHECK(loai_giam IN ('1_tang_1','2_tang_1') AND gia_tri_giam=0),
    CHECK(date(ngay_bat_dau,'+0 days') IS ngay_bat_dau AND date(ngay_ket_thuc,'+0 days') IS ngay_ket_thuc AND ngay_ket_thuc>=ngay_bat_dau AND substr(ngay_bat_dau,1,7)=substr(ngay_ket_thuc,1,7) AND CAST(substr(ngay_bat_dau,6,2) AS INTEGER)=thang_dot)
);

CREATE TABLE IF NOT EXISTS SP_KHUYEN_MAI (
    ma_sp INTEGER NOT NULL,
    ma_km INTEGER NOT NULL,
    PRIMARY KEY (ma_sp, ma_km),
    FOREIGN KEY (ma_sp) REFERENCES SAN_PHAM(ma_sp)
        ON UPDATE CASCADE ON DELETE CASCADE,
    FOREIGN KEY (ma_km) REFERENCES KHUYEN_MAI(ma_km)
        ON UPDATE CASCADE ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS DON_HANG (
    ma_don_hang INTEGER PRIMARY KEY AUTOINCREMENT,
    ma_kh INTEGER,
    ma_nv INTEGER,
    loai_don VARCHAR(20) NOT NULL DEFAULT 'tai_quay',
    ngay_dat DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    dia_chi_giao VARCHAR(255),
    trang_thai VARCHAR(30) NOT NULL DEFAULT 'cho_thanh_toan',
    tong_tien INTEGER NOT NULL DEFAULT 0 CHECK (tong_tien >= 0),
    ma_voucher_khach_hang TEXT REFERENCES VI_VOUCHER(ma),
    so_tien_giam_voucher INTEGER NOT NULL DEFAULT 0 CHECK(so_tien_giam_voucher>=0),
    ten_nguoi_nhan TEXT,
    so_dien_thoai_giao TEXT,
    xac_nhan_luc TEXT,
    da_giao_luc TEXT,
    hinh_thuc_nhan TEXT NOT NULL DEFAULT 'giao_tan_noi',
    hoan_tat_luc TEXT,
    ly_do_huy TEXT,
    huy_luc TEXT,
    ma_nhom_mua INTEGER,
    FOREIGN KEY (ma_kh) REFERENCES KHACH_HANG(ma_kh)
        ON UPDATE CASCADE ON DELETE SET NULL,
    FOREIGN KEY (ma_nv) REFERENCES NHAN_VIEN(ma_nv)
        ON UPDATE CASCADE ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS CT_DON_HANG (
    ma_don_hang INTEGER NOT NULL,
    ma_sp INTEGER NOT NULL,
    so_luong INTEGER NOT NULL CHECK (so_luong > 0),
    don_gia_ban INTEGER NOT NULL CHECK (don_gia_ban >= 0),
    giam_gia INTEGER NOT NULL DEFAULT 0 CHECK (giam_gia >= 0),
    tang INTEGER NOT NULL DEFAULT 0 CHECK(tang=0 OR (tang=1 AND don_gia_ban=0 AND giam_gia=0)),
    PRIMARY KEY (ma_don_hang, ma_sp,tang),
    FOREIGN KEY (ma_don_hang) REFERENCES DON_HANG(ma_don_hang)
        ON UPDATE CASCADE ON DELETE CASCADE,
    FOREIGN KEY (ma_sp) REFERENCES SAN_PHAM(ma_sp)
        ON UPDATE CASCADE ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS THANH_TOAN (
    ma_thanh_toan INTEGER PRIMARY KEY AUTOINCREMENT,
    ma_don_hang INTEGER NOT NULL,
    phuong_thuc VARCHAR(30) NOT NULL,
    so_tien INTEGER NOT NULL CHECK (so_tien >= 0),
    thoi_diem DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    trang_thai VARCHAR(20) NOT NULL DEFAULT 'thanh_cong',
    FOREIGN KEY (ma_don_hang) REFERENCES DON_HANG(ma_don_hang)
        ON UPDATE CASCADE ON DELETE RESTRICT
);

-- Chi muc ho tro tim kiem va loc du lieu.
CREATE INDEX IF NOT EXISTS idx_san_pham_ten ON SAN_PHAM(ten_sp);
CREATE INDEX IF NOT EXISTS idx_san_pham_ma_vach ON SAN_PHAM(ma_vach);
CREATE INDEX IF NOT EXISTS idx_phieu_nhap_ngay ON PHIEU_NHAP(ngay_nhap);
CREATE INDEX IF NOT EXISTS idx_don_hang_ngay ON DON_HANG(ngay_dat);
CREATE INDEX IF NOT EXISTS idx_don_hang_trang_thai ON DON_HANG(trang_thai);

-- Phan hoi khach hang: danh gia chi sau khi mua, hien thi sau kiem duyet.
CREATE TABLE IF NOT EXISTS DANH_GIA_SP (
    ma_danh_gia INTEGER PRIMARY KEY AUTOINCREMENT,
    ma_sp INTEGER NOT NULL REFERENCES SAN_PHAM(ma_sp) ON DELETE CASCADE,
    ma_kh INTEGER NOT NULL REFERENCES KHACH_HANG(ma_kh) ON DELETE CASCADE,
    ma_don_hang INTEGER NOT NULL REFERENCES DON_HANG(ma_don_hang) ON DELETE CASCADE,
    so_sao INTEGER NOT NULL CHECK (so_sao BETWEEN 1 AND 5),
    binh_luan TEXT NOT NULL CHECK (length(binh_luan) <= 1000),
    trang_thai TEXT NOT NULL DEFAULT 'cho_duyet' CHECK (trang_thai IN ('cho_duyet','hien_thi','an')),
    ngay_tao TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(ma_sp, ma_kh)
);
CREATE INDEX IF NOT EXISTS idx_danh_gia_sp_status ON DANH_GIA_SP(ma_sp,trang_thai);

CREATE TABLE IF NOT EXISTS GOP_Y (
    ma_gop_y INTEGER PRIMARY KEY AUTOINCREMENT,
    ma_kh INTEGER NOT NULL REFERENCES KHACH_HANG(ma_kh) ON DELETE CASCADE,
    chu_de TEXT NOT NULL CHECK (length(trim(chu_de)) BETWEEN 1 AND 120),
    noi_dung TEXT NOT NULL CHECK (length(trim(noi_dung)) BETWEEN 1 AND 2000),
    trang_thai TEXT NOT NULL DEFAULT 'moi' CHECK (trang_thai IN ('moi','dang_xu_ly','da_xu_ly')),
    phan_hoi TEXT NOT NULL DEFAULT '' CHECK (length(phan_hoi) <= 2000),
    ngay_tao TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    ngay_cap_nhat TEXT
);
CREATE INDEX IF NOT EXISTS idx_gop_y_khach ON GOP_Y(ma_kh, ma_gop_y);

CREATE TABLE IF NOT EXISTS TSA_WRAPPED_LINE(
 ma_don_hang INTEGER,ma_sp INTEGER,tra INTEGER,hoan INTEGER,giai_cuu INTEGER,
 tang INTEGER DEFAULT 0 NOT NULL CHECK(tang=0), PRIMARY KEY(ma_don_hang,ma_sp),
 FOREIGN KEY(ma_don_hang,ma_sp,tang) REFERENCES CT_DON_HANG(ma_don_hang,ma_sp,tang) ON DELETE CASCADE);
CREATE TABLE IF NOT EXISTS LUU_CU(id INTEGER PRIMARY KEY, bang TEXT NOT NULL, du_lieu TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS CAU_HINH_DIEM(
 id INTEGER PRIMARY KEY CHECK(id=1), b INTEGER NOT NULL CHECK(b>0),
 moc_diem_quy_doi INTEGER NOT NULL CHECK(moc_diem_quy_doi=10000),
 gia_tri_quy_doi_vnd INTEGER NOT NULL CHECK(gia_tri_quy_doi_vnd=10000),
 toi_thieu INTEGER NOT NULL CHECK(toi_thieu>0),chu_ky INTEGER NOT NULL CHECK(chu_ky=30),buoc INTEGER NOT NULL CHECK(buoc=10)) STRICT;
INSERT OR IGNORE INTO CAU_HINH_DIEM VALUES(1,100,10000,10000,10000,30,10);
CREATE TABLE IF NOT EXISTS HANG(
 thu_tu_hang INTEGER PRIMARY KEY CHECK(thu_tu_hang BETWEEN 1 AND 4), ten_hang TEXT UNIQUE NOT NULL,
 nguong_tu_vnd INTEGER NOT NULL CHECK(nguong_tu_vnd>=0),nguong_den_vnd INTEGER,
 CHECK((thu_tu_hang=4 AND nguong_den_vnd IS NULL) OR (thu_tu_hang<4 AND nguong_den_vnd IS NOT NULL AND nguong_den_vnd>=nguong_tu_vnd))) STRICT;
INSERT OR IGNORE INTO HANG VALUES(1,'Đồng',0,999999),(2,'Bạc',1000000,4999999),(3,'Vàng',5000000,20000000),(4,'Kim cương',20000001,NULL);
CREATE TABLE IF NOT EXISTS SO_DIEM(
 id INTEGER PRIMARY KEY,ma_kh INTEGER NOT NULL REFERENCES KHACH_HANG,nguon TEXT NOT NULL,
 cong INTEGER NOT NULL DEFAULT 0 CHECK(cong>=0),tru INTEGER NOT NULL DEFAULT 0 CHECK(tru>=0),
 luc TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, UNIQUE(ma_kh,nguon),CHECK(cong*tru=0)) STRICT;
CREATE TRIGGER IF NOT EXISTS du_diem BEFORE INSERT ON SO_DIEM
 WHEN NEW.tru>(SELECT coalesce(sum(cong-tru),0) FROM SO_DIEM WHERE ma_kh=NEW.ma_kh)
 BEGIN SELECT RAISE(ABORT,'Không đủ điểm'); END;
CREATE TABLE IF NOT EXISTS DIEM_DANH(
 ma_kh INTEGER NOT NULL REFERENCES KHACH_HANG,ngay_diem_danh DATE NOT NULL,streak INTEGER NOT NULL CHECK(streak>0), diem INTEGER NOT NULL CHECK(diem>0),PRIMARY KEY(ma_kh,ngay_diem_danh));
CREATE TABLE IF NOT EXISTS BO_XAM(ma_bo_xam INTEGER PRIMARY KEY CHECK(ma_bo_xam BETWEEN 1 AND 3),ten TEXT UNIQUE NOT NULL);
INSERT OR IGNORE INTO BO_XAM VALUES(1,'Tài lộc'),(2,'Bình an'),(3,'Niềm vui');
CREATE TABLE IF NOT EXISTS QUE_XAM(
 ma_bo_xam INTEGER NOT NULL REFERENCES BO_XAM,ma_que_xam INTEGER NOT NULL CHECK(ma_que_xam BETWEEN 1 AND 5),
 bac TEXT NOT NULL,cau_chuc TEXT NOT NULL CHECK(length(trim(cau_chuc,char(9)||char(10)||char(13)||' '))>0),
 ty_le INTEGER NOT NULL,loai_giam TEXT NOT NULL,gia_tri_giam INTEGER NOT NULL,
 giam_toi_da_vnd INTEGER NOT NULL DEFAULT 0 CHECK(giam_toi_da_vnd>=0),don_toi_thieu_vnd INTEGER NOT NULL DEFAULT 0 CHECK(don_toi_thieu_vnd>=0),
 PRIMARY KEY(ma_bo_xam,ma_que_xam),
 CHECK((ma_que_xam,ty_le,loai_giam,gia_tri_giam)=(1, 3, 'giam_100_1_mon', 100) OR (ma_que_xam,ty_le,loai_giam,gia_tri_giam)=(2, 7, 'phan_tram', 50) OR (ma_que_xam,ty_le,loai_giam,gia_tri_giam)=(3, 10, 'phan_tram', 20) OR (ma_que_xam,ty_le,loai_giam,gia_tri_giam)=(4, 20, 'diem', 20) OR (ma_que_xam,ty_le,loai_giam,gia_tri_giam)=(5, 60, 'diem', 10))) STRICT;
CREATE TABLE IF NOT EXISTS MAU_VOUCHER(
 id INTEGER PRIMARY KEY,ten TEXT NOT NULL CHECK(trim(ten)<>''),diem_can_doi INTEGER NOT NULL CHECK(diem_can_doi>0),
 loai_giam TEXT NOT NULL,gia_tri_giam INTEGER NOT NULL CHECK(gia_tri_giam>0),
 don_toi_thieu_vnd INTEGER NOT NULL DEFAULT 0 CHECK(don_toi_thieu_vnd>=0),giam_toi_da_vnd INTEGER NOT NULL DEFAULT 0 CHECK(giam_toi_da_vnd>=0),
 so_ngay INTEGER NOT NULL DEFAULT 30 CHECK(so_ngay BETWEEN 1 AND 3650),ton INTEGER NOT NULL DEFAULT 100 CHECK(ton>=0),
 gioi_han INTEGER NOT NULL DEFAULT 10 CHECK(gioi_han>0),ap_dung_cung_khuyen_mai_dot INTEGER NOT NULL DEFAULT 0 CHECK(ap_dung_cung_khuyen_mai_dot IN (0,1)),
 bat INTEGER NOT NULL DEFAULT 1 CHECK(bat IN (0,1)),
 CHECK((loai_giam='tien_co_dinh' AND gia_tri_giam=diem_can_doi AND giam_toi_da_vnd=0) OR (loai_giam='phan_tram' AND gia_tri_giam<=100) OR (loai_giam='giam_100_1_mon' AND gia_tri_giam=100))) STRICT;
CREATE TABLE IF NOT EXISTS VI_VOUCHER(
 ma TEXT PRIMARY KEY,ma_kh INTEGER NOT NULL REFERENCES KHACH_HANG,mau INTEGER REFERENCES MAU_VOUCHER,
 diem_da_doi INTEGER NOT NULL CHECK(diem_da_doi>=0),loai_giam TEXT NOT NULL CHECK(loai_giam IN ('tien_co_dinh','phan_tram','giam_100_1_mon')),
 gia_tri_giam INTEGER NOT NULL CHECK(gia_tri_giam>0),giam_toi_da_vnd INTEGER NOT NULL CHECK(giam_toi_da_vnd>=0),don_toi_thieu_vnd INTEGER NOT NULL CHECK(don_toi_thieu_vnd>=0),
 ap_dung_cung_khuyen_mai_dot INTEGER NOT NULL CHECK(ap_dung_cung_khuyen_mai_dot IN (0,1)),
 nguon_phat TEXT NOT NULL CHECK(nguon_phat IN ('doi_diem','xin_xam')),han TEXT NOT NULL,
 trang_thai TEXT NOT NULL DEFAULT 'chua_dung' CHECK(trang_thai IN ('chua_dung','da_dung','het_han'))) STRICT;
CREATE TABLE IF NOT EXISTS RUT_XAM(
 ma_kh INTEGER NOT NULL REFERENCES KHACH_HANG,ngay_rut DATE NOT NULL,luot_thu INTEGER NOT NULL CHECK(luot_thu=1 OR (luot_thu=2 AND substr(ngay_rut,6,2)=substr(ngay_rut,9,2))),
 ma_bo_xam INTEGER NOT NULL,ma_que_xam INTEGER NOT NULL,luc TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,cau_chuc TEXT NOT NULL,thuong TEXT NOT NULL,ma TEXT REFERENCES VI_VOUCHER,
 PRIMARY KEY(ma_kh,ngay_rut,luot_thu),FOREIGN KEY(ma_bo_xam,ma_que_xam) REFERENCES QUE_XAM);
INSERT OR IGNORE INTO QUE_XAM VALUES(1,1,'Thượng thượng','Chúc bạn mua sắm tiết kiệm, đón một ngày thật may mắn!',3,'giam_100_1_mon',100,0,0);
INSERT OR IGNORE INTO QUE_XAM VALUES(1,2,'Thượng cát','Chúc bạn mua sắm tiết kiệm, gặp nhiều điều tốt lành!',7,'phan_tram',50,0,0);
INSERT OR IGNORE INTO QUE_XAM VALUES(1,3,'Thượng bình','Chúc bạn mua sắm tiết kiệm, tìm thấy món yêu thích!',10,'phan_tram',20,0,0);
INSERT OR IGNORE INTO QUE_XAM VALUES(1,4,'Trung cát','Chúc bạn mua sắm tiết kiệm, chia sẻ niềm vui cùng bạn bè!',20,'diem',20,0,0);
INSERT OR IGNORE INTO QUE_XAM VALUES(1,5,'Trung bình','Chúc bạn mua sắm tiết kiệm, tận hưởng trọn vẹn hôm nay!',60,'diem',10,0,0);
INSERT OR IGNORE INTO QUE_XAM VALUES(2,1,'Thượng thượng','Chúc gia đình bạn bình an, đón một ngày thật may mắn!',3,'giam_100_1_mon',100,0,0);
INSERT OR IGNORE INTO QUE_XAM VALUES(2,2,'Thượng cát','Chúc gia đình bạn bình an, gặp nhiều điều tốt lành!',7,'phan_tram',50,0,0);
INSERT OR IGNORE INTO QUE_XAM VALUES(2,3,'Thượng bình','Chúc gia đình bạn bình an, tìm thấy món yêu thích!',10,'phan_tram',20,0,0);
INSERT OR IGNORE INTO QUE_XAM VALUES(2,4,'Trung cát','Chúc gia đình bạn bình an, chia sẻ niềm vui cùng bạn bè!',20,'diem',20,0,0);
INSERT OR IGNORE INTO QUE_XAM VALUES(2,5,'Trung bình','Chúc gia đình bạn bình an, tận hưởng trọn vẹn hôm nay!',60,'diem',10,0,0);
INSERT OR IGNORE INTO QUE_XAM VALUES(3,1,'Thượng thượng','Chúc bạn luôn vui vẻ, đón một ngày thật may mắn!',3,'giam_100_1_mon',100,0,0);
INSERT OR IGNORE INTO QUE_XAM VALUES(3,2,'Thượng cát','Chúc bạn luôn vui vẻ, gặp nhiều điều tốt lành!',7,'phan_tram',50,0,0);
INSERT OR IGNORE INTO QUE_XAM VALUES(3,3,'Thượng bình','Chúc bạn luôn vui vẻ, tìm thấy món yêu thích!',10,'phan_tram',20,0,0);
INSERT OR IGNORE INTO QUE_XAM VALUES(3,4,'Trung cát','Chúc bạn luôn vui vẻ, chia sẻ niềm vui cùng bạn bè!',20,'diem',20,0,0);
INSERT OR IGNORE INTO QUE_XAM VALUES(3,5,'Trung bình','Chúc bạn luôn vui vẻ, tận hưởng trọn vẹn hôm nay!',60,'diem',10,0,0);
INSERT OR IGNORE INTO MAU_VOUCHER(id,ten,diem_can_doi,loai_giam,gia_tri_giam) VALUES(1,'Giảm 10,000đ',10000,'tien_co_dinh',10000);
INSERT OR IGNORE INTO MAU_VOUCHER(id,ten,diem_can_doi,loai_giam,gia_tri_giam) VALUES(2,'Giảm 20,000đ',20000,'tien_co_dinh',20000);
INSERT OR IGNORE INTO MAU_VOUCHER(id,ten,diem_can_doi,loai_giam,gia_tri_giam) VALUES(3,'Giảm 50,000đ',50000,'tien_co_dinh',50000);
INSERT OR IGNORE INTO MAU_VOUCHER(id,ten,diem_can_doi,loai_giam,gia_tri_giam) VALUES(4,'Giảm 100,000đ',100000,'tien_co_dinh',100000);

CREATE INDEX IF NOT EXISTS idx_vi_khach ON VI_VOUCHER(ma_kh,trang_thai,han);
CREATE INDEX IF NOT EXISTS idx_don_khach ON DON_HANG(ma_kh,trang_thai);
CREATE INDEX IF NOT EXISTS idx_tt_don ON THANH_TOAN(ma_don_hang,trang_thai);
CREATE INDEX IF NOT EXISTS idx_ct_nhap_sp ON CT_PHIEU_NHAP(ma_sp);

-- NGOC: batch stock, allocation, disposal and audit.
CREATE TABLE IF NOT EXISTS LO_HANG (
 ma_lo INTEGER PRIMARY KEY AUTOINCREMENT,
 ma_sp INTEGER NOT NULL REFERENCES SAN_PHAM(ma_sp) ON DELETE CASCADE,
 ma_phieu_nhap INTEGER REFERENCES PHIEU_NHAP(ma_phieu_nhap),
 ngay_san_xuat TEXT, han_su_dung TEXT,
 nguon TEXT NOT NULL DEFAULT 'nhap',
 so_luong_ton INTEGER NOT NULL CHECK(so_luong_ton>=0),
 UNIQUE(ma_phieu_nhap,ma_sp)
);
CREATE INDEX IF NOT EXISTS idx_lo_sp ON LO_HANG(ma_sp,han_su_dung);
CREATE UNIQUE INDEX IF NOT EXISTS idx_lo_cu ON LO_HANG(ma_sp) WHERE nguon='ton_cu';
CREATE TABLE IF NOT EXISTS XUAT_LO (
 ma_don INTEGER NOT NULL REFERENCES DON_HANG(ma_don_hang),
 ma_lo INTEGER NOT NULL REFERENCES LO_HANG(ma_lo),
 so_luong INTEGER NOT NULL CHECK(so_luong>0),
 da_hoan INTEGER NOT NULL DEFAULT 0 CHECK(da_hoan IN (0,1)),
 PRIMARY KEY(ma_don,ma_lo)
);
CREATE TABLE IF NOT EXISTS HUY_HANG (
 ma_huy INTEGER PRIMARY KEY AUTOINCREMENT,
 ma_lo INTEGER NOT NULL REFERENCES LO_HANG(ma_lo),
 so_luong INTEGER NOT NULL CHECK(so_luong>0),
 ly_do TEXT NOT NULL,
 trang_thai TEXT NOT NULL DEFAULT 'cho_huy',
 ma_nv INTEGER NOT NULL REFERENCES NHAN_VIEN(ma_nv),
 ngay_tao TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 ma_nv_xac_nhan INTEGER REFERENCES NHAN_VIEN(ma_nv),
 ngay_huy TEXT
);
CREATE TABLE IF NOT EXISTS LICH_SU_DIEU_CHINH (
 ma_lich_su INTEGER PRIMARY KEY AUTOINCREMENT,
 ma_lo INTEGER NOT NULL REFERENCES LO_HANG(ma_lo),
 ma_nv INTEGER REFERENCES NHAN_VIEN(ma_nv),
 truoc INTEGER NOT NULL, sau INTEGER NOT NULL,
 ly_do TEXT NOT NULL, tham_chieu TEXT NOT NULL,
 thoi_diem TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS CT_KIEM_LO (
 ma_phieu_kiem INTEGER NOT NULL REFERENCES PHIEU_KIEM_KHO(ma_phieu_kiem),
 ma_lo INTEGER NOT NULL REFERENCES LO_HANG(ma_lo),
 sl_he_thong INTEGER NOT NULL CHECK(sl_he_thong>=0),
 sl_thuc_te INTEGER NOT NULL CHECK(sl_thuc_te>=0),
 ly_do TEXT NOT NULL,
 PRIMARY KEY(ma_phieu_kiem,ma_lo)
);

CREATE TABLE IF NOT EXISTS NHOM_MUA_CHUNG (
        ma_nhom INTEGER PRIMARY KEY AUTOINCREMENT, ma_sp INTEGER NOT NULL, ma_chu_nhom INTEGER NOT NULL,
        ma_moi TEXT NOT NULL UNIQUE, so_thanh_vien_toi_thieu INTEGER NOT NULL CHECK(so_thanh_vien_toi_thieu BETWEEN 2 AND 50),
        giam_gia_pct REAL NOT NULL CHECK(giam_gia_pct BETWEEN 0 AND 50),
        han_tham_gia TEXT NOT NULL, trang_thai TEXT NOT NULL DEFAULT 'dang_mo',
        gia_chot INTEGER CHECK(gia_chot>=0),
        tao_luc TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(ma_sp) REFERENCES SAN_PHAM(ma_sp), FOREIGN KEY(ma_chu_nhom) REFERENCES KHACH_HANG(ma_kh)
    );

CREATE TABLE IF NOT EXISTS THANH_VIEN_NHOM_MUA (
        ma_nhom INTEGER NOT NULL, ma_kh INTEGER NOT NULL, tham_gia_luc TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        PRIMARY KEY(ma_nhom, ma_kh), FOREIGN KEY(ma_nhom) REFERENCES NHOM_MUA_CHUNG(ma_nhom) ON DELETE CASCADE,
        FOREIGN KEY(ma_kh) REFERENCES KHACH_HANG(ma_kh) ON DELETE CASCADE
    );
CREATE INDEX IF NOT EXISTS idx_nhom_mua_han ON NHOM_MUA_CHUNG(trang_thai, han_tham_gia);
