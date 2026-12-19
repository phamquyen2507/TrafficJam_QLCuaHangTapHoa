"""Danh mục mẫu cho môi trường phát triển. Không tạo mã vạch giả hoặc tồn kho giả.
Chạy với --apply và TRAFFICJAM_DB_PATH trỏ tới hai_dev.db để nhập.
Giá, quy cách tham khảo; phải xác nhận theo nhãn hàng thật trước khi bán.
"""
import argparse
import json
from contextlib import closing
import os
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from database import get_connection, init_db, DB_PATH

# 16 nhóm x 13 mặt hàng cơ bản; thêm SKU đối chiếu từ Bách Hóa Xanh.
GROUPS = {'Thực phẩm': ('Thực phẩm khô, đóng gói; nguyên liệu nấu ăn.',
               'gói',
               'Bảo quản nơi khô ráo, theo hướng dẫn trên bao bì.',
               'Gạo tẻ|1 kg|25;Gạo thơm|2 kg|68;Gạo nếp|1 kg|38;Bún khô|400 g|23;Miến dong|200 '
               'g|26;Phở khô|400 g|28;Nui ống|400 g|32;Bột mì|1 kg|26;Bột gạo|500 g|18;Bột '
               'năng|400 g|15;Yến mạch cán|500 g|55;Đậu xanh cà vỏ|500 g|42;Mì sợi khô không '
               'trứng|400 g|28'),
 'Đồ uống': ('Nước uống đóng chai, trà và nước giải khát.',
             'chai',
             'Bảo quản theo nhãn; dùng sớm sau khi mở.',
             'Nước khoáng|500 ml|9;Nước suối|1,5 lít|15;Trà xanh không đường|450 ml|12;Trà '
             'chanh|450 ml|12;Nước cam|350 ml|17;Nước táo|350 ml|18;Nước dừa|330 ml|19;Nước tăng '
             'lực|250 ml|14;Soda|330 ml|11;Nước có ga vị cola|330 ml|13;Nước có ga vị cam|330 '
             'ml|13;Nước yến|240 ml|16;Nước ép ổi|350 ml|17'),
 'Gia dụng': ('Đồ dùng sinh hoạt trong nhà.',
              'cái',
              'Giữ sạch, khô ráo sau khi sử dụng.',
              'Chổi quét nhà|1 cái|45;Cây lau nhà|1 cái|95;Xô nhựa|10 lít|45;Thau nhựa|30 cm|35;Rổ '
              'nhựa|25 cm|25;Móc áo nhựa|10 cái|32;Kẹp quần áo|20 cái|25;Hộp đựng thực phẩm|1 '
              'lít|39;Bình nước nhựa|1 lít|45;Túi rác cuộn|30 túi|24;Màng bọc thực phẩm|30 '
              'm|35;Giấy bạc nhà bếp|7,5 m|44;Bàn chải cọ sàn|1 cái|26'),
 'Gia vị và dầu ăn': ('Gia vị cơ bản dùng trong nấu ăn, ướp và nêm nếm.',
                      'gói',
                      'Đậy kín, tránh ẩm và ánh nắng; theo nhãn.',
                      'Muối tinh|500 g|8;Đường cát trắng|1 kg|28;Đường phèn|500 g|30;Bột ngọt|400 '
                      'g|43;Tiêu xay|50 g|24;Bột nghệ|50 g|19;Bột ớt|50 g|20;Ngũ vị hương|10 '
                      'g|6;Dầu ăn thực vật|1 lít|52;Nước tương|500 ml|24;Giấm gạo|500 ml|18;Hạt '
                      'nêm chay|400 g|45;Nước chấm chay|500 ml|36'),
 'Mì và đồ ăn liền': ('Thực phẩm ăn liền, cần chế biến theo hướng dẫn.',
                      'gói',
                      'Tránh ẩm, kiểm tra hạn sử dụng.',
                      'Cháo ăn liền vị nấm|50 g|8;Mì chay vị nấm|75 g|6;Mì chay rau củ|75 g|6;Mì '
                      'ly chay|65 g|12;Mì xào chay|90 g|9;Cháo chay đậu xanh|50 g|7;Phở chay ăn '
                      'liền|65 g|10;Bún chay ăn liền|70 g|10;Hủ tiếu chay ăn liền|70 g|9;Miến chay '
                      'ăn liền|55 g|8;Súp bắp chay ăn liền|40 g|12;Bánh đa chay ăn liền|70 g|10;Mì '
                      'chay sa tế|75 g|7'),
 'Bánh kẹo': ('Đồ ăn nhẹ đóng gói.',
              'gói',
              'Nơi khô ráo, đậy kín sau mở.',
              'Bánh cracker mặn|150 g|25;Bánh quy bơ|200 g|38;Bánh wafer vani|120 g|19;Bánh wafer '
              'cacao|120 g|20;Bánh gạo giòn|150 g|26;Bánh bông lan cuộn|120 g|20;Bánh snack khoai '
              'tây|60 g|15;Bánh snack bắp|60 g|12;Kẹo dẻo trái cây|100 g|20;Kẹo bạc hà|80 g|18;Kẹo '
              'gừng|100 g|19;Sô cô la sữa|50 g|25;Kẹo đậu phộng|150 g|24'),
 'Sữa và sản phẩm từ sữa': ('Sữa tiệt trùng, sữa hạt tiệt trùng, sữa bột và sữa đặc; không yêu cầu '
                            'bảo quản lạnh khi chưa mở.',
                            'hộp',
                            'Bảo quản bao bì chưa mở theo nhãn, nơi khô ráo; sau khi mở dùng và '
                            'bảo quản đúng chỉ dẫn.',
                            'Sữa tiệt trùng ít đường|1 lít|36;Sữa đặc có đường|380 g|28;Sữa bột '
                            'nguyên kem|400 g|125;Sữa tiệt trùng không đường|180 ml|9;Sữa tiệt '
                            'trùng có đường|180 ml|9;Sữa cacao tiệt trùng|180 ml|10;Sữa đậu nành '
                            'tiệt trùng|200 ml|8;Sữa hạt óc chó tiệt trùng|180 ml|12;Sữa hạt hạnh '
                            'nhân tiệt trùng|180 ml|14;Sữa bột tách béo|400 g|135;Sữa đặc không '
                            'béo|380 g|30;Sữa tiệt trùng vị dâu|180 ml|9;Sữa gạo tiệt trùng|180 '
                            'ml|12'),
 'Rau củ': ('Rau củ nguyên vẹn phù hợp bày bán ở nhiệt độ thường trong thời gian ngắn.',
            'kg',
            'Chọn củ quả nguyên vẹn; nơi thông thoáng, kiểm tra thường xuyên và tuân theo điều '
            'kiện bảo quản của nhà cung cấp.',
            'Khoai tây|1 kg|32;Khoai lang|1 kg|27;Cà chua|1 kg|29;Hành tây|1 kg|32;Bí đỏ|1 '
            'kg|24;Hành tím|500 g|35;Tỏi|500 g|55;Gừng|500 g|35;Nghệ tươi|500 g|30;Khoai môn|1 '
            'kg|38;Khoai mì|1 kg|18;Bí đao|1 kg|24;Củ dền|1 kg|35'),
 'Trái cây': ('Trái cây tươi; giá bán thay đổi theo mùa.',
              'kg',
              'Kiểm tra độ chín; bảo quản tùy loại quả.',
              'Chuối|1 kg|24;Cam|1 kg|42;Quýt|1 kg|48;Ổi|1 kg|28;Dưa hấu|1 kg|22;Thanh long|1 '
              'kg|30;Xoài|1 kg|39;Dứa|1 kg|28;Bưởi|1 kg|45;Đu đủ|1 kg|25;Chanh|1 kg|35;Dừa tươi '
              'nguyên quả|1 quả|20;Táo xanh|1 kg|55'),
 'Đồ hộp': ('Đồ hộp thực vật và sản phẩm đóng lọ bảo quản thường; không bán thịt cá hộp.',
            'hộp',
            'Không dùng bao bì phồng, móp bất thường hoặc hết hạn.',
            'Bắp ngọt đóng hộp|340 g|32;Đậu đỏ đóng hộp|400 g|36;Đậu trắng đóng hộp|400 g|36;Nấm '
            'rơm đóng hộp|400 g|39;Dứa đóng hộp|565 g|42;Vải đóng hộp|565 g|50;Sốt cà chua đóng '
            'hộp|200 g|19;Măng đóng hộp|400 g|30;Nước cốt dừa lon|400 ml|32;Đậu gà đóng hộp|400 '
            'g|39;Đậu Hà Lan đóng hộp|400 g|35;Chao chay đóng lọ|200 g|26;Mứt dâu đóng lọ|200 '
            'g|45'),
 'Chăm sóc cá nhân': ('Đồ vệ sinh và chăm sóc cá nhân.',
                      'cái',
                      'Đậy kín, tránh nhiệt cao; dùng theo nhãn.',
                      'Bàn chải đánh răng mềm|1 cái|18;Kem đánh răng bạc hà|180 g|35;Xà phòng '
                      'tắm|90 g|15;Sữa tắm|500 ml|85;Dầu gội|320 ml|75;Dầu xả|320 ml|78;Nước rửa '
                      'tay|250 ml|39;Khăn giấy bỏ túi|10 gói|25;Bông tẩy trang|100 miếng|35;Tăm '
                      'bông|100 que|21;Dao cạo dùng một lần|3 cái|30;Lược chải tóc|1 cái|22;Khăn '
                      'mặt cotton|1 cái|35'),
 'Vệ sinh nhà cửa': ('Sản phẩm vệ sinh bề mặt và nhà cửa.',
                     'chai',
                     'Để xa trẻ em; đọc nhãn, không tự ý trộn các chất tẩy.',
                     'Nước lau sàn|1 lít|42;Nước lau kính|500 ml|35;Nước vệ sinh bếp|500 '
                     'ml|48;Nước giặt|2 lít|110;Bột giặt|1 kg|55;Nước xả vải|800 ml|65;Nước tẩy '
                     'nhà vệ sinh|500 ml|38;Nước rửa chén|800 ml|32;Miếng rửa chén|3 miếng|18;Giẻ '
                     'lau đa năng|3 cái|29;Găng tay cao su|1 đôi|28;Giấy vệ sinh|10 cuộn|65;Khăn '
                     'giấy nhà bếp|2 cuộn|42'),
 'Đồ dùng học tập': ('Văn phòng phẩm và đồ dùng học tập.',
                     'cái',
                     'Giữ khô ráo, tránh nhiệt.',
                     'Bút bi xanh|1 cái|5;Bút bi đen|1 cái|5;Bút chì|1 cái|6;Tẩy chì|1 cái|8;Thước '
                     'nhựa|20 cm|8;Vở ô ly|96 trang|12;Vở kẻ ngang|100 trang|15;Bút dạ quang|1 '
                     'cái|12;Keo khô|15 g|12;Kéo học sinh|1 cái|19;Giấy ghi chú|100 tờ|15;Bìa hồ '
                     'sơ|1 cái|8;Băng keo trong|1 cuộn|12'),
 'Đồ dùng em bé': ('Đồ dùng vệ sinh và sinh hoạt cho bé.',
                   'gói',
                   'Giữ khô sạch, dùng theo độ tuổi và hướng dẫn trên nhãn.',
                   'Khăn ướt không mùi|80 miếng|35;Khăn giấy mềm|100 tờ|22;Tã dán cỡ S|20 '
                   'miếng|95;Tã dán cỡ M|20 miếng|105;Tã quần cỡ L|20 miếng|125;Tã quần cỡ XL|20 '
                   'miếng|135;Khăn sữa cotton|5 cái|45;Yếm vải|1 cái|25;Bình uống nước có tay '
                   'cầm|200 ml|65;Cọ rửa bình|1 cái|35;Nước giặt đồ em bé|800 ml|68;Túi đựng tã|30 '
                   'túi|28;Bông vệ sinh em bé|60 miếng|32'),
 'Đậu, nấm và đồ khô': ('Đậu, nấm khô, hạt và nguyên liệu nấu chè.',
                        'gói',
                        'Để kín nơi khô ráo, tránh ẩm; sơ chế theo nhãn.',
                        'Đậu đen|500 g|34;Đậu đỏ|500 g|38;Đậu nành|500 g|32;Đậu trắng|500 g|39;Đậu '
                        'phộng|500 g|49;Nấm mèo khô|100 g|35;Nấm hương khô|50 g|39;Nấm tuyết|50 '
                        'g|39;Hạt sen khô|100 g|36;Mè đen|100 g|17;Măng khô|100 g|39;Bột báng|100 '
                        'g|8;Hạt é|100 g|19'),
 'Trà và cà phê': ('Trà khô, cà phê pha phin, cà phê hòa tan và bột pha đồ uống.',
                   'hộp',
                   'Bảo quản kín, tránh ẩm và nhiệt cao.',
                   'Cà phê rang xay|250 g|65;Cà phê hòa tan đen|100 g|65;Cà phê sữa hòa tan|200 '
                   'g|55;Trà xanh khô|100 g|32;Trà lài khô|100 g|36;Trà ô long|100 g|65;Trà gừng '
                   'túi lọc|40 g|35;Trà hoa cúc túi lọc|40 g|45;Trà bạc hà túi lọc|40 g|39;Trà '
                   'atisô túi lọc|40 g|39;Bột cacao|200 g|65;Bột ngũ cốc pha uống|400 g|68;Bột '
                   'matcha|50 g|65')}

