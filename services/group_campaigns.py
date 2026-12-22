"""Additive campaign and basket tables. Existing group rows are not migrated."""
from datetime import datetime,timezone
from services.sales_service import _money
from services.customer_notifications import notify_group_members
from services.product_image_service import cover_images

def init_campaigns(c):
    for sql in (
        """CREATE TABLE IF NOT EXISTS TSA_GROUP_CAMPAIGN (
            id INTEGER PRIMARY KEY, ten TEXT NOT NULL, mo_ta TEXT NOT NULL DEFAULT '',
            giam_pct INTEGER NOT NULL CHECK(giam_pct BETWEEN 1 AND 50),
            min_people INTEGER NOT NULL CHECK(min_people BETWEEN 2 AND 10),
            start_at TEXT NOT NULL, end_at TEXT NOT NULL,
            closed INTEGER NOT NULL DEFAULT 0 CHECK(closed IN (0,1)),
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""",
        """CREATE TABLE IF NOT EXISTS TSA_GROUP_CAMPAIGN_SP (
            campaign_id INTEGER NOT NULL REFERENCES TSA_GROUP_CAMPAIGN(id),
            ma_sp INTEGER NOT NULL REFERENCES SAN_PHAM(ma_sp), PRIMARY KEY(campaign_id,ma_sp))""",
        """CREATE TABLE IF NOT EXISTS TSA_GROUP_CAMPAIGN_LINK (
            ma_nhom INTEGER PRIMARY KEY REFERENCES NHOM_MUA_CHUNG(ma_nhom),
            campaign_id INTEGER NOT NULL REFERENCES TSA_GROUP_CAMPAIGN(id))""",
        """CREATE TABLE IF NOT EXISTS TSA_GROUP_BASKET (
            ma_nhom INTEGER NOT NULL REFERENCES NHOM_MUA_CHUNG(ma_nhom),
            ma_sp INTEGER NOT NULL REFERENCES SAN_PHAM(ma_sp),
            gia_chot INTEGER NOT NULL CHECK(gia_chot>0), giam INTEGER NOT NULL CHECK(giam>=0 AND giam<=gia_chot),
            PRIMARY KEY(ma_nhom,ma_sp))""",
        "CREATE INDEX IF NOT EXISTS tsa_group_basket_sp ON TSA_GROUP_BASKET(ma_sp,ma_nhom)",
        "CREATE INDEX IF NOT EXISTS idx_tsa_group_campaign_link ON TSA_GROUP_CAMPAIGN_LINK(campaign_id,ma_nhom)"
    ): c.execute(sql)

def parse_time(value):
    try:
        dt=datetime.fromisoformat(value.replace('Z','+00:00'))
        if dt.tzinfo is None: raise ValueError()
        return dt.astimezone(timezone.utc)
    except (ValueError,OverflowError,AttributeError):
        raise ValueError("Chọn thời gian có múi giờ hợp lệ.")

def create(c, data):
    name=data.ten.strip()
    if not name: raise ValueError("Nhập tên chương trình.")
    start,end=parse_time(data.start_at),parse_time(data.end_at)
    if end<=start or end<=datetime.now(timezone.utc): raise ValueError("Ngày kết thúc phải sau ngày bắt đầu và thời điểm hiện tại.")
    ids=sorted(set(data.ma_sp))
    if not ids: raise ValueError("Chọn ít nhất một sản phẩm.")
    for pid in ids:
        p=c.execute("SELECT gia_ban,trang_thai FROM SAN_PHAM WHERE ma_sp=?",(pid,)).fetchone()
        if not p or p[1]!='dang_ban' or _money(p[0])<=0: raise ValueError(f"Sản phẩm #{pid} không còn bán hoặc chưa có giá.")
    cid=c.execute("""INSERT INTO TSA_GROUP_CAMPAIGN(ten,mo_ta,giam_pct,min_people,start_at,end_at)
       VALUES(?,?,?,?,?,?)""",(name,data.mo_ta.strip(),data.giam_pct,data.min_people,start.isoformat(),end.isoformat())).lastrowid
    c.executemany("INSERT INTO TSA_GROUP_CAMPAIGN_SP VALUES(?,?)",[(cid,p) for p in ids])
    return {"id":cid}

