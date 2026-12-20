"""Danh mục nhu cầu. 'chung' tính một đơn vị bán cho cả nhóm, 'riêng' tính mỗi người."""
GROUPS={
 'Ăn uống':{'sang':'Bữa sáng','nhanh':'Bữa nhanh','vat':'Ăn vặt','sua':'Bữa phụ','dem':'Ăn khuya'},
 'Đồ uống':{'tra':'Trà chiều','cafe':'Pha cà phê','da':'Giải khát','nong':'Thức uống nóng','sang_som':'Sữa & ngũ cốc'},
 'Đi chơi':{'phim':'Xem phim','choi':'Dã ngoại','xe':'Đi đường dài','dulich':'Du lịch','thethao':'Đi tập thể thao'},
 'Tiệc & quà':{'tiec':'Tiệc nhỏ','qua':'Quà tặng','khach':'Đón khách','sinhnhat':'Sinh nhật','tet':'Tiếp khách ngày Tết'},
 'Học tập':{'hoc':'Học nhóm','lop':'Ngày tựu trường','thi':'Ôn thi','thucong':'Làm thủ công','ve':'Tập vẽ'},
 'Văn phòng':{'vp':'Bàn làm việc','hopnhom':'Họp nhóm','hoso':'Sắp xếp hồ sơ','goihang':'Gói hàng','nghigiai':'Giải lao'},
 'Gian bếp':{'gao':'Dự trữ gạo','vi':'Gia vị cơ bản','hop':'Đồ hộp dự phòng','kho':'Bữa chay','baoquan':'Bảo quản đồ ăn'},
 'Món tự làm':{'che':'Nấu chè','lam_banh':'Làm bánh','xoi':'Nấu xôi','sup':'Súp & cháo','trangmieng':'Tráng miệng'},
 'Phòng trọ':{'nha':'Tiếp tế phòng trọ','chuyen':'Chuyển trọ','cuoithang':'Cuối tháng','bepmoi':'Mở bếp lần đầu','do_chung':'Đồ dùng ở ghép'},
 'Nhà cửa':{'lau':'Dọn nhà','giat':'Giặt giũ','rua':'Rửa chén','tam':'Dọn nhà tắm','phoi':'Phơi đồ'},
 'Cá nhân':{'rang':'Vệ sinh răng miệng','toc':'Chăm sóc tóc','canhan':'Vệ sinh cá nhân','caorau':'Cạo râu','sachtay':'Rửa tay'},
 'Chăm bé':{'be':'Ra ngoài cùng bé','binh':'Giờ ăn của bé','khan':'Thay khăn cho bé','dobaby':'Giặt đồ cho bé','vesinhbe':'Vệ sinh cho bé'}
}
KINDS={'tat-ca':'Tất cả nhu cầu',**{k:v for group in GROUPS.values() for k,v in group.items()}}
FAMILIES={'nhom-'+next(iter(items)):items for items in GROUPS.values()}
LABELS={**KINDS,**dict(zip(FAMILIES,GROUPS))}
BIS='bánh quy|bánh cracker|bánh gạo|bánh bông lan|bánh wafer|bánh quế'
MILK='sữa tươi|sữa tiệt trùng|sữa cacao|sữa hạt|sữa đậu nành|sữa gạo'
WATER='nước suối|nước khoáng|nước tinh khiết'
FRUIT='nước cam|nước táo|nước ép|nước dừa'
SODA='nước ngọt|soda|nước có ga'
CHOC='sô cô la|kẹo đậu phộng|kẹo dẻo'
TEA='trà hoa cúc|trà atisô|trà gừng|trà bạc hà|trà đen|trà lài|trà ô long|trà xanh khô'
COFFEE='cà phê hòa tan|cà phê sữa|cà phê muối|cà phê MacCoffee'
RICE='gạo thơm|gạo ST25|gạo dẻo|gạo lứt|gạo tẻ|gạo Nàng'
OIL='dầu ăn|dầu đậu nành'
PEN='bút bi'
PAD='vở kẻ ngang|vở ô ly'
TISSUE='khăn giấy bỏ túi|khăn giấy mềm'
BABY='khăn sữa|khăn ướt không mùi|yếm vải|cọ rửa bình|túi đựng tã|bông vệ sinh em bé|bình uống nước có tay cầm|nước giặt đồ em bé'
# Một số nguyên liệu dùng chung, một số phải đủ số người.
def one(pattern):
    return (pattern,1,'riêng')

