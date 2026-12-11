
import re
from datetime import datetime
from sqlite3 import IntegrityError

DIEM_MOT_QUA = 10
DON_MOT_DIEM = 10_000


def _cols(conn, table):
    return {row[1] for row in conn.execute(f'PRAGMA table_info({table})')}


def khoi_tao_tich_diem(conn):
    if not _cols(conn, 'KHACH_HANG'):
        raise RuntimeError('Thiếu bảng KHACH_HANG trong CSDL hiện tại.')
    more = {
        'tham_gia_tich_diem': 'INTEGER NOT NULL DEFAULT 0',
        'tham_gia_tu_don': 'INTEGER NOT NULL DEFAULT 0',
        'dong_y_luc': 'TEXT',
        'diem_da_doi': 'INTEGER NOT NULL DEFAULT 0',
        'so_qua_da_doi': 'INTEGER NOT NULL DEFAULT 0',
        'lan_doi_qua_cuoi': 'TEXT',
    }
    cols = _cols(conn, 'KHACH_HANG')
    for name, definition in more.items():
        if name not in cols:
            conn.execute(f'ALTER TABLE KHACH_HANG ADD COLUMN {name} {definition}')


def _phone(value):
    number = re.sub(r'[\s().-]', '', (value or '').strip())
    if number and not re.fullmatch(r'(?:0[35789]\d{8}|\+84[35789]\d{8})', number):
        raise ValueError('Số điện thoại cần là số di động Việt Nam 10 chữ số hoặc dạng +84.')
    if number.startswith('+84'):
        number = '0' + number[3:]
    return number


def _valid_customer(conn, name, phone, address, exclude=None):
    name = (name or '').strip()
    address = (address or '').strip()
    phone = _phone(phone)
    if not 1 <= len(name) <= 80:
        raise ValueError('Tên khách hàng phải có từ 1 đến 80 ký tự.')
    if len(address) > 255:
        raise ValueError('Địa chỉ không được quá 255 ký tự.')
    if phone:
        conflict = conn.execute(
            'SELECT ma_kh FROM KHACH_HANG WHERE so_dien_thoai=? AND (? IS NULL OR ma_kh<>?) LIMIT 1',
            (phone, exclude, exclude)
        ).fetchone()
        if conflict:
            raise ValueError('Số điện thoại đã thuộc một hồ sơ khách hàng khác.')
    return name, phone, address


def _max_order(conn):
    return conn.execute('SELECT COALESCE(MAX(ma_don_hang), 0) FROM DON_HANG').fetchone()[0]


def tao_khach(conn, ten, so_dien_thoai='', dia_chi='', tham_gia=False, dong_y=False):
    ten, phone, address = _valid_customer(conn, ten, so_dien_thoai, dia_chi)
    if tham_gia and not dong_y:
        raise ValueError('Cần ghi nhận khách đồng ý tham gia tích điểm tại quầy.')
    cur = conn.execute('INSERT INTO KHACH_HANG(ho_ten,so_dien_thoai,dia_chi) VALUES(?,?,?)',
                       (ten, phone or None, address))
    ma_kh = cur.lastrowid
    if tham_gia:
        bat_dau_tham_gia(conn, ma_kh)
    return ma_kh


def sua_khach(conn, ma_kh, ten, so_dien_thoai='', dia_chi=''):
    ten, phone, address = _valid_customer(conn, ten, so_dien_thoai, dia_chi, ma_kh)
    cur = conn.execute('UPDATE KHACH_HANG SET ho_ten=?, so_dien_thoai=?, dia_chi=? WHERE ma_kh=?',
                       (ten, phone or None, address, ma_kh))
    if cur.rowcount == 0:
        raise LookupError('Không tìm thấy khách hàng.')


def bat_dau_tham_gia(conn, ma_kh):
    row = conn.execute('SELECT tham_gia_tich_diem FROM KHACH_HANG WHERE ma_kh=?', (ma_kh,)).fetchone()
    if not row:
        raise LookupError('Không tìm thấy khách hàng.')
    if row[0] == 1:
        return False
    
    conn.execute('''UPDATE KHACH_HANG SET tham_gia_tich_diem=1,
        tham_gia_tu_don=?, dong_y_luc=CURRENT_TIMESTAMP, diem_da_doi=0
        WHERE ma_kh=?''', (_max_order(conn), ma_kh))
    return True


