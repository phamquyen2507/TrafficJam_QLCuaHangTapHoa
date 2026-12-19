# Website quản lý cửa hàng tạp hóa
Nhóm thực hiện: TrafficJam
Môn học: Nhập môn Công nghệ Phần mềm
Công nghệ dự kiến:
- Python / FastAPI
- SQLite
- HTML / CSS / JavaScript

Tài khoản phát triển: đặt mật khẩu qua script/dat_mat_khau.py; không dùng mật khẩu mẫu khi triển khai.
### Website khách hàng – phần mở rộng danh mục và phản hồi

- `/khach/san-pham`: tìm, lọc, sắp xếp, phân trang 20 mặt hàng.
- `/khach/san-pham/{ma_sp}`: thông tin chi tiết, bộ ảnh, chọn số lượng, đánh giá, sản phẩm liên quan.
- `/khach/gop-y`: khách đăng nhập gửi góp ý và xem phản hồi riêng.
- `/admin/feedback`: chủ cửa hàng duyệt/ẩn đánh giá và trả lời góp ý.
- Một khách được đánh giá một lần cho mỗi sản phẩm đã mua (có thể sửa, lần sửa phải duyệt lại). Điều kiện: đơn đã thanh toán tại quầy hoặc đã giao/nhận online, thanh toán thành công. Chỉ đánh giá đã duyệt được công bố.
- Các bảng mới DANH_GIA_SP và GOP_Y được khởi tạo khi ứng dụng chạy; không cần xóa DB cũ.

**Dữ liệu mẫu phát triển (không chạy trên production):**

```bash
export TRAFFICJAM_DB_PATH="$PWD/database/hai_dev.db"
python script/seed_catalog.py --apply
python script/export_catalog.py > catalog.json
python test/test_customer_feedback.py
```

Script hiện bổ sung 286 mặt hàng tham khảo thuộc 16 nhóm, giữ nguyên dữ liệu đã có,
không nhập trùng tên, không tạo mã vạch hoặc tồn kho giả. Giá và quy cách mang tính minh họa,
thương hiệu/xuất xứ/thành phần/ảnh phải bổ sung theo hàng thật. Chỉ đưa dữ liệu vào môi trường
bán hàng sau khi cửa hàng xác nhận thông tin và nhập hàng đúng quy trình.
JSON xuất dữ liệu công khai của sản phẩm, gồm từ khóa không dấu, đơn vị tính, giá, tồn
kho và cờ nhóm nguyên liệu tiềm năng; không chứa thông tin khách hàng. Đây là đầu vào cho nhóm AI,
không phải công thức món ăn hoặc dữ liệu thành phần đã xác thực.

**Phạm vi hàng hóa đã điều chỉnh:** không kinh doanh thịt, cá, trứng, hải sản, thịt cá đóng hộp và thực phẩm đông lạnh; ngoại lệ cho nhóm sữa và sữa chua bảo quản theo nhãn. Giữ rau củ/trái cây phù hợp bán ở nhiệt độ thường. Hai nhóm cũ về thịt và đông lạnh được thay bằng đậu, nấm, đồ khô và trà, cà phê.

- `database/catalog_bhx_reference.json`: 78 mã hàng tham khảo có đường dẫn đối chiếu Bách Hóa Xanh; giá chỉ là giá mẫu, không đồng bộ giá/khuyến mãi của nhà bán lẻ.
- `database/catalog_legacy_exclusions.json`: danh sách các mặt hàng mẫu không phù hợp trong lần nhập trước.
- Với DB phát triển đã nhập bộ mẫu cũ: chạy `python script/revise_catalog_scope.py` để xem thay đổi dự kiến; thêm `--apply` để thực hiện. Script sao lưu DB, chỉ bỏ mặt hàng mẫu nguyên trạng không có tồn kho hoặc liên kết giao dịch và kiểm tra khóa ngoại. Không dùng script này trên production.
- Sau cập nhật, bộ mẫu mới cùng 5 sản phẩm ban đầu có 291 sản phẩm. Chưa xác nhận hàng thật, giá, nguồn cung hoặc hình ảnh.

