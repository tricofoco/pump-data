"""Stacked charts: head, efficiency and input power versus flow."""

from __future__ import annotations

import math
from dataclasses import dataclass

import pyqtgraph as pg
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QPalette
from PySide6.QtWidgets import QApplication

from pump_curves.efficiency import electrical_input_power_kw, pump_efficiency
from pump_curves.models import Curve
from pump_curves.ui.formatting import fmt
from pump_curves.units import UnitSystem


@dataclass
class _Series:
    xs: list[float]
    ys: list[float]
    tips: list[str]


class PlotPanel(pg.GraphicsLayoutWidget):
    """Head (H), efficiency (η) and input power (P1) charts sharing the Q axis."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.show_efficiency = True
        self.show_power = True

        self.head_plot = pg.PlotItem()
        self.eff_plot = pg.PlotItem()
        self.power_plot = pg.PlotItem()
        self._plots = (self.head_plot, self.eff_plot, self.power_plot)
        for plot in self._plots:
            plot.showGrid(x=True, y=True, alpha=0.18)
            plot.setMenuEnabled(True)
            plot.getAxis("left").setWidth(64)
        self.eff_plot.setXLink(self.head_plot)
        self.power_plot.setXLink(self.head_plot)

        self.apply_theme()
        self._relayout()

    # ------------------------------------------------------------------ #
    def apply_theme(self) -> None:
        palette = QApplication.palette()
        self._bg = palette.color(QPalette.Base)
        self._fg = palette.color(QPalette.Text)
        self._muted = palette.color(QPalette.PlaceholderText)
        self.setBackground(self._bg)
        for plot in self._plots:
            for name in ("left", "bottom"):
                axis = plot.getAxis(name)
                axis.setPen(pg.mkPen(self._muted))
                axis.setTextPen(pg.mkPen(self._fg))

    def set_chart_visibility(self, efficiency: bool, power: bool) -> None:
        self.show_efficiency = efficiency
        self.show_power = power
        self._relayout()

    def _relayout(self) -> None:
        self.ci.clear()
        visible = [(self.head_plot, 3)]
        if self.show_efficiency:
            visible.append((self.eff_plot, 2))
        if self.show_power:
            visible.append((self.power_plot, 2))
        for row, (plot, stretch) in enumerate(visible):
            self.ci.addItem(plot, row=row, col=0)
            self.ci.layout.setRowStretchFactor(row, stretch)
        for row in range(len(visible), 3):
            self.ci.layout.setRowStretchFactor(row, 0)
        self._visible = [plot for plot, _ in visible]
        self._update_x_labels()

    def _update_x_labels(self) -> None:
        """Only the bottom-most visible chart carries the Q axis title."""
        for plot in self._plots:
            plot.setLabel("bottom", self._x_label if plot is self._visible[-1] else None)

    # ------------------------------------------------------------------ #
    _x_label = "Flow rate Q"

    def render(self, curves: list[Curve], units: UnitSystem, selected: int | None) -> None:
        self._x_label = f"Flow rate Q ({units.flow_unit})"
        for plot in self._plots:
            plot.clear()
        self.head_plot.setLabel("left", f"Head H ({units.head_unit})")
        self.eff_plot.setLabel("left", "Pump efficiency η (%)")
        self.power_plot.setLabel("left", f"Input power P₁ ({units.power_unit})")
        self._update_x_labels()

        q_max = h_max = p_max = 0.0
        eta_max = 0.0
        any_points = False
        for index, curve in enumerate(curves):
            if not curve.points:
                continue
            any_points = True
            width = 3.2 if index == selected else 2.0
            head, eff, power = self._series(curve, units)
            self._draw(self.head_plot, head, curve.color, width)
            self._label_end(self.head_plot, head, curve.name, curve.color)
            if eff.xs:
                self._draw(self.eff_plot, eff, curve.color, width)
                best = max(range(len(eff.ys)), key=eff.ys.__getitem__)
                self._label_bep(eff.xs[best], eff.ys[best], curve.color)
                eta_max = max(eta_max, max(eff.ys))
            if power.xs:
                self._draw(self.power_plot, power, curve.color, width)
                self._label_end(self.power_plot, power, curve.name, curve.color)
                p_max = max(p_max, max(power.ys))
            q_max = max(q_max, max(head.xs))
            h_max = max(h_max, max(head.ys))

        if not any_points:
            hint = pg.TextItem("Add a curve and some points to start drawing", color=self._muted,
                               anchor=(0.5, 0.5))
            self.head_plot.addItem(hint)
            hint.setPos(5, 5)

        self.head_plot.setXRange(0, _nice(q_max * 1.15), padding=0)
        self.head_plot.setYRange(0, _nice(h_max * 1.12), padding=0)
        self.eff_plot.setYRange(0, 100 if eta_max <= 100 else eta_max * 1.1, padding=0)
        self.power_plot.setYRange(0, _nice(p_max * 1.15), padding=0)

    # ------------------------------------------------------------------ #
    @staticmethod
    def _series(curve: Curve, u: UnitSystem) -> tuple[_Series, _Series, _Series]:
        head = _Series([], [], [])
        eff = _Series([], [], [])
        power = _Series([], [], [])
        for p in sorted(curve.points, key=lambda pt: pt.flow_lps):
            q = u.flow_out(p.flow_lps)
            q_txt = f"Q = {fmt(q)} {u.flow_unit}"
            h = u.head_out(p.head_m)
            head.xs.append(q)
            head.ys.append(h)
            head.tips.append(f"{curve.name}\n{q_txt}\nH = {fmt(h)} {u.head_unit}")
            eta = pump_efficiency(curve.setup, p)
            if eta is not None:
                eff.xs.append(q)
                eff.ys.append(100 * eta)
                eff.tips.append(f"{curve.name}\n{q_txt}\nη = {100 * eta:.1f} %")
            p1 = electrical_input_power_kw(curve.setup, p) if curve.setup else None
            if p1 is not None:
                pw = u.power_out(p1)
                power.xs.append(q)
                power.ys.append(pw)
                power.tips.append(f"{curve.name}\n{q_txt}\nP₁ = {fmt(pw)} {u.power_unit}")
        return head, eff, power

    def _draw(self, plot: pg.PlotItem, s: _Series, color: str, width: float) -> None:
        if len(s.xs) >= 2:
            plot.addItem(pg.PlotCurveItem(s.xs, s.ys, pen=pg.mkPen(color, width=width)))
        scatter = pg.ScatterPlotItem(
            x=s.xs,
            y=s.ys,
            data=s.tips,
            size=8,
            brush=pg.mkBrush(color),
            pen=pg.mkPen(self._bg, width=1.2),
            hoverable=True,
            hoverSize=11,
            tip=lambda x, y, data: data,
        )
        plot.addItem(scatter)

    def _label_end(self, plot: pg.PlotItem, s: _Series, text: str, color: str) -> None:
        item = pg.TextItem(text, color=QColor(color), anchor=(0, 0.5))
        font = QFont()
        font.setBold(True)
        item.setFont(font)
        item.setPos(s.xs[-1], s.ys[-1])
        plot.addItem(item)

    def _label_bep(self, x: float, y: float, color: str) -> None:
        item = pg.TextItem(f"BEP {y:.1f} %", color=QColor(color), anchor=(0.5, 1.15))
        self.eff_plot.addItem(item)
        item.setPos(x, y)
        line = pg.InfiniteLine(pos=x, angle=90, pen=pg.mkPen(color, width=1, style=Qt.DotLine))
        self.eff_plot.addItem(line)


def _nice(value: float) -> float:
    """Round an axis maximum up to a 'nice' number (1, 1.2, 1.5, 2, 2.5, ... x 10^n)."""
    if value <= 0:
        return 10.0
    base = 10 ** math.floor(math.log10(value))
    for m in (1, 1.2, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10):
        if value <= m * base:
            return m * base
    return 10 * base
