"""Application entry point."""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import QCoreApplication, Qt
from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtWidgets import QApplication

from . import APP_NAME, __version__
from .ui.context import AppContext
from .ui.main_window import MainWindow
from .ui.theme import stylesheet

ASSET_FONTS = Path(__file__).parent / "assets" / "fonts"


def load_fonts() -> None:
    """Register the bundled Persian font so the UI looks the same everywhere."""
    if not ASSET_FONTS.exists():
        return
    for font_path in ASSET_FONTS.glob("*.ttf"):
        QFontDatabase.addApplicationFont(str(font_path))


def create_app(argv: list[str] | None = None) -> tuple[QApplication, MainWindow]:
    """Build the Qt application and the main window."""
    # Qt WebEngine needs this attribute before the application object exists.
    QCoreApplication.setAttribute(Qt.AA_ShareOpenGLContexts)
    app = QApplication(argv if argv is not None else sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(__version__)
    app.setLayoutDirection(Qt.RightToLeft)

    load_fonts()
    font = QFont("Vazirmatn")
    font.setPointSize(10)
    app.setFont(font)
    app.setStyleSheet(stylesheet())

    ctx = AppContext()
    window = MainWindow(ctx)
    return app, window


def main(argv: list[str] | None = None) -> int:
    free_argv = argv if argv is not None else sys.argv
    if "--version" in free_argv:
        print(f"{APP_NAME} {__version__}")
        return 0
    app, window = create_app(free_argv)
    window.show()
    return app.exec()
