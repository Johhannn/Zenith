"""
ZenithPlayer — Entry point.
SRS Section 3.1: Three-layer architecture (UI → Controller → Engine).
SRS FR-002: Accepts CLI argument for file path.
"""
import sys
import os
from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import Qt
from ui.main_window import MainWindow


def main():
    # Enable High-DPI scaling (SRS NFR-018)
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )

    app = QApplication(sys.argv)
    app.setApplicationName("ZenithPlayer")
    app.setOrganizationName("ZenithPlayer")

    # Load default theme (SRS Section 6.10, 6.11)
    theme_path = os.path.join(os.path.dirname(__file__), "themes", "default.qss")
    if os.path.exists(theme_path):
        with open(theme_path, "r") as f:
            app.setStyleSheet(f.read())

    # CLI argument support (SRS FR-002)
    media_path = None
    if len(sys.argv) > 1:
        candidate = sys.argv[1]
        if os.path.isfile(candidate):
            media_path = candidate

    # Auto-load test video if no CLI argument and test_video.mp4 exists
    if media_path is None:
        test_video = os.path.join(os.path.dirname(__file__), "test_video.mp4")
        if os.path.exists(test_video):
            media_path = test_video

    window = MainWindow(media_path)
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()