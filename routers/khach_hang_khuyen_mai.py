import sqlite3
from contextlib import closing
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field

from database import get_connection
from services.khach_hang_khuyen_mai import eligible, save_campaign
from services.khach_hang_tich_diem import (
    bat_dau_tham_gia,
    configure,
    danh_sach_khach,
    ngung_tham_gia,
    rows,
    sua_khach,
    tao_khach,
    thong_tin_tich_diem,
)
from services.phan_quyen_tsa import kiem_tra_quyen

router = APIRouter(prefix="/admin", tags=["Khách hàng và khuyến mãi"])
ROOT = Path(__file__).resolve().parents[1]
templates = Jinja2Templates(directory=str(ROOT / "templates"))


class KhachInput(BaseModel):
    ho_ten: str = Field(min_length=1, max_length=80)
    so_dien_thoai: str = Field(default="", max_length=24)
    dia_chi: str = Field(default="", max_length=255)
    tham_gia_tich_diem: bool = False
    dong_y: bool = False


def _error(exc):
    if isinstance(exc, LookupError):
        return HTTPException(404, str(exc))
    return HTTPException(422, str(exc))


@router.get("/customers")
def customers_page(request: Request):
    with closing(get_connection()) as conn:
        kiem_tra_quyen(request, conn)
    return templates.TemplateResponse(request=request, name="admin/khach_hang.html")


@router.get("/api/customers")
def customers_list(request: Request, keyword: str = ""):
    with closing(get_connection()) as conn:
        kiem_tra_quyen(request, conn)
        return danh_sach_khach(conn, keyword)


@router.post("/api/customers", status_code=201)
def customers_add(request: Request, form: KhachInput):
    with closing(get_connection()) as conn:
        kiem_tra_quyen(request, conn)
        try:
            with conn:
                conn.execute("BEGIN IMMEDIATE")
                ma_kh = tao_khach(
                    conn,
                    form.ho_ten,
                    form.so_dien_thoai,
                    form.dia_chi,
                    form.tham_gia_tich_diem,
                    form.dong_y,
                )
            return {"ma_kh": ma_kh}
        except (ValueError, LookupError, sqlite3.IntegrityError) as exc:
            raise _error(exc) from exc


@router.put("/api/customers/{ma_kh}")
def customers_update(request: Request, ma_kh: int, form: KhachInput):
    with closing(get_connection()) as conn:
        kiem_tra_quyen(request, conn)
        try:
            with conn:
                conn.execute("BEGIN IMMEDIATE")
                sua_khach(conn, ma_kh, form.ho_ten, form.so_dien_thoai, form.dia_chi)
            return {"ok": True}
        except (ValueError, LookupError, sqlite3.IntegrityError) as exc:
            raise _error(exc) from exc


@router.delete("/api/customers/{ma_kh}")
def customers_delete(request: Request, ma_kh: int):

    with closing(get_connection()) as conn:
        kiem_tra_quyen(request, conn, chi_chu=True)
        try:
            with conn:
                conn.execute("BEGIN IMMEDIATE")
                if conn.execute("SELECT 1 FROM DON_HANG WHERE ma_kh=? LIMIT 1", (ma_kh,)).fetchone():
                    raise ValueError("Khách đã có hóa đơn. Không thể xóa vì phải giữ lịch sử giao dịch.")
                row = conn.execute(
                    "SELECT tham_gia_tich_diem,EXISTS(SELECT 1 FROM SO_DIEM s WHERE s.ma_kh=KHACH_HANG.ma_kh) FROM KHACH_HANG WHERE ma_kh=?",
                    (ma_kh,),
                ).fetchone()
                if not row:
                    raise LookupError("Không tìm thấy khách hàng.")
                if row[1]:
                    raise ValueError("Khách đã giao dịch điểm; không thể xóa lịch sử.")
                conn.execute("DELETE FROM KHACH_HANG WHERE ma_kh=?", (ma_kh,))
            return {"ok": True}
        except (ValueError, LookupError, sqlite3.IntegrityError) as exc:
            raise _error(exc) from exc


