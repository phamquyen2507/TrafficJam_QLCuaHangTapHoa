
from fastapi import APIRouter, Request
from fastapi.templating import Jinja2Templates
from database import get_connection

router = APIRouter()
templates = Jinja2Templates(directory="templates")


@router.get("/admin/ton-kho")
def danh_sach_ton_kho(request: Request):
    conn = get_connection()

    try:
        rows = conn.execute("""
            SELECT
                sp.ma_sp,
                sp.ten_sp,
                dm.ten_danh_muc,
                sp.don_vi_tinh,
                tk.so_luong_ton,
                tk.muc_canh_bao,
                (SELECT group_concat('#'||l.ma_lo||' · '||coalesce(l.han_su_dung,'Chưa ghi hạn')||' × '||l.so_luong_ton,' / ')
                 FROM LO_HANG l
                 WHERE l.ma_sp=sp.ma_sp AND l.so_luong_ton>0) AS lo
            FROM TON_KHO tk
            JOIN SAN_PHAM sp ON tk.ma_sp = sp.ma_sp
            JOIN DANH_MUC dm ON sp.ma_danh_muc = dm.ma_danh_muc
            ORDER BY sp.ma_sp
        """).fetchall()

        san_pham = [dict(row) for row in rows]

    finally:
        conn.close()

    tong_sp = len(san_pham)

    sap_het = sum(
        0 < sp["so_luong_ton"] <= sp["muc_canh_bao"]
        for sp in san_pham
    )

    het_hang = sum(
        sp["so_luong_ton"] == 0
        for sp in san_pham
    )

    return templates.TemplateResponse(
        request=request,
        name="admin/ton_kho.html",
        context={
            "san_pham": san_pham,
            "tong_sp": tong_sp,
            "sap_het": sap_het,
            "het_hang": het_hang
        }
    )
