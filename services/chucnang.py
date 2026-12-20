
import math
import unicodedata
import re
from collections import Counter
from services.nhu_cau import BUNDLES, GROUPS, KINDS, FAMILIES



RECIPES = [
    ('sang','Bánh quy và sữa', 'Dùng bánh cùng sữa, chia đều cho từng người.',
     [('bánh quy', 50,'g'),('sữa tươi|sữa tiệt trùng',180,'ml')]),
    ('sang','Yến mạch sữa nóng','Nấu yến mạch với sữa theo hướng dẫn trên bao bì.',
     [('yến mạch cán',40,'g'),('sữa tươi|sữa tiệt trùng',200,'ml')]),
    ('nhanh','Mì và nước uống','Chế biến mì theo hướng dẫn trên gói. Nước uống tính riêng.',
     [('mì chay|mì ly|mì hảo hảo|mì xào chay',1,'phần'),('nước suối|nước khoáng|nước tinh khiết|nước cam|nước táo',400,'ml')]),
    ('nhanh','Cháo ăn liền','Pha từng phần với lượng nước nóng ghi trên bao bì.',
     [('cháo ăn liền|cháo chay',1,'phần')]),
    ('phim','Snack và nước','Chia snack vào bát nhỏ, dùng cùng nước uống.',
     [('bánh snack|snack',50,'g'),('nước suối|nước khoáng|nước cam|soda|nước có ga',300,'ml')]),
    ('phim','Bánh quy xem phim','Chia bánh theo số người, dùng cùng nước mát.',
     [('bánh quy',60,'g'),('nước suối|nước khoáng|nước tinh khiết|nước cam|nước táo',300,'ml')]),
    ('sang','Cà phê sữa','Pha cà phê theo hướng dẫn rồi thêm sữa đặc.',
     [('cà phê rang xay',20,'g'),('sữa đặc',25,'g')])
]
DRINK='nước suối|nước khoáng|nước tinh khiết|nước cam|nước táo|nước ép|trà chanh|trà xanh|soda|nước có ga|nước dừa'
SNACK='bánh snack|snack|bánh gạo|bánh cracker|bánh wafer|bánh quy|bánh bông lan'
MILK='sữa tươi|sữa tiệt trùng'
SWEET='kẹo dẻo|sô cô la|kẹo đậu phộng'
NOODLE='mì chay|mì ly|mì hảo hảo|mì xào chay|cháo ăn liền|cháo chay'
RECIPES += [
 ('hoc','Nghỉ giữa giờ','Chia bánh theo phần để dùng trong giờ giải lao.',[(SNACK,45,'g'),(DRINK,300,'ml')]),
 ('hoc','Góc học tập','Mỗi người một phần ăn nhanh và một ly sữa.',[(NOODLE,1,'phần'),(MILK,180,'ml')]),
 ('choi','Dã ngoại gọn nhẹ','Mang theo nước và chia hai loại đồ ăn nhẹ.',[(DRINK,500,'ml'),(SNACK,50,'g'),(SWEET,20,'g')]),
 ('choi','Đường dài','Dành một phần ăn nhanh, một phần bánh và nước cho mỗi người.',[(NOODLE,1,'phần'),(SNACK,45,'g'),(DRINK,400,'ml')]),
 ('tiec','Tiệc ngọt','Dùng bánh và kẹo chung với nước trái cây.',[(SNACK,75,'g'),(SWEET,30,'g'),('nước cam|nước táo|nước ép|soda',300,'ml')]),
 ('tiec','Chia vui cùng bạn','Hai loại bánh để cả nhóm cùng thử.',[('bánh quy|bánh wafer',45,'g'),('bánh snack|bánh gạo|snack',45,'g'),(DRINK,300,'ml')]),
 ('nha','Góc bếp nhỏ','Gạo, dầu ăn và nước tương cho căn bếp. Tính tiền cả gói.',[('gạo tẻ|gạo thơm',100,'g'),('dầu ăn',10,'ml'),('nước tương',10,'ml')]),
 ('nha','Tiếp tế phòng trọ','Dự trữ hai phần ăn nhanh và sữa cho mỗi người.',[(NOODLE,2,'phần'),(MILK,360,'ml')])
]

