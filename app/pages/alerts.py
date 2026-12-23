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
