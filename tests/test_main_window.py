"""GUI regression tests (run headless with Qt's offscreen platform)."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

import pump_curves.ui  # noqa: E402,F401
from pump_curves.ui.curve_dialog import CurveDialog  # noqa: E402
from pump_curves.ui.main_window import MainWindow  # noqa: E402


@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def window(qapp, monkeypatch):
    monkeypatch.setattr(CurveDialog, "exec", lambda self: True)  # auto-accept dialogs
    w = MainWindow()
    w.show()
    yield w
    w.dirty = False
    w.close()


def _add_point_by_click(window, q, h, x):
    for edit, text in ((window.q_edit, q), (window.h_edit, h), (window.x_edit, x)):
        edit.setText(text)
    QTest.mouseClick(window.add_point_btn, Qt.LeftButton)


def test_add_point_in_first_curve_of_new_project(window):
    window.dirty = False
    window.new_project()
    assert not window.add_point_btn.isEnabled()

    window.add_curve()
    assert window.add_point_btn.isEnabled()
    _add_point_by_click(window, "5", "40", "4")
    assert len(window.current_curve().points) == 1
    assert window.table.rowCount() == 1


def test_add_point_after_deleting_all_curves(window, monkeypatch):
    from PySide6.QtWidgets import QMessageBox

    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.Yes)
    window.delete_curve()
    assert window.project.curves == []
    window.add_curve()
    _add_point_by_click(window, "5", "40", "4")
    assert len(window.current_curve().points) == 1


def test_add_point_to_seeded_curve(window):
    before = len(window.current_curve().points)
    _add_point_by_click(window, "7,5", "42", "5")
    assert len(window.current_curve().points) == before + 1