RECIPES.extend(BUNDLES)
RECIPES += [
 ('che','Chè đậu đường','Ngâm đậu, nấu với nước đến khi mềm rồi thêm đường vừa ăn.',
  [('đậu đen|đậu đỏ(?! đóng hộp)|đậu xanh|đậu ngự',60,'g'),
   ('đường cát|đường phèn|đường trắng|đường tinh luyện|đường mía',20,'g')]),
 ('choi','Bánh và nước mang đi','Chia bánh và mang đủ nước cho từng người.',[(SNACK,50,'g'),(DRINK,500,'ml')]),
 ('da','Nước uống mang theo','Mỗi người 500 ml nước.',[('nước suối|nước tinh khiết|nước khoáng',500,'ml')]),
 ('vat','Bánh ăn nhẹ','Chia 45 g bánh cho mỗi người.',[(SNACK,45,'g')]),
 ('sua','Một ly sữa','Mỗi người một ly 180 ml.',[(MILK,180,'ml')]),
 ('rua','Bổ sung nước rửa chén','Dùng chung một chai, tận dụng miếng rửa sẵn có.',[('nước rửa chén|nước rửa bát',1,'chung')])
]

def product_name(value):
    name=unicodedata.normalize('NFC',value).casefold().strip()
    name=re.sub(r'^\[[^\]]{1,30}\]\s*','',name)
    name=re.sub(r'\s+',' ',name)
    name=re.sub(r'^(gói|túi|chai|lon|hộp)\s+','',name) if re.match(r'^(gói|túi|chai|lon|hộp) (đậu |đường |nước |sữa |bánh |hạt sen |mì )',name) else name
    return re.sub(r'^đỗ (xanh|đen|đỏ)\b',r'đậu \1',name)


def capacity(name, unit):
    name=name.casefold()
    if unit in ('phần','chung','riêng'):
        return 1
    m=re.search(r'(?:(\d+)\s*(?:hộp|chai|gói|hũ|lon)?\s*[x×]\s*)?(\d+(?:[.,]\d+)?)\s*(kg|gram|gam|gr|g|ml|lít|l)\b',name)
    if not m:
        return 0
    count,num,u=m.groups()
    if (unit=='g') != (u in ('g','kg','gr','gram','gam')):
        return 0
    return int(count or 1)*float(num.replace(',','.'))*(1000 if u in ('kg','lít','l') else 1)

def line(p, quantity, need):
    return dict(id=p['ma_sp'],name=p['ten_sp'],qty=quantity,need=need,
                price=p['gia_ban'],cost=quantity*p['gia_ban'],image=p.get('anh_dai_dien'))

def extras(items,offers):
    """Chỉ đưa vào giỏ phụ các mặt hàng có trong nhóm nhu cầu đang chọn."""
    pools={}
    for key in {o['pool'] for o in offers}:
        terms={pattern for category,_,_,parts in RECIPES if category==key
               for pattern,_,_ in parts}
        if key in ('sang','phim','choi','tiec','nhanh','xe','vat','khach'):
            terms.update([SNACK,SWEET,DRINK+'|nước ngọt'])
        allowed=re.compile('('+ '|'.join(sorted(terms))+r')\b',re.I)
        pools[key]=sorted([line(p,1,'Mua thêm') for p in items
                   if p['so_luong_ton']>0 and p['gia_ban']>0 and allowed.match(product_name(p['ten_sp']))],
                   key=lambda x:x['cost'])
    return pools

