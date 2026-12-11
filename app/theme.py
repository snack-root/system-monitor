SURFACE = "#191919"
PAGE = "#0b0b0b"
PANEL = "#141414"
BORDER = "#2a2a2a"
GRID = "#303030"
AXIS = "#474747"
TRACK = "#2b2b2b"
TEXT = "#efefef"
TEXT_2 = "#9c9c9c"

SERIES = ["#338ced", "#e76624", "#00a888", "#d28e05", "#e24d8b", "#0aac23", "#9887ef", "#eb6263"]
BLUE, ORANGE, AQUA, YELLOW, MAGENTA, GREEN, VIOLET, RED = SERIES

GOOD = "#0aac23"
WARNING = "#fbb315"
CRITICAL = "#dc3c3d"

STATUS = {
    "ok": (GOOD, "●", "Bình thường"),
    "warning": (WARNING, "▲", "Cảnh báo"),
    "critical": (CRITICAL, "■", "Nguy hiểm"),
}

FONT = "Segoe UI"

QSS = f"""
* {{ font-family: "{FONT}"; font-size: 10pt; color: {TEXT}; }}
QMainWindow, QWidget#root {{ background: {PAGE}; }}
QWidget#page {{ background: {PAGE}; }}
QScrollArea, QScrollArea > QWidget > QWidget {{ background: {PAGE}; border: none; }}
QListWidget#nav {{
    background: {PANEL}; border: none; border-right: 1px solid {BORDER};
    padding: 8px 6px; outline: 0;
}}
QListWidget#nav::item {{ padding: 10px 14px; border-radius: 8px; color: {TEXT_2}; margin: 2px 0; }}
QListWidget#nav::item:hover {{ background: #1f1f1f; color: {TEXT}; }}
QListWidget#nav::item:selected {{ background: #1d2a3a; color: {TEXT}; }}
QLabel#brand {{ font-size: 14pt; font-weight: 600; padding: 18px 18px 6px 18px; background: {PANEL}; }}
QLabel#brandSub {{ color: {TEXT_2}; padding: 0 18px 12px 18px; background: {PANEL}; font-size: 9pt; }}
QLabel#title {{ font-size: 17pt; font-weight: 600; }}
QLabel#subtitle {{ color: {TEXT_2}; }}
QLabel#muted {{ color: {TEXT_2}; }}
QFrame#card {{ background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 12px; }}
QLabel#cardTitle {{ color: {TEXT_2}; font-size: 9pt; background: transparent; }}
QLabel#cardValue {{ font-size: 18pt; font-weight: 600; background: transparent; }}
QLabel#cardHint {{ color: {TEXT_2}; font-size: 9pt; background: transparent; }}
QLabel#chartTitle {{ font-size: 11pt; font-weight: 600; background: transparent; }}
QLabel#chartSub {{ color: {TEXT_2}; font-size: 9pt; background: transparent; }}
QPushButton {{
    background: #232323; border: 1px solid {BORDER}; border-radius: 8px; padding: 7px 14px;
}}
QPushButton:hover {{ background: #2c2c2c; }}
QPushButton:pressed {{ background: #1b1b1b; }}
QPushButton#primary {{ background: #1b64be; border-color: #2370cd; }}
QPushButton#primary:hover {{ background: #2370cd; }}
QPushButton#danger {{ background: #5a1c1c; border-color: #7a2626; }}
QPushButton#danger:hover {{ background: #7a2626; }}
QPushButton:checked {{ background: #1d2a3a; border-color: #2370cd; }}
QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {{
    background: #1f1f1f; border: 1px solid {BORDER}; border-radius: 8px; padding: 6px 8px;
    selection-background-color: #1b64be;
}}
QLineEdit:focus, QSpinBox:focus, QComboBox:focus {{ border-color: #2370cd; }}
QComboBox QAbstractItemView {{ background: #1f1f1f; border: 1px solid {BORDER}; selection-background-color: #1d2a3a; }}
QCheckBox::indicator {{ width: 16px; height: 16px; }}
QTableView {{
    background: {SURFACE}; alternate-background-color: #1d1d1d; border: 1px solid {BORDER};
    border-radius: 10px; gridline-color: {BORDER}; selection-background-color: #1d2a3a;
}}
QHeaderView::section {{
    background: #202020; color: {TEXT_2}; border: none; border-bottom: 1px solid {BORDER};
    padding: 6px 8px; font-weight: 600;
}}
QTableCornerButton::section {{ background: #202020; border: none; }}
QGroupBox {{
    background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 12px; margin-top: 14px; padding: 16px 12px 12px 12px;
}}
QGroupBox::title {{ subcontrol-origin: margin; left: 14px; padding: 0 4px; color: {TEXT_2}; }}
QStatusBar {{ background: {PANEL}; border-top: 1px solid {BORDER}; color: {TEXT_2}; }}
QStatusBar QLabel {{ color: {TEXT_2}; padding: 0 8px; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 0; }}
QScrollBar::handle:vertical {{ background: #333; border-radius: 5px; min-height: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; }}
QScrollBar::handle:horizontal {{ background: #333; border-radius: 5px; min-width: 30px; }}
QToolTip {{ background: #262626; color: {TEXT}; border: 1px solid #3a3a3a; padding: 6px; border-radius: 6px; }}
QProgressBar {{ background: {TRACK}; border: none; border-radius: 4px; height: 8px; text-align: center; }}
QProgressBar::chunk {{ border-radius: 4px; background: {BLUE}; }}
"""


def fmt_bytes(value, suffix=""):
    value = float(value or 0)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if abs(value) < 1024 or unit == "TB":
            return f"{value:.0f} {unit}{suffix}" if unit == "B" else f"{value:.1f} {unit}{suffix}"
        value /= 1024


def fmt_rate(value):
    return fmt_bytes(value, "/s")


def fmt_duration(seconds):
    seconds = int(seconds)
    d, rem = divmod(seconds, 86400)
    h, rem = divmod(rem, 3600)
    m, _ = divmod(rem, 60)
    return f"{d}n {h:02d}g {m:02d}p" if d else f"{h:02d}g {m:02d}p"


def level_for(value, thresholds):
    warn, crit = thresholds
    if value >= crit:
        return "critical"
    if value >= warn:
        return "warning"
    return "ok"


def rate_scale(max_value):
    for unit, div in (("B/s", 1), ("KB/s", 1024), ("MB/s", 1024 ** 2), ("GB/s", 1024 ** 3)):
        if max_value < div * 1024 or unit == "GB/s":
            return unit, div
