"""Qt user interface."""

import os

# Make pyqtgraph use PySide6 even if another Qt binding happens to be installed.
os.environ.setdefault("PYQTGRAPH_QT_LIB", "PySide6")