def suggest(items,budget,people,kind,missing=None):
    catalog=[(p,product_name(p['ten_sp'])) for p in items if p['gia_ban']>0 and p['so_luong_ton']>0]
    offers=[]
    low=None
    for category,title,tip,recipe in RECIPES:
        if kind not in ('tat-ca',category) and category not in FAMILIES.get(kind,{}):
            continue
        groups=[]
        absent=[]
        for pattern,amount,unit in recipe:
            choices=[]
            match=re.compile('('+pattern+r')\b',re.I).match
            for p,name in catalog:
                if not match(name):
                    continue
                size=capacity(name,unit)
                if not size:
                    continue
                quantity=1 if unit=='chung' else math.ceil(amount*people/size)
                need={'chung':'Dùng chung','riêng':'Mỗi người 1'}.get(unit,f'{amount*people} {unit}')
                if quantity<=p['so_luong_ton']:
                    choices.append(line(p,quantity,need))
            if not choices and missing is not None:
                examples=[x.split('(')[0] for x in pattern.split('|')]
                label=' hoặc '.join(examples[:2])
                if category=='che' and examples[0]=='đậu đen':
                    label='đậu khô'
                elif category=='che' and examples[0]=='đường cát':
                    label='đường'
                absent.append(label)
            groups.append(sorted(choices,key=lambda x:(x['cost'],x['id']))[:12])
        if not all(groups):
            if missing is not None and (category not in missing or len(absent)<len(missing[category][1])):
                missing[category]=(title,absent)
            continue
        # Các nhóm trong mỗi công thức tách biệt. Luôn chọn mức đủ dùng rẻ nhất trước.
        lines=[g[0] for g in groups]
        total=sum(x['cost'] for x in lines)
        low=min(low,total) if low is not None else total
        if total<=budget:
            offers.append(dict(pool=category,common=all(u=='chung' for _,_,u in recipe),category=KINDS[category],title=title,tip=tip,lines=lines,
                               total=total,options=groups))
    offers.sort(key=lambda o:o['total'])
    # Hiển thị đại diện rẻ nhất mỗi nhu cầu trước các phương án thứ hai.
    first={}
    for o in offers:
        first.setdefault(o['pool'],o)
    return list(first.values())+[o for o in offers if first[o['pool']] is not o],low

def plan(items,budget,people,kind):
    missing={}
    all_offers,_=suggest(items,math.inf,people,'tat-ca',missing)
    prices={}
    for o in all_offers:
        prices.setdefault(o['pool'],o['total'])
    for key,children in FAMILIES.items():
        costs=[prices[c] for c in children if c in prices]
        if costs:
            prices[key]=min(costs)
    if prices:
        prices['tat-ca']=min(prices.values())
    fits=[o for o in all_offers if o['total']<=budget]
    offers=[o for o in fits if kind in ('tat-ca',o['pool']) or o['pool'] in FAMILIES.get(kind,{})]
    fallback=not offers and bool(fits)
    if fallback:
        related=next((g for g in FAMILIES.values() if kind in g),{})
        alternatives=sorted(fits,key=lambda o:o['pool'] not in related)
        unique={}
        for o in alternatives:
            unique.setdefault(o['pool'],o)
        offers=list(unique.values())[:3]
    return dict(offers=offers,prices=prices,low=prices.get(kind),fallback=fallback,
                missing=missing.get(kind) if kind not in prices else None,
                stock_count=sum(p['so_luong_ton']>0 and p['gia_ban']>0 for p in items))

