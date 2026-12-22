"""Hutan Kampus Visitor Counter - titik masuk aplikasi."""
import os
import sys

# Mode --windowed (PyInstaller) membuat stdout/stderr = None; beberapa library akan error.
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w")

from PySide6.QtWidgets import QApplication  # noqa: E402

from core.config import app_dir  # noqa: E402
from ui import theme  # noqa: E402
from ui.main_window import MainWindow  # noqa: E402


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("SI-PANESA - Hutan Kampus Visitor Counter")
    theme.load_fonts(app_dir() / "assets")       # Outfit, Plus Jakarta Sans, DM Mono (assets/fonts)
    app.setFont(theme.base_font())
    win = MainWindow()
    win.showMaximized()                           # memenuhi layar (mis. 1920x1080) tanpa rongga kiri/kanan
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
