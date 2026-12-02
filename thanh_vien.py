import hashlib
import re
import secrets
import sqlite3
from contextlib import closing
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates

ROOT = Path(__file__).resolve().parent
TEMPLATES = Jinja2Templates(directory=str(ROOT / "templates"))
POLICY = ROOT / "static/quyen_rieng_tu_khach_hang.html"
VERSION = "KH-2026-12-02.1"
POLICY_ID = VERSION + "/" + hashlib.sha256(POLICY.read_bytes()).hexdigest()
DONG_MOT_DIEM = 10000
DIEM_MOT_QUA = 10
QUA = "một cuốn sổ tay"
SCHEMA = """
CREATE TABLE IF NOT EXISTS TV_CHINH_SACH (
    phien_ban TEXT PRIMARY KEY, noi_dung BLOB NOT NULL
);
CREATE TABLE IF NOT EXISTS TV_THANH_VIEN (
    ma_kh INTEGER PRIMARY KEY REFERENCES KHACH_HANG(ma_kh) ON DELETE CASCADE,
    ten_dang_nhap TEXT NOT NULL UNIQUE COLLATE NOCASE, mat_khau_bam TEXT NOT NULL,
    phien_ban TEXT NOT NULL REFERENCES TV_CHINH_SACH(phien_ban),
    dong_y_luc TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    tham_gia_luc TEXT, tu_sau_don INTEGER
);
CREATE TABLE IF NOT EXISTS TV_QUA (
    ma_kh INTEGER NOT NULL REFERENCES TV_THANH_VIEN(ma_kh) ON DELETE CASCADE,
    dot INTEGER NOT NULL, ma_doi TEXT NOT NULL UNIQUE,
    cap_luc TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, trao_luc TEXT, tai_khoan_trao INTEGER,
    PRIMARY KEY(ma_kh, dot)
);
"""


def khoi_tao_thanh_vien(connect):
    with closing(connect()) as conn, conn:
        conn.executescript(SCHEMA)
        conn.execute("INSERT OR IGNORE INTO TV_CHINH_SACH VALUES (?, ?)", (POLICY_ID, POLICY.read_bytes()))


def tong_diem(conn, ma_kh):
    # EXISTS đếm mỗi đơn đúng một lần dù có nhiều dòng thanh toán.
    return conn.execute("""
        SELECT COALESCE(SUM(CAST(d.tong_tien / ? AS INTEGER)), 0)
        FROM TV_THANH_VIEN t JOIN DON_HANG d ON d.ma_kh = t.ma_kh
        WHERE t.ma_kh = ? AND d.ma_don_hang > t.tu_sau_don AND d.trang_thai = 'da_thanh_toan'
          AND EXISTS (SELECT 1 FROM THANH_TOAN p WHERE p.ma_don_hang = d.ma_don_hang
                      AND p.trang_thai = 'thanh_cong')
        """, (DONG_MOT_DIEM, ma_kh)).fetchone()[0]


def bat_dau_trong_cay(conn, ma_kh):
    conn.execute("""UPDATE TV_THANH_VIEN SET tham_gia_luc = CURRENT_TIMESTAMP,
        tu_sau_don = (SELECT COALESCE(MAX(ma_don_hang), 0) FROM DON_HANG)
        WHERE ma_kh = ? AND tu_sau_don IS NULL""", (ma_kh,))


def trang_thai(conn, ma_kh):
    member = conn.execute("""SELECT k.ho_ten, t.tham_gia_luc, t.dong_y_luc
        FROM TV_THANH_VIEN t JOIN KHACH_HANG k USING(ma_kh) WHERE t.ma_kh=?""", (ma_kh,)).fetchone()
    if not member:
        raise HTTPException(401, "Vui lòng đăng nhập tài khoản khách.")
    total = tong_diem(conn, ma_kh)
    given = conn.execute("SELECT COUNT(*) FROM TV_QUA WHERE ma_kh=? AND trao_luc IS NOT NULL", (ma_kh,)).fetchone()[0]
    remaining = max(0, total - given * DIEM_MOT_QUA)
    progress = min(remaining, DIEM_MOT_QUA)
    pending = conn.execute("SELECT ma_doi FROM TV_QUA WHERE ma_kh=? AND trao_luc IS NULL", (ma_kh,)).fetchone()
    stage, icon = ("Cây trưởng thành", "🌳") if progress >= 10 else (
        ("Cây non", "🌿") if progress >= 5 else (("Mầm cây", "🌱") if progress else ("Hạt giống", "🫘")))
    return dict(ma_kh=ma_kh, ten=member[0], joined=member[1], accepted=member[2], total=total,
                remaining=remaining, progress=progress, stage=stage, icon=icon, given=given,
                code=pending[0] if pending and remaining >= DIEM_MOT_QUA else None)