def record_line(conn,order_id,product_id,returned,refund,rescued_kept):
    """Ghi đè số lũy kế đã xác nhận trong giao dịch của bên gọi. None = chưa rõ."""
    row=conn.execute('SELECT so_luong,don_gia_ban,giam_gia FROM CT_DON_HANG WHERE ma_don_hang=? AND ma_sp=?',
                     (order_id,product_id)).fetchone()
    if not row:
        raise ValueError('Không tìm thấy dòng hàng')
    qty,price,discount=row
    net=qty*price-discount
    if (type(returned)!=int or not 0<=returned<=qty or not 0<=refund<=net
        or (returned==qty and refund!=net) or (not returned and refund)
        or (rescued_kept is not None and (type(rescued_kept)!=int or not 0<=rescued_kept<=qty-returned))):
        raise ValueError('Số liệu đối soát không hợp lệ')
    conn.execute("""CREATE TABLE IF NOT EXISTS TSA_WRAPPED_LINE(
      ma_don_hang INTEGER,ma_sp INTEGER,tra INTEGER,hoan NUMERIC,giai_cuu INTEGER,
      PRIMARY KEY(ma_don_hang,ma_sp),FOREIGN KEY(ma_don_hang,ma_sp)
      REFERENCES CT_DON_HANG(ma_don_hang,ma_sp) ON DELETE CASCADE)""")
    conn.execute('INSERT OR REPLACE INTO TSA_WRAPPED_LINE VALUES(?,?,?,?,?)',
                 (order_id,product_id,returned,refund,rescued_kept))

def summary(conn,customer,period):
    has=conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='TSA_WRAPPED_LINE'").fetchone()
    extra="LEFT JOIN TSA_WRAPPED_LINE w USING(ma_don_hang,ma_sp)" if has else ""
    fields="w.tra,w.hoan,w.giai_cuu" if has else "NULL,NULL,NULL"
    rows=conn.execute(f"""SELECT d.ma_don_hang,c.ma_sp,p.ten_sp,c.so_luong,c.don_gia_ban,c.giam_gia,{fields}
      FROM DON_HANG d JOIN CT_DON_HANG c USING(ma_don_hang) JOIN SAN_PHAM p USING(ma_sp)
      {extra}
      WHERE d.ma_kh=? AND d.trang_thai IN ('da_thanh_toan','da_giao','da_nhan')
      AND substr(datetime(CASE WHEN d.loai_don='online' THEN coalesce(d.hoan_tat_luc,d.da_giao_luc,d.ngay_dat)
                         ELSE d.ngay_dat END,'+7 hours'),1,?)=?
      AND EXISTS (SELECT 1 FROM THANH_TOAN t WHERE t.ma_don_hang=d.ma_don_hang AND t.trang_thai='thanh_cong')
      ORDER BY d.ma_don_hang,c.ma_sp""",(customer,len(period),period))
    orders=set()
    counts=Counter()
    names={}
    spent=saved=rescue=unknown=unverified=0
    for order,pid,name,q,price,discount,back,refund,r in rows:
        kept=q-(back or 0)
        if kept<=0:
            continue
        orders.add(order)
        paid=q*price-discount-(refund or 0)
        spent+=paid
        saved+=max(0,kept*price-paid)
        counts[pid]+=1
        names[pid]=name
        rescue+=r or 0
        unknown+=r is None
        unverified+=back is None
    top=[dict(id=k,name=names[k],times=v) for k,v in counts.most_common(3)]
    fav=top[0]['name'] if top and top[0]['times']>=2 else None
    if rescue>=3:
        badge,reason='Người giải cứu','Bạn giữ lại ít nhất 3 đơn vị thực phẩm cận hạn.'
    elif len(orders)>=5:
        badge,reason='Khách thân quen','Bạn có ít nhất 5 đơn hoàn tất trong kỳ.'
    elif fav:
        badge,reason='Gu riêng khó đổi','Một sản phẩm xuất hiện trong ít nhất 2 đơn.'
    elif saved:
        badge,reason='Tay săn ưu đãi','Bạn đã tiết kiệm được tiền trên những món giữ lại.'
    else:
        badge,reason='Người khám phá','Bạn đã có đơn hoàn tất trong kỳ.'
    return dict(n=len(orders),spent=spent,saved=saved,rescue=rescue,unknown=unknown,
                unverified=unverified,fav=fav,times=top[0]['times'] if top else 0,
                badge=badge,reason=reason,top=top,distinct=len(counts))
