import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field

from database import get_connection
from services.product_service import get_product_by_id, search_products
from services.dang_nhap import check_permission

ROOT = Path(__file__).resolve().parents[1]
templates = Jinja2Templates(directory=str(ROOT / "templates"))
router = APIRouter(prefix="/admin", tags=["Sản phẩm và danh mục"])

def require_read(request: Request):
    with closing(get_connection()) as conn:
        if not check_permission(conn, request.session.get("ma_tai_khoan"), "SAN_PHAM_XEM"):
            raise HTTPException(403, "Bạn không có quyền xem sản phẩm hoặc danh mục.")

def require_write(request: Request):
    with closing(get_connection()) as conn:
        if not check_permission(conn, request.session.get("ma_tai_khoan"), "SAN_PHAM_CAP_NHAT"):
            raise HTTPException(403, "Chỉ chủ cửa hàng được thêm, sửa hoặc xóa sản phẩm và danh mục.")


@contextmanager
def db(*, write=False):

    with closing(get_connection()) as conn, conn:
        if write:
            conn.execute("BEGIN IMMEDIATE")
        yield conn


class CategoryInput(BaseModel):
    ten_danh_muc: str = Field(min_length=1, max_length=100)
    mo_ta: str = Field(default="")


class ProductInput(BaseModel):
    ten_sp: str = Field(min_length=1, max_length=150)
    ma_danh_muc: int = Field(gt=0)
    don_vi_tinh: str = Field(min_length=1, max_length=30)
    gia_ban: int = Field(ge=0)
    ma_vach: str | None = Field(default=None, max_length=50)
    trang_thai: Literal["dang_ban", "ngung_ban"] = "dang_ban"


def text_required(value: str, label: str):
    value = value.strip()
    if not value:
        raise HTTPException(422, f"{label} không được để trống.")
    return value


def category_values(form: CategoryInput, conn, current_id=0):
    name = text_required(form.ten_danh_muc, "Tên danh mục")
    duplicate = conn.execute(
        "SELECT ten_danh_muc FROM DANH_MUC WHERE ma_danh_muc != ?", (current_id,)
    ).fetchall()
    if any(row[0].strip().casefold() == name.casefold() for row in duplicate):
        raise HTTPException(409, "Tên danh mục đã tồn tại.")
    return name, form.mo_ta.strip()


def product_values(form: ProductInput, conn, current_id=0):
    if not conn.execute(
        "SELECT 1 FROM DANH_MUC WHERE ma_danh_muc = ?", (form.ma_danh_muc,)
    ).fetchone():
        raise HTTPException(422, "Danh mục không tồn tại.")
    barcode = (form.ma_vach or "").strip() or None
    if barcode and conn.execute(
        "SELECT 1 FROM SAN_PHAM WHERE ma_vach = ? AND ma_sp != ?",
        (barcode, current_id),
    ).fetchone():
        raise HTTPException(409, "Mã vạch đã thuộc sản phẩm khác.")
    return (
        text_required(form.ten_sp, "Tên sản phẩm"),
        form.ma_danh_muc,
        text_required(form.don_vi_tinh, "Đơn vị tính"),
        form.gia_ban,
        barcode,
        form.trang_thai,
    )


@router.get("/products", include_in_schema=False)
@router.get("/categories", include_in_schema=False)
def product_page(request: Request):
    require_read(request)
    with closing(get_connection()) as conn:
        can_edit = check_permission(conn, request.session.get("ma_tai_khoan"), "SAN_PHAM_CAP_NHAT")
    return templates.TemplateResponse(
        request=request, name="admin/san_pham.html", context={"can_edit": can_edit}
    )


@router.get("/api/categories", dependencies=[Depends(require_read)])
def list_categories():
    with db() as conn:
        return [dict(row) for row in conn.execute(
            "SELECT ma_danh_muc, ten_danh_muc, mo_ta FROM DANH_MUC ORDER BY ten_danh_muc"
        ).fetchall()]


@router.post("/api/categories", status_code=201, dependencies=[Depends(require_write)])
def create_category(form: CategoryInput):
    with db(write=True) as conn:
        values = category_values(form, conn)
        cursor = conn.execute(
            "INSERT INTO DANH_MUC(ten_danh_muc, mo_ta) VALUES (?, ?)", values
        )
        return {"ma_danh_muc": cursor.lastrowid}


@router.put("/api/categories/{ma_danh_muc}", dependencies=[Depends(require_write)])
def edit_category(ma_danh_muc: int, form: CategoryInput):
    with db(write=True) as conn:
        if not conn.execute(
            "SELECT 1 FROM DANH_MUC WHERE ma_danh_muc = ?", (ma_danh_muc,)
        ).fetchone():
            raise HTTPException(404, "Không tìm thấy danh mục.")
        values = category_values(form, conn, ma_danh_muc)
        conn.execute(
            "UPDATE DANH_MUC SET ten_danh_muc = ?, mo_ta = ? WHERE ma_danh_muc = ?",
            (*values, ma_danh_muc),
        )
        return {"ma_danh_muc": ma_danh_muc}


