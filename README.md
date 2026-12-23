# System Monitor (PySide6 + MySQL)

Ứng dụng desktop giám sát máy tính: CPU, RAM, Swap, ổ đĩa, mạng, tiến trình; lưu lịch sử và cảnh báo vào MySQL.

## Cài đặt

```bash
python -m venv .venv
.venv\Scripts\activate          # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
```

MySQL: dùng máy chủ sẵn có, hoặc chạy nhanh bằng Docker:

```bash
docker compose up -d            # root / monitor123, cổng 3306
```

## Chạy

```bash
python main.py
```

Lần đầu chạy sẽ tạo `config.json`. Vào **Cài đặt** để nhập thông tin MySQL → *Kiểm tra kết nối* → *Lưu và áp dụng*.
Database và các bảng (`hosts`, `metrics`, `process_samples`, `alerts`) được tạo tự động. Không có MySQL thì ứng dụng vẫn chạy, chỉ không lưu lịch sử.

## Chức năng

| Trang | Nội dung |
|---|---|
| Tổng quan | 4 đồng hồ CPU/RAM/Ổ đĩa/Swap theo ngưỡng, CPU & RAM, băng thông, đọc/ghi đĩa, top tiến trình |
| CPU | Tổng tải, tải từng luồng, xung nhịp, so sánh luồng, context switch, interrupt |
| Bộ nhớ | Phân bổ RAM/Swap, RAM & Swap theo thời gian, top 10 tiến trình theo bộ nhớ |
| Ổ đĩa | Dung lượng từng phân vùng, tỉ lệ sử dụng, tốc độ đọc/ghi |
| Phân tích dung lượng | WizTree đơn giản: quét thư mục/ổ đĩa ở nền, dừng quét, sơ đồ khối dung lượng, xem sâu vào thư mục con, top 50 tệp lớn nhất |
| Mạng | Băng thông, lưu lượng theo card mạng, tỉ lệ nhận/gửi |
| Tiến trình | Bảng tìm kiếm/sắp xếp, kết thúc tiến trình, top CPU/RAM, trạng thái |
| Lịch sử | Từ MySQL: xu hướng 1 giờ → 30 ngày, trung bình/đỉnh CPU, theo giờ trong ngày, mạng, đĩa, tiến trình nặng nhất, chọn máy |
| Cảnh báo | Thống kê theo chỉ số, theo thời gian, tỉ trọng, nhật ký; thông báo khay hệ thống |
| Cài đặt | Kết nối MySQL, chu kỳ lấy mẫu/ghi, thời gian giữ dữ liệu, ngưỡng cảnh báo |

Nhiều máy có thể ghi chung một database; trang Lịch sử cho chọn máy theo hostname.

### Phân tích dung lượng (WizTree đơn giản)

Mở tab **Phân tích dung lượng**, chọn thư mục hoặc nhập đường dẫn gốc ổ đĩa (ví dụ `C:\`), rồi bấm **Quét**. Nhấp đúp thư mục trong bảng hoặc sơ đồ khối để xem sâu hơn; dùng **Lên một cấp** để quay lại. Bảng top 50 tệp lớn nhất luôn tính trên toàn bộ vùng quét; nhấp đúp tệp để mở thư mục chứa nó.

Quét chỉ đọc dữ liệu, không cần MySQL. Nút **Dừng** hủy lần quét hiện tại và giữ kết quả cũ. Kết quả là ảnh chụp tại thời điểm quét; bấm **Quét** để cập nhật. Dung lượng dựa trên kích thước logic của tệp, không phải số byte thực được cấp phát. Bỏ qua symlink/junction, đếm hard link theo từng tên tệp và báo số lỗi truy cập. Quét bằng cách duyệt thư mục thông thường, không dùng MFT như WizTree, nên quét cả ổ đĩa có thể lâu hơn.

Các bảng cuộn theo pixel, hỗ trợ làm mượt bằng con lăn chuột và giữ cuộn touchpad tự nhiên. Dữ liệu CPU/RAM/mạng cập nhật độc lập với danh sách tiến trình; lần tải danh sách tiến trình đầu tiên có thể mất vài giây trên Windows.

## Cấu trúc

```
main.py
app/
  config.py        cấu hình JSON
  collector.py     thu thập số liệu (psutil, chạy trên QThread)
  process_sampler.py lấy danh sách tiến trình trong tiến trình nền riêng
  disk_scan.py     quét dung lượng thư mục, tổng hợp và tìm top tệp lớn
  database.py      MySQL: schema, truy vấn, luồng ghi nền
  alerts.py        xét ngưỡng cảnh báo
  charts.py        biểu đồ QtCharts: line/area realtime, donut, gauge, bar
  widgets.py       card, stat card, page, chạy truy vấn bất đồng bộ
  theme.py         màu, QSS, định dạng số
  main_window.py
  pages/           các trang giao diện
```

## Kiểm tra

```bash
python -m unittest discover -s tests -v
```
