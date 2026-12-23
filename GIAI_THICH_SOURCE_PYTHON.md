# Giải thích chi tiết mã nguồn System Monitor

**Tài liệu tự học và chuẩn bị thuyết trình cho Hoàng Đức Trình (23NS096), Đặng Quang Vinh (23NS099).**

Tài liệu được cập nhật ngày **23/12/2026**, theo mã nguồn hiện có: **10 tab**, tab phân tích dung lượng kiểu WizTree đơn giản, lấy danh sách tiến trình bằng tiến trình nền riêng, cuộn mượt và các bộ nhớ đệm giao diện. Các đoạn mã giải thích có thể được rút gọn và sẽ ghi rõ; phụ lục cuối trích nguyên bản các file Python hiện tại, kèm chỉ mục lớp/hàm và số dòng. Ví dụ tính toán là số liệu minh họa; kết quả kiểm tra thực tế được ghi riêng ở chương 30.

**Cách đọc cho người mới:** đọc chương 1, 3, 5 để hiểu kiến trúc; chương 8 và 14 để lần theo mẫu số liệu; chương 26–28 để học phần mới; chương 29 để hiểu tối ưu; cuối cùng đối chiếu mã đầy đủ ở chương 31. Tài liệu giữ phần nền tảng Python, MySQL, câu hỏi vấn đáp và kịch bản thuyết trình để bạn có thể học từ đầu.

## Mục lục

1. [Hiểu dự án trong 5 phút](#phan-01)
2. [Kiến thức Python cần biết](#phan-02)
3. [Kiến thức giao diện Qt và xử lý nền](#phan-03)
4. [Cấu trúc thư mục và trách nhiệm từng file](#phan-04)
5. [Luồng khởi động và luồng dữ liệu](#phan-05)
6. [main.py: điểm bắt đầu chương trình](#phan-06)
7. [config.py: cấu hình](#phan-07)
8. [collector.py: thu thập số liệu](#phan-08)
9. [alerts.py: thuật toán cảnh báo](#phan-09)
10. [database.py: cơ sở dữ liệu và luồng ghi](#phan-10)
11. [widgets.py: thành phần giao diện và tác vụ nền](#phan-11)
12. [theme.py: giao diện và định dạng](#phan-12)
13. [charts.py: toàn bộ hệ thống biểu đồ](#phan-13)
14. [main_window.py: bộ điều phối](#phan-14)
15. [pages/live.py: 5 trang giám sát trực tiếp](#phan-15)
16. [pages/processes.py: quản lý tiến trình](#phan-16)
17. [pages/history.py: lịch sử](#phan-17)
18. [pages/alerts.py: giao diện cảnh báo](#phan-18)
19. [pages/settings.py: cài đặt](#phan-19)
20. [Thư viện, Docker và cách chạy](#phan-20)
21. [Theo dấu 8 tình huống thực tế](#phan-21)
22. [Các giới hạn phải hiểu đúng](#phan-22)
23. [Kịch bản thuyết trình và demo](#phan-23)
24. [Câu hỏi vấn đáp và gợi ý trả lời](#phan-24)
25. [Bài tập tự kiểm tra và bảng thuật ngữ](#phan-25)
26. [process_sampler.py: lấy thông tin tiến trình bằng multiprocessing](#phan-26)
27. [disk_scan.py: thuật toán phân tích dung lượng](#phan-27)
28. [pages/storage.py: tab WizTree đơn giản](#phan-28)
29. [Giải thích các tối ưu giúp giao diện mượt hơn](#phan-29)
30. [Kiểm thử, cách kiểm chứng và giới hạn kết quả đo](#phan-30)
31. [Chỉ mục hàm và mã nguồn Python đầy đủ, đã cập nhật](#phan-31)

<a id="phan-01"></a>
## 1. Hiểu dự án trong 5 phút

### 1.1. Chương trình giải quyết vấn đề gì?

Máy tính đang dùng bao nhiêu CPU? RAM còn bao nhiêu? Ổ hệ thống có gần đầy không? Tiến trình nào dùng nhiều tài nguyên? Mạng đang nhận và gửi nhanh đến đâu? Những thời điểm nào đã xảy ra tình trạng vượt ngưỡng?

System Monitor đưa các thông tin đó lên một ứng dụng desktop có 10 màn hình. Có thể xem nó như một bảng đồng hồ theo dõi máy tính, bổ sung lưu lịch sử vào MySQL và thông báo khi tài nguyên vượt ngưỡng cấu hình.

**Câu giới thiệu có thể nói:** “Đề tài của nhóm em là ứng dụng giám sát tài nguyên máy tính bằng Python. Ứng dụng thu thập dữ liệu bằng psutil, hiển thị bằng PySide6 và Qt Charts, đồng thời có thể lưu dữ liệu và cảnh báo vào MySQL.”

### 1.2. Năm khối chính

| Khối | Ví dụ đời thường | Thành phần mã nguồn |
| --- | --- | --- |
| Thu thập | Người đọc đồng hồ | `Collector` trong `collector.py` |
| Điều phối | Người nhận số liệu rồi chuyển đúng nơi | `MainWindow` trong `main_window.py` |
| Hiển thị | Bảng đồng hồ | Các lớp `Page`, các trang và `charts.py` |
| Cảnh báo | Người kiểm tra số liệu có quá giới hạn | `AlertEngine` trong `app/alerts.py` |
| Lưu trữ | Người ghi sổ và kho lưu sổ | `DbWriter`, `Database`, MySQL |

### 1.3. Công thức mô tả toàn bộ chương trình

```text
Đọc cấu hình → Tạo cửa sổ → Bắt đầu lấy mẫu định kỳ
                                   ↓
                          Một gói số liệu (snap)
                                   ↓
                ┌──────────────────┼────────────────────┐
                ↓                  ↓                    ↓
          Cập nhật giao diện   Xét ngưỡng cảnh báo   Đến kỳ thì xếp hàng ghi
                                   ↓                    ↓
                         Nhật ký + thông báo       Luồng ghi → MySQL
                                                        ↓
                                                Tra cứu lịch sử
```

**Ba điểm cần nhớ:** dữ liệu lấy từ máy thật; MySQL phục vụ lưu và truy vấn lịch sử; việc đọc số liệu không phụ thuộc vào MySQL có đang kết nối thành công hay không.

### 1.4. Phân biệt các chỉ số

| Chỉ số | Ý nghĩa | Đơn vị và lưu ý |
| --- | --- | --- |
| CPU | Mức bận của bộ xử lý trong khoảng đo | `%`; CPU tổng trong dự án là trung bình các luồng logic |
| RAM | Bộ nhớ vật lý đang sử dụng | Byte và `%`; mã tính phần dùng bằng `total - available` |
| Swap | Phần bộ nhớ trao đổi mà hệ điều hành báo cáo | Byte và `%`; không đồng nhất với toàn bộ khái niệm bộ nhớ ảo |
| Dung lượng đĩa | Phần không gian lưu trữ đã dùng/còn trống | Byte, GB, `%` |
| Đọc/ghi đĩa | Lượng dữ liệu đọc/ghi trong một giây | Byte/giây; khác tỷ lệ dung lượng đầy |
| Tốc độ mạng | Lượng byte nhận/gửi trong một giây | B/s, KB/s, MB/s; không phải Mbps |
| Tổng lưu lượng | Bộ đếm tích lũy của hệ thống | Byte; khác tốc độ tức thời |
| Tiến trình | Một chương trình/đơn vị thực thi do hệ điều hành quản lý | Có PID, tên, CPU, RAM, trạng thái |
| Luồng | Một luồng thực thi bên trong tiến trình | Không nhầm với luồng CPU logic hoặc `QThread` của ứng dụng |

### 1.5. Mười tab hiện có và file chịu trách nhiệm

| Tab | Chức năng chính | Lớp / file cần đọc |
| --- | --- | --- |
| Tổng quan | Đồng hồ tài nguyên, biểu đồ gần đây, top CPU | `DashboardPage` trong `app/pages/live.py` |
| CPU | CPU tổng, từng luồng, xung nhịp, context switch và interrupt | `CpuPage` trong `app/pages/live.py` |
| Bộ nhớ | RAM/Swap và top tiến trình theo RSS | `MemoryPage` trong `app/pages/live.py` |
| Ổ đĩa | Dung lượng phân vùng và tốc độ đọc/ghi toàn hệ thống | `DiskPage` trong `app/pages/live.py` |
| Phân tích dung lượng | Quét thư mục, tổng byte, top 50 tệp, sơ đồ khối | `StoragePage` trong `app/pages/storage.py`, thuật toán ở `app/disk_scan.py` |
| Mạng | Tốc độ, bộ đếm tích lũy và phân bố theo card | `NetworkPage` trong `app/pages/live.py` |
| Tiến trình | Tìm kiếm, sort, pause và kết thúc tiến trình đã chọn | `ProcessesPage` trong `app/pages/processes.py` |
| Lịch sử | Truy vấn các mẫu đã lưu trong MySQL | `HistoryPage` trong `app/pages/history.py` |
| Cảnh báo | Thống kê và nhật ký cảnh báo | `AlertsPage` trong `app/pages/alerts.py` |
| Cài đặt | Cấu hình DB, nhịp lấy mẫu/ghi và ngưỡng | `SettingsPage` trong `app/pages/settings.py` |

**Ổ đĩa** trả lời “phân vùng đầy bao nhiêu, đang đọc/ghi nhanh thế nào”; **Phân tích dung lượng** trả lời “thư mục và tệp nào chiếm nhiều chỗ trong vùng đã chọn”. Hai tab lấy dữ liệu theo hai đường khác nhau và không thay thế nhau. Chi tiết phần mới nằm ở [chương 27](#phan-27) và [chương 28](#phan-28).

<a id="phan-02"></a>
## 2. Kiến thức Python cần biết để đọc source

### 2.1. Biến, kiểu dữ liệu và dictionary

```python
interval_ms = 1000                  # int: số nguyên
cpu = 54.2                          # float: số thực
name = "System Monitor"             # str: chuỗi
enabled = True                      # bool: đúng/sai
writer = None                       # Chưa có đối tượng
per_cpu = [30.0, 50.0, 60.0, 40.0]  # list: danh sách
thresholds = (70, 90)                # tuple: bộ giá trị
snap = {"cpu": 54.2, "ram": {"percent": 78.0}}
```

`snap` là dictionary: mỗi khóa ánh xạ tới một giá trị. `snap["cpu"]` lấy CPU; `snap["ram"]["percent"]` đi vào dictionary RAM rồi lấy tỷ lệ phần trăm. Tên `snap`, `s`, `data` ở các hàm khác nhau có thể cùng chỉ một loại gói số liệu.

`d["key"]` yêu cầu khóa tồn tại; `d.get("key", 0)` có giá trị mặc định nếu thiếu khóa. Trong dự án, cấu trúc gói dữ liệu do `Collector` tạo nên các trang thường truy cập trực tiếp bằng dấu ngoặc vuông.

### 2.2. Hàm, tham số, kết quả trả về

```python
def fmt_rate(value):
    return fmt_bytes(value, "/s")
```

`def` định nghĩa hàm. `value` là tham số đầu vào. `return` trả kết quả cho nơi gọi. `fmt_rate(2048)` gọi hàm và nhận chuỗi hiển thị tốc độ.

Hàm không có `return` tường minh vẫn trả `None`. Ví dụ các hàm cập nhật nhãn thường thay đổi giao diện thay vì trả dữ liệu mới.

### 2.3. Class, object, self, __init__ và kế thừa

```python
class CpuPage(Page):
    def __init__(self, info):
        super().__init__("CPU", info["cpu_model"])
        self.s_total = StatCard("Sử dụng")
```

- `class`: bản thiết kế đối tượng.
- `CpuPage(...)`: tạo một đối tượng theo bản thiết kế đó.
- `__init__`: phương thức khởi tạo chạy khi tạo đối tượng.
- `self`: đối tượng hiện tại; không phải từ khóa có phép thuật riêng mà là quy ước tên tham số.
- `self.s_total`: thuộc tính tồn tại để các phương thức khác tiếp tục dùng.
- `CpuPage(Page)`: kế thừa từ `Page`, nhận các khả năng như `row`, `add`, vùng cuộn.
- `super().__init__(...)`: gọi phần khởi tạo của lớp cha.

`info` dùng bên trong hàm là biến cục bộ; `self.info` giữ lại trên đối tượng. `self` trong `Collector` và `self` trong `MainWindow` thuộc hai đối tượng khác nhau.

### 2.4. Import và package

```python
import psutil
from PySide6.QtCore import QTimer
from .alerts import AlertEngine
from ..widgets import Page
```

`import` đưa mô-đun/lớp/hàm vào phạm vi sử dụng. Một dấu chấm nghĩa là package hiện tại; hai dấu chấm đi lên một cấp package. Hai file `__init__.py` đang rỗng, dùng để xác định các package `app` và `app.pages` theo cấu trúc dự án. Rỗng không có nghĩa là thiếu phần triển khai.

Chạy từ `main.py` ở thư mục gốc sẽ phù hợp với các import này; chạy thẳng một file con có import tương đối có thể không đúng ngữ cảnh package.

### 2.5. Điều kiện, vòng lặp và thoát sớm

```python
if db is None:
    return
for name, page in self.pages:
    page.receive_sample(snap)
```

`if` chỉ chạy khối lệnh khi điều kiện đúng; `for` duyệt các phần tử. Trong `for _, page`, dấu `_` là tên biến quy ước cho giá trị không cần dùng. `continue` bỏ qua lượt lặp hiện tại, `return` kết thúc cả hàm, `pass` không làm gì.

Thụt lề xác định khối lệnh trong Python. `self._tick % 10 == 0` dùng phép chia lấy dư để kiểm tra lượt thứ 0, 10, 20, 30... Trong mã hiện tại, điều kiện này phục vụ phân vùng/card mạng; danh sách tiến trình đã có cơ chế lấy riêng.

### 2.6. List comprehension và dictionary comprehension

```python
names = [p["name"] for p in top]
values = [p["cpu"] for p in top]
counts = {k: 0 for k in METRIC_NAMES}
```

Dòng đầu tương đương tạo danh sách rỗng, lặp qua `top`, rồi thêm tên từng tiến trình. Dòng cuối tạo dictionary với mỗi chỉ số ban đầu bằng 0. Đây là cách viết ngắn, không phải một loại dữ liệu mới.

`[[p["cpu"] for p in top]]` có hai lớp ngoặc vì biểu đồ nhận **danh sách các chuỗi dữ liệu**: lớp ngoài là các series, lớp trong là giá trị của từng series.

### 2.7. lambda, callback và sorted

```python
top = sorted(procs, key=lambda p: p["cpu"], reverse=True)[:8]
```

- `lambda p: p["cpu"]`: hàm nhỏ lấy CPU của một tiến trình làm khóa so sánh.
- `sorted`: tạo danh sách mới đã sắp xếp.
- `reverse=True`: lớn đến nhỏ.
- `[:8]`: lấy tối đa 8 phần tử đầu.

Callback là một hàm được đưa cho nơi khác gọi khi sự kiện xảy ra. `button.clicked.connect(self.save)` đưa hàm `save` vào kết nối; nếu viết `self.save()` thì gọi ngay và đưa kết quả trả về, không còn là ý nghĩa đăng ký xử lý sự kiện đó.

### 2.8. f-string và định dạng

```python
f"{cpu:.1f}%"        # Một số lẻ: 54.2%
f"{count:,}"         # Phân nhóm hàng nghìn
f"{hour:02d}"        # Ít nhất hai chữ số: 03
f"{when:%H:%M:%S}"   # Định dạng datetime
```

`f"...{biểu_thức}..."` chèn kết quả vào chuỗi. Dấu `:` bắt đầu quy tắc định dạng, không phải phép chia.

### 2.9. try/except và with

```python
try:
    usage = psutil.disk_usage(mount)
except (PermissionError, OSError):
    continue
```

Ngoại lệ là tình huống không thực hiện được thao tác: mất quyền, tiến trình đã thoát, mất kết nối... `try/except` cho phép xử lý tình huống đó. Không phải mọi lỗi đều được bắt trong mã hiện tại.

`with open(...) as f` quản lý tài nguyên khi ra khỏi khối lệnh. Với kết nối/cursor database, mã dùng context manager của PyMySQL để quản lý phạm vi sử dụng tài nguyên. Trong dự án `autocommit=True` được đặt rõ, nên không nên giải thích rằng mỗi khối `with` tự biến toàn bộ các câu lệnh thành một transaction nguyên khối.

### 2.10. Sao chép và tham chiếu

```python
cfg = copy.deepcopy(DEFAULTS)
```

Dictionary có thể chứa dictionary khác. `deepcopy` sao chép cả phần lồng nhau, để sửa cấu hình đang dùng không làm đổi cấu hình mặc định. `dict(cfg)` là sao chép nông; các giá trị lồng nhau nếu có vẫn có thể được chia sẻ.

`a is b` kiểm tra có cùng một đối tượng; `a == b` kiểm tra giá trị có bằng nhau. Trang tiến trình dùng `is` để nhận biết danh sách vẫn chính là bộ dữ liệu đã xử lý trước đó.

`value or 0` trả 0 khi `value` là giá trị falsy, ví dụ `None` hoặc 0. `if self.writer` kiểm tra đã có writer hay chưa. Dấu `_` đầu tên như `_ensure` chỉ quy ước thành phần nội bộ, không khóa quyền truy cập.

### 2.11. Một số cú pháp xuất hiện nhiều

| Cú pháp | Cách hiểu trong source |
| --- | --- |
| `@staticmethod` | Hàm đặt trong lớp nhưng không cần `self` |
| `@Slot(int)` | Khai báo một slot Qt nhận số nguyên |
| `*widgets` | Gom nhiều đối số vị trí vào một tuple |
| `**kw` | Gom/chuyển các đối số theo tên |
| `self._write(*pending)` | Bung tuple `(kind, data)` thành hai đối số |
| `zip(a, b)` | Ghép phần tử tương ứng; dừng khi dãy ngắn hơn hết |
| `enumerate(items)` | Duyệt đồng thời chỉ số và phần tử |
| `next(generator, None)` | Lấy phần tử đầu thỏa điều kiện, không có thì `None` |
| `getattr(self, "window", None)` | Đọc thuộc tính, không có thì dùng mặc định |
| `dict(alert, ts=...)` | Sao chép dictionary và thay/đặt giá trị `ts` |
| `a if condition else b` | Chọn một trong hai giá trị theo điều kiện |
| `Qt.AlignRight \| Qt.AlignVCenter` | Kết hợp các cờ căn lề bằng phép OR bit |

<a id="phan-03"></a>
## 3. Kiến thức Qt và xử lý nền

### 3.1. Widget và layout

Widget là thành phần giao diện: nhãn `QLabel`, nút `QPushButton`, ô nhập `QLineEdit`, bảng `QTableView`, vùng chứa `QWidget`... Layout xếp chúng: `QVBoxLayout` theo chiều dọc, `QHBoxLayout` theo chiều ngang, `QGridLayout` theo hàng/cột, `QFormLayout` theo nhãn/trường nhập.

`addWidget(w, 1)` thêm widget với hệ số giãn. Hệ số này là tỷ lệ chia chỗ còn lại, không phải kích thước pixel. `setMinimumHeight` là chiều cao tối thiểu, không cố định mọi kích thước.

### 3.2. QApplication và event loop

`QApplication` quản lý ứng dụng Qt. `app.exec()` chạy vòng lặp sự kiện: tiếp nhận thao tác chuột, bàn phím, vẽ giao diện, timeout và lời gọi được chuyển giữa các luồng. Không có vòng lặp này, cửa sổ không có cơ chế xử lý tương tác bình thường.

Không dùng `while True` lấy dữ liệu và `sleep` ngay trên luồng giao diện, vì nó sẽ cản vòng lặp xử lý các sự kiện khác.

### 3.3. Signal và slot

```python
sampled = Signal(dict)
self.collector.sampled.connect(self.on_sample)
self.sampled.emit(snap)
```

`Signal(dict)` khai báo tín hiệu mang dictionary. `connect` nối tín hiệu với hàm nhận. `emit` phát tín hiệu. Phương thức nhận thường được gọi là slot; trong PySide6 có thể kết nối nhiều callable Python mà không phải hàm nào cũng được trang trí `@Slot` trong source.

Ví dụ đời thường: bộ thu thập gửi phiếu số liệu; cửa sổ chính đăng ký nhận phiếu. Bộ thu thập không cần biết cách vẽ biểu đồ.

### 3.4. Luồng giao diện và luồng nền

| Nhóm thực thi | Công việc |
| --- | --- |
| Luồng GUI chính | Tạo widget, nhận tương tác, cập nhật nhãn/biểu đồ, điều phối mẫu và xét cảnh báo |
| `QThread` chứa `Collector` | Timer đọc CPU/RAM/mạng/đĩa và lấy snapshot tiến trình có sẵn từ queue |
| Tiến trình con `SystemMonitorProcessSampler` | Chạy các truy vấn psutil về danh sách tiến trình trong bộ thông dịch Python riêng |
| `ScanThread` của tab dung lượng | Duyệt thư mục bằng `os.scandir`, tổng hợp kích thước và trả kết quả |
| `DbWriter` kế thừa `QThread` | Vòng lặp lấy hàng đợi và ghi MySQL |
| Các tác vụ `QThreadPool` | Truy vấn lịch sử/cảnh báo, kiểm tra kết nối, xóa cảnh báo |

**Không khẳng định toàn bộ ứng dụng chỉ có đúng 3 luồng hoặc tất cả worker đều là thread.** Hiện có thêm tiến trình con lấy thông tin tiến trình; khi quét dung lượng mới có ScanThread, còn thread pool có thể dùng thêm luồng. Số ngữ cảnh thực thi thay đổi theo chức năng đang dùng.

`Collector` là `QObject`, được `moveToThread` sang luồng nền. Timer được tạo trong `start`, sau khi luồng bắt đầu, để thuộc đúng luồng. GUI không được cập nhật trực tiếp từ `sample`; tín hiệu chuyển gói dữ liệu cho cửa sổ nhận.

`DbWriter` dùng cách khác: kế thừa `QThread`, ghi đè `run`, thực hiện vòng lặp của riêng nó. `push_metric` được gọi từ GUI chỉ xếp hàng bằng `queue.Queue`, còn truy vấn ghi thực sự nằm trong `run`.

### 3.5. QTimer khác QThread thế nào?

`QTimer` lên lịch gọi hàm sau các khoảng thời gian; tự nó không tạo luồng. `QThread` tạo ngữ cảnh thực thi nền. Dự án kết hợp chúng: timer sống trong luồng của Collector.

Chu kỳ 1000 ms là yêu cầu lên lịch khoảng 1 giây, không phải bảo đảm đo đúng từng mili giây. Thời gian công việc và lịch hệ điều hành có thể làm các lần gọi lệch nhau; vì vậy công thức tốc độ dùng thời gian đo thực tế.

### 3.6. Luồng Python có phải luôn tăng tốc CPU?

Không. Trong môi trường CPython thông thường có GIL, không thể suy ra nhiều thread luôn làm tính toán Python nặng nhanh hơn. Các QThread chủ yếu tách công việc đọc hệ thống/chờ database khỏi GUI. Riêng truy vấn danh sách tiến trình được tách tiếp sang `multiprocessing.Process`, có bộ thông dịch và GIL riêng trong CPython có GIL, để giảm việc tranh thời gian chạy Python với GUI. Điều đó không bảo đảm mọi API hệ điều hành sẽ nhanh hơn hoặc máy luôn đạt một mức FPS cố định.

<a id="phan-04"></a>
## 4. Cấu trúc dự án

```text
system-monitor/
├── main.py                  Điểm khởi động; bảo vệ entry point khi spawn
├── requirements.txt         PySide6, psutil, PyMySQL
├── docker-compose.yml       MySQL tùy chọn
├── config.json              Cấu hình được lưu khi chạy; không chép vào phụ lục
├── picture/                 Các ảnh demo đã chụp
├── tests/
│   ├── test_disk_scan.py    Kiểm tra thuật toán quét dung lượng
│   ├── test_process_sampler.py  Kiểm tra lấy dữ liệu và vòng đời worker
│   └── test_ui_updates.py   Kiểm tra cache, cập nhật tab và cuộn
└── app/
    ├── __init__.py
    ├── config.py            Đọc/ghi và trộn cấu hình
    ├── collector.py         Tạo snapshot tài nguyên hệ thống trên QThread
    ├── process_sampler.py   Lấy danh sách tiến trình trong process riêng
    ├── disk_scan.py         Thuật toán quét thư mục, không phụ thuộc Qt
    ├── alerts.py            Xét điều kiện phát cảnh báo
    ├── database.py          Schema, truy vấn và luồng ghi
    ├── widgets.py           Card, Page, cuộn mượt và trợ giúp tác vụ nền
    ├── theme.py             Màu, QSS, định dạng số
    ├── charts.py            Biểu đồ và bộ nhớ đệm phục vụ hiển thị
    ├── main_window.py       Cửa sổ và điều phối
    └── pages/
        ├── __init__.py
        ├── live.py          Tổng quan, CPU, bộ nhớ, ổ đĩa, mạng
        ├── storage.py       Tab phân tích dung lượng kiểu WizTree đơn giản
        ├── processes.py     Bảng và thao tác tiến trình
        ├── history.py       Tra cứu MySQL
        ├── alerts.py        Màn hình cảnh báo
        └── settings.py      Màn hình cài đặt
```

Chú ý hai file trùng tên `alerts.py`: `app/alerts.py` quyết định **khi nào có cảnh báo**, `app/pages/alerts.py` quyết định **cảnh báo được trình bày thế nào**.

Không có Django, Flask, React, SQLite hay Matplotlib trong phần triển khai này. Đây là ứng dụng desktop Qt, không có web API trung gian trong source.

<a id="phan-05"></a>
## 5. Luồng khởi động và luồng dữ liệu

### 5.1. Thứ tự khởi động

1. Python chạy `main.py` và các import được thực hiện.
2. Điều kiện `__name__ == "__main__"` gọi `freeze_support()` rồi `main()`. Các import GUI nằm trong `main()` để tiến trình lấy thông tin không phải tự nạp toàn bộ GUI khi spawn.
3. Tạo `QApplication`, đặt phong cách Fusion, palette, QSS và icon.
4. `load_config()` lấy cấu hình mặc định và ghi đè bằng file JSON nếu có.
5. Nếu chưa có file, `save_config(cfg)` tạo nó.
6. Tạo `MainWindow(cfg)`: lấy thông tin máy, tạo cảnh báo, tạo đủ 10 trang, nối sự kiện.
7. Tạo Collector, chuyển sang QThread, bắt đầu luồng; `Collector.start()` khởi chạy thêm ProcessSampler rồi mới thiết lập timer.
8. Khởi động writer nếu bật ghi MySQL.
9. `window.show()` hiện cửa sổ.
10. `app.exec()` tiếp tục xử lý sự kiện cho tới khi ứng dụng kết thúc.

Một số tín hiệu có thể được phát từ luồng nền trong giai đoạn khởi tạo; các phản hồi GUI được xử lý qua cơ chế sự kiện Qt. Không nên tưởng tượng từng bước nền luôn tuần tự tuyệt đối với bước GUI.

### 5.2. Mỗi khi có một mẫu số liệu

```mermaid
sequenceDiagram
    participant T as QTimer trong luồng Collector
    participant C as Collector
    participant W as MainWindow trên GUI
    participant P as Các trang và biểu đồ
    participant A as AlertEngine
    participant D as DbWriter
    participant M as MySQL
    T->>C: sample()
    C->>C: Đọc psutil và tính chênh lệch bộ đếm
    C->>C: poll queue, giữ snapshot tiến trình mới nhất nếu có
    C-->>W: sampled.emit(snap)
    W->>P: receive_sample(snap)
    P->>P: Giữ mẫu mới; trang ẩn chỉ lưu dữ liệu cần thiết
    opt Đủ thời gian ghi và có writer
        W->>D: push_metric(snap)
        D->>M: Ghi trong luồng nền
    end
    W->>A: check(snap)
    A-->>W: Danh sách cảnh báo mới
    W->>P: Thêm cảnh báo phiên hiện tại
    opt Có cảnh báo và có writer
        W->>D: push_alert(alert)
        D->>M: Ghi cảnh báo trong luồng nền
    end
```

Nếu trình xem Markdown không hỗ trợ Mermaid, có thể đọc sơ đồ chữ ở mục 1.3.

### 5.3. Những nhịp thời gian khác nhau

| Hoạt động | Cơ chế trong source | Với cấu hình mặc định |
| --- | --- | --- |
| Lấy mẫu chính | `QTimer` của Collector | Khoảng 1 giây |
| Quét tiến trình | Vòng lặp process riêng, `stop.wait(max(1, 3-D))` | Nhắm khoảng 3 giây nếu lần quét nhanh; lâu hơn nếu truy vấn chậm |
| Nhận snapshot tiến trình | `process_sampler.poll()` trong mỗi mẫu Collector | Không đợi truy vấn; chưa có kết quả thì tái dùng danh sách cũ |
| Quét dung lượng | Người dùng bấm Quét, chạy ScanThread | Theo yêu cầu; không tự chạy mỗi giây |
| Quét phân vùng/card mạng | `_tick % 10 == 0` | Ngay mẫu đầu rồi khoảng 10 chu kỳ |
| Xếp hàng ghi metric | So sánh timestamp với `last_log` | Đến kỳ khoảng 5 giây; không lấy trung bình 5 mẫu |
| Tải lại trang lịch sử | Timer và sự kiện mở trang/nút bấm | Timer 60 giây, chỉ truy vấn khi trang hiện |
| Thử kết nối DB sau lỗi | `_last_try` trong writer | Hạn chế lần tạo kết nối mới khoảng 5 giây |
| Xóa dữ liệu quá hạn | `_last_cleanup` sau ghi thành công | Kiểm tra cách nhau ít nhất 3600 giây |

Đổi lấy mẫu thành 2000 ms làm phân vùng/card mạng được quét khoảng 20 giây một lần, vì số 10 là **số chu kỳ**. Vòng lặp lấy tiến trình chạy độc lập nên không tự chuyển thành quét 6 giây; chỉ thời điểm Collector nhận kết quả từ queue chuyển sang nhịp 2 giây. Gọi `D` là thời gian xử lý một lượt trong worker, chu kỳ worker xấp xỉ `D + max(1, 3-D)` giây.

<a id="phan-06"></a>
## 6. main.py: điểm bắt đầu

### 6.1. QApplication(sys.argv)

`sys.argv` là các tham số dòng lệnh. Một ứng dụng Qt Widgets cần đối tượng `QApplication` để quản lý môi trường GUI. Biến `app` trong hàm là đối tượng ứng dụng, khác với package Python cũng tên `app`.

### 6.2. Tạo giao diện chung

`setApplicationName` đặt tên ứng dụng; `setStyle("Fusion")` chọn phong cách widget. `QPalette` xác định các màu nền/chữ/chọn. `setStyleSheet(QSS)` áp dụng bảng kiểu trong `theme.py`. `setWindowIcon(app_icon())` dùng icon do mã tự vẽ.

Palette là bộ màu theo vai trò; QSS quy định chi tiết theo loại widget/tên đối tượng. Một số quy tắc QSS có thể quyết định cách hiển thị cụ thể hơn màu palette.

### 6.3. Cấu hình và cửa sổ

```python
cfg = load_config()
if not CONFIG_PATH.exists():
    save_config(cfg)
window = MainWindow(cfg)
window.show()
sys.exit(app.exec())
```

Đọc lần lượt: có cấu hình → đảm bảo có file lần chạy đầu → tạo cửa sổ → hiện cửa sổ → chạy event loop → đưa mã thoát về hệ điều hành. Biến `window` giữ tham chiếu cửa sổ trong khi event loop chạy.

### 6.4. Điều kiện __main__, freeze_support và import GUI

```python
if __name__ == "__main__":
    from multiprocessing import freeze_support

    freeze_support()
    main()
```

Khi chạy trực tiếp `main.py`, nhánh này khởi động ứng dụng. Khi được import trong cơ chế spawn, mã không được tự tạo thêm cửa sổ rồi tiếp tục tạo thêm process vô hạn. Đây là lý do bảo vệ entry point trở nên đặc biệt quan trọng sau khi có multiprocessing.

`freeze_support()` hỗ trợ trường hợp chạy bằng chương trình được đóng gói; nó không thay thế điều kiện `__main__`, không tự đóng gói chương trình và không tạo worker thay `ProcessSampler.start()`.

Các import `PySide6`, `MainWindow`, cấu hình và theme đã được đặt trong `main()`. Tiến trình con chỉ cần đọc hệ thống nên không phải nhập toàn bộ cây widget chỉ vì Python nạp lại module khởi động. Xem chương 26 để hiểu `spawn` và target của worker.

**Cách nói:** “main.py khởi tạo ứng dụng và bảo vệ entry point cho multiprocessing. Collector tạo mẫu tổng; một process riêng chịu trách nhiệm truy vấn danh sách tiến trình.”

<a id="phan-07"></a>
## 7. app/config.py: đọc, ghi và trộn cấu hình

### 7.1. CONFIG_PATH

```python
CONFIG_PATH = Path(__file__).resolve().parent.parent / "config.json"
```

`__file__` là đường dẫn file Python hiện tại; `resolve()` chuyển sang đường dẫn đã phân giải; `.parent` lần đầu là thư mục `app`, lần hai là thư mục gốc dự án; `/ "config.json"` ghép đường dẫn. Nhờ dựa vào vị trí source, đường dẫn cấu hình không phụ thuộc hoàn toàn vào thư mục terminal đang đứng.

### 7.2. DEFAULTS

| Khóa | Mặc định | Ý nghĩa |
| --- | --- | --- |
| `database.enabled` | `True` | Có tạo writer ghi MySQL |
| `database.host`, `port` | `127.0.0.1`, `3306` | Địa chỉ/cổng MySQL |
| `database.user` | `root` | Tài khoản cấu hình mặc định |
| `database.password` | Chuỗi rỗng | Không tự đọc mật khẩu từ Docker Compose |
| `database.database` | `system_monitor` | Tên database |
| `sample_interval_ms` | `1000` | Chu kỳ lấy mẫu theo ms |
| `log_interval_s` | `5` | Chu kỳ xếp hàng ghi metric theo giây |
| `retention_days` | `30` | Số ngày giữ các bản ghi đo/cảnh báo |
| `alert_sustain` | `3` | Số mẫu vượt ngưỡng liên tiếp trước khi được xét phát |
| `alert_cooldown_s` | `120` | Khoảng chờ trước khi nhắc lại cùng/giảm mức |
| `thresholds.cpu` | `[70, 90]` | CPU cảnh báo/nguy hiểm |
| `thresholds.ram` | `[75, 90]` | RAM cảnh báo/nguy hiểm |
| `thresholds.disk` | `[85, 95]` | Dung lượng phân vùng chính cảnh báo/nguy hiểm |
| `thresholds.swap` | `[60, 85]` | Swap cảnh báo/nguy hiểm |

Các giá trị trên là mặc định trong source; file `config.json` của người dùng có thể đã thay đổi chúng.

### 7.3. _merge(base, extra)

Hàm duyệt từng cặp khóa/giá trị trong `extra`. Nếu giá trị ở hai phía đều là dictionary thì gọi đệ quy để trộn sâu; ngược lại thay giá trị của `base` bằng giá trị mới.

Ví dụ mặc định `database` có cả `host`, `port`, `user`; file JSON chỉ đổi `host`. Trộn sâu giữ `port`, `user` mặc định. Thay toàn bộ `database` bằng một dictionary chỉ có `host` sẽ làm mất các khóa khác, vì vậy cần `_merge`.

Hàm **thay đổi trực tiếp** `base`, đồng thời trả `base`. Không có bước kiểm tra đầy đủ kiểu dữ liệu và miền giá trị cho mọi khóa.

### 7.4. load_config()

1. Tạo bản sao sâu `DEFAULTS`.
2. Nếu có file, đọc UTF-8, chuyển JSON thành đối tượng Python bằng `json.loads`.
3. Trộn vào cấu hình mặc định.
4. Nếu gặp lỗi I/O hoặc `ValueError` trong khối đọc/trộn thì bỏ qua lỗi đó.
5. Trả cấu hình.

Không được nói “JSON sai dạng nào chương trình cũng tự sửa”. Ví dụ JSON hợp lệ về cú pháp nhưng cấu trúc gốc là list thay vì dict có thể gây lỗi không thuộc các loại đang bắt. Cấu hình kiểu sai cũng có thể lỗi ở phần sử dụng sau đó.

### 7.5. save_config(cfg)

`json.dumps(cfg, indent=2, ensure_ascii=False)` chuyển cấu hình thành chuỗi JSON dễ đọc và giữ ký tự Unicode. `write_text(..., encoding="utf-8")` ghi ra file. Hàm không tự bắt lỗi ghi file.

**Cách nói:** “Cấu hình được tách khỏi mã chương trình. Nhóm em dùng JSON để lưu các tham số và dùng deepcopy cùng hàm trộn đệ quy để giữ các giá trị mặc định chưa được thay đổi.”

<a id="phan-08"></a>
## 8. app/collector.py: nơi tạo ra số liệu

### 8.1. Ba hàm lấy thông tin nền

**`cpu_model()`**: nếu là Windows thì đọc tên CPU trong Registry bằng `winreg`; nếu có `/proc/cpuinfo` thì đọc dòng `model name`; cuối cùng dùng `platform.processor()` hoặc `"Unknown CPU"`. Đây là các nhánh dự phòng cho môi trường khác nhau, không phải mọi máy đều chạy cả ba nhánh thành công.

**`host_info()`**: trả dictionary tên máy, chuỗi hệ điều hành, CPU model, số luồng logic, số nhân vật lý, RAM tổng, thời điểm khởi động và phiên bản Python. `or 1` dùng dự phòng khi không lấy được số nhân/luồng.

**`main_mount()`**: Windows lấy ổ hệ thống từ biến môi trường `SystemDrive` rồi thêm dấu gạch chéo; hệ khác trả `/`. Hàm không mặc định mọi máy đều phải cài hệ điều hành trên `C:`.

### 8.2. Collector.__init__()

| Thuộc tính | Mục đích |
| --- | --- |
| `interval_ms` | Chu kỳ timer |
| `timer` | Chưa tạo timer cho tới `start` |
| `cores` | Số luồng CPU logic để chuẩn hóa CPU tiến trình |
| `mount` | Phân vùng hệ thống cần ưu tiên |
| `_prev` | Bộ đếm lần đo trước |
| `_tick` | Số lượt lấy mẫu đã đi qua |
| `_processes` | Danh sách tiến trình được lưu tạm |
| `_partitions` | Danh sách phân vùng được lưu tạm |
| `_net_if` | Thống kê card mạng được lưu tạm |
| `process_sampler` | Đối tượng điều khiển process con và hàng đợi kết quả |

`sampled = Signal(dict)` được khai báo ở cấp lớp để Qt quản lý tín hiệu cho các đối tượng Collector.

### 8.3. start(), set_interval(), stop()

`start()` gọi `self.process_sampler.start()` để tạo process lấy tiến trình, sau đó gọi `psutil.cpu_percent(percpu=True)` để bắt đầu mốc đo CPU, lưu bộ đếm đầu tiên, tạo `QTimer(self)`, nối `timeout` với `sample` và chạy timer.

`set_interval(ms)` cập nhật thuộc tính và chu kỳ timer nếu đã có. `stop()` dừng timer nếu đã có, rồi dừng ProcessSampler và thu hồi tài nguyên liên quan. Các phương thức này được khai báo slot để sử dụng trong cơ chế Qt, đặc biệt khi gọi qua luồng.

### 8.4. _counters(): bộ đếm tích lũy

Hàm đọc:

- `psutil.net_io_counters()`: tổng byte gửi/nhận.
- `psutil.disk_io_counters()`: tổng byte đọc/ghi; nếu không có đối tượng đĩa thì dùng 0.
- `psutil.cpu_stats()`: tổng context switch và interrupt.
- `time.monotonic()`: mốc thời gian dùng đo khoảng chênh lệch.

**Bộ đếm không phải tốc độ.** Nếu tổng byte nhận hôm nay là 1 GB, không có nghĩa tốc độ hiện tại là 1 GB/s. Cần so sánh hai lần đọc.

### 8.5. Công thức tính tốc độ trong sample()

```python
now, prev = self._counters(), self._prev
dt = max(now["t"] - prev["t"], 1e-3)
rate = lambda k: max(now[k] - prev[k], 0) / dt
self._prev = now
```

`dt` là thời gian thực sự giữa hai lần đo; `1e-3` là 0,001 giây, tránh mẫu số quá nhỏ hoặc bằng 0. `max(chênh_lệch, 0)` không cho hiển thị tốc độ âm nếu bộ đếm giảm/reset.

Ví dụ tổng byte nhận lần trước 10.000.000, lần này 12.097.152; chênh lệch thời gian 2 giây:

```text
Tốc độ nhận = (12.097.152 - 10.000.000) / 2
            = 1.048.576 B/s
            = 1,0 MB/s theo cách chia 1024 của ứng dụng
```

Cùng công thức được dùng cho đọc/ghi đĩa, context switch/giây và interrupt/giây.

`time.monotonic()` phù hợp cho đo độ dài khoảng thời gian vì không bị chỉnh như đồng hồ lịch. `time.time()` dùng làm timestamp để ghi dữ liệu và quy đổi ngày giờ. Source vẫn dùng `time.time()` cho một số khoảng chờ/cooldown, vì vậy không phải mọi phép đo thời gian đều đã dùng monotonic.

### 8.6. Danh sách tiến trình hiện do process riêng tạo

`Collector` hiện **không còn phương thức `_scan_processes()`**. Việc duyệt `psutil.process_iter(attrs)` chuyển sang hàm `sample_processes(cores, stop)` trong `app/process_sampler.py`.

Collector chỉ thực hiện:

```python
processes = self.process_sampler.poll()
if processes is not None:
    self._processes = processes
```

`poll()` trả dữ liệu đã sẵn sàng, không đứng đợi một lần truy vấn hệ điều hành hoàn tất. `None` nghĩa là chưa nhận được kết quả mới; một danh sách rỗng `[]` vẫn là kết quả hợp lệ và sẽ thay danh sách cũ. Khi chưa có gì từ worker ở lần đầu, `_processes` vẫn là `[]`, nên số tiến trình và số luồng trong snapshot ban đầu có thể bằng 0 dù CPU/RAM đã cập nhật.

Giá trị CPU từng tiến trình vẫn được tính bằng `proc.cpu_percent(None) / cores`. Ví dụ máy có 8 luồng logic, psutil trả 160% thì giao diện hiển thị khoảng 20% tổng năng lực. RSS là byte RAM resident; `mem` là phần trăm RAM. Lần đo CPU đầu của một tiến trình có thể chưa có mốc so sánh có ý nghĩa.

Chi tiết từng trường, queue, chu kỳ và quy trình dừng process được giải thích ở **chương 26**.

### 8.7. _scan_partitions()

Duyệt `disk_partitions(all=False)`, bỏ CD-ROM và mục không có kiểu filesystem. Với mỗi mountpoint đọc tổng/đã dùng/còn trống/phần trăm bằng `disk_usage`. Nếu không có quyền hoặc lỗi hệ thống thì bỏ qua phân vùng đó.

Một phần tử kết quả có các khóa `device`, `mount`, `fstype`, `total`, `used`, `free`, `percent`. Mountpoint là vị trí truy cập phân vùng, ví dụ `C:\\` hoặc `/`.

### 8.8. _scan_interfaces()

Lấy trạng thái card mạng và bộ đếm theo card. Chỉ giữ card đang `isup` và có bộ đếm gửi hoặc nhận khác 0. Mỗi card lưu `sent`, `recv`, `speed`.

`speed` được thu thập nhưng giao diện hiện tại không dùng trường này để hiển thị tốc độ tức thời. `sent`/`recv` ở đây là số tích lũy, còn tốc độ mạng toàn máy được tính ở `sample()`.

### 8.9. Tần suất quét và tái dùng dữ liệu

```python
processes = self.process_sampler.poll()
if processes is not None:
    self._processes = processes
if self._tick % 10 == 0:
    self._partitions = self._scan_partitions()
    self._net_if = self._scan_interfaces()
self._tick += 1
```

CPU/RAM được đọc mỗi mẫu. Phân vùng/card mạng được đọc ngay lượt `_tick == 0`, sau đó mỗi 10 chu kỳ timer. Danh sách tiến trình chỉ được thay khi process riêng đã cung cấp snapshot mới.

Điều này tạo một snapshot tổng hợp từ dữ liệu có **độ mới khác nhau**: CPU có thể vừa đo, nhưng danh sách tiến trình vẫn là kết quả lần quét trước. Không nên nói mọi trường trong `snap` đều được đọc đồng thời từ hệ điều hành hoặc đều mới chính xác mỗi giây.

`_processes` giữ nguyên cùng đối tượng danh sách khi chưa có kết quả mới, giúp trang tiến trình dùng kiểm tra `is self.last` để bỏ qua reset bảng. Khi nhận qua multiprocessing queue, danh sách mới được giải tuần tự hóa trong process chính; nó không phải vùng nhớ Python dùng chung với process con.

### 8.10. CPU, RAM, Swap, pin và ổ hệ thống

- CPU tổng bằng trung bình danh sách `per_cpu`; từng phần tử là một CPU logic.
- `psutil.cpu_freq()` có thể không có kết quả nên xung nhịp dự phòng bằng 0.
- RAM dùng bằng `vm.total - vm.available`; available là lượng hệ điều hành có thể cấp phát, không chỉ số byte hoàn toàn chưa dùng.
- Tìm phân vùng có mountpoint khớp ổ hệ thống, so sánh không phân biệt hoa thường; không tìm thấy thì lấy phân vùng đầu tiên; không có phân vùng thì dùng tỷ lệ 0.
- Pin được đọc nếu API và phần cứng hỗ trợ; một số lỗi hỗ trợ pin được bắt để tiếp tục.

### 8.11. Hợp đồng dữ liệu snap

| Khóa | Kiểu/đơn vị | Nơi sử dụng chính |
| --- | --- | --- |
| `ts` | float, Unix timestamp giây | Mọi biểu đồ, lịch ghi, DB |
| `cpu` | float, `%` | Tổng quan, CPU, cảnh báo, DB |
| `per_cpu` | list `%` | Biểu đồ từng luồng |
| `freq`, `freq_max` | MHz | Trang CPU |
| `ctx_rate`, `irq_rate` | Số sự kiện/giây | Trang CPU |
| `ram` | dict total/used/available byte, percent `%` | Tổng quan, RAM, cảnh báo, DB |
| `swap` | dict total/used byte, percent `%` | Tổng quan, RAM, cảnh báo, DB |
| `partitions` | list dictionary phân vùng | Trang ổ đĩa |
| `disk_main` | `%` phân vùng chính | Đồng hồ và cảnh báo đĩa, DB |
| `disk_main_mount` | Chuỗi mountpoint | Nhãn ổ hệ thống |
| `disk_read`, `disk_write` | B/s | Biểu đồ và DB |
| `disk_read_total`, `disk_write_total` | Byte tích lũy | Nhãn tổng đọc/ghi |
| `net_up`, `net_down` | B/s | Biểu đồ và DB |
| `net_sent_total`, `net_recv_total` | Byte tích lũy | Nhãn tổng, biểu đồ tỷ trọng |
| `interfaces` | dict theo tên card | Trang mạng |
| `processes` | list dictionary tiến trình | Các bảng/top và top 5 lưu DB |
| `proc_count` | int | Tổng quan và DB |
| `threads` | Tổng thread của các tiến trình thu được | Tổng quan |
| `uptime` | Giây kể từ boot | Tổng quan |
| `battery` | dict percent/plugged hoặc `None` | Tổng quan |

`self.sampled.emit({...})` phát gói này đi. Collector không gọi SQL và không tự vẽ biểu đồ. Đó là ranh giới trách nhiệm cần giải thích rõ.

**Cách nói:** “Collector lấy dữ liệu bằng psutil ở luồng riêng. Các bộ đếm mạng và đĩa được chuyển thành tốc độ bằng chênh lệch bộ đếm chia thời gian thực tế. Sau đó em gom dữ liệu vào dictionary và phát signal cho cửa sổ chính.”

<a id="phan-09"></a>
## 9. app/alerts.py: thuật toán phát cảnh báo

### 9.1. Các dictionary tra cứu

`METRIC_NAMES` chuyển khóa kỹ thuật thành tên hiển thị. `LEVEL_NAMES` chuyển `warning`/`critical` thành tiếng Việt. `RANK` đặt thứ tự `ok=0`, `warning=1`, `critical=2` để biết mức sau có nghiêm trọng hơn mức trước hay không.

### 9.2. Trạng thái của AlertEngine

`__init__()` gọi `configure` rồi tạo `streak` và `last` riêng cho từng chỉ số.

- `streak[metric]`: số mẫu liên tiếp chưa trở về bình thường.
- `last[metric] = (timestamp, level)`: thời điểm và mức cảnh báo đã phát gần nhất.
- `configure(cfg)`: cập nhật ngưỡng, số mẫu duy trì tối thiểu ít nhất 1 và cooldown. Hàm này không xóa toàn bộ `streak`/`last` khi áp dụng cấu hình mới.
- `values(snap)`: static method lấy bốn tỷ lệ CPU, RAM, đĩa chính, Swap thành dictionary phẳng.

### 9.3. check(snap) theo từng bước

1. Tạo danh sách kết quả `out` rỗng, lấy thời gian hiện tại.
2. Duyệt từng chỉ số và xác định mức bằng `theme.level_for`.
3. Nếu bình thường: đặt streak về 0. Chỉ đặt mức ghi nhớ về `ok` khi khoảng từ lần phát cũ đã lớn hơn cooldown, rồi sang chỉ số tiếp theo.
4. Nếu vượt: tăng streak.
5. Nếu chưa đủ số mẫu duy trì: bỏ qua phát lần này.
6. Nếu đủ: phát khi mức hiện tại lớn hơn mức đã phát trước đó **hoặc** đã hết cooldown.
7. Chọn ngưỡng tương ứng và tạo dictionary cảnh báo.
8. Trả danh sách cảnh báo mới; không tự hiện hộp thoại và không tự ghi database.

### 9.4. Ví dụ với CPU mặc định

Ngưỡng 70/90, duy trì 3 mẫu, khoảng chờ 120 giây; giả sử ban đầu chưa có cảnh báo:

| Mẫu | CPU | Mức | Streak | Kết quả |
| --- | --- | --- | --- | --- |
| 1 | 65 | ok | 0 | Không phát |
| 2 | 75 | warning | 1 | Chưa đủ mẫu |
| 3 | 78 | warning | 2 | Chưa đủ mẫu |
| 4 | 80 | warning | 3 | Phát warning |
| 5 | 81 | warning | 4 | Chưa hết cooldown, không nhắc lại |
| 6 | 95 | critical | 5 | Phát critical ngay vì tăng mức |
| 7 | 60 | ok | 0 | Reset streak; không tạo thông báo “đã hồi phục” |

**Điểm tinh tế:** streak đếm mọi mẫu không bình thường, không đếm riêng số mẫu warning và critical. Chuỗi 75 → 76 → 95 có thể phát critical ở mẫu thứ ba, dù mới có một mẫu ở mức critical.

Nếu vừa trở lại bình thường rồi vượt trở lại trước khi cooldown cũ hết, việc phát tiếp còn phụ thuộc mức đang được lưu trong `last`. Không nên nói cứ vượt 3 mẫu là chắc chắn luôn có thông báo mới.

### 9.5. Cấu trúc cảnh báo

```python
{
    "ts": 1234567890.0,  # Mốc minh họa
    "metric": "cpu",
    "level": "warning",
    "value": 80.0,
    "threshold": 70,
    "message": "CPU đạt 80.0% (ngưỡng cảnh báo 70%)",
}
```

**Cách nói:** “Nhóm em hạn chế cảnh báo do một đỉnh tải ngắn bằng điều kiện số mẫu liên tiếp, đồng thời dùng cooldown để tránh lặp thông báo quá thường xuyên. Nếu mức chuyển sang nguy hiểm hơn thì có thể thông báo sớm hơn cooldown.”

<a id="phan-10"></a>
## 10. app/database.py: schema, truy vấn và ghi nền

### 10.1. Vì sao tách Database và DbWriter?

`Database` biết **cách kết nối và chạy câu SQL**. `DbWriter` biết **khi nào lấy công việc từ hàng đợi, thử lại và ghi ở luồng nền**. Các trang dùng Database qua tác vụ nền để đọc dữ liệu; cửa sổ chính gửi công việc ghi cho DbWriter.

Ứng dụng không giữ mọi mẫu vô hạn trong RAM. Biểu đồ trực tiếp giữ một cửa sổ ngắn; lịch sử dài hạn nằm trong MySQL nếu kết nối và ghi thành công.

### 10.2. Bốn bảng trong SCHEMA

| Bảng | Một dòng đại diện cho | Các cột đáng nhớ |
| --- | --- | --- |
| `hosts` | Một máy theo hostname | `id`, `hostname`, `os`, `cpu_model`, `cpu_cores`, `ram_total`, `first_seen`, `last_seen` |
| `metrics` | Một mẫu tài nguyên đã chọn để lưu | `host_id`, `ts`, `cpu`, `ram`, `swap`, `disk`, `net_up`, `net_down`, `disk_read`, `disk_write`, `processes` |
| `process_samples` | Một tiến trình nằm trong top CPU tại kỳ ghi | `host_id`, `ts`, `pid`, `name`, `cpu`, `mem` |
| `alerts` | Một cảnh báo được engine phát | `host_id`, `ts`, `metric`, `level`, `value`, `threshold`, `message` |

Quan hệ: một host có nhiều metrics, nhiều process_samples và nhiều alerts. Ba bảng con giữ `host_id` tham chiếu `hosts.id`.

```mermaid
erDiagram
    hosts ||--o{ metrics : "có mẫu đo"
    hosts ||--o{ process_samples : "có mẫu tiến trình"
    hosts ||--o{ alerts : "có cảnh báo"
```

### 10.3. Giải thích các từ SQL trong schema

- `PRIMARY KEY`: định danh duy nhất mỗi bản ghi.
- `AUTO_INCREMENT`: MySQL tự tăng số id.
- `UNIQUE` trên hostname: cùng hostname không tạo thêm host riêng bằng câu insert thông thường.
- `FOREIGN KEY`: ràng buộc host_id phải liên hệ một host tồn tại.
- `ON DELETE CASCADE`: nếu xóa host thì các bản ghi liên quan bị xóa theo. Source hiện tại không có màn hình xóa host.
- `INDEX (host_id, ts)`: hỗ trợ kiểu truy vấn “máy này, từ thời điểm này”. Chỉ mục giống mục tra cứu, giúp tránh phải đọc tuần tự toàn bộ dữ liệu trong nhiều tình huống.
- `BIGINT`: số nguyên lớn dùng cho id mẫu và dung lượng byte.
- `FLOAT`, `DOUBLE`: kiểu số thực; các trường tốc độ dùng DOUBLE.
- `DATETIME`: lưu thời gian dạng ngày giờ; không tự mang đầy đủ thông tin múi giờ như timestamp Python có thể gợi ý.
- `utf8mb4`: charset hỗ trợ lưu Unicode, gồm tiếng Việt.
- `ENGINE=InnoDB`: engine lưu trữ được cấu hình cho các bảng.
- `IF NOT EXISTS`: tránh lỗi chỉ vì database/bảng đã có; không có nghĩa tự nâng cấp mọi schema cũ.

### 10.4. Database.__init__() và connect()

`__init__` sao chép cấu hình kết nối vào `self.cfg`. `connect(with_db=True)` tạo dictionary tham số rồi gọi `pymysql.connect`.

Các tham số cần hiểu:

| Tham số | Ý nghĩa trong chương trình |
| --- | --- |
| host, port, user, password | Thông tin máy chủ và đăng nhập |
| database | Chỉ thêm nếu `with_db=True`; tạo DB lần đầu cần kết nối trước khi chọn DB |
| `autocommit=True` | Mỗi câu lệnh được tự commit theo chế độ kết nối |
| `connect_timeout=4` | Giới hạn chờ kết nối theo giây |
| `read_timeout=15`, `write_timeout=15` | Giới hạn chờ I/O của kết nối |
| `DictCursor` | Hàng kết quả dạng dictionary, ví dụ `row["cpu"]` |

### 10.5. ensure_schema(), test(), _rows()

**`ensure_schema()`** bỏ ký tự backtick khỏi tên database, kết nối chưa chọn DB để tạo database, sau đó kết nối tới DB để tạo từng bảng trong `SCHEMA`. Không cần người dùng tự chạy toàn bộ file SQL trước, nhưng tài khoản MySQL phải có quyền tương ứng.

**`test()`** gọi `ensure_schema()` rồi `SELECT VERSION() AS v`, trả chuỗi phiên bản. Nút “Kiểm tra kết nối” do đó có thể tạo database và bảng, không chỉ ping mà hoàn toàn không thay đổi gì.

**`_rows(sql, args=())`** là hàm tiện ích: mở kết nối/cursor, thực thi SQL với tham số, trả tất cả hàng bằng `fetchall()`. Mỗi lần gọi tiện ích tạo kết nối riêng; không có connection pool trong mã này.

Các giá trị như `host_id`, `since` được truyền riêng qua placeholder `%s` và tuple tham số. Đây là cách đưa dữ liệu vào truy vấn qua driver; không nhầm `%s` của PyMySQL với tự ghép chuỗi bằng toán tử `%` trong phần giải thích.

### 10.6. Tất cả hàm đọc dữ liệu

| Hàm | Câu hỏi mà hàm trả lời | Chi tiết |
| --- | --- | --- |
| `hosts()` | Có những máy nào? | Sắp theo last_seen giảm dần |
| `metric_series(host_id, since, bucket)` | Tài nguyên biến thiên thế nào? | Gom mẫu thành nhóm thời gian, AVG các chỉ số và MAX CPU |
| `metric_summary(host_id, since)` | Toàn khoảng có bao nhiêu mẫu, trung bình và đỉnh? | COUNT, AVG, MAX, SUM tốc độ mạng |
| `hourly_profile(host_id, since)` | Trung bình theo giờ trong ngày? | Gom `HOUR(ts)` từ 0 đến 23; nhiều ngày cùng giờ được gộp |
| `top_processes(host_id, since, limit=10)` | Tiến trình nào có CPU trung bình cao trong mẫu đã lưu? | Gom theo tên, không theo PID, sắp CPU giảm dần |
| `alerts(host_id, since, limit=500)` | Cảnh báo gần đây? | Mới nhất trước; trang cảnh báo yêu cầu limit 50.000 |
| `alert_counts(host_id, since)` | Đếm theo chỉ số và mức? | Có sẵn nhưng trang hiện tại không gọi hàm này |
| `alert_times(host_id, since)` | Thời điểm và mức các cảnh báo? | Có sẵn, tối đa 50.000; trang hiện tại không gọi hàm này |
| `clear_alerts(host_id)` | Xóa cảnh báo máy hiện tại | Xóa mọi thời điểm của host, không chỉ khoảng đang lọc |

### 10.7. metric_series(): vì sao cần bucket?

Nếu ghi mỗi 5 giây thì 30 ngày liên tục có khoảng `30 × 24 × 3600 / 5 = 518.400` mẫu. Đưa tất cả lên biểu đồ một lần là tốn tài nguyên và khó đọc. Source gom mẫu vào các khoảng thời gian.

```sql
FROM_UNIXTIME(FLOOR(UNIX_TIMESTAMP(ts) / %s) * %s) AS t
```

Ví dụ minh họa bằng số giây đơn giản, bucket 60: các mốc 125, 140, 179 đều được đưa về `floor(t/60)*60 = 120`. Trong một nhóm, CPU/RAM được lấy trung bình; CPU còn có giá trị cao nhất `cpu_max` để không đánh mất toàn bộ thông tin đỉnh.

Trang History chọn `bucket = max(seconds // 240, log_interval_s)`. Đây là mục tiêu giữ khoảng vài trăm nhóm cho một biểu đồ, không phải cam kết luôn đúng 240 điểm. Biên thời gian, dữ liệu thiếu và thời điểm ghi ảnh hưởng số nhóm thực tế.

### 10.8. DbWriter.__init__(): hàng đợi và trạng thái

| Thuộc tính | Ý nghĩa |
| --- | --- |
| `queue.Queue(maxsize=5000)` | Hàng đợi công việc có giới hạn |
| `host_info` | Thông tin máy để đăng ký host |
| `host_id` | Id host sau đăng ký |
| `_running=True` | Điều kiện tiếp tục vòng lặp |
| `_conn=None` | Chưa có kết nối dùng để ghi |
| `_last_cleanup` | Mốc lần dọn dữ liệu gần nhất |
| `_last_try` | Mốc lần thử kết nối mới gần nhất |

`status_changed = Signal(bool, str)` gửi trạng thái kết nối và mô tả; `host_ready = Signal(int)` gửi id máy đã đăng ký.

### 10.9. push_metric(), push_alert(), _put()

`push_metric(snap)` gọi `_put(("metric", snap))`; `push_alert(alert)` gọi `_put(("alert", alert))`. Nhãn ở phần tử đầu giúp writer phân biệt loại dữ liệu.

`put_nowait` tránh GUI bị chặn đợi hàng đợi trống. Khi hàng đợi đầy, `_put` cố lấy bỏ một phần tử cũ rồi đưa phần tử mới vào. Điều này ưu tiên dữ liệu mới và giữ RAM có giới hạn, nhưng đồng nghĩa có thể mất dữ liệu cũ khi DB gián đoạn lâu.

Hàng đợi chỉ ở RAM: không có file lưu đệm bền vững. Đóng chương trình có thể mất công việc chưa ghi.

### 10.10. _ensure(): bảo đảm kết nối

1. Nếu đã có `_conn`, thử `ping(reconnect=True)`; thành công thì tiếp tục.
2. Nếu lỗi PyMySQL thì bỏ tham chiếu kết nối để thực hiện nhánh tạo mới.
3. Nếu chưa đủ khoảng 5 giây từ lần thử tạo mới gần nhất thì trả `False`.
4. Tạo `Database`, bảo đảm schema, mở kết nối dùng để ghi.
5. Đăng ký host qua `_register_host()`.
6. Phát trạng thái thành công; nếu có ngoại lệ thì phát trạng thái lỗi và trả `False`.

Một chi tiết khi đọc `run`: `_ensure()` chỉ được gọi sau khi đã lấy được một công việc `pending`. Writer khởi động không đồng nghĩa đã lập tức hoàn tất kết nối. Thường mẫu metric đầu tiên kích hoạt công việc ghi và kết nối.

### 10.11. _register_host()

Chèn tên máy và thông tin phần cứng. `ON DUPLICATE KEY UPDATE` nghĩa là nếu hostname đã tồn tại thì cập nhật thông tin và `last_seen`, giữ lại bản ghi host đó. Sau đó `SELECT id` theo hostname và phát `host_ready`.

**Hệ quả:** nhận diện máy theo hostname. Hai máy trùng hostname có thể bị gộp về một host; đổi hostname có thể được xem thành host khác. Chương trình không có mã định danh phần cứng độc lập hay hệ thống đăng ký agent phức tạp.

### 10.12. _write(kind, data)

Nếu `kind == "metric"`:

1. Đổi timestamp Python sang `datetime` cục bộ.
2. Chèn một dòng `metrics`; RAM/Swap lấy `%`, không lưu toàn bộ dictionary.
3. Sắp danh sách tiến trình theo CPU giảm dần, lấy **5 tiến trình**.
4. Dùng `executemany` chèn các mẫu tiến trình thành một nhóm tham số.
5. Cập nhật `hosts.last_seen` bằng thời điểm mẫu.

Nếu không phải metric, nhánh còn lại ghi một dòng `alerts`. Trường tên/message được cắt tối đa 255 ký tự ở một số vị trí để phù hợp schema.

**Cần phân biệt ba con số:** Tổng quan/tiến trình hiển thị top 8 CPU; bộ nhớ hiển thị top 10 RSS; database chỉ lưu top 5 CPU tại mỗi kỳ ghi. Biểu đồ lịch sử tiến trình không đại diện cho mọi tiến trình ở mọi thời điểm.

Vì autocommit, ghi metric, ghi top tiến trình và cập nhật host không được bao trong một transaction do source tự quản lý. Lỗi giữa chừng có thể làm lưu được một phần công việc.

### 10.13. _cleanup()

Nếu chưa đủ 3600 giây từ lần dọn trước thì bỏ qua. Nếu đủ, tính `cutoff = datetime.now() - timedelta(days=retention_days)` rồi xóa dòng cũ hơn trong `metrics`, `process_samples`, `alerts`, mỗi bảng tối đa 50.000 dòng mỗi lần.

Không xóa bảng `hosts`. Hàm được gọi sau một lần ghi thành công, không có timer dọn độc lập. Khi có lượng dữ liệu cũ rất lớn, một lần gọi có thể chưa xóa hết vì có LIMIT.

### 10.14. run(): trái tim luồng ghi

Mã rút gọn để học luồng điều khiển:

```python
pending = None
while self._running:
    if pending is None:
        pending = self.queue.get(timeout=0.5)
    if not self._ensure():
        # Source có sleep ngắn trước khi thử lại
        continue
    self._write(*pending)
    pending = None
    self._cleanup()
```

Bản gốc còn có `try/except queue.Empty`, `pymysql.MySQLError` và đóng kết nối cuối vòng lặp. `pending` giữ công việc đang xử lý để không bỏ ngay khi kết nối lỗi. Khi thành công mới đặt lại `None` để lấy công việc tiếp.

`stop()` đặt `_running=False`, gọi `wait(3000)` chờ tối đa 3 giây. Không có bước bảo đảm xả toàn bộ hàng đợi. Timeout I/O 15 giây cũng có thể dài hơn thời gian chờ dừng này; đó là giới hạn cần biết, không phải cam kết luôn dừng xong trong 3 giây.

**Cách nói:** “MainWindow không trực tiếp INSERT vào MySQL. Nó đưa công việc vào queue; DbWriter đọc queue trong luồng riêng, đăng ký máy, ghi metric và top 5 tiến trình CPU, đồng thời có cơ chế thử lại kết nối và xóa dữ liệu quá hạn.”

<a id="phan-11"></a>
## 11. app/widgets.py: các khối giao diện dùng lại

### 11.1. Card

`Card(QFrame)` là khung có tiêu đề, phụ đề, vùng nội dung và thành phần bên phải tùy chọn. Hàm khởi tạo xây layout dọc và phần đầu ngang; `setObjectName("card")` để QSS chọn đúng kiểu.

`set_subtitle(text)` cập nhật nội dung và chỉ hiện khi có text. `self.body = lay` cho mã bên ngoài có thể tiếp tục thêm nội dung vào layout của card.

Ví dụ `Card("CPU & RAM", "120 giây gần nhất (%)", self.cpu_ram)` đặt một biểu đồ vào thẻ có nhãn. Card không tự thu thập CPU/RAM.

### 11.2. StatCard

`StatCard(QFrame)` là thẻ số liệu: thanh màu nhỏ, tiêu đề, giá trị lớn và dòng gợi ý. `set(value, hint=None)` thay giá trị; chỉ thay hint khi truyền khác `None`, nên bỏ qua tham số hint sẽ giữ nội dung cũ.

### 11.3. Page

`Page(QScrollArea)` tạo vùng cuộn tự co giãn, một widget bên trong, tiêu đề, phụ đề và toolbar.

| Phương thức | Vai trò |
| --- | --- |
| `__init__(title, subtitle)` | Tạo cấu trúc chung của trang |
| `add(widget, stretch=0)` | Thêm một widget vào bố cục dọc, trả lại widget |
| `row(*widgets, stretches=None)` | Đặt nhiều widget trong một hàng ngang |
| `finish()` | Thêm khoảng giãn ở cuối trang |
| `on_sample(snap)` | Hàm mặc định rỗng; lớp con có thể ghi đè |
| `receive_sample(snap)` | Lưu `_last_sample`, dừng refresh đang chờ, gọi `on_sample` của trang |
| `showEvent(event)` | Khi trang hiện trở lại, lên lịch refresh mẫu mới nhất bằng timer 0 ms |
| `_refresh_visible()` | Chỉ áp dụng mẫu đã lưu nếu trang vẫn hiện |

MainWindow gọi `receive_sample` thống nhất; phương thức này mới chuyển tiếp đến `on_sample`. Nhờ `on_sample` mặc định, mọi trang đều có thể nhận cùng giao diện gọi. Những trang không cần dữ liệu trực tiếp như Settings không phải tự viết hàm rỗng. Đây là ví dụ đa hình: cùng tên phương thức nhưng mỗi lớp trang thực hiện việc riêng.

### 11.4. _Signals và _Task

`_Signals(QObject)` chứa `done = Signal(object)` và `failed = Signal(str)`. `_Task(QRunnable)` nhận một hàm `fn`, rồi trong `run()`:

- Thử `result = self.fn()`.
- Nếu có exception, gửi chuỗi lỗi qua `failed`.
- Nếu thành công, gửi kết quả qua `done`.

Tách đối tượng tín hiệu khỏi QRunnable giúp dùng được signal Qt cho tác vụ này. `except ... else` có nghĩa khối `else` chỉ chạy khi khối `try` không phát sinh lỗi bị bắt.

### 11.5. run_async(fn, on_done, on_error=None)

1. Tạo `_Task(fn)`.
2. Đưa đối tượng signal vào tập `_alive` để giữ tham chiếu trong khi công việc chạy.
3. Nối kết quả thành công với `on_done`.
4. Nếu có callback lỗi, nối `failed` với callback đó.
5. Nối cả hai trường hợp với thao tác bỏ signal khỏi `_alive`.
6. Đưa task vào `QThreadPool.globalInstance().start(task)`.

`lambda *_` nhận các đối số bất kỳ rồi bỏ qua. `discard` xóa khỏi set nếu có và không báo lỗi nếu đã không còn. Cách này không phải Python `async/await`; đây là cơ chế worker và callback sử dụng thread pool của Qt.

**Cách nói:** “Nhóm em tái sử dụng Card, StatCard và Page để giao diện đồng nhất. Các truy vấn chậm chạy qua QRunnable và QThreadPool, sau đó trả kết quả bằng signal.”

### 11.6. SmoothWheelScroller: cuộn chuột có chuyển động liên tục

Đây là một `QObject` cài `eventFilter` trên viewport của vùng cuộn hoặc bảng. Nó đọc sự kiện bánh xe trước khi xử lý mặc định. Với chuột có nấc, mỗi 120 đơn vị `angleDelta().y()` được quy đổi thành khoảng 96 pixel và nội suy giá trị thanh cuộn trong 130 ms bằng `QPropertyAnimation` với đường cong `OutCubic`.

`target` là điểm đến đang hướng tới, `direction` là hướng cuộn. Cuộn tiếp cùng hướng sẽ cộng vào target thay vì bắt đầu lại từ vị trí đang ở giữa animation; đổi hướng sẽ tính từ vị trí hiện tại. Điểm đến luôn được chặn trong `minimum()` và `maximum()`.

Nếu sự kiện có `pixelDelta`, là cuộn ngang hoặc có phím bổ trợ, helper nhường cho Qt xử lý. Khi kéo thanh cuộn hoặc ẩn viewport, animation dừng. Ở mép vùng cuộn, helper không nhận sự kiện, tạo điều kiện cho vùng cuộn cha xử lý theo cơ chế Qt. Đây là làm mượt chuyển động, không phải cam kết luôn có 60 khung hình mỗi giây.

### 11.7. configure_table_scrolling(table)

Hàm dùng chung cho bảng dung lượng, tiến trình và cảnh báo. Nó tắt xuống dòng trong ô, dùng dấu rút gọn ở giữa chuỗi dài, chuyển cả hai hướng sang `ScrollPerPixel`, cố định chiều cao dòng ở 30 pixel và gắn `SmoothWheelScroller`.

Cách này giảm công việc bố trí lại chữ và tránh cảm giác bánh xe nhảy nguyên một hàng. `setMinimumHeight` của bảng vẫn chỉ là chiều cao tối thiểu của widget; 30 pixel ở đây là kích thước dòng bên trong bảng. Dữ liệu dài vẫn còn trong model; riêng bảng dung lượng trả đường dẫn đầy đủ qua tooltip.

<a id="phan-12"></a>
## 12. app/theme.py: màu sắc, QSS và định dạng

### 12.1. Các hằng số

Các biến viết hoa như `SURFACE`, `PAGE`, `PANEL`, `TEXT`, `BLUE` là quy ước hằng số màu. `SERIES` chứa 8 màu cho các đường/cột. `STATUS` ánh xạ mức trạng thái sang `(màu, ký hiệu, nhãn)`.

`FONT = "Segoe UI"` là font giao diện ứng dụng. Font Times New Roman trong báo cáo Word trước đó chỉ là định dạng báo cáo, không phải font source ứng dụng.

### 12.2. QSS

QSS là Qt Style Sheets, có cú pháp gần CSS. `QFrame#card` áp dụng cho QFrame tên `card`; `QPushButton#danger` áp dụng cho nút tên `danger`; `:hover`, `:pressed`, `:selected` mô tả các trạng thái tương tác.

Chuỗi QSS dùng f-string để chèn màu. Trong f-string, dấu `{{` và `}}` tạo ký tự ngoặc nhọn thật cho cú pháp QSS. Không phải đây là hai lớp dictionary.

Nhóm quy tắc gồm nền cửa sổ/trang, thanh điều hướng, nhãn, card, nút, ô nhập, bảng, header bảng, thanh cuộn, tooltip và progress bar. Việc có quy tắc cho progress bar không chứng minh dự án có một màn hình progress bar riêng.

### 12.3. Các hàm định dạng

| Hàm | Cách xử lý | Ví dụ |
| --- | --- | --- |
| `fmt_bytes(value, suffix="")` | Chuyển sang float, chia 1024 nhiều lần từ B đến TB | `2048 → "2.0 KB"` |
| `fmt_rate(value)` | Gọi fmt_bytes với hậu tố `/s` | `2048 → "2.0 KB/s"` |
| `fmt_duration(seconds)` | Chia lấy thương/dư ra ngày, giờ, phút | `3661 → "01g 01p"` |
| `level_for(value, thresholds)` | Kiểm tra nguy hiểm trước, cảnh báo sau | CPU 90 với `[70,90]` là critical |
| `rate_scale(max_value)` | Chọn đơn vị B/s, KB/s, MB/s, GB/s và số chia | `2048 → ("KB/s", 1024)` |

`fmt_duration` không hiện giây. `divmod(a,b)` trả cả thương và dư. Đơn vị hiển thị KB/MB/GB của chương trình thực tế dùng hệ số 1024; khi giải thích kỹ có thể nói cách tính gần với KiB/MiB/GiB dù nhãn đang viết dạng phổ biến KB/MB/GB.

`level_for` dùng `>=`, nên bằng đúng ngưỡng đã đổi mức. Kiểm tra critical trước tránh trường hợp giá trị 95 bị trả về warning chỉ vì nó cũng lớn hơn ngưỡng warning.

<a id="phan-13"></a>
## 13. app/charts.py: các biểu đồ được xây thế nào?

### 13.1. Ba khái niệm: chart, series, axis

- `QChart`: khung biểu đồ, quản lý các chuỗi dữ liệu, trục, chú giải.
- Series: tập dữ liệu cần vẽ, ví dụ một đường CPU, một đường RAM, hoặc một nhóm cột.
- Axis: trục tọa độ; trục thời gian, trục số và trục danh mục có cách biểu diễn khác nhau.
- `QChartView`: widget để đưa QChart vào giao diện.

Khi nói “vẽ biểu đồ CPU”, source không tự vẽ từng pixel đường CPU. Nó cung cấp điểm dữ liệu cho Qt Charts; một số phần bổ sung như đường dọc khi rê chuột và chữ giữa donut được vẽ bằng QPainter.

### 13.2. Các hàm hỗ trợ

| Hàm | Vai trò và ví dụ |
| --- | --- |
| `nice_ceiling(value)` | Làm tròn tăng lên mốc đẹp dạng 1, 2, 2.5, 5, 10 nhân lũy thừa 10; 73 thành 100, 21 thành 25; không dương trả 1 |
| `nice_ticks(top)` | Thử số vạch 5, 6, 4, 3 để bước chia trục hợp mốc đẹp; dùng sai số nhỏ khi so sánh số thực |
| `font(size=8, bold=False)` | Tạo QFont thống nhất |
| `style_axis(axis, grid=True)` | Đặt màu, font, nét trục và lưới |
| `make_chart(legend=True)` | Tạo QChart nền trong, lề nhỏ, không animation, chú giải trên |
| `series_pen(color, width=2)` | Tạo bút vẽ đường có đầu/nối bo tròn |
| `show_tip(text)` | Hiện QToolTip tại vị trí con trỏ |

`math.log10` và `floor` giúp xác định bậc độ lớn. Ví dụ 73 có bậc 10, thử các mốc 10,20,25,50,100 và chọn mốc đầu đủ lớn.

### 13.3. BaseView

`BaseView(QChartView)` cấu hình chống răng cưa, nền trong suốt, chiều cao tối thiểu và mouse tracking. Mouse tracking cho phép theo dõi di chuyển chuột ngay cả khi không giữ nút chuột. Lớp còn có timer một lần để `_cache_labels()` đặt `DeviceCoordinateCache` cho các text item của biểu đồ; Qt vô hiệu hóa cache khi chữ/font đổi. Không bật cache ảnh lớn cho toàn bộ các đường dữ liệu.

### 13.4. LineChart.__init__()

| Tham số | Ý nghĩa |
| --- | --- |
| `series` | Danh sách `(tên, màu)` của các đường |
| `mode="percent"` | Trục tỷ lệ `%`; ngoài ra dùng `rate` hoặc dạng tuyệt đối |
| `area=False` | Có tô vùng dưới đường hay không |
| `time_axis=False` | Nếu True dùng mốc datetime thực; nếu False dùng số |
| `unit=""` | Đơn vị cho số tuyệt đối, ví dụ MHz |
| `value_fmt=None` | Hàm định dạng tooltip tùy chỉnh |
| `min_height` | Chiều cao tối thiểu widget |
| `y_max=None` | Giới hạn trên cho nhánh số tuyệt đối khi có cấu hình |

Nếu có nhiều đường thì bật legend. Trục X là `QDateTimeAxis` khi hiển thị lịch sử hoặc `QValueAxis` khi biểu diễn số giây tương đối. Trục Y là `QValueAxis`.

Mỗi series tạo `QLineSeries`; nếu `area=True`, đưa đường vào `QAreaSeries` và đặt màu có alpha 45 để tô trong suốt. Đối tượng hiển thị được `attachAxis` vào các trục đã tạo. Chế độ phần trăm đặt sẵn Y từ 0 đến 100.

### 13.5. LineChart._default_fmt() và set_data()

`_default_fmt(v)` chọn cách viết phần trăm, tốc độ hoặc số tuyệt đối + đơn vị.

`set_data(xs, columns)` nhận ví dụ:

```python
xs = [-2, -1, 0]
columns = [
    [30, 40, 35],  # CPU
    [70, 71, 72],  # RAM
]
```

Quy trình:

1. Sao chép danh sách X và các cột giá trị.
2. Nếu mode rate, tìm đỉnh, chọn đơn vị và số chia, tạo khoảng trống trên đỉnh khoảng 15%, làm tròn mốc trục.
3. Nếu là số tuyệt đối, dùng `fixed_max` nếu có, nếu không tạo trần tự động khoảng 110% đỉnh.
4. Đổi datetime thành mili giây Unix cho Qt khi cần.
5. Tạo `QPointF(x, y)` và dùng `line.replace(...)` cập nhật nguyên bộ điểm của từng đường.
6. Đặt khoảng trục X; nếu lịch sử chỉ có một mốc thì cho khoảng tối thiểu thêm 60 giây.
7. Khoảng lịch sử trên 30 giờ thì nhãn gồm ngày/tháng để dễ phân biệt.
8. Yêu cầu viewport vẽ lại.

Trong chế độ rate, giá trị gốc vẫn được giữ trong `columns` để tooltip định dạng đúng; số vẽ trên trục đã chia theo đơn vị. Chế độ percent không tự thay trần để giữ khả năng so sánh 0–100.

### 13.6. LineChart: rê chuột và vẽ điểm nhấn

| Phương thức | Công việc |
| --- | --- |
| `_x_values()` | Trả `_numeric_xs` đã được tạo lúc `set_data`, không đổi lại cả dãy khi rê chuột |
| `mouseMoveEvent(event)` | Quy đổi vị trí chuột vào tọa độ biểu đồ, tìm điểm gần nhất, tạo tooltip |
| `leaveEvent(event)` | Khi chuột ra khỏi widget thì bỏ hover |
| `_clear_hover()` | Xóa chỉ số hover, ẩn tooltip và yêu cầu vẽ lại |
| `drawForeground(painter, rect)` | Vẽ đường dọc nét đứt và chấm màu tại các series của điểm được chọn |

`bisect.bisect_left` tìm vị trí chèn trong dãy X đã có thứ tự. Source so sánh điểm bên trái/bên phải để chọn gần con trỏ hơn; vì vậy không cần quét từng X chỉ để tìm vị trí chèn. Danh sách X số đã được lưu khi `set_data`, nên `_x_values()` không tạo lại dãy cho mỗi lần rê chuột. Nếu vẫn ở cùng chỉ số hover thì không dựng lại tooltip. Tìm chỉ số có O(log n), nhưng toàn bộ tương tác còn có công việc Qt, đọc các series và vẽ nên không được đồng nhất mọi chi phí với riêng phép bisect.

`painter.save()`/`restore()` giữ và phục hồi trạng thái bút/cọ/font để phần vẽ thêm không làm ảnh hưởng những phần khác.

### 13.7. RealtimeChart: cửa sổ trượt và phiên bản dữ liệu

`RealtimeChart` kế thừa `LineChart`, giữ `deque(maxlen=window*4)` và trục X `[-window, 0]`. Hai thuộc tính `_revision` và `_rendered_revision` ghi nhận dữ liệu đang có và dữ liệu đã chuyển sang Qt.

`push(ts, values)` thực hiện theo thứ tự:

1. Nếu timestamp cuối bằng timestamp đang thêm và các giá trị giống nhau, không thêm mẫu trùng. Nếu widget hiện, vẫn cho phép thử vẽ phần dữ liệu còn chưa vẽ.
2. Nếu cùng timestamp nhưng giá trị đổi, bỏ phần tử cuối rồi thay bằng giá trị mới.
3. Thêm mẫu vào deque, tăng `_revision`, bỏ các điểm quá `window + 1` giây.
4. Chỉ gọi `_render_buffer()` khi widget đang hiện.

`_render_buffer()` trả ngay nếu không có dữ liệu hoặc revision đã vẽ trùng revision hiện tại. Nếu cần, lấy timestamp mới nhất làm gốc, tạo X `t-ts`, tách các cột series rồi gọi `set_data`; sau đó cập nhật `_rendered_revision`. `showEvent` thử vẽ khi widget xuất hiện trở lại.

Ví dụ ba mẫu 100, 101, 102 thành X -2, -1, 0. Nếu tab bị ẩn trong 20 giây, deque vẫn nhận dữ liệu, nhưng không cần tạo lại hàng loạt QPointF và gọi Qt cho từng mẫu khi chưa ai nhìn. Mở tab sẽ vẽ phần dữ liệu đang có, không tạo lại các mẫu cũ một lần nữa.

Cửa sổ 120 là **120 giây**, không phải 120 điểm. Giới hạn `window*4` phù hợp nhịp nhanh nhất 250 ms của form hiện tại; tự sửa JSON nhanh hơn có thể khiến giới hạn số phần tử không đủ cho cả khoảng giây.

### 13.8. DonutChart

Donut là biểu đồ tròn có lỗ ở giữa. `__init__` tạo QPieSeries, đặt kích thước lỗ và các slice, nối hover cho từng slice. Legend được đặt dưới.

| Phương thức | Mục đích |
| --- | --- |
| `_hover(sl, state)` | Hiện tên slice, giá trị và tỷ trọng nếu có `center_fmt` |
| `set_values(values, main, sub, status)` | Đặt số của các lát và nội dung chữ giữa |
| `set_slice_color(index, color)` | Đổi màu một slice |
| `drawForeground(...)` | Vẽ giá trị chính, trạng thái và phụ đề giữa vòng |

Mã chỉ gọi `setValue` cho slice khi giá trị đã đổi và chỉ thay màu khi màu khác; điều này giảm cập nhật hình học thừa. `max(float(v), 0.0001)` không cho slice thực sự bằng 0. Mục đích là giữ biểu diễn hình học, nhưng số liệu rất nhỏ hoặc tất cả bằng 0 có thể có lát trông không hoàn toàn tương ứng “không có dữ liệu”. Chữ giữa donut do mã truyền vào quyết định.

Trong `lambda state, sl=s: ...`, tham số mặc định `sl=s` giữ đúng slice của lượt lặp đó. Nếu chỉ dùng biến vòng lặp ở lambda, đến khi callback chạy có thể mọi callback đều tham chiếu biến đã ở lượt cuối. Đây là một mẫu xử lý closure cần nhận ra.

### 13.9. Gauge

`Gauge(DonutChart)` tái dùng donut cho đồng hồ mức sử dụng:

- Hai lát “Đang dùng” và “Còn trống”.
- Không legend, lỗ 0.74.
- Góc bắt đầu -135 và kết thúc 135 tạo vòng cung 270 độ.
- Ngắt hover mặc định của các slice.
- `set_value(percent, sub)` tính mức qua `level_for`, đổi màu lát đang dùng và đặt `[percent, 100-percent]`, chữ phần trăm, phụ đề, trạng thái.

Đổi màu trên đồng hồ là phản ứng theo mẫu hiện tại, trong khi phát thông báo dùng thêm sustain/cooldown của AlertEngine. Vì vậy đồng hồ có thể vàng trước khi có thông báo.

### 13.10. BarChart.__init__()

Hai tham số `horizontal` và `stacked` quyết định lớp Qt:

| horizontal | stacked | Lớp |
| --- | --- | --- |
| False | False | QBarSeries |
| True | False | QHorizontalBarSeries |
| False | True | QStackedBarSeries |
| True | True | QHorizontalStackedBarSeries |

Cột thường đặt các giá trị cạnh nhau; cột chồng cộng các phần trên cùng một vị trí. Ví dụ dùng/còn trống ổ đĩa phù hợp cột chồng. Mỗi nhóm dữ liệu là QBarSet có tên, màu, nét viền và callback hover.

Trục danh mục ngang dùng QBarCategoryAxis; cột đứng dùng QCategoryAxis để chủ động chọn bớt nhãn. Trục giá trị dùng QValueAxis. `integer=True` ưu tiên bước vạch nguyên cho dữ liệu đếm số lần cảnh báo.

### 13.11. BarChart._hover(), _fit_labels(), resizeEvent()

`_hover` hiện tên đầy đủ của danh mục và giá trị các bar set ở vị trí đó. `_fit_labels` áp dụng cho cột đứng: tính chỗ cho từng nhãn, đo độ rộng chữ, rồi chọn bước bỏ bớt nhãn để tránh chồng lên nhau. `resizeEvent` gọi lại `_fit_labels` khi widget đổi kích thước. `_label_layout` ghi cặp danh mục và độ rộng plot đã xử lý để bỏ qua việc xóa/thêm nhãn nếu trạng thái đó chưa đổi.

Không phải bỏ dữ liệu cột: chỉ giảm số nhãn được viết trên trục. Tooltip vẫn giữ tên đầy đủ.

### 13.12. BarChart.set_data(categories, columns)

Đầu tiên mã chuyển đầu vào thành tuple và so với `_last_data`; nếu dữ liệu giống lần trước thì trả ngay. Phép so sánh vẫn có chi phí, nhưng giảm các lần gọi Qt để thay giá trị, trục và nhãn. Khi dữ liệu đã đổi, các bước tiếp theo là:

1. Chuyển tên sang chuỗi, rút ngắn tên dài theo `max_label`.
2. Nếu tên rút gọn trùng nhau, thêm ký tự zero-width `\u200b` để các danh mục vẫn phân biệt ở mức chuỗi.
3. Nếu cột ngang, đảo tên và dữ liệu để thứ hạng lớn thường nằm trên.
4. Nếu số cột giữ nguyên, thay từng giá trị; nếu số cột đổi, xóa và thêm lại.
5. Cập nhật danh mục nếu danh sách nhãn thay đổi.
6. Với cột chồng, đỉnh là tổng các series tại mỗi vị trí; cột thường lấy giá trị đơn lớn nhất.
7. Dùng `y_max` hoặc trần tự động đã làm đẹp, chọn số tick và đặt khoảng trục.

`y_max` là tên thuộc tính chung trong wrapper; với biểu đồ ngang trục giá trị thực tế nằm ngang. Không nên chỉ dựa tên biến để khẳng định giá trị luôn nằm trên trục Y.

**Cách nói:** “Các biểu đồ được bọc thành lớp dùng lại. RealtimeChart lưu dữ liệu trong deque và trượt theo thời gian; LineChart nhận X và các series; Gauge tái sử dụng donut để biểu diễn phần trăm theo màu trạng thái.”

<a id="phan-14"></a>
## 14. app/main_window.py: trung tâm điều phối

### 14.1. app_icon()

Hàm tạo `QPixmap(64,64)` nền trong, dùng QPainter vẽ hình vuông bo góc màu xanh và đường gấp khúc màu trắng giống đường nhịp, kết thúc painter rồi trả QIcon. Không cần tải một file icon riêng.

`QPointF`, `QRectF` là điểm và hình chữ nhật dùng tọa độ số thực. `QPainterPath` tạo đường gồm nhiều đoạn. `p.end()` kết thúc phiên vẽ lên pixmap.

### 14.2. Context: trạng thái chung cho các trang cần DB

`Context.__init__` giữ tham chiếu cấu hình, `host_id=None`, `db_ok=False`. Các trang History/Alerts nhận cùng Context, nhờ đó biết cấu hình hiện tại và tình trạng database.

`Context.db()` chỉ trả một đối tượng Database khi bật DB và `db_ok` đang đúng. Nếu không, trả `None`. Việc trả Database chưa tự thực hiện truy vấn và không phải một kết nối dùng chung cho mọi luồng.

### 14.3. MainWindow.__init__(): đọc theo từng cụm

**Cụm 1 — trạng thái:** giữ `cfg`, tạo Context, lấy `host_info`, tạo AlertEngine, đặt writer chưa có và `last_log=0`.

**Cụm 2 — cửa sổ:** đặt tên, icon, kích thước ban đầu 1440×900, tối thiểu 1100×700.

**Cụm 3 — các trang:** `self.pages` là danh sách tuple `(tên, đối_tượng_trang)`. Tạo đủ 10 trang ngay khi khởi tạo, không chờ bấm từng trang mới tạo. Các biến `dashboard`, `storage`, `history`, `alerts`, `settings` giữ tham chiếu thuận tiện. Các trang quan trọng ngoài Dashboard được tìm bằng `next(... isinstance(...))` thay vì giữ cứng chỉ số cũ, nên thêm tab dung lượng không làm trỏ nhầm History/Alerts/Settings.

**Cụm 4 — nối cài đặt:** `self.settings.applied.connect(self.apply_settings)` để thao tác lưu ở Settings thông báo cấu hình mới cho cửa sổ.

**Cụm 5 — bố cục:** widget gốc có layout ngang; bên trái sidebar cố định 210 pixel; bên phải QStackedWidget chứa các trang. QListWidget giữ tên điều hướng. `currentRowChanged` nối `setCurrentIndex` để số thứ tự mục chọn khớp trang hiển thị. `setCurrentRow(0)` chọn Tổng quan.

**Cụm 6 — thanh trạng thái:** `db_label` cho trạng thái DB, `alert_label` cho cảnh báo gần nhất, `sample_label` cho thời điểm mẫu mới nhất. `addPermanentWidget` đặt nhãn cập nhật ở khu vực thường trực.

**Cụm 7 — khay hệ thống:** tạo QSystemTrayIcon và menu “Mở cửa sổ”, “Thoát”; nối QAction với `showNormal`/`close`. Tray được dùng để hiện thông báo khi hệ thống hỗ trợ.

**Cụm 8 — luồng thu thập:**

```python
self.collector = Collector(cfg["sample_interval_ms"])
self.thread = QThread(self)
self.collector.moveToThread(self.thread)
self.thread.started.connect(self.collector.start)
self.collector.sampled.connect(self.on_sample)
self.interval_changed.connect(self.collector.set_interval)
self.thread.start()
self.start_writer()
```

Sau moveToThread, Collector có thread affinity là luồng đó. `interval_changed` giúp yêu cầu đổi timer qua tín hiệu thay vì tùy tiện sửa timer từ GUI. `QThread(self)` có parent là cửa sổ để tổ chức vòng đời đối tượng, nhưng vẫn cần quy trình dừng luồng đúng.

### 14.4. start_writer()

Nếu có writer cũ: yêu cầu dừng và bỏ tham chiếu. Đặt lại `ctx.db_ok=False`, `host_id=None`. Nếu cấu hình tắt database thì hiện trạng thái đã tắt và kết thúc. Nếu bật: tạo DbWriter với cấu hình DB, thông tin host, retention; nối hai tín hiệu trạng thái/host rồi `start()`.

Không có MySQL đang chạy thì Collector và các trang trực tiếp vẫn tiếp tục. Khi bật DB nhưng chưa kết nối được, writer có thể tiếp tục nhận công việc vào queue có giới hạn.

### 14.5. set_db_status(ok, text)

Lưu trạng thái cũ, cập nhật `ctx.db_ok`, chọn màu/ký hiệu. Nội dung dài bị cắt ở phần nhìn thấy nhưng tooltip giữ toàn bộ text. Khi chuyển từ chưa OK sang OK, gọi `refresh_db_pages()` để trang đang mở nạp dữ liệu.

Đây là trạng thái gần nhất do writer báo, không phải phép kiểm tra socket độc lập diễn ra liên tục ngay khi trang hỏi `ctx.db()`.

### 14.6. on_host_ready() và refresh_db_pages()

`on_host_ready(host_id)` lưu id host rồi yêu cầu refresh. `refresh_db_pages` duyệt History/Alerts nhưng chỉ `reload` trang đang hiển thị. Hai tín hiệu host và trạng thái DB giúp các trang được cập nhật sau giai đoạn kết nối/đăng ký.

### 14.7. on_sample(snap): hàm quan trọng nhất để thuyết trình

Đọc đúng thứ tự mã:

1. Gọi `page.receive_sample(snap)` cho **mọi trang** để giữ mẫu mới nhất. Các trang trực tiếp vẫn đưa dữ liệu vào buffer biểu đồ, nhưng trả sớm trước phần cập nhật nhãn/bảng/cột khi bị ẩn. Trang tiến trình cũng bỏ qua làm mới model khi không hiện.
2. Cập nhật nhãn thời điểm lấy mẫu.
3. Nếu có writer và đã đủ `log_interval_s`, đặt `last_log` bằng timestamp mẫu rồi `push_metric`.
4. Gọi `engine.check(snap)` lấy các cảnh báo mới.
5. Với mỗi cảnh báo: xếp hàng ghi nếu có writer, thêm vào cảnh báo phiên hiện tại, cập nhật thanh trạng thái.
6. Nếu tray hỗ trợ, hiện thông báo warning/critical trong yêu cầu thời lượng 5000 ms. Hệ điều hành có thể quyết định cách/độ lâu hiển thị thực tế.

`last_log` được đổi lúc xếp hàng, không đợi MySQL xác nhận ghi thành công. Mẫu đầu thường được đưa vào queue ngay vì timestamp hiện tại trừ 0 rất lớn. Nếu chu kỳ lấy mẫu dài hơn chu kỳ ghi, vẫn chỉ có thể ghi khi một mẫu mới đi tới `on_sample`; không có tự tạo mẫu ở giữa.

Hàm điều phối chạy trên GUI, nên cập nhật quá nhiều biểu đồ và xử lý dữ liệu lớn vẫn có thể tốn thời gian. Có luồng nền không đồng nghĩa GUI không thể chậm.

### 14.8. apply_settings(cfg)

1. Sao chép sâu cấu hình cũ để so sánh.
2. `self.cfg.clear(); self.cfg.update(cfg)` thay nội dung dictionary đang tồn tại.
3. Cập nhật tham số AlertEngine và ngưỡng đồng hồ Tổng quan.
4. Nếu chu kỳ lấy mẫu đổi, phát `interval_changed`.
5. Nếu thông tin DB hoặc retention đổi, khởi động lại writer.

**Vì sao không chỉ `self.cfg = cfg`?** Context đang tham chiếu dictionary cũ. Giữ cùng đối tượng dictionary nhưng đổi nội dung giúp `ctx.cfg` thấy cấu hình mới. Đây là ví dụ rất tốt để giải thích tham chiếu đối tượng trong Python.

`log_interval_s` không cần restart writer vì điều kiện ghi được kiểm tra ở MainWindow mỗi mẫu. `retention_days` cần cập nhật writer vì writer giữ giá trị riêng.

### 14.9. closeEvent(event)

Đầu tiên gọi `self.storage.shutdown()` để yêu cầu dừng lần quét dung lượng và chờ ScanThread kết thúc. Sau đó gọi `Collector.stop` bằng `QMetaObject.invokeMethod(..., Qt.BlockingQueuedConnection)`, chờ lời gọi dừng timer và ProcessSampler thực hiện ở luồng Collector. Sau đó `thread.quit()`, `thread.wait(3000)`, dừng writer nếu có, ẩn tray và chuyển cho xử lý đóng của lớp cha.

Đây là nỗ lực dừng tài nguyên có thứ tự. Tuy nhiên source không kiểm tra mọi kết quả wait và không flush queue, nên không được hứa việc đóng cửa sổ bảo đảm ghi hết dữ liệu còn lại.

Source không có nhánh `event.ignore()` và ẩn cửa sổ để “đóng là thu nhỏ xuống khay”. Bấm nút đóng cửa sổ hiện tại đi qua closeEvent và dừng các worker, dù ứng dụng có biểu tượng tray.

<a id="phan-15"></a>
## 15. app/pages/live.py: 5 trang trực tiếp

### 15.1. Mẫu tổ chức chung

Mỗi lớp có `__init__` để tạo widget một lần và `on_sample` để nhận số liệu. Ở đầu `on_sample`, dữ liệu được đẩy vào buffer của các biểu đồ realtime; nếu `not self.isVisible()` thì trả ngay. Phần cập nhật các thẻ, donut, cột, danh sách top chỉ làm khi trang hiện. NetworkPage còn cập nhật `peak` trước bước trả sớm để không bỏ lỡ đỉnh mạng lúc tab bị ẩn. Không tạo lại cả cửa sổ sau mỗi giây.

### 15.2. DashboardPage — Tổng quan

**Khởi tạo:** bốn Gauge CPU/RAM/đĩa hệ thống/Swap; năm StatCard uptime, tiến trình, tải xuống, tải lên, pin; ba biểu đồ trực tiếp cửa sổ 120 giây và biểu đồ top 8 CPU; khung thông tin máy ở dưới.

`gauges` là dictionary ánh xạ chỉ số sang đồng hồ để `set_thresholds(th)` có thể cập nhật cùng một vòng lặp thay vì viết lặp bốn lần.

**on_sample(s)** thực hiện:

- CPU gauge lấy `s["cpu"]`, phụ đề xung nhịp nếu có.
- RAM gauge lấy phần trăm và chuỗi dùng/tổng.
- Disk gauge lấy phần trăm mount chính, không lấy tốc độ đĩa.
- Swap gauge lấy phần trăm và lượng Swap đã dùng.
- Các thẻ lấy uptime, số tiến trình/thread, tốc độ và tổng lưu lượng mạng.
- Pin có dữ liệu thì hiện phần trăm và trạng thái nguồn; không có thì hiện “Không có”/“Máy để bàn”. Nhãn dự phòng này không phải phép xác minh chắc chắn loại máy.
- `push(ts, [...])` thêm điểm cho CPU/RAM, mạng, đĩa.
- Sắp danh sách tiến trình, lấy 8 phần tử CPU cao nhất cho biểu đồ.

Phần thông tin máy dùng QGridLayout. Biểu thức `i % 4` chọn hàng, `(i // 4)*2` chọn cặp cột nhãn/giá trị.

### 15.3. CpuPage — CPU

**Khởi tạo:** thẻ mức sử dụng, xung nhịp, context switch, interrupt, số nhân/luồng; biểu đồ CPU tổng 180 giây; cột từng luồng; xung nhịp 180 giây; so sánh tối đa bốn luồng đầu trong 60 giây.

**on_sample:** cập nhật các thẻ; thêm CPU tổng và tần số vào biểu đồ; cột per_cpu đánh nhãn 0,1,2...; lấy `per_cpu` theo số series của `heat`. Biến tên `heat` không có nghĩa đây là phép đo nhiệt độ: biểu đồ đó vẫn là mức dùng CPU theo luồng, không phải nhiệt độ CPU.

Context switch là việc hệ điều hành đổi ngữ cảnh thực thi; interrupt là sự kiện ngắt được hệ thống đếm. Cả hai ở đây hiển thị số lần/giây. Chúng không phải số lượng tiến trình.

### 15.4. MemoryPage — Bộ nhớ

**Khởi tạo:** thẻ RAM dùng/còn trống, Swap dùng, tiến trình tốn RAM nhất; donut RAM và Swap; đường RAM/Swap 180 giây; top 10 tiến trình theo RSS.

**on_sample:** đưa byte và `%` vào nhãn, donut nhận phần dùng/còn lại; biểu đồ thời gian nhận `%`; sắp tiến trình theo `rss`, chia 1.048.576 để biểu diễn MB; nếu có top thì hiện tên và bộ nhớ của phần tử đầu.

Không được cộng RSS mọi tiến trình rồi khẳng định bằng đúng tổng RAM đã dùng: vùng nhớ chia sẻ, cách đo của hệ điều hành và bộ nhớ kernel làm các khái niệm khác nhau.

### 15.5. DiskPage — Ổ đĩa

**Khởi tạo:** thẻ tốc độ đọc/ghi, tổng dung lượng, dung lượng còn trống; cột ngang chồng dùng/còn theo phân vùng; cột tỷ lệ phần trăm; đường đọc/ghi 180 giây.

**on_sample:**

- Tốc độ đọc/ghi từ `disk_read`, `disk_write`, phụ đề tổng byte đọc/ghi.
- Tổng dung lượng/còn trống bằng tổng các phân vùng đang thu được.
- Danh mục là mountpoint, dung lượng chia `1024**3` để vẽ GB.
- Đường tốc độ dùng bộ đếm I/O tổng của psutil, không phải tốc độ riêng từng phân vùng.

Một ổ đĩa vật lý có thể có nhiều phân vùng; “tổng dung lượng các phân vùng nhìn thấy” khác với một mô hình kiểm kê chính xác mọi thiết bị vật lý và filesystem phức tạp.

### 15.6. NetworkPage — Mạng

**Khởi tạo:** thẻ tải xuống/tải lên, đỉnh tải xuống, số card hoạt động; đường 180 giây; cột theo card và donut tỷ lệ tổng nhận/gửi. `peak=0` bắt đầu một đỉnh riêng cho phiên mở ứng dụng.

**on_sample:** `peak=max(peak,net_down)` giữ tốc độ nhận lớn nhất đã thấy; chọn tối đa 8 card theo tổng nhận; cột hiển thị byte tích lũy chia 1.048.576; donut dùng tổng nhận/tổng gửi, phần trăm giữa là tỷ trọng nhận.

Tổng tích lũy theo hệ thống thường có từ lúc khởi động hoặc lần bộ đếm được tạo/reset, **không phải** đếm từ lúc mở ứng dụng. Riêng `peak` là từ lúc tạo trang của phiên ứng dụng này. Khi môi trường có card ảo, cộng bộ đếm không nhất thiết bằng một phép đo lưu lượng Internet duy nhất không đếm lặp.

### 15.7. Đối chiếu ảnh demo

| Trang | File ảnh trong picture |
| --- | --- |
| Tổng quan | `Screenshot 2026-12-23 133130.png` |
| CPU | `Screenshot 2026-12-23 133610.png` |
| Bộ nhớ | `Screenshot 2026-12-23 133637.png` |
| Ổ đĩa | `Screenshot 2026-12-23 133652.png` |
| Mạng | `Screenshot 2026-12-23 133710.png` |
| Tiến trình | `Screenshot 2026-12-23 133727.png` |
| Lịch sử | `Screenshot 2026-12-23 133742.png` |
| Cảnh báo | `Screenshot 2026-12-23 133752.png` |
| Cài đặt | `Screenshot 2026-12-23 133800.png` |

Ảnh là trạng thái đã chụp, không phải bằng chứng mọi kết nối/chức năng đã được kiểm thử đầy đủ. Ảnh lịch sử đang không có đường dữ liệu nên khi trình bày có thể nói đây là giao diện tra cứu và cần dữ liệu MySQL để xuất hiện nội dung.

<a id="phan-16"></a>
## 16. app/pages/processes.py: bảng và thao tác tiến trình

### 16.1. COLUMNS

Danh sách `(nhãn, khóa)` quy định 9 cột: PID, Tên, CPU%, RAM%, Bộ nhớ, Luồng, Trạng thái, Người dùng, Bắt đầu. Thay đổi cách sắp xếp danh sách này sẽ ảnh hưởng mapping cột; một số vị trí số cột được dùng trực tiếp ở phần khởi tạo, như cột 2 để sort CPU.

### 16.2. Model, proxy và view

```text
Danh sách dict tiến trình
          ↓
ProcessModel: cung cấp hàng/cột/giá trị
          ↓
QSortFilterProxyModel: lọc và sắp xếp
          ↓
QTableView: hiển thị và nhận lựa chọn người dùng
```

Model là dữ liệu trình bày; view là bảng nhìn thấy. Proxy là tầng trung gian tạo thứ tự/nhóm nhìn thấy mà không cần tự sửa danh sách gốc mỗi lần gõ tìm kiếm.

### 16.3. Toàn bộ phương thức ProcessModel

| Phương thức | Diễn giải |
| --- | --- |
| `__init__()` | Tạo `rows`, danh sách tuple thô `_values` và `_display_cache` |
| `set_rows(rows)` | Reset model, giữ `rows`, tạo tuple `_values` theo COLUMNS, xóa display cache rồi báo hoàn tất |
| `rowCount(parent)` | Trả 0 nếu parent hợp lệ vì đây là bảng phẳng; còn lại trả số tiến trình |
| `columnCount(parent)` | Số cột bằng độ dài COLUMNS |
| `headerData(section, orientation, role)` | Với header ngang và DisplayRole, trả nhãn cột |
| `data(index, role)` | Tìm dòng/khóa, trả giá trị tùy vai trò |

`index.row()`/`index.column()` là vị trí ô mà view đang hỏi. Trong `data`:

- `Qt.DisplayRole`: chuỗi cho người xem; RSS đổi đơn vị, CPU/RAM một số lẻ, timestamp đổi ngày giờ.
- `Qt.UserRole`: giá trị thô để sắp xếp và lấy PID.
- `Qt.TextAlignmentRole`: căn phải và giữa dọc cho các cột số.
- Vai trò không xử lý trả None.

Chuỗi hiển thị được lưu theo khóa `(row, column)` trong `_display_cache` để không định dạng lại cùng một ô cho mỗi lần vẽ. Các mã role và cờ căn lề được lấy sẵn ở cấp module; role không hỗ trợ trả ngay trước khi làm công việc khác. Cache bị xóa khi nhận bộ hàng mới nên không giữ nhầm chuỗi của mẫu cũ.

**Vì sao cần sort giá trị thô?** Chuỗi `"100"` và `"20"` có thứ tự từ điển khác số 100 và 20. Proxy được `setSortRole(Qt.UserRole)` để so sánh số thực tế, và RSS không bị sort theo chữ KB/MB.

### 16.4. ProcessesPage.__init__()

Tạo ô tìm kiếm, nút tạm dừng dạng checkable, nút kết thúc; ba biểu đồ top CPU/top RAM/trạng thái; model/proxy/view. Proxy không phân biệt hoa thường và `setFilterKeyColumn(-1)` tìm trên mọi cột, dù placeholder chỉ nhắc tên/PID.

Bảng bật sorting, mặc định CPU giảm dần, chỉ chọn một hàng, xen kẽ màu, giãn cột tên, có chiều cao tối thiểu. `last=None` phục vụ bỏ qua dữ liệu chưa đổi.

### 16.5. selected_pid()

Lấy các hàng đang chọn từ selectionModel. Không có thì trả None; có thì hỏi proxy bằng UserRole tại ô đầu của hàng. Cột đầu là PID nên nhận đúng PID gốc dù bảng đã lọc/sắp xếp.

Không nên dùng số hàng nhìn thấy làm PID; hàng số 5 chỉ là vị trí trình bày, không phải tiến trình PID 5.

### 16.6. on_sample(s)

1. Nếu trang đang bị ẩn thì trả ngay; nếu hiện mới lấy danh sách `procs`.
2. Nếu cùng đối tượng với `self.last` hoặc đang pause thì không làm tiếp.
3. Lưu dữ liệu mới; nhớ PID đang chọn và vị trí cuộn.
4. Reset model bằng danh sách mới.
5. Tìm lại dòng có PID đó trên proxy để khôi phục lựa chọn nếu còn.
6. Khôi phục thanh cuộn, cập nhật số tiến trình.
7. Lấy top 8 CPU, top 8 RAM%; đưa lên cột.
8. Counter đếm trạng thái; gom running, sleeping/idle/disk-sleep, phần còn lại thành “Khác”.

Vì Collector tái dùng danh sách giữa các lần quét, kiểm tra `is self.last` giảm việc reset bảng không cần thiết. Pause chỉ tạm dừng trang tiến trình, không dừng Collector, không dừng database và không dừng tiến trình của hệ điều hành.

### 16.7. kill_selected()

1. Chưa chọn thì hiện nhắc.
2. Tạo `psutil.Process(pid)` và đọc tên; lỗi thì hiện thông báo.
3. Hỏi xác nhận tên/PID.
4. Gọi `terminate()`.
5. Đợi `wait(3)`.
6. Nếu TimeoutExpired thì gọi `kill()`; các lỗi psutil khác trong khối chính được thông báo.

Ý định là yêu cầu kết thúc trước, nếu chưa thoát thì dùng bước mạnh hơn; semantics cụ thể của terminate/kill phụ thuộc hệ điều hành. Trên Windows không nên khẳng định terminate luôn là một yêu cầu đóng nhẹ nhàng giống bấm nút X.

Hàm đang chạy trên luồng GUI, nên `wait(3)` có thể làm giao diện chờ tới khoảng 3 giây. Lỗi phát sinh trong `proc.kill()` ở bên trong nhánh except không tự được bắt bởi nhánh except cùng cấp phía sau.

Khi demo chỉ nên chọn ứng dụng thử nghiệm của chính mình, ví dụ một Notepad không có nội dung cần lưu; không cần dùng chức năng này để chứng minh chương trình có khả năng đo tài nguyên.

**Cách nói:** “Bảng tiến trình dùng model/view. Model trả chuỗi để hiển thị và giá trị gốc để proxy sắp xếp đúng. Khi dữ liệu cập nhật, chương trình cố giữ lựa chọn theo PID thay vì vị trí hàng.”

<a id="phan-17"></a>
## 17. app/pages/history.py: đọc lịch sử từ MySQL

### 17.1. Khởi tạo

`RANGES` định nghĩa 1 giờ, 6 giờ, 24 giờ, 7 ngày, 30 ngày; mặc định chọn 6 giờ. Combobox máy chứa nhãn hostname và dữ liệu ẩn host_id. Nút làm mới, đổi khoảng hoặc chọn máy gọi `reload`.

Các thành phần: 5 thẻ tổng hợp; đường CPU/RAM/đĩa; đường CPU trung bình/đỉnh; cột theo giờ trong ngày; đường mạng và đọc/ghi đĩa; cột tiến trình. Timer 60.000 ms gọi reload; thuộc tính `loaded_hosts=False` hiện được gán nhưng không được dùng để quyết định tải trong phần triển khai hiện tại.

### 17.2. showEvent() và _host_id()

`showEvent(event)` gọi lớp cha rồi reload khi trang xuất hiện. `_host_id()` ưu tiên `self.host.currentData()`; nếu không có thì dùng `ctx.host_id`, tức máy ứng dụng hiện tại.

### 17.3. reload()

1. Lấy `db = ctx.db()`.
2. Nếu không có DB hoặc trang không hiện thì không truy vấn; nếu DB không có thì đổi phụ đề.
3. Lấy số giây khoảng chọn, tính mốc `since`.
4. Tính bucket theo mục 10.7 và xác định host.
5. Định nghĩa hàm lồng `work()` thực hiện các truy vấn.
6. Đổi phụ đề sang đang tải.
7. `run_async(work, self._apply, callback_lỗi)`.

Hàm `work` đọc danh sách host, chọn host được yêu cầu hoặc host đầu danh sách, rồi lấy series, summary, hourly, procs và chu kỳ ghi hiện cấu hình. Hàm lồng giữ các biến từ phạm vi ngoài qua closure.

Các truy vấn chạy ở nền; phần `_apply` nhận kết quả để cập nhật GUI. Một lượt reload có nhiều truy vấn và nhiều kết nối vì mỗi `_rows` tự mở kết nối.

### 17.4. _apply(result)

`result` là tuple `(hosts, data)`. Hàm chặn signal của combobox, thay danh sách host, cố giữ host đang chọn rồi mở lại signal để tránh đổi danh sách gây thêm truy vấn không cần thiết.

Nếu không có data thì báo chưa có dữ liệu. Nếu có:

- `t` lấy các mốc nhóm thời gian.
- `col(k)` chuyển một cột kết quả SQL sang float, thay giá trị rỗng bằng 0.
- Đưa CPU/RAM/đĩa, CPU trung bình/đỉnh, mạng, đĩa vào LineChart.
- Tạo đủ 24 nhãn giờ; giờ nào thiếu dữ liệu dùng số 0 để vẽ. Vì vậy cột 0 không chứng minh máy thật sự hoạt động 0% ở giờ đó.
- Đưa dữ liệu tiến trình vào biểu đồ.
- Cập nhật số mẫu, trung bình/đỉnh CPU/RAM, đĩa cao nhất.
- Ước tính lưu lượng mạng bằng tổng tốc độ mẫu nhân chu kỳ ghi hiện tại.

### 17.5. Ba giới hạn số liệu lịch sử

**Lưu lượng mạng là ước tính:** `SUM(net_down) * interval`, không lấy chênh lệch bộ đếm tích lũy từng cặp. Dữ liệu thiếu, nhịp ghi lệch hoặc thay đổi log interval làm sai số tăng. Đặc biệt source dùng chu kỳ cấu hình hiện tại để nhân cả số liệu trong khoảng quá khứ.

**Tiến trình lịch sử có thiên lệch chọn mẫu:** chỉ top 5 CPU được ghi, sau đó gom theo tên để tính trung bình trên các lần có mặt. Không phải trung bình trên toàn thời gian máy chạy, không phân biệt mọi PID cùng tên.

**Không có chặn mọi truy vấn chồng nhau:** bấm làm mới/đổi khoảng nhanh có thể tạo nhiều task. Mã hiện chưa có request id để bảo đảm kết quả cũ về trễ không ghi đè lựa chọn mới. Đây là điểm có thể cải thiện.

**Cách nói:** “Trang lịch sử đọc các mẫu đã ghi trong MySQL, gom theo khoảng để giảm số điểm vẽ, sau đó hiển thị xu hướng, trung bình, đỉnh và thống kê theo giờ. Một số thống kê như lưu lượng mạng là ước tính.”

<a id="phan-18"></a>
## 18. app/pages/alerts.py: trình bày cảnh báo

### 18.1. RANGES và bucket_start()

`RANGES` chứa nhãn, độ dài khoảng, độ rộng nhóm và định dạng nhãn. Một giờ chia nhóm 5 phút; 24 giờ chia nhóm 1 giờ; 7/30 ngày chia nhóm ngày.

`bucket_start(ts, size)` đưa datetime về đầu ngày, đầu giờ hoặc mốc phút gần nhất nhỏ hơn/bằng mốc đang xét. Ví dụ size 300 giây: 13:07:42 thành 13:05:00. Điều này phục vụ đếm cảnh báo theo từng ô thời gian.

### 18.2. AlertsPage.__init__()

Tạo Context, danh sách `session=[]`, bộ chọn khoảng mặc định 24 giờ, nút làm mới/xóa; bốn thẻ tổng/số warning/số critical/gần nhất; cột chồng theo chỉ số, cột chồng theo thời gian, donut tỷ trọng; bảng 5 cột.

Bảng dùng QStandardItemModel vì dữ liệu từng ô được tạo sẵn thành item, khác ProcessModel tùy biến. Bảng không cho sửa trực tiếp nội dung nhật ký.

### 18.3. showEvent() và add_live(alert)

`showEvent` gọi reload. `add_live` đổi timestamp số sang datetime, chèn đầu danh sách phiên, giữ tối đa 500 cảnh báo. Nếu trang đang hiển thị: chưa có DB thì render session; có DB thì tải lại từ DB.

Tín hiệu thêm phiên và công việc ghi MySQL không được đồng bộ chờ nhau. Khi đang kết nối DB, việc reload có thể chạy trước khi writer chèn cảnh báo vừa phát, nên không được hứa sự kiện mới luôn xuất hiện tức thì trong truy vấn DB. Nút làm mới có thể nạp lại sau đó.

### 18.4. reload()

Nếu chưa có Database hoặc host_id, hiện cảnh báo phiên hiện tại và phụ đề tương ứng. Nếu có, tính since theo khoảng chọn và truy vấn tối đa 50.000 cảnh báo của **máy hiện tại** bằng run_async.

Trang này không có combobox đổi host như History. Timer tự refresh 60 giây thuộc History, không phải Alerts. Alerts refresh khi mở, đổi khoảng, bấm nút, có live alert lúc đang hiện, hoặc được MainWindow yêu cầu sau kết nối.

### 18.5. _render(rows)

1. Lọc lại các dòng trong khoảng since.
2. Nếu DB đang được xem là sẵn sàng thì đặt phụ đề theo DB.
3. Đếm warning; critical lấy phần còn lại. Logic này dựa giả định dữ liệu chỉ có hai mức cảnh báo hợp lệ.
4. Hiện tổng, từng mức, dòng đầu làm cảnh báo mới nhất.
5. Đếm theo metric/level và đưa lên biểu đồ theo chỉ số.
6. Donut đếm theo metric.
7. Tạo đầy đủ các mốc bucket từ đầu khoảng tới hiện tại; khởi tạo mảng đếm warning/critical bằng 0.
8. Duyệt từng cảnh báo, tìm bucket, cộng 1 vào nhóm phù hợp.
9. Xóa các hàng cũ của model, thêm tối đa **1.000 dòng** để hiển thị nhật ký.
10. Đặt màu mức, đổi thời gian/giá trị thành chuỗi, căn độ rộng cột và cho cột nội dung giãn.

Biểu đồ có thể thống kê trên tối đa 50.000 dòng truy vấn nhưng bảng chỉ hiện 1.000 dòng mới nhất. Khi offline, session chỉ giữ 500. Ba con số này không mâu thuẫn, chúng phục vụ các giới hạn khác nhau.

### 18.6. clear()

Hỏi xác nhận xóa **toàn bộ cảnh báo máy này**. Nếu đồng ý thì xóa session. Không có DB thì render rỗng; có DB thì gọi `db.clear_alerts(hid)` ở nền, thành công reload, lỗi thì hiện QMessageBox.

Không giới hạn DELETE theo combobox thời gian. Không xóa metrics và process_samples. Session đã được clear trước khi biết xóa database thành công hay thất bại.

<a id="phan-19"></a>
## 19. app/pages/settings.py: đọc dữ liệu form và áp dụng

### 19.1. spin(lo, hi, value, suffix="")

Hàm tạo QSpinBox: đặt min/max, giá trị nguyên, hậu tố đơn vị và ẩn nút tăng giảm. Dù ẩn nút, widget vẫn là trường số có giới hạn; không phải mọi ô nhập đều là chuỗi tự do.

### 19.2. SettingsPage.__init__()

Giữ bản sao sâu cấu hình. Form gồm:

| Nhóm | Trường và giới hạn |
| --- | --- |
| MySQL | Bật ghi, host, port 1–65535, user, password, database |
| Lấy mẫu | 250–10.000 ms, bước tăng đặt là 250 |
| Ghi DB | 1–3600 giây |
| Retention | 1–3650 ngày |
| Sustain | 1–60 mẫu |
| Cooldown | 10–86400 giây |
| Ngưỡng | Warning và critical của bốn metric, mỗi ô 1–100% |

`QLineEdit.Password` che ký tự khi nhìn trên màn hình; **không mã hóa giá trị được lưu trong config.json**. Không đưa thông tin bí mật vào lời thuyết trình hoặc ảnh demo nếu đang dùng tài khoản thật.

### 19.3. collect()

Tạo bản sao sâu cấu hình form đang giữ. Lấy checkbox bằng `isChecked`, chuỗi bằng `text`, số bằng `value`. Host/user/database được `strip()` bỏ khoảng trắng hai đầu; password không strip vì khoảng trắng có thể là một phần mật khẩu.

`cfg["thresholds"] = {k: sorted([w.value(), c.value()]) ...}` sắp hai ngưỡng tăng dần trước khi dùng. Nếu nhập warning 95 và critical 70 thì cấu hình dùng `[70,95]`. Nếu nhập hai ngưỡng bằng nhau thì vẫn được phép; tại giá trị đó `level_for` sẽ chọn critical trước.

collect chỉ gom dữ liệu, chưa ghi file và chưa kết nối DB.

### 19.4. test()

Tạo Database từ cấu hình **đang có trên form**, tắt nút kiểm tra, hiện đang kết nối. Định nghĩa hai callback `done(version)` và `fail(err)` để bật lại nút và hiện kết quả. Chạy `db.test` bằng run_async.

Kiểm tra thành công chưa có nghĩa các thay đổi đã lưu/áp dụng cho MainWindow. Cần nút lưu cho bước đó. Như đã giải thích, db.test có thể tạo schema.

### 19.5. save()

Gọi collect → save_config → hiện đã lưu → phát `applied` với bản sao sâu cấu hình. MainWindow nhận tín hiệu và điều chỉnh các worker/threshold tương ứng. Hàm chưa bao quanh lỗi ghi JSON bằng try/except riêng.

**Cách nói:** “SettingsPage xử lý form và phát cấu hình mới. MainWindow chịu trách nhiệm áp dụng thay đổi lên ứng dụng đang chạy. Nhờ vậy giao diện nhập liệu và điều phối hoạt động được tách riêng.”

<a id="phan-20"></a>
## 20. Thư viện, Docker và cách chạy dự án

### 20.1. requirements.txt

```text
PySide6>=6.6
psutil>=5.9
PyMySQL>=1.1
```

`>=` là yêu cầu phiên bản tối thiểu, không khóa đúng một phiên bản. Thư viện được cài thực tế có thể cao hơn. Qt Charts ở đây được import từ `PySide6.QtCharts`, không có dependency Matplotlib riêng trong requirements.

Các mô-đun `os`, `platform`, `socket`, `time`, `datetime`, `pathlib`, `json`, `copy`, `queue`, `collections`, `math`, `bisect`, `sys`, và `winreg` trên Windows thuộc thư viện chuẩn/môi trường Python, không cần liệt kê thành các gói pip ngoài riêng trong file này.

### 20.2. Môi trường ảo

`venv` tạo môi trường Python riêng để thư viện dự án tách khỏi các dự án khác. Thư mục `.venv` không phải nơi viết logic System Monitor.

Các lệnh tham khảo trong PowerShell, chạy ở thư mục dự án nếu cần thiết lập một môi trường mới:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python main.py
```

Nếu đã có môi trường đầy đủ, có thể chạy trực tiếp interpreter của nó mà không cần kích hoạt:

```powershell
.\.venv\Scripts\python.exe main.py
```

Đây là hướng dẫn đọc/chạy dự án, không phải xác nhận rằng các lệnh vừa được thực thi lại khi viết tài liệu. Không cần sửa chính sách PowerShell của cả máy chỉ để hiểu source.

### 20.3. docker-compose.yml

File định nghĩa một service MySQL dùng image `mysql:8.4`, đặt tên container, tự restart trừ khi dừng chủ động, ánh xạ cổng `3306:3306`, dùng named volume `mysql_data` để giữ dữ liệu của thư mục `/var/lib/mysql`.

Phần environment khai báo mật khẩu root và tên database khởi tạo. Khi cấu hình ứng dụng, lấy đúng thông tin trong file Compose của dự án; giá trị mặc định password trong config.py là chuỗi rỗng nên **không tự khớp** với mật khẩu Compose.

```powershell
docker compose up -d
```

`-d` chạy service nền. Docker chỉ là một cách cung cấp MySQL; có thể dùng máy chủ MySQL có sẵn. Ứng dụng Python vẫn chạy ngoài container theo cấu trúc hiện tại. Không nên nói toàn bộ GUI đã được container hóa.

Volume giúp dữ liệu DB tồn tại qua vòng đời container thông thường; không có nghĩa đó là một cơ chế sao lưu độc lập. Source không triển khai tính năng backup/restore trong giao diện.

### 20.4. Trình tự chuẩn bị demo có lịch sử

1. Mở MySQL theo cách môi trường của bạn hỗ trợ.
2. Chạy System Monitor.
3. Mở Cài đặt, nhập đúng thông tin, bấm Kiểm tra kết nối.
4. Bấm Lưu và áp dụng, đợi thanh trạng thái báo kết nối thành công.
5. Để chương trình ghi một số mẫu; chỉ mở giao diện lịch sử ngay lập tức có thể chưa có nhiều điểm.
6. Mở Lịch sử, chọn máy và khoảng thích hợp, bấm Làm mới.

Nếu chỉ demo các biểu đồ trực tiếp, không bắt buộc có MySQL. Nếu DB bị tắt thì không thể coi dữ liệu trên đường realtime là đã được lưu dài hạn.

<a id="phan-21"></a>
## 21. Theo dấu 8 tình huống từ đầu đến cuối

### 21.1. Tình huống A: một điểm CPU xuất hiện trên biểu đồ

```text
QTimer.timeout
→ Collector.sample()
→ psutil.cpu_percent(percpu=True)
→ Trung bình per_cpu thành cpu
→ sampled.emit(snap)
→ MainWindow.on_sample(snap)
→ Page.receive_sample(snap) giữ mẫu mới
→ DashboardPage.on_sample(snap)
→ cpu_ram.push(ts, [cpu, ram_percent])
→ RealtimeChart cập nhật deque và X tương đối
→ Khi widget hiện và dữ liệu chưa vẽ: LineChart.set_data(xs, columns)
→ QLineSeries.replace(các QPointF)
→ Qt vẽ biểu đồ
```

**Điểm học:** giá trị số được tạo ở Collector, chọn đưa lên đường nào ở trang, cách lưu/vẽ đường nằm trong wrapper biểu đồ. Không có câu SQL trong đường đi này.

### 21.2. Tình huống B: RAM vượt ngưỡng và hiện cảnh báo

```text
Collector lấy ram.percent
→ MainWindow nhận mẫu
→ Gauge RAM đổi màu theo mẫu hiện tại
→ AlertEngine.check lấy ram.percent
→ level_for so với ngưỡng RAM
→ Đủ streak và thỏa điều kiện cooldown/tăng mức
→ Trả dictionary cảnh báo
→ MainWindow thêm cảnh báo phiên và cập nhật nhãn
→ Gửi thông báo tray nếu hỗ trợ
→ Có writer thì push_alert
→ Writer INSERT vào alerts khi kết nối ghi thành công
```

Một mẫu vượt ngưỡng chưa chắc tạo cảnh báo vì còn sustain/cooldown. Đồng hồ đổi màu và thông báo là hai cơ chế khác điều kiện.

### 21.3. Tình huống C: mẫu đi từ máy vào lịch sử

```text
Collector tạo snap
→ MainWindow thấy đã đến kỳ log
→ writer.push_metric(snap)
→ queue có tuple ("metric", snap)
→ DbWriter.run lấy pending
→ _ensure kiểm tra/tạo kết nối và đăng ký host
→ _write chèn metrics, top 5 process_samples, cập nhật hosts
→ Người dùng mở History
→ reload tạo work chạy ở thread pool
→ Database SELECT dữ liệu theo host_id/since/bucket
→ _apply nhận kết quả
→ Biểu đồ và thẻ lịch sử cập nhật
```

Điểm dữ liệu xuất hiện realtime không đồng nghĩa nó nhất định có mặt trong lịch sử: chỉ các mẫu được chọn theo log interval và ghi thành công mới có dòng metric.

### 21.4. Tình huống D: đổi chu kỳ từ 1000 ms sang 2000 ms

```text
Ô sample trên Settings đổi thành 2000
→ Bấm Lưu và áp dụng
→ SettingsPage.collect() lấy số mới
→ save_config ghi JSON
→ applied.emit(cfg)
→ MainWindow.apply_settings(cfg)
→ Giữ dictionary cfg cũ, đổi nội dung
→ Phát interval_changed(2000)
→ Collector.set_interval(2000) ở luồng Collector
→ Timer dùng chu kỳ mới
```

Các tác động kèm theo: biểu đồ có ít điểm hơn trên cùng một cửa sổ giây; vòng lặp lấy tiến trình riêng giữ lịch của nó nhưng Collector nhận snapshot theo nhịp mới; quét phân vùng/card từ khoảng 10 sang 20 giây; 3 mẫu sustain tương ứng thời gian dài hơn. Log 5 giây được kiểm tra vào các nhịp mẫu nên sau đó thường có thể thành khoảng 6 giây giữa các mẫu đã chọn, tùy thời điểm.

### 21.5. Tình huống E: MySQL ngừng đáp ứng

1. Collector tiếp tục lấy số liệu và GUI trực tiếp có thể tiếp tục cập nhật.
2. Nếu bật writer, MainWindow vẫn xếp công việc vào queue theo điều kiện.
3. Writer giữ `pending`, báo lỗi khi nhận ra lỗi, thử tạo lại kết nối với khoảng hạn chế.
4. Context chuyển DB không sẵn sàng khi xử lý signal lỗi; trang History không thể nạp dữ liệu mới.
5. Alerts có thể hiển thị session khi DB không có sẵn.
6. Nếu queue đầy, `_put` bỏ cũ để đưa mới vào.
7. Khi DB trở lại và ghi được, writer xử lý công việc; thời điểm lưu thành công có thể muộn hơn timestamp mẫu.
8. Đóng ứng dụng trước khi ghi hết sẽ không bảo toàn queue vì chưa có lưu hàng đợi xuống đĩa.

Không nên mô tả cơ chế này là bảo đảm “không bao giờ mất dữ liệu”. Nó giúp ứng dụng tiếp tục hoạt động và có khả năng thử lại trong phạm vi triển khai hiện tại.

### 21.6. Tình huống F: tìm thư mục nặng bằng tab dung lượng

```text
Chọn thư mục → StoragePage.start_scan()
→ Tạo ScanThread → run() gọi scan_directory(path, cancel, progress)
→ Duyệt thư mục, giữ cây folder và heap 50 tệp lớn
→ Cộng dồn từ thư mục sâu lên gốc
→ completed.emit(ScanResult)
→ on_completed nhận cây, chỉ mục và top tệp
→ show_folder(root.path) cập nhật bảng con và sơ đồ
→ Nhấp đúp thư mục: tra dữ liệu đã quét, không quét đĩa lại
```

### 21.7. Tình huống G: chuyển sang tab khác rồi quay lại

`receive_sample` vẫn giữ mẫu mới cho các trang. Biểu đồ ẩn chỉ cập nhật buffer, bảng tiến trình ẩn không reset model. Khi quay lại, `Page.showEvent` lên lịch áp dụng mẫu cuối; `RealtimeChart.showEvent` thử vẽ buffer. Kiểm tra timestamp/revision ngăn mẫu trùng và việc dựng lại nguyên series nếu dữ liệu không đổi.

### 21.8. Tình huống H: truy vấn tiến trình Windows bị chậm

ProcessSampler đang chờ psutil trong process con. Collector ở process chính vẫn nhận timeout, đọc CPU/RAM và tính tốc độ mạng/đĩa. `poll()` chưa có kết quả thì trả None; `_processes` cũ tiếp tục được đưa vào snapshot. Khi có bộ mới, lần poll tiếp theo thay danh sách. Đây là giảm phụ thuộc về thời gian, không phải làm cho bản thân API psutil trả kết quả tức thì.

<a id="phan-22"></a>
## 22. Những điểm phải hiểu đúng và hướng cải thiện

Đây là nhận xét từ việc đọc source, không phải báo cáo đã chạy mọi tình huống lỗi. Phần nào đã tối ưu được mô tả riêng; các đề xuất tiếp theo vẫn là hướng phát triển, không phải chức năng đã có.

### 22.1. Bảng tránh phát biểu sai

| Tránh nói | Nên nói |
| --- | --- |
| “Đĩa 97% nghĩa là đĩa đang đọc ghi 97% tốc độ.” | “97% ở gauge là dung lượng phân vùng hệ thống đã dùng; tốc độ đọc/ghi hiển thị riêng.” |
| “Mỗi giây mọi dữ liệu đều được quét mới.” | “CPU/RAM lấy mỗi mẫu; tiến trình và phân vùng/card có nhịp quét thưa hơn.” |
| “Ghi MySQL mỗi 5 giây là trung bình 5 mẫu.” | “Đến kỳ ghi, chương trình chọn một snapshot hiện tại; truy vấn lịch sử mới có AVG theo bucket.” |
| “CPU tiến trình luôn giống hệt Task Manager.” | “Dự án chuẩn hóa theo số luồng logic; cách đo, khoảng lấy mẫu và cách hiển thị có thể khác công cụ hệ thống.” |
| “Đường mạng dùng Mbps.” | “Mã dùng byte/giây và chia 1024 để hiển thị B/s, KB/s, MB/s.” |
| “Top tiến trình lịch sử lưu mọi tiến trình.” | “Mỗi kỳ ghi chỉ lưu top 5 theo CPU.” |
| “Tạm dừng làm dừng tiến trình.” | “Nút pause chỉ dừng cập nhật trang tiến trình.” |
| “Có khay hệ thống nên bấm X chỉ ẩn.” | “closeEvent hiện tại dừng worker và đóng cửa sổ.” |
| “Kiểm tra kết nối chỉ đọc dữ liệu.” | “Hàm test còn gọi tạo schema nếu chưa có.” |
| “Mật khẩu được che tức là đã mã hóa.” | “Che trên ô nhập; JSON vẫn lưu giá trị cấu hình dạng văn bản.” |
| “Mọi cảnh báo đều đang có trong MySQL.” | “Session có thể có cảnh báo chưa ghi; việc ghi diễn ra bất đồng bộ.” |
| “Chọn 24 giờ rồi Xóa chỉ xóa 24 giờ.” | “Nút Xóa xóa toàn bộ cảnh báo của host hiện tại.” |
| “Multi-host nghĩa là ứng dụng quét từ xa mọi máy.” | “Nhiều bản ứng dụng có thể ghi chung DB; History chọn host. Không có cơ chế tự quét máy từ xa trong source.” |

### 22.2. Độ bền dữ liệu

Queue nằm trong RAM, có giới hạn, dừng không flush hết. Writer dùng autocommit cho nhiều câu lệnh liên tiếp nên chưa có bảo đảm cả một công việc ghi đều thành công hoặc đều rollback. Khi ghi dở rồi thử lại có khả năng tạo dữ liệu một phần hoặc ghi trùng vì schema metric không có khóa duy nhất theo host/thời điểm mẫu.

Hướng cải thiện: xác định rõ yêu cầu mất dữ liệu cho phép, thêm cơ chế lưu đệm bền vững, transaction phù hợp và định danh mẫu để xử lý ghi lặp. Đây là hướng thiết kế tương lai, không phải tính năng đã có.

### 22.3. Dừng worker và xử lý lỗi

Thời gian chờ dừng 3 giây có thể ngắn hơn timeout I/O 15 giây. Kết quả `wait` chưa được kiểm tra để xác nhận thread thật sự kết thúc. Một số thao tác như ghi config, một số psutil API trong sample, và kill ở nhánh fallback chưa được bao đầy đủ bởi xử lý lỗi tương ứng.

Hướng cải thiện: quy trình đóng có trạng thái rõ, chờ/hủy công việc đúng cách, thông báo khi không dừng kịp, bắt lỗi cụ thể và có log kỹ thuật để chẩn đoán.

### 22.4. Tính đúng của thống kê

Lưu lượng mạng lịch sử là xấp xỉ từ tốc độ mẫu; thời gian ghi không hoàn toàn đều. Thống kê tiến trình là trên tập top CPU có chọn lọc. Các giờ thiếu dữ liệu đang vẽ thành 0. Lấy tổng dung lượng phân vùng và bộ đếm toàn card là cách tổng hợp thực dụng, chưa xử lý đầy đủ mọi mô hình lưu trữ/mạng.

Hướng cải thiện: lưu thêm khoảng thời gian mỗi mẫu hoặc bộ đếm tích lũy phù hợp; phân biệt thiếu dữ liệu với 0; trình bày phạm vi mẫu rõ ngay ở nhãn/thống kê.

### 22.5. Đáp ứng giao diện: phần đã làm và phần còn giới hạn

Đã thực hiện: bỏ dựng biểu đồ/bảng ở tab ẩn, giữ buffer lịch sử, cache dữ liệu trình bày và ảnh treemap, cache nhãn biểu đồ, tránh lặp series chưa đổi, cuộn bảng theo pixel có animation, tách truy vấn tiến trình sang process riêng. MainWindow vẫn gửi mẫu cho mọi trang; cần phân biệt “nhận dữ liệu” với “vẽ lại dữ liệu”.

Vẫn còn giới hạn: `kill_selected` có `wait(3)` đồng bộ ở GUI; các truy vấn reload chưa loại bỏ kết quả cũ theo mã yêu cầu; cập nhật một thư mục có cực nhiều thư mục con vẫn tạo và sắp xếp hàng trên GUI; nhận kết quả mới có thể giải phóng một cây kết quả cũ lớn. Animation cũng cần event loop rảnh mới có khung hình đều.

Hướng tiếp theo có thể là tách thao tác chờ kết thúc tiến trình, quản lý reload trùng/kết quả về sai thứ tự và chia nhỏ cập nhật kết quả rất lớn. Không được kết luận đã hết mọi khả năng giật chỉ vì có cache hoặc multiprocessing.

### 22.6. Cấu hình và triển khai

JSON được trộn với mặc định nhưng chưa có schema validation đầy đủ. Ngưỡng bằng nhau vẫn hợp lệ trong form. Tên host là khóa nhận diện nên có rủi ro trùng. Mốc thời gian ghi DATETIME cục bộ cần quy ước thống nhất nếu nhiều máy khác múi giờ ghi chung DB.

Hướng cải thiện: kiểm tra cấu hình theo kiểu/miền giá trị, giải thích các ràng buộc ngay trên form, định danh máy ổn định và thống nhất quy ước thời gian. Với triển khai thực tế có thể tách tài khoản DB theo quyền cần thiết thay vì dùng mặc định phát triển.

### 22.7. Các hàm/biến được định nghĩa nhưng chưa tận dụng

`Database.alert_counts` và `alert_times` có thể phục vụ truy vấn tổng hợp, nhưng AlertsPage hiện lấy danh sách rồi đếm bằng Python. `HistoryPage.loaded_hosts` được gán mà chưa tham gia logic. Collector thu `interfaces.speed` nhưng NetworkPage không sử dụng nó để vẽ. Nhận biết phần này giúp tránh lầm tưởng mọi thứ được khai báo đều đang được gọi.

<a id="phan-23"></a>
## 23. Kịch bản thuyết trình và demo

### 23.1. Nếu chỉ có 5 phút

| Thời gian gợi ý | Nội dung |
| --- | --- |
| 0:00–0:40 | Vấn đề và mục tiêu; tên công nghệ |
| 0:40–1:30 | Sơ đồ Collector → MainWindow → GUI/Alert/DB |
| 1:30–2:40 | Mở Collector.sample và giải thích snapshot, công thức tốc độ |
| 2:40–3:30 | Giải thích sustain/cooldown và ghi nền bằng queue |
| 3:30–4:40 | Demo Tổng quan, CPU/RAM, Cảnh báo, Cài đặt, Lịch sử nếu có DB |
| 4:40–5:00 | Kết quả và một giới hạn có thật |

### 23.2. Nếu có 10–12 phút

1. Giới thiệu đề tài và 9 chức năng: khoảng 1 phút.
2. Kiến trúc, tổ chức source, event loop/signal: khoảng 2 phút.
3. Collector và snapshot, tốc độ từ bộ đếm: khoảng 2 phút.
4. Database/queue và cảnh báo: khoảng 2 phút.
5. Demo một luồng hoàn chỉnh: khoảng 2–3 phút.
6. Giới hạn, hướng cải thiện và kết luận về kết quả: khoảng 1–2 phút.

Không cần cố đọc hết charts.py trong buổi trình bày ngắn. Học kiến trúc và một đường đi dữ liệu đủ rõ trước, sau đó dùng chỉ mục cuối tài liệu để mở đúng hàm khi được hỏi sâu.

### 23.3. Gợi ý chia nội dung cho hai sinh viên

Đây là **gợi ý phân chia phần nói**, không phải khẳng định ai đã lập trình phần nào:

- Hoàng Đức Trình: giới thiệu, kiến trúc, main/config/collector, công thức và ví dụ dữ liệu.
- Đặng Quang Vinh: cảnh báo, database/queue, biểu đồ/trang giao diện, demo và giới hạn.

Cả hai nên tự giải thích được luồng từ psutil tới biểu đồ và tới MySQL để phần hỏi đáp không phụ thuộc hoàn toàn vào một người.

### 23.4. Lời trình bày mẫu phần kiến trúc

> “Ứng dụng của nhóm em có ba phần công việc chính: lấy dữ liệu, trình bày và xử lý cảnh báo, lưu lịch sử. File main.py nạp cấu hình rồi tạo MainWindow. Trong cửa sổ chính, Collector được chuyển sang một QThread riêng và dùng timer để lấy dữ liệu định kỳ. Mỗi lần lấy dữ liệu, Collector phát một dictionary qua signal. MainWindow nhận dictionary, chuyển cho các trang cập nhật biểu đồ, kiểm tra cảnh báo và xếp hàng ghi MySQL khi đến kỳ. Việc INSERT thực hiện ở DbWriter, giúp thao tác chờ database không nằm trực tiếp trong phần cập nhật giao diện.”

### 23.5. Lời trình bày mẫu khi mở code

**Mở `main.py`:** “Ở đây chương trình tạo QApplication, áp dụng giao diện, nạp cấu hình và tạo cửa sổ. app.exec là vòng lặp sự kiện để ứng dụng tiếp tục phản hồi.”

**Mở `Collector.sample`:** “Ở đây em đọc số liệu mới. Mạng và đĩa cung cấp bộ đếm tích lũy, nên em lấy chênh lệch hai lần chia thời gian thực tế để tính tốc độ. Cuối hàm, dữ liệu được gom thành snapshot và phát signal.”

**Mở `MainWindow.on_sample`:** “Đây là nơi nối các thành phần. Một mẫu được gửi cho các trang, chọn ghi theo chu kỳ và đưa vào engine cảnh báo. Mã ở đây không trực tiếp INSERT vào MySQL.”

**Mở `AlertEngine.check`:** “Engine giữ số mẫu liên tiếp vượt ngưỡng cho từng chỉ số. Sau khi đủ mẫu, nó xét thêm mức cảnh báo và cooldown để quyết định có tạo thông báo mới hay không.”

**Mở `DbWriter.run` rồi `_write`:** “run lấy công việc từ queue, bảo đảm kết nối, gọi hàm ghi rồi dọn dữ liệu cũ. Với metric, chương trình ghi số liệu tổng và top 5 CPU chứ không ghi mọi tiến trình.”

**Mở `RealtimeChart.push`:** “Dữ liệu gần đây nằm trong deque. Điểm mới được thêm cuối, điểm quá cũ bị bỏ đầu. Trục thời gian được đổi thành số giây tương đối, với điểm hiện tại ở 0.”

### 23.6. Trình tự demo dễ kiểm soát

1. **Tổng quan:** chỉ CPU/RAM/đĩa/Swap và ba loại biểu đồ.
2. **CPU:** phân biệt tổng CPU và từng luồng; không gọi `heat` là nhiệt độ.
3. **Bộ nhớ:** giải thích RAM dùng/còn và RSS của top tiến trình.
4. **Ổ đĩa, Mạng:** nhấn mạnh dung lượng so với tốc độ; tổng lưu lượng so với B/s.
5. **Tiến trình:** gõ tên một ứng dụng, đổi sort, bấm pause để thấy chỉ bảng ngừng cập nhật.
6. **Cảnh báo:** chỉ mức, chỉ số, thời gian và nhật ký. Nếu cần tạo ví dụ, có thể chỉnh ngưỡng trên form phù hợp với mức sử dụng đang thấy rồi chờ đủ mẫu; không cần tạo tải nặng chỉ để phát cảnh báo. Khi xong nhớ đưa cấu hình về giá trị muốn sử dụng.
7. **Cài đặt:** giải thích sample/log/sustain/cooldown là bốn thứ khác nhau.
8. **Lịch sử:** chỉ chọn máy/khoảng thời gian khi DB đã có mẫu; nếu không kết nối thì giải thích đúng trạng thái và dùng ảnh demo như tài liệu minh họa giao diện.

### 23.7. Những điểm nên mở sẵn trong editor

`main.py`, `Collector.sample`, `MainWindow.on_sample`, `AlertEngine.check`, `DbWriter.run`, `RealtimeChart.push`, `SettingsPage.save`. Đây là bảy vị trí đủ trình bày xương sống dự án; số dòng chính xác có ở chỉ mục cuối.

### 23.8. Nếu bị hỏi điều chưa biết

Có thể trả lời: “Phần đó em cần kiểm tra thêm để khẳng định chính xác. Trong phiên bản hiện tại, mã đang thực hiện ...” rồi chỉ vào hành vi đọc được. Không cần khẳng định chức năng chưa có hoặc đoán công dụng chỉ từ tên biến.

### 23.9. Bổ sung demo tab mới và phần tối ưu

Chuẩn bị một thư mục nhỏ có 2–3 thư mục con và vài tệp biết kích thước. Mở **Phân tích dung lượng**, bấm Quét, đối chiếu tổng byte, bảng thư mục con và top tệp. Nhấp đúp thư mục để giải thích đây là điều hướng trên cây đã quét. Bấm Lên một cấp, rồi mở thư mục chứa một tệp lớn từ bảng top.

Khi giải thích code, mở `scan_directory` để chỉ stack, heap và bước cộng dồn; mở `StoragePage.show_folder` để chỉ cách lấy con trực tiếp; mở `_render_buffer` và `SmoothWheelScroller.eventFilter` để trình bày các tối ưu. Nếu demo Dừng, chọn một vùng có đủ dữ liệu để thao tác kịp; không khẳng định bấm Dừng luôn kết thúc ngay một lời gọi I/O đang chậm.

**Lời trình bày mẫu:** “Tab mới duyệt filesystem thật bằng os.scandir. Em chỉ giữ cấu trúc thư mục và 50 tệp lớn nhất để tránh lưu toàn bộ danh sách tệp. ScanThread làm việc đọc đĩa, còn GUI nhận kết quả qua signal. Khi cuộn hoặc đổi tab, chương trình dùng lại dữ liệu và phần hình ảnh đã có để giảm xử lý lặp.”

<a id="phan-24"></a>
## 24. Câu hỏi vấn đáp và gợi ý trả lời

### 24.1. Dữ liệu CPU/RAM lấy từ đâu?

Từ psutil đọc thông tin do hệ điều hành cung cấp. Collector gom các chỉ số vào dictionary rồi phát signal. Không phải đọc ngược từ biểu đồ hay từ ảnh demo.

### 24.2. Tại sao dùng PySide6?

Trong dự án nó cung cấp Qt Widgets cho giao diện, Qt Charts cho biểu đồ và QtCore cho timer/thread/signal. Một bộ công cụ đáp ứng các phần cần dùng mà không phải tự vẽ toàn bộ giao diện từ đầu.

### 24.3. Tại sao cần MySQL nếu đã có biểu đồ?

Biểu đồ realtime chỉ giữ một đoạn dữ liệu ngắn trong bộ nhớ. MySQL giữ các mẫu đã ghi để xem lại sau, tổng hợp và lưu nhiều host. Không có DB, ứng dụng vẫn đo và hiển thị nhưng không có kho lịch sử dài hạn đó.

### 24.4. Ứng dụng có phải web không?

Không. Đây là ứng dụng desktop dùng QApplication/QMainWindow. Kết nối MySQL thực hiện trực tiếp qua PyMySQL; source không có backend HTTP.

### 24.5. Vì sao có nhiều file thay vì viết tất cả trong main.py?

Mỗi file phụ trách một nhóm trách nhiệm: đo, cảnh báo, lưu trữ, hiển thị, cấu hình. Tách như vậy giúp lần theo dữ liệu, dùng lại thành phần và sửa một phần mà ít phải chạm mọi phần còn lại.

### 24.6. main() khác MainWindow thế nào?

main là hàm khởi động ứng dụng. MainWindow là lớp cửa sổ chính, được main tạo đối tượng và hiện lên. Tên viết hoa thường chỉ lớp theo quy ước Python.

### 24.7. Signal/slot dùng để làm gì?

Đăng ký và truyền sự kiện giữa các thành phần, ví dụ Collector phát snapshot và MainWindow xử lý. Với các đối tượng Qt và ngữ cảnh thread tương ứng, cơ chế kết nối giúp chuyển xử lý đến nơi nhận phù hợp thay vì worker tự sửa widget.

### 24.8. QTimer có tạo thread không?

Không. Timer phát timeout trong ngữ cảnh luồng sở hữu nó khi event loop hoạt động. Collector được moveToThread trước, rồi tạo timer khi start chạy ở luồng đó.

### 24.9. Vì sao không time.sleep(1) trong GUI?

Vì sleep trên GUI chặn xử lý sự kiện trong khoảng chờ, làm cửa sổ kém phản hồi. Source dùng timer cho lấy mẫu và thread nền cho các công việc chờ/đọc.

### 24.10. Có bao nhiêu thread?

Có GUI, QThread cho Collector, writer khi bật DB, ScanThread khi quét dung lượng và các task thread pool khi cần. Ngoài ra còn có **một process con** lấy thông tin tiến trình. Thread và process là hai khái niệm khác nhau; tổng số thread không cố định bằng ba.

### 24.11. GUI thay đổi số liệu như thế nào?

MainWindow gọi `receive_sample` của các trang. Trang giữ mẫu mới nhất rồi xử lý `on_sample`; tab ẩn bỏ phần cập nhật giao diện nặng, nhưng buffer biểu đồ vẫn nhận dữ liệu. Khi hiện lại, trang áp dụng mẫu mới nhất và chỉ vẽ lại series nếu cần.

### 24.12. Tại sao CPU tổng là trung bình per_cpu?

Mỗi phần tử là phần trăm bận của một luồng CPU logic. Lấy trung bình biểu diễn mức sử dụng theo tổng năng lực các CPU logic trong mô hình đo của source.

### 24.13. Tại sao CPU tiến trình chia số core?

Source muốn chuẩn hóa giá trị psutil của tiến trình về phần trăm tổng năng lực máy. Biến cores ở đây là số luồng logic, không phải chỉ nhân vật lý.

### 24.14. Tại sao tốc độ mạng phải lấy hai lần đo?

API cung cấp bộ đếm byte tích lũy. Chênh lệch số byte chia chênh lệch thời gian mới là B/s. Nếu chỉ dùng số tích lũy thì đó không phải tốc độ.

### 24.15. Vì sao dùng monotonic cho dt?

Để đo khoảng thời gian không phụ thuộc việc người dùng/hệ thống chỉnh đồng hồ lịch. Timestamp để lưu ngày giờ vẫn dùng time.time và datetime.

### 24.16. RAM used có phải bằng tổng RSS không?

Không nhất thiết. Source lấy used = total - available. RSS là bộ nhớ resident theo tiến trình và có thể liên quan vùng chia sẻ; tổng RSS không đồng nhất với toàn RAM hệ thống đã dùng.

### 24.17. Cảnh báo có phát ngay khi CPU chạm 70% không?

Đồng hồ đổi mức theo mẫu chạm ngưỡng, nhưng thông báo chỉ tạo khi thỏa số mẫu duy trì và quy tắc mức/cooldown. Ngưỡng bằng cũng được tính vượt mức vì dùng >=.

### 24.18. Sustain bằng 3 có phải luôn đúng 3 giây?

Không. Đó là ba mẫu. Với chu kỳ khoảng 1 giây, thời gian quan sát có liên hệ khoảng vài giây nhưng còn phụ thuộc thời điểm bắt đầu vượt và nhịp timer. Đổi chu kỳ lấy mẫu sẽ đổi thời gian tương ứng.

### 24.19. Cooldown có ngăn cảnh báo critical mới không?

Nếu critical cao hơn mức ghi nhớ trước đó và streak đã đủ, source cho phát dù chưa hết cooldown. Cùng mức hoặc giảm mức thường phải đợi điều kiện thời gian.

### 24.20. Vì sao ghi dữ liệu bằng queue?

GUI chỉ đưa công việc vào hàng đợi nhanh; luồng writer thực hiện thao tác kết nối/chờ MySQL. Queue cũng cho phép giữ tạm một lượng công việc khi DB không sẵn sàng.

### 24.21. Queue đầy thì sao?

Mã cố bỏ một phần tử cũ rồi thêm công việc mới. Đây là chính sách giữ dữ liệu mới, chấp nhận khả năng mất dữ liệu cũ, không phải queue vô hạn.

### 24.22. Writer có lưu mọi tiến trình không?

Không. Mỗi metric lấy tối đa 5 tiến trình CPU cao nhất. Trang tiến trình vẫn có thể hiển thị nhiều tiến trình hơn vì nó nhận trực tiếp danh sách Collector, không đọc từ bảng process_samples.

### 24.23. Vì sao biểu đồ lịch sử không vẽ mọi mẫu?

Số mẫu dài hạn lớn. SQL gom bucket thời gian để lấy trung bình/đỉnh, giảm số điểm và dễ xem xu hướng. Việc gom có thể làm mượt các biến động ngắn, nên có thêm CPU max.

### 24.24. Các bảng liên hệ bằng gì?

hosts là bảng cha. metrics, process_samples và alerts giữ host_id làm khóa ngoại trỏ hosts.id. Chỉ mục host_id/ts phù hợp bộ lọc máy và thời gian.

### 24.25. Có tự tạo DB không?

Có. ensure_schema tạo database và bảng nếu chưa có, nếu tài khoản kết nối đủ quyền. Nút test cũng gọi hàm này.

### 24.26. Tại sao có DictCursor?

Để kết quả truy vấn truy cập theo tên cột như row['cpu'] thay vì chỉ dựa vị trí tuple. Cách này dễ đọc khi một truy vấn trả nhiều cột.

### 24.27. Hai máy có thể dùng chung DB không?

Có thể chạy ứng dụng trên nhiều máy, cấu hình cùng DB; mỗi bản tự đo máy nó rồi ghi với host_id. History cho chọn hostname. Không có cơ chế một bản GUI tự thu thập từ xa mọi máy trong source.

### 24.28. Tại sao tìm kiếm/sắp xếp bảng cần proxy?

Proxy cung cấp bộ lọc và thứ tự hiển thị trên model gốc. UserRole giữ giá trị thô giúp sắp số đúng thay vì sắp chuỗi đã định dạng.

### 24.29. Pause có dừng ghi MySQL không?

Không. Nó chỉ khiến ProcessesPage.on_sample bỏ qua cập nhật. MainWindow và Collector vẫn hoạt động, các trang khác và writer vẫn nhận dữ liệu theo logic riêng.

### 24.30. Lưu cài đặt có phải khởi động lại ứng dụng không?

Các thay đổi được áp dụng ngay qua signal: đổi chu kỳ timer, cấu hình engine/ngưỡng; DB/retention đổi thì restart writer. Không phải đóng mở cả ứng dụng cho các trường này.

### 24.31. Tại sao clear/update cấu hình thay vì gán dictionary khác?

Context giữ tham chiếu dictionary ban đầu. clear/update giữ cùng đối tượng để các nơi dùng chung thấy nội dung mới; gán self.cfg sang đối tượng khác sẽ không tự làm ctx.cfg đổi tham chiếu.

### 24.32. Có lưu nhiệt độ CPU không?

Không có chỉ số nhiệt độ CPU trong snapshot/schema/giao diện hiện tại. Biến heat là biểu đồ so sánh tải bốn luồng đầu, không phải nhiệt độ.

### 24.33. Chương trình có hoàn toàn không lỗi khi không đủ quyền không?

Không thể khẳng định. Có xử lý AccessDenied khi quét tiến trình và một số lỗi khác, nhưng không mọi lời gọi đều được bảo vệ đầy đủ. Khi thiếu quyền, danh sách tiến trình thu được có thể không đầy đủ.

### 24.34. Xóa lịch sử có xóa cả số liệu CPU không?

Nút ở AlertsPage chỉ xóa cảnh báo của host hiện tại. Metrics và process_samples được giữ cho tới chính sách retention hoặc thao tác quản trị khác.

### 24.35. Khi đóng ứng dụng, dữ liệu trong queue có chắc ghi hết?

Không. stop đặt cờ dừng và chờ có giới hạn; không có flush toàn bộ queue. Có thể nêu đây là hướng cải thiện độ bền dữ liệu.

### 24.36. Thống kê lưu lượng mạng lịch sử có chính xác tuyệt đối không?

Không. Mã lấy tổng tốc độ ở các mẫu đã ghi nhân log interval hiện tại. Đó là xấp xỉ, đặc biệt khi thiếu mẫu hoặc thay đổi chu kỳ ghi.

### 24.37. Đặc điểm hướng đối tượng nào thể hiện trong source?

Có đóng gói trạng thái/hành vi vào Collector, AlertEngine, Database...; kế thừa từ QObject, QMainWindow và Page; ghi đè on_sample theo từng trang; dùng chung giao diện gọi on_sample là ví dụ đa hình. Python không có private tuyệt đối chỉ vì tên bắt đầu bằng `_`.

### 24.38. Có thể gọi kiến trúc này là MVC hoàn chỉnh không?

Nên nói dự án có tách các lớp trách nhiệm và riêng bảng tiến trình dùng model/view/proxy của Qt. Không cần khẳng định toàn ứng dụng tuân thủ nghiêm một mô hình MVC chuẩn vì MainWindow vừa tạo UI vừa điều phối nhiều công việc.

### 24.39. Nếu chỉ được chọn một hàm để giải thích luồng toàn ứng dụng?

Chọn MainWindow.on_sample: nó nối mẫu từ Collector với mọi trang, lịch ghi và engine cảnh báo. Sau đó mở Collector.sample và DbWriter.run để đi sâu hai đầu vào/ra.

### 24.40. Hướng phát triển hợp lý của phiên bản này là gì?

Ưu tiên kiểm tra cấu hình và xử lý lỗi, bảo đảm dừng worker đúng, quản lý hàng đợi/transaction, phân biệt dữ liệu thiếu với 0, cải thiện refresh bất đồng bộ và độ chính xác thống kê. Nêu rõ đây là kế hoạch, không kể như chức năng đã làm.

### 24.41. Tab dung lượng có phải WizTree thật không?

Đây là mô phỏng đơn giản về tính năng và cách trình bày, dùng dữ liệu filesystem thật. Source không triển khai đọc MFT như WizTree, không vẽ từng tệp trên treemap và không có tính năng xóa tệp trong tab này.

### 24.42. Vì sao dùng heap thay vì sắp tất cả tệp?

Chỉ cần top 50 nên một min-heap tối đa 50 phần tử đủ giữ ứng viên. Chi phí duy trì top là O(F log 50), bộ nhớ cho danh sách tệp lớn là O(50); không cần giữ F đường dẫn rồi sort toàn bộ. Cây thư mục vẫn cần bộ nhớ theo số thư mục.

### 24.43. Thread nền và process nền khác nhau ở đây ra sao?

ScanThread chia sẻ bộ nhớ với GUI trong process chính và dùng `threading.Event`. ProcessSampler có bộ thông dịch riêng, dùng `multiprocessing.Event` và queue để chuyển snapshot. Tách process giúp giảm tranh chấp GIL cho các truy vấn tiến trình chậm, nhưng cần thêm RAM và quản lý vòng đời.

### 24.44. Bấm Dừng có xóa hay thay đổi tệp không?

Không. Nó chỉ đặt cờ hủy của lần quét đọc dữ liệu. Kết quả hoàn chỉnh lần trước vẫn được giữ. Các tệp do người dùng chọn không bị ghi lại hoặc xóa bởi thuật toán quét.

### 24.45. Vì sao cộng dung lượng khác Properties của Windows?

Source cộng kích thước logic, đếm hard link theo tên và bỏ qua mục liên kết/reparse point ở bên trong vùng duyệt. Quyền truy cập, tệp đang thay đổi, cấp phát block, nén và sparse file có thể khiến kết quả khác công cụ khác. Không nên chỉ dựa vào một con số khác nhau để kết luận phép cộng sai.

### 24.46. Vì sao sơ đồ có nhóm Các mục khác?

Treemap chỉ vẽ tối đa 24 vùng: 23 mục lớn nhất và một vùng cộng các mục còn lại. Đó là cách giới hạn số khối cần vẽ. Toàn bộ thư mục con vẫn có trong bảng, không bị xóa khỏi kết quả quét.

### 24.47. Cuộn 130 ms có nghĩa là chỉ đạt 7,7 FPS không?

Không. 130 ms là thời lượng chuyển từ vị trí hiện tại tới vị trí đích. Trong khoảng đó Qt có thể tạo nhiều khung hình. FPS phụ thuộc nhịp vẽ và event loop, không phải nghịch đảo thời lượng animation.

### 24.48. Vì sao queue tiến trình có 1 phần tử nhưng queue MySQL có 5000?

Queue tiến trình phục vụ trạng thái mới nhất nên không cần xem lại từng snapshot cũ. Queue MySQL giữ các công việc ghi lịch sử/cảnh báo còn chờ nên cần nhiều phần tử hơn. Hai queue khác mục đích, khác loại đối tượng và khác cách xử lý khi đầy.

### 24.49. Tại sao không cập nhật trực tiếp GUI trong scan_directory?

Thuật toán độc lập Qt nên có thể kiểm thử không mở cửa sổ. Worker chỉ phát tiến độ/kết quả; GUI nhận để thay model và widget. Cách tách này giữ trách nhiệm đọc dữ liệu riêng với trách nhiệm trình bày.

### 24.50. 17 bài kiểm thử có chứng minh luôn mượt và không bao giờ lỗi không?

Không. Chúng xác nhận các tình huống được nêu trong chương 30: tổng dung lượng, top tệp, hủy quét, một số lỗi, cache, điều hướng cập nhật và vòng đời sampler. Độ mượt thực tế còn cần đo trên dữ liệu và máy cụ thể; các trường hợp MySQL, ổ mạng chậm hoặc cấu hình bất thường không tự được chứng minh chỉ từ số bài test.

<a id="phan-25"></a>
## 25. Bài tập tự kiểm tra và thuật ngữ

### 25.1. Học theo ba lượt

**Lượt 1 — hiểu câu chuyện:** đọc mục 1, 4, 5 và 21. Tự vẽ lại luồng từ psutil đến GUI/DB mà không nhìn tài liệu.

**Lượt 2 — hiểu code trọng tâm:** đọc main, config, Collector.sample, MainWindow.on_sample, AlertEngine.check, DbWriter.run/_write. Với mỗi hàm, nói được đầu vào, thao tác chính, đầu ra/tác dụng.

**Lượt 3 — chuẩn bị hỏi sâu:** đọc phần Qt, chart, model/view, History và Settings, rồi chương 26–30 về multiprocessing, quét dung lượng, cache và kiểm thử; sau đó tự trả lời câu hỏi vấn đáp. Phần source nguyên bản ở cuối giúp xác nhận từng nhánh code.

### 25.2. Tự trả lời trước khi xem đáp án

1. Snapshot do lớp nào tạo? Ai nhận đầu tiên ở GUI?
2. Một giây nhận thêm 2.097.152 byte thì giao diện định dạng tốc độ thế nào?
3. CPU 92%, ngưỡng 70/90, sustain 3, đây là mẫu vượt đầu tiên: màu đồng hồ và thông báo ra sao?
4. Nếu sample interval đổi thành 500 ms, vòng lặp lấy tiến trình có tự chuyển sang quét mỗi 1,5 giây không?
5. Tại sao việc đổi log interval không cần tạo lại Collector?
6. PID có liên quan gì đến thứ tự hàng sau sort?
7. Nút Xóa cảnh báo ở khoảng 1 giờ thực sự xóa phạm vi nào?
8. Biểu đồ trực tiếp vẫn chạy khi MySQL tắt là nhờ phần nào độc lập?
9. Có đọc lại được mọi tiến trình của hôm qua không?
10. Với DB 30 ngày, tại sao cần bucket?

**Đáp án:**

1. Collector tạo; MainWindow.on_sample nhận qua signal.
2. 2,0 MB/s theo hệ số 1024 của ứng dụng.
3. Đồng hồ critical/đỏ; engine chưa đủ sustain nên chưa nhất thiết tạo thông báo.
4. Không. ProcessSampler có lịch riêng; Collector chỉ poll queue mỗi 500 ms. Chu kỳ worker còn tùy thời gian một lần truy vấn, không còn là `_tick % 3`.
5. Lịch ghi được kiểm tra tại MainWindow; Collector chỉ phụ trách lấy mẫu.
6. PID là định danh tiến trình, vị trí hàng có thể đổi độc lập; phải đọc giá trị PID qua model/proxy.
7. Toàn bộ cảnh báo host hiện tại, không chỉ một giờ.
8. Collector dùng psutil và GUI nhận snapshot không cần SELECT/INSERT thành công.
9. Không; chỉ lưu top 5 CPU tại kỳ ghi và dữ liệu còn chịu retention.
10. Giảm số điểm, tổng hợp xu hướng thay vì tải/vẽ hàng trăm nghìn mẫu riêng lẻ.

### 25.3. Bài tập tính nhanh

**Bài A — CPU tổng:** per_cpu = `[20, 40, 60, 80]`. CPU tổng `= (20+40+60+80)/4 = 50%`.

**Bài B — CPU tiến trình:** máy có 8 luồng logic, psutil báo tiến trình 240%. Source hiển thị `240/8 = 30%` tổng năng lực máy.

**Bài C — RAM:** total 16 GiB, available 4 GiB. Phần used do source tính là 12 GiB. Phần trăm hiển thị vẫn lấy `vm.percent`, không có dòng tự tính lại phần trăm từ RSS.

**Bài D — tốc độ đĩa:** read_bytes tăng 10 MiB trong 2 giây. Tốc độ đọc là 5 MiB/s, giao diện ghi xấp xỉ 5,0 MB/s theo quy ước nhãn của nó.

**Bài E — bucket:** X số giây 3700, bucket 300. `floor(3700/300)*300 = 3600`. Đây là ví dụ số học cho cách gom, không phải timestamp của một ngày cụ thể.

**Bài F — chọn kỳ ghi:** sample 2 giây, log 5 giây. Sau một mẫu đã được ghi tại t=0, các mẫu t=2 và t=4 chưa đủ; t=6 mới đủ điều kiện. Vì vậy kỳ ghi thực tế theo nhịp mẫu có thể là 6 giây.

### 25.4. Bảng thuật ngữ

| Thuật ngữ | Cách hiểu ngắn |
| --- | --- |
| Desktop app | Ứng dụng có cửa sổ chạy trên máy |
| GUI | Giao diện đồ họa |
| Widget | Thành phần giao diện |
| Layout | Bộ sắp xếp widget |
| Event loop | Vòng tiếp nhận/xử lý sự kiện |
| Signal | Tín hiệu báo một sự kiện có thể mang dữ liệu |
| Slot/callback | Hàm xử lý được gọi khi có sự kiện/kết quả |
| Thread | Luồng thực thi |
| Worker | Thành phần thực hiện công việc nền |
| Thread affinity | Luồng mà một đối tượng Qt thuộc về |
| Snapshot/sample | Gói số liệu tại một lần thu thập |
| Metric | Một đại lượng đo |
| Threshold | Ngưỡng phân loại |
| Streak/sustain | Số mẫu liên tiếp và yêu cầu duy trì |
| Cooldown | Khoảng chờ hạn chế lặp thông báo |
| Queue | Hàng đợi công việc |
| Pending | Công việc đang được giữ chờ xử lý xong |
| Schema | Cấu trúc bảng/ràng buộc database |
| Query | Truy vấn database |
| Transaction | Nhóm thay đổi có cơ chế commit/rollback |
| Autocommit | Tự commit câu lệnh theo chế độ kết nối |
| Retention | Chính sách giữ dữ liệu bao lâu |
| Bucket | Ô/khoảng để gom dữ liệu |
| Series | Một chuỗi dữ liệu trên biểu đồ |
| Axis | Trục biểu đồ |
| Legend | Chú giải tên/màu các series |
| Tooltip | Thông tin hiện gần con trỏ |
| Deque | Cấu trúc hàng đợi hai đầu |
| Model/view/proxy | Dữ liệu trình bày / phần hiển thị / tầng lọc và sắp xếp |
| PID | Mã định danh tiến trình |
| RSS | Dung lượng bộ nhớ resident của tiến trình |
| Hostname | Tên máy |
| Mountpoint | Vị trí truy cập phân vùng |
| Timestamp | Mốc thời gian biểu diễn bằng số |
| ms | Mili giây, 1000 ms = 1 giây |
| B và b | Byte và bit; 1 byte = 8 bit |
| JSON | Định dạng văn bản cho dữ liệu có cấu trúc |
| QSS | Quy tắc định dạng widget của Qt |

<a id="phan-26"></a>
## 26. app/process_sampler.py: lấy danh sách tiến trình bằng multiprocessing

### 26.1. Vấn đề mà file này giải quyết

Danh sách tiến trình không chỉ có tên và PID. Mã còn lấy người dùng, trạng thái, số thread, RAM, thời gian bắt đầu và mức CPU. Trên Windows, một số truy vấn psutil cho nhiều tiến trình có thể tốn đáng kể thời gian. Nếu thực hiện chung đường thu thập chính, việc có snapshot CPU/RAM mới cũng bị kéo dài; trong CPython có GIL, QThread riêng vẫn không đồng nghĩa hoàn toàn không tranh thời gian Python với GUI.

File này tách công việc đó thành một **tiến trình hệ điều hành riêng**. GUI và Collector vẫn ở process chính; process con không tạo widget, không kết nối MySQL và không tự xét cảnh báo.

```mermaid
flowchart LR
    OS[Hệ điều hành] --> S[sample_processes trong process con]
    S --> Q[Multiprocessing Queue, tối đa 1 snapshot]
    Q --> C[Collector.poll theo nhịp lấy mẫu]
    C --> W[MainWindow nhận snap]
    W --> P[Trang tiến trình và các biểu đồ top]
```

### 26.2. Các thành phần và trạng thái

| Thành phần | Vai trò |
| --- | --- |
| `sample_processes(cores, stop=None)` | Tạo danh sách dictionary tiến trình từ psutil |
| `_run_sampler(output, stop, cores)` | Target chạy trong process con, lặp lấy dữ liệu và gửi kết quả |
| `ProcessSampler` | Đối tượng điều khiển worker ở process chính |
| `cores` | Số CPU logic để chuẩn hóa CPU tiến trình |
| `process` | `multiprocessing.Process`, chưa start thì là None |
| `output` | Queue giao tiếp giữa hai process |
| `stop_event` | Cờ dừng dùng được giữa hai process |

### 26.3. sample_processes(): đọc theo từng nhóm lệnh

Danh sách `attrs` yêu cầu các trường `pid`, `name`, `username`, `status`, `num_threads`, `memory_info`, `memory_percent`, `create_time`. `psutil.process_iter(attrs)` cung cấp từng đối tượng Process cùng `proc.info`.

Với mỗi tiến trình, hàm kiểm tra cờ dừng nếu có, bỏ PID 0 và tạo một dictionary:

| Khóa trả về | Nguồn/biến đổi | Ý nghĩa |
| --- | --- | --- |
| `pid` | `info['pid']` | Mã tiến trình |
| `name` | Tên hoặc `?` khi rỗng | Tên hiển thị |
| `user` | Phần cuối của username tách bằng `\` | Người dùng dạng ngắn |
| `status` | psutil trả về | Trạng thái, dùng gom nhóm trong trang tiến trình |
| `threads` | `num_threads` hoặc 0 | Số luồng trong tiến trình |
| `cpu` | `round(proc.cpu_percent(None)/cores, 1)` | CPU trên tổng năng lực logic của máy |
| `mem` | `round(memory_percent or 0, 2)` | Phần trăm RAM |
| `rss` | `memory_info.rss` hoặc 0 | Byte RAM resident |
| `started` | `create_time` hoặc 0 | Unix timestamp bắt đầu |

`NoSuchProcess`, `AccessDenied`, `ZombieProcess` trong khối xử lý được bỏ qua để một tiến trình biến mất/thiếu quyền không làm hỏng cả danh sách. Vì việc đọc attrs có thể đang diễn ra trước khi vòng lặp nhận phần tử, cờ dừng không cắt ngang mọi lời gọi hệ điều hành đang chờ.

Ví dụ một phần tử minh họa:

```python
{"pid": 42, "name": "demo.exe", "user": "user", "status": "running",
 "threads": 3, "cpu": 7.0, "mem": 1.23, "rss": 2048, "started": 100}
```

### 26.4. _run_sampler(): chu kỳ độc lập với QTimer

Worker gọi `sample_processes`, thử đưa kết quả vào queue bằng `put_nowait`, rồi đợi cờ dừng với:

```python
stop.wait(max(1.0, 3.0 - (time.monotonic() - started)))
```

Đây là `Event.wait(timeout)`, không phải vòng lặp bận. Đặt cờ sẽ đánh thức phần chờ sớm. Nếu một lượt lấy dữ liệu và gửi mất `D` giây, khoảng giữa các lần bắt đầu xấp xỉ `D + max(1, 3-D)`:

| D minh họa | Chờ sau lượt | Khoảng giữa hai lượt |
| --- | --- | --- |
| 0,4 giây | Khoảng 2,6 giây | Khoảng 3 giây |
| 2,5 giây | Ít nhất 1 giây | Khoảng 3,5 giây |
| 7 giây | Ít nhất 1 giây | Khoảng 8 giây |

Không được giải thích “worker bảo đảm quét đúng mỗi 3 giây”. Đổi chu kỳ lấy mẫu trên Settings chỉ đổi timer Collector, không sửa biểu thức chờ này.

### 26.5. Queue có giới hạn và ý nghĩa latest snapshot

Queue dùng `maxsize=1`. Nếu còn snapshot cũ, worker cố lấy nó ra rồi đưa bộ mới vào. Có xử lý `Full`/`Empty` vì hai process hoạt động đồng thời; không nên hứa trong mọi thời điểm queue luôn chứa chính xác bộ mới nhất vừa tạo. Mục tiêu là tránh tích backlog và ưu tiên trạng thái mới trong lần công bố tiếp theo.

Khác `queue.Queue` của DbWriter, `multiprocessing.Queue` phải tuần tự hóa dữ liệu để truyền giữa process. Danh sách bên nhận là một đối tượng Python trong process chính; sửa trực tiếp một dictionary ở process con không làm GUI tự thấy thay đổi.

`output.cancel_join_thread()` giúp worker không phải chờ feeder thread gửi hết dữ liệu khi thoát. Điều đó phù hợp một luồng trạng thái nhất thời; nó không phải cơ chế lưu trữ bền vững hay bảo đảm gửi hết snapshot cuối.

### 26.6. ProcessSampler.start(): vì sao dùng spawn và target cấp module?

`multiprocessing.get_context('spawn')` tạo một Python interpreter mới cho worker. Mã tạo Queue, Event rồi Process với target `_run_sampler`, truyền các đối số cần thiết và đặt `daemon=True`.

Target đặt ở cấp module để multiprocessing có thể tìm/import nó theo tên. Không truyền MainWindow hay QWidget sang process con. `start()` trả sớm nếu đã có đối tượng process, tránh tạo nhiều worker do gọi lặp. Trong main.py, điều kiện `__main__` ngăn việc import khi spawn lại khởi động thêm GUI.

`daemon=True` không biến worker thành dịch vụ Windows. Ở đây nó là chế độ vòng đời của multiprocessing; ứng dụng vẫn chủ động gọi `stop()` khi đóng.

### 26.7. poll(): không chờ kết quả mới

`poll()` dùng `get_nowait()` để rút các phần tử sẵn có, giữ kết quả cuối và dừng khi gặp `Empty`. Chưa nhận được gì thì trả None. Hàm không chạy lại psutil, không gọi `join()` và không đợi một lần quét hoàn tất.

Collector chỉ thay `_processes` khi kết quả khác None. Bởi vậy giữa hai lần worker công bố, cùng danh sách tiếp tục được tái dùng và `ProcessesPage.last` có thể phát hiện bằng so sánh danh tính `is`.

### 26.8. stop(): dọn worker do ứng dụng tạo

1. Nếu chưa có process thì trả ngay.
2. Đặt `stop_event` để worker tự kết thúc.
3. Chờ `join(timeout=0.5)`.
4. Nếu worker còn sống, gọi terminate cho **worker lấy thông tin do ứng dụng sở hữu**, rồi chờ thêm tối đa 1 giây.
5. Nếu đã chết, đóng handle process; đóng queue và đặt các tham chiếu về None.

Đây là quy trình của process đọc trạng thái, khác chức năng kết thúc một tiến trình được chọn trong bảng. Source chưa có bộ giám sát tự khởi động lại nếu worker chết bất ngờ; `poll()` cũng không tự báo “dữ liệu đã cũ” lên GUI. Có thể nêu đó là giới hạn hiện tại.

<a id="phan-27"></a>
## 27. app/disk_scan.py: thuật toán phân tích dung lượng

### 27.1. Đầu vào, đầu ra và phạm vi

Hàm chính `scan_directory(path, cancel, progress=None)` nhận đường dẫn gốc, một cờ hủy có `is_set()` và callback tiến độ tùy chọn. Nó chỉ đọc metadata filesystem; không mở nội dung tệp để phân tích, không sửa/xóa tệp và không gọi MySQL.

Kết quả hoàn chỉnh là `ScanResult`. Nếu bị hủy thì ném `ScanCancelled`; nếu không đọc được gốc thì ném lỗi cho worker xử lý. `disk_scan.py` không import Qt, nên có thể chạy unit test mà không mở cửa sổ.

### 27.2. Dataclass Folder

`@dataclass` tạo các phương thức khởi tạo và biểu diễn đối tượng từ khai báo trường. `field(default_factory=list)` tạo danh sách con riêng cho từng Folder, tránh nhiều đối tượng dùng nhầm một list mặc định.

| Trường | Trong khi duyệt | Sau khi tổng hợp |
| --- | --- | --- |
| `path` | Đường dẫn thư mục | Không đổi |
| `direct_size` | Cộng byte các tệp nằm trực tiếp | Vẫn chỉ byte tệp trực tiếp |
| `size` | Chưa tổng hợp đầy đủ | Byte tệp trực tiếp + byte toàn bộ thư mục con |
| `files` | Ban đầu chỉ đếm tệp trực tiếp | Tổng số tệp ở mọi cấp phía dưới, gồm tệp trực tiếp |
| `children` | Các Folder con trực tiếp | Cấu trúc cây để điều hướng |

Không có một Folder cho từng tệp. Mỗi nút này chỉ đại diện **thư mục**; các đường dẫn tệp chỉ được giữ lâu dài trong top 50 nếu đủ lớn.

### 27.3. Dataclass ScanResult

| Trường | Công dụng |
| --- | --- |
| `root` | Nút thư mục gốc chứa tổng số byte/tệp |
| `largest_files` | Danh sách tối đa 50 tuple `(size, path)`, đã xếp giảm dần |
| `errors` | Số lỗi truy cập mà thuật toán ghi nhận, không phải số mọi tệp bị thiếu |
| `skipped_links` | Số mục con liên kết/reparse point bị bỏ qua |
| `elapsed` | Thời gian đo cho công việc quét/tổng hợp ở worker, không phải thời gian vẽ GUI |
| `folders` | Dictionary `path -> Folder`, tạo sẵn trước khi trả kết quả |

`folders` chứa tham chiếu đến những Folder trong cây, không sao chép một cây mới. Việc lập dictionary ở worker giảm công việc duyệt lại cây trên GUI khi nhận kết quả.

### 27.4. Chuẩn hóa đường dẫn và các cấu trúc làm việc

`os.path.expanduser` xử lý ký hiệu thư mục người dùng; `os.path.abspath` đổi thành đường dẫn tuyệt đối. Thuật toán tạo:

```python
root = Folder(path)
pending = [root]
visited = []
largest = []
```

`pending` là stack thư mục đang chờ; `visited` giữ thứ tự đã thăm để cộng dồn ngược; `largest` là min-heap top tệp. Các cấu trúc chứa tham chiếu hoặc tuple cần thiết, không giữ nội dung byte của các tệp.

### 27.5. Duyệt bằng stack và os.scandir

Mỗi lượt lấy thư mục cuối bằng `pending.pop()`, đưa vào visited rồi mở `os.scandir(folder.path)` bằng `with`. Lần lượt đọc metadata từng entry:

1. Kiểm tra cờ hủy trước khi làm tiếp.
2. `entry.stat(follow_symlinks=False)` lấy thông tin mục mà không đi theo symlink ở chính phép stat đó.
3. Nếu là symlink hoặc có cờ Windows reparse point thì tăng skipped_links và bỏ qua.
4. Nếu là thư mục, tạo Folder con, nối vào children và đưa vào stack.
5. Nếu là tệp thường, cộng `st_size`, tăng bộ đếm và xét vào heap.

Đây là duyệt sâu bằng stack, tránh dùng hàm đệ quy Python theo độ sâu thư mục. Vòng `with` kết thúc trước khi mở thư mục tiếp theo nên không cần giữ tất cả handle thư mục tổ tiên đang mở cùng lúc.

### 27.6. Vì sao kiểm tra symlink/reparse point?

Một liên kết thư mục có thể trỏ lại cha hoặc trỏ ra ngoài vùng người dùng muốn xem. Nếu đi theo một cách vô điều kiện, chương trình có thể lặp vòng, đếm lại dữ liệu hoặc đi vào vùng không dự kiến.

Source kiểm tra cả `stat.S_ISLNK(info.st_mode)` và bit `FILE_ATTRIBUTE_REPARSE_POINT` trong thuộc tính Windows. Vì reparse point rộng hơn junction/symlink, một số mục đặc biệt như placeholder của dịch vụ lưu trữ cũng có thể bị bỏ qua. Kiểm tra áp dụng cho các entry bên trong vùng duyệt; đường dẫn gốc được chọn vẫn được mở bằng scandir, không có bước từ chối riêng nếu chính đường dẫn gốc là một liên kết.

### 27.7. Heap top 50 tệp: giải thích bằng ví dụ

Python `heapq` dùng min-heap: phần tử nhỏ nhất nằm ở đầu. Với mục `(size, path)`, kích thước là tiêu chí so sánh trước; nếu bằng nhau thì đường dẫn làm tiêu chí phụ.

```python
if len(largest) < 50:
    heapq.heappush(largest, item)
else:
    heapq.heappushpop(largest, item)
```

Để dễ hình dung, giả sử chỉ giữ top 3: sau khi gặp 10, 40, 20 byte, heap giữ ba giá trị đó. Gặp 5 thì nó bị loại vì nhỏ hơn nhóm đang giữ. Gặp 100 thì 10 bị loại và còn 20, 40, 100. Cuối cùng mới sort giảm dần để hiển thị 100, 40, 20.

Trong mã thật giới hạn là 50, không phải 3. Một tệp nhỏ vẫn được tính vào tổng dung lượng dù không xuất hiện trong bảng top. Heap chỉ quyết định danh sách tệp lớn nhất, không quyết định có đếm tệp vào tổng hay không.

### 27.8. Tổng hợp ngược: vì sao dùng reversed(visited)?

Một thư mục được đưa vào visited trước những thư mục bên dưới nó. Duyệt ngược bảo đảm các con đã có tổng trước lúc tính cha:

```python
folder.size = folder.direct_size + sum(child.size for child in folder.children)
folder.files += sum(child.files for child in folder.children)
```

Ví dụ minh họa:

```text
demo/
  root.bin       10 byte
  images/
    a.bin        20 byte
    nested/
      b.bin      30 byte
```

`nested` có size 30, files 1; `images` có direct_size 20, size 50, files 2; `demo` có direct_size 10, size 60, files 3. Không cộng thêm “kích thước đối tượng thư mục” vào tổng: đây là tổng kích thước tệp mà thuật toán đọc được.

### 27.9. Hủy, lỗi và tiến độ

Hủy được kiểm tra ở đầu vòng thư mục, mỗi entry và mỗi bước tổng hợp. Khi đặt cờ, thuật toán ném `ScanCancelled` tại lần kiểm tra tiếp theo; không trả một ScanResult dở dang. Một lời gọi filesystem đang chậm vẫn có thể phải chờ trước khi kiểm tra được cờ.

Lỗi đọc thư mục gốc được ném ra ngoài vì không thể coi đó là một lần quét hợp lệ. Lỗi đọc một entry hoặc thư mục con được đếm vào errors và phần khác tiếp tục. Vì vậy kết quả có errors có thể là tổng chưa đầy đủ.

Tiến độ gồm số tệp đã đếm, số thư mục đã mở để xử lý và đường dẫn đang xét. Callback bị giới hạn khoảng 0,15 giây giữa các lần phát trong vòng duyệt; không phát một tín hiệu cho từng tệp. Source không biết trước tổng số mục nên không có phần trăm hoàn tất chính xác.

### 27.10. Độ phức tạp và giới hạn số liệu

Gọi F là số tệp thường đọc được, D là số thư mục và K=50. Phần xử lý dữ liệu có chi phí khoảng **O(F log K + D)**, thêm O(K log K) để sắp top cuối; bộ nhớ giữ cây/stack/chỉ mục và top có bậc **O(D + K)**, không tính độ dài đường dẫn và chi phí Python. Thời gian I/O filesystem không thể suy ra chỉ từ công thức thuật toán.

Kích thước lấy từ `st_size` là dung lượng logic, không phải số block cấp phát. Hard link tính theo mỗi tên tệp; không có tập inode để khử đếm trùng. Tệp đang thay đổi, thiếu quyền, mục bị bỏ qua, sparse/nén và việc duyệt sang điểm mount thông thường ở hệ khác có thể làm kết quả khác công cụ khác. Đây không phải snapshot filesystem nguyên tử và cũng không phải bộ đọc MFT của NTFS.

<a id="phan-28"></a>
## 28. app/pages/storage.py: tab WizTree đơn giản

### 28.1. Bốn lớp và mối quan hệ

| Lớp | Trách nhiệm |
| --- | --- |
| `ScanThread(QThread)` | Chạy scan_directory và phát tiến độ/kết quả/lỗi |
| `SizeModel(QAbstractTableModel)` | Cung cấp dữ liệu thư mục/tệp cho bảng |
| `Treemap(QWidget)` | Vẽ sơ đồ diện tích theo dung lượng và xử lý nhấp đúp |
| `StoragePage(Page)` | Tạo giao diện, bắt thao tác và điều phối các lớp trên |

Một lần quét tạo một ScanThread. Việc nhấp vào một thư mục **sau khi quét xong** chỉ đọc cây trong RAM, không tạo thêm worker quét mới.

### 28.2. Các thành phần trong StoragePage.__init__

Trang có ô đường dẫn mặc định là thư mục người dùng, nút chọn thư mục, Quét và Dừng; ba thẻ dung lượng/số tệp/số thư mục con; trạng thái quét và progress bar; nút Lên một cấp và đường dẫn đang xem; treemap; bảng thư mục con; bảng top 50 tệp lớn.

`worker=None` nghĩa là chưa có lần quét đang được quản lý. `result` giữ bộ kết quả hoàn chỉnh gần nhất, `folders` là chỉ mục từ kết quả, `current` là Folder đang được hiển thị. Những biến này là trạng thái của trang, không phải cấu hình được ghi vào JSON.

### 28.3. ScanThread.run(): phân biệt tín hiệu hoàn thành với finished

Trong `run`, worker gọi `scan_directory(self.path, self.cancel, self.progress.emit)`:

| Tình huống | Tín hiệu dữ liệu |
| --- | --- |
| Thành công | `completed.emit(result)` |
| Bắt ScanCancelled | `completed.emit(None)` |
| Ngoại lệ khác | `failed.emit(str(exc))` |

Sau khi run kết thúc, QThread phát thêm tín hiệu `finished`. `completed` ở đây là tên do ứng dụng tự đặt để mang dữ liệu; nó không đồng nghĩa tín hiệu finished có sẵn của Qt. `on_finished` dùng để xóa worker và mở lại các điều khiển, dù lần chạy thành công, hủy hay lỗi.

`cancel` là `threading.Event` vì worker và GUI ở cùng process. Worker đang chạy một hàm duyệt thư mục, không chạy event loop Qt riêng trong run, nên đặt cờ dùng chung phù hợp hơn việc trông chờ một queued slot được xử lý ngay trong worker đó.

### 28.4. choose_directory, start_scan và set_busy

`choose_directory` chỉ mở hộp thoại và chép đường dẫn được chọn vào ô, không tự quét. `start_scan` bỏ qua nếu đã có worker, bỏ khoảng trắng, mở rộng đường dẫn và kiểm tra `os.path.isdir`. Đầu vào không hợp lệ sẽ báo cho người dùng.

Nếu hợp lệ, trang tắt ô nhập/nút chọn/nút Quét, bật Dừng và hiện progress bar rồi nối các signal trước khi `worker.start()`. Progress bar có range `(0, 0)` nên là chỉ báo **đang xử lý**, không phải 0% hay 100% dung lượng.

### 28.5. on_progress và cancel_scan

`on_progress` cập nhật số tệp/thư mục và giữ đường dẫn đang quét trong tooltip, nhưng bỏ qua tín hiệu đến muộn sau khi đã yêu cầu hủy. `cancel_scan` gọi `worker.cancel.set()`, tắt nút Dừng và đổi dòng trạng thái. Nó không gọi QThread.terminate và không sửa/xóa cây kết quả cũ.

Nếu quét xong quá nhanh trước khi cờ được quan sát, có thể đã có kết quả hoàn chỉnh. Hủy có nghĩa yêu cầu thuật toán dừng ở điểm kiểm tra kế tiếp, không có khả năng đảo ngược một kết quả đã hoàn tất.

### 28.6. on_completed, on_failed và on_finished

Nếu kết quả là None, trang báo đã dừng và giữ bộ cũ. Nếu có ScanResult, trang nhận `result.folders` đã tạo sẵn, cập nhật ba thẻ, tạo tối đa 50 dòng tệp và gọi `show_folder(root.path)`.

Số thư mục con trên thẻ là `len(folders)-1`, loại chính thư mục gốc. Dòng trạng thái ghi thời gian quét, số lỗi và mục liên kết bị bỏ qua; đây không phải lời cam kết đã đọc mọi byte trên ổ đĩa.

`on_failed` hiển thị lỗi và không thay bộ kết quả hoàn chỉnh trước đó. `on_finished` gọi `deleteLater()`, đặt worker về None và bật lại các điều khiển. Các mục cũ vẫn có thể đang hiện trong khi lần quét mới chạy; ô đường dẫn quét và đường dẫn dữ liệu đang xem vì thế có thể khác nhau cho tới khi có kết quả mới.

### 28.7. SizeModel: dữ liệu thật và dữ liệu hiển thị

Mỗi dòng có dạng tuple:

```python
(ten, so_byte, so_tep, ti_le_phan_tram, duong_dan_day_du)
```

`set_rows` sắp xếp theo cột/order đang chọn rồi reset model. `sort` cập nhật cột/order và gọi lại set_rows. Các giá trị byte/phần trăm trong tuple vẫn là số, nên sort không bị nhầm thứ tự chuỗi “100 MB” với “20 MB”. Đây là cách khác bảng tiến trình: SizeModel tự sắp xếp rows, không có QSortFilterProxyModel.

`data` chỉ xử lý DisplayRole, ToolTipRole và TextAlignmentRole. DisplayRole trả tuple chuỗi đã định dạng trong `_display_cache`; TooltipRole trả đường dẫn đầy đủ; các cột số căn phải. Role không cần thiết trả None sớm. Cache theo số hàng, xóa khi reset; khi đủ 2048 hàng đã được định dạng thì xóa để giới hạn bộ nhớ. Đây không phải một cache LRU.

`rowCount` trả 0 với parent hợp lệ vì model là bảng phẳng, không phải tree model. Chuyển thư mục được điều phối bởi StoragePage, không phải mở các nhánh QModelIndex của một QTreeView.

### 28.8. show_folder, go_up và hai mẫu số tỷ lệ

`show_folder(path)` tra `self.folders.get(path)`. Có nút thì đặt current, hiện đường dẫn, chỉ bật Lên một cấp nếu chưa ở gốc, rồi tạo dòng cho **children trực tiếp**. Tỷ lệ từng thư mục con được tính:

```text
Tỷ lệ thư mục con = child.size / current_folder.size × 100
Tỷ lệ tệp trong bảng top = file_size / scan_root.size × 100
```

Hai mẫu số khác nhau có chủ đích. Bảng thư mục con thay khi điều hướng; bảng top tệp vẫn xét toàn bộ gốc đã quét. Thư mục chứa tệp trực tiếp thì tổng tỷ lệ các thư mục con có thể nhỏ hơn 100%; phần tệp trực tiếp được ghi ở phụ đề và một vùng riêng trên sơ đồ.

`go_up` dùng dirname của current.path và tra cây hiện có, đồng thời không cho đi ra ngoài nút gốc bằng nút Lên một cấp. Nhấp đúp một hàng thư mục lấy path từ model; nhấp đúp tệp ở bảng top gọi `QDesktopServices.openUrl` với thư mục chứa tệp, không mở hay chạy chính tệp đó.

### 28.9. Treemap: thuật toán chia vùng đơn giản

`set_entries` loại mục dung lượng không dương, xếp giảm dần và giữ tối đa 23 mục riêng. Nếu nhiều hơn, tạo “Các mục khác” bằng tổng phần còn lại. Các tệp trực tiếp trong thư mục được đưa vào một nhóm, không vẽ từng tệp.

Khi vẽ, bắt đầu với hình chữ nhật còn trống. Với mỗi mục:

1. Tính `ratio = size / total_remaining`.
2. Nếu vùng còn lại rộng hơn cao, cắt một phần chiều rộng theo ratio; ngược lại cắt chiều cao.
3. Lưu box để phục vụ hover/nhấp đúp, tô màu rồi giảm vùng và tổng còn lại.
4. Chỉ viết tên/dung lượng nếu box đủ rộng/cao; rút gọn tên theo độ rộng.

Ví dụ vùng 600×200 có hai mục 300 và 100 byte thì mục đầu nhận 75% diện tích, phần còn lại 25%. Đây là kiểu chia theo cạnh dài đơn giản, không phải thuật toán squarified treemap và không bảo đảm mọi khối đều gần hình vuông.

### 28.10. Cache treemap và thao tác chuột

Lần cần vẽ mới, Treemap tạo QPixmap theo kích thước và devicePixelRatioF, tô kín nền rồi `_draw_map`. Những lần paint tiếp theo chỉ blit pixmap đã có. Cache bị bỏ khi đổi entries, resize, font/palette/style hoặc khi nhận thấy DPR khác; không phải mỗi lần cuộn lại chia và vẽ toàn bộ các box.

`boxes` vẫn giữ hình học và dữ liệu để mouseMoveEvent tìm vùng chứa con trỏ. Tooltip chỉ dựng lại khi sang một box khác, được ẩn khi rời widget. Nhấp đúp chỉ phát activated nếu box có đường dẫn thư mục; nhóm “Các mục khác” và nhóm tệp trực tiếp không có đường dẫn nên không điều hướng từ đó. Bạn vẫn có thể tìm các thư mục còn lại trong bảng.

### 28.11. shutdown và phạm vi lưu trữ

Khi MainWindow đóng, `StoragePage.shutdown` đặt cờ hủy rồi `worker.wait()` nếu còn worker. Cách chờ này không có timeout, nên truy vấn filesystem đang bị kẹt vẫn có thể kéo dài việc đóng ứng dụng. Không được nói dừng luôn tức thì trong mọi trường hợp.

Kết quả dung lượng chỉ nằm trong RAM của trang. Không có bảng MySQL mới cho cây thư mục, không tự ghi snapshot quét xuống file và không có tác vụ quét định kỳ. Chạy lại ứng dụng cần quét lại; bấm Quét là cách cập nhật dữ liệu khi tệp đã thay đổi.

<a id="phan-29"></a>
## 29. Giải thích các tối ưu giúp giao diện mượt hơn

### 29.1. Phân biệt bốn loại chi phí

| Loại chi phí | Ví dụ | Cách xử lý trong phiên bản hiện tại |
| --- | --- | --- |
| Chờ hệ điều hành/I/O | Metadata thư mục, truy vấn tiến trình | ScanThread cho filesystem; process riêng cho danh sách tiến trình |
| Xử lý Python lặp | Định dạng từng ô, tạo lại dãy X | Cache display row/cell và numeric X |
| Bố trí và vẽ Qt | Chỉnh trục, nhãn, hình treemap | Tránh cập nhật không đổi; cache text item và pixmap treemap |
| Cách phản hồi thao tác | Bánh xe nhảy từng dòng | ScrollPerPixel và animation thanh cuộn |

Chỉ đưa một hàm vào QThread không tự xử lý cả bốn loại chi phí. Ngược lại, animation chỉ làm chuyển động liên tục; nó không chữa được việc event loop bị chặn bởi một tác vụ quá lâu.

### 29.2. MainWindow vẫn gửi mẫu cho mọi trang, tại sao không thừa?

Trang cần giữ dữ liệu gần đây ngay cả lúc không được chọn. `Page.receive_sample` giữ `_last_sample`, còn on_sample của các trang trực tiếp đẩy số liệu vào deque trước khi kiểm tra isVisible. Phần được bỏ qua là cập nhật nhãn/cột/donut/top và model bảng ở tab ẩn.

Không nói “mọi tab ẩn ngừng nhận dữ liệu”. Nếu ngừng cả dữ liệu, khi quay lại biểu đồ sẽ mất khoảng thời gian người dùng xem tab khác. Thiết kế hiện tại tách phần **ghi nhớ dữ liệu** khỏi phần **chuyển dữ liệu sang hình ảnh**.

### 29.3. Vì sao Page có timer 0 ms khi hiện lại?

showEvent đăng ký `_refresh_timer.start(0)` để áp dụng mẫu cuối ở một lượt xử lý sự kiện tiếp theo, thay vì nhét mọi cập nhật vào ngay trong call stack hiện trang. `_refresh_visible` kiểm tra lại trang còn hiện không. Nếu có snapshot mới tới trước, receive_sample dừng timer đang chờ và xử lý mẫu đó để giảm refresh trùng.

Timer 0 ms không tạo thêm thread, không bảo đảm chạy trước mọi sự kiện khác và không có nghĩa công việc không tốn thời gian. Nó chỉ điều phối thời điểm làm mới trong event loop.

### 29.4. Cache revision của biểu đồ

Khi cùng một mẫu được đưa lại trong quá trình show trang và show widget con, kiểm tra timestamp/values ngăn thêm điểm trùng. `_rendered_revision == _revision` ngăn việc gọi set_data thêm lần nữa chỉ vì widget hiện lại mà dữ liệu chưa thay đổi.

BarChart giữ `_last_data` bằng tuple để bỏ qua bộ categories/columns giống trước. `_label_layout` giảm thay lại nhãn trục khi danh mục và độ rộng chưa đổi. Donut chỉ thay giá trị/màu slice khi cần. BaseView chỉ cache text item, tránh tạo cache ảnh lớn cho mỗi đường dữ liệu thay đổi liên tục.

### 29.5. Tại sao cache từng ô bảng có tác dụng?

QTableView có thể hỏi model nhiều vai trò cho cùng một ô trong lúc bố trí/vẽ. Nếu mỗi lần đều chạy fmt_bytes, strftime, f-string và truy cập enum qua binding Python, chi phí cộng dồn dễ nhận thấy khi cuộn nhiều ô.

ProcessModel giữ tuple giá trị thô để sort, rồi cache chuỗi theo `(row, column)`. SizeModel cache cả tuple chuỗi của một hàng được xem. Cả hai trả sớm cho role không hỗ trợ và dùng các mã role/cờ căn lề đã lấy sẵn. Cache luôn bị xóa khi thay dữ liệu; không dùng lại hàng đã đổi thứ tự mà vẫn giữ chuỗi của vị trí cũ.

### 29.6. Bộ nhớ đổi lấy công việc vẽ ít hơn

| Cache/cấu trúc | Phạm vi giữ | Cách hết hiệu lực |
| --- | --- | --- |
| `_last_sample` | Một mẫu tổng gần nhất cho mỗi trang, cùng tham chiếu trong process chính | Snapshot tiếp theo |
| RealtimeChart.buffer | Cửa sổ thời gian và giới hạn số điểm | Bỏ điểm cũ/thêm điểm mới |
| ProcessModel._display_cache | Các ô của bộ process rows hiện tại | set_rows |
| SizeModel._display_cache | Tối đa khoảng 2048 hàng đã định dạng | Reset/sort hoặc xóa khi chạm giới hạn |
| Treemap._image | Một ảnh theo kích thước widget và DPR | Entries/geometry/style/DPR thay đổi |
| BarChart._last_data | Bộ dữ liệu cột gần nhất | Dữ liệu đầu vào mới |
| Text item cache của Qt | Các nhãn biểu đồ | Qt quản lý khi item đổi |

Cache không miễn phí và không thay thế giới hạn dữ liệu. Trường hợp số thư mục rất lớn vẫn tốn RAM theo cây thư mục; hiện không có phân trang/lazy load toàn bộ cây quét từ đĩa.

### 29.7. Những giới hạn vẫn phải giải thích đúng

Không có cam kết luôn 60/120 FPS. Kích thước kết quả, số màn hình, DPI, bộ máy vẽ, tải CPU/đĩa và các tác vụ khác đều ảnh hưởng. Một lần nhận cây rất lớn, sort một bảng lớn, giải phóng kết quả cũ hoặc chờ kết thúc tiến trình vẫn có thể gây khựng.

Process riêng giảm tranh thời gian Python với GUI nhưng vẫn dùng cùng CPU/RAM/hệ điều hành. Nó không làm API Windows tự nhiên trở thành tức thì. Lần tải danh sách tiến trình đầu tiên có thể chậm hơn phần CPU/RAM; hiện chưa có nhãn stale riêng cho dữ liệu process.

LineChart bỏ dựng tooltip khi chỉ số hover không đổi. Nếu dữ liệu đang chạy mà con trỏ vẫn ở cùng chỉ số, tooltip có thể giữ nội dung của lần dựng trước cho tới khi sang chỉ số khác; đường dữ liệu vẫn được vẽ từ bộ mới. Đó là một đánh đổi/giới hạn của cách bỏ qua cập nhật hover hiện tại.

<a id="phan-30"></a>
## 30. Kiểm thử, cách kiểm chứng và giới hạn kết quả đo

### 30.1. Chạy các bài test trong repository

Từ thư mục gốc, dùng Python của môi trường đã cài requirements:

```powershell
.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Hoặc `python -m unittest discover -s tests -v` nếu đã kích hoạt đúng môi trường. Bộ hiện tại có **17 phương thức kiểm thử**, dùng unittest, mock và QtTest; không cần pytest. File kiểm thử UI đặt Qt ở chế độ offscreen khi chưa có cấu hình platform khác.

### 30.2. Sáu test của test_disk_scan.py

| Test | Điều được kiểm tra |
| --- | --- |
| `test_nested_totals_and_empty_folder` | Tổng byte/tệp qua nhiều cấp, thư mục rỗng và chỉ mục path trỏ đúng Folder |
| `test_top_files_are_bounded_and_sorted_numerically` | Tạo 65 tệp, tổng vẫn tính đủ nhưng top chỉ giữ 50 mục đúng thứ tự số |
| `test_cancel_does_not_return_partial_result` | Cờ hủy đã bật gây ScanCancelled, không trả kết quả dở dang |
| `test_missing_root_raises` | Gốc không tồn tại gây lỗi |
| `test_unreadable_subfolder_is_reported` | Giả lập PermissionError ở thư mục con; đếm lỗi và vẫn tính phần đọc được |
| `test_windows_junction_is_skipped` | Giả lập entry mang reparse attribute; không đi vào cây bên dưới |

Hai test lỗi/quyền và reparse dùng mock để có kết quả xác định, không tự thay quyền Windows hay tạo junction thật. Test hủy này kiểm tra cờ đã đặt từ trước, không chứng minh hủy được mọi I/O đang chờ.

### 30.3. Bốn test của test_process_sampler.py

| Test | Điều được kiểm tra |
| --- | --- |
| `test_sample_retains_process_metrics` | Mapping trường và chuẩn hóa CPU với process giả lập |
| `test_disappearing_process_is_skipped` | NoSuchProcess trong đọc CPU khiến bỏ mục đó |
| `test_poll_returns_latest_without_blocking` | Rút các kết quả sẵn có và trả None khi hết dữ liệu |
| `test_stop_cleans_up_owned_worker` | Start không tạo lặp; stop đặt cờ, terminate khi cần, đóng tài nguyên và có thể gọi lại an toàn |

Các test vòng đời dùng đối tượng process/context giả lập; test poll dùng queue trong bộ nhớ để kiểm tra logic. Chúng không thay thế kiểm tra spawn thật trên Windows.

### 30.4. Bảy test của test_ui_updates.py

| Test | Điều được kiểm tra |
| --- | --- |
| `test_hidden_chart_keeps_history_without_rendering` | Buffer ẩn vẫn giữ lịch sử; hiện lại có dữ liệu, cùng timestamp không nhân bản mẫu |
| `test_hidden_process_table_refreshes_on_show` | Bảng ẩn không reset rows; hiện lại áp dụng mẫu đã lưu |
| `test_network_peak_is_retained_while_hidden` | Đỉnh mạng không mất khi tab bị ẩn |
| `test_reopening_chart_does_not_rebuild_unchanged_series` | Ẩn/hiện và lặp mẫu cũ không gọi lại set_data thừa |
| `test_size_model_cache_preserves_numeric_sort_and_refresh` | Sort số đúng và không dùng nhầm cache sau reset |
| `test_treemap_reuses_image_until_contents_change` | Paint lặp dùng ảnh cũ; đổi entries mới dựng hình lại |
| `test_wheel_animation_accumulates_and_stops_at_edge` | Hai nấc tích thành target 192 pixel; animation tới đích, pixel input và mép được nhường xử lý |

### 30.5. Kết quả chạy và đo trong phiên cập nhật

Bộ 17 test đã chạy đạt trong phiên tối ưu trước lần cập nhật tài liệu này. Kiểm tra tích hợp chạy thêm ngoài bộ unit test đã thực hiện **107 lần chuyển tab**, nhận **11 snapshot** với danh sách khoảng **461 tiến trình**, quét một thư mục thật nhỏ và đóng worker sạch. Đây là kết quả một lượt chạy trên máy làm việc, không phải ngưỡng bắt buộc trong CI hay bằng chứng cho mọi cấu hình MySQL.

Một benchmark GUI offscreen với **10.000 thư mục giả lập** cho thấy ở các lượt đối chiếu: thời gian cuộn bảng từ khoảng 3,9 ms về khoảng 1,8–2,0 ms; cuộn trang từ khoảng 10 ms về khoảng 4,6–5,3 ms. Thời gian chuyển tab dao động giữa các lượt, có lượt tốt hơn và có lượt bị ảnh hưởng tải máy. Không quy các số này thành FPS thực tế hoặc thành tốc độ quét 10.000 thư mục trên đĩa.

Truy vấn danh sách tiến trình trực tiếp từng được đo khoảng 7,4 giây trên máy này. Tối ưu không tuyên bố đã biến truy vấn đó thành vài mili giây; nó tách truy vấn sang process riêng để nhịp mẫu chính không phải đợi toàn bộ lần quét.

### 30.6. Tự kiểm tra bằng giao diện

1. Mở ứng dụng, chuyển qua lại Tổng quan/CPU/Phân tích dung lượng trước khi quét; theo dõi CPU/RAM vẫn cập nhật trong lúc danh sách process đầu đang tải.
2. Quét thư mục nhỏ có kích thước biết trước, đối chiếu tổng và top tệp.
3. Nhấp đúp thư mục con, Lên một cấp và sort bảng theo byte; kiểm tra tỷ lệ đang tính trên thư mục nào.
4. Cuộn chậm, cuộn nhanh nhiều nấc và đổi hướng. Thử touchpad nếu có; kiểm tra thanh kéo vẫn hoạt động bình thường.
5. Quét một thư mục lớn hơn, bấm Dừng; xem bộ cũ vẫn được giữ và nút Quét được bật lại khi worker kết thúc.
6. Chuyển tab trong khi quét, quay lại xem tiến độ. Kiểm tra top 50 vẫn theo toàn bộ gốc, không đổi theo thư mục đang xem.
7. Đóng ứng dụng lúc đang quét; xác nhận cửa sổ và worker do ứng dụng tạo đã kết thúc. Với ổ mạng/I/O chậm, ghi nhận thời gian thực tế thay vì giả định sẽ dừng ngay.

Không cần dùng thao tác xóa tệp để kiểm chứng tab dung lượng vì source không triển khai thao tác đó. Việc kiểm tra có thể thực hiện bằng thư mục thử nghiệm riêng, không cần sửa tệp cá nhân.

<a id="phan-31"></a>
## 31. Chỉ mục hàm và bản mã nguồn Python đầy đủ, đã cập nhật

Phụ lục dưới đây được tạo trực tiếp từ các file Python hiện có ngày 23/12/2026, gồm mã ứng dụng và ba file kiểm thử. Chỉ mục phân tích bằng AST, ghi tên đầy đủ của lớp/phương thức/hàm lồng cùng dòng bắt đầu–kết thúc trong file gốc. Khi có decorator, dòng bắt đầu tính cả decorator. Lambda không được đếm thành định nghĩa hàm riêng.

Hai file `__init__.py` rỗng được ghi nhận riêng. Không chép config.json đang sử dụng, log tạm hay dữ liệu cá nhân. Chương giải thích dùng đoạn rút gọn khi cần; phần “Mã nguồn nguyên bản” dưới đây giữ nội dung file đầy đủ. Các anchor source-01 đến source-16 được giữ để thuận tiện đối chiếu, các file mới nằm từ source-17 trở đi.

<!-- AUTO_SOURCE_APPENDIX -->

### 31.1. Điều hướng mã nguồn

| File | Bản nguồn trong tài liệu |
| --- | --- |
| [main.py](main.py) | [Mở phần 1](#source-01) |
| [app/__init__.py](app/__init__.py) | [Mở phần 2](#source-02) |
| [app/config.py](app/config.py) | [Mở phần 3](#source-03) |
| [app/collector.py](app/collector.py) | [Mở phần 4](#source-04) |
| [app/alerts.py](app/alerts.py) | [Mở phần 5](#source-05) |
| [app/database.py](app/database.py) | [Mở phần 6](#source-06) |
| [app/widgets.py](app/widgets.py) | [Mở phần 7](#source-07) |
| [app/theme.py](app/theme.py) | [Mở phần 8](#source-08) |
| [app/charts.py](app/charts.py) | [Mở phần 9](#source-09) |
| [app/main_window.py](app/main_window.py) | [Mở phần 10](#source-10) |
| [app/pages/__init__.py](app/pages/__init__.py) | [Mở phần 11](#source-11) |
| [app/pages/live.py](app/pages/live.py) | [Mở phần 12](#source-12) |
| [app/pages/processes.py](app/pages/processes.py) | [Mở phần 13](#source-13) |
| [app/pages/history.py](app/pages/history.py) | [Mở phần 14](#source-14) |
| [app/pages/alerts.py](app/pages/alerts.py) | [Mở phần 15](#source-15) |
| [app/pages/settings.py](app/pages/settings.py) | [Mở phần 16](#source-16) |
| [app/process_sampler.py](app/process_sampler.py) | [Mở phần 17](#source-17) |
| [app/disk_scan.py](app/disk_scan.py) | [Mở phần 18](#source-18) |
| [app/pages/storage.py](app/pages/storage.py) | [Mở phần 19](#source-19) |
| [tests/test_disk_scan.py](tests/test_disk_scan.py) | [Mở phần 20](#source-20) |
| [tests/test_process_sampler.py](tests/test_process_sampler.py) | [Mở phần 21](#source-21) |
| [tests/test_ui_updates.py](tests/test_ui_updates.py) | [Mở phần 22](#source-22) |

Tổng cộng **22 file Python**, **42 lớp**, **216 định nghĩa hàm/phương thức** và **3345 dòng nguồn** theo bản trích này. Số hàm bao gồm callback/hàm lồng và các phương thức kiểm thử; hai file rỗng vẫn được tính vào số file.

### 31.2. Cách đối chiếu chỉ mục

Ví dụ `StoragePage.show_folder` là phương thức trong lớp StoragePage; `SettingsPage.test.done` là callback lồng. Các khoảng dòng tính từ 1 trong chính file được liên kết, không phải số dòng Markdown. Chỉ mục là ảnh chụp của phiên bản hiện tại, sẽ cần tái tạo nếu source được sửa sau này.

<a id="source-01"></a>
### 31.3. main.py

| Lớp / hàm / phương thức | Loại | Dòng bắt đầu–kết thúc |
| --- | --- | --- |
| `main` | Hàm/phương thức | 4–32 |

**Mã nguồn nguyên bản (39 dòng):**

```python
import sys


def main():
    # Spawned process samplers do not need to import or initialize Qt widgets.
    from PySide6.QtGui import QColor, QPalette
    from PySide6.QtWidgets import QApplication

    from app.config import CONFIG_PATH, load_config, save_config
    from app.main_window import MainWindow, app_icon
    from app.theme import QSS

    app = QApplication(sys.argv)
    app.setApplicationName("System Monitor")
    app.setStyle("Fusion")
    pal = app.palette()
    pal.setColor(QPalette.Highlight, QColor("#2370cd"))
    pal.setColor(QPalette.Window, QColor("#0b0b0b"))
    pal.setColor(QPalette.Base, QColor("#1f1f1f"))
    pal.setColor(QPalette.Button, QColor("#232323"))
    pal.setColor(QPalette.WindowText, QColor("#efefef"))
    pal.setColor(QPalette.Text, QColor("#efefef"))
    pal.setColor(QPalette.ButtonText, QColor("#efefef"))
    app.setPalette(pal)
    app.setStyleSheet(QSS)
    app.setWindowIcon(app_icon())
    cfg = load_config()
    if not CONFIG_PATH.exists():
        save_config(cfg)
    window = MainWindow(cfg)
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    from multiprocessing import freeze_support

    freeze_support()
    main()
```

<a id="source-02"></a>
### 31.4. app/__init__.py

File hiện rỗng, dùng trong cấu trúc package; không có lớp/hàm cần lập chỉ mục.

<a id="source-03"></a>
### 31.5. app/config.py

| Lớp / hàm / phương thức | Loại | Dòng bắt đầu–kết thúc |
| --- | --- | --- |
| `_merge` | Hàm/phương thức | 30–36 |
| `load_config` | Hàm/phương thức | 39–46 |
| `save_config` | Hàm/phương thức | 49–50 |

**Mã nguồn nguyên bản (50 dòng):**

```python
import json
import copy
from pathlib import Path

CONFIG_PATH = Path(__file__).resolve().parent.parent / "config.json"

DEFAULTS = {
    "database": {
        "enabled": True,
        "host": "127.0.0.1",
        "port": 3306,
        "user": "root",
        "password": "",
        "database": "system_monitor",
    },
    "sample_interval_ms": 1000,
    "log_interval_s": 5,
    "retention_days": 30,
    "alert_sustain": 3,
    "alert_cooldown_s": 120,
    "thresholds": {
        "cpu": [70, 90],
        "ram": [75, 90],
        "disk": [85, 95],
        "swap": [60, 85],
    },
}


def _merge(base, extra):
    for key, value in extra.items():
        if isinstance(value, dict) and isinstance(base.get(key), dict):
            _merge(base[key], value)
        else:
            base[key] = value
    return base


def load_config():
    cfg = copy.deepcopy(DEFAULTS)
    if CONFIG_PATH.exists():
        try:
            _merge(cfg, json.loads(CONFIG_PATH.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            pass
    return cfg


def save_config(cfg):
    CONFIG_PATH.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")
```

<a id="source-04"></a>
### 31.6. app/collector.py

| Lớp / hàm / phương thức | Loại | Dòng bắt đầu–kết thúc |
| --- | --- | --- |
| `cpu_model` | Hàm/phương thức | 12–25 |
| `host_info` | Hàm/phương thức | 28–38 |
| `main_mount` | Hàm/phương thức | 41–44 |
| `Collector` | Lớp | 47–176 |
| `Collector.__init__` | Hàm/phương thức | 50–61 |
| `Collector.start` | Hàm/phương thức | 63–70 |
| `Collector.set_interval` | Hàm/phương thức | 72–76 |
| `Collector.stop` | Hàm/phương thức | 78–82 |
| `Collector._counters` | Hàm/phương thức | 84–93 |
| `Collector._scan_partitions` | Hàm/phương thức | 95–108 |
| `Collector._scan_interfaces` | Hàm/phương thức | 110–117 |
| `Collector.sample` | Hàm/phương thức | 119–176 |

**Mã nguồn nguyên bản (176 dòng):**

```python
import os
import platform
import socket
import time

import psutil
from PySide6.QtCore import QObject, QTimer, Signal, Slot

from .process_sampler import ProcessSampler


def cpu_model():
    if platform.system() == "Windows":
        try:
            import winreg
            key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0")
            return winreg.QueryValueEx(key, "ProcessorNameString")[0].strip()
        except OSError:
            pass
    if os.path.exists("/proc/cpuinfo"):
        with open("/proc/cpuinfo", encoding="utf-8") as f:
            for line in f:
                if line.startswith("model name"):
                    return line.split(":", 1)[1].strip()
    return platform.processor() or "Unknown CPU"


def host_info():
    return {
        "hostname": socket.gethostname(),
        "os": f"{platform.system()} {platform.release()} ({platform.version()})",
        "cpu_model": cpu_model(),
        "cores": psutil.cpu_count(logical=True) or 1,
        "physical_cores": psutil.cpu_count(logical=False) or 1,
        "ram_total": psutil.virtual_memory().total,
        "boot_time": psutil.boot_time(),
        "python": platform.python_version(),
    }


def main_mount():
    if platform.system() == "Windows":
        return os.environ.get("SystemDrive", "C:") + "\\"
    return "/"


class Collector(QObject):
    sampled = Signal(dict)

    def __init__(self, interval_ms=1000):
        super().__init__()
        self.interval_ms = interval_ms
        self.timer = None
        self.cores = psutil.cpu_count(logical=True) or 1
        self.mount = main_mount()
        self._prev = None
        self._tick = 0
        self._processes = []
        self._partitions = []
        self._net_if = {}
        self.process_sampler = ProcessSampler(self.cores)

    @Slot()
    def start(self):
        self.process_sampler.start()
        psutil.cpu_percent(percpu=True)
        self._prev = self._counters()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.sample)
        self.timer.start(self.interval_ms)

    @Slot(int)
    def set_interval(self, ms):
        self.interval_ms = ms
        if self.timer:
            self.timer.setInterval(ms)

    @Slot()
    def stop(self):
        if self.timer:
            self.timer.stop()
        self.process_sampler.stop()

    def _counters(self):
        net = psutil.net_io_counters()
        disk = psutil.disk_io_counters()
        cpu = psutil.cpu_stats()
        return {
            "t": time.monotonic(),
            "sent": net.bytes_sent, "recv": net.bytes_recv,
            "read": disk.read_bytes if disk else 0, "write": disk.write_bytes if disk else 0,
            "ctx": cpu.ctx_switches, "irq": cpu.interrupts,
        }

    def _scan_partitions(self):
        parts = []
        for p in psutil.disk_partitions(all=False):
            if "cdrom" in p.opts or not p.fstype:
                continue
            try:
                u = psutil.disk_usage(p.mountpoint)
            except (PermissionError, OSError):
                continue
            parts.append({
                "device": p.device, "mount": p.mountpoint, "fstype": p.fstype,
                "total": u.total, "used": u.used, "free": u.free, "percent": u.percent,
            })
        return parts

    def _scan_interfaces(self):
        stats = psutil.net_if_stats()
        out = {}
        for name, c in psutil.net_io_counters(pernic=True).items():
            st = stats.get(name)
            if st and st.isup and (c.bytes_sent or c.bytes_recv):
                out[name] = {"sent": c.bytes_sent, "recv": c.bytes_recv, "speed": st.speed}
        return out

    @Slot()
    def sample(self):
        now, prev = self._counters(), self._prev
        dt = max(now["t"] - prev["t"], 1e-3)
        rate = lambda k: max(now[k] - prev[k], 0) / dt
        self._prev = now

        processes = self.process_sampler.poll()
        if processes is not None:
            self._processes = processes
        if self._tick % 10 == 0:
            self._partitions = self._scan_partitions()
            self._net_if = self._scan_interfaces()
        self._tick += 1

        per_cpu = psutil.cpu_percent(percpu=True)
        vm = psutil.virtual_memory()
        sw = psutil.swap_memory()
        freq = psutil.cpu_freq()
        main = next((p for p in self._partitions if p["mount"].lower() == self.mount.lower()), None)
        if main is None and self._partitions:
            main = self._partitions[0]
        battery = None
        try:
            b = psutil.sensors_battery()
            if b:
                battery = {"percent": b.percent, "plugged": b.power_plugged}
        except (AttributeError, NotImplementedError):
            pass

        self.sampled.emit({
            "ts": time.time(),
            "cpu": round(sum(per_cpu) / len(per_cpu), 1) if per_cpu else 0.0,
            "per_cpu": per_cpu,
            "freq": freq.current if freq else 0,
            "freq_max": freq.max if freq else 0,
            "ctx_rate": rate("ctx"),
            "irq_rate": rate("irq"),
            "ram": {"total": vm.total, "used": vm.total - vm.available, "available": vm.available, "percent": vm.percent},
            "swap": {"total": sw.total, "used": sw.used, "percent": sw.percent},
            "partitions": self._partitions,
            "disk_main": main["percent"] if main else 0.0,
            "disk_main_mount": main["mount"] if main else self.mount,
            "disk_read": rate("read"),
            "disk_write": rate("write"),
            "disk_read_total": now["read"],
            "disk_write_total": now["write"],
            "net_up": rate("sent"),
            "net_down": rate("recv"),
            "net_sent_total": now["sent"],
            "net_recv_total": now["recv"],
            "interfaces": self._net_if,
            "processes": self._processes,
            "proc_count": len(self._processes),
            "threads": sum(p["threads"] for p in self._processes),
            "uptime": time.time() - psutil.boot_time(),
            "battery": battery,
        })
```

<a id="source-05"></a>
### 31.7. app/alerts.py

| Lớp / hàm / phương thức | Loại | Dòng bắt đầu–kết thúc |
| --- | --- | --- |
| `AlertEngine` | Lớp | 10–47 |
| `AlertEngine.__init__` | Hàm/phương thức | 11–14 |
| `AlertEngine.configure` | Hàm/phương thức | 16–19 |
| `AlertEngine.values` | Hàm/phương thức | 21–23 |
| `AlertEngine.check` | Hàm/phương thức | 25–47 |

**Mã nguồn nguyên bản (47 dòng):**

```python
import time

from .theme import level_for

METRIC_NAMES = {"cpu": "CPU", "ram": "RAM", "disk": "Ổ đĩa", "swap": "Swap"}
LEVEL_NAMES = {"warning": "Cảnh báo", "critical": "Nguy hiểm"}
RANK = {"ok": 0, "warning": 1, "critical": 2}


class AlertEngine:
    def __init__(self, cfg):
        self.configure(cfg)
        self.streak = {k: 0 for k in METRIC_NAMES}
        self.last = {k: (0.0, "ok") for k in METRIC_NAMES}

    def configure(self, cfg):
        self.thresholds = cfg["thresholds"]
        self.sustain = max(int(cfg["alert_sustain"]), 1)
        self.cooldown = int(cfg["alert_cooldown_s"])

    @staticmethod
    def values(snap):
        return {"cpu": snap["cpu"], "ram": snap["ram"]["percent"], "disk": snap["disk_main"], "swap": snap["swap"]["percent"]}

    def check(self, snap):
        out = []
        now = time.time()
        for metric, value in self.values(snap).items():
            level = level_for(value, self.thresholds[metric])
            if level == "ok":
                self.streak[metric] = 0
                if now - self.last[metric][0] > self.cooldown:
                    self.last[metric] = (self.last[metric][0], "ok")
                continue
            self.streak[metric] += 1
            if self.streak[metric] < self.sustain:
                continue
            last_ts, last_level = self.last[metric]
            if RANK[level] > RANK[last_level] or now - last_ts >= self.cooldown:
                threshold = self.thresholds[metric][1 if level == "critical" else 0]
                self.last[metric] = (now, level)
                out.append({
                    "ts": snap["ts"], "metric": metric, "level": level, "value": round(value, 1),
                    "threshold": threshold,
                    "message": f"{METRIC_NAMES[metric]} đạt {value:.1f}% (ngưỡng {LEVEL_NAMES[level].lower()} {threshold}%)",
                })
        return out
```

<a id="source-06"></a>
### 31.8. app/database.py

| Lớp / hàm / phương thức | Loại | Dòng bắt đầu–kết thúc |
| --- | --- | --- |
| `Database` | Lớp | 50–150 |
| `Database.__init__` | Hàm/phương thức | 51–52 |
| `Database.connect` | Hàm/phương thức | 54–69 |
| `Database.ensure_schema` | Hàm/phương thức | 71–77 |
| `Database.test` | Hàm/phương thức | 79–83 |
| `Database._rows` | Hàm/phương thức | 85–88 |
| `Database.hosts` | Hàm/phương thức | 90–91 |
| `Database.metric_series` | Hàm/phương thức | 93–102 |
| `Database.metric_summary` | Hàm/phương thức | 104–111 |
| `Database.hourly_profile` | Hàm/phương thức | 113–118 |
| `Database.top_processes` | Hàm/phương thức | 120–126 |
| `Database.alerts` | Hàm/phương thức | 128–133 |
| `Database.alert_counts` | Hàm/phương thức | 135–140 |
| `Database.alert_times` | Hàm/phương thức | 142–146 |
| `Database.clear_alerts` | Hàm/phương thức | 148–150 |
| `DbWriter` | Lớp | 153–280 |
| `DbWriter.__init__` | Hàm/phương thức | 157–167 |
| `DbWriter.stop` | Hàm/phương thức | 169–171 |
| `DbWriter.push_metric` | Hàm/phương thức | 173–174 |
| `DbWriter.push_alert` | Hàm/phương thức | 176–177 |
| `DbWriter._put` | Hàm/phương thức | 179–187 |
| `DbWriter._ensure` | Hàm/phương thức | 189–209 |
| `DbWriter._register_host` | Hàm/phương thức | 211–224 |
| `DbWriter._write` | Hàm/phương thức | 226–250 |
| `DbWriter._cleanup` | Hàm/phương thức | 252–259 |
| `DbWriter.run` | Hàm/phương thức | 261–280 |

**Mã nguồn nguyên bản (280 dòng):**

```python
import queue
import time
from datetime import datetime, timedelta

import pymysql
from PySide6.QtCore import QThread, Signal

SCHEMA = [
    """CREATE TABLE IF NOT EXISTS hosts (
        id INT AUTO_INCREMENT PRIMARY KEY,
        hostname VARCHAR(255) NOT NULL UNIQUE,
        os VARCHAR(255),
        cpu_model VARCHAR(255),
        cpu_cores INT,
        ram_total BIGINT,
        first_seen DATETIME NOT NULL,
        last_seen DATETIME NOT NULL
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",
    """CREATE TABLE IF NOT EXISTS metrics (
        id BIGINT AUTO_INCREMENT PRIMARY KEY,
        host_id INT NOT NULL,
        ts DATETIME NOT NULL,
        cpu FLOAT, ram FLOAT, swap FLOAT, disk FLOAT,
        net_up DOUBLE, net_down DOUBLE,
        disk_read DOUBLE, disk_write DOUBLE,
        processes INT,
        INDEX idx_metrics_host_ts (host_id, ts),
        FOREIGN KEY (host_id) REFERENCES hosts(id) ON DELETE CASCADE
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",
    """CREATE TABLE IF NOT EXISTS process_samples (
        id BIGINT AUTO_INCREMENT PRIMARY KEY,
        host_id INT NOT NULL,
        ts DATETIME NOT NULL,
        pid INT, name VARCHAR(255), cpu FLOAT, mem FLOAT,
        INDEX idx_proc_host_ts (host_id, ts),
        FOREIGN KEY (host_id) REFERENCES hosts(id) ON DELETE CASCADE
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",
    """CREATE TABLE IF NOT EXISTS alerts (
        id BIGINT AUTO_INCREMENT PRIMARY KEY,
        host_id INT NOT NULL,
        ts DATETIME NOT NULL,
        metric VARCHAR(32), level VARCHAR(16),
        value FLOAT, threshold FLOAT, message VARCHAR(255),
        INDEX idx_alert_host_ts (host_id, ts),
        FOREIGN KEY (host_id) REFERENCES hosts(id) ON DELETE CASCADE
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",
]


class Database:
    def __init__(self, cfg):
        self.cfg = dict(cfg)

    def connect(self, with_db=True):
        params = dict(
            host=self.cfg["host"],
            port=int(self.cfg["port"]),
            user=self.cfg["user"],
            password=self.cfg["password"],
            charset="utf8mb4",
            autocommit=True,
            connect_timeout=4,
            read_timeout=15,
            write_timeout=15,
            cursorclass=pymysql.cursors.DictCursor,
        )
        if with_db:
            params["database"] = self.cfg["database"]
        return pymysql.connect(**params)

    def ensure_schema(self):
        name = self.cfg["database"].replace("`", "")
        with self.connect(with_db=False) as conn, conn.cursor() as cur:
            cur.execute(f"CREATE DATABASE IF NOT EXISTS `{name}` CHARACTER SET utf8mb4")
        with self.connect() as conn, conn.cursor() as cur:
            for stmt in SCHEMA:
                cur.execute(stmt)

    def test(self):
        self.ensure_schema()
        with self.connect() as conn, conn.cursor() as cur:
            cur.execute("SELECT VERSION() AS v")
            return cur.fetchone()["v"]

    def _rows(self, sql, args=()):
        with self.connect() as conn, conn.cursor() as cur:
            cur.execute(sql, args)
            return cur.fetchall()

    def hosts(self):
        return self._rows("SELECT id, hostname, os, last_seen FROM hosts ORDER BY last_seen DESC")

    def metric_series(self, host_id, since, bucket):
        return self._rows(
            """SELECT FROM_UNIXTIME(FLOOR(UNIX_TIMESTAMP(ts) / %s) * %s) AS t,
                      AVG(cpu) cpu, MAX(cpu) cpu_max, AVG(ram) ram, AVG(swap) swap, AVG(disk) disk,
                      AVG(net_up) net_up, AVG(net_down) net_down,
                      AVG(disk_read) disk_read, AVG(disk_write) disk_write, COUNT(*) n
               FROM metrics WHERE host_id = %s AND ts >= %s
               GROUP BY t ORDER BY t""",
            (bucket, bucket, host_id, since),
        )

    def metric_summary(self, host_id, since):
        rows = self._rows(
            """SELECT COUNT(*) n, AVG(cpu) cpu_avg, MAX(cpu) cpu_max, AVG(ram) ram_avg, MAX(ram) ram_max,
                      MAX(disk) disk_max, SUM(net_down) down_sum, SUM(net_up) up_sum
               FROM metrics WHERE host_id = %s AND ts >= %s""",
            (host_id, since),
        )
        return rows[0] if rows else {}

    def hourly_profile(self, host_id, since):
        return self._rows(
            """SELECT HOUR(ts) h, AVG(cpu) cpu, AVG(ram) ram
               FROM metrics WHERE host_id = %s AND ts >= %s GROUP BY h ORDER BY h""",
            (host_id, since),
        )

    def top_processes(self, host_id, since, limit=10):
        return self._rows(
            """SELECT name, AVG(cpu) cpu, AVG(mem) mem, COUNT(*) n
               FROM process_samples WHERE host_id = %s AND ts >= %s
               GROUP BY name ORDER BY cpu DESC LIMIT %s""",
            (host_id, since, limit),
        )

    def alerts(self, host_id, since, limit=500):
        return self._rows(
            """SELECT ts, metric, level, value, threshold, message FROM alerts
               WHERE host_id = %s AND ts >= %s ORDER BY ts DESC LIMIT %s""",
            (host_id, since, limit),
        )

    def alert_counts(self, host_id, since):
        return self._rows(
            """SELECT metric, level, COUNT(*) n FROM alerts
               WHERE host_id = %s AND ts >= %s GROUP BY metric, level""",
            (host_id, since),
        )

    def alert_times(self, host_id, since):
        return self._rows(
            "SELECT ts, level FROM alerts WHERE host_id = %s AND ts >= %s ORDER BY ts LIMIT 50000",
            (host_id, since),
        )

    def clear_alerts(self, host_id):
        with self.connect() as conn, conn.cursor() as cur:
            cur.execute("DELETE FROM alerts WHERE host_id = %s", (host_id,))


class DbWriter(QThread):
    status_changed = Signal(bool, str)
    host_ready = Signal(int)

    def __init__(self, cfg, host_info, retention_days):
        super().__init__()
        self.cfg = dict(cfg)
        self.host_info = host_info
        self.retention_days = retention_days
        self.queue = queue.Queue(maxsize=5000)
        self.host_id = None
        self._running = True
        self._conn = None
        self._last_cleanup = 0
        self._last_try = 0

    def stop(self):
        self._running = False
        self.wait(3000)

    def push_metric(self, snap):
        self._put(("metric", snap))

    def push_alert(self, alert):
        self._put(("alert", alert))

    def _put(self, item):
        try:
            self.queue.put_nowait(item)
        except queue.Full:
            try:
                self.queue.get_nowait()
                self.queue.put_nowait(item)
            except queue.Empty:
                pass

    def _ensure(self):
        if self._conn is not None:
            try:
                self._conn.ping(reconnect=True)
                return True
            except pymysql.MySQLError:
                self._conn = None
        if time.time() - self._last_try < 5:
            return False
        self._last_try = time.time()
        try:
            db = Database(self.cfg)
            db.ensure_schema()
            self._conn = db.connect()
            self._register_host()
            self.status_changed.emit(True, f"MySQL {self.cfg['host']}:{self.cfg['port']}/{self.cfg['database']}")
            return True
        except Exception as exc:
            self._conn = None
            self.status_changed.emit(False, str(exc))
            return False

    def _register_host(self):
        info = self.host_info
        now = datetime.now()
        with self._conn.cursor() as cur:
            cur.execute(
                """INSERT INTO hosts (hostname, os, cpu_model, cpu_cores, ram_total, first_seen, last_seen)
                   VALUES (%s, %s, %s, %s, %s, %s, %s)
                   ON DUPLICATE KEY UPDATE os = VALUES(os), cpu_model = VALUES(cpu_model),
                   cpu_cores = VALUES(cpu_cores), ram_total = VALUES(ram_total), last_seen = VALUES(last_seen)""",
                (info["hostname"], info["os"], info["cpu_model"][:255], info["cores"], info["ram_total"], now, now),
            )
            cur.execute("SELECT id FROM hosts WHERE hostname = %s", (info["hostname"],))
            self.host_id = cur.fetchone()["id"]
        self.host_ready.emit(self.host_id)

    def _write(self, kind, data):
        with self._conn.cursor() as cur:
            if kind == "metric":
                ts = datetime.fromtimestamp(data["ts"])
                cur.execute(
                    """INSERT INTO metrics (host_id, ts, cpu, ram, swap, disk, net_up, net_down,
                       disk_read, disk_write, processes) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                    (self.host_id, ts, data["cpu"], data["ram"]["percent"], data["swap"]["percent"],
                     data["disk_main"], data["net_up"], data["net_down"],
                     data["disk_read"], data["disk_write"], data["proc_count"]),
                )
                procs = sorted(data.get("processes") or [], key=lambda p: p["cpu"], reverse=True)[:5]
                if procs:
                    cur.executemany(
                        "INSERT INTO process_samples (host_id, ts, pid, name, cpu, mem) VALUES (%s,%s,%s,%s,%s,%s)",
                        [(self.host_id, ts, p["pid"], p["name"][:255], p["cpu"], p["mem"]) for p in procs],
                    )
                cur.execute("UPDATE hosts SET last_seen = %s WHERE id = %s", (ts, self.host_id))
            else:
                cur.execute(
                    """INSERT INTO alerts (host_id, ts, metric, level, value, threshold, message)
                       VALUES (%s,%s,%s,%s,%s,%s,%s)""",
                    (self.host_id, datetime.fromtimestamp(data["ts"]), data["metric"], data["level"],
                     data["value"], data["threshold"], data["message"][:255]),
                )

    def _cleanup(self):
        if time.time() - self._last_cleanup < 3600:
            return
        self._last_cleanup = time.time()
        cutoff = datetime.now() - timedelta(days=self.retention_days)
        with self._conn.cursor() as cur:
            for table in ("metrics", "process_samples", "alerts"):
                cur.execute(f"DELETE FROM {table} WHERE ts < %s LIMIT 50000", (cutoff,))

    def run(self):
        pending = None
        while self._running:
            if pending is None:
                try:
                    pending = self.queue.get(timeout=0.5)
                except queue.Empty:
                    continue
            if not self._ensure():
                time.sleep(0.5)
                continue
            try:
                self._write(*pending)
                pending = None
                self._cleanup()
            except pymysql.MySQLError as exc:
                self._conn = None
                self.status_changed.emit(False, str(exc))
        if self._conn is not None:
            self._conn.close()
```

<a id="source-07"></a>
### 31.9. app/widgets.py

| Lớp / hàm / phương thức | Loại | Dòng bắt đầu–kết thúc |
| --- | --- | --- |
| `SmoothWheelScroller` | Lớp | 10–49 |
| `SmoothWheelScroller.__init__` | Hàm/phương thức | 13–22 |
| `SmoothWheelScroller.eventFilter` | Hàm/phương thức | 24–49 |
| `configure_table_scrolling` | Hàm/phương thức | 52–60 |
| `Card` | Lớp | 63–89 |
| `Card.__init__` | Hàm/phương thức | 64–85 |
| `Card.set_subtitle` | Hàm/phương thức | 87–89 |
| `StatCard` | Lớp | 92–118 |
| `StatCard.__init__` | Hàm/phương thức | 93–113 |
| `StatCard.set` | Hàm/phương thức | 115–118 |
| `Page` | Lớp | 121–178 |
| `Page.__init__` | Hàm/phương thức | 122–146 |
| `Page.add` | Hàm/phương thức | 148–150 |
| `Page.row` | Hàm/phương thức | 152–158 |
| `Page.finish` | Hàm/phương thức | 160–161 |
| `Page.on_sample` | Hàm/phương thức | 163–164 |
| `Page.receive_sample` | Hàm/phương thức | 166–169 |
| `Page.showEvent` | Hàm/phương thức | 171–174 |
| `Page._refresh_visible` | Hàm/phương thức | 176–178 |
| `_Signals` | Lớp | 181–183 |
| `_Task` | Lớp | 186–198 |
| `_Task.__init__` | Hàm/phương thức | 187–190 |
| `_Task.run` | Hàm/phương thức | 192–198 |
| `run_async` | Hàm/phương thức | 204–212 |

**Mã nguồn nguyên bản (212 dòng):**

```python
from PySide6.QtCore import QEasingCurve, QEvent, QObject, QPropertyAnimation, QRunnable, QThreadPool, QTimer, Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView, QFrame, QHBoxLayout, QHeaderView, QLabel, QScrollArea, QSizePolicy,
    QToolTip, QVBoxLayout, QWidget,
)

from . import theme


class SmoothWheelScroller(QObject):
    """Animate mouse wheel steps; preserve native high resolution touchpad input."""

    def __init__(self, area):
        super().__init__(area)
        self.area = area
        self.animation = QPropertyAnimation(area.verticalScrollBar(), b"value", self)
        self.animation.setDuration(130)
        self.animation.setEasingCurve(QEasingCurve.OutCubic)
        self.target = 0
        self.direction = 0
        area.viewport().installEventFilter(self)
        area.verticalScrollBar().sliderPressed.connect(self.animation.stop)

    def eventFilter(self, watched, event):
        if event.type() == QEvent.Hide:
            self.animation.stop()
        if event.type() != QEvent.Wheel:
            return False
        # Leave touchpads, horizontal scrolling and modified wheel gestures native.
        if not event.pixelDelta().isNull() or event.modifiers() or not event.angleDelta().y():
            self.animation.stop()
            return False
        bar = self.area.verticalScrollBar()
        delta = -event.angleDelta().y() / 120 * 96
        direction = 1 if delta > 0 else -1
        running = self.animation.state() == QPropertyAnimation.Running
        base = self.target if running and direction == self.direction else bar.value()
        target = max(bar.minimum(), min(bar.maximum(), round(base + delta)))
        if target == bar.value():
            self.animation.stop()
            return False  # Allow a containing scroll area to handle the edge.
        self.animation.stop()
        self.target, self.direction = target, direction
        self.animation.setStartValue(bar.value())
        self.animation.setEndValue(target)
        self.animation.start()
        QToolTip.hideText()
        event.accept()
        return True


def configure_table_scrolling(table):
    """Fixed single-line rows avoid repeated text layout while scrolling."""
    table.setWordWrap(False)
    table.setTextElideMode(Qt.ElideMiddle)
    table.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
    table.setHorizontalScrollMode(QAbstractItemView.ScrollPerPixel)
    table.verticalHeader().setSectionResizeMode(QHeaderView.Fixed)
    table.verticalHeader().setDefaultSectionSize(30)
    table._wheel_scroller = SmoothWheelScroller(table)


class Card(QFrame):
    def __init__(self, title="", subtitle="", content=None, right=None):
        super().__init__()
        self.setObjectName("card")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 14, 16, 12)
        lay.setSpacing(6)
        if title or right:
            head = QHBoxLayout()
            col = QVBoxLayout()
            col.setSpacing(0)
            self.title = QLabel(title, objectName="chartTitle")
            col.addWidget(self.title)
            self.subtitle = QLabel(subtitle, objectName="chartSub")
            self.subtitle.setVisible(bool(subtitle))
            col.addWidget(self.subtitle)
            head.addLayout(col, 1)
            if right is not None:
                head.addWidget(right, 0, Qt.AlignRight | Qt.AlignVCenter)
            lay.addLayout(head)
        if content is not None:
            lay.addWidget(content, 1)
        self.body = lay

    def set_subtitle(self, text):
        self.subtitle.setText(text)
        self.subtitle.setVisible(bool(text))


class StatCard(QFrame):
    def __init__(self, title, value="—", hint="", accent=None):
        super().__init__()
        self.setObjectName("card")
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 14, 0)
        lay.setSpacing(12)
        bar = QFrame()
        bar.setFixedWidth(4)
        bar.setStyleSheet(f"background: {accent or theme.BORDER}; border-radius: 2px; margin: 12px 0 12px 0;")
        lay.addWidget(bar)
        col = QVBoxLayout()
        col.setContentsMargins(4, 12, 0, 12)
        col.setSpacing(2)
        self.title = QLabel(title, objectName="cardTitle")
        self.value = QLabel(value, objectName="cardValue")
        self.hint = QLabel(hint, objectName="cardHint")
        col.addWidget(self.title)
        col.addWidget(self.value)
        col.addWidget(self.hint)
        lay.addLayout(col, 1)

    def set(self, value, hint=None):
        self.value.setText(value)
        if hint is not None:
            self.hint.setText(hint)


class Page(QScrollArea):
    def __init__(self, title, subtitle=""):
        super().__init__()
        self._last_sample = None
        self._refresh_timer = QTimer(self)
        self._refresh_timer.setSingleShot(True)
        self._refresh_timer.timeout.connect(self._refresh_visible)
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.NoFrame)
        inner = QWidget(objectName="page")
        self.layout_ = QVBoxLayout(inner)
        self.layout_.setContentsMargins(26, 22, 26, 22)
        self.layout_.setSpacing(14)
        head = QHBoxLayout()
        col = QVBoxLayout()
        col.setSpacing(2)
        col.addWidget(QLabel(title, objectName="title"))
        self.subtitle = QLabel(subtitle, objectName="subtitle")
        col.addWidget(self.subtitle)
        head.addLayout(col, 1)
        self.toolbar = QHBoxLayout()
        self.toolbar.setSpacing(8)
        head.addLayout(self.toolbar)
        self.layout_.addLayout(head)
        self.setWidget(inner)
        self._wheel_scroller = SmoothWheelScroller(self)

    def add(self, widget, stretch=0):
        self.layout_.addWidget(widget, stretch)
        return widget

    def row(self, *widgets, stretches=None):
        box = QHBoxLayout()
        box.setSpacing(14)
        for i, w in enumerate(widgets):
            box.addWidget(w, stretches[i] if stretches else 1)
        self.layout_.addLayout(box)
        return box

    def finish(self):
        self.layout_.addStretch(1)

    def on_sample(self, snap):
        pass

    def receive_sample(self, snap):
        self._last_sample = snap
        self._refresh_timer.stop()
        self.on_sample(snap)

    def showEvent(self, event):
        super().showEvent(event)
        if self._last_sample is not None:
            self._refresh_timer.start(0)

    def _refresh_visible(self):
        if self.isVisible() and self._last_sample is not None:
            self.on_sample(self._last_sample)


class _Signals(QObject):
    done = Signal(object)
    failed = Signal(str)


class _Task(QRunnable):
    def __init__(self, fn):
        super().__init__()
        self.fn = fn
        self.signals = _Signals()

    def run(self):
        try:
            result = self.fn()
        except Exception as exc:
            self.signals.failed.emit(str(exc))
        else:
            self.signals.done.emit(result)


_alive = set()


def run_async(fn, on_done, on_error=None):
    task = _Task(fn)
    _alive.add(task.signals)
    task.signals.done.connect(on_done)
    if on_error:
        task.signals.failed.connect(on_error)
    task.signals.done.connect(lambda *_: _alive.discard(task.signals))
    task.signals.failed.connect(lambda *_: _alive.discard(task.signals))
    QThreadPool.globalInstance().start(task)
```

<a id="source-08"></a>
### 31.10. app/theme.py

| Lớp / hàm / phương thức | Loại | Dòng bắt đầu–kết thúc |
| --- | --- | --- |
| `fmt_bytes` | Hàm/phương thức | 92–97 |
| `fmt_rate` | Hàm/phương thức | 100–101 |
| `fmt_duration` | Hàm/phương thức | 104–109 |
| `level_for` | Hàm/phương thức | 112–118 |
| `rate_scale` | Hàm/phương thức | 121–124 |

**Mã nguồn nguyên bản (124 dòng):**

```python
SURFACE = "#191919"
PAGE = "#0b0b0b"
PANEL = "#141414"
BORDER = "#2a2a2a"
GRID = "#303030"
AXIS = "#474747"
TRACK = "#2b2b2b"
TEXT = "#efefef"
TEXT_2 = "#9c9c9c"

SERIES = ["#338ced", "#e76624", "#00a888", "#d28e05", "#e24d8b", "#0aac23", "#9887ef", "#eb6263"]
BLUE, ORANGE, AQUA, YELLOW, MAGENTA, GREEN, VIOLET, RED = SERIES

GOOD = "#0aac23"
WARNING = "#fbb315"
CRITICAL = "#dc3c3d"

STATUS = {
    "ok": (GOOD, "●", "Bình thường"),
    "warning": (WARNING, "▲", "Cảnh báo"),
    "critical": (CRITICAL, "■", "Nguy hiểm"),
}

FONT = "Segoe UI"

QSS = f"""
* {{ font-family: "{FONT}"; font-size: 10pt; color: {TEXT}; }}
QMainWindow, QWidget#root {{ background: {PAGE}; }}
QWidget#page {{ background: {PAGE}; }}
QScrollArea, QScrollArea > QWidget > QWidget {{ background: {PAGE}; border: none; }}
QListWidget#nav {{
    background: {PANEL}; border: none; border-right: 1px solid {BORDER};
    padding: 8px 6px; outline: 0;
}}
QListWidget#nav::item {{ padding: 10px 14px; border-radius: 8px; color: {TEXT_2}; margin: 2px 0; }}
QListWidget#nav::item:hover {{ background: #1f1f1f; color: {TEXT}; }}
QListWidget#nav::item:selected {{ background: #1d2a3a; color: {TEXT}; }}
QLabel#brand {{ font-size: 14pt; font-weight: 600; padding: 18px 18px 6px 18px; background: {PANEL}; }}
QLabel#brandSub {{ color: {TEXT_2}; padding: 0 18px 12px 18px; background: {PANEL}; font-size: 9pt; }}
QLabel#title {{ font-size: 17pt; font-weight: 600; }}
QLabel#subtitle {{ color: {TEXT_2}; }}
QLabel#muted {{ color: {TEXT_2}; }}
QFrame#card {{ background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 12px; }}
QLabel#cardTitle {{ color: {TEXT_2}; font-size: 9pt; background: transparent; }}
QLabel#cardValue {{ font-size: 18pt; font-weight: 600; background: transparent; }}
QLabel#cardHint {{ color: {TEXT_2}; font-size: 9pt; background: transparent; }}
QLabel#chartTitle {{ font-size: 11pt; font-weight: 600; background: transparent; }}
QLabel#chartSub {{ color: {TEXT_2}; font-size: 9pt; background: transparent; }}
QPushButton {{
    background: #232323; border: 1px solid {BORDER}; border-radius: 8px; padding: 7px 14px;
}}
QPushButton:hover {{ background: #2c2c2c; }}
QPushButton:pressed {{ background: #1b1b1b; }}
QPushButton#primary {{ background: #1b64be; border-color: #2370cd; }}
QPushButton#primary:hover {{ background: #2370cd; }}
QPushButton#danger {{ background: #5a1c1c; border-color: #7a2626; }}
QPushButton#danger:hover {{ background: #7a2626; }}
QPushButton:checked {{ background: #1d2a3a; border-color: #2370cd; }}
QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {{
    background: #1f1f1f; border: 1px solid {BORDER}; border-radius: 8px; padding: 6px 8px;
    selection-background-color: #1b64be;
}}
QLineEdit:focus, QSpinBox:focus, QComboBox:focus {{ border-color: #2370cd; }}
QComboBox QAbstractItemView {{ background: #1f1f1f; border: 1px solid {BORDER}; selection-background-color: #1d2a3a; }}
QCheckBox::indicator {{ width: 16px; height: 16px; }}
QTableView {{
    background: {SURFACE}; alternate-background-color: #1d1d1d; border: 1px solid {BORDER};
    border-radius: 10px; gridline-color: {BORDER}; selection-background-color: #1d2a3a;
}}
QHeaderView::section {{
    background: #202020; color: {TEXT_2}; border: none; border-bottom: 1px solid {BORDER};
    padding: 6px 8px; font-weight: 600;
}}
QTableCornerButton::section {{ background: #202020; border: none; }}
QGroupBox {{
    background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 12px; margin-top: 14px; padding: 16px 12px 12px 12px;
}}
QGroupBox::title {{ subcontrol-origin: margin; left: 14px; padding: 0 4px; color: {TEXT_2}; }}
QStatusBar {{ background: {PANEL}; border-top: 1px solid {BORDER}; color: {TEXT_2}; }}
QStatusBar QLabel {{ color: {TEXT_2}; padding: 0 8px; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 0; }}
QScrollBar::handle:vertical {{ background: #333; border-radius: 5px; min-height: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; }}
QScrollBar::handle:horizontal {{ background: #333; border-radius: 5px; min-width: 30px; }}
QToolTip {{ background: #262626; color: {TEXT}; border: 1px solid #3a3a3a; padding: 6px; border-radius: 6px; }}
QProgressBar {{ background: {TRACK}; border: none; border-radius: 4px; height: 8px; text-align: center; }}
QProgressBar::chunk {{ border-radius: 4px; background: {BLUE}; }}
"""


def fmt_bytes(value, suffix=""):
    value = float(value or 0)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if abs(value) < 1024 or unit == "TB":
            return f"{value:.0f} {unit}{suffix}" if unit == "B" else f"{value:.1f} {unit}{suffix}"
        value /= 1024


def fmt_rate(value):
    return fmt_bytes(value, "/s")


def fmt_duration(seconds):
    seconds = int(seconds)
    d, rem = divmod(seconds, 86400)
    h, rem = divmod(rem, 3600)
    m, _ = divmod(rem, 60)
    return f"{d}n {h:02d}g {m:02d}p" if d else f"{h:02d}g {m:02d}p"


def level_for(value, thresholds):
    warn, crit = thresholds
    if value >= crit:
        return "critical"
    if value >= warn:
        return "warning"
    return "ok"


def rate_scale(max_value):
    for unit, div in (("B/s", 1), ("KB/s", 1024), ("MB/s", 1024 ** 2), ("GB/s", 1024 ** 3)):
        if max_value < div * 1024 or unit == "GB/s":
            return unit, div
```

<a id="source-09"></a>
### 31.11. app/charts.py

| Lớp / hàm / phương thức | Loại | Dòng bắt đầu–kết thúc |
| --- | --- | --- |
| `nice_ceiling` | Hàm/phương thức | 18–25 |
| `nice_ticks` | Hàm/phương thức | 28–33 |
| `font` | Hàm/phương thức | 36–39 |
| `style_axis` | Hàm/phương thức | 42–51 |
| `make_chart` | Hàm/phương thức | 54–67 |
| `series_pen` | Hàm/phương thức | 70–74 |
| `show_tip` | Hàm/phương thức | 77–78 |
| `BaseView` | Lớp | 81–103 |
| `BaseView.__init__` | Hàm/phương thức | 82–91 |
| `BaseView.showEvent` | Hàm/phương thức | 93–95 |
| `BaseView._cache_labels` | Hàm/phương thức | 97–103 |
| `LineChart` | Lớp | 106–260 |
| `LineChart.__init__` | Hàm/phương thức | 107–161 |
| `LineChart._default_fmt` | Hàm/phương thức | 163–168 |
| `LineChart.set_data` | Hàm/phương thức | 170–200 |
| `LineChart._x_values` | Hàm/phương thức | 202–203 |
| `LineChart.mouseMoveEvent` | Hàm/phương thức | 205–229 |
| `LineChart.leaveEvent` | Hàm/phương thức | 231–233 |
| `LineChart._clear_hover` | Hàm/phương thức | 235–239 |
| `LineChart.drawForeground` | Hàm/phương thức | 241–260 |
| `RealtimeChart` | Lớp | 263–297 |
| `RealtimeChart.__init__` | Hàm/phương thức | 264–270 |
| `RealtimeChart.push` | Hàm/phương thức | 272–284 |
| `RealtimeChart._render_buffer` | Hàm/phương thức | 286–293 |
| `RealtimeChart.showEvent` | Hàm/phương thức | 295–297 |
| `DonutChart` | Lớp | 300–366 |
| `DonutChart.__init__` | Hàm/phương thức | 301–319 |
| `DonutChart._hover` | Hàm/phương thức | 321–325 |
| `DonutChart.set_values` | Hàm/phương thức | 327–333 |
| `DonutChart.set_slice_color` | Hàm/phương thức | 335–338 |
| `DonutChart.drawForeground` | Hàm/phương thức | 340–366 |
| `Gauge` | Lớp | 369–383 |
| `Gauge.__init__` | Hàm/phương thức | 370–378 |
| `Gauge.set_value` | Hàm/phương thức | 380–383 |
| `BarChart` | Lớp | 386–507 |
| `BarChart.__init__` | Hàm/phương thức | 387–431 |
| `BarChart._hover` | Hàm/phương thức | 433–440 |
| `BarChart._fit_labels` | Hàm/phương thức | 442–459 |
| `BarChart.resizeEvent` | Hàm/phương thức | 461–463 |
| `BarChart.set_data` | Hàm/phương thức | 465–507 |

**Mã nguồn nguyên bản (507 dòng):**

```python
import bisect
import math
from collections import deque
from datetime import datetime

from PySide6.QtCharts import (
    QAreaSeries, QBarCategoryAxis, QBarSeries, QBarSet, QCategoryAxis, QChart, QChartView, QDateTimeAxis,
    QHorizontalBarSeries, QHorizontalStackedBarSeries, QLegend, QLineSeries, QPieSeries,
    QStackedBarSeries, QValueAxis,
)
from PySide6.QtCore import QDateTime, QMargins, QPointF, QRectF, QTimer, Qt
from PySide6.QtGui import QBrush, QColor, QCursor, QFont, QPainter, QPen
from PySide6.QtWidgets import QGraphicsItem, QGraphicsSimpleTextItem, QGraphicsTextItem, QToolTip

from . import theme


def nice_ceiling(value):
    if value <= 0:
        return 1
    exp = 10 ** math.floor(math.log10(value))
    for step in (1, 2, 2.5, 5, 10):
        if value <= step * exp:
            return step * exp
    return 10 * exp


def nice_ticks(top):
    for n in (5, 6, 4, 3):
        step = top / (n - 1)
        if abs(nice_ceiling(step) - step) < 1e-9 * max(step, 1):
            return n
    return 5


def font(size=8, bold=False):
    f = QFont(theme.FONT, size)
    f.setBold(bold)
    return f


def style_axis(axis, grid=True):
    axis.setLabelsColor(QColor(theme.TEXT_2))
    axis.setLabelsFont(font(8))
    axis.setLinePen(QPen(QColor(theme.AXIS), 1))
    axis.setGridLineVisible(grid)
    axis.setGridLinePen(QPen(QColor(theme.GRID), 1))
    axis.setMinorGridLineVisible(False)
    axis.setTitleBrush(QBrush(QColor(theme.TEXT_2)))
    axis.setTitleFont(font(8))
    return axis


def make_chart(legend=True):
    chart = QChart()
    chart.setBackgroundVisible(False)
    chart.setPlotAreaBackgroundVisible(False)
    chart.setMargins(QMargins(0, 0, 0, 0))
    chart.layout().setContentsMargins(0, 0, 0, 0)
    chart.setAnimationOptions(QChart.NoAnimation)
    lg = chart.legend()
    lg.setVisible(legend)
    lg.setAlignment(Qt.AlignTop)
    lg.setLabelColor(QColor(theme.TEXT_2))
    lg.setFont(font(9))
    lg.setMarkerShape(QLegend.MarkerShapeCircle)
    return chart


def series_pen(color, width=2):
    pen = QPen(QColor(color), width)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    return pen


def show_tip(text):
    QToolTip.showText(QCursor.pos(), text)


class BaseView(QChartView):
    def __init__(self, chart, min_height=220):
        super().__init__(chart)
        self.setRenderHint(QPainter.Antialiasing)
        self.setBackgroundBrush(Qt.transparent)
        self.setStyleSheet("background: transparent; border: none;")
        self.setMinimumHeight(min_height)
        self.setMouseTracking(True)
        self._label_cache_timer = QTimer(self)
        self._label_cache_timer.setSingleShot(True)
        self._label_cache_timer.timeout.connect(self._cache_labels)

    def showEvent(self, event):
        super().showEvent(event)
        self._label_cache_timer.start(0)

    def _cache_labels(self):
        # Qt invalidates each text item's cache when its label or font changes.
        # Keep paths/series uncached so live data does not allocate large images.
        for item in self.scene().items():
            if isinstance(item, (QGraphicsSimpleTextItem, QGraphicsTextItem)):
                if item.cacheMode() != QGraphicsItem.DeviceCoordinateCache:
                    item.setCacheMode(QGraphicsItem.DeviceCoordinateCache)


class LineChart(BaseView):
    def __init__(self, series, mode="percent", area=False, time_axis=False, unit="",
                 value_fmt=None, min_height=220, y_max=None):
        self.chart_ = make_chart(legend=len(series) > 1)
        super().__init__(self.chart_, min_height)
        self.specs = series
        self.mode = mode
        self.unit = unit
        self.time_axis = time_axis
        self.fixed_max = y_max
        self.value_fmt = value_fmt or self._default_fmt
        self.xs = []
        self.columns = [[] for _ in series]
        self.div = 1
        self.hover_index = None
        self._numeric_xs = []
        self.lines = []

        if time_axis:
            self.ax_x = style_axis(QDateTimeAxis(), grid=False)
            self.ax_x.setFormat("HH:mm")
            self.ax_x.setTickCount(7)
        else:
            self.ax_x = style_axis(QValueAxis(), grid=False)
            self.ax_x.setLabelFormat("%d s")
            self.ax_x.setTickCount(7)
        self.ax_y = style_axis(QValueAxis())
        self.ax_y.setTickCount(5)
        self.chart_.addAxis(self.ax_x, Qt.AlignBottom)
        self.chart_.addAxis(self.ax_y, Qt.AlignLeft)

        for name, color in series:
            line = QLineSeries()
            line.setName(name)
            line.setPen(series_pen(color))
            if area:
                fill = QColor(color)
                fill.setAlpha(45)
                shape = QAreaSeries(line)
                shape.setName(name)
                shape.setPen(series_pen(color))
                shape.setBrush(fill)
                shown = shape
            else:
                shown = line
            self.chart_.addSeries(shown)
            shown.attachAxis(self.ax_x)
            shown.attachAxis(self.ax_y)
            for marker in self.chart_.legend().markers(shown):
                marker.setBrush(QColor(color))
                marker.setPen(QPen(QColor(color)))
            self.lines.append((line, shown))

        if mode == "percent":
            self.ax_y.setRange(0, 100)
            self.ax_y.setLabelFormat("%.0f%%")

    def _default_fmt(self, v):
        if self.mode == "percent":
            return f"{v:.1f}%"
        if self.mode == "rate":
            return theme.fmt_rate(v)
        return f"{v:,.0f} {self.unit}".strip()

    def set_data(self, xs, columns):
        self.xs = list(xs)
        self.columns = [list(c) for c in columns]
        if self.mode == "rate":
            peak = max((max(c) for c in self.columns if c), default=0)
            peak = max(peak, 1024)
            unit, self.div = theme.rate_scale(peak)
            top = nice_ceiling(max(peak / self.div * 1.15, 1))
            self.ax_y.setTickCount(nice_ticks(top))
            self.ax_y.setRange(0, top)
            self.ax_y.setLabelFormat(("%.1f " if top < 10 else "%.0f ") + unit)
        elif self.mode != "percent":
            peak = max((max(c) for c in self.columns if c), default=0)
            top = self.fixed_max or nice_ceiling(max(peak * 1.1, 1))
            self.ax_y.setTickCount(nice_ticks(top))
            self.ax_y.setRange(0, top)
            self.ax_y.setLabelFormat(("%.0f " + self.unit).strip())
        xv = [x.timestamp() * 1000 if isinstance(x, datetime) else x for x in self.xs]
        self._numeric_xs = xv
        for (line, _), col in zip(self.lines, self.columns):
            line.replace([QPointF(x, (v or 0) / self.div) for x, v in zip(xv, col)])
        if xv:
            if self.time_axis:
                lo, hi = xv[0], xv[-1] if xv[-1] > xv[0] else xv[0] + 60000
                self.ax_x.setRange(QDateTime.fromMSecsSinceEpoch(int(lo)), QDateTime.fromMSecsSinceEpoch(int(hi)))
                span_h = (hi - lo) / 3600000
                self.ax_x.setFormat("dd/MM HH:mm" if span_h > 30 else "HH:mm")
            elif not getattr(self, "window", None):
                self.ax_x.setRange(xv[0], xv[-1])
        self.viewport().update()
        self._label_cache_timer.start(0)

    def _x_values(self):
        return self._numeric_xs

    def mouseMoveEvent(self, event):
        super().mouseMoveEvent(event)
        if not self.xs or not self.lines:
            return
        pos = self.chart_.mapFromScene(self.mapToScene(event.position().toPoint()))
        if not self.chart_.plotArea().contains(pos):
            self._clear_hover()
            return
        xv = self._x_values()
        target = self.chart_.mapToValue(pos, self.lines[0][1]).x()
        i = bisect.bisect_left(xv, target)
        if i > 0 and (i == len(xv) or abs(xv[i - 1] - target) < abs(xv[i] - target)):
            i -= 1
        i = min(max(i, 0), len(xv) - 1)
        if self.hover_index == i:
            return
        self.hover_index = i
        x = self.xs[i]
        head = x.strftime("%d/%m %H:%M") if isinstance(x, datetime) else f"{x:.0f} s"
        rows = [f"<b>{head}</b>"]
        for (name, color), col in zip(self.specs, self.columns):
            if i < len(col):
                rows.append(f"<span style='color:{color}'>●</span> {name}: <b>{self.value_fmt(col[i] or 0)}</b>")
        show_tip("<br>".join(rows))
        self.viewport().update()

    def leaveEvent(self, event):
        self._clear_hover()
        super().leaveEvent(event)

    def _clear_hover(self):
        if self.hover_index is not None:
            self.hover_index = None
            QToolTip.hideText()
            self.viewport().update()

    def drawForeground(self, painter, rect):
        super().drawForeground(painter, rect)
        i = self.hover_index
        if i is None or i >= len(self.xs):
            return
        xv = self._x_values()[i]
        area = self.chart_.plotArea()
        ref = self.lines[0][1]
        px = self.chart_.mapToPosition(QPointF(xv, 0), ref).x()
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(QPen(QColor(theme.TEXT_2), 1, Qt.DashLine))
        painter.drawLine(QPointF(px, area.top()), QPointF(px, area.bottom()))
        for (name, color), col in zip(self.specs, self.columns):
            if i < len(col):
                pt = self.chart_.mapToPosition(QPointF(xv, (col[i] or 0) / self.div), ref)
                painter.setPen(QPen(QColor(theme.SURFACE), 2))
                painter.setBrush(QColor(color))
                painter.drawEllipse(pt, 4.5, 4.5)
        painter.restore()


class RealtimeChart(LineChart):
    def __init__(self, series, window=60, **kw):
        super().__init__(series, **kw)
        self.window = window
        self.buffer = deque(maxlen=window * 4)
        self._revision = 0
        self._rendered_revision = -1
        self.ax_x.setRange(-window, 0)

    def push(self, ts, values):
        if self.buffer and self.buffer[-1][0] == ts:
            if self.buffer[-1][1] == values:
                if self.isVisible():
                    self._render_buffer()
                return
            self.buffer.pop()
        self.buffer.append((ts, values))
        self._revision += 1
        while self.buffer and ts - self.buffer[0][0] > self.window + 1:
            self.buffer.popleft()
        if self.isVisible():
            self._render_buffer()

    def _render_buffer(self):
        if not self.buffer or self._rendered_revision == self._revision:
            return
        ts = self.buffer[-1][0]
        xs = [t - ts for t, _ in self.buffer]
        cols = [[v[k] for _, v in self.buffer] for k in range(len(self.specs))]
        self.set_data(xs, cols)
        self._rendered_revision = self._revision

    def showEvent(self, event):
        super().showEvent(event)
        self._render_buffer()


class DonutChart(BaseView):
    def __init__(self, slices, center_fmt=None, min_height=220, legend=True, hole=0.68):
        self.chart_ = make_chart(legend=legend)
        self.chart_.legend().setAlignment(Qt.AlignBottom)
        super().__init__(self.chart_, min_height)
        self.specs = slices
        self.center_fmt = center_fmt
        self.center_main = ""
        self.center_sub = ""
        self.status = None
        self.pie = QPieSeries()
        self.pie.setHoleSize(hole)
        self.pie.setPieSize(0.92)
        for name, color in slices:
            s = self.pie.append(name, 0)
            s.setBrush(QColor(color))
            s.setPen(QPen(QColor(theme.SURFACE), 2))
            s.setLabelVisible(False)
            s.hovered.connect(lambda state, sl=s: self._hover(sl, state))
        self.chart_.addSeries(self.pie)

    def _hover(self, sl, state):
        if state and self.center_fmt:
            show_tip(f"{sl.label()}: <b>{self.center_fmt(sl.value())}</b> ({sl.percentage() * 100:.1f}%)")
        else:
            QToolTip.hideText()

    def set_values(self, values, main="", sub="", status=None):
        for sl, v in zip(self.pie.slices(), values):
            value = max(float(v), 0.0001)
            if sl.value() != value:
                sl.setValue(value)
        self.center_main, self.center_sub, self.status = main, sub, status
        self.viewport().update()

    def set_slice_color(self, index, color):
        sl = self.pie.slices()[index]
        if sl.brush().color() != QColor(color):
            sl.setBrush(QColor(color))

    def drawForeground(self, painter, rect):
        super().drawForeground(painter, rect)
        area = self.chart_.plotArea()
        c = area.center()
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(QColor(theme.TEXT))
        painter.setFont(font(17 if len(self.center_main) < 7 else 13, True))
        painter.drawText(QRectF(c.x() - 80, c.y() - 26, 160, 30), Qt.AlignCenter, self.center_main)
        sub_y = c.y() + 4
        if self.status:
            color, icon, label = theme.STATUS[self.status]
            painter.setFont(font(8))
            fm = painter.fontMetrics()
            text = f"{icon} {label}"
            w = fm.horizontalAdvance(text)
            x0 = c.x() - w / 2
            painter.setPen(QColor(color))
            painter.drawText(QPointF(x0, sub_y + 14), icon)
            painter.setPen(QColor(theme.TEXT_2))
            painter.drawText(QPointF(x0 + fm.horizontalAdvance(icon + " "), sub_y + 14), label)
            sub_y += 18
        if self.center_sub:
            painter.setPen(QColor(theme.TEXT_2))
            painter.setFont(font(8))
            painter.drawText(QRectF(c.x() - 80, sub_y, 160, 18), Qt.AlignCenter, self.center_sub)
        painter.restore()


class Gauge(DonutChart):
    def __init__(self, thresholds, min_height=190):
        super().__init__([("Đang dùng", theme.GOOD), ("Còn trống", theme.TRACK)],
                         min_height=min_height, legend=False, hole=0.74)
        self.thresholds = thresholds
        self.pie.setPieStartAngle(-135)
        self.pie.setPieEndAngle(135)
        self.pie.slices()[1].setPen(QPen(QColor(theme.TRACK), 0))
        for s in self.pie.slices():
            s.hovered.disconnect()

    def set_value(self, percent, sub=""):
        level = theme.level_for(percent, self.thresholds)
        self.set_slice_color(0, theme.STATUS[level][0])
        self.set_values([percent, 100 - percent], f"{percent:.0f}%", sub, level)


class BarChart(BaseView):
    def __init__(self, sets, horizontal=False, stacked=False, value_fmt=None, y_max=None,
                 label_fmt="%.0f", min_height=240, max_label=18, integer=False):
        self.chart_ = make_chart(legend=len(sets) > 1)
        super().__init__(self.chart_, min_height)
        self.specs = sets
        self.horizontal = horizontal
        self.stacked = stacked
        self.value_fmt = value_fmt or (lambda v: f"{v:.1f}")
        self.y_max = y_max
        self.max_label = max_label
        self.integer = integer
        self.categories = []
        self.full_names = []
        self._last_data = None
        self._label_layout = None
        cls = {(False, False): QBarSeries, (True, False): QHorizontalBarSeries,
               (False, True): QStackedBarSeries, (True, True): QHorizontalStackedBarSeries}[(horizontal, stacked)]
        self.series = cls()
        self.series.setBarWidth(0.62)
        self.bar_sets = []
        for name, color in sets:
            bs = QBarSet(name)
            bs.setColor(QColor(color))
            bs.setBorderColor(QColor(theme.SURFACE))
            bs.setPen(QPen(QColor(theme.SURFACE), 1.5))
            bs.hovered.connect(lambda state, idx, b=bs: self._hover(b, state, idx))
            self.series.append(bs)
            self.bar_sets.append(bs)
        self.chart_.addSeries(self.series)
        if horizontal:
            self.ax_cat = style_axis(QBarCategoryAxis(), grid=False)
        else:
            self.ax_cat = style_axis(QCategoryAxis(), grid=False)
            self.ax_cat.setLabelsPosition(QCategoryAxis.AxisLabelsPositionOnValue)
        self.ax_val = style_axis(QValueAxis())
        self.ax_val.setLabelFormat(label_fmt)
        self.ax_val.setTickCount(5)
        if horizontal:
            self.chart_.addAxis(self.ax_val, Qt.AlignBottom)
            self.chart_.addAxis(self.ax_cat, Qt.AlignLeft)
        else:
            self.chart_.addAxis(self.ax_cat, Qt.AlignBottom)
            self.chart_.addAxis(self.ax_val, Qt.AlignLeft)
        self.series.attachAxis(self.ax_cat)
        self.series.attachAxis(self.ax_val)

    def _hover(self, bs, state, idx):
        if not state or idx >= len(self.full_names):
            QToolTip.hideText()
            return
        rows = [f"<b>{self.full_names[idx]}</b>"]
        for (name, color), b in zip(self.specs, self.bar_sets):
            rows.append(f"<span style='color:{color}'>●</span> {name}: <b>{self.value_fmt(b.at(idx))}</b>")
        show_tip("<br>".join(rows))

    def _fit_labels(self):
        if self.horizontal:
            return
        layout = (tuple(self.categories), round(self.chart_.plotArea().width()))
        if layout == self._label_layout:
            return
        self._label_layout = layout
        for label in self.ax_cat.categoriesLabels():
            self.ax_cat.remove(label)
        n = len(self.categories)
        if not n:
            return
        slot = max(self.chart_.plotArea().width(), 50) / n
        widest = max(self.fontMetrics().horizontalAdvance(c) for c in self.categories)
        step = max(1, math.ceil((widest + 14) / slot))
        for i in range(0, n, step):
            self.ax_cat.append(self.categories[i], i)
        self.ax_cat.setRange(-0.5, n - 0.5)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._fit_labels()

    def set_data(self, categories, columns):
        categories = tuple(categories)
        columns = tuple(tuple(column) for column in columns)
        data = (categories, columns)
        if data == self._last_data:
            return
        self._last_data = data
        names = [str(c) for c in categories]
        short = [n if len(n) <= self.max_label else n[: self.max_label - 1] + "…" for n in names]
        seen = {}
        for i, s in enumerate(short):
            seen[s] = seen.get(s, 0) + 1
            if seen[s] > 1:
                short[i] = s + "\u200b" * (seen[s] - 1)
        cols = [list(c) for c in columns]
        if self.horizontal:
            names, short = names[::-1], short[::-1]
            cols = [c[::-1] for c in cols]
        self.full_names = names
        for bs, col in zip(self.bar_sets, cols):
            if bs.count() == len(col):
                for i, v in enumerate(col):
                    bs.replace(i, float(v))
            else:
                bs.remove(0, bs.count())
                bs.append([float(v) for v in col])
        if short != self.categories:
            self.categories = short
            if self.horizontal:
                self.ax_cat.setCategories(short)
            else:
                self._fit_labels()
            self._label_cache_timer.start(0)
        if self.stacked:
            peak = max((sum(vals) for vals in zip(*cols)), default=0)
        else:
            peak = max((max(c) for c in cols if c), default=0)
        top = self.y_max or nice_ceiling(max(peak * 1.1, 4 if self.integer else 1))
        n = nice_ticks(top)
        if self.integer and top % (n - 1):
            n = next((k for k in (5, 6, 4, 3) if top % (k - 1) == 0), 5)
        self.ax_val.setTickCount(n)
        self.ax_val.setRange(0, top)
```

<a id="source-10"></a>
### 31.12. app/main_window.py

| Lớp / hàm / phương thức | Loại | Dòng bắt đầu–kết thúc |
| --- | --- | --- |
| `app_icon` | Hàm/phương thức | 22–40 |
| `Context` | Lớp | 43–52 |
| `Context.__init__` | Hàm/phương thức | 44–47 |
| `Context.db` | Hàm/phương thức | 49–52 |
| `MainWindow` | Lớp | 55–216 |
| `MainWindow.__init__` | Hàm/phương thức | 58–141 |
| `MainWindow.start_writer` | Hàm/phương thức | 143–157 |
| `MainWindow.set_db_status` | Hàm/phương thức | 159–169 |
| `MainWindow.on_host_ready` | Hàm/phương thức | 171–173 |
| `MainWindow.refresh_db_pages` | Hàm/phương thức | 175–178 |
| `MainWindow.on_sample` | Hàm/phương thức | 180–195 |
| `MainWindow.apply_settings` | Hàm/phương thức | 197–206 |
| `MainWindow.closeEvent` | Hàm/phương thức | 208–216 |

**Mã nguồn nguyên bản (216 dòng):**

```python
import copy
from datetime import datetime

from PySide6.QtCore import QMetaObject, QPointF, QRectF, Qt, QThread, Signal
from PySide6.QtGui import QAction, QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (
    QHBoxLayout, QLabel, QListWidget, QMainWindow, QMenu, QStackedWidget, QSystemTrayIcon, QVBoxLayout, QWidget,
)

from . import theme
from .alerts import AlertEngine
from .collector import Collector, host_info
from .database import Database, DbWriter
from .pages.alerts import AlertsPage
from .pages.history import HistoryPage
from .pages.live import CpuPage, DashboardPage, DiskPage, MemoryPage, NetworkPage
from .pages.processes import ProcessesPage
from .pages.settings import SettingsPage
from .pages.storage import StoragePage


def app_icon():
    pix = QPixmap(64, 64)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    p.setBrush(QColor("#1b64be"))
    p.setPen(Qt.NoPen)
    p.drawRoundedRect(QRectF(2, 2, 60, 60), 14, 14)
    path = QPainterPath(QPointF(10, 40))
    for x, y in ((20, 40), (27, 22), (36, 48), (43, 30), (54, 30)):
        path.lineTo(x, y)
    pen = QPen(QColor("white"), 5)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    p.drawPath(path)
    p.end()
    return QIcon(pix)


class Context:
    def __init__(self, cfg):
        self.cfg = cfg
        self.host_id = None
        self.db_ok = False

    def db(self):
        if self.cfg["database"]["enabled"] and self.db_ok:
            return Database(self.cfg["database"])
        return None


class MainWindow(QMainWindow):
    interval_changed = Signal(int)

    def __init__(self, cfg):
        super().__init__()
        self.cfg = cfg
        self.ctx = Context(cfg)
        self.info = host_info()
        self.engine = AlertEngine(cfg)
        self.writer = None
        self.last_log = 0
        self.setWindowTitle("System Monitor")
        self.setWindowIcon(app_icon())
        self.resize(1440, 900)
        self.setMinimumSize(1100, 700)

        self.pages = [
            ("Tổng quan", DashboardPage(self.info, cfg)),
            ("CPU", CpuPage(self.info)),
            ("Bộ nhớ", MemoryPage(self.info)),
            ("Ổ đĩa", DiskPage(self.info)),
            ("Phân tích dung lượng", StoragePage()),
            ("Mạng", NetworkPage(self.info)),
            ("Tiến trình", ProcessesPage(self.info)),
            ("Lịch sử", HistoryPage(self.ctx)),
            ("Cảnh báo", AlertsPage(self.ctx)),
            ("Cài đặt", SettingsPage(cfg)),
        ]
        self.dashboard = self.pages[0][1]
        self.storage = next(page for _, page in self.pages if isinstance(page, StoragePage))
        self.history = next(page for _, page in self.pages if isinstance(page, HistoryPage))
        self.alerts = next(page for _, page in self.pages if isinstance(page, AlertsPage))
        self.settings = next(page for _, page in self.pages if isinstance(page, SettingsPage))
        self.settings.applied.connect(self.apply_settings)

        root = QWidget(objectName="root")
        lay = QHBoxLayout(root)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        side = QWidget()
        side.setFixedWidth(210)
        side.setStyleSheet(f"background: {theme.PANEL};")
        sl = QVBoxLayout(side)
        sl.setContentsMargins(0, 0, 0, 0)
        sl.setSpacing(0)
        sl.addWidget(QLabel("System Monitor", objectName="brand"))
        sl.addWidget(QLabel(self.info["hostname"], objectName="brandSub"))
        self.nav = QListWidget(objectName="nav")
        self.stack = QStackedWidget()
        for name, page in self.pages:
            self.nav.addItem(name)
            self.stack.addWidget(page)
        self.nav.currentRowChanged.connect(self.stack.setCurrentIndex)
        self.nav.setCurrentRow(0)
        sl.addWidget(self.nav, 1)
        lay.addWidget(side)
        lay.addWidget(self.stack, 1)
        self.setCentralWidget(root)

        self.db_label = QLabel()
        self.sample_label = QLabel()
        self.alert_label = QLabel()
        sb = self.statusBar()
        sb.addWidget(self.db_label)
        sb.addWidget(self.alert_label, 1)
        sb.addPermanentWidget(self.sample_label)

        self.tray = QSystemTrayIcon(app_icon(), self)
        menu = QMenu()
        show = QAction("Mở cửa sổ", self)
        show.triggered.connect(self.showNormal)
        quit_ = QAction("Thoát", self)
        quit_.triggered.connect(self.close)
        menu.addAction(show)
        menu.addAction(quit_)
        self.tray.setContextMenu(menu)
        self.tray.setToolTip("System Monitor")
        self.tray.show()

        self.collector = Collector(cfg["sample_interval_ms"])
        self.thread = QThread(self)
        self.collector.moveToThread(self.thread)
        self.thread.started.connect(self.collector.start)
        self.collector.sampled.connect(self.on_sample)
        self.interval_changed.connect(self.collector.set_interval)
        self.thread.start()
        self.start_writer()

    def start_writer(self):
        if self.writer:
            self.writer.stop()
            self.writer = None
        self.ctx.db_ok = False
        self.ctx.host_id = None
        db = self.cfg["database"]
        if not db["enabled"]:
            self.set_db_status(False, "Đã tắt ghi MySQL")
            return
        self.set_db_status(False, "Đang kết nối MySQL…")
        self.writer = DbWriter(db, self.info, self.cfg["retention_days"])
        self.writer.status_changed.connect(self.set_db_status)
        self.writer.host_ready.connect(self.on_host_ready)
        self.writer.start()

    def set_db_status(self, ok, text):
        was = self.ctx.db_ok
        self.ctx.db_ok = ok
        color, icon = (theme.GOOD, "●") if ok else (theme.CRITICAL, "■")
        if not ok and not self.cfg["database"]["enabled"]:
            color = theme.TEXT_2
        short = text if len(text) < 90 else text[:87] + "…"
        self.db_label.setText(f"<span style='color:{color}'>{icon}</span> {short}")
        self.db_label.setToolTip(text)
        if ok and not was:
            self.refresh_db_pages()

    def on_host_ready(self, host_id):
        self.ctx.host_id = host_id
        self.refresh_db_pages()

    def refresh_db_pages(self):
        for page in (self.history, self.alerts):
            if page.isVisible():
                page.reload()

    def on_sample(self, snap):
        for _, page in self.pages:
            page.receive_sample(snap)
        self.sample_label.setText(f"Cập nhật {datetime.fromtimestamp(snap['ts']):%H:%M:%S}")
        if self.writer and snap["ts"] - self.last_log >= self.cfg["log_interval_s"]:
            self.last_log = snap["ts"]
            self.writer.push_metric(snap)
        for alert in self.engine.check(snap):
            if self.writer:
                self.writer.push_alert(alert)
            self.alerts.add_live(alert)
            color, icon, _ = theme.STATUS[alert["level"]]
            self.alert_label.setText(f"<span style='color:{color}'>{icon}</span> {datetime.now():%H:%M:%S} {alert['message']}")
            if self.tray.supportsMessages():
                kind = QSystemTrayIcon.Critical if alert["level"] == "critical" else QSystemTrayIcon.Warning
                self.tray.showMessage("System Monitor", alert["message"], kind, 5000)

    def apply_settings(self, cfg):
        old = copy.deepcopy(self.cfg)
        self.cfg.clear()
        self.cfg.update(cfg)
        self.engine.configure(cfg)
        self.dashboard.set_thresholds(cfg["thresholds"])
        if cfg["sample_interval_ms"] != old["sample_interval_ms"]:
            self.interval_changed.emit(cfg["sample_interval_ms"])
        if cfg["database"] != old["database"] or cfg["retention_days"] != old["retention_days"]:
            self.start_writer()

    def closeEvent(self, event):
        self.storage.shutdown()
        QMetaObject.invokeMethod(self.collector, "stop", Qt.BlockingQueuedConnection)
        self.thread.quit()
        self.thread.wait(3000)
        if self.writer:
            self.writer.stop()
        self.tray.hide()
        super().closeEvent(event)
```

<a id="source-11"></a>
### 31.13. app/pages/__init__.py

File hiện rỗng, dùng trong cấu trúc package; không có lớp/hàm cần lập chỉ mục.

<a id="source-12"></a>
### 31.14. app/pages/live.py

| Lớp / hàm / phương thức | Loại | Dòng bắt đầu–kết thúc |
| --- | --- | --- |
| `DashboardPage` | Lớp | 11–80 |
| `DashboardPage.__init__` | Hàm/phương thức | 12–55 |
| `DashboardPage.set_thresholds` | Hàm/phương thức | 57–59 |
| `DashboardPage.on_sample` | Hàm/phương thức | 61–80 |
| `CpuPage` | Lớp | 83–117 |
| `CpuPage.__init__` | Hàm/phương thức | 84–105 |
| `CpuPage.on_sample` | Hàm/phương thức | 107–117 |
| `MemoryPage` | Lớp | 120–155 |
| `MemoryPage.__init__` | Hàm/phương thức | 121–140 |
| `MemoryPage.on_sample` | Hàm/phương thức | 142–155 |
| `DiskPage` | Lớp | 158–189 |
| `DiskPage.__init__` | Hàm/phương thức | 159–176 |
| `DiskPage.on_sample` | Hàm/phương thức | 178–189 |
| `NetworkPage` | Lớp | 192–228 |
| `NetworkPage.__init__` | Hàm/phương thức | 193–211 |
| `NetworkPage.on_sample` | Hàm/phương thức | 213–228 |

**Mã nguồn nguyên bản (228 dòng):**

```python
from datetime import datetime

from PySide6.QtWidgets import QGridLayout, QLabel, QWidget

from .. import theme
from ..charts import BarChart, DonutChart, Gauge, RealtimeChart
from ..theme import fmt_bytes, fmt_duration, fmt_rate
from ..widgets import Card, Page, StatCard


class DashboardPage(Page):
    def __init__(self, info, cfg):
        super().__init__("Tổng quan", f"{info['hostname']} · {info['os']}")
        th = cfg["thresholds"]
        self.g_cpu, self.g_ram = Gauge(th["cpu"]), Gauge(th["ram"])
        self.g_disk, self.g_swap = Gauge(th["disk"]), Gauge(th["swap"])
        self.gauges = {"cpu": self.g_cpu, "ram": self.g_ram, "disk": self.g_disk, "swap": self.g_swap}
        self.c_disk = Card("Ổ đĩa hệ thống", " ", self.g_disk)
        self.c_swap = Card("Bộ nhớ ảo (Swap)", " ", self.g_swap)
        self.row(Card("CPU", f"{info['cores']} luồng", self.g_cpu), Card("RAM", fmt_bytes(info["ram_total"]), self.g_ram),
                 self.c_disk, self.c_swap)

        self.s_up = StatCard("Thời gian hoạt động", accent=theme.VIOLET)
        self.s_proc = StatCard("Tiến trình", accent=theme.BLUE)
        self.s_down = StatCard("Tải xuống", accent=theme.BLUE)
        self.s_upl = StatCard("Tải lên", accent=theme.ORANGE)
        self.s_bat = StatCard("Pin", accent=theme.GREEN)
        self.row(self.s_up, self.s_proc, self.s_down, self.s_upl, self.s_bat)

        self.cpu_ram = RealtimeChart([("CPU", theme.BLUE), ("RAM", theme.ORANGE)], window=120, min_height=260)
        self.net = RealtimeChart([("Tải xuống", theme.BLUE), ("Tải lên", theme.ORANGE)], window=120,
                                 mode="rate", area=True, min_height=260)
        self.row(Card("CPU & RAM", "120 giây gần nhất (%)", self.cpu_ram),
                 Card("Băng thông mạng", "120 giây gần nhất", self.net))

        self.disk_io = RealtimeChart([("Đọc", theme.AQUA), ("Ghi", theme.MAGENTA)], window=120,
                                     mode="rate", area=True, min_height=240)
        self.top = BarChart([("CPU", theme.BLUE)], horizontal=True, y_max=None,
                            value_fmt=lambda v: f"{v:.1f}%", label_fmt="%.0f%%", min_height=240)
        self.row(Card("Hoạt động ổ đĩa", "Tốc độ đọc / ghi", self.disk_io),
                 Card("Top 8 tiến trình theo CPU", "% tổng năng lực CPU", self.top))

        grid = QWidget()
        g = QGridLayout(grid)
        g.setContentsMargins(0, 0, 0, 0)
        g.setHorizontalSpacing(24)
        boot = datetime.fromtimestamp(info["boot_time"]).strftime("%d/%m/%Y %H:%M")
        rows = [("Tên máy", info["hostname"]), ("Hệ điều hành", info["os"]), ("CPU", info["cpu_model"]),
                ("Nhân / luồng", f"{info['physical_cores']} / {info['cores']}"),
                ("Tổng RAM", fmt_bytes(info["ram_total"])), ("Khởi động lúc", boot), ("Python", info["python"])]
        for i, (k, v) in enumerate(rows):
            g.addWidget(QLabel(k, objectName="muted"), i % 4, (i // 4) * 2)
            g.addWidget(QLabel(v), i % 4, (i // 4) * 2 + 1)
        self.add(Card("Thông tin hệ thống", "", grid))
        self.finish()

    def set_thresholds(self, th):
        for key, gauge in self.gauges.items():
            gauge.thresholds = th[key]

    def on_sample(self, s):
        self.cpu_ram.push(s["ts"], [s["cpu"], s["ram"]["percent"]])
        self.net.push(s["ts"], [s["net_down"], s["net_up"]])
        self.disk_io.push(s["ts"], [s["disk_read"], s["disk_write"]])
        if not self.isVisible():
            return
        self.g_cpu.set_value(s["cpu"], f"{s['freq']:.0f} MHz" if s["freq"] else "")
        self.g_ram.set_value(s["ram"]["percent"], f"{fmt_bytes(s['ram']['used'])} / {fmt_bytes(s['ram']['total'])}")
        self.g_disk.set_value(s["disk_main"], s["disk_main_mount"])
        self.g_swap.set_value(s["swap"]["percent"], fmt_bytes(s["swap"]["used"]))
        self.c_disk.set_subtitle(s["disk_main_mount"])
        self.c_swap.set_subtitle(fmt_bytes(s["swap"]["total"]))
        self.s_up.set(fmt_duration(s["uptime"]))
        self.s_proc.set(f"{s['proc_count']}", f"{s['threads']:,} luồng")
        self.s_down.set(fmt_rate(s["net_down"]), f"Tổng {fmt_bytes(s['net_recv_total'])}")
        self.s_upl.set(fmt_rate(s["net_up"]), f"Tổng {fmt_bytes(s['net_sent_total'])}")
        b = s["battery"]
        self.s_bat.set(f"{b['percent']:.0f}%" if b else "Không có", ("Đang sạc" if b["plugged"] else "Dùng pin") if b else "Máy để bàn")
        top = sorted(s["processes"], key=lambda p: p["cpu"], reverse=True)[:8]
        self.top.set_data([p["name"] for p in top], [[p["cpu"] for p in top]])


class CpuPage(Page):
    def __init__(self, info):
        super().__init__("CPU", info["cpu_model"])
        self.s_total = StatCard("Sử dụng", accent=theme.BLUE)
        self.s_freq = StatCard("Xung nhịp", accent=theme.VIOLET)
        self.s_ctx = StatCard("Context switch", accent=theme.AQUA)
        self.s_irq = StatCard("Ngắt (interrupt)", accent=theme.MAGENTA)
        self.s_cores = StatCard("Nhân / luồng", f"{info['physical_cores']} / {info['cores']}", "vật lý / logic", theme.ORANGE)
        self.row(self.s_total, self.s_freq, self.s_ctx, self.s_irq, self.s_cores)

        self.total = RealtimeChart([("CPU", theme.BLUE)], window=180, area=True, min_height=260)
        self.add(Card("Tổng mức sử dụng CPU", "180 giây gần nhất", self.total))

        self.cores = BarChart([("Sử dụng", theme.BLUE)], y_max=100, value_fmt=lambda v: f"{v:.1f}%",
                              label_fmt="%.0f%%", min_height=260, max_label=6)
        self.freq = RealtimeChart([("Xung nhịp", theme.VIOLET)], window=180, mode="abs", unit="MHz", min_height=260)
        self.row(Card("Theo từng luồng", "Mức sử dụng hiện tại", self.cores),
                 Card("Xung nhịp", "MHz", self.freq))

        self.heat = RealtimeChart([(f"#{i}", theme.SERIES[i % 8]) for i in range(min(info["cores"], 4))],
                                  window=60, min_height=240)
        self.add(Card("4 luồng đầu tiên", "So sánh tải giữa các luồng, 60 giây", self.heat))
        self.finish()

    def on_sample(self, s):
        self.total.push(s["ts"], [s["cpu"]])
        self.freq.push(s["ts"], [s["freq"]])
        self.heat.push(s["ts"], s["per_cpu"][: len(self.heat.specs)])
        if not self.isVisible():
            return
        self.s_total.set(f"{s['cpu']:.1f}%", f"{len(s['per_cpu'])} luồng")
        self.s_freq.set(f"{s['freq']:.0f} MHz", f"Tối đa {s['freq_max']:.0f} MHz" if s["freq_max"] else "")
        self.s_ctx.set(f"{s['ctx_rate']:,.0f}/s")
        self.s_irq.set(f"{s['irq_rate']:,.0f}/s")
        self.cores.set_data([f"{i}" for i in range(len(s["per_cpu"]))], [s["per_cpu"]])


class MemoryPage(Page):
    def __init__(self, info):
        super().__init__("Bộ nhớ", f"Tổng RAM {fmt_bytes(info['ram_total'])}")
        self.s_used = StatCard("Đang dùng", accent=theme.ORANGE)
        self.s_avail = StatCard("Còn trống", accent=theme.AQUA)
        self.s_swap = StatCard("Swap đã dùng", accent=theme.VIOLET)
        self.s_top = StatCard("Tiến trình tốn RAM nhất", accent=theme.MAGENTA)
        self.row(self.s_used, self.s_avail, self.s_swap, self.s_top)

        self.ram_pie = DonutChart([("Đang dùng", theme.ORANGE), ("Còn trống", theme.AQUA)],
                                  center_fmt=fmt_bytes, min_height=260)
        self.swap_pie = DonutChart([("Đã dùng", theme.VIOLET), ("Còn trống", theme.AQUA)],
                                   center_fmt=fmt_bytes, min_height=260)
        self.line = RealtimeChart([("RAM", theme.ORANGE), ("Swap", theme.VIOLET)], window=180, min_height=260)
        self.row(Card("Phân bổ RAM", "", self.ram_pie), Card("Phân bổ Swap", "", self.swap_pie),
                 Card("RAM & Swap theo thời gian", "%", self.line), stretches=[1, 1, 2])

        self.top = BarChart([("RAM", theme.ORANGE)], horizontal=True, value_fmt=lambda v: f"{v:,.0f} MB",
                            label_fmt="%.0f MB", min_height=320)
        self.add(Card("Top 10 tiến trình theo bộ nhớ", "Resident set size (MB)", self.top))
        self.finish()

    def on_sample(self, s):
        self.line.push(s["ts"], [s["ram"]["percent"], s["swap"]["percent"]])
        if not self.isVisible():
            return
        r, w = s["ram"], s["swap"]
        self.s_used.set(fmt_bytes(r["used"]), f"{r['percent']:.1f}%")
        self.s_avail.set(fmt_bytes(r["available"]))
        self.s_swap.set(fmt_bytes(w["used"]), f"{w['percent']:.1f}% của {fmt_bytes(w['total'])}")
        self.ram_pie.set_values([r["used"], r["available"]], f"{r['percent']:.0f}%", fmt_bytes(r["used"]))
        self.swap_pie.set_values([w["used"], max(w["total"] - w["used"], 0)], f"{w['percent']:.0f}%", fmt_bytes(w["used"]))
        top = sorted(s["processes"], key=lambda p: p["rss"], reverse=True)[:10]
        if top:
            self.s_top.set(top[0]["name"], fmt_bytes(top[0]["rss"]))
        self.top.set_data([p["name"] for p in top], [[p["rss"] / 1048576 for p in top]])


class DiskPage(Page):
    def __init__(self, info):
        super().__init__("Ổ đĩa", "Dung lượng phân vùng và tốc độ đọc/ghi")
        self.s_read = StatCard("Đọc", accent=theme.AQUA)
        self.s_write = StatCard("Ghi", accent=theme.MAGENTA)
        self.s_total = StatCard("Tổng dung lượng", accent=theme.BLUE)
        self.s_free = StatCard("Còn trống", accent=theme.GREEN)
        self.row(self.s_read, self.s_write, self.s_total, self.s_free)

        self.parts = BarChart([("Đã dùng", theme.BLUE), ("Còn trống", theme.AQUA)], horizontal=True, stacked=True,
                              value_fmt=lambda v: f"{v:,.1f} GB", label_fmt="%.0f GB", min_height=240)
        self.pct = BarChart([("Sử dụng", theme.BLUE)], y_max=100, value_fmt=lambda v: f"{v:.1f}%",
                            label_fmt="%.0f%%", min_height=240)
        self.row(Card("Dung lượng theo phân vùng", "GB", self.parts),
                 Card("Tỉ lệ sử dụng", "% mỗi phân vùng", self.pct))

        self.io = RealtimeChart([("Đọc", theme.AQUA), ("Ghi", theme.MAGENTA)], window=180, mode="rate", min_height=260)
        self.add(Card("Tốc độ đọc / ghi", "180 giây gần nhất", self.io))
        self.finish()

    def on_sample(self, s):
        self.io.push(s["ts"], [s["disk_read"], s["disk_write"]])
        if not self.isVisible():
            return
        self.s_read.set(fmt_rate(s["disk_read"]), f"Tổng {fmt_bytes(s['disk_read_total'])}")
        self.s_write.set(fmt_rate(s["disk_write"]), f"Tổng {fmt_bytes(s['disk_write_total'])}")
        parts = s["partitions"]
        self.s_total.set(fmt_bytes(sum(p["total"] for p in parts)), f"{len(parts)} phân vùng")
        self.s_free.set(fmt_bytes(sum(p["free"] for p in parts)))
        names = [p["mount"] for p in parts]
        self.parts.set_data(names, [[p["used"] / 1024 ** 3 for p in parts], [p["free"] / 1024 ** 3 for p in parts]])
        self.pct.set_data(names, [[p["percent"] for p in parts]])


class NetworkPage(Page):
    def __init__(self, info):
        super().__init__("Mạng", "Băng thông theo thời gian thực và theo card mạng")
        self.s_down = StatCard("Tải xuống", accent=theme.BLUE)
        self.s_up = StatCard("Tải lên", accent=theme.ORANGE)
        self.s_peak = StatCard("Đỉnh tải xuống", accent=theme.VIOLET)
        self.s_if = StatCard("Card mạng hoạt động", accent=theme.AQUA)
        self.row(self.s_down, self.s_up, self.s_peak, self.s_if)
        self.peak = 0

        self.line = RealtimeChart([("Tải xuống", theme.BLUE), ("Tải lên", theme.ORANGE)], window=180,
                                  mode="rate", area=True, min_height=280)
        self.add(Card("Băng thông", "180 giây gần nhất", self.line))

        self.ifs = BarChart([("Đã nhận", theme.BLUE), ("Đã gửi", theme.ORANGE)], horizontal=True,
                            value_fmt=lambda v: f"{v:,.1f} MB", label_fmt="%.0f MB", min_height=240, max_label=22)
        self.share = DonutChart([("Tải xuống", theme.BLUE), ("Tải lên", theme.ORANGE)], center_fmt=fmt_bytes, min_height=240)
        self.row(Card("Lưu lượng theo card mạng", "Từ lúc khởi động (MB)", self.ifs),
                 Card("Tỉ lệ nhận / gửi", "Từ lúc khởi động", self.share), stretches=[2, 1])
        self.finish()

    def on_sample(self, s):
        self.line.push(s["ts"], [s["net_down"], s["net_up"]])
        self.peak = max(self.peak, s["net_down"])
        if not self.isVisible():
            return
        self.s_down.set(fmt_rate(s["net_down"]), f"Tổng {fmt_bytes(s['net_recv_total'])}")
        self.s_up.set(fmt_rate(s["net_up"]), f"Tổng {fmt_bytes(s['net_sent_total'])}")
        self.s_peak.set(fmt_rate(self.peak), "từ khi mở ứng dụng")
        ifs = s["interfaces"]
        self.s_if.set(str(len(ifs)), ", ".join(list(ifs)[:2]))
        items = sorted(ifs.items(), key=lambda kv: kv[1]["recv"], reverse=True)[:8]
        self.ifs.set_data([k for k, _ in items], [[v["recv"] / 1048576 for _, v in items],
                                                  [v["sent"] / 1048576 for _, v in items]])
        total = s["net_recv_total"] + s["net_sent_total"]
        pct = s["net_recv_total"] / total * 100 if total else 0
        self.share.set_values([s["net_recv_total"], s["net_sent_total"]], f"{pct:.0f}%", "tải xuống")
```

<a id="source-13"></a>
### 31.15. app/pages/processes.py

| Lớp / hàm / phương thức | Loại | Dòng bắt đầu–kết thúc |
| --- | --- | --- |
| `ProcessModel` | Lớp | 23–69 |
| `ProcessModel.__init__` | Hàm/phương thức | 24–28 |
| `ProcessModel.set_rows` | Hàm/phương thức | 30–35 |
| `ProcessModel.rowCount` | Hàm/phương thức | 37–38 |
| `ProcessModel.columnCount` | Hàm/phương thức | 40–41 |
| `ProcessModel.headerData` | Hàm/phương thức | 43–46 |
| `ProcessModel.data` | Hàm/phương thức | 48–69 |
| `ProcessesPage` | Lớp | 72–166 |
| `ProcessesPage.__init__` | Hàm/phương thức | 73–113 |
| `ProcessesPage.selected_pid` | Hàm/phương thức | 115–119 |
| `ProcessesPage.on_sample` | Hàm/phương thức | 121–145 |
| `ProcessesPage.kill_selected` | Hàm/phương thức | 147–166 |

**Mã nguồn nguyên bản (166 dòng):**

```python
from collections import Counter
from datetime import datetime

import psutil
from PySide6.QtCore import QAbstractTableModel, QModelIndex, QSortFilterProxyModel, Qt
from PySide6.QtWidgets import QAbstractItemView, QHeaderView, QLineEdit, QMessageBox, QPushButton, QTableView

from .. import theme
from ..charts import BarChart, DonutChart
from ..theme import fmt_bytes
from ..widgets import Card, Page, configure_table_scrolling

COLUMNS = [("PID", "pid"), ("Tên", "name"), ("CPU %", "cpu"), ("RAM %", "mem"), ("Bộ nhớ", "rss"),
           ("Luồng", "threads"), ("Trạng thái", "status"), ("Người dùng", "user"), ("Bắt đầu", "started")]

DISPLAY_ROLE = int(Qt.DisplayRole)
SORT_ROLE = int(Qt.UserRole)
ALIGNMENT_ROLE = int(Qt.TextAlignmentRole)
RIGHT_ALIGNMENT = int(Qt.AlignRight | Qt.AlignVCenter)
HORIZONTAL = Qt.Horizontal


class ProcessModel(QAbstractTableModel):
    def __init__(self):
        super().__init__()
        self.rows = []
        self._values = []
        self._display_cache = {}

    def set_rows(self, rows):
        self.beginResetModel()
        self.rows = rows
        self._values = [tuple(row[key] for _, key in COLUMNS) for row in rows]
        self._display_cache.clear()
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.rows)

    def columnCount(self, parent=QModelIndex()):
        return len(COLUMNS)

    def headerData(self, section, orientation, role=Qt.DisplayRole):
        if role == DISPLAY_ROLE and orientation == HORIZONTAL:
            return COLUMNS[section][0]
        return None

    def data(self, index, role=Qt.DisplayRole):
        if role not in (DISPLAY_ROLE, SORT_ROLE, ALIGNMENT_ROLE) or not index.isValid():
            return None
        column = index.column()
        if role == SORT_ROLE:
            return self._values[index.row()][column]
        if role == ALIGNMENT_ROLE:
            return RIGHT_ALIGNMENT if column in (0, 2, 3, 4, 5) else None
        cache_key = (index.row(), column)
        if cache_key not in self._display_cache:
            key = COLUMNS[column][1]
            value = self._values[index.row()][column]
            if key == "rss":
                text = fmt_bytes(value)
            elif key in ("cpu", "mem"):
                text = f"{value:.1f}"
            elif key == "started":
                text = datetime.fromtimestamp(value).strftime("%d/%m %H:%M") if value else ""
            else:
                text = str(value)
            self._display_cache[cache_key] = text
        return self._display_cache[cache_key]


class ProcessesPage(Page):
    def __init__(self, info):
        super().__init__("Tiến trình", "Danh sách tiến trình đang chạy")
        self.search = QLineEdit(placeholderText="Tìm theo tên hoặc PID…")
        self.search.setFixedWidth(240)
        self.pause = QPushButton("Tạm dừng cập nhật", checkable=True)
        self.kill = QPushButton("Kết thúc tiến trình", objectName="danger")
        self.kill.clicked.connect(self.kill_selected)
        for w in (self.search, self.pause, self.kill):
            self.toolbar.addWidget(w)

        self.top_cpu = BarChart([("CPU", theme.BLUE)], horizontal=True, value_fmt=lambda v: f"{v:.1f}%",
                                label_fmt="%.0f%%", min_height=250)
        self.top_mem = BarChart([("RAM", theme.ORANGE)], horizontal=True, value_fmt=lambda v: f"{v:.1f}%",
                                label_fmt="%.0f%%", min_height=250)
        self.status = DonutChart([("Đang chạy", theme.GREEN), ("Chờ / ngủ", theme.BLUE), ("Khác", theme.VIOLET)],
                                 center_fmt=lambda v: f"{v:.0f}", min_height=250)
        self.row(Card("Top 8 theo CPU", "%", self.top_cpu), Card("Top 8 theo RAM", "% RAM", self.top_mem),
                 Card("Trạng thái", "", self.status))

        self.model = ProcessModel()
        self.proxy = QSortFilterProxyModel()
        self.proxy.setSourceModel(self.model)
        self.proxy.setSortRole(Qt.UserRole)
        self.proxy.setFilterCaseSensitivity(Qt.CaseInsensitive)
        self.proxy.setFilterKeyColumn(-1)
        self.search.textChanged.connect(self.proxy.setFilterFixedString)
        self.table = QTableView()
        configure_table_scrolling(self.table)
        self.table.setModel(self.proxy)
        self.table.setSortingEnabled(True)
        self.table.sortByColumn(2, Qt.DescendingOrder)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.setShowGrid(False)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table.setMinimumHeight(420)
        self.card = Card("Tất cả tiến trình", "", self.table)
        self.add(self.card, 1)
        self.last = None

    def selected_pid(self):
        idx = self.table.selectionModel().selectedRows()
        if not idx:
            return None
        return self.proxy.data(idx[0], Qt.UserRole)

    def on_sample(self, s):
        if not self.isVisible():
            return
        procs = s["processes"]
        if procs is self.last or self.pause.isChecked():
            return
        self.last = procs
        pid = self.selected_pid()
        scroll = self.table.verticalScrollBar().value()
        self.model.set_rows(procs)
        if pid is not None:
            for r in range(self.proxy.rowCount()):
                if self.proxy.index(r, 0).data(Qt.UserRole) == pid:
                    self.table.selectRow(r)
                    break
        self.table.verticalScrollBar().setValue(scroll)
        self.card.set_subtitle(f"{len(procs)} tiến trình")
        by_cpu = sorted(procs, key=lambda p: p["cpu"], reverse=True)[:8]
        by_mem = sorted(procs, key=lambda p: p["mem"], reverse=True)[:8]
        self.top_cpu.set_data([p["name"] for p in by_cpu], [[p["cpu"] for p in by_cpu]])
        self.top_mem.set_data([p["name"] for p in by_mem], [[p["mem"] for p in by_mem]])
        c = Counter(p["status"] for p in procs)
        running = c.get("running", 0)
        sleeping = c.get("sleeping", 0) + c.get("idle", 0) + c.get("disk-sleep", 0)
        self.status.set_values([running, sleeping, len(procs) - running - sleeping], str(len(procs)), "tiến trình")

    def kill_selected(self):
        pid = self.selected_pid()
        if pid is None:
            QMessageBox.information(self, "Tiến trình", "Hãy chọn một tiến trình trong bảng.")
            return
        try:
            proc = psutil.Process(pid)
            name = proc.name()
        except psutil.Error as exc:
            QMessageBox.warning(self, "Tiến trình", str(exc))
            return
        if QMessageBox.question(self, "Kết thúc tiến trình", f"Kết thúc {name} (PID {pid})?") != QMessageBox.Yes:
            return
        try:
            proc.terminate()
            proc.wait(3)
        except psutil.TimeoutExpired:
            proc.kill()
        except psutil.Error as exc:
            QMessageBox.warning(self, "Tiến trình", f"Không thể kết thúc: {exc}")
```

<a id="source-14"></a>
### 31.16. app/pages/history.py

| Lớp / hàm / phương thức | Loại | Dòng bắt đầu–kết thúc |
| --- | --- | --- |
| `HistoryPage` | Lớp | 14–135 |
| `HistoryPage.__init__` | Hàm/phương thức | 15–61 |
| `HistoryPage.showEvent` | Hàm/phương thức | 63–65 |
| `HistoryPage._host_id` | Hàm/phương thức | 67–68 |
| `HistoryPage.reload` | Hàm/phương thức | 70–95 |
| `HistoryPage.reload.work` | Hàm/phương thức | 81–92 |
| `HistoryPage._apply` | Hàm/phương thức | 97–135 |

**Mã nguồn nguyên bản (135 dòng):**

```python
from datetime import datetime, timedelta

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QComboBox, QPushButton

from .. import theme
from ..charts import BarChart, LineChart
from ..theme import fmt_bytes
from ..widgets import Card, Page, StatCard, run_async

RANGES = [("1 giờ", 3600), ("6 giờ", 21600), ("24 giờ", 86400), ("7 ngày", 604800), ("30 ngày", 2592000)]


class HistoryPage(Page):
    def __init__(self, ctx):
        super().__init__("Lịch sử", "Dữ liệu đã lưu trong MySQL")
        self.ctx = ctx
        self.host = QComboBox()
        self.host.setMinimumWidth(180)
        self.range = QComboBox()
        for label, sec in RANGES:
            self.range.addItem(label, sec)
        self.range.setCurrentIndex(1)
        refresh = QPushButton("Làm mới", objectName="primary")
        refresh.clicked.connect(self.reload)
        self.range.currentIndexChanged.connect(self.reload)
        self.host.activated.connect(self.reload)
        for w in (self.host, self.range, refresh):
            self.toolbar.addWidget(w)

        self.s_n = StatCard("Số mẫu", accent=theme.VIOLET)
        self.s_cpu = StatCard("CPU trung bình", accent=theme.BLUE)
        self.s_ram = StatCard("RAM trung bình", accent=theme.ORANGE)
        self.s_disk = StatCard("Ổ đĩa cao nhất", accent=theme.AQUA)
        self.s_net = StatCard("Lưu lượng mạng ước tính", accent=theme.MAGENTA)
        self.row(self.s_n, self.s_cpu, self.s_ram, self.s_disk, self.s_net)

        self.usage = LineChart([("CPU", theme.BLUE), ("RAM", theme.ORANGE), ("Ổ đĩa", theme.AQUA)],
                               time_axis=True, min_height=280)
        self.add(Card("Mức sử dụng tài nguyên", "Trung bình theo khoảng thời gian (%)", self.usage))

        self.cpu_peak = LineChart([("Trung bình", theme.BLUE), ("Cao nhất", theme.ORANGE)], time_axis=True, min_height=250)
        self.hourly = BarChart([("CPU", theme.BLUE), ("RAM", theme.ORANGE)], y_max=100,
                               value_fmt=lambda v: f"{v:.1f}%", label_fmt="%.0f%%", min_height=250)
        self.row(Card("CPU: trung bình và đỉnh", "%", self.cpu_peak),
                 Card("Theo giờ trong ngày", "Mức sử dụng trung bình (%)", self.hourly))

        self.net = LineChart([("Tải xuống", theme.BLUE), ("Tải lên", theme.ORANGE)], mode="rate", area=True,
                             time_axis=True, min_height=250)
        self.disk = LineChart([("Đọc", theme.AQUA), ("Ghi", theme.MAGENTA)], mode="rate", time_axis=True, min_height=250)
        self.row(Card("Băng thông mạng", "Trung bình", self.net), Card("Đọc / ghi ổ đĩa", "Trung bình", self.disk))

        self.procs = BarChart([("CPU", theme.BLUE), ("RAM", theme.ORANGE)], horizontal=True,
                              value_fmt=lambda v: f"{v:.1f}%", label_fmt="%.0f%%", min_height=320)
        self.add(Card("Tiến trình tiêu tốn nhiều nhất", "Trung bình khi nằm trong top 5 CPU (%)", self.procs))
        self.finish()

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.reload)
        self.timer.start(60000)
        self.loaded_hosts = False

    def showEvent(self, event):
        super().showEvent(event)
        self.reload()

    def _host_id(self):
        return self.host.currentData() or self.ctx.host_id

    def reload(self):
        db = self.ctx.db()
        if db is None or not self.isVisible():
            if db is None:
                self.subtitle.setText("Chưa kết nối MySQL – kiểm tra phần Cài đặt")
            return
        seconds = self.range.currentData()
        since = datetime.now() - timedelta(seconds=seconds)
        bucket = max(seconds // 240, self.ctx.cfg["log_interval_s"])
        host_id = self._host_id()

        def work():
            hosts = db.hosts()
            hid = host_id or (hosts[0]["id"] if hosts else None)
            if hid is None:
                return hosts, None
            return hosts, {
                "series": db.metric_series(hid, since, bucket),
                "summary": db.metric_summary(hid, since),
                "hourly": db.hourly_profile(hid, since),
                "procs": db.top_processes(hid, since),
                "interval": self.ctx.cfg["log_interval_s"],
            }

        self.subtitle.setText("Đang tải…")
        run_async(work, self._apply, lambda e: self.subtitle.setText(f"Lỗi truy vấn: {e}"))

    def _apply(self, result):
        hosts, data = result
        current = self._host_id()
        self.host.blockSignals(True)
        self.host.clear()
        for h in hosts:
            self.host.addItem(h["hostname"], h["id"])
        idx = self.host.findData(current)
        self.host.setCurrentIndex(idx if idx >= 0 else 0)
        self.host.blockSignals(False)
        if not data:
            self.subtitle.setText("Chưa có dữ liệu")
            return
        rows = data["series"]
        self.subtitle.setText(f"Dữ liệu đã lưu trong MySQL · cập nhật {datetime.now():%H:%M:%S}")
        t = [r["t"] for r in rows]
        col = lambda k: [float(r[k] or 0) for r in rows]
        self.usage.set_data(t, [col("cpu"), col("ram"), col("disk")])
        self.cpu_peak.set_data(t, [col("cpu"), col("cpu_max")])
        self.net.set_data(t, [col("net_down"), col("net_up")])
        self.disk.set_data(t, [col("disk_read"), col("disk_write")])

        hourly = {int(r["h"]): r for r in data["hourly"]}
        hours = list(range(24))
        self.hourly.set_data([f"{h:02d}" for h in hours],
                             [[float(hourly[h]["cpu"]) if h in hourly else 0 for h in hours],
                              [float(hourly[h]["ram"]) if h in hourly else 0 for h in hours]])
        procs = data["procs"]
        self.procs.set_data([p["name"] for p in procs], [[float(p["cpu"]) for p in procs], [float(p["mem"]) for p in procs]])

        s = data["summary"] or {}
        n = s.get("n") or 0
        f = lambda k: float(s.get(k) or 0)
        self.s_n.set(f"{n:,}", f"mỗi {data['interval']} giây")
        self.s_cpu.set(f"{f('cpu_avg'):.1f}%", f"Cao nhất {f('cpu_max'):.1f}%")
        self.s_ram.set(f"{f('ram_avg'):.1f}%", f"Cao nhất {f('ram_max'):.1f}%")
        self.s_disk.set(f"{f('disk_max'):.1f}%")
        iv = data["interval"]
        self.s_net.set(fmt_bytes(f("down_sum") * iv), f"Tải lên {fmt_bytes(f('up_sum') * iv)}")
```

<a id="source-15"></a>
### 31.17. app/pages/alerts.py

| Lớp / hàm / phương thức | Loại | Dòng bắt đầu–kết thúc |
| --- | --- | --- |
| `bucket_start` | Hàm/phương thức | 15–20 |
| `AlertsPage` | Lớp | 23–155 |
| `AlertsPage.__init__` | Hàm/phương thức | 24–69 |
| `AlertsPage.showEvent` | Hàm/phương thức | 71–73 |
| `AlertsPage.add_live` | Hàm/phương thức | 75–82 |
| `AlertsPage.reload` | Hàm/phương thức | 84–94 |
| `AlertsPage._render` | Hàm/phương thức | 96–143 |
| `AlertsPage.clear` | Hàm/phương thức | 145–155 |

**Mã nguồn nguyên bản (155 dòng):**

```python
from datetime import datetime, timedelta

from PySide6.QtGui import QColor, QStandardItem, QStandardItemModel
from PySide6.QtWidgets import QAbstractItemView, QComboBox, QHeaderView, QMessageBox, QPushButton, QTableView

from .. import theme
from ..alerts import LEVEL_NAMES, METRIC_NAMES
from ..charts import BarChart, DonutChart
from ..widgets import Card, Page, StatCard, configure_table_scrolling, run_async

RANGES = [("1 giờ", 3600, 300, "%H:%M"), ("24 giờ", 86400, 3600, "%Hh"),
          ("7 ngày", 604800, 86400, "%d/%m"), ("30 ngày", 2592000, 86400, "%d")]


def bucket_start(ts, size):
    if size >= 86400:
        return ts.replace(hour=0, minute=0, second=0, microsecond=0)
    if size >= 3600:
        return ts.replace(minute=0, second=0, microsecond=0)
    return ts.replace(minute=ts.minute - ts.minute % (size // 60), second=0, microsecond=0)


class AlertsPage(Page):
    def __init__(self, ctx):
        super().__init__("Cảnh báo", "Các lần vượt ngưỡng được ghi vào MySQL")
        self.ctx = ctx
        self.session = []
        self.range = QComboBox()
        for label, *_ in RANGES:
            self.range.addItem(label)
        self.range.setCurrentIndex(1)
        self.range.currentIndexChanged.connect(self.reload)
        refresh = QPushButton("Làm mới", objectName="primary")
        refresh.clicked.connect(self.reload)
        clear = QPushButton("Xoá lịch sử", objectName="danger")
        clear.clicked.connect(self.clear)
        for w in (self.range, refresh, clear):
            self.toolbar.addWidget(w)

        self.s_total = StatCard("Tổng cảnh báo", accent=theme.VIOLET)
        self.s_warn = StatCard("▲ Cảnh báo", accent=theme.WARNING)
        self.s_crit = StatCard("■ Nguy hiểm", accent=theme.CRITICAL)
        self.s_last = StatCard("Gần nhất", accent=theme.BLUE)
        self.row(self.s_total, self.s_warn, self.s_crit, self.s_last)

        self.by_metric = BarChart([("Cảnh báo", theme.WARNING), ("Nguy hiểm", theme.CRITICAL)], stacked=True,
                                  value_fmt=lambda v: f"{v:.0f} lần", label_fmt="%d", integer=True, min_height=250)
        self.timeline = BarChart([("Cảnh báo", theme.WARNING), ("Nguy hiểm", theme.CRITICAL)], stacked=True,
                                 value_fmt=lambda v: f"{v:.0f} lần", label_fmt="%d", integer=True,
                                 min_height=250, max_label=6)
        self.share = DonutChart([(METRIC_NAMES[k], c) for k, c in
                                 zip(METRIC_NAMES, (theme.BLUE, theme.ORANGE, theme.AQUA, theme.VIOLET))],
                                center_fmt=lambda v: f"{v:.0f} lần", min_height=250)
        self.row(Card("Theo chỉ số", "Số lần", self.by_metric), Card("Theo thời gian", "Số lần", self.timeline),
                 Card("Tỉ trọng", "", self.share), stretches=[1, 2, 1])

        self.model = QStandardItemModel(0, 5)
        self.model.setHorizontalHeaderLabels(["Thời gian", "Chỉ số", "Mức", "Giá trị", "Nội dung"])
        self.table = QTableView()
        configure_table_scrolling(self.table)
        self.table.setModel(self.model)
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setAlternatingRowColors(True)
        self.table.setShowGrid(False)
        self.table.horizontalHeader().setSectionResizeMode(4, QHeaderView.Stretch)
        self.table.setMinimumHeight(300)
        self.add(Card("Nhật ký cảnh báo", "", self.table), 1)

    def showEvent(self, event):
        super().showEvent(event)
        self.reload()

    def add_live(self, alert):
        self.session.insert(0, dict(alert, ts=datetime.fromtimestamp(alert["ts"])))
        self.session = self.session[:500]
        if self.isVisible():
            if self.ctx.db() is None:
                self._render(self.session)
            else:
                self.reload()

    def reload(self):
        db = self.ctx.db()
        if db is None or self.ctx.host_id is None:
            self.subtitle.setText("Chưa kết nối MySQL – đang hiển thị cảnh báo của phiên hiện tại")
            self._render(self.session)
            return
        _, seconds, *_ = RANGES[self.range.currentIndex()]
        since = datetime.now() - timedelta(seconds=seconds)
        hid = self.ctx.host_id
        run_async(lambda: db.alerts(hid, since, limit=50000), self._render,
                  lambda e: self.subtitle.setText(f"Lỗi truy vấn: {e}"))

    def _render(self, rows):
        _, seconds, size, fmt = RANGES[self.range.currentIndex()]
        since = datetime.now() - timedelta(seconds=seconds)
        rows = [r for r in rows if r["ts"] >= since]
        if self.ctx.db() is not None:
            self.subtitle.setText(f"Các lần vượt ngưỡng được ghi vào MySQL · cập nhật {datetime.now():%H:%M:%S}")

        warn = sum(1 for r in rows if r["level"] == "warning")
        crit = len(rows) - warn
        self.s_total.set(str(len(rows)), self.range.currentText())
        self.s_warn.set(str(warn))
        self.s_crit.set(str(crit))
        self.s_last.set(rows[0]["ts"].strftime("%H:%M:%S") if rows else "—", rows[0]["message"] if rows else "")

        metrics = list(METRIC_NAMES)
        count = lambda m, lv: sum(1 for r in rows if r["metric"] == m and r["level"] == lv)
        self.by_metric.set_data([METRIC_NAMES[m] for m in metrics],
                                [[count(m, "warning") for m in metrics], [count(m, "critical") for m in metrics]])
        self.share.set_values([sum(1 for r in rows if r["metric"] == m) for m in metrics], str(len(rows)), "cảnh báo")

        buckets = []
        b = bucket_start(since, size)
        end = datetime.now()
        while b <= end:
            buckets.append(b)
            b += timedelta(seconds=size)
        idx = {bk: i for i, bk in enumerate(buckets)}
        w, c = [0] * len(buckets), [0] * len(buckets)
        for r in rows:
            i = idx.get(bucket_start(r["ts"], size))
            if i is not None:
                (w if r["level"] == "warning" else c)[i] += 1
        self.timeline.set_data([bk.strftime(fmt) for bk in buckets], [w, c])

        self.model.removeRows(0, self.model.rowCount())
        for r in rows[:1000]:
            color, icon, _ = theme.STATUS[r["level"]]
            level = QStandardItem(f"{icon} {LEVEL_NAMES[r['level']]}")
            level.setForeground(QColor(color))
            self.model.appendRow([
                QStandardItem(r["ts"].strftime("%d/%m/%Y %H:%M:%S")),
                QStandardItem(METRIC_NAMES.get(r["metric"], r["metric"])),
                level,
                QStandardItem(f"{r['value']:.1f}%"),
                QStandardItem(r["message"]),
            ])
        self.table.resizeColumnsToContents()
        self.table.horizontalHeader().setSectionResizeMode(4, QHeaderView.Stretch)

    def clear(self):
        if QMessageBox.question(self, "Xoá lịch sử", "Xoá toàn bộ cảnh báo của máy này?") != QMessageBox.Yes:
            return
        self.session.clear()
        db = self.ctx.db()
        if db is None or self.ctx.host_id is None:
            self._render([])
            return
        hid = self.ctx.host_id
        run_async(lambda: db.clear_alerts(hid), lambda _: self.reload(),
                  lambda e: QMessageBox.warning(self, "Lỗi", e))
```

<a id="source-16"></a>
### 31.18. app/pages/settings.py

| Lớp / hàm / phương thức | Loại | Dòng bắt đầu–kết thúc |
| --- | --- | --- |
| `spin` | Hàm/phương thức | 14–20 |
| `SettingsPage` | Lớp | 23–144 |
| `SettingsPage.__init__` | Hàm/phương thức | 26–109 |
| `SettingsPage.collect` | Hàm/phương thức | 111–123 |
| `SettingsPage.test` | Hàm/phương thức | 125–138 |
| `SettingsPage.test.done` | Hàm/phương thức | 130–132 |
| `SettingsPage.test.fail` | Hàm/phương thức | 134–136 |
| `SettingsPage.save` | Hàm/phương thức | 140–144 |

**Mã nguồn nguyên bản (144 dòng):**

```python
import copy

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox, QFormLayout, QGridLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit, QPushButton, QSpinBox, QWidget,
)

from ..alerts import METRIC_NAMES
from ..config import save_config
from ..database import Database
from ..widgets import Page, run_async


def spin(lo, hi, value, suffix=""):
    s = QSpinBox()
    s.setRange(lo, hi)
    s.setValue(int(value))
    s.setSuffix(suffix)
    s.setButtonSymbols(QSpinBox.NoButtons)
    return s


class SettingsPage(Page):
    applied = Signal(dict)

    def __init__(self, cfg):
        super().__init__("Cài đặt", "Kết nối MySQL, chu kỳ thu thập và ngưỡng cảnh báo")
        self.cfg = copy.deepcopy(cfg)
        db = self.cfg["database"]

        box = QGroupBox("Cơ sở dữ liệu MySQL")
        form = QFormLayout(box)
        form.setHorizontalSpacing(18)
        form.setVerticalSpacing(10)
        self.enabled = QCheckBox("Ghi dữ liệu vào MySQL")
        self.enabled.setChecked(db["enabled"])
        self.host = QLineEdit(db["host"])
        self.port = spin(1, 65535, db["port"])
        self.user = QLineEdit(db["user"])
        self.password = QLineEdit(db["password"])
        self.password.setEchoMode(QLineEdit.Password)
        self.dbname = QLineEdit(db["database"])
        form.addRow("", self.enabled)
        form.addRow("Máy chủ", self.host)
        form.addRow("Cổng", self.port)
        form.addRow("Tài khoản", self.user)
        form.addRow("Mật khẩu", self.password)
        form.addRow("Database", self.dbname)
        test_row = QHBoxLayout()
        self.test_btn = QPushButton("Kiểm tra kết nối")
        self.test_btn.clicked.connect(self.test)
        self.test_result = QLabel("", objectName="muted")
        self.test_result.setWordWrap(True)
        test_row.addWidget(self.test_btn)
        test_row.addWidget(self.test_result, 1)
        form.addRow("", test_row)

        mon = QGroupBox("Thu thập dữ liệu")
        mform = QFormLayout(mon)
        mform.setHorizontalSpacing(18)
        mform.setVerticalSpacing(10)
        self.sample = spin(250, 10000, self.cfg["sample_interval_ms"], " ms")
        self.sample.setSingleStep(250)
        self.log = spin(1, 3600, self.cfg["log_interval_s"], " giây")
        self.retention = spin(1, 3650, self.cfg["retention_days"], " ngày")
        self.sustain = spin(1, 60, self.cfg["alert_sustain"], " mẫu liên tiếp")
        self.cooldown = spin(10, 86400, self.cfg["alert_cooldown_s"], " giây")
        mform.addRow("Chu kỳ lấy mẫu", self.sample)
        mform.addRow("Chu kỳ ghi MySQL", self.log)
        mform.addRow("Giữ dữ liệu", self.retention)
        mform.addRow("Cảnh báo khi vượt", self.sustain)
        mform.addRow("Nhắc lại sau", self.cooldown)

        th = QGroupBox("Ngưỡng cảnh báo (%)")
        grid = QGridLayout(th)
        grid.setHorizontalSpacing(18)
        grid.setVerticalSpacing(10)
        grid.addWidget(QLabel("▲ Cảnh báo", objectName="muted"), 0, 1)
        grid.addWidget(QLabel("■ Nguy hiểm", objectName="muted"), 0, 2)
        self.th = {}
        for r, (key, name) in enumerate(METRIC_NAMES.items(), start=1):
            warn, crit = self.cfg["thresholds"][key]
            w, c = spin(1, 100, warn, " %"), spin(1, 100, crit, " %")
            grid.addWidget(QLabel(name), r, 0)
            grid.addWidget(w, r, 1)
            grid.addWidget(c, r, 2)
            self.th[key] = (w, c)

        top = QWidget()
        lay = QHBoxLayout(top)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(14)
        lay.addWidget(box, 1)
        right = QWidget()
        rl = QGridLayout(right)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.addWidget(mon, 0, 0)
        rl.addWidget(th, 1, 0)
        lay.addWidget(right, 1)
        self.add(top)

        actions = QHBoxLayout()
        self.saved = QLabel("", objectName="muted")
        save = QPushButton("Lưu và áp dụng", objectName="primary")
        save.clicked.connect(self.save)
        actions.addWidget(self.saved, 1)
        actions.addWidget(save)
        self.layout_.addLayout(actions)
        self.finish()

    def collect(self):
        cfg = copy.deepcopy(self.cfg)
        cfg["database"].update({
            "enabled": self.enabled.isChecked(), "host": self.host.text().strip(), "port": self.port.value(),
            "user": self.user.text().strip(), "password": self.password.text(), "database": self.dbname.text().strip(),
        })
        cfg["sample_interval_ms"] = self.sample.value()
        cfg["log_interval_s"] = self.log.value()
        cfg["retention_days"] = self.retention.value()
        cfg["alert_sustain"] = self.sustain.value()
        cfg["alert_cooldown_s"] = self.cooldown.value()
        cfg["thresholds"] = {k: sorted([w.value(), c.value()]) for k, (w, c) in self.th.items()}
        return cfg

    def test(self):
        db = Database(self.collect()["database"])
        self.test_btn.setEnabled(False)
        self.test_result.setText("Đang kết nối…")

        def done(version):
            self.test_btn.setEnabled(True)
            self.test_result.setText(f"● Kết nối thành công · MySQL {version}")

        def fail(err):
            self.test_btn.setEnabled(True)
            self.test_result.setText(f"■ Thất bại: {err}")

        run_async(db.test, done, fail)

    def save(self):
        self.cfg = self.collect()
        save_config(self.cfg)
        self.saved.setText("Đã lưu cấu hình")
        self.applied.emit(copy.deepcopy(self.cfg))
```

<a id="source-17"></a>
### 31.19. app/process_sampler.py

| Lớp / hàm / phương thức | Loại | Dòng bắt đầu–kết thúc |
| --- | --- | --- |
| `sample_processes` | Hàm/phương thức | 10–33 |
| `_run_sampler` | Hàm/phương thức | 36–54 |
| `ProcessSampler` | Lớp | 57–97 |
| `ProcessSampler.__init__` | Hàm/phương thức | 58–62 |
| `ProcessSampler.start` | Hàm/phương thức | 64–73 |
| `ProcessSampler.poll` | Hàm/phương thức | 75–83 |
| `ProcessSampler.stop` | Hàm/phương thức | 85–97 |

**Mã nguồn nguyên bản (97 dòng):**

```python
"""Isolate slow Windows process queries from the GUI's Python interpreter."""

import multiprocessing
from queue import Empty, Full
import time

import psutil


def sample_processes(cores, stop=None):
    result = []
    attrs = ["pid", "name", "username", "status", "num_threads", "memory_info", "memory_percent", "create_time"]
    for proc in psutil.process_iter(attrs):
        if stop is not None and stop.is_set():
            return None
        try:
            info = proc.info
            if info["pid"] == 0:
                continue
            result.append({
                "pid": info["pid"],
                "name": info["name"] or "?",
                "user": (info["username"] or "").split("\\")[-1],
                "status": info["status"],
                "threads": info["num_threads"] or 0,
                "cpu": round(proc.cpu_percent(None) / cores, 1),
                "mem": round(info["memory_percent"] or 0, 2),
                "rss": info["memory_info"].rss if info["memory_info"] else 0,
                "started": info["create_time"] or 0,
            })
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            continue
    return result


def _run_sampler(output, stop, cores):
    # A bounded queue keeps only the newest snapshot and cannot hold up exit.
    output.cancel_join_thread()
    while not stop.is_set():
        started = time.monotonic()
        try:
            rows = sample_processes(cores, stop)
        except (psutil.Error, OSError):
            rows = None
        if rows is not None and not stop.is_set():
            try:
                output.put_nowait(rows)
            except Full:
                try:
                    output.get_nowait()
                    output.put_nowait(rows)
                except (Empty, Full):
                    pass
        stop.wait(max(1.0, 3.0 - (time.monotonic() - started)))


class ProcessSampler:
    def __init__(self, cores):
        self.cores = cores
        self.process = None
        self.output = None
        self.stop_event = None

    def start(self):
        if self.process is not None:
            return
        context = multiprocessing.get_context("spawn")
        self.output = context.Queue(maxsize=1)
        self.stop_event = context.Event()
        self.process = context.Process(target=_run_sampler,
                                       args=(self.output, self.stop_event, self.cores),
                                       name="SystemMonitorProcessSampler", daemon=True)
        self.process.start()

    def poll(self):
        latest = None
        if self.output is not None:
            try:
                while True:
                    latest = self.output.get_nowait()
            except Empty:
                pass
        return latest

    def stop(self):
        if self.process is None:
            return
        self.stop_event.set()
        self.process.join(timeout=0.5)
        if self.process.is_alive():
            self.process.terminate()
            self.process.join(timeout=1.0)
        if not self.process.is_alive():
            self.process.close()
        self.output.cancel_join_thread()
        self.output.close()
        self.process = self.output = self.stop_event = None
```

<a id="source-18"></a>
### 31.20. app/disk_scan.py

| Lớp / hàm / phương thức | Loại | Dòng bắt đầu–kết thúc |
| --- | --- | --- |
| `ScanCancelled` | Lớp | 10–11 |
| `Folder` | Lớp | 14–20 |
| `ScanResult` | Lớp | 23–30 |
| `scan_directory` | Hàm/phương thức | 33–93 |

**Mã nguồn nguyên bản (93 dòng):**

```python
"""Read-only directory size scan, independent of the GUI."""

import heapq
import os
import stat
import time
from dataclasses import dataclass, field


class ScanCancelled(Exception):
    pass


@dataclass
class Folder:
    path: str
    size: int = 0
    files: int = 0
    direct_size: int = 0
    children: list = field(default_factory=list)


@dataclass
class ScanResult:
    root: Folder
    largest_files: list
    errors: int
    skipped_links: int
    elapsed: float
    folders: dict = field(default_factory=dict)


def scan_directory(path, cancel, progress=None):
    """Sum logical file sizes; retain folders and only the 50 largest files.

    Links and Windows reparse points are skipped to avoid loops and traversing
    junctions outside the selected directory. Hard links count per file name.
    """
    started = time.monotonic()
    path = os.path.abspath(os.path.expanduser(path))
    root = Folder(path)
    pending = [root]
    visited = []
    largest = []
    errors = skipped_links = files = 0
    last_update = started
    while pending:
        if cancel.is_set():
            raise ScanCancelled()
        folder = pending.pop()
        visited.append(folder)
        try:
            with os.scandir(folder.path) as entries:
                for entry in entries:
                    if cancel.is_set():
                        raise ScanCancelled()
                    try:
                        info = entry.stat(follow_symlinks=False)
                        reparse = getattr(info, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
                        if stat.S_ISLNK(info.st_mode) or reparse:
                            skipped_links += 1
                            continue
                        if stat.S_ISDIR(info.st_mode):
                            child = Folder(entry.path)
                            folder.children.append(child)
                            pending.append(child)
                        elif stat.S_ISREG(info.st_mode):
                            folder.direct_size += info.st_size
                            folder.files += 1
                            files += 1
                            item = (info.st_size, entry.path)
                            if len(largest) < 50:
                                heapq.heappush(largest, item)
                            else:
                                heapq.heappushpop(largest, item)
                    except OSError:
                        errors += 1
                    now = time.monotonic()
                    if progress and now - last_update >= 0.15:
                        progress(files, len(visited), folder.path)
                        last_update = now
        except OSError:
            if folder is root:
                raise
            errors += 1

    for folder in reversed(visited):
        if cancel.is_set():
            raise ScanCancelled()
        folder.size = folder.direct_size + sum(child.size for child in folder.children)
        folder.files += sum(child.files for child in folder.children)
    return ScanResult(root, sorted(largest, reverse=True), errors, skipped_links,
                      time.monotonic() - started, {folder.path: folder for folder in visited})
```

<a id="source-19"></a>
### 31.21. app/pages/storage.py

| Lớp / hàm / phương thức | Loại | Dòng bắt đầu–kết thúc |
| --- | --- | --- |
| `ScanThread` | Lớp | 24–42 |
| `ScanThread.__init__` | Hàm/phương thức | 29–32 |
| `ScanThread.run` | Hàm/phương thức | 34–42 |
| `SizeModel` | Lớp | 45–98 |
| `SizeModel.__init__` | Hàm/phương thức | 50–55 |
| `SizeModel.set_rows` | Hàm/phương thức | 57–63 |
| `SizeModel.rowCount` | Hàm/phương thức | 65–66 |
| `SizeModel.columnCount` | Hàm/phương thức | 68–69 |
| `SizeModel.headerData` | Hàm/phương thức | 71–74 |
| `SizeModel.data` | Hàm/phương thức | 76–94 |
| `SizeModel.sort` | Hàm/phương thức | 96–98 |
| `Treemap` | Lớp | 101–198 |
| `Treemap.__init__` | Hàm/phương thức | 106–114 |
| `Treemap.set_entries` | Hàm/phương thức | 116–124 |
| `Treemap.paintEvent` | Hàm/phương thức | 126–137 |
| `Treemap.resizeEvent` | Hàm/phương thức | 139–141 |
| `Treemap.changeEvent` | Hàm/phương thức | 143–147 |
| `Treemap._draw_map` | Hàm/phương thức | 149–177 |
| `Treemap.mouseMoveEvent` | Hàm/phương thức | 179–187 |
| `Treemap.leaveEvent` | Hàm/phương thức | 189–192 |
| `Treemap.mouseDoubleClickEvent` | Hàm/phương thức | 194–198 |
| `StoragePage` | Lớp | 201–381 |
| `StoragePage.__init__` | Hàm/phương thức | 202–264 |
| `StoragePage.make_table` | Hàm/phương thức | 266–280 |
| `StoragePage.choose_directory` | Hàm/phương thức | 282–285 |
| `StoragePage.start_scan` | Hàm/phương thức | 287–302 |
| `StoragePage.set_busy` | Hàm/phương thức | 304–308 |
| `StoragePage.cancel_scan` | Hàm/phương thức | 310–314 |
| `StoragePage.on_progress` | Hàm/phương thức | 316–319 |
| `StoragePage.on_completed` | Hàm/phương thức | 321–337 |
| `StoragePage.on_failed` | Hàm/phương thức | 339–340 |
| `StoragePage.on_finished` | Hàm/phương thức | 342–345 |
| `StoragePage.show_folder` | Hàm/phương thức | 347–364 |
| `StoragePage.go_up` | Hàm/phương thức | 366–368 |
| `StoragePage.open_folder_row` | Hàm/phương thức | 370–371 |
| `StoragePage.open_file_location` | Hàm/phương thức | 373–376 |
| `StoragePage.shutdown` | Hàm/phương thức | 378–381 |

**Mã nguồn nguyên bản (381 dòng):**

```python
import os
from pathlib import Path
from threading import Event

from PySide6.QtCore import QAbstractTableModel, QEvent, QModelIndex, QRectF, Qt, QThread, QUrl, Signal
from PySide6.QtGui import QColor, QDesktopServices, QPainter, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView, QFileDialog, QHeaderView, QHBoxLayout, QLabel, QLineEdit,
    QMessageBox, QProgressBar, QPushButton, QTableView, QToolTip, QWidget,
)

from .. import theme
from ..disk_scan import ScanCancelled, scan_directory
from ..theme import fmt_bytes
from ..widgets import Card, Page, StatCard, configure_table_scrolling

DISPLAY_ROLE = int(Qt.DisplayRole)
TOOLTIP_ROLE = int(Qt.ToolTipRole)
ALIGNMENT_ROLE = int(Qt.TextAlignmentRole)
RIGHT_ALIGNMENT = int(Qt.AlignRight | Qt.AlignVCenter)
HORIZONTAL = Qt.Horizontal


class ScanThread(QThread):
    progress = Signal(int, int, str)
    completed = Signal(object)
    failed = Signal(str)

    def __init__(self, path, parent):
        super().__init__(parent)
        self.path = path
        self.cancel = Event()

    def run(self):
        try:
            result = scan_directory(self.path, self.cancel, self.progress.emit)
        except ScanCancelled:
            self.completed.emit(None)
        except Exception as exc:
            self.failed.emit(str(exc))
        else:
            self.completed.emit(result)


class SizeModel(QAbstractTableModel):
    """Rows contain display name, bytes, file count, percentage and full path."""

    headers = ("Tên", "Dung lượng", "Số tệp", "Tỷ lệ", "Đường dẫn")

    def __init__(self, parent=None):
        super().__init__(parent)
        self.rows = []
        self.sort_column = 1
        self.sort_order = Qt.DescendingOrder
        self._display_cache = {}

    def set_rows(self, rows):
        rows = sorted(rows, key=lambda row: row[self.sort_column],
                      reverse=self.sort_order == Qt.DescendingOrder)
        self.beginResetModel()
        self.rows = rows
        self._display_cache.clear()
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.rows)

    def columnCount(self, parent=QModelIndex()):
        return len(self.headers)

    def headerData(self, section, orientation, role=Qt.DisplayRole):
        if orientation == HORIZONTAL and role == DISPLAY_ROLE:
            return self.headers[section]
        return None

    def data(self, index, role=Qt.DisplayRole):
        if role not in (DISPLAY_ROLE, TOOLTIP_ROLE, ALIGNMENT_ROLE):
            return None
        if not index.isValid():
            return None
        row = self.rows[index.row()]
        if role == DISPLAY_ROLE:
            display = self._display_cache.get(index.row())
            if display is None:
                display = (row[0], fmt_bytes(row[1]), str(row[2]), f"{row[3]:.1f}%", row[4])
                if len(self._display_cache) >= 2048:
                    self._display_cache.clear()
                self._display_cache[index.row()] = display
            return display[index.column()]
        if role == TOOLTIP_ROLE:
            return row[4]
        if role == ALIGNMENT_ROLE and index.column() in (1, 2, 3):
            return RIGHT_ALIGNMENT
        return None

    def sort(self, column, order=Qt.AscendingOrder):
        self.sort_column, self.sort_order = column, order
        self.set_rows(self.rows)


class Treemap(QWidget):
    """Small slice-and-dice treemap of the current folder's contents."""

    activated = Signal(str)

    def __init__(self):
        super().__init__()
        self.entries = []
        self.boxes = []
        self._image = None
        self._hovered = None
        self.setMinimumHeight(210)
        self.setMouseTracking(True)
        self.setAttribute(Qt.WA_OpaquePaintEvent)

    def set_entries(self, entries):
        entries = sorted((e for e in entries if e[1] > 0), key=lambda e: e[1], reverse=True)
        self.entries = entries[:23]
        if len(entries) > 23:
            self.entries.append(("Các mục khác", sum(e[1] for e in entries[23:]), ""))
        self.boxes = []
        self._image = None
        self._hovered = None
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        dpr = self.devicePixelRatioF()
        if self._image is None or self._image.devicePixelRatioF() != dpr:
            self._image = QPixmap(round(self.width() * dpr), round(self.height() * dpr))
            self._image.setDevicePixelRatio(dpr)
            self._image.fill(QColor(theme.SURFACE))
            cached = QPainter(self._image)
            cached.setFont(self.font())
            self._draw_map(cached)
            cached.end()
        painter.drawPixmap(0, 0, self._image)

    def resizeEvent(self, event):
        self._image = None
        super().resizeEvent(event)

    def changeEvent(self, event):
        if event.type() in (QEvent.FontChange, QEvent.PaletteChange, QEvent.StyleChange):
            self._image = None
            self.update()
        super().changeEvent(event)

    def _draw_map(self, painter):
        self.boxes = []
        if not self.entries:
            painter.setPen(QColor(theme.TEXT_2))
            painter.drawText(self.rect(), Qt.AlignCenter, "Chưa có dữ liệu hoặc thư mục rỗng")
            return
        remaining = QRectF(self.rect().adjusted(2, 2, -2, -2))
        total = sum(entry[1] for entry in self.entries)
        for i, entry in enumerate(self.entries):
            name, size, path = entry
            ratio = size / total
            box = QRectF(remaining)
            if remaining.width() >= remaining.height():
                box.setWidth(remaining.width() * ratio)
                remaining.setLeft(box.right())
            else:
                box.setHeight(remaining.height() * ratio)
                remaining.setTop(box.bottom())
            total -= size
            self.boxes.append((box, entry))
            painter.fillRect(box.adjusted(1, 1, -1, -1), QColor(theme.SERIES[i % len(theme.SERIES)]))
            if box.width() > 55 and box.height() > 38:
                painter.save()
                painter.setClipRect(box.adjusted(5, 4, -5, -4))
                painter.setPen(QColor("#ffffff"))
                text = painter.fontMetrics().elidedText(name, Qt.ElideMiddle, max(0, int(box.width() - 12)))
                painter.drawText(box.adjusted(6, 6, -6, -6), Qt.AlignLeft | Qt.AlignTop,
                                 f"{text}\n{fmt_bytes(size)}")
                painter.restore()

    def mouseMoveEvent(self, event):
        for i, (box, (name, size, path)) in enumerate(self.boxes):
            if box.contains(event.position()):
                if self._hovered != i:
                    self._hovered = i
                    QToolTip.showText(event.globalPosition().toPoint(), f"{name}\n{fmt_bytes(size)}\n{path}", self)
                return
        self._hovered = None
        QToolTip.hideText()

    def leaveEvent(self, event):
        self._hovered = None
        QToolTip.hideText()
        super().leaveEvent(event)

    def mouseDoubleClickEvent(self, event):
        for box, (_, _, path) in self.boxes:
            if path and box.contains(event.position()):
                self.activated.emit(path)
                return


class StoragePage(Page):
    def __init__(self):
        super().__init__("Phân tích dung lượng", "WizTree đơn giản · Quét thư mục và tìm các mục chiếm nhiều dung lượng")
        self.worker = None
        self.result = None
        self.current = None
        self.folders = {}

        controls = QHBoxLayout()
        self.path = QLineEdit(str(Path.home()))
        self.path.setPlaceholderText("Nhập thư mục hoặc ổ đĩa, ví dụ C:\\")
        self.browse = QPushButton("Chọn thư mục")
        self.scan = QPushButton("Quét", objectName="primary")
        self.stop = QPushButton("Dừng")
        self.stop.setEnabled(False)
        self.browse.clicked.connect(self.choose_directory)
        self.scan.clicked.connect(self.start_scan)
        self.path.returnPressed.connect(self.start_scan)
        self.stop.clicked.connect(self.cancel_scan)
        for widget in (self.path, self.browse, self.scan, self.stop):
            controls.addWidget(widget, 1 if widget is self.path else 0)
        self.layout_.addLayout(controls)

        self.total = StatCard("Dung lượng tệp", "—", "Kích thước logic", theme.BLUE)
        self.files = StatCard("Số tệp", "—", "Trong toàn bộ thư mục đã quét", theme.ORANGE)
        self.directories = StatCard("Thư mục con", "—", "Bao gồm mọi cấp", theme.AQUA)
        self.row(self.total, self.files, self.directories)
        self.status = QLabel("Chọn thư mục hoặc nhập đường dẫn gốc ổ đĩa rồi bấm Quét.", objectName="muted")
        self.status.setWordWrap(True)
        self.add(self.status)
        self.progress = QProgressBar()
        self.progress.setRange(0, 0)
        self.progress.setTextVisible(False)
        self.progress.hide()
        self.add(self.progress)

        self.up = QPushButton("Lên một cấp")
        self.up.setEnabled(False)
        self.up.clicked.connect(self.go_up)
        self.location = QLabel("Chưa quét", objectName="muted")
        self.location.setTextFormat(Qt.PlainText)
        self.location.setWordWrap(True)
        navigation = QHBoxLayout()
        navigation.addWidget(self.up)
        navigation.addWidget(self.location, 1)
        self.layout_.addLayout(navigation)

        self.map = Treemap()
        self.map.activated.connect(self.show_folder)
        self.add(Card("Sơ đồ dung lượng", "Diện tích theo dung lượng · Nhấp đúp để xem thư mục con", self.map))
        self.folder_model = SizeModel(self)
        self.folder_table = self.make_table(self.folder_model)
        self.folder_table.doubleClicked.connect(self.open_folder_row)
        self.folder_card = Card("Thư mục con", "Nhấp đúp một dòng để xem sâu hơn", self.folder_table)
        self.add(self.folder_card)
        self.file_model = SizeModel(self)
        self.file_table = self.make_table(self.file_model)
        self.file_table.doubleClicked.connect(self.open_file_location)
        self.add(Card("Top 50 tệp lớn nhất", "Toàn bộ vùng quét · Nhấp đúp để mở thư mục chứa tệp", self.file_table))
        note = QLabel("Dung lượng là tổng kích thước tệp, có thể khác dung lượng thực chiếm trên đĩa. "
                      "Bỏ qua liên kết/junction; hard link được tính theo từng tên tệp. "
                      "Thư mục không có quyền truy cập có thể làm kết quả chưa đầy đủ.", objectName="muted")
        note.setWordWrap(True)
        self.add(note)

    def make_table(self, model):
        table = QTableView()
        configure_table_scrolling(table)
        table.setModel(model)
        table.setSortingEnabled(True)
        table.sortByColumn(1, Qt.DescendingOrder)
        table.setSelectionBehavior(QAbstractItemView.SelectRows)
        table.setSelectionMode(QAbstractItemView.SingleSelection)
        table.setAlternatingRowColors(True)
        table.setShowGrid(False)
        table.verticalHeader().hide()
        table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        table.horizontalHeader().setSectionResizeMode(4, QHeaderView.Stretch)
        table.setMinimumHeight(240)
        return table

    def choose_directory(self):
        path = QFileDialog.getExistingDirectory(self, "Chọn thư mục hoặc ổ đĩa", self.path.text())
        if path:
            self.path.setText(path)

    def start_scan(self):
        if self.worker is not None:
            return
        path = os.path.abspath(os.path.expanduser(self.path.text().strip())) if self.path.text().strip() else ""
        if not path or not os.path.isdir(path):
            QMessageBox.warning(self, "Phân tích dung lượng", "Hãy chọn đường dẫn thư mục hợp lệ.")
            return
        self.path.setText(path)
        self.set_busy(True)
        self.status.setText("Đang quét… Kết quả sẽ hiển thị khi hoàn tất.")
        self.worker = ScanThread(path, self)
        self.worker.progress.connect(self.on_progress)
        self.worker.completed.connect(self.on_completed)
        self.worker.failed.connect(self.on_failed)
        self.worker.finished.connect(self.on_finished)
        self.worker.start()

    def set_busy(self, busy):
        for widget in (self.path, self.browse, self.scan):
            widget.setEnabled(not busy)
        self.stop.setEnabled(busy)
        self.progress.setVisible(busy)

    def cancel_scan(self):
        if self.worker:
            self.worker.cancel.set()
            self.stop.setEnabled(False)
            self.status.setText("Đang dừng quét…")

    def on_progress(self, files, folders, path):
        if self.worker and not self.worker.cancel.is_set():
            self.status.setText(f"Đang quét: {files:,} tệp · {folders:,} thư mục")
            self.status.setToolTip(path)

    def on_completed(self, result):
        if result is None:
            self.status.setText("Đã dừng quét. Giữ kết quả lần quét trước nếu có.")
            return
        self.result = result
        self.folders = result.folders
        self.total.set(fmt_bytes(result.root.size))
        self.files.set(f"{result.root.files:,}")
        self.directories.set(f"{len(self.folders) - 1:,}")
        self.file_model.set_rows([
            (os.path.basename(path), size, 1, size / result.root.size * 100 if result.root.size else 0, path)
            for size, path in result.largest_files
        ])
        self.show_folder(result.root.path)
        self.status.setText(f"Hoàn tất trong {result.elapsed:.1f}s · {result.errors:,} lỗi truy cập "
                            f"· Bỏ qua {result.skipped_links:,} liên kết/junction. Bấm Quét để cập nhật dữ liệu.")
        self.status.setToolTip(result.root.path)

    def on_failed(self, message):
        self.status.setText(f"Không thể quét: {message}. Giữ kết quả lần quét trước nếu có.")

    def on_finished(self):
        self.worker.deleteLater()
        self.worker = None
        self.set_busy(False)

    def show_folder(self, path):
        folder = self.folders.get(path)
        if folder is None:
            return
        self.current = folder
        self.location.setText(path)
        self.up.setEnabled(folder is not self.result.root)
        self.folder_model.set_rows([
            (os.path.basename(child.path), child.size, child.files,
             child.size / folder.size * 100 if folder.size else 0, child.path)
            for child in folder.children
        ])
        self.folder_card.set_subtitle(f"{len(folder.children):,} thư mục con · Tệp trực tiếp: "
                                     f"{fmt_bytes(folder.direct_size)} · Nhấp đúp để xem sâu hơn")
        entries = [(os.path.basename(child.path), child.size, child.path) for child in folder.children]
        if folder.direct_size:
            entries.append(("Tệp trong thư mục này", folder.direct_size, ""))
        self.map.set_entries(entries)

    def go_up(self):
        if self.current and self.current is not self.result.root:
            self.show_folder(os.path.dirname(self.current.path))

    def open_folder_row(self, index):
        self.show_folder(self.folder_model.rows[index.row()][4])

    def open_file_location(self, index):
        path = os.path.dirname(self.file_model.rows[index.row()][4])
        if not QDesktopServices.openUrl(QUrl.fromLocalFile(path)):
            QMessageBox.warning(self, "Mở thư mục", "Không thể mở thư mục chứa tệp.")

    def shutdown(self):
        if self.worker:
            self.worker.cancel.set()
            self.worker.wait()
```

<a id="source-20"></a>
### 31.22. tests/test_disk_scan.py

| Lớp / hàm / phương thức | Loại | Dòng bắt đầu–kết thúc |
| --- | --- | --- |
| `DiskScanTests` | Lớp | 11–95 |
| `DiskScanTests.test_nested_totals_and_empty_folder` | Hàm/phương thức | 12–26 |
| `DiskScanTests.test_top_files_are_bounded_and_sorted_numerically` | Hàm/phương thức | 28–35 |
| `DiskScanTests.test_cancel_does_not_return_partial_result` | Hàm/phương thức | 37–42 |
| `DiskScanTests.test_missing_root_raises` | Hàm/phương thức | 44–47 |
| `DiskScanTests.test_unreadable_subfolder_is_reported` | Hàm/phương thức | 49–65 |
| `DiskScanTests.test_unreadable_subfolder_is_reported.scandir` | Hàm/phương thức | 57–60 |
| `DiskScanTests.test_windows_junction_is_skipped` | Hàm/phương thức | 67–95 |
| `DiskScanTests.test_windows_junction_is_skipped.ReparseEntry` | Lớp | 74–79 |
| `DiskScanTests.test_windows_junction_is_skipped.ReparseEntry.stat` | Hàm/phương thức | 75–79 |
| `DiskScanTests.test_windows_junction_is_skipped.ReparseEntry.stat.Info` | Lớp | 76–78 |
| `DiskScanTests.test_windows_junction_is_skipped.Entries` | Lớp | 81–86 |
| `DiskScanTests.test_windows_junction_is_skipped.Entries.__enter__` | Hàm/phương thức | 82–83 |
| `DiskScanTests.test_windows_junction_is_skipped.Entries.__exit__` | Hàm/phương thức | 85–86 |
| `DiskScanTests.test_windows_junction_is_skipped.scandir` | Hàm/phương thức | 88–89 |

**Mã nguồn nguyên bản (99 dòng):**

```python
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
import unittest
from unittest.mock import patch

from app.disk_scan import ScanCancelled, scan_directory


class DiskScanTests(unittest.TestCase):
    def test_nested_totals_and_empty_folder(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "nested" / "empty").mkdir(parents=True)
            (root / "direct.bin").write_bytes(b"x" * 7)
            (root / "nested" / "child.bin").write_bytes(b"x" * 13)
            result = scan_directory(directory, Event())
            self.assertEqual((result.root.size, result.root.files, result.root.direct_size), (20, 2, 7))
            child = result.root.children[0]
            self.assertIs(result.folders[str(root / "nested")], child)
            self.assertEqual(len(result.folders), 3)
            self.assertEqual((child.size, child.files), (13, 1))
            self.assertEqual(child.children[0].size, 0)
            self.assertEqual(result.largest_files[0][0], 13)
            self.assertEqual(result.errors, 0)

    def test_top_files_are_bounded_and_sorted_numerically(self):
        with TemporaryDirectory() as directory:
            for size in range(65):
                (Path(directory) / f"{size}.bin").write_bytes(b"x" * size)
            result = scan_directory(directory, Event())
            self.assertEqual(result.root.files, 65)
            self.assertEqual(result.root.size, sum(range(65)))
            self.assertEqual([size for size, _ in result.largest_files], list(range(64, 14, -1)))

    def test_cancel_does_not_return_partial_result(self):
        with TemporaryDirectory() as directory:
            cancel = Event()
            cancel.set()
            with self.assertRaises(ScanCancelled):
                scan_directory(directory, cancel)

    def test_missing_root_raises(self):
        with TemporaryDirectory() as directory:
            with self.assertRaises(FileNotFoundError):
                scan_directory(str(Path(directory) / "missing"), Event())

    def test_unreadable_subfolder_is_reported(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            blocked = root / "blocked"
            blocked.mkdir()
            (root / "readable.bin").write_bytes(b"abc")
            original_scandir = os.scandir

            def scandir(path):
                if os.fspath(path) == str(blocked):
                    raise PermissionError("Access denied")
                return original_scandir(path)

            with patch("app.disk_scan.os.scandir", side_effect=scandir):
                result = scan_directory(directory, Event())
            self.assertEqual(result.errors, 1)
            self.assertEqual((result.root.size, result.root.files), (3, 1))

    def test_windows_junction_is_skipped(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "junction").mkdir()
            (root / "junction" / "outside.bin").write_bytes(b"not counted")
            original_scandir = os.scandir

            class ReparseEntry:
                def stat(self, **kwargs):
                    class Info:
                        st_mode = 0
                        st_file_attributes = 0x400
                    return Info()

            class Entries:
                def __enter__(self):
                    return iter([ReparseEntry()])

                def __exit__(self, *args):
                    pass

            def scandir(path):
                return Entries() if path == directory else original_scandir(path)

            with patch("app.disk_scan.os.scandir", side_effect=scandir):
                result = scan_directory(directory, Event())
            self.assertEqual(result.skipped_links, 1)
            self.assertEqual(result.root.size, 0)
            self.assertEqual(result.root.children, [])


if __name__ == "__main__":
    unittest.main()
```

<a id="source-21"></a>
### 31.23. tests/test_process_sampler.py

| Lớp / hàm / phương thức | Loại | Dòng bắt đầu–kết thúc |
| --- | --- | --- |
| `ProcessSamplerTests` | Lớp | 11–53 |
| `ProcessSamplerTests.test_sample_retains_process_metrics` | Hàm/phương thức | 12–21 |
| `ProcessSamplerTests.test_disappearing_process_is_skipped` | Hàm/phương thức | 23–28 |
| `ProcessSamplerTests.test_poll_returns_latest_without_blocking` | Hàm/phương thức | 30–36 |
| `ProcessSamplerTests.test_stop_cleans_up_owned_worker` | Hàm/phương thức | 38–53 |

**Mã nguồn nguyên bản (57 dòng):**

```python
from queue import Queue
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import psutil

from app.process_sampler import ProcessSampler, sample_processes


class ProcessSamplerTests(unittest.TestCase):
    def test_sample_retains_process_metrics(self):
        proc = Mock()
        proc.info = dict(pid=42, name="demo", username="PC\\user", status="running",
                         num_threads=3, memory_info=SimpleNamespace(rss=2048),
                         memory_percent=1.234, create_time=100)
        proc.cpu_percent.return_value = 14
        with patch("app.process_sampler.psutil.process_iter", return_value=[proc]):
            rows = sample_processes(2)
        self.assertEqual(rows, [dict(pid=42, name="demo", user="user", status="running",
                                     threads=3, cpu=7, mem=1.23, rss=2048, started=100)])

    def test_disappearing_process_is_skipped(self):
        proc = Mock()
        proc.info = dict(pid=42, name="demo", username="user", status="running", num_threads=1)
        proc.cpu_percent.side_effect = psutil.NoSuchProcess(42)
        with patch("app.process_sampler.psutil.process_iter", return_value=[proc]):
            self.assertEqual(sample_processes(2), [])

    def test_poll_returns_latest_without_blocking(self):
        sampler = ProcessSampler(2)
        sampler.output = Queue()
        sampler.output.put([{"pid": 1}])
        sampler.output.put([{"pid": 2}])
        self.assertEqual(sampler.poll(), [{"pid": 2}])
        self.assertIsNone(sampler.poll())

    def test_stop_cleans_up_owned_worker(self):
        context = Mock()
        process = context.Process.return_value
        process.is_alive.side_effect = [True, False]
        sampler = ProcessSampler(2)
        with patch("app.process_sampler.multiprocessing.get_context", return_value=context):
            sampler.start()
            sampler.start()
        process.start.assert_called_once()
        sampler.stop()
        context.Event.return_value.set.assert_called_once()
        process.terminate.assert_called_once()
        process.close.assert_called_once()
        context.Queue.return_value.close.assert_called_once()
        self.assertIsNone(sampler.process)
        sampler.stop()


if __name__ == "__main__":
    unittest.main()
```

<a id="source-22"></a>
### 31.24. tests/test_ui_updates.py

| Lớp / hàm / phương thức | Loại | Dòng bắt đầu–kết thúc |
| --- | --- | --- |
| `UiUpdateTests` | Lớp | 19–135 |
| `UiUpdateTests.setUpClass` | Hàm/phương thức | 20–22 |
| `UiUpdateTests.test_hidden_chart_keeps_history_without_rendering` | Hàm/phương thức | 24–42 |
| `UiUpdateTests.test_hidden_process_table_refreshes_on_show` | Hàm/phương thức | 44–57 |
| `UiUpdateTests.test_network_peak_is_retained_while_hidden` | Hàm/phương thức | 59–65 |
| `UiUpdateTests.test_reopening_chart_does_not_rebuild_unchanged_series` | Hàm/phương thức | 67–80 |
| `UiUpdateTests.test_size_model_cache_preserves_numeric_sort_and_refresh` | Hàm/phương thức | 82–91 |
| `UiUpdateTests.test_treemap_reuses_image_until_contents_change` | Hàm/phương thức | 93–108 |
| `UiUpdateTests.test_wheel_animation_accumulates_and_stops_at_edge` | Hàm/phương thức | 110–135 |
| `UiUpdateTests.test_wheel_animation_accumulates_and_stops_at_edge.wheel` | Hàm/phương thức | 120–122 |

**Mã nguồn nguyên bản (139 dòng):**

```python
import os
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QWheelEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QScrollArea, QWidget

from app.charts import RealtimeChart
from app.pages.live import NetworkPage
from app.pages.processes import ProcessesPage
from app.pages.storage import SizeModel, Treemap
from app.widgets import SmoothWheelScroller


class UiUpdateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_hidden_chart_keeps_history_without_rendering(self):
        chart = RealtimeChart([("CPU", "#338ced")], window=60)
        try:
            with patch.object(chart, "set_data", wraps=chart.set_data) as render:
                for ts in range(70):
                    chart.push(ts, [ts])
                render.assert_not_called()
                self.assertEqual(chart.buffer[-1], (69, [69]))
                self.assertGreaterEqual(chart.buffer[0][0], 8)
                chart.show()
                self.app.processEvents()
                self.assertTrue(render.called)
                self.assertEqual(chart.columns[0][-1], 69)
                count = len(chart.buffer)
                chart.push(69, [70])
                self.assertEqual(len(chart.buffer), count)
                self.assertEqual(chart.columns[0][-1], 70)
        finally:
            chart.close()

    def test_hidden_process_table_refreshes_on_show(self):
        page = ProcessesPage({})
        proc = dict(pid=123, name="demo", cpu=2, mem=1, rss=1024,
                    threads=1, status="running", user="test", started=0)
        try:
            with patch.object(page.model, "set_rows", wraps=page.model.set_rows) as refresh:
                page.receive_sample({"processes": [proc]})
                refresh.assert_not_called()
                page.show()
                self.app.processEvents()
                self.assertEqual(page.model.rows, [proc])
                refresh.assert_called_once()
        finally:
            page.close()

    def test_network_peak_is_retained_while_hidden(self):
        page = NetworkPage({})
        page.receive_sample({"ts": 1, "net_down": 500, "net_up": 10})
        page.receive_sample({"ts": 2, "net_down": 50, "net_up": 10})
        self.assertEqual(page.peak, 500)
        self.assertEqual(len(page.line.buffer), 2)
        page.close()

    def test_reopening_chart_does_not_rebuild_unchanged_series(self):
        chart = RealtimeChart([("CPU", "#338ced")])
        try:
            chart.push(10, [25])
            with patch.object(chart, "set_data", wraps=chart.set_data) as render:
                chart.show()
                self.app.processEvents()
                chart.hide()
                chart.show()
                chart.push(10, [25])
                self.app.processEvents()
                render.assert_called_once()
        finally:
            chart.close()

    def test_size_model_cache_preserves_numeric_sort_and_refresh(self):
        model = SizeModel()
        model.set_rows([("A", 100, 1, 50, "A"), ("B", 20, 2, 10, "B")])
        self.assertEqual(model.data(model.index(0, 1)), "100 B")
        model.sort(1, Qt.AscendingOrder)
        self.assertEqual(model.data(model.index(0, 0)), "B")
        self.assertEqual(model.data(model.index(0, 1)), "20 B")
        model.set_rows([("C", 42, 3, 100, "C")])
        self.assertEqual(model.data(model.index(0, 1)), "42 B")
        self.assertIsNone(model.data(model.index(0, 1), Qt.BackgroundRole))

    def test_treemap_reuses_image_until_contents_change(self):
        chart = Treemap()
        try:
            chart.set_entries([("A", 100, "A"), ("B", 50, "B")])
            chart.show()
            self.app.processEvents()
            with patch.object(chart, "_draw_map", wraps=chart._draw_map) as draw:
                chart.repaint()
                self.app.processEvents()
                draw.assert_not_called()
                chart.set_entries([("C", 20, "C")])
                self.app.processEvents()
                draw.assert_called_once()
                self.assertEqual(chart.boxes[0][1][0], "C")
        finally:
            chart.close()

    def test_wheel_animation_accumulates_and_stops_at_edge(self):
        area = QScrollArea()
        inner = QWidget()
        inner.setFixedSize(300, 2000)
        area.setWidget(inner)
        area.resize(400, 300)
        scroller = SmoothWheelScroller(area)
        area.show()
        self.app.processEvents()

        def wheel(pixel=QPoint(), angle=QPoint(0, -120)):
            return QWheelEvent(QPointF(30, 30), QPointF(30, 30), pixel, angle,
                               Qt.NoButton, Qt.NoModifier, Qt.ScrollUpdate, False)

        try:
            self.app.sendEvent(area.viewport(), wheel())
            self.app.sendEvent(area.viewport(), wheel())
            self.assertEqual(scroller.target, 192)
            QTest.qWait(200)
            bar = area.verticalScrollBar()
            self.assertEqual(bar.value(), 192)
            self.assertFalse(scroller.eventFilter(area.viewport(), wheel(QPoint(0, -10), QPoint())))
            bar.setValue(bar.maximum())
            self.assertFalse(scroller.eventFilter(area.viewport(), wheel()))
        finally:
            area.close()


if __name__ == "__main__":
    unittest.main()
```
