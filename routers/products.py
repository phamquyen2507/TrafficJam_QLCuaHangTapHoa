import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field

from database import get_connection
from services.product_service import get_product_by_id, search_products
from services.dang_nhap import check_permission
from services.product_image_service import (
    MAX_IMAGES, cover_images, list_product_images, normalize_image,
    store_image, remove_image_file,
)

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
    mo_ta_chi_tiet: str | None = Field(default=None, max_length=3000)
    quy_cach_dong_goi: str | None = Field(default=None, max_length=200)
    huong_dan_bao_quan: str | None = Field(default=None, max_length=1000)
    thuong_hieu: str | None = Field(default=None, max_length=120)
    thanh_phan: str | None = Field(default=None, max_length=2000)
    xuat_xu: str | None = Field(default=None, max_length=120)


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


PRODUCT_DETAIL_FIELDS = (
    "mo_ta_chi_tiet", "quy_cach_dong_goi", "huong_dan_bao_quan",
    "thuong_hieu", "thanh_phan", "xuat_xu",
)


def product_detail_values(form: ProductInput, existing=None):
    """Giữ thông tin cũ nếu client chưa gửi trường mở rộng khi sửa."""
    values = []
    for field in PRODUCT_DETAIL_FIELDS:
        if existing is not None and field not in form.model_fields_set:
            values.append(existing.get(field))
        else:
            values.append((getattr(form, field) or "").strip() or None)
    return tuple(values)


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
        covers = cover_images(conn)
        return [
            {**item, "ten_danh_muc": categories.get(item["ma_danh_muc"]),
             "anh_dai_dien": covers.get(item["ma_sp"])}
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
        return {**item, "hinh_anh": list_product_images(conn, ma_sp)}


@router.post("/api/products", status_code=201, dependencies=[Depends(require_write)])
def create_product(form: ProductInput):
    with db(write=True) as conn:
        name, cat, unit, price, barcode, status = product_values(form, conn)
        cursor = conn.execute(
            """INSERT INTO SAN_PHAM
               (ten_sp, ma_danh_muc, don_vi_tinh, gia_ban, ma_vach, trang_thai,
                mo_ta_chi_tiet, quy_cach_dong_goi, huong_dan_bao_quan,
                thuong_hieu, thanh_phan, xuat_xu)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (name, cat, unit, price, barcode, status, *product_detail_values(form)),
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
        existing = get_product_by_id(conn, ma_sp)
        if existing is None:
            raise HTTPException(404, "Không tìm thấy sản phẩm.")
        name, cat, unit, price, barcode, status = product_values(form, conn, ma_sp)
        details = product_detail_values(form, existing)
        if (unit != existing['don_vi_tinh'] or (existing['quy_cach_dong_goi'] and details[1] != existing['quy_cach_dong_goi'])) and (
            conn.execute('SELECT 1 FROM TON_KHO WHERE ma_sp=? AND so_luong_ton>0 UNION SELECT 1 FROM CT_DON_HANG WHERE ma_sp=? UNION SELECT 1 FROM CT_PHIEU_NHAP WHERE ma_sp=?',(ma_sp,ma_sp,ma_sp)).fetchone()):
            raise HTTPException(422,'Không đổi đơn vị/quy cách của SKU có tồn hoặc chứng từ. Tạo SKU mới.')
        conn.execute(
            """UPDATE SAN_PHAM
               SET ten_sp = ?, ma_danh_muc = ?, don_vi_tinh = ?,
                   gia_ban = ?, ma_vach = ?, trang_thai = ?,
                   mo_ta_chi_tiet = ?, quy_cach_dong_goi = ?, huong_dan_bao_quan = ?,
                   thuong_hieu = ?, thanh_phan = ?, xuat_xu = ?
               WHERE ma_sp = ?""",
            (name, cat, unit, price, barcode, status,
             *product_detail_values(form, existing), ma_sp),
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
        history = history or conn.execute("SELECT 1 FROM LO_HANG l JOIN LICH_SU_DIEU_CHINH h USING(ma_lo) WHERE l.ma_sp=? LIMIT 1",(ma_sp,)).fetchone() is not None
        if history or (stock is not None and stock[0] > 0):
            conn.execute(
                "UPDATE SAN_PHAM SET trang_thai = 'ngung_ban' WHERE ma_sp = ?", (ma_sp,)
            )
            return {"deleted": False, "trang_thai": "ngung_ban"}
        image_paths = [image["duong_dan"] for image in list_product_images(conn, ma_sp)]
        conn.execute("DELETE FROM TON_KHO WHERE ma_sp = ?", (ma_sp,))
        conn.execute("DELETE FROM SAN_PHAM WHERE ma_sp = ?", (ma_sp,))
    for path in image_paths:
        remove_image_file(path)
    return {"deleted": True}


def require_image_request(request: Request):
    if request.headers.get("x-requested-with") != "XMLHttpRequest":
        raise HTTPException(403, "Yêu cầu thay đổi ảnh không hợp lệ.")


def ensure_product(conn, ma_sp):
    if get_product_by_id(conn, ma_sp) is None:
        raise HTTPException(404, "Không tìm thấy sản phẩm.")


def ensure_image(conn, ma_sp, ma_hinh_anh):
    row = conn.execute(
        "SELECT * FROM HINH_ANH_SP WHERE ma_sp = ? AND ma_hinh_anh = ?",
        (ma_sp, ma_hinh_anh),
    ).fetchone()
    if row is None:
        raise HTTPException(404, "Không tìm thấy ảnh của sản phẩm này.")
    return row


@router.get("/api/products/{ma_sp}/images", dependencies=[Depends(require_read)])
def get_images(ma_sp: int):
    with db() as conn:
        ensure_product(conn, ma_sp)
        return list_product_images(conn, ma_sp)


@router.post("/api/products/{ma_sp}/images", status_code=201,
             dependencies=[Depends(require_write), Depends(require_image_request)])
def upload_images(ma_sp: int, files: list[UploadFile] = File(...)):
    if not files or len(files) > MAX_IMAGES:
        raise HTTPException(422, f"Chọn từ 1 đến {MAX_IMAGES} ảnh.")
    written = []
    try:
        with db() as conn:
            ensure_product(conn, ma_sp)
            if len(list_product_images(conn, ma_sp)) + len(files) > MAX_IMAGES:
                raise HTTPException(422, f"Mỗi sản phẩm có tối đa {MAX_IMAGES} ảnh.")
        normalized = [normalize_image(file.file) for file in files]
        with db(write=True) as conn:
            ensure_product(conn, ma_sp)
            existing = list_product_images(conn, ma_sp)
            if len(existing) + len(files) > MAX_IMAGES:
                raise HTTPException(422, f"Mỗi sản phẩm có tối đa {MAX_IMAGES} ảnh.")
            product = get_product_by_id(conn, ma_sp)
            position = max((i["thu_tu"] for i in existing), default=-1) + 1
            has_cover = any(i["la_anh_dai_dien"] for i in existing)
            for index, data in enumerate(normalized):
                url = store_image(data)
                written.append(url)
                conn.execute(
                    """INSERT INTO HINH_ANH_SP
                       (ma_sp, duong_dan, mo_ta_alt, la_anh_dai_dien, thu_tu)
                       VALUES (?, ?, ?, ?, ?)""",
                    (ma_sp, url, product["ten_sp"], int(not has_cover and index == 0),
                     position + index),
                )
            result = list_product_images(conn, ma_sp)
        return result
    except Exception as exc:
        for path in written:
            remove_image_file(path)
        if isinstance(exc, ValueError):
            raise HTTPException(422, str(exc)) from exc
        if isinstance(exc, RuntimeError):
            raise HTTPException(503, str(exc)) from exc
        raise
    finally:
        for file in files:
            file.file.close()


@router.put("/api/products/{ma_sp}/images/{ma_hinh_anh}/cover",
            dependencies=[Depends(require_write), Depends(require_image_request)])
def set_image_cover(ma_sp: int, ma_hinh_anh: int):
    with db(write=True) as conn:
        ensure_image(conn, ma_sp, ma_hinh_anh)
        conn.execute("UPDATE HINH_ANH_SP SET la_anh_dai_dien = 0 WHERE ma_sp = ?", (ma_sp,))
        conn.execute("UPDATE HINH_ANH_SP SET la_anh_dai_dien = 1 WHERE ma_hinh_anh = ?", (ma_hinh_anh,))
        return list_product_images(conn, ma_sp)


class ImageOrderInput(BaseModel):
    image_ids: list[int] = Field(min_length=1, max_length=MAX_IMAGES)


@router.put("/api/products/{ma_sp}/images/order",
            dependencies=[Depends(require_write), Depends(require_image_request)])
def reorder_images(ma_sp: int, form: ImageOrderInput):
    with db(write=True) as conn:
        ensure_product(conn, ma_sp)
        existing = {image["ma_hinh_anh"] for image in list_product_images(conn, ma_sp)}
        if len(form.image_ids) != len(existing) or set(form.image_ids) != existing:
            raise HTTPException(422, "Danh sách thứ tự ảnh không hợp lệ.")
        for index, image_id in enumerate(form.image_ids):
            conn.execute("UPDATE HINH_ANH_SP SET thu_tu = ? WHERE ma_sp = ? AND ma_hinh_anh = ?",
                         (index, ma_sp, image_id))
        return list_product_images(conn, ma_sp)


@router.delete("/api/products/{ma_sp}/images/{ma_hinh_anh}",
               dependencies=[Depends(require_write), Depends(require_image_request)])
def delete_image(ma_sp: int, ma_hinh_anh: int):
    with db(write=True) as conn:
        image = ensure_image(conn, ma_sp, ma_hinh_anh)
        conn.execute("DELETE FROM HINH_ANH_SP WHERE ma_hinh_anh = ?", (ma_hinh_anh,))
        remaining = list_product_images(conn, ma_sp)
        if remaining and not any(i["la_anh_dai_dien"] for i in remaining):
            conn.execute("UPDATE HINH_ANH_SP SET la_anh_dai_dien = 1 WHERE ma_hinh_anh = ?",
                         (remaining[0]["ma_hinh_anh"],))
        result = list_product_images(conn, ma_sp)
    remove_image_file(image["duong_dan"])
    return result
