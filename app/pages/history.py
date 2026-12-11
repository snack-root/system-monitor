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
