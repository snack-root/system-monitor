import copy

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox, QFormLayout, QGridLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit, QPushButton, QSpinBox, QWidget,
)

from ..alerts import METRIC_NAMES
from ..config import save_config
from ..database import Database
from ..widgets import Page, run_async


def spin(lo, hi, value, suffix=""):
    s = QSpinBox()
    s.setRange(lo, hi)
    s.setValue(int(value))
    s.setSuffix(suffix)
    s.setButtonSymbols(QSpinBox.NoButtons)
    return s


class SettingsPage(Page):
    applied = Signal(dict)

    def __init__(self, cfg):
        super().__init__("Cài đặt", "Kết nối MySQL, chu kỳ thu thập và ngưỡng cảnh báo")
        self.cfg = copy.deepcopy(cfg)
        db = self.cfg["database"]

        box = QGroupBox("Cơ sở dữ liệu MySQL")
        form = QFormLayout(box)
        form.setHorizontalSpacing(18)
        form.setVerticalSpacing(10)
        self.enabled = QCheckBox("Ghi dữ liệu vào MySQL")
        self.enabled.setChecked(db["enabled"])
        self.host = QLineEdit(db["host"])
        self.port = spin(1, 65535, db["port"])
        self.user = QLineEdit(db["user"])
        self.password = QLineEdit(db["password"])
        self.password.setEchoMode(QLineEdit.Password)
        self.dbname = QLineEdit(db["database"])
        form.addRow("", self.enabled)
        form.addRow("Máy chủ", self.host)
        form.addRow("Cổng", self.port)
        form.addRow("Tài khoản", self.user)
        form.addRow("Mật khẩu", self.password)
        form.addRow("Database", self.dbname)
        test_row = QHBoxLayout()
        self.test_btn = QPushButton("Kiểm tra kết nối")
        self.test_btn.clicked.connect(self.test)
        self.test_result = QLabel("", objectName="muted")
        self.test_result.setWordWrap(True)
        test_row.addWidget(self.test_btn)
        test_row.addWidget(self.test_result, 1)
        form.addRow("", test_row)

        mon = QGroupBox("Thu thập dữ liệu")
        mform = QFormLayout(mon)
        mform.setHorizontalSpacing(18)
        mform.setVerticalSpacing(10)
        self.sample = spin(250, 10000, self.cfg["sample_interval_ms"], " ms")
        self.sample.setSingleStep(250)
        self.log = spin(1, 3600, self.cfg["log_interval_s"], " giây")
        self.retention = spin(1, 3650, self.cfg["retention_days"], " ngày")
        self.sustain = spin(1, 60, self.cfg["alert_sustain"], " mẫu liên tiếp")
        self.cooldown = spin(10, 86400, self.cfg["alert_cooldown_s"], " giây")
        mform.addRow("Chu kỳ lấy mẫu", self.sample)
        mform.addRow("Chu kỳ ghi MySQL", self.log)
        mform.addRow("Giữ dữ liệu", self.retention)
        mform.addRow("Cảnh báo khi vượt", self.sustain)
        mform.addRow("Nhắc lại sau", self.cooldown)

        th = QGroupBox("Ngưỡng cảnh báo (%)")
        grid = QGridLayout(th)
        grid.setHorizontalSpacing(18)
        grid.setVerticalSpacing(10)
        grid.addWidget(QLabel("▲ Cảnh báo", objectName="muted"), 0, 1)
        grid.addWidget(QLabel("■ Nguy hiểm", objectName="muted"), 0, 2)
        self.th = {}
        for r, (key, name) in enumerate(METRIC_NAMES.items(), start=1):
            warn, crit = self.cfg["thresholds"][key]
            w, c = spin(1, 100, warn, " %"), spin(1, 100, crit, " %")
            grid.addWidget(QLabel(name), r, 0)
            grid.addWidget(w, r, 1)
            grid.addWidget(c, r, 2)
            self.th[key] = (w, c)

        top = QWidget()
        lay = QHBoxLayout(top)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(14)
        lay.addWidget(box, 1)
        right = QWidget()
        rl = QGridLayout(right)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.addWidget(mon, 0, 0)
        rl.addWidget(th, 1, 0)
        lay.addWidget(right, 1)
        self.add(top)

        actions = QHBoxLayout()
        self.saved = QLabel("", objectName="muted")
        save = QPushButton("Lưu và áp dụng", objectName="primary")
        save.clicked.connect(self.save)
        actions.addWidget(self.saved, 1)
        actions.addWidget(save)
        self.layout_.addLayout(actions)
        self.finish()

    def collect(self):
        cfg = copy.deepcopy(self.cfg)
        cfg["database"].update({
            "enabled": self.enabled.isChecked(), "host": self.host.text().strip(), "port": self.port.value(),
            "user": self.user.text().strip(), "password": self.password.text(), "database": self.dbname.text().strip(),
        })
        cfg["sample_interval_ms"] = self.sample.value()
        cfg["log_interval_s"] = self.log.value()
        cfg["retention_days"] = self.retention.value()
        cfg["alert_sustain"] = self.sustain.value()
        cfg["alert_cooldown_s"] = self.cooldown.value()
        cfg["thresholds"] = {k: sorted([w.value(), c.value()]) for k, (w, c) in self.th.items()}
        return cfg

    def test(self):
        db = Database(self.collect()["database"])
        self.test_btn.setEnabled(False)
        self.test_result.setText("Đang kết nối…")

        def done(version):
            self.test_btn.setEnabled(True)
            self.test_result.setText(f"● Kết nối thành công · MySQL {version}")

        def fail(err):
            self.test_btn.setEnabled(True)
            self.test_result.setText(f"■ Thất bại: {err}")

        run_async(db.test, done, fail)

    def save(self):
        self.cfg = self.collect()
        save_config(self.cfg)
        self.saved.setText("Đã lưu cấu hình")
        self.applied.emit(copy.deepcopy(self.cfg))
