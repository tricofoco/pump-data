"""Domain model: curves, data points and the drive (motor / VFD) setup."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class MeasurementMode(str, Enum):
    """How the input power of the pump set is measured."""

    VFD_POWER = "vfd"  # a VFD displays its input power P
    MOTOR_CURRENT = "current"  # no VFD: the motor line current I is measured

    @property
    def label(self) -> str:
        return {
            MeasurementMode.VFD_POWER: "VFD - read input power P",
            MeasurementMode.MOTOR_CURRENT: "No VFD - read motor current I",
        }[self]


@dataclass
class DriveSetup:
    """Constants of a specific motor (and VFD) driving the pump.

    Efficiencies and cos phi are fractions (0..1]. Only the fields relevant to
    ``mode`` are required: ``vfd_efficiency`` for VFD_POWER; ``cos_phi`` and
    ``voltage`` for MOTOR_CURRENT.
    """

    mode: MeasurementMode
    motor_efficiency: float
    vfd_efficiency: float | None = None
    cos_phi: float | None = None
    voltage: float | None = None

    def validate(self) -> None:
        """Raise ``ValueError`` if the setup cannot be used for calculations."""

        def check_fraction(name: str, value: float | None) -> None:
            if value is None or not 0.0 < value <= 1.0:
                raise ValueError(f"{name} must be between 0 and 1 (got {value!r}).")

        check_fraction("Motor efficiency", self.motor_efficiency)
        if self.mode is MeasurementMode.VFD_POWER:
            check_fraction("VFD efficiency", self.vfd_efficiency)
        else:
            check_fraction("cos phi", self.cos_phi)
            if self.voltage is None or self.voltage <= 0:
                raise ValueError(f"Voltage must be positive (got {self.voltage!r}).")

    def to_dict(self) -> dict:
        return {
            "mode": self.mode.value,
            "motor_efficiency": self.motor_efficiency,
            "vfd_efficiency": self.vfd_efficiency,
            "cos_phi": self.cos_phi,
            "voltage": self.voltage,
        }

    @classmethod
    def from_dict(cls, d: dict) -> DriveSetup:
        return cls(
            mode=MeasurementMode(d["mode"]),
            motor_efficiency=float(d["motor_efficiency"]),
            vfd_efficiency=_opt_float(d.get("vfd_efficiency")),
            cos_phi=_opt_float(d.get("cos_phi")),
            voltage=_opt_float(d.get("voltage")),
        )


@dataclass
class DataPoint:
    """One measured operating point, in base units (l/s, m, kW, A).

    ``power_kw`` is used in VFD mode, ``current_a`` in current mode. Both are
    kept so switching a curve's mode never throws data away.
    """

    flow_lps: float
    head_m: float
    power_kw: float | None = None
    current_a: float | None = None

    def to_dict(self) -> dict:
        return {
            "flow_lps": self.flow_lps,
            "head_m": self.head_m,
            "power_kw": self.power_kw,
            "current_a": self.current_a,
        }

    @classmethod
    def from_dict(cls, d: dict | list) -> DataPoint:
        if isinstance(d, (list, tuple)):  # v1 files stored [flow, head]
            return cls(float(d[0]), float(d[1]))
        return cls(
            flow_lps=float(d["flow_lps"]),
            head_m=float(d["head_m"]),
            power_kw=_opt_float(d.get("power_kw")),
            current_a=_opt_float(d.get("current_a")),
        )


@dataclass
class Curve:
    name: str
    color: str
    setup: DriveSetup | None = None  # None only for curves loaded from v1 files
    points: list[DataPoint] = field(default_factory=list)

    def sort_points(self) -> None:
        self.points.sort(key=lambda p: p.flow_lps)

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "color": self.color,
            "setup": self.setup.to_dict() if self.setup else None,
            "points": [p.to_dict() for p in self.points],
        }

    @classmethod
    def from_dict(cls, d: dict) -> Curve:
        setup = d.get("setup")
        curve = cls(
            name=str(d.get("name", "Curve")),
            color=str(d.get("color", "#4363d8")),
            setup=DriveSetup.from_dict(setup) if setup else None,
            points=[DataPoint.from_dict(p) for p in d.get("points", [])],
        )
        curve.sort_points()
        return curve


@dataclass
class Project:
    unit_system: str = "metric"
    curves: list[Curve] = field(default_factory=list)

    FORMAT_VERSION = 2

    def to_dict(self) -> dict:
        return {
            "format_version": self.FORMAT_VERSION,
            "unit": self.unit_system,
            "curves": [c.to_dict() for c in self.curves],
        }

    @classmethod
    def from_dict(cls, d: dict) -> Project:
        return cls(
            unit_system=d.get("unit", "metric"),
            curves=[Curve.from_dict(c) for c in d.get("curves", [])],
        )


def _opt_float(value) -> float | None:
    return None if value is None else float(value)