REFERENCE_PATH = Path(__file__).resolve().parents[1] / 'database' / 'catalog_bhx_reference.json'
REFERENCES = json.loads(REFERENCE_PATH.read_text(encoding='utf-8'))
BRAND_BY_LABEL = {f"{r['name']} {r['pack']}": r['brand'] for r in REFERENCES}

def rows():
    for category, (description, default_unit, storage, products) in GROUPS.items():
        for entry in products.split(';'):
            name, pack, price = entry.split('|')
            if category in ('Rau củ','Trái cây'):
                unit = 'kg' if pack == '1 kg' else ('quả' if 'quả' in pack else 'gói')
            elif category == 'Gia vị và dầu ăn' and ('ml' in pack or 'lít' in pack):
                unit = 'chai'
            elif category == 'Chăm sóc cá nhân' and ('ml' in pack or 'g' in pack):
                unit = 'chai' if 'ml' in pack else 'tuýp' if name.startswith('Kem') else 'bánh'
            elif category == 'Vệ sinh nhà cửa' and 'ml' not in pack and 'lít' not in pack:
                unit = 'gói'
            else:
                unit = default_unit
            yield category, description, name, pack, int(price)*1000, unit, storage
    for r in REFERENCES:
        desc, _, storage, _ = GROUPS[r["category"]]
        yield r["category"], r.get("description", desc), r["name"], r["pack"], r["price"], r["unit"], r.get("storage", storage)