### Bàn giao phần bổ sung danh mục và giao diện (Hải)

1. Chạy local theo DB phát triển, không sử dụng DB Railway.
   ```bash
   source .venv/bin/activate
   export TRAFFICJAM_DB_PATH="$PWD/database/hai_dev.db"
   python -m uvicorn main:app --reload --port 8000
   ```
2. Đăng nhập chủ cửa hàng và mở `/admin/catalog-tools` (từ mục quản lý sản phẩm).
   - Xuất CSV, giữ nguyên mã và phiên bản, điền thông tin đã đối chiếu, lưu CSV UTF-8.
   - Bấm **Kiểm tra thay đổi**, sau đó **Áp dụng**. Ô trống giữ dữ liệu cũ.
   - Tên ảnh theo mã sản phẩm: SP001.jpg, SP001_2.png. Chọn nhiều ảnh, đối chiếu mã và tải ảnh hợp lệ. Tối đa 5 ảnh/SP, 5 MB/ảnh; ảnh thật do cửa hàng cung cấp hoặc được phép sử dụng. Trang chi tiết sử dụng ảnh đại diện và bộ ảnh.
   - Đối chiếu thông tin, giá, xuất xứ, thành phần trên bao bì thật trước khi đưa lên môi trường bán hàng. Không được coi tồn kho bằng 0 là có hàng.
3. Lệnh chuẩn hóa dữ liệu local (không bắt buộc nếu đã chạy):
   ```bash
   python script/normalize_catalog.py
   python script/normalize_catalog.py --apply
   python script/export_catalog.py > catalog.json
   ```
   Bản chuẩn hóa giữ nguyên giá và tồn kho; tự sao lưu DB trước khi ghi. JSON có trường `truong_con_thieu` và nguồn tham khảo, không xác nhận toàn bộ nội dung đã kiểm chứng.
4. Kiểm thử độc lập (tạo DB tạm, không chỉnh DB sản xuất):
   ```bash
   python test/test_customer_feedback.py
   python test/test_customer_http.py
   python test/test_catalog_tools.py
   ```
5. Khi tích hợp, chỉ nộp mã nguồn, schema, script, dữ liệu tham khảo JSON, asset giao diện và test. Không nộp DB cá nhân, .venv, mật khẩu, file ảnh runtime hoặc backup. Nhóm cần cấu hình lưu trữ ảnh lâu dài trên Railway và xác minh dữ liệu thực tế trước khi đưa vào sử dụng.

### CSV nguồn ảnh sản phẩm từ bên ngoài

- Tệp `database/catalog_image_sources.csv` chứa 291 mã sản phẩm, URL ảnh ứng viên và trang nguồn. Mỗi mã có một ảnh ứng viên, không phải thư viện ảnh đã xác minh toàn bộ.
- `khop` (72): đối chiếu tên/nhãn/quy cách từ kết quả tìm kiếm; chọn nhập mặc định.
- `minh_hoa` (219): ảnh minh họa loại sản phẩm, có thể khác bao bì, hương vị hoặc quy cách; chọn nhập cho môi trường phát triển.
- Các dòng minh họa không xác nhận hàng thực tế; xem cột `ghi_chu` và thay bằng ảnh thật trước khi triển khai công khai.
- Sau khi khởi động lại máy chủ local, mở `/admin/catalog-tools`, tải CSV nguồn ảnh, kiểm tra các dòng được chọn (`chon_nhap=1`), chỉnh về 0 nếu không phù hợp và lưu UTF-8. Tải tệp lên, kiểm tra trước khi nhập, xác nhận quyền sử dụng và áp dụng. Có thể chọn các dòng minh họa sau khi xác minh bằng cách đặt `chon_nhap=1`. Với dòng chưa đối chiếu, dùng chức năng tải ảnh gốc được phép sử dụng sau khi kiểm tra hàng thật.
- Chỉ lưu URL HTTPS và trang nguồn; không tải ảnh từ máy chủ bên ngoài về server. URL có thể hết hạn hoặc bị chặn; giao diện thay ảnh lỗi bằng ảnh mặc định. Cần xác minh quyền sử dụng ảnh và không coi dẫn nguồn là giấy phép. Để triển khai ổn định, ưu tiên ảnh được cấp phép lưu trên hệ thống của cửa hàng.
- Chạy `python test/test_catalog_image_sources.py` và `python test/test_catalog_tools.py` để kiểm tra nhập ảnh và phân quyền trên DB tạm.