def pack(pattern):
    return (pattern,1,'chung')

def g(pattern,n):
    return (pattern,n,'g')

def ml(pattern,n):
    return (pattern,n,'ml')

BUNDLES=[]
def add(key,name,tip,*parts):
    BUNDLES.append((key,name,tip,[pack(x) if isinstance(x,str) else x for x in parts]))

add('vat','Giòn và mát','Một phần bánh giòn và nước trái cây.',g('bánh snack|snack|bánh gạo',45),ml(FRUIT,300))
add('vat','Chút ngọt sau giờ học','Chia bánh và kẹo theo số người.',g(BIS,40),g(CHOC,15))
add('sua','Sữa chua và bánh','Mỗi phần có sữa chua và bánh ăn kèm.',g('sữa chua(?! uống)',100),g(BIS,30))
add('sua','Sữa hạt và yến mạch','Nấu yến mạch theo hướng dẫn trên gói.',ml('sữa hạt|sữa đậu nành|sữa gạo',180),g('yến mạch',35))
add('sua','Sữa chua uống mang đi','Một phần sữa chua uống cùng bánh nhỏ.',ml('sữa chua uống',65),g(BIS,35))
add('tra','Trà và bánh','Một gói trà dùng chung, bánh chia theo khẩu phần.',TEA,g(BIS,50))
add('tra','Matcha sữa','Pha matcha theo hướng dẫn trên bao bì, thêm sữa.',g('bột matcha',3),ml(MILK,180))
add('cafe','Cà phê tại nhà','Cà phê pha phin và sữa đặc.',g('cà phê rang xay',20),g('sữa đặc',25))
add('cafe','Giải lao văn phòng','Một gói cà phê dùng chung và bánh cho từng người.',COFFEE,g(BIS,45))
add('nhanh','Bữa chay nhanh','Mỗi người một phần ăn liền và nước.',('phở chay|miến chay|bún chay|hủ tiếu chay|súp bắp chay|bánh đa chay',1,'phần'),ml(WATER,350))
add('phim','Suất chiếu tối','Mỗi người một phần bánh và nước có ga.',g('bánh snack|snack',55),ml(SODA,330))
add('xe','Hành lý gọn nhẹ','Có khăn giấy dùng chung cho cả nhóm.',ml(WATER,500),g(BIS,50),TISSUE)
add('xe','Dừng chân giữa đường','Bánh và đồ uống đóng gói.',g('bánh bông lan|bánh wafer|bánh quế',45),ml(FRUIT,300))
add('qua','Hộp quà ngọt','Một bộ quà chung, gồm bánh, sô cô la và trà.',BIS,'sô cô la',TEA)
add('qua','Quà cho người thích cà phê','Một bộ quà gồm cà phê và bánh.',COFFEE+'|cà phê rang xay',BIS)
add('khach','Mời khách dùng trà','Trà và khăn giấy dùng chung, bánh chia theo người.',TEA,TISSUE,g(BIS,50))
add('khach','Gặp mặt cuối tuần','Chuẩn bị bánh, kẹo và nước cho từng khách.',g(BIS,40),g(CHOC,20),ml(SODA+'|'+FRUIT,300))
add('hoc','Cùng làm bài','Mỗi người một bút và một vở. Giấy ghi chú dùng chung.',one(PEN),one(PAD),'giấy ghi chú')
add('lop','Bộ viết đầu năm','Mỗi bạn một vở, bút và thước.',one(PAD),one(PEN),one('thước nhựa'))
add('lop','Tập viết chì','Mỗi bạn một bộ bút chì, tẩy và vở.',one('bút chì'),one('tẩy chì'),one(PAD))
add('thi','Đánh dấu trọng tâm','Mỗi bạn một bút dạ quang. Cả nhóm dùng chung giấy ghi chú.',one('bút dạ quang'),'giấy ghi chú')
add('thi','Vào phòng thi','Bút và nước cho từng người. Kiểm tra quy định phòng thi trước khi mang vào.',one(PEN),one('nước khoáng|nước suối'))
add('thucong','Cắt và dán','Một bộ dụng cụ dùng chung cho cả nhóm.','kéo học sinh','keo khô','băng keo')
add('thucong','Phác thảo ý tưởng','Mỗi bạn một bút chì, nhóm dùng chung thước và tẩy.',one('bút chì'),'thước nhựa','tẩy chì')
add('vp','Sắp hồ sơ','Mỗi người một bìa và một bút.',one('bìa hồ sơ'),one(PEN))
add('vp','Bàn làm việc','Ghi nhanh từng việc rồi đánh dấu khi xong.',one(PAD),one('bút dạ quang'),one(PEN))
add('gao','Gạo và dầu','Ước tính gạo cho 5 bữa, dầu dùng chung.',g(RICE,500),OIL)
add('gao','Gạo và đậu','Gạo khô và đậu cho nhiều bữa.',g(RICE,500),g('đậu đen|đậu xanh|đậu đỏ(?! đóng hộp)',100))
add('vi','Kệ gia vị','Một bộ gia vị dùng chung cho bếp.','muối tinh','đường cát','tiêu xay')
add('vi','Nêm món chay','Một bộ gia vị dùng chung.','hạt nêm chay','nước tương|nước chấm chay',OIL)
add('hop','Món mặn dự trữ','Đồ hộp ăn kèm bữa chính.',g('bắp ngọt|đậu Hà Lan đóng hộp',70),g('nấm rơm đóng hộp|măng đóng hộp',70))
add('hop','Tráng miệng đóng hộp','Chia phần sau bữa ăn.',g('vải đóng hộp|dứa đóng hộp',100),ml('nước cốt dừa',40))
add('che','Chè đậu nước cốt dừa','Chuẩn bị đậu khô, đường và nước cốt dừa.',g('đậu đen|đậu đỏ(?! đóng hộp)|đậu xanh|đậu ngự',60),g('đường cát|đường phèn',20),ml('nước cốt dừa',40))
add('che','Chè hạt sen','Tính theo lượng nguyên liệu khô.',g('hạt sen khô',35),g('đường phèn',15),g('nấm tuyết',10))
add('kho','Miến nấm','Nguyên liệu khô cho món miến nấm.',g('miến dong|bún khô|phở khô|mì sợi khô',80),g('nấm mèo khô|nấm hương khô|nấm đông cô khô',12),'nước tương')
add('kho','Nui sốt cà chua','Nui khô và sốt đóng hộp.',g('nui ống',90),g('sốt cà chua đóng hộp',65))
add('lam_banh','Bánh bột gạo','Nguyên liệu chính cho bánh hấp.',g('bột gạo',60),g('bột năng',15),ml('nước cốt dừa',50))
add('lam_banh','Bánh cacao','Bộ nguyên liệu khô, chưa gồm các thành phần khác.',g('bột mì',80),g('bột cacao',10),g('đường cát',20))
add('chuyen','Góc phơi đồ','Một bộ móc áo, kẹp và thau dùng chung.','móc áo','kẹp quần áo','thau nhựa')
add('chuyen','Ngày đầu nhận phòng','Một bộ đồ dọn phòng dùng chung.','chổi quét','túi rác','giẻ lau')
add('lau','Lau sàn','Tính một bộ cho cả nhà.','cây lau nhà','nước lau sàn','xô nhựa')
add('lau','Lau cửa kính','Một bộ vệ sinh cửa kính dùng chung.','nước lau kính','giẻ lau')
add('giat','Giặt và xả','Một bộ giặt xả, có thể đổi nhãn hàng.','nước giặt(?! đồ em bé)|bột giặt','nước xả vải')
add('giat','Giặt tay','Một bộ đồ giặt tay và phơi đồ.','bột giặt','thau nhựa','kẹp quần áo')
add('rua','Rửa chén hằng ngày','Nước rửa và miếng rửa dùng chung.','nước rửa chén','miếng rửa chén')
add('rua','Vệ sinh mặt bếp','Một bộ vệ sinh bếp.','nước vệ sinh bếp','găng tay cao su','khăn giấy nhà bếp')
add('baoquan','Cất đồ ăn','Một bộ dùng chung cho bếp.','hộp đựng thực phẩm','màng bọc')
add('baoquan','Chuẩn bị đồ mang đi','Một bộ đóng gói thức ăn.','giấy bạc','khăn giấy nhà bếp')
add('tam','Vệ sinh phòng tắm','Một bộ dụng cụ dùng chung.','bàn chải cọ sàn','găng tay cao su','nước tẩy nhà vệ sinh')
add('tam','Bổ sung đồ dùng','Một bộ đồ tiêu hao cho cả nhà.','giấy vệ sinh','nước rửa tay')
add('rang','Bộ đánh răng','Bàn chải riêng, kem đánh răng dùng chung.',one('bàn chải đánh răng'),'kem đánh răng')
add('rang','Bộ vệ sinh buổi sáng','Bàn chải và khăn riêng từng người.',one('bàn chải đánh răng'),one('khăn mặt'),'kem đánh răng')
add('toc','Gội và xả','Một bộ dùng chung.','dầu gội(?! xả)','dầu xả')
add('toc','Gội và chải tóc','Mỗi người một lược và một chai dầu gội chung.',one('lược chải tóc'),'dầu gội')
add('dulich','Túi vệ sinh cá nhân','Bàn chải riêng, kem và khăn giấy dùng chung.',one('bàn chải đánh răng'),'kem đánh răng',TISSUE)
add('dulich','Qua đêm','Mỗi người một khăn mặt, sữa tắm và dầu gội dùng chung.',one('khăn mặt'),'sữa tắm','dầu gội')
add('canhan','Góc rửa tay','Nước rửa và khăn giấy dùng chung.','nước rửa tay',TISSUE)
add('canhan','Chăm sóc hằng ngày','Mỗi người một khăn mặt. Sản phẩm tắm dùng chung.',one('khăn mặt'),'sữa tắm|xà phòng tắm')
add('be','Ra ngoài cùng bé','Một bộ dùng chung. Không tự chọn cỡ tã.','khăn ướt không mùi','túi đựng tã')
add('be','Giặt khăn cho bé','Một bộ chăm sóc đồ vải của bé.','nước giặt đồ em bé','khăn sữa')
add('binh','Bình và cọ','Một bộ bình và cọ. Kiểm tra hướng dẫn của sản phẩm trước khi dùng.','bình uống nước có tay cầm','cọ rửa bình')
add('binh','Bữa ăn của bé','Một bộ yếm và khăn sữa.','yếm vải','khăn sữa')

