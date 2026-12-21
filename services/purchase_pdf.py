from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

def render_purchase_pdf(receipt):
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    font='WarehouseDejaVu'
    pdfmetrics.registerFont(TTFont(font,str(Path(__file__).resolve().parents[1]/'assets/fonts/DejaVuSans.ttf')))
    style=ParagraphStyle('body',fontName=font,fontSize=9,leading=13)
    title=ParagraphStyle('title',fontName=font,fontSize=19,leading=25,alignment=1)
    def p(v):return Paragraph(escape(str(v if v is not None else '—')),style)
    def money(v):return f'{float(v):,.2f}'.replace(',',' ').rstrip('0').rstrip('.')
    buf=BytesIO()
    doc=SimpleDocTemplate(buf,pagesize=A4,rightMargin=32,leftMargin=32,topMargin=34,bottomMargin=34)
    story=[Paragraph('TẠP HÓA TSA – PHIẾU NHẬP HÀNG',title),Spacer(1,12)]
    for key,value in [('Mã phiếu',receipt['ma_phieu_nhap']),('Nhà cung cấp',receipt['ten_ncc']),('Ngày nhập',receipt['ngay_nhap']),('Người lập',receipt['ho_ten']),('Trạng thái','Đã xác nhận' if receipt['trang_thai']=='da_xac_nhan' else 'Phiếu nháp'),('Ghi chú',receipt['ghi_chu'])]:
        story.append(p(f'{key}: {value or "—"}'))
    story.append(Spacer(1,12))
    rows=[[p(x) for x in ['Sản phẩm','SL / ĐVT','NSX','HSD','Đơn giá (đ)','Thành tiền (đ)']]]
    for r in receipt['san_pham']:
        rows.append([p(r['ten_sp']),p(f"{r['so_luong']} {r['don_vi_tinh'] or ''}"),p(r['ngay_san_xuat']),p(r['han_su_dung']),p(money(r['don_gia_nhap'])),p(money(r['thanh_tien']))])
    t=Table(rows,colWidths=[142,62,69,69,92,97],repeatRows=1)
    t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#e3efe7')),('GRID',(0,0),(-1,-1),0.4,colors.grey),('VALIGN',(0,0),(-1,-1),'TOP'),('TOPPADDING',(0,0),(-1,-1),7),('BOTTOMPADDING',(0,0),(-1,-1),7)]))
    story.extend([t,Spacer(1,16),p('Tổng tiền: '+money(receipt['tong_tien'])+' VND'),Spacer(1,32),p('Người giao hàng                         Người nhận hàng                         Người lập phiếu')])
    doc.build(story)
    return buf.getvalue()