@router.get("/api/customers/{ma_kh}/loyalty")
def customers_loyalty(request: Request, ma_kh: int):
    with closing(get_connection()) as conn:
        kiem_tra_quyen(request, conn)
        try:
            return thong_tin_tich_diem(conn, ma_kh)
        except LookupError as exc:
            raise _error(exc) from exc


@router.post("/api/customers/{ma_kh}/join")
def customers_join(request: Request, ma_kh: int, form: dict):
    with closing(get_connection()) as conn:
        kiem_tra_quyen(request, conn)
        if form.get("dong_y") is not True:
            raise HTTPException(422, "Cần khách đồng ý tham gia tích điểm trước khi kích hoạt.")
        try:
            with conn:
                conn.execute("BEGIN IMMEDIATE")
                bat_dau_tham_gia(conn, ma_kh)
            return {"ok": True}
        except (ValueError, LookupError) as exc:
            raise _error(exc) from exc


@router.post("/api/customers/{ma_kh}/stop")
def customers_stop(request: Request, ma_kh: int):
    with closing(get_connection()) as conn:
        kiem_tra_quyen(request, conn)
        try:
            with conn:
                conn.execute("BEGIN IMMEDIATE")
                ngung_tham_gia(conn, ma_kh)
            return {"ok": True}
        except LookupError as exc:
            raise _error(exc) from exc


@router.get("/promotions")
def promotions_page(request: Request):
    with closing(get_connection()) as conn:
        kiem_tra_quyen(request, conn, chi_chu=True)
    return templates.TemplateResponse(request=request, name="admin/khuyen_mai.html")


@router.get("/api/promotions")
def campaigns(request: Request):
    with closing(get_connection()) as c:
        kiem_tra_quyen(request, c)
        items = rows(c, "SELECT * FROM KHUYEN_MAI ORDER BY ma_km DESC")
        for item in items:
            item["san_pham"] = [
                r[0]
                for r in c.execute("SELECT ma_sp FROM SP_KHUYEN_MAI WHERE ma_km=?", (item["ma_km"],))
            ]
        return items


@router.get("/api/promotions/products")
def campaign_products(request: Request):
    with closing(get_connection()) as c:
        kiem_tra_quyen(request, c, chi_chu=True)
        return eligible(c)


def write(request, fn):
    with closing(get_connection()) as c, c:
        kiem_tra_quyen(request, c, chi_chu=True)
        c.execute("BEGIN IMMEDIATE")
        try:
            return {"ok": True, "ma_km": fn(c)}
        except (
            ValueError,
            TypeError,
            AttributeError,
            KeyError,
            OverflowError,
            sqlite3.IntegrityError,
            sqlite3.ProgrammingError,
        ) as e:
            raise HTTPException(400, str(e)) from e


@router.post("/api/promotions", status_code=201)
def add_campaign(request: Request, form: dict):
    return write(request, lambda c: save_campaign(c, form))


@router.put("/api/promotions/{key}")
def update_campaign(request: Request, key: int, form: dict):
    return write(request, lambda c: save_campaign(c, form, key))


@router.post("/api/promotions/{key}/stop")
def stop_campaign(request: Request, key: int):
    return write(
        request, lambda c: c.execute("UPDATE KHUYEN_MAI SET bat=0 WHERE ma_km=?", (key,)).rowcount
    )


@router.get("/api/rewards")
def settings(request: Request):
    with closing(get_connection()) as c:
        kiem_tra_quyen(request, c, chi_chu=True)
        return dict(
            diem=rows(c, "SELECT * FROM CAU_HINH_DIEM")[0],
            hang=rows(c, "SELECT * FROM HANG ORDER BY thu_tu_hang"),
            que=rows(c, "SELECT * FROM QUE_XAM ORDER BY ma_bo_xam,ma_que_xam"),
            mau=rows(c, "SELECT * FROM MAU_VOUCHER"),
            log=rows(c, "SELECT * FROM SO_DIEM ORDER BY id DESC LIMIT 300"),
            rut=rows(c, "SELECT * FROM RUT_XAM ORDER BY rowid DESC LIMIT 300"),
        )


@router.post("/api/rewards/{action}")
def save_settings(request: Request, action: str, form: dict):
    return write(request, lambda c: configure(c, action, form))
