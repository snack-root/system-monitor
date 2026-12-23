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
