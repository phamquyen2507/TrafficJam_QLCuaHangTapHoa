import re
import secrets
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

try:
    VN = ZoneInfo("Asia/Ho_Chi_Minh")
except ZoneInfoNotFoundError:
    VN = timezone(timedelta(hours=7))


def today():
    return datetime.now(VN).date()


def khoi_tao_tich_diem(conn):
    conn.execute(
        "UPDATE VI_VOUCHER SET trang_thai='het_han' WHERE trang_thai='chua_dung' AND han<?",
        (str(today()),),
    )


def _phone(value):
    number = re.sub(r"[\s().-]", "", (value or "").strip())
    if number and not re.fullmatch(r"(?:0[35789]\d{8}|\+84[35789]\d{8})", number):
        raise ValueError("Số điện thoại cần là số di động Việt Nam 10 chữ số hoặc dạng +84.")
    if number.startswith("+84"):
        number = "0" + number[3:]
    return number


def _valid_customer(conn, name, phone, address, exclude=None):
    name = (name or "").strip()
    address = (address or "").strip()
    phone = _phone(phone)
    if not 1 <= len(name) <= 80:
        raise ValueError("Tên khách hàng phải có từ 1 đến 80 ký tự.")
    if len(address) > 255:
        raise ValueError("Địa chỉ không được quá 255 ký tự.")
    if phone:
        conflict = conn.execute(
            "SELECT ma_kh FROM KHACH_HANG WHERE so_dien_thoai=? AND (? IS NULL OR ma_kh<>?) LIMIT 1",
            (phone, exclude, exclude),
        ).fetchone()
        if conflict:
            raise ValueError("Số điện thoại đã thuộc một hồ sơ khách hàng khác.")
    return name, phone, address


def _max_order(conn):
    return conn.execute("SELECT COALESCE(MAX(ma_don_hang), 0) FROM DON_HANG").fetchone()[0]


def tao_khach(conn, ten, so_dien_thoai="", dia_chi="", tham_gia=False, dong_y=False):
    ten, phone, address = _valid_customer(conn, ten, so_dien_thoai, dia_chi)
    if tham_gia and not dong_y:
        raise ValueError("Cần ghi nhận khách đồng ý tham gia tích điểm tại quầy.")
    cur = conn.execute(
        "INSERT INTO KHACH_HANG(ho_ten,so_dien_thoai,dia_chi) VALUES(?,?,?)",
        (ten, phone or None, address),
    )
    ma_kh = cur.lastrowid
    if tham_gia:
        bat_dau_tham_gia(conn, ma_kh)
    return ma_kh


def sua_khach(conn, ma_kh, ten, so_dien_thoai="", dia_chi=""):
    ten, phone, address = _valid_customer(conn, ten, so_dien_thoai, dia_chi, ma_kh)
    cur = conn.execute(
        "UPDATE KHACH_HANG SET ho_ten=?, so_dien_thoai=?, dia_chi=? WHERE ma_kh=?",
        (ten, phone or None, address, ma_kh),
    )
    if cur.rowcount == 0:
        raise LookupError("Không tìm thấy khách hàng.")


def bat_dau_tham_gia(conn, ma_kh):
    row = conn.execute("SELECT tham_gia_tich_diem FROM KHACH_HANG WHERE ma_kh=?", (ma_kh,)).fetchone()
    if not row:
        raise LookupError("Không tìm thấy khách hàng.")
    if row[0] == 1:
        return False

    conn.execute(
        """UPDATE KHACH_HANG SET tham_gia_tich_diem=1,
        tham_gia_tu_don=?, dong_y_luc=CURRENT_TIMESTAMP
        WHERE ma_kh=?""",
        (_max_order(conn), ma_kh),
    )
    return True


def ngung_tham_gia(conn, ma_kh):
    cur = conn.execute(
        """UPDATE KHACH_HANG SET tham_gia_tich_diem=0,
        tham_gia_tu_don=?, dong_y_luc=NULL WHERE ma_kh=?""",
        (_max_order(conn), ma_kh),
    )
    if not cur.rowcount:
        raise LookupError("Không tìm thấy khách hàng.")


