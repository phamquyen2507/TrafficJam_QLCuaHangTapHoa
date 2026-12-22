import hmac,secrets,sqlite3
from contextlib import closing
from fastapi import APIRouter,HTTPException,Request
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel,Field,StrictInt
from database import get_connection
from services.dang_nhap import check_permission
from services import group_campaigns,group_buy

router=APIRouter(prefix="/admin")
templates=Jinja2Templates(directory="templates")
class CampaignInput(BaseModel):
    ten:str=Field(min_length=1,max_length=100)
    mo_ta:str=Field(default="",max_length=500)
    giam_pct:int=Field(ge=1,le=50,strict=True)
    min_people:int=Field(ge=2,le=10,strict=True)
    start_at:str=Field(max_length=50)
    end_at:str=Field(max_length=50)
    ma_sp:list[StrictInt]=Field(min_length=1,max_length=500)

def guard(c,request,write=False):
    account=request.session.get("ma_tai_khoan")
    if not check_permission(c,account,"KHUYEN_MAI_QUAN_LY"):
        raise HTTPException(403,"Không có quyền quản lý chương trình mua chung.")
    if write:
        token=request.session.get("group_admin_csrf","")
        if not token or not hmac.compare_digest(token,request.headers.get("x-csrf-token","")) or request.headers.get("x-requested-with")!="XMLHttpRequest":
            raise HTTPException(403,"Yêu cầu không hợp lệ.")

@router.get("/mua-chung")
def page(request:Request):
    with closing(get_connection()) as c:
        guard(c,request)
        if not request.session.get("group_admin_csrf"): request.session["group_admin_csrf"]=secrets.token_urlsafe(24)
        return templates.TemplateResponse(request=request,name="admin/group_campaigns.html",context={"csrf_token":request.session["group_admin_csrf"]})

@router.get("/api/mua-chung")
def overview(request:Request):
    with closing(get_connection()) as c:
        guard(c,request)
        with c:
            c.execute("BEGIN IMMEDIATE")
            group_buy.expire(c)
            products=[dict(r) for r in c.execute("SELECT ma_sp,ten_sp,gia_ban FROM SAN_PHAM WHERE trang_thai='dang_ban' AND gia_ban>0 ORDER BY ten_sp")]
            return {"campaigns":group_campaigns.list_campaigns(c),"groups":group_campaigns.admin_groups(c),"products":products}

def write(request,action):
    with closing(get_connection()) as c:
        guard(c,request,True)
        try:
            with c:
                c.execute("BEGIN IMMEDIATE")
                return action(c)
        except (ValueError,sqlite3.IntegrityError) as exc:
            raise HTTPException(400,str(exc)) from exc

@router.post("/api/mua-chung",status_code=201)
def create(request:Request,data:CampaignInput):
    return write(request,lambda c:group_campaigns.create(c,data))

@router.post("/api/mua-chung/{cid}/dong")
def close(request:Request,cid:int):
    return write(request,lambda c:group_campaigns.close(c,cid))
