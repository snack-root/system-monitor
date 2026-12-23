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