def danh_sach_khach(conn, keyword=""):
    search = (keyword or "").strip()[:100]
    cur = conn.execute(
        """SELECT ma_kh,ho_ten,so_dien_thoai,dia_chi,tham_gia_tich_diem
        FROM KHACH_HANG
        WHERE ?='' OR instr(lower(ho_ten),lower(?))>0
           OR instr(coalesce(so_dien_thoai,''),?)>0 OR CAST(ma_kh AS TEXT)=?
        ORDER BY ma_kh DESC LIMIT 300""",
        (search, search, search, search.lstrip("#")),
    )
    return [
        {
            "ma_kh": r[0],
            "ho_ten": r[1],
            "so_dien_thoai": r[2] or "",
            "dia_chi": r[3] or "",
            "tham_gia_tich_diem": bool(r[4]),
        }
        for r in cur.fetchall()
    ]


def rows(c, sql, args=()):
    return [dict(r) for r in c.execute(sql, args)]


def credit_order(c, order):
    c.execute(
        """INSERT OR IGNORE INTO SO_DIEM(ma_kh,nguon,cong)
      SELECT d.ma_kh,'Hóa đơn #'||d.ma_don_hang,cast(d.tong_tien/10000 AS INTEGER)
      FROM DON_HANG d JOIN KHACH_HANG k USING(ma_kh)
      WHERE d.ma_don_hang=? AND k.tham_gia_tich_diem=1 AND d.ma_don_hang>k.tham_gia_tu_don
      AND d.trang_thai IN ('da_thanh_toan','da_giao','da_nhan')
      AND EXISTS(SELECT 1 FROM THANH_TOAN t WHERE t.ma_don_hang=d.ma_don_hang AND t.trang_thai='thanh_cong')""",
        (order,),
    )


def thong_tin_tich_diem(c, k):
    customer = c.execute(
        "SELECT ho_ten,tham_gia_tich_diem,dong_y_chinh_sach FROM KHACH_HANG WHERE ma_kh=?", (k,)
    ).fetchone()
    if not customer:
        raise LookupError("Không tìm thấy khách hàng.")
    paid = c.execute(
        """SELECT coalesce(sum(max(0,d.tong_tien-coalesce((SELECT sum(hoan) FROM TSA_WRAPPED_LINE w WHERE w.ma_don_hang=d.ma_don_hang),0))),0)
        FROM DON_HANG d WHERE ma_kh=? AND trang_thai IN ('da_thanh_toan','da_giao','da_nhan')
        AND EXISTS(SELECT 1 FROM THANH_TOAN t WHERE t.ma_don_hang=d.ma_don_hang AND t.trang_thai='thanh_cong')""",
        (k,),
    ).fetchone()[0]
    rank, end = c.execute(
        "SELECT ten_hang,nguong_den_vnd FROM HANG WHERE nguong_tu_vnd<=? ORDER BY thu_tu_hang DESC LIMIT 1",
        (paid,),
    ).fetchone()
    plus, minus = c.execute(
        "SELECT coalesce(sum(cong),0),coalesce(sum(tru),0) FROM SO_DIEM WHERE ma_kh=?", (k,)
    ).fetchone()
    return dict(
        ma_kh=k,
        ho_ten=customer[0],
        tham_gia=bool(customer[1]),
        dong_y=customer[2],
        hang=rank,
        tong=paid,
        thieu=end + 1 - paid if end is not None else 0,
        diem_con_lai=plus - minus,
        diem_tich_luy=plus,
        diem_da_doi=minus,
        lich_su=rows(c, "SELECT * FROM SO_DIEM WHERE ma_kh=? ORDER BY id DESC", (k,)),
    )


def card_state(c, k, day=None):
    d = day or today()
    limit = 2 if d.day == d.month else 1
    used = c.execute(
        "SELECT count(*) FROM RUT_XAM WHERE ma_kh=? AND ngay_rut=?", (k, str(d))
    ).fetchone()[0]
    history = rows(
        c,
        "SELECT ngay_rut,luot_thu,cau_chuc,thuong FROM RUT_XAM WHERE ma_kh=? ORDER BY ngay_rut DESC,luot_thu DESC LIMIT 20",
        (k,),
    )
    return dict(limit=limit, left=max(0, limit - used), history=history, day=str(d), used=used)


