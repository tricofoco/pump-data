"""Application entry point."""

from __future__ import annotations

import sys

import pump_curves.ui  # noqa: F401  (selects the Qt binding for pyqtgraph)
from pump_curves import APP_NAME, __version__


def main(argv: list[str] | None = None) -> int:
    import pyqtgraph as pg
    from PySide6.QtWidgets import QApplication

    from pump_curves.ui.main_window import MainWindow

    app = QApplication(sys.argv if argv is None else argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(__version__)
    pg.setConfigOptions(antialias=True)

    window = MainWindow()
    window.show()
    return app.exec()
