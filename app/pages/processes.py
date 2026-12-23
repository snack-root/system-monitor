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