def state(c, k):
    d = today()
    conf = dict(c.execute("SELECT * FROM CAU_HINH_DIEM").fetchone())
    last = c.execute(
        "SELECT ngay_diem_danh,streak,diem FROM DIEM_DANH WHERE ma_kh=? ORDER BY ngay_diem_danh DESC LIMIT 1",
        (k,),
    ).fetchone()
    done = bool(last and last[0] == str(d))
    streak = last[1] if last and last[0] >= str(d - timedelta(days=1)) else 0
    award = last[2] if done else conf["b"] + conf["buoc"] * (streak // conf["chu_ky"])
    cards = card_state(c, k, d)
    wallet = rows(c, "SELECT * FROM VI_VOUCHER WHERE ma_kh=? ORDER BY rowid DESC", (k,))
    for v in wallet:
        if v["han"] < str(d) and v["trang_thai"] == "chua_dung":
            v["trang_thai"] = "het_han"
    return dict(
        **thong_tin_tich_diem(c, k),
        config=conf,
        done=done,
        streak=streak,
        award=award,
        limit=cards["limit"],
        left=cards["left"],
        vi=wallet,
        mau=rows(c, "SELECT * FROM MAU_VOUCHER WHERE bat AND diem_can_doi>=?", (conf["toi_thieu"],)),
    )


def issue(c, k, r, d):
    code = secrets.token_hex(8).upper()
    c.execute(
        """INSERT INTO VI_VOUCHER VALUES(?,?,?,?,?,?,?,?,?,?,?,'chua_dung')""",
        (
            code,
            k,
            r.get("id"),
            r.get("diem_can_doi", 0),
            r["loai_giam"],
            r["gia_tri_giam"],
            r["giam_toi_da_vnd"],
            r["don_toi_thieu_vnd"],
            r.get("ap_dung_cung_khuyen_mai_dot", 0),
            "doi_diem" if "id" in r else "xin_xam",
            str(d + timedelta(days=r.get("so_ngay", 30) - 1)),
        ),
    )
    return code


def play(c, k, action, data):
    """Caller holds BEGIN IMMEDIATE until the reward and history are both saved."""
    d = today()
    khoi_tao_tich_diem(c)
    info = state(c, k)
    if not info["dong_y"] or not info["tham_gia"]:
        raise ValueError("Cần đồng ý chính sách quyền riêng tư và tham gia tích điểm trước.")
    if action == "diem-danh":
        if info["done"]:
            raise ValueError("Hôm nay bạn đã điểm danh.")
        n = info["award"]
        c.execute("INSERT INTO DIEM_DANH VALUES(?,?,?,?)", (k, str(d), info["streak"] + 1, n))
        source = f"Điểm danh {d}"
    elif action in ("rut-the", "xin-xam"):
        if not info["left"]:
            raise ValueError("Đã hết lượt hôm nay.")
        turn = info["limit"] - info["left"] + 1
        if (data.get("day") != str(d) or data.get("used") != turn - 1):
            raise ValueError("Lượt rút đã thay đổi. Vui lòng tải lại trang.")
        decks = [row[0] for row in c.execute("SELECT ma_bo_xam FROM BO_XAM")]
        if not decks:
            raise ValueError("Mini game tạm thời chưa sẵn sàng.")
        deck = data.get("deck")
        if deck is None:
            deck = secrets.choice(decks)
        elif type(deck) is not int or deck not in decks:
            raise ValueError("Bộ xăm không hợp lệ.")
        pool = rows(c, "SELECT * FROM QUE_XAM WHERE ma_bo_xam=? ORDER BY ma_que_xam", (deck,))
        if [r["ty_le"] for r in pool] != [3, 7, 10, 20, 60]:
            raise ValueError("Mini game tạm thời chưa sẵn sàng.")
        roll = secrets.randbelow(100)
        for r in pool:
            roll -= r["ty_le"]
            if roll < 0:
                break
        n = r["gia_tri_giam"]
        code = None
        if r["loai_giam"] == "diem":
            reward = f"+{n} điểm = {n}đ"
        else:
            code = issue(c, k, r, d)
            reward = f"Giảm {n}%" + (" cho một món" if n == 100 else "") + " · " + code
        c.execute(
            "INSERT INTO RUT_XAM(ma_kh,ngay_rut,luot_thu,ma_bo_xam,ma_que_xam,cau_chuc,thuong,ma) VALUES(?,?,?,?,?,?,?,?)",
            (k, str(d), turn, r["ma_bo_xam"], r["ma_que_xam"], r["cau_chuc"], reward, code),
        )
        source = f"Rút thẻ {d} · {turn}"
        if not code:
            c.execute("INSERT INTO SO_DIEM(ma_kh,nguon,cong) VALUES(?,?,?)", (k, source, n))
        return f"{reward}. {r['cau_chuc']}"
    elif action == "doi":
        r = next((v for v in info["mau"] if v["id"] == data.get("id")), None)
        if not r or not r["ton"]:
            raise ValueError("Gói đã hết hoặc ngừng áp dụng.")
        if (
            c.execute(
                "SELECT count(*) FROM VI_VOUCHER WHERE ma_kh=? AND mau=?", (k, r["id"])
            ).fetchone()[0]
            >= r["gioi_han"]
        ):
            raise ValueError("Bạn đã hết lượt đổi gói này.")
        version = info["lich_su"][0]["id"] if info["lich_su"] else 0
        if data.get("version") != version:
            raise ValueError("Số dư đã thay đổi. Vui lòng tải lại.")
        if not c.execute(
            """INSERT INTO SO_DIEM(ma_kh,nguon,tru) SELECT ?,?,?
            WHERE (SELECT coalesce(sum(cong-tru),0) FROM SO_DIEM WHERE ma_kh=?)>=?""",
            (k, f"Đổi {r['ten']} · {version}", r["diem_can_doi"], k, r["diem_can_doi"]),
        ).rowcount:
            raise ValueError("Không đủ điểm.")
        c.execute("UPDATE MAU_VOUCHER SET ton=ton-1 WHERE id=?", (r["id"],))
        return "Đã thêm vào ví · " + issue(c, k, r, d)
    else:
        raise ValueError("Thao tác không hợp lệ.")
    c.execute("INSERT INTO SO_DIEM(ma_kh,nguon,cong) VALUES(?,?,?)", (k, source, n))
    return f"+{n} điểm = {n}đ"


def configure(c, action, x):
    if action == "hang":
        start = 0
        if len(x["hang"]) != 4:
            raise ValueError("Cần đủ bốn hạng.")
        for i, (lo, hi) in enumerate(x["hang"], 1):
            if (
                type(lo) != int
                or lo != start
                or (i == 4 and hi is not None)
                or (i < 4 and (type(hi) != int or hi < lo))
            ):
                raise ValueError("Ngưỡng hạng phải liên tục từ 0, không chồng lấn.")
            c.execute(
                "UPDATE HANG SET nguong_tu_vnd=?,nguong_den_vnd=? WHERE thu_tu_hang=?", (lo, hi, i)
            )
            start = (hi or 0) + 1
    elif action == "diem":
        c.execute(
            "UPDATE CAU_HINH_DIEM SET b=?,toi_thieu=?,moc_diem_quy_doi=?,gia_tri_quy_doi_vnd=?",
            (x["b"], x["toi_thieu"], x["moc_diem_quy_doi"], x["gia_tri_quy_doi_vnd"]),
        )
    elif action == "que":
        if x["bo"] not in (1, 2, 3) or [a["ty_le"] for a in x["que"]] != [3, 7, 10, 20, 60]:
            raise ValueError("Tỷ lệ phải đúng 3, 7, 10, 20, 60%.")
        for i, a in enumerate(x["que"], 1):
            if not a["cau_chuc"].strip() or len(a["cau_chuc"]) > 300:
                raise ValueError("Thiếu câu chúc.")
            c.execute(
                "UPDATE QUE_XAM SET cau_chuc=?,giam_toi_da_vnd=?,don_toi_thieu_vnd=? WHERE ma_bo_xam=? AND ma_que_xam=?",
                (a["cau_chuc"].strip(), a["giam_toi_da_vnd"], a["don_toi_thieu_vnd"], x["bo"], i),
            )
    elif action == "mau":
        if not x["ten"].strip() or not 1 <= len(x["ten"]) <= 120:
            raise ValueError("Tên gói phải có từ 1 đến 120 ký tự.")
        if x["diem_can_doi"] < c.execute("SELECT toi_thieu FROM CAU_HINH_DIEM").fetchone()[0]:
            raise ValueError("Chưa đạt mức đổi tối thiểu.")
        if x["loai_giam"] == "tien_co_dinh" and x["diem_can_doi"] != x["gia_tri_giam"]:
            raise ValueError("Gói tiền phải đúng 1 điểm = 1đ.")
        keys = "ten diem_can_doi loai_giam gia_tri_giam don_toi_thieu_vnd giam_toi_da_vnd so_ngay ton gioi_han ap_dung_cung_khuyen_mai_dot bat".split()
        vals = [x[key] for key in keys]
        if x.get("id"):
            c.execute(
                "UPDATE MAU_VOUCHER SET " + ",".join(key + "=?" for key in keys) + " WHERE id=?",
                vals + [x["id"]],
            )
        else:
            c.execute(
                "INSERT INTO MAU_VOUCHER("
                + ",".join(keys)
                + ") VALUES("
                + ",".join("?" * len(keys))
                + ")",
                vals,
            )
    else:
        raise ValueError("Không tìm thấy cấu hình.")