# Nhu cầu bổ sung. Mỗi mẫu ghi rõ thứ nào tính chung hoặc chia theo người.
QUICK='mì chay|mì ly|mì hảo hảo|cháo chay|cháo ăn liền|phở chay|hủ tiếu chay'
add('dem','Bữa khuya gọn nhẹ','Mỗi người một phần nóng và một phần bánh.',one(QUICK),g(BIS,35))
add('dem','Ăn khuya không cần nấu','Chia bánh và sữa theo số người.',g('bánh gạo|bánh cracker|bánh bông lan',60),ml(MILK,200))
add('da','Soda trái cây','Chia nước trái cây và soda theo ly.',ml(FRUIT,180),ml('soda',150))
add('da','Nước mát cho cả nhóm','Hai vị nước dùng chung, tính theo lượng mỗi người.',ml('trà chanh|trà xanh không đường',200),ml(FRUIT,200))
add('nong','Cacao sữa nóng','Dùng sữa và bột cacao cho từng cốc.',g('bột cacao',12),ml(MILK,180))
add('nong','Trà gừng đường phèn','Một hộp trà gừng dùng chung và đường phèn tùy khẩu vị.','trà gừng','đường phèn')
add('sang_som','Ngũ cốc pha sữa','Pha theo hướng dẫn trên bao bì.',g('bột ngũ cốc',30),ml(MILK,180))
add('sang_som','Sữa chua yến mạch','Chuẩn bị yến mạch theo hướng dẫn trước khi trộn.',g('sữa chua(?! uống)',100),g('yến mạch',35))
add('thethao','Túi đi tập','Mỗi người một khăn mặt và một chai nước nhỏ.',one('khăn mặt'),one('nước khoáng|nước suối chai'))
add('thethao','Nghỉ giữa hiệp','Nước và bánh dùng chung, chia theo số người.',ml(WATER,500),g('bánh gạo|bánh cracker',40))
add('sinhnhat','Bàn bánh sinh nhật','Chia bánh bông lan và nước theo khách.',g('bánh bông lan',60),ml(SODA,300))
add('sinhnhat','Túi kẹo tặng bạn','Chia đều bánh và kẹo cho khách mang về.',g('kẹo dẻo',30),g('bánh wafer|bánh quế',40),g('sô cô la',20))
add('tet','Khay bánh mời trà','Trà dùng chung, bánh mứt tính theo người.',TEA,g('kẹo gừng|kẹo đậu phộng',25),g('bánh quy',45))
add('tet','Khay kẹo đầu năm','Hai vị kẹo và một hộp khăn giấy dùng chung.',g('kẹo gừng|kẹo bạc hà',15),g('kẹo dẻo|kẹo đậu phộng',20),TISSUE)
add('ve','Phác thảo bằng chì','Mỗi bạn một bút chì, tẩy và thước.',one('bút chì'),one('tẩy chì'),one('thước nhựa'))
add('ve','Vẽ sơ đồ','Bút, vở và bút màu đánh dấu cho từng bạn.',one('bút chì'),one(PAD),one('bút dạ quang'))
add('hopnhom','Họp ghi biên bản','Mỗi người một bút và nước, dùng chung một vở.',one(PEN),one('nước khoáng|nước suối chai'),PAD)
add('hopnhom','Lên ý tưởng','Mỗi người một bút. Dùng giấy ghi chú và băng keo chung.',one(PEN),'giấy ghi chú','băng keo')
add('hoso','Chia tài liệu','Mỗi người một bìa, dùng chung giấy ghi chú.',one('bìa hồ sơ'),'giấy ghi chú')
add('hoso','Rà soát chứng từ','Đánh dấu từng bộ hồ sơ trước khi bàn giao.',one('bìa hồ sơ'),one('bút dạ quang'))
add('goihang','Dán kiện hàng','Dụng cụ đóng gói dùng chung.','kéo học sinh','băng keo',PEN)
add('goihang','Ghi chú đơn hàng','Ghi nhãn từng kiện trước khi giao.','giấy ghi chú',PEN,'băng keo')
add('nghigiai','Giờ nghỉ tại bàn','Một chai trà và một phần bánh mỗi người.',ml('trà xanh không đường|trà chanh',300),g(BIS,40))
add('nghigiai','Quầy nước văn phòng','Cà phê, trà và khăn giấy cho cả phòng.',COFFEE,TEA,TISSUE)
add('xoi','Xôi đậu xanh','Định lượng cho nguyên liệu khô.',g('gạo nếp',100),g('đậu xanh',30))
add('xoi','Xôi dừa mè đen','Gạo nếp, mè đen và nước cốt dừa.',g('gạo nếp',100),g('mè đen',10),ml('nước cốt dừa',40))
add('sup','Cháo nấm','Nấu cháo từ gạo và nấm khô.',g(RICE,50),g('nấm hương khô|nấm đông cô khô',10),'hạt nêm chay')
add('sup','Súp bắp nhanh','Mỗi người một phần súp, thêm bắp theo khẩu phần.',one('súp bắp chay'),g('bắp ngọt',40))
add('trangmieng','Sữa chua mứt dâu','Chia sữa chua và mứt theo từng phần.',g('sữa chua(?! uống)',100),g('mứt dâu',15))
add('trangmieng','Chè bột báng','Bột báng và cốt dừa cho từng chén.',g('bột báng',30),ml('nước cốt dừa',40),g('đường cát',12))
add('cuoithang','Hai bữa gọn','Hai phần ăn nhanh cho mỗi người, kèm nước dùng chung.',(QUICK,2,'phần'),ml(WATER,500))
add('cuoithang','Cơm và đậu hộp','Gạo khô và đồ hộp cho hai bữa.',g(RICE,200),g('đậu đỏ đóng hộp|đậu trắng đóng hộp|đậu gà đóng hộp',150))
add('bepmoi','Rổ và hộp đựng','Bộ dụng cụ sơ chế và bảo quản dùng chung.','rổ nhựa','hộp đựng thực phẩm','thau nhựa')
add('bepmoi','Góc rửa mới','Một bộ rửa chén và lau bếp.','miếng rửa chén','nước rửa chén','giẻ lau')
add('do_chung','Đồ tiêu hao hàng tuần','Một bộ dùng chung trong phòng.','giấy vệ sinh','túi rác')
add('do_chung','Góc sinh hoạt','Khăn giấy, nước rửa tay và giẻ lau dùng chung.',TISSUE,'nước rửa tay','giẻ lau')
add('phoi','Bộ phơi cơ bản','Một bộ móc và kẹp.','móc áo','kẹp quần áo')
add('phoi','Thu gom quần áo','Kẹp, thau và xô dùng chung.','kẹp quần áo','thau nhựa','xô nhựa')
add('caorau','Dao và khăn mặt','Mỗi người một khăn và một bộ dao riêng.',one('dao cạo'),one('khăn mặt'))
add('caorau','Bộ dao mang đi','Mỗi người một bộ dao, khăn giấy dùng chung.',one('dao cạo'),TISSUE)
add('sachtay','Bồn rửa','Một chai nước rửa tay và khăn giấy nhà bếp.','nước rửa tay','khăn giấy nhà bếp')
add('sachtay','Rửa tay khi đi xa','Khăn giấy bỏ túi và một chai nước rửa tay dùng chung.','khăn giấy bỏ túi','nước rửa tay')
add('khan','Khăn mang theo','Một bộ khăn khô và ướt cho bé.','khăn sữa','khăn ướt')
add('khan','Khăn sạch trong ngày','Khăn sữa và khăn giấy mềm dùng chung.','khăn sữa','khăn giấy mềm')
add('dobaby','Giặt riêng đồ bé','Một thau riêng và nước giặt đồ bé.','nước giặt đồ em bé','thau nhựa')
add('dobaby','Giặt và phơi đồ nhỏ','Nước giặt đồ bé và kẹp quần áo.','nước giặt đồ em bé','kẹp quần áo')
add('vesinhbe','Bộ vệ sinh tại nhà','Bông và khăn ướt. Kiểm tra thông tin sản phẩm trước khi dùng.','bông vệ sinh em bé','khăn ướt không mùi')
add('vesinhbe','Bộ thay tã','Bông, khăn giấy và túi đựng tã. Cỡ tã do gia đình tự chọn.','bông vệ sinh em bé','túi đựng tã','khăn giấy mềm')
