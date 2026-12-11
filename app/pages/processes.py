from collections import Counter
from datetime import datetime

import psutil
from PySide6.QtCore import QAbstractTableModel, QModelIndex, QSortFilterProxyModel, Qt
from PySide6.QtWidgets import QAbstractItemView, QHeaderView, QLineEdit, QMessageBox, QPushButton, QTableView

from .. import theme
from ..charts import BarChart, DonutChart
from ..theme import fmt_bytes
from ..widgets import Card, Page

COLUMNS = [("PID", "pid"), ("Tên", "name"), ("CPU %", "cpu"), ("RAM %", "mem"), ("Bộ nhớ", "rss"),
           ("Luồng", "threads"), ("Trạng thái", "status"), ("Người dùng", "user"), ("Bắt đầu", "started")]


class ProcessModel(QAbstractTableModel):
    def __init__(self):
        super().__init__()
        self.rows = []

    def set_rows(self, rows):
        self.beginResetModel()
        self.rows = rows
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        return len(self.rows)

    def columnCount(self, parent=QModelIndex()):
        return len(COLUMNS)

    def headerData(self, section, orientation, role=Qt.DisplayRole):
        if role == Qt.DisplayRole and orientation == Qt.Horizontal:
            return COLUMNS[section][0]
        return None

    def data(self, index, role=Qt.DisplayRole):
        row = self.rows[index.row()]
        key = COLUMNS[index.column()][1]
        value = row[key]
        if role == Qt.DisplayRole:
            if key == "rss":
                return fmt_bytes(value)
            if key in ("cpu", "mem"):
                return f"{value:.1f}"
            if key == "started":
                return datetime.fromtimestamp(value).strftime("%d/%m %H:%M") if value else ""
            return str(value)
        if role == Qt.UserRole:
            return value
        if role == Qt.TextAlignmentRole and key in ("pid", "cpu", "mem", "rss", "threads"):
            return int(Qt.AlignRight | Qt.AlignVCenter)
        return None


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
