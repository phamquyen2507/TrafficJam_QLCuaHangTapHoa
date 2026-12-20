
import sys
from pathlib import Path
from datetime import datetime
import shutil

source=Path(__file__).resolve().parent/'code'
root=Path(sys.argv[1] if len(sys.argv)>1 else '.').resolve()
if not (root/'routers/customer_portal.py').is_file():
    raise SystemExit('Hãy chỉ đến thư mục dự án chứa main.py và routers/customer_portal.py.')
changes={}
for file in source.rglob('*'):
    if not file.is_file() or file.suffix not in ('.py','.html','.js','.css'):
        continue
    target=root/file.relative_to(source)
    if target.exists():
        if target.read_bytes()!=file.read_bytes():
            raise SystemExit(f'Tệp đã có thay đổi, cần ghép thủ công: {target}')
    else:
        changes[target]=file.read_bytes()

def insert(rel,anchor,lines):
    target=root/rel
    old=changes.get(target,target.read_bytes())
    newline=b'\r\n' if b'\r\n' in old else b'\n'
    addition=lines.encode().replace(b'\n',newline)
    if addition+anchor.encode() in old:
        return
    if old.count(anchor.encode())!=1 or lines.splitlines()[0].strip().encode() in old:
        raise SystemExit(f'Không nhận diện được điểm ghép trong {rel}. Xem hướng dẫn thủ công.')
    changes[target]=old.replace(anchor.encode(),addition+anchor.encode())

insert('main.py','from routers.customer_portal import','from routers.chucnang import router as chucnang_router\n')
insert('main.py','customer_router, online_orders_router','chucnang_router, ')
insert('templates/customer/base.html','      <a href="/khach#danh-muc"',"""      <a href="/khach/hom-nay-mua-gi" {% if request.url.path == '/khach/hom-nay-mua-gi' %}aria-current="page"{% endif %}>Hôm nay mua gì?</a>
      <a href="/khach/wrapped" {% if request.url.path == '/khach/wrapped' %}aria-current="page"{% endif %}>Wrapped</a>
""")
backup=Path(__file__).parent/'backup'/datetime.now().strftime('%Y%m%d-%H%M%S-%f')
for target in changes:
    if target.exists():
        dest=backup/target.relative_to(root)
        dest.parent.mkdir(exist_ok=True,parents=True)
        shutil.copy2(target,dest)
for target,data in changes.items():
    target.parent.mkdir(exist_ok=True,parents=True)
    target.write_bytes(data)
    print(target.relative_to(root))
print('Đã ghép xong.' if changes else 'Đã cài trước đó.')
if backup.exists():
    print('Bản sao tệp dùng chung:',backup)
