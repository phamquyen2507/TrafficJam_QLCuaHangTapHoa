import sqlite3
from contextlib import closing
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field

from database import get_connection
from services.dang_nhap import check_permission, get_current_employee_id
from services.sales_service import (
    calculate_cart,
    checkout,
    get_invoice_detail,
    get_pos_products,
    get_sales_summary,
    list_invoices,
)
from services.tra_khach_tai_quay import TuKhoa, tra_khach_tai_quay

ROOT = Path(__file__).resolve().parents[1]
templates = Jinja2Templates(directory=str(ROOT / "templates"))
router = APIRouter(prefix="/admin", tags=["Bán hàng"])


class CartLine(BaseModel):
    ma_sp: int = Field(gt=0)
    so_luong: int = Field(gt=0)


class CartInput(BaseModel):
    voucher: str | None = Field(None, max_length=64)
    ma_kh: int | None = Field(default=None, gt=0)
    items: list[CartLine]
    ma_km: int | None = Field(default=None, gt=0)


class CheckoutInput(CartInput):
    tien_khach_dua: int | None = Field(default=None, ge=0)
    phuong_thuc: str = "tien_mat"


def _permission(request, conn, permission="HOA_DON_LAP"):
    account_id = request.session.get("ma_tai_khoan")
    if not account_id or not check_permission(conn, account_id, permission):
        raise HTTPException(403, "Bạn không có quyền thực hiện chức năng này.")
    employee_id = get_current_employee_id(conn, account_id)
    return employee_id


@router.get("/sales")
def sales_page(request: Request):
    with closing(get_connection()) as conn:
        _permission(request, conn, "HOA_DON_LAP")
    return templates.TemplateResponse(request=request, name="admin/sales.html")


@router.get("/invoices")
def invoice_page(request: Request):
    with closing(get_connection()) as conn:
        _permission(request, conn, "HOA_DON_LAP")
    return templates.TemplateResponse(request=request, name="admin/invoices.html")


@router.get("/api/sales/products")
def api_products(request: Request, keyword: str = ""):
    with closing(get_connection()) as conn:
        _permission(request, conn, "SAN_PHAM_XEM")
        return get_pos_products(conn, keyword)


@router.post("/api/sales/customers")
def api_customers(request: Request, form: TuKhoa):
    with closing(get_connection()) as conn:
        _permission(request, conn, "KHACH_HANG_XEM")
        return JSONResponse(
            tra_khach_tai_quay(conn, form.keyword), headers={"Cache-Control": "no-store"}
        )


@router.post("/api/sales/cart/preview")
def api_cart_preview(request: Request, form: CartInput):
    with closing(get_connection()) as conn:
        _permission(request, conn, "HOA_DON_LAP")
        try:
            return calculate_cart(
                conn, [item.model_dump() for item in form.items], form.ma_km, form.ma_kh, form.voucher
            )
        except (ValueError, LookupError) as exc:
            raise HTTPException(400, str(exc)) from exc


@router.post("/api/sales/checkout", status_code=201)
def api_checkout(request: Request, form: CheckoutInput):
    with closing(get_connection()) as conn:
        ma_nv = _permission(request, conn, "HOA_DON_LAP")
        if not ma_nv:
            raise HTTPException(400, "Tài khoản chưa liên kết nhân viên. Không thể lập hóa đơn.")
        try:
            conn.execute("BEGIN IMMEDIATE")
            result = checkout(
                conn,
                cart=[item.model_dump() for item in form.items],
                ma_nv=ma_nv,
                ma_kh=form.ma_kh,
                ma_km=form.ma_km,
                voucher=form.voucher,
                tien_khach_dua=form.tien_khach_dua,
                phuong_thuc=form.phuong_thuc,
            )
            conn.commit()
            return result
        except (ValueError, LookupError) as exc:
            conn.rollback()
            raise HTTPException(400, str(exc)) from exc
        except sqlite3.IntegrityError as exc:
            conn.rollback()
            raise HTTPException(409, "Dữ liệu giao dịch không hợp lệ hoặc đã thay đổi.") from exc
        except Exception:
            conn.rollback()
            raise


@router.get("/api/invoices")
def api_invoices(
    request: Request, tu_ngay: str | None = None, den_ngay: str | None = None, keyword: str = ""
):
    with closing(get_connection()) as conn:
        _permission(request, conn, "HOA_DON_LAP")
        return list_invoices(conn, tu_ngay, den_ngay, keyword)


@router.get("/api/invoices/{ma_don_hang}")
def api_invoice_detail(request: Request, ma_don_hang: int):
    with closing(get_connection()) as conn:
        _permission(request, conn, "HOA_DON_LAP")
        result = get_invoice_detail(conn, ma_don_hang)
        if result is None:
            raise HTTPException(404, "Không tìm thấy hóa đơn.")
        return result


@router.get("/api/sales/summary")
def api_sales_summary(request: Request, tu_ngay: str, den_ngay: str):
    with closing(get_connection()) as conn:
        _permission(request, conn, "BAO_CAO_XEM")
        try:
            return get_sales_summary(conn, tu_ngay, den_ngay)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
