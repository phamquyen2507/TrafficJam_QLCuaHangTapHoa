from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import Response
from routers.products import db, require_write, require_image_request, templates
from services.catalog_quality import catalog_rows, export_csv, parse_changes, update_changes, MAX_CSV

router=APIRouter(prefix='/admin',tags=['Hoàn thiện dữ liệu'],dependencies=[Depends(require_write)])

@router.get('/catalog-tools')
def tools_page(request:Request):
    with db() as conn:
        rows=catalog_rows(conn)
    return templates.TemplateResponse(request=request,name='admin/catalog_tools.html',context={
        'rows':rows,'total':len(rows),'with_source':sum(bool(r['nguon_tham_khao']) for r in rows),
        'no_image':sum(not r['so_anh'] for r in rows),
        'missing':sum(bool(r['thieu']) or r['thieu_thanh_phan'] for r in rows)})

@router.get('/catalog-tools/data.csv')
def csv_file():
    with db() as conn: content=export_csv(conn)
    return Response(content=content,media_type='text/csv; charset=utf-8',
                    headers={'Content-Disposition':'attachment; filename="tsa_catalog.csv"','Cache-Control':'no-store'})

@router.post('/api/catalog-tools/import',dependencies=[Depends(require_image_request)])
def import_csv(file:UploadFile=File(...),apply:bool=Form(False)):
    try:
        raw=file.file.read(MAX_CSV+1)
        with db(write=apply) as conn:
            changes=parse_changes(conn,raw)
            if apply: update_changes(conn,changes)
        return {'applied':apply,'total':len(changes),'changes':[dict(ma_sp=r['ma_sp'],ten_sp=r['ten_sp'],fields=list(r['fields'])) for r in changes]}
    except ValueError as exc: raise HTTPException(422,str(exc)) from exc
    finally: file.file.close()

from services.catalog_image_sources import SOURCE_FILE, read_rows, plan_sources, apply_sources

@router.get('/catalog-tools/image-sources.csv')
def image_source_csv():
    if not SOURCE_FILE.is_file():
        raise HTTPException(404,'Chưa có danh sách nguồn ảnh.')
    return Response(content=SOURCE_FILE.read_bytes(),media_type='text/csv; charset=utf-8',
                    headers={'Content-Disposition':'attachment; filename="catalog_image_sources.csv"','Cache-Control':'no-store'})

@router.post('/api/catalog-tools/image-sources',dependencies=[Depends(require_image_request)])
def import_image_sources(file:UploadFile=File(...),apply:bool=Form(False),confirmed:bool=Form(False)):
    if apply and not confirmed:
        raise HTTPException(422,'Xác nhận đã đối chiếu và có quyền sử dụng ảnh trước khi nhập.')
    if not SOURCE_FILE.is_file():
        raise HTTPException(404,'Chưa có danh sách nguồn ảnh.')
    try:
        raw=file.file.read(MAX_CSV+1)
        with db(write=apply) as conn:
            changes,skipped=plan_sources(conn,raw)
            if apply: apply_sources(conn,changes)
        return {'applied':apply,'total':len(changes),'skipped':skipped,'changes':changes}
    except ValueError as exc: raise HTTPException(422,str(exc)) from exc
    finally: file.file.close()
