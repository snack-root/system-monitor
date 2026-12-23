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
