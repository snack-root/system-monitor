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
