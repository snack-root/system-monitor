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
| Mạng | Băng thông, lưu lượng theo card mạng, tỉ lệ nhận/gửi |
| Tiến trình | Bảng tìm kiếm/sắp xếp, kết thúc tiến trình, top CPU/RAM, trạng thái |
| Lịch sử | Từ MySQL: xu hướng 1 giờ → 30 ngày, trung bình/đỉnh CPU, theo giờ trong ngày, mạng, đĩa, tiến trình nặng nhất, chọn máy |
| Cảnh báo | Thống kê theo chỉ số, theo thời gian, tỉ trọng, nhật ký; thông báo khay hệ thống |
| Cài đặt | Kết nối MySQL, chu kỳ lấy mẫu/ghi, thời gian giữ dữ liệu, ngưỡng cảnh báo |

Nhiều máy có thể ghi chung một database; trang Lịch sử cho chọn máy theo hostname.

## Cấu trúc

```
main.py
app/
  config.py        cấu hình JSON
  collector.py     thu thập số liệu (psutil, chạy trên QThread)
  database.py      MySQL: schema, truy vấn, luồng ghi nền
  alerts.py        xét ngưỡng cảnh báo
  charts.py        biểu đồ QtCharts: line/area realtime, donut, gauge, bar
  widgets.py       card, stat card, page, chạy truy vấn bất đồng bộ
  theme.py         màu, QSS, định dạng số
  main_window.py
  pages/           các trang giao diện
```
