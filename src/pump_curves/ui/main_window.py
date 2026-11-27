"""Main application window."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QAction, QActionGroup, QBrush, QColor, QIcon, QKeySequence, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QToolBar,
    QVBoxLayout,
    QWidget,
)

from pump_curves import APP_NAME, __version__
from pump_curves.efficiency import pump_efficiency
from pump_curves.models import Curve, DataPoint, DriveSetup, MeasurementMode, Project
from pump_curves.project_io import load_project, save_project
from pump_curves.ui.curve_dialog import CurveDialog
from pump_curves.ui.formatting import fmt, parse_number
from pump_curves.ui.plots import PlotPanel
from pump_curves.units import UNIT_SYSTEMS, UnitSystem

DEFAULT_COLORS = [
    "#e6194B", "#3cb44b", "#4363d8", "#f58231", "#911eb4",
    "#42d4f4", "#f032e6", "#bfef45", "#fabed4", "#469990",
]  # fmt: skip

COL_Q, COL_H, COL_X, COL_ETA = range(4)


def _swatch(color: str) -> QIcon:
    pix = QPixmap(14, 14)
    pix.fill(QColor(color))
    return QIcon(pix)


def _section_title(text: str) -> QLabel:
    label = QLabel(text)
    font = label.font()
    font.setBold(True)
    font.setPointSizeF(font.pointSizeF() + 1)
    label.setFont(font)
    return label


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.project = Project()
        self.file_path: Path | None = None
        self.dirty = False
        self._refreshing = False

        self.resize(1280, 800)
        self.setMinimumSize(960, 600)
        self._build_actions()
        self._build_toolbar()
        self._build_menus()
        self._build_body()
        self.statusBar()

        self._seed_example()
        self._set_unit_checked()
        self._refresh_curve_list()
        self._select_curve(0)
        self._update_title()

    # ================================================================== #
    # Construction
    # ================================================================== #
    def _action(self, text, slot, shortcut=None, tip=None) -> QAction:
        action = QAction(text, self)
        action.triggered.connect(slot)
        if shortcut:
            action.setShortcut(QKeySequence(shortcut))
        if tip:
            action.setStatusTip(tip)
        return action

    def _build_actions(self) -> None:
        self.act_new = self._action("New project", self.new_project, QKeySequence.New)
        self.act_open = self._action("Open…", self.open_project, QKeySequence.Open)
        self.act_save = self._action("Save", self.save_project, QKeySequence.Save)
        self.act_save_as = self._action("Save as…", self.save_project_as, QKeySequence.SaveAs)
        self.act_export = self._action("Export chart image…", self.export_image, "Ctrl+E")
        self.act_quit = self._action("Exit", self.close, QKeySequence.Quit)

        self.act_add_curve = self._action("New curve…", self.add_curve, "Ctrl+Shift+N")
        self.act_edit_curve = self._action("Curve settings…", self.edit_curve, "F2")
        self.act_delete_curve = self._action("Delete curve", self.delete_curve)

        self.unit_group = QActionGroup(self)
        self.unit_actions: dict[str, QAction] = {}
        for key, u in UNIT_SYSTEMS.items():
            action = QAction(f"{u.label}  ({u.flow_unit} · {u.head_unit} · {u.power_unit})", self)
            action.setCheckable(True)
            action.triggered.connect(lambda _=False, k=key: self.set_unit_system(k))
            self.unit_group.addAction(action)
            self.unit_actions[key] = action

        self.act_show_eff = QAction("Efficiency chart", self, checkable=True, checked=True)
        self.act_show_power = QAction("Power chart", self, checkable=True, checked=True)
        for act in (self.act_show_eff, self.act_show_power):
            act.toggled.connect(self._on_chart_visibility)

    def _build_toolbar(self) -> None:
        bar = QToolBar("Main")
        bar.setMovable(False)
        bar.setIconSize(QSize(16, 16))
        bar.setToolButtonStyle(Qt.ToolButtonTextOnly)
        self.addToolBar(bar)
        for act in (self.act_new, self.act_open, self.act_save):
            bar.addAction(act)
        bar.addSeparator()
        bar.addWidget(QLabel("  Units: "))
        for act in self.unit_actions.values():
            bar.addAction(act)
        bar.addSeparator()
        bar.addAction(self.act_add_curve)
        bar.addAction(self.act_export)

    def _build_menus(self) -> None:
        menu = self.menuBar()
        file_menu = menu.addMenu("&File")
        for act in (self.act_new, self.act_open, self.act_save, self.act_save_as):
            file_menu.addAction(act)
        file_menu.addSeparator()
        file_menu.addAction(self.act_export)
        file_menu.addSeparator()
        file_menu.addAction(self.act_quit)

        curve_menu = menu.addMenu("&Curve")
        for act in (self.act_add_curve, self.act_edit_curve, self.act_delete_curve):
            curve_menu.addAction(act)

        view_menu = menu.addMenu("&View")
        for act in self.unit_actions.values():
            view_menu.addAction(act)
        view_menu.addSeparator()
        view_menu.addAction(self.act_show_eff)
        view_menu.addAction(self.act_show_power)

        help_menu = menu.addMenu("&Help")
        help_menu.addAction(self._action("About", self._about))

    def _build_body(self) -> None:
        splitter = QSplitter(Qt.Horizontal)
        splitter.setChildrenCollapsible(False)
        self.setCentralWidget(splitter)

        side = QWidget()
        side.setMinimumWidth(360)
        side_layout = QVBoxLayout(side)
        side_layout.setContentsMargins(10, 10, 6, 10)

        # ---- Curves ---------------------------------------------------- #
        header = QHBoxLayout()
        header.addWidget(_section_title("Curves"))
        header.addStretch()
        add_btn = QPushButton("+ New curve")
        add_btn.clicked.connect(self.add_curve)
        header.addWidget(add_btn)
        side_layout.addLayout(header)

        self.curve_list = QListWidget()
        self.curve_list.setMaximumHeight(120)
        self.curve_list.currentRowChanged.connect(self._on_curve_selected)
        self.curve_list.itemDoubleClicked.connect(lambda _: self.edit_curve())
        side_layout.addWidget(self.curve_list)

        self.setup_label = QLabel()
        self.setup_label.setWordWrap(True)
        self.setup_label.setTextFormat(Qt.RichText)
        self.setup_label.setFrameShape(QFrame.StyledPanel)
        self.setup_label.setContentsMargins(8, 6, 8, 6)
        side_layout.addWidget(self.setup_label)

        curve_btns = QHBoxLayout()
        self.edit_btn = QPushButton("Settings…")
        self.edit_btn.clicked.connect(self.edit_curve)
        self.del_curve_btn = QPushButton("Delete curve")
        self.del_curve_btn.clicked.connect(self.delete_curve)
        curve_btns.addWidget(self.edit_btn)
        curve_btns.addWidget(self.del_curve_btn)
        side_layout.addLayout(curve_btns)

        # ---- Points ---------------------------------------------------- #
        side_layout.addSpacing(8)
        side_layout.addWidget(_section_title("Data points"))
        self.table = QTableWidget(0, 4)
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setEditTriggers(
            QAbstractItemView.DoubleClicked | QAbstractItemView.EditKeyPressed
        )
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.itemChanged.connect(self._on_table_edited)
        side_layout.addWidget(self.table, stretch=1)

        entry = QHBoxLayout()
        self.q_edit, self.h_edit, self.x_edit = QLineEdit(), QLineEdit(), QLineEdit()
        for edit in (self.q_edit, self.h_edit, self.x_edit):
            edit.returnPressed.connect(self.add_point)
            entry.addWidget(edit)
        self.add_point_btn = QPushButton("Add")
        self.add_point_btn.setDefault(True)
        self.add_point_btn.clicked.connect(self.add_point)
        entry.addWidget(self.add_point_btn)
        side_layout.addLayout(entry)

        self.remove_point_btn = QPushButton("Remove selected point(s)")
        self.remove_point_btn.clicked.connect(self.remove_points)
        side_layout.addWidget(self.remove_point_btn)

        hint = QLabel("Double-click a cell to edit it. Press Enter in the entry row to add.")
        hint.setWordWrap(True)
        hint.setStyleSheet("color: palette(placeholder-text);")
        side_layout.addWidget(hint)

        # ---- Charts ---------------------------------------------------- #
        self.plots = PlotPanel()
        splitter.addWidget(side)
        splitter.addWidget(self.plots)
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([400, 880])

    # ================================================================== #
    # Helpers
    # ================================================================== #
    @property
    def units(self) -> UnitSystem:
        return UNIT_SYSTEMS[self.project.unit_system]

    def current_index(self) -> int | None:
        row = self.curve_list.currentRow()
        return row if 0 <= row < len(self.project.curves) else None

    def current_curve(self) -> Curve | None:
        index = self.current_index()
        return None if index is None else self.project.curves[index]

    def _next_color(self) -> str:
        used = {c.color.lower() for c in self.project.curves}
        for color in DEFAULT_COLORS:
            if color.lower() not in used:
                return color
        return DEFAULT_COLORS[len(self.project.curves) % len(DEFAULT_COLORS)]

    def _mark_dirty(self) -> None:
        self.dirty = True
        self._update_title()

    def _update_title(self) -> None:
        name = self.file_path.name if self.file_path else "Untitled"
        self.setWindowTitle(f"{name}{' *' if self.dirty else ''} — {APP_NAME}")

    def _status(self, message: str) -> None:
        self.statusBar().showMessage(message, 6000)

    def _set_unit_checked(self) -> None:
        self.unit_actions[self.project.unit_system].setChecked(True)

    def _x_spec(self, curve: Curve | None) -> tuple[str, str]:
        """Label and unit of the third data column (power or current)."""
        if curve and curve.setup and curve.setup.mode is MeasurementMode.MOTOR_CURRENT:
            return "I", "A"
        return "P", self.units.power_unit

    # ================================================================== #
    # Refreshing views
    # ================================================================== #
    def refresh_all(self) -> None:
        self._refresh_curve_list()
        self._refresh_curve_panel()
        self._refresh_plots()

    def _refresh_curve_list(self) -> None:
        row = self.curve_list.currentRow()
        self.curve_list.blockSignals(True)
        self.curve_list.clear()
        for curve in self.project.curves:
            item = QListWidgetItem(_swatch(curve.color), curve.name)
            self.curve_list.addItem(item)
        if self.project.curves:
            self.curve_list.setCurrentRow(min(max(row, 0), len(self.project.curves) - 1))
        self.curve_list.blockSignals(False)

    def _refresh_curve_panel(self) -> None:
        curve = self.current_curve()
        has_curve = curve is not None
        for widget in (self.edit_btn, self.del_curve_btn, self.table, self.q_edit,
                       self.h_edit, self.x_edit, self.add_point_btn, self.remove_point_btn):
            widget.setEnabled(has_curve)
        self.setup_label.setText(self._setup_summary(curve))

        u = self.units
        x_name, x_unit = self._x_spec(curve)
        self.table.setHorizontalHeaderLabels(
            [f"Q ({u.flow_unit})", f"H ({u.head_unit})", f"{x_name} ({x_unit})", "η (%)"]
        )
        self.q_edit.setPlaceholderText(f"Q ({u.flow_unit})")
        self.h_edit.setPlaceholderText(f"H ({u.head_unit})")
        self.x_edit.setPlaceholderText(f"{x_name} ({x_unit})")
        self._refresh_table()

    def _refresh_table(self) -> None:
        curve = self.current_curve()
        u = self.units
        self._refreshing = True
        self.table.setRowCount(0)
        if curve:
            current_mode = curve.setup and curve.setup.mode is MeasurementMode.MOTOR_CURRENT
            for row, p in enumerate(curve.points):
                self.table.insertRow(row)
                x = p.current_a if current_mode else (
                    None if p.power_kw is None else u.power_out(p.power_kw)
                )
                cells = [fmt(u.flow_out(p.flow_lps)), fmt(u.head_out(p.head_m)), fmt(x)]
                for col, text in enumerate(cells):
                    item = QTableWidgetItem(text)
                    item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                    self.table.setItem(row, col, item)
                eta = pump_efficiency(curve.setup, p)
                eta_item = QTableWidgetItem("—" if eta is None else f"{100 * eta:.1f}")
                eta_item.setFlags(eta_item.flags() & ~Qt.ItemIsEditable)
                eta_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                if eta is not None and eta > 1.0:
                    eta_item.setForeground(QBrush(QColor("#d32f2f")))
                    eta_item.setToolTip("Efficiency above 100 % — check the inputs.")
                elif eta is None:
                    eta_item.setToolTip("Enter the power/current value to compute efficiency.")
                self.table.setItem(row, COL_ETA, eta_item)
        self._refreshing = False

    def _refresh_plots(self) -> None:
        self.plots.render(self.project.curves, self.units, self.current_index())

    def _setup_summary(self, curve: Curve | None) -> str:
        if curve is None:
            return "<i>No curve selected. Click “+ New curve” to start.</i>"
        s = curve.setup
        if s is None:
            return ("<b>Drive not configured.</b> Open <i>Settings…</i> to choose the "
                    "measurement mode and motor constants.")
        parts = [f"η<sub>motor</sub> {100 * s.motor_efficiency:.1f} %"]
        if s.mode is MeasurementMode.VFD_POWER:
            parts.append(f"η<sub>VFD</sub> {100 * (s.vfd_efficiency or 0):.1f} %")
            title = "VFD — input power P"
        else:
            parts += [f"cosφ {s.cos_phi:.2f}", f"V {s.voltage:g} V"]
            title = "No VFD — motor current I"
        return f"<b>{title}</b><br>{' · '.join(parts)}"

    # ================================================================== #
    # Event handlers
    # ================================================================== #
    def _on_curve_selected(self, _row: int) -> None:
        self._refresh_curve_panel()
        self._refresh_plots()

    def _on_chart_visibility(self) -> None:
        self.plots.set_chart_visibility(self.act_show_eff.isChecked(),
                                        self.act_show_power.isChecked())

    def set_unit_system(self, key: str) -> None:
        if key == self.project.unit_system:
            return
        self.project.unit_system = key
        self._set_unit_checked()
        self._mark_dirty()
        self._refresh_curve_panel()
        self._refresh_plots()

    def _on_table_edited(self, item: QTableWidgetItem) -> None:
        if self._refreshing:
            return
        curve = self.current_curve()
        if curve is None:
            return
        point = curve.points[item.row()]
        col = item.column()
        u = self.units
        try:
            value = parse_number(item.text())
            if col in (COL_Q, COL_H):
                if value is None or value < 0:
                    raise ValueError("Q and H must be numbers ≥ 0.")
                if col == COL_Q:
                    point.flow_lps = u.flow_in(value)
                else:
                    point.head_m = u.head_in(value)
            elif col == COL_X:
                if value is not None and value <= 0:
                    raise ValueError("Power / current must be > 0 (or empty).")
                if curve.setup and curve.setup.mode is MeasurementMode.MOTOR_CURRENT:
                    point.current_a = value
                else:
                    point.power_kw = None if value is None else u.power_in(value)
        except ValueError as exc:
            self._status(f"Invalid value: {exc}")
            self._refresh_table()
            return
        curve.sort_points()
        self._mark_dirty()
        self._refresh_table()
        self._refresh_plots()

    # ================================================================== #
    # Curve operations
    # ================================================================== #
    def add_curve(self) -> None:
        n = len(self.project.curves) + 1
        dlg = CurveDialog(self, title="New curve", name=f"Curve {n}",
                          color=self._next_color(), setup=self._last_setup())
        if not dlg.exec():
            return
        name, color, setup = dlg.values()
        self.project.curves.append(Curve(name or f"Curve {n}", color, setup))
        self._mark_dirty()
        self._refresh_curve_list()
        self._select_curve(len(self.project.curves) - 1)
        self.q_edit.setFocus()

    def _select_curve(self, index: int) -> None:
        """Select a curve and always refresh the panel.

        ``currentRowChanged`` does not fire when the row is already ``index``
        (e.g. the first curve of an empty project), so refresh explicitly.
        """
        self.curve_list.blockSignals(True)
        self.curve_list.setCurrentRow(index)
        self.curve_list.blockSignals(False)
        self._refresh_curve_panel()
        self._refresh_plots()

    def _last_setup(self) -> DriveSetup | None:
        """Pre-fill a new curve with the most recent curve's constants."""
        for curve in reversed(self.project.curves):
            if curve.setup:
                return curve.setup
        return None

    def edit_curve(self) -> bool:
        curve = self.current_curve()
        if curve is None:
            return False
        dlg = CurveDialog(self, title="Curve settings", name=curve.name,
                          color=curve.color, setup=curve.setup)
        if not dlg.exec():
            return False
        name, color, setup = dlg.values()
        curve.name = name or curve.name
        curve.color = color
        curve.setup = setup
        self._mark_dirty()
        self.refresh_all()
        return True

    def delete_curve(self) -> None:
        curve = self.current_curve()
        if curve is None:
            return
        answer = QMessageBox.question(
            self, "Delete curve", f"Delete curve “{curve.name}” and all its points?"
        )
        if answer != QMessageBox.Yes:
            return
        self.project.curves.remove(curve)
        self._mark_dirty()
        self.refresh_all()

    # ================================================================== #
    # Point operations
    # ================================================================== #
    def add_point(self) -> None:
        curve = self.current_curve()
        if curve is None:
            self._status("Create a curve first.")
            return
        if curve.setup is None and not self.edit_curve():
            self._status("Configure the curve's drive settings before adding points.")
            return
        u = self.units
        x_name, _ = self._x_spec(curve)
        try:
            q = parse_number(self.q_edit.text())
            h = parse_number(self.h_edit.text())
            x = parse_number(self.x_edit.text())
        except ValueError as exc:
            self._status(f"Invalid value: {exc}. Please enter plain numbers (e.g. 12.5).")
            return
        if q is None or h is None or x is None:
            missing = [n for n, v in (("Q", q), ("H", h), (x_name, x)) if v is None]
            self._status(f"Missing value: {', '.join(missing)}.")
            return
        if q < 0 or h < 0 or x <= 0:
            self._status(f"Q and H must be ≥ 0 and {x_name} must be > 0.")
            return
        point = DataPoint(u.flow_in(q), u.head_in(h))
        if curve.setup.mode is MeasurementMode.MOTOR_CURRENT:
            point.current_a = x
        else:
            point.power_kw = u.power_in(x)
        curve.points.append(point)
        curve.sort_points()
        for edit in (self.q_edit, self.h_edit, self.x_edit):
            edit.clear()
        self.q_edit.setFocus()
        self._mark_dirty()
        self._refresh_table()
        self.table.selectRow(curve.points.index(point))
        self._refresh_plots()

    def remove_points(self) -> None:
        curve = self.current_curve()
        rows = sorted({i.row() for i in self.table.selectedIndexes()}, reverse=True)
        if curve is None or not rows:
            self._status("Select one or more rows in the table first.")
            return
        for row in rows:
            del curve.points[row]
        self._mark_dirty()
        self._refresh_table()
        self._refresh_plots()

    # ================================================================== #
    # Files
    # ================================================================== #
    def _confirm_discard(self) -> bool:
        if not self.dirty:
            return True
        answer = QMessageBox.question(
            self, APP_NAME, "Save changes to the current project?",
            QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel,
        )
        if answer == QMessageBox.Save:
            return self.save_project()
        return answer == QMessageBox.Discard

    def new_project(self) -> None:
        if not self._confirm_discard():
            return
        self.project = Project(unit_system=self.project.unit_system)
        self.file_path = None
        self.dirty = False
        self._update_title()
        self.refresh_all()

    def open_project(self) -> None:
        if not self._confirm_discard():
            return
        path, _ = QFileDialog.getOpenFileName(
            self, "Open project", self._start_dir(), "Pump curve project (*.json)"
        )
        if not path:
            return
        try:
            project = load_project(path)
        except (OSError, ValueError) as exc:
            QMessageBox.critical(self, "Open failed", str(exc))
            return
        if project.unit_system not in UNIT_SYSTEMS:
            project.unit_system = "metric"
        self.project = project
        self.file_path = Path(path)
        self.dirty = False
        self._set_unit_checked()
        self._update_title()
        self.curve_list.clear()
        self._refresh_curve_list()
        self._select_curve(0 if self.project.curves else -1)
        if any(c.setup is None for c in self.project.curves):
            self._status("Some curves come from an older file: open their Settings… to "
                         "configure the drive and enable efficiency.")

    def save_project(self) -> bool:
        if self.file_path is None:
            return self.save_project_as()
        return self._write(self.file_path)

    def save_project_as(self) -> bool:
        path, _ = QFileDialog.getSaveFileName(
            self, "Save project", self._start_dir("pump_curves.json"),
            "Pump curve project (*.json)",
        )
        if not path:
            return False
        return self._write(Path(path))

    def _write(self, path: Path) -> bool:
        try:
            save_project(self.project, path)
        except OSError as exc:
            QMessageBox.critical(self, "Save failed", str(exc))
            return False
        self.file_path = path
        self.dirty = False
        self._update_title()
        self._status(f"Saved {path}")
        return True

    def export_image(self) -> None:
        stem = self.file_path.stem if self.file_path else "pump_curves"
        path, _ = QFileDialog.getSaveFileName(
            self, "Export chart image", self._start_dir(f"{stem}.png"),
            "PNG image (*.png);;JPEG image (*.jpg)",
        )
        if path and self.plots.grab().save(path):
            self._status(f"Exported {path}")
        elif path:
            QMessageBox.critical(self, "Export failed", f"Could not write {path}")

    def _start_dir(self, filename: str = "") -> str:
        base = self.file_path.parent if self.file_path else Path.home()
        return str(base / filename) if filename else str(base)

    def closeEvent(self, event) -> None:  # noqa: N802 (Qt API)
        if self._confirm_discard():
            event.accept()
        else:
            event.ignore()

    def _about(self) -> None:
        QMessageBox.about(
            self, f"About {APP_NAME}",
            f"<b>{APP_NAME}</b> {__version__}<br><br>"
            "Draw pump H-Q curves and compute pump efficiency from measured "
            "power (VFD) or motor current.<br><br>"
            "Water is assumed: ρ = 1000 kg/m³, g = 9.80665 m/s².",
        )

    # ================================================================== #
    def _seed_example(self) -> None:
        setup = DriveSetup(MeasurementMode.VFD_POWER, motor_efficiency=0.92, vfd_efficiency=0.97)
        curve = Curve("Pump A", DEFAULT_COLORS[0], setup)
        for q, h, p in [(0, 50, 2.8), (5, 46, 4.37), (10, 38, 5.49), (15, 26, 6.28),
                        (20, 10, 6.72)]:
            curve.points.append(DataPoint(q, h, power_kw=p))
        self.project.curves.append(curve)
