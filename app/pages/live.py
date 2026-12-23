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