def seed(conn):
    created_categories = created_products = 0
    categories = {}
    for category, desc, name, pack, price, unit, storage in rows():
        if category not in categories:
            existing = conn.execute('SELECT ma_danh_muc FROM DANH_MUC WHERE lower(ten_danh_muc)=lower(?)', (category,)).fetchone()
            if existing:
                categories[category] = existing[0]
            else:
                category_desc = 'Sữa tiệt trùng, sữa hạt, sữa bột, sữa đặc và sữa chua; bảo quản theo nhãn từng sản phẩm.' if category == 'Sữa và sản phẩm từ sữa' else desc
                categories[category] = conn.execute('INSERT INTO DANH_MUC(ten_danh_muc,mo_ta) VALUES(?,?)',(category,category_desc)).lastrowid
                created_categories += 1
        label = f'{name} {pack}'
        if conn.execute('SELECT 1 FROM SAN_PHAM WHERE ten_sp=? COLLATE NOCASE', (label,)).fetchone():
            continue
        product = conn.execute("""INSERT INTO SAN_PHAM(ma_danh_muc,ten_sp,don_vi_tinh,gia_ban,trang_thai,mo_ta_chi_tiet,quy_cach_dong_goi,huong_dan_bao_quan,thuong_hieu)
            VALUES(?,?,?,?,'dang_ban',?,?,?,?)""", (categories[category],label,unit,price, f'{name}. {desc} Quy cách tham khảo: {pack}.',pack,storage,BRAND_BY_LABEL.get(label)))
        conn.execute("INSERT INTO TON_KHO(ma_sp,so_luong_ton) VALUES(?,0)",(product.lastrowid,))
        created_products += 1
    return created_categories, created_products

if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply',action='store_true')
    args=parser.parse_args()
    print(f'{len(GROUPS)} danh mục, {len(list(rows()))} sản phẩm mẫu.')
    if args.apply:
        if not os.environ.get('TRAFFICJAM_DB_PATH') or DB_PATH.name != 'hai_dev.db':
            parser.error('Chỉ nhập dữ liệu mẫu vào CSDL phát triển hai_dev.db được chỉ định rõ.')
        init_db()
        with closing(get_connection()) as conn, conn:
            conn.execute('BEGIN IMMEDIATE')
            print('Danh mục mới, sản phẩm mới:',seed(conn))
            print('Tổng số:',conn.execute('SELECT COUNT(*) FROM DANH_MUC').fetchone()[0],conn.execute('SELECT COUNT(*) FROM SAN_PHAM').fetchone()[0])
    else:
        print('Chưa ghi dữ liệu. Chạy --apply để nhập vào CSDL phát triển.')
