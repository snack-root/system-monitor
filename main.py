import sys


def main():
    # Spawned process samplers do not need to import or initialize Qt widgets.
    from PySide6.QtGui import QColor, QPalette
    from PySide6.QtWidgets import QApplication

    from app.config import CONFIG_PATH, load_config, save_config
    from app.main_window import MainWindow, app_icon
    from app.theme import QSS

    app = QApplication(sys.argv)
    app.setApplicationName("System Monitor")
    app.setStyle("Fusion")
    pal = app.palette()
    pal.setColor(QPalette.Highlight, QColor("#2370cd"))
    pal.setColor(QPalette.Window, QColor("#0b0b0b"))
    pal.setColor(QPalette.Base, QColor("#1f1f1f"))
    pal.setColor(QPalette.Button, QColor("#232323"))
    pal.setColor(QPalette.WindowText, QColor("#efefef"))
    pal.setColor(QPalette.Text, QColor("#efefef"))
    pal.setColor(QPalette.ButtonText, QColor("#efefef"))
    app.setPalette(pal)
    app.setStyleSheet(QSS)
    app.setWindowIcon(app_icon())
    cfg = load_config()
    if not CONFIG_PATH.exists():
        save_config(cfg)
    window = MainWindow(cfg)
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    from multiprocessing import freeze_support

    freeze_support()
    main()
