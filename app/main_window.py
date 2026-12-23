import copy
from datetime import datetime
from pathlib import Path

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
    asset = Path(__file__).with_name("assets") / "system-monitor.svg"
    if asset.exists():
        return QIcon(str(asset))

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