### Đồng bộ danh mục sang cơ sở dữ liệu khác (không phụ thuộc mã cũ)

Bộ `database/catalog_bundle.json` chứa 16 danh mục, 291 sản phẩm tham khảo, không có
ID cơ sở dữ liệu, mã vạch, tồn kho, tài khoản hoặc giao dịch. Bộ `catalog_image_sources.csv`
được nối với DB đích bằng tên + thương hiệu + quy cách đã chuẩn hóa Unicode; mã CSV chỉ
là mã tham chiếu nguồn. Không tự ghép tên gần giống hoặc ghi đè khi dữ liệu xung đột.

**Chạy thử trên DB tạm trước, dùng đường dẫn DB đích rõ ràng:**

```bash
source .venv/bin/activate
python script/import_catalog_bundle.py --db /tmp/tsa_catalog_test.db --with-images
python script/import_catalog_bundle.py --db /tmp/tsa_catalog_test.db --with-images --apply
python script/import_catalog_bundle.py --db /tmp/tsa_catalog_test.db --with-images
```

Lệnh đầu và cuối là xem trước, không ghi. Lần nhập lại phải không thêm sản phẩm/ảnh trùng.
DB mới do script tạo chỉ chứa danh mục, sản phẩm, ảnh đã chọn và tồn kho bằng 0; không
tạo tài khoản mẫu. Muốn tích hợp vào website đã chạy, chọn DB phát triển đã khởi tạo
của nhóm. Không nhập lên production trước khi xác minh hàng và ảnh thực tế.

- Mặc định giữ nguyên giá, mã vạch, trạng thái, tồn kho, dữ liệu giao dịch và danh mục
  của sản phẩm đã tồn tại; chỉ bổ sung thông tin đang trống. Nếu muốn đổi nhóm cho các
  sản phẩm đã tồn tại, kiểm tra danh sách `category_differences` và thêm `--reclassify`
  sau khi nhóm thống nhất. Không xóa danh mục ngoài bộ tham khảo.
- `--with-images` nhập ảnh tham khảo/ảnh minh họa; chỉ dùng khi đã xác nhận quyền sử dụng.
- `--apply` mới ghi thực tế; DB có sẵn được sao lưu trước khi ghi. Khi lỗi trùng tên, sai
  nhãn/quy cách hoặc khóa ngoại, toàn bộ giao dịch nhập bị hủy.
- Không chuyển mã sản phẩm giữa DB. JSON xuất cho AI dùng mã thực của DB hiện tại,
  phân biệt thực phẩm, nhóm nguyên liệu tiềm năng và sản phẩm có tồn kho. Chỉ lọc ứng
  viên theo `co_the_goi_y_theo_ton_kho`, không suy diễn thành phần/dị ứng, tính lại giá
  và tồn kho khi đặt hàng. Hàng phi thực phẩm và rau củ/trái cây nguyên vẹn không bị
  yêu cầu danh sách thành phần đóng gói. Các trường chưa có căn cứ vẫn để trống.

**Kiểm thử bổ sung:**
```bash
python test/test_catalog_bundle.py
python test/test_catalog_image_sources.py
python test/test_customer_feedback.py
python test/test_customer_http.py
python test/test_catalog_tools.py
```