@router.delete("/api/categories/{ma_danh_muc}", dependencies=[Depends(require_write)])
def delete_category(ma_danh_muc: int):
    with db(write=True) as conn:
        if conn.execute(
            "SELECT 1 FROM SAN_PHAM WHERE ma_danh_muc = ?", (ma_danh_muc,)
        ).fetchone():
            raise HTTPException(409, "Danh mục đang có sản phẩm, không thể xóa.")
        try:
            cursor = conn.execute(
                "DELETE FROM DANH_MUC WHERE ma_danh_muc = ?", (ma_danh_muc,)
            )
        except sqlite3.IntegrityError as exc:
            raise HTTPException(409, "Danh mục đang được sử dụng.") from exc
        if cursor.rowcount != 1:
            raise HTTPException(404, "Không tìm thấy danh mục.")
        return {"deleted": True}


@router.get("/api/products", dependencies=[Depends(require_read)])
def list_products(keyword: str = "", ma_danh_muc: int | None = None, trang_thai: str | None = None):
    if trang_thai not in (None, "dang_ban", "ngung_ban"):
        raise HTTPException(422, "Trạng thái sản phẩm không hợp lệ.")
    with db() as conn:
        categories = dict(conn.execute(
            "SELECT ma_danh_muc, ten_danh_muc FROM DANH_MUC"
        ).fetchall())
        return [
            {**item, "ten_danh_muc": categories.get(item["ma_danh_muc"])}
            for item in search_products(conn, keyword)
            if (ma_danh_muc is None or item["ma_danh_muc"] == ma_danh_muc)
            and (trang_thai is None or item["trang_thai"] == trang_thai)
        ]


@router.get("/api/products/{ma_sp}", dependencies=[Depends(require_read)])
def get_product(ma_sp: int):
    with db() as conn:
        item = get_product_by_id(conn, ma_sp)
        if item is None:
            raise HTTPException(404, "Không tìm thấy sản phẩm.")
        return item


@router.post("/api/products", status_code=201, dependencies=[Depends(require_write)])
def create_product(form: ProductInput):
    with db(write=True) as conn:
        name, cat, unit, price, barcode, status = product_values(form, conn)
        cursor = conn.execute(
            """INSERT INTO SAN_PHAM
               (ten_sp, ma_danh_muc, don_vi_tinh, gia_ban, ma_vach, trang_thai)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (name, cat, unit, price, barcode, status),
        )
        ma_sp = cursor.lastrowid
       
        conn.execute(
            """INSERT INTO TON_KHO(ma_sp, so_luong_ton, muc_canh_bao, cap_nhat_luc)
               VALUES (?, 0, 5, CURRENT_TIMESTAMP)""",
            (ma_sp,),
        )
        return get_product_by_id(conn, ma_sp)


@router.put("/api/products/{ma_sp}", dependencies=[Depends(require_write)])
def edit_product(ma_sp: int, form: ProductInput):
    with db(write=True) as conn:
        if get_product_by_id(conn, ma_sp) is None:
            raise HTTPException(404, "Không tìm thấy sản phẩm.")
        name, cat, unit, price, barcode, status = product_values(form, conn, ma_sp)
        conn.execute(
            """UPDATE SAN_PHAM
               SET ten_sp = ?, ma_danh_muc = ?, don_vi_tinh = ?,
                   gia_ban = ?, ma_vach = ?, trang_thai = ?
               WHERE ma_sp = ?""",
            (name, cat, unit, price, barcode, status, ma_sp),
        )
        return get_product_by_id(conn, ma_sp)


@router.delete("/api/products/{ma_sp}", dependencies=[Depends(require_write)])
def delete_product(ma_sp: int):
    with db(write=True) as conn:
        item = get_product_by_id(conn, ma_sp)
        if item is None:
            raise HTTPException(404, "Không tìm thấy sản phẩm.")
        stock = conn.execute(
            "SELECT so_luong_ton FROM TON_KHO WHERE ma_sp = ?", (ma_sp,)
        ).fetchone()
        history = any(conn.execute(
            f"SELECT 1 FROM {table} WHERE ma_sp = ? LIMIT 1", (ma_sp,)
        ).fetchone() for table in (
            "CT_PHIEU_NHAP", "CT_DON_HANG", "CT_KIEM_KHO", "SP_KHUYEN_MAI"
        ))
        if history or (stock is not None and stock[0] > 0):
            conn.execute(
                "UPDATE SAN_PHAM SET trang_thai = 'ngung_ban' WHERE ma_sp = ?", (ma_sp,)
            )
            return {"deleted": False, "trang_thai": "ngung_ban"}
        conn.execute("DELETE FROM TON_KHO WHERE ma_sp = ?", (ma_sp,))
        conn.execute("DELETE FROM SAN_PHAM WHERE ma_sp = ?", (ma_sp,))
        return {"deleted": True}
