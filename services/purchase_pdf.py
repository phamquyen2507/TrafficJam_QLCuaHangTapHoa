"""In phiếu nhập từ dữ liệu server. Không thay đổi phiếu hoặc tồn kho."""
from decimal import Decimal
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape


def money(value):
    """Giữ tối đa 2 chữ số thập phân, theo định dạng tiền Việt Nam."""
    raw = format(Decimal(str(value)).quantize(Decimal("0.01")), ",.2f")
    whole, cents = raw.split(".")
    return whole.replace(",", ".") + ("," + cents.rstrip("0") if cents != "00" else "")


def render_purchase_pdf(receipt):
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, KeepTogether
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont

    font = 'WarehouseDejaVu'
    pdfmetrics.registerFont(TTFont(font, str(Path(__file__).resolve().parents[1] / 'assets/fonts/DejaVuSans.ttf')))
    ink = colors.HexColor('#20352c')
    pale = colors.HexColor('#e9f2eb')
    style = ParagraphStyle('body', fontName=font, fontSize=9, leading=13, textColor=ink)
    right = ParagraphStyle('amount', parent=style, alignment=2, fontSize=8)
    center = ParagraphStyle('center', parent=style, alignment=1)
    title = ParagraphStyle('title', parent=center, fontSize=21, leading=28)
    subtitle = ParagraphStyle('subtitle', parent=center, fontSize=11, leading=16)
    def paragraph(value, current=style):
        return Paragraph(escape(str(value if value not in (None, '') else '—')).replace('\n','<br/>'), current)

    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=30, rightMargin=30,
                            topMargin=36, bottomMargin=42, title=f"Phiếu nhập #{receipt['ma_phieu_nhap']}")
    status = 'Đã xác nhận' if receipt['trang_thai'] == 'da_xac_nhan' else 'Phiếu nháp'
    story = [paragraph('TẠP HÓA TSA', subtitle), paragraph('PHIẾU NHẬP HÀNG', title),
             paragraph(f"#{receipt['ma_phieu_nhap']}  ·  {status}", subtitle), Spacer(1, 12)]
    for key, value in [('Nhà cung cấp', receipt['ten_ncc']), ('Ngày nhập', receipt['ngay_nhap']),
                       ('Người lập', receipt['ho_ten']), ('Ghi chú', receipt['ghi_chu'])]:
        story.append(paragraph(f'{key}: {value or "—"}'))
    story.append(Spacer(1, 12))
    rows = [[paragraph(x, center) for x in ['Sản phẩm', 'SL / ĐVT', 'NSX', 'HSD', 'Đơn giá (đ)', 'Thành tiền (đ)']]]
    for row in receipt['san_pham']:
        rows.append([paragraph(row['ten_sp']), paragraph(f"{row['so_luong']} {row['don_vi_tinh'] or ''}"),
                     paragraph(row.get('ngay_san_xuat')), paragraph(row.get('han_su_dung')),
                     paragraph(money(row['don_gia_nhap']), right), paragraph(money(row['thanh_tien']), right)])
    table = Table(rows, colWidths=[145, 63, 64, 64, 92, 95], repeatRows=1, hAlign='CENTER', splitByRow=1)
    table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), pale), ('GRID', (0,0), (-1,-1), .4, colors.HexColor('#c7d2ca')),
        ('VALIGN', (0,0), (-1,-1), 'TOP'), ('TOPPADDING', (0,0), (-1,-1), 7),
        ('BOTTOMPADDING', (0,0), (-1,-1), 7), ('LEFTPADDING', (0,0), (-1,-1), 4),
        ('RIGHTPADDING', (0,0), (-1,-1), 4),
    ]))
    total_style = ParagraphStyle('total', parent=right, fontSize=12, leading=17)
    signature = Table([[paragraph(x, center) for x in ('Người giao hàng','Người nhận hàng','Người lập phiếu')]],
                      colWidths=[174,174,175])
    story.extend([table, KeepTogether([Spacer(1, 15),
                  paragraph('Tổng tiền: ' + money(receipt['tong_tien']) + ' VND', total_style),
                  Spacer(1, 24), signature, Spacer(1, 48)])])
    def footer(canvas, document):
        canvas.saveState()
        canvas.setFont(font, 8)
        canvas.setFillColor(ink)
        canvas.drawString(36, 22, f"Phiếu nhập #{receipt['ma_phieu_nhap']}")
        canvas.drawRightString(A4[0]-36, 22, f"Trang {document.page}")
        canvas.restoreState()
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return buf.getvalue()
