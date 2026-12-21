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
    yeu_cau_hsd INTEGER NOT NULL DEFAULT 0 CHECK(yeu_cau_hsd IN (0,1)),
    huong_dan_bao_quan TEXT,
    thuong_hieu TEXT,
    thanh_phan TEXT,
    xuat_xu TEXT,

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
    han_su_dung TEXT,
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
    trang_thai TEXT NOT NULL DEFAULT 'nhap',
    ghi_chu TEXT,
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
    gia_tri_giam DECIMAL(12,2) NOT NULL CHECK (gia_tri_giam >= 0),
    ngay_bat_dau DATETIME NOT NULL,
    ngay_ket_thuc DATETIME NOT NULL,
    CHECK (ngay_ket_thuc >= ngay_bat_dau)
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
    tong_tien DECIMAL(14,2) NOT NULL DEFAULT 0 CHECK (tong_tien >= 0),
    FOREIGN KEY (ma_kh) REFERENCES KHACH_HANG(ma_kh)
        ON UPDATE CASCADE ON DELETE SET NULL,
    FOREIGN KEY (ma_nv) REFERENCES NHAN_VIEN(ma_nv)
        ON UPDATE CASCADE ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS CT_DON_HANG (
    ma_don_hang INTEGER NOT NULL,
    ma_sp INTEGER NOT NULL,
    so_luong INTEGER NOT NULL CHECK (so_luong > 0),
    don_gia_ban DECIMAL(12,2) NOT NULL CHECK (don_gia_ban >= 0),
    giam_gia DECIMAL(12,2) NOT NULL DEFAULT 0 CHECK (giam_gia >= 0),
    PRIMARY KEY (ma_don_hang, ma_sp),
    FOREIGN KEY (ma_don_hang) REFERENCES DON_HANG(ma_don_hang)
        ON UPDATE CASCADE ON DELETE CASCADE,
    FOREIGN KEY (ma_sp) REFERENCES SAN_PHAM(ma_sp)
        ON UPDATE CASCADE ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS THANH_TOAN (
    ma_thanh_toan INTEGER PRIMARY KEY AUTOINCREMENT,
    ma_don_hang INTEGER NOT NULL,
    phuong_thuc VARCHAR(30) NOT NULL,
    so_tien DECIMAL(14,2) NOT NULL CHECK (so_tien >= 0),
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