def ngung_tham_gia(conn, ma_kh):
    cur = conn.execute('''UPDATE KHACH_HANG SET tham_gia_tich_diem=0,
        tham_gia_tu_don=?, dong_y_luc=NULL, diem_da_doi=0 WHERE ma_kh=?''',
        (_max_order(conn), ma_kh))
    if not cur.rowcount:
        raise LookupError('Không tìm thấy khách hàng.')


def diem_tich_luy(conn, ma_kh, tu_don):
    row = conn.execute('''SELECT COALESCE(SUM(CAST(d.tong_tien / ? AS INTEGER)),0)
        FROM DON_HANG d
        WHERE d.ma_kh=? AND d.ma_don_hang>?
          AND d.trang_thai IN ('da_thanh_toan','da_giao','da_nhan')
          AND EXISTS (SELECT 1 FROM THANH_TOAN tt WHERE tt.ma_don_hang=d.ma_don_hang
                      AND tt.trang_thai='thanh_cong')''',
        (DON_MOT_DIEM, ma_kh, tu_don)).fetchone()
    return int(row[0] or 0)


def thong_tin_tich_diem(conn, ma_kh):
    row = conn.execute('''SELECT ma_kh,ho_ten,tham_gia_tich_diem,tham_gia_tu_don,
        diem_da_doi,so_qua_da_doi,dong_y_luc,lan_doi_qua_cuoi
        FROM KHACH_HANG WHERE ma_kh=?''', (ma_kh,)).fetchone()
    if not row:
        raise LookupError('Không tìm thấy khách hàng.')
    id_, ten, tham_gia, tu_don, da_doi, qua, luc_dong_y, luc_doi_cuoi = row
    total = diem_tich_luy(conn, id_, tu_don) if tham_gia else 0
    remain = max(0, total - int(da_doi or 0))
    progress = min(remain, DIEM_MOT_QUA)
    stage = 'Cây trưởng thành' if progress >= 10 else ('Cây non' if progress >= 5 else ('Mầm cây' if progress else 'Hạt giống'))
    return {'ma_kh': id_, 'ho_ten': ten, 'tham_gia': bool(tham_gia), 'diem_tich_luy': total,
            'diem_da_doi': int(da_doi or 0), 'diem_con_lai': remain,
            'diem_cay': progress, 'giai_doan': stage, 'qua_da_doi': int(qua or 0),
            'dong_y_luc': luc_dong_y, 'lan_doi_qua_cuoi': luc_doi_cuoi}


def doi_qua(conn, ma_kh):
    state = thong_tin_tich_diem(conn, ma_kh)
    if not state['tham_gia']:
        raise ValueError('Khách chưa tham gia tích điểm.')
    if state['diem_con_lai'] < DIEM_MOT_QUA:
        raise ValueError('Chưa đủ 10 điểm để đổi quà.')
    conn.execute('''UPDATE KHACH_HANG SET diem_da_doi=diem_da_doi+?,
        so_qua_da_doi=so_qua_da_doi+1, lan_doi_qua_cuoi=CURRENT_TIMESTAMP
        WHERE ma_kh=?''', (DIEM_MOT_QUA, ma_kh))
    return thong_tin_tich_diem(conn, ma_kh)


def danh_sach_khach(conn, keyword=''):
    search = (keyword or '').strip()[:100]
    cur = conn.execute('''SELECT ma_kh,ho_ten,so_dien_thoai,dia_chi,tham_gia_tich_diem
        FROM KHACH_HANG
        WHERE ?='' OR instr(lower(ho_ten),lower(?))>0
           OR instr(coalesce(so_dien_thoai,''),?)>0 OR CAST(ma_kh AS TEXT)=?
        ORDER BY ma_kh DESC LIMIT 300''', (search, search, search, search.lstrip('#')))
    return [{'ma_kh':r[0],'ho_ten':r[1],'so_dien_thoai':r[2] or '',
             'dia_chi':r[3] or '', 'tham_gia_tich_diem':bool(r[4])} for r in cur.fetchall()]