def list_campaigns(c, public=False):
    sql="""SELECT a.*, CASE WHEN closed=1 THEN 'da_dong' WHEN julianday(end_at)<=julianday('now') THEN 'het_han'
      WHEN julianday(start_at)>julianday('now') THEN 'sap_dien_ra' ELSE 'hoat_dong' END AS trang_thai,
      (SELECT COUNT(*) FROM TSA_GROUP_CAMPAIGN_LINK WHERE campaign_id=a.id) AS so_nhom
      FROM TSA_GROUP_CAMPAIGN a"""
    if public: sql+=" WHERE closed=0 AND julianday(start_at)<=julianday('now') AND julianday(end_at)>julianday('now')"
    result=[dict(r) for r in c.execute(sql+" ORDER BY id DESC")]
    pics=cover_images(c)
    from services.batch_stock import available
    for r in result:
        r['products']=[]
        for p in c.execute("""SELECT s.ma_sp,s.ten_sp,s.gia_ban,s.trang_thai FROM SAN_PHAM s
              JOIN TSA_GROUP_CAMPAIGN_SP cs USING(ma_sp) WHERE cs.campaign_id=? ORDER BY s.ten_sp""",(r['id'],)):
            if public and (p['trang_thai']!='dang_ban' or _money(p['gia_ban'])<=0): continue
            d=dict(p); base=_money(p['gia_ban']); d.update(gia_ban=base,gia_nhom=base-_money(base*r['giam_pct']/100),ton=available(c,p['ma_sp']),anh=pics.get(p['ma_sp']))
            r['products'].append(d)
    return result

def close(c,cid):
    from services.group_buy import expire
    expire(c)
    row=c.execute("SELECT closed FROM TSA_GROUP_CAMPAIGN WHERE id=?",(cid,)).fetchone()
    if not row: raise ValueError("Không tìm thấy chương trình.")
    if row[0]: return {"ok":True,"cancelled":0}
    c.execute("UPDATE TSA_GROUP_CAMPAIGN SET closed=1 WHERE id=?",(cid,))
    groups=c.execute("""SELECT g.ma_nhom FROM NHOM_MUA_CHUNG g JOIN TSA_GROUP_CAMPAIGN_LINK l USING(ma_nhom)
      WHERE l.campaign_id=? AND g.trang_thai='dang_mo'""",(cid,)).fetchall()
    for r in groups:
        gid=r[0]
        c.execute("UPDATE NHOM_MUA_CHUNG SET trang_thai='da_huy' WHERE ma_nhom=?",(gid,))
        notify_group_members(c,gid,"Chương trình mua chung đã đóng","Cửa hàng đã đóng chương trình. Nhóm chưa đủ người được hủy, không tạo đơn hoặc thu tiền.")
    return {"ok":True,"cancelled":len(groups)}

def admin_groups(c):
    return [dict(r) for r in c.execute("""SELECT g.ma_nhom,g.ma_moi,g.trang_thai,g.han_tham_gia,
     g.so_thanh_vien_toi_thieu,g.giam_gia_pct,g.gia_chot,s.ten_sp, COALESCE(a.ten,'Mua chung thường') ten_ct,
     (SELECT COUNT(*) FROM THANH_VIEN_NHOM_MUA WHERE ma_nhom=g.ma_nhom) AS so_thanh_vien,
     (SELECT COUNT(*) FROM DON_HANG WHERE ma_nhom_mua=g.ma_nhom) AS so_don,
     (SELECT group_concat(sp.ten_sp, ', ') FROM TSA_GROUP_BASKET b JOIN SAN_PHAM sp USING(ma_sp) WHERE b.ma_nhom=g.ma_nhom) AS gio
     FROM NHOM_MUA_CHUNG g JOIN SAN_PHAM s USING(ma_sp)
     LEFT JOIN TSA_GROUP_CAMPAIGN_LINK l USING(ma_nhom) LEFT JOIN TSA_GROUP_CAMPAIGN a ON a.id=l.campaign_id
     ORDER BY g.ma_nhom DESC LIMIT 200""")]
