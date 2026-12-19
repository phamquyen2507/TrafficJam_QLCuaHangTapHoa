"""Phân nhóm thực phẩm để đối soát và xuất AI; không suy diễn thành phần."""
FRESH_CATEGORIES = {'Rau củ', 'Trái cây'}
PACKAGED_FOOD_CATEGORIES = {
    'Thực phẩm', 'Đồ uống', 'Gia vị và dầu ăn', 'Mì và đồ ăn liền', 'Bánh kẹo',
    'Sữa và sản phẩm từ sữa', 'Đậu, nấm và đồ khô', 'Trà và cà phê', 'Đồ hộp',
}
FOOD_CATEGORIES = FRESH_CATEGORIES | PACKAGED_FOOD_CATEGORIES
COOKING_CATEGORIES = {
    'Thực phẩm','Gia vị và dầu ăn','Rau củ','Trái cây','Đậu, nấm và đồ khô',
    'Đồ hộp','Sữa và sản phẩm từ sữa',
}


def missing_metadata(item, category, required):
    fields=[k for k in required if not str(item.get(k) or '').strip()
            and not (k=='thuong_hieu' and category in FRESH_CATEGORIES)]
    if category in PACKAGED_FOOD_CATEGORIES and not str(item.get('thanh_phan') or '').strip():
        fields.append('thanh_phan')
    return fields