def router_thanh_vien(connect, hash_password, verify_password, check_permission):
    router = APIRouter()

    def render(request, page, status=200, **context):
        token = request.session.setdefault("tv_csrf", secrets.token_urlsafe(24))
        return TEMPLATES.TemplateResponse(request=request, name="thanh_vien.html",
            context=dict(page=page, csrf=token, policy=POLICY_ID, version=VERSION, gift=QUA, **context),
            status_code=status, headers={"Cache-Control": "no-store"})

    async def checked_form(request):
        form = await request.form()
        token = request.session.get("tv_csrf")
        submitted = str(form.get("csrf", ""))
        if not token or not secrets.compare_digest(token.encode(), submitted.encode()):
            raise HTTPException(403, "Phiên biểu mẫu đã thay đổi. Hãy tải lại trang.")
        return form

    def go(path):
        return RedirectResponse(path, status_code=303)

    def member_id(request):
        uid = request.session.get("tv_ma_kh")
        if not isinstance(uid, int):
            raise HTTPException(401, "Vui lòng đăng nhập tài khoản khách.")
        return uid

    def staff_id(request, conn):
        uid = request.session.get("ma_tai_khoan")
        if not check_permission(conn, uid, "HOA_DON_LAP"):
            raise HTTPException(403, "Chỉ nhân viên có quyền bán hàng được trao quà.")
        return uid

    @router.get("/khach/dang-ky")
    def signup(request: Request):
        return render(request, "signup")

    @router.post("/khach/dang-ky")
    async def register(request: Request):
        f = await checked_form(request)
        if f.get("chinh_sach") != "dong_y" or f.get("phien_ban") != POLICY_ID:
            return render(request, "signup", 400, error="Để tạo tài khoản, hãy đọc và đồng ý với chính sách đang hiển thị.")
        username = str(f.get("ten_dang_nhap", "")).strip()
        name = str(f.get("ho_ten", "")).strip()
        pw = str(f.get("mat_khau", ""))
        if not re.fullmatch(r"[A-Za-z0-9_.-]{3,40}", username) or not 1 <= len(name) <= 80 or not 8 <= len(pw) <= 128:
            return render(request, "signup", 400, error="Kiểm tra lại tên hiển thị, tên đăng nhập và độ dài mật khẩu.")
        digest = hash_password(pw)
        with closing(connect()) as conn:
            try:
                with conn:
                    conn.execute("BEGIN IMMEDIATE")
                    kh = conn.execute("INSERT INTO KHACH_HANG(ho_ten) VALUES (?)", (name,)).lastrowid
                    conn.execute("INSERT INTO TV_THANH_VIEN(ma_kh,ten_dang_nhap,mat_khau_bam,phien_ban) VALUES(?,?,?,?)",
                                 (kh, username, digest, POLICY_ID))
                    if f.get("trong_cay") == "tham_gia":
                        bat_dau_trong_cay(conn, kh)
            except sqlite3.IntegrityError:
                return render(request, "signup", 409, error="Chưa tạo được tài khoản. Vui lòng thử tên đăng nhập khác.")
        request.session.clear()
        request.session["tv_ma_kh"] = kh
        return go("/khach/cay")

    @router.get("/khach/dang-nhap")
    def signin(request: Request):
        return render(request, "signin")

    @router.post("/khach/dang-nhap")
    async def login(request: Request):
        f = await checked_form(request)
        with closing(connect()) as conn:
            row = conn.execute("SELECT ma_kh,mat_khau_bam FROM TV_THANH_VIEN WHERE ten_dang_nhap=?",
                               (str(f.get("ten_dang_nhap", "")).strip(),)).fetchone()
        if not row or not verify_password(str(f.get("mat_khau", "")), row[1]):
            return render(request, "signin", 401, error="Tên đăng nhập hoặc mật khẩu chưa đúng.")
        request.session.clear()
        request.session["tv_ma_kh"] = row[0]
        return go("/khach/cay")

    @router.get("/khach/cay")
    def tree(request: Request):
        if "tv_ma_kh" not in request.session:
            return go("/khach/dang-nhap")
        with closing(connect()) as conn:
            state = trang_thai(conn, member_id(request))
        return render(request, "tree", **state)

    @router.post("/khach/tham-gia")
    async def join(request: Request):
        await checked_form(request)
        with closing(connect()) as conn, conn:
            conn.execute("BEGIN IMMEDIATE")
            bat_dau_trong_cay(conn, member_id(request))
        return go("/khach/cay")

    @router.post("/khach/doi-qua")
    async def claim(request: Request):
        await checked_form(request)
        kh = member_id(request)
        with closing(connect()) as conn, conn:
            conn.execute("BEGIN IMMEDIATE")
            state = trang_thai(conn, kh)
            if state["remaining"] < DIEM_MOT_QUA:
                return render(request, "tree", 409, error="Cây cần đủ 10 điểm để nhận quà.", **state)
            if not state["code"]:
                conn.execute("INSERT INTO TV_QUA(ma_kh,dot,ma_doi) VALUES(?,?,?)",
                             (kh, state["given"] + 1, secrets.token_hex(8).upper()))
        return go("/khach/cay")

    @router.post("/khach/dang-xuat")
    async def signout(request: Request):
        await checked_form(request)
        request.session.clear()
        return go("/khach/dang-nhap")

    @router.get("/admin/qua-thanh-vien")
    def counter(request: Request):
        with closing(connect()) as conn:
            staff_id(request, conn)
        return render(request, "counter")

    @router.post("/admin/qua-thanh-vien")
    async def handover(request: Request):
        f = await checked_form(request)
        code = str(f.get("ma_doi", "")).strip().upper()
        with closing(connect()) as conn, conn:
            conn.execute("BEGIN IMMEDIATE")
            staff = staff_id(request, conn)
            row = conn.execute("SELECT ma_kh, dot FROM TV_QUA WHERE ma_doi=? AND trao_luc IS NULL", (code,)).fetchone()
            if not row or tong_diem(conn, row[0]) < row[1] * DIEM_MOT_QUA:
                return render(request, "counter", 409, error="Mã không hợp lệ, đã sử dụng hoặc hóa đơn không còn đủ điểm.")
            conn.execute("UPDATE TV_QUA SET trao_luc=CURRENT_TIMESTAMP,tai_khoan_trao=? WHERE ma_doi=?", (staff, code))
        return render(request, "counter", message="Đã xác nhận trao một cuốn sổ tay.")
    return router
