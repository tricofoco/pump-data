"""Dialog to create / edit a curve and its motor + drive constants."""

from __future__ import annotations

from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QButtonGroup,
    QColorDialog,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QGroupBox,
    QLabel,
    QLineEdit,
    QPushButton,
    QRadioButton,
    QVBoxLayout,
    QWidget,
)

from pump_curves.models import DriveSetup, MeasurementMode

DEFAULT_SETUP = DriveSetup(
    mode=MeasurementMode.VFD_POWER,
    motor_efficiency=0.92,
    vfd_efficiency=0.97,
    cos_phi=0.85,
    voltage=400.0,
)

FORMULAS = {
    MeasurementMode.VFD_POWER: (
        "η<sub>pump</sub> = Q·H·ρ·g / (3.6·10<sup>6</sup> · P<sub>VFD in</sub> · "
        "η<sub>VFD</sub> · η<sub>motor</sub>)"
    ),
    MeasurementMode.MOTOR_CURRENT: (
        "η<sub>pump</sub> = Q·H·ρ·g / (3.6·10<sup>3</sup> · √3 · V · I · cosφ · "
        "η<sub>motor</sub>)"
    ),
}


class ColorButton(QPushButton):
    def __init__(self, color: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedWidth(90)
        self.clicked.connect(self._pick)
        self.set_color(color)

    def color(self) -> str:
        return self._color

    def set_color(self, color: str) -> None:
        self._color = color
        text = "#000000" if QColor(color).lightnessF() > 0.6 else "#ffffff"
        self.setText(color)
        self.setStyleSheet(
            f"QPushButton {{ background-color: {color}; color: {text}; border-radius: 4px;"
            f" padding: 4px; border: 1px solid rgba(0,0,0,60); }}"
        )

    def _pick(self) -> None:
        chosen = QColorDialog.getColor(QColor(self._color), self, "Curve colour")
        if chosen.isValid():
            self.set_color(chosen.name())


def _spin(minimum: float, maximum: float, decimals: int, suffix: str = "") -> QDoubleSpinBox:
    box = QDoubleSpinBox()
    box.setRange(minimum, maximum)
    box.setDecimals(decimals)
    box.setSuffix(suffix)
    box.setMinimumWidth(120)
    return box


class CurveDialog(QDialog):
    """Asks for name, colour, measurement mode and the motor / VFD constants."""

    def __init__(
        self,
        parent: QWidget | None,
        *,
        title: str,
        name: str,
        color: str,
        setup: DriveSetup | None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setMinimumWidth(460)
        setup = setup or DEFAULT_SETUP

        # --- Identity ------------------------------------------------------
        self.name_edit = QLineEdit(name)
        self.name_edit.selectAll()
        self.color_button = ColorButton(color)
        ident = QFormLayout()
        ident.addRow("Name:", self.name_edit)
        ident.addRow("Colour:", self.color_button)

        # --- Measurement mode ---------------------------------------------
        mode_box = QGroupBox("How is the input power measured?")
        mode_layout = QVBoxLayout(mode_box)
        self.mode_group = QButtonGroup(self)
        self.mode_buttons: dict[MeasurementMode, QRadioButton] = {}
        hints = {
            MeasurementMode.VFD_POWER: "Data points: flow Q, head H, VFD input power P",
            MeasurementMode.MOTOR_CURRENT: "Data points: flow Q, head H, motor current I",
        }
        for mode in MeasurementMode:
            button = QRadioButton(mode.label)
            hint = QLabel(hints[mode])
            hint.setStyleSheet("color: palette(placeholder-text); margin-left: 24px;")
            self.mode_group.addButton(button)
            self.mode_buttons[mode] = button
            mode_layout.addWidget(button)
            mode_layout.addWidget(hint)
        self.mode_buttons[setup.mode].setChecked(True)

        # --- Constants -----------------------------------------------------
        const_box = QGroupBox("Motor and drive constants")
        self.const_form = QFormLayout(const_box)
        self.motor_eff = _spin(1, 100, 1, " %")
        self.vfd_eff = _spin(1, 100, 1, " %")
        self.cos_phi = _spin(0.01, 1.0, 2)
        self.cos_phi.setSingleStep(0.01)
        self.voltage = _spin(1, 100_000, 0, " V")
        self.motor_eff.setValue(100 * setup.motor_efficiency)
        self.vfd_eff.setValue(100 * (setup.vfd_efficiency or DEFAULT_SETUP.vfd_efficiency))
        self.cos_phi.setValue(setup.cos_phi or DEFAULT_SETUP.cos_phi)
        self.voltage.setValue(setup.voltage or DEFAULT_SETUP.voltage)
        self.const_form.addRow("Motor efficiency η<sub>motor</sub>:", self.motor_eff)
        self.const_form.addRow("VFD efficiency η<sub>VFD</sub>:", self.vfd_eff)
        self.const_form.addRow("Power factor cosφ:", self.cos_phi)
        self.const_form.addRow("Voltage V (line-to-line):", self.voltage)

        self.formula = QLabel()
        self.formula.setWordWrap(True)
        water = QLabel("Water is assumed: ρ = 1000 kg/m³, g = 9.80665 m/s².")
        water.setStyleSheet("color: palette(placeholder-text);")

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addLayout(ident)
        layout.addWidget(mode_box)
        layout.addWidget(const_box)
        layout.addWidget(self.formula)
        layout.addWidget(water)
        layout.addWidget(buttons)

        self.mode_group.buttonToggled.connect(lambda *_: self._update_mode_rows())
        self._update_mode_rows()

    def selected_mode(self) -> MeasurementMode:
        for mode, button in self.mode_buttons.items():
            if button.isChecked():
                return mode
        return MeasurementMode.VFD_POWER

    def _update_mode_rows(self) -> None:
        vfd = self.selected_mode() is MeasurementMode.VFD_POWER
        self.const_form.setRowVisible(self.vfd_eff, vfd)
        self.const_form.setRowVisible(self.cos_phi, not vfd)
        self.const_form.setRowVisible(self.voltage, not vfd)
        self.formula.setText(FORMULAS[self.selected_mode()])
        self.adjustSize()

    def values(self) -> tuple[str, str, DriveSetup]:
        """Return (name, colour, setup). Only call after ``exec()`` accepted."""
        mode = self.selected_mode()
        vfd = mode is MeasurementMode.VFD_POWER
        setup = DriveSetup(
            mode=mode,
            motor_efficiency=self.motor_eff.value() / 100,
            vfd_efficiency=self.vfd_eff.value() / 100 if vfd else None,
            cos_phi=None if vfd else self.cos_phi.value(),
            voltage=None if vfd else self.voltage.value(),
        )
        return self.name_edit.text().strip(), self.color_button.color(), setup
