from contextlib import closing
from datetime import datetime,timedelta,timezone
from fastapi import APIRouter,Request,Form,HTTPException
from database import get_connection
from routers.customer_portal import templates,public_customer,_session_token,_check_token,_current_customer
from routers.customer_portal import catalog_products
from services.chucnang import plan,summary,extras
from services.nhu_cau import LABELS, GROUPS

router=APIRouter(prefix='/khach')

def page(req,customer,**data):
    return templates.TemplateResponse(request=req,name='customer/chucnang.html',
        context=dict(customer=customer,csrf_token=_session_token(req),**data),
        headers={'Cache-Control':'private, no-store'})

@router.get('/hom-nay-mua-gi')
def buy(request:Request,budget:int=100000,people:int=2,kind:str='tat-ca'):
    with closing(get_connection()) as db:
        user=public_customer(request,db)
        data=dict(offers=[],prices={},low=None)
        items=[]
        error=None
        if not 0<budget<=999999999999 or not 1<=people<=100 or kind not in LABELS:
            error='Nhập ngân sách dương tối đa 12 chữ số và từ 1 đến 100 người.'
        else:
            items=catalog_products(db)
            data=plan(items,budget,people,kind)
        return page(request,user,mode='buy',extras=extras(items,data['offers']),groups=GROUPS,error=error,**data,
                    budget=budget,people=people,kinds=LABELS,kind=kind)

@router.get('/goi-y/gia')
def price_list(people:int):
    if not 1<=people<=100:
        raise HTTPException(400,'Số người không hợp lệ')
    with closing(get_connection()) as db:
        return plan(catalog_products(db),0,people,'tat-ca')['prices']

WRAPPED_MONTHS = (1, 6, 12)

@router.get('/wrapped')
def start(request:Request):
    now=datetime.now(timezone(timedelta(hours=7)))
    with closing(get_connection()) as db:
        return page(request,public_customer(request,db),mode='story',year=now.year,month=max(m for m in WRAPPED_MONTHS if m <= now.month), months=WRAPPED_MONTHS)

@router.post('/wrapped')
def wrapped(request:Request,year:int=Form(...),month:int=Form(...),csrf_token:str=Form(...)):
    _check_token(request,csrf_token)
    if not 2000<=year<=9999 or month not in WRAPPED_MONTHS:
        raise HTTPException(400,'Kỳ không hợp lệ')
    period=f'{year}-{month:02}'
    with closing(get_connection()) as db:
        user=_current_customer(request,db)
        if not db.execute('SELECT 1 FROM KHACH_HANG WHERE ma_kh=? AND dong_y_chinh_sach=1',(user['ma_kh'],)).fetchone():
            raise HTTPException(403,'Vui lòng đồng ý chính sách quyền riêng tư trước.')
        db.execute('BEGIN')
        y,m=(year-1,12) if month==1 else (year,month-1)
        prev=f'{y}-{m:02}'
        result=summary(db,user['ma_kh'],period)
        previous=summary(db,user['ma_kh'],prev)
        return page(request,user,mode='story',year=year,month=month,months=WRAPPED_MONTHS,result=result,previous=previous)
