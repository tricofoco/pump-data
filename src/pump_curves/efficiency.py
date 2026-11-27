"""Pump efficiency calculations.

With Q in m^3/h, H in m, P in kW, V in volts and I in amps:

VFD available (input power P read from the drive)::

    eta_pump = Q*H*rho*g / (3.6e6 * P_VFD_in * eta_VFD * eta_motor)

No VFD (motor current I measured)::

    eta_pump = Q*H*rho*g / (3.6e3 * sqrt(3) * V * I * cos_phi * eta_motor)

Both are "hydraulic power / shaft power". The code below works in SI units
internally (Q in m^3/s, powers in W), which is algebraically identical.
"""

from __future__ import annotations

import math

from pump_curves.models import DataPoint, DriveSetup, MeasurementMode
from pump_curves.units import GRAVITY, WATER_DENSITY

SQRT3 = math.sqrt(3.0)


def hydraulic_power_kw(flow_lps: float, head_m: float) -> float:
    """Power transferred to the water: rho * g * Q * H."""
    return WATER_DENSITY * GRAVITY * (flow_lps / 1000.0) * head_m / 1000.0


def electrical_input_power_kw(setup: DriveSetup, point: DataPoint) -> float | None:
    """Measured electrical input power P1 (VFD input, or motor terminals)."""
    if setup.mode is MeasurementMode.VFD_POWER:
        return point.power_kw
    if point.current_a is None or setup.voltage is None or setup.cos_phi is None:
        return None
    return SQRT3 * setup.voltage * point.current_a * setup.cos_phi / 1000.0


def shaft_power_kw(setup: DriveSetup, point: DataPoint) -> float | None:
    """Mechanical power delivered to the pump shaft (P2)."""
    p1 = electrical_input_power_kw(setup, point)
    if p1 is None:
        return None
    eta = setup.motor_efficiency
    if setup.mode is MeasurementMode.VFD_POWER:
        if setup.vfd_efficiency is None:
            return None
        eta *= setup.vfd_efficiency
    return p1 * eta


def pump_efficiency(setup: DriveSetup | None, point: DataPoint) -> float | None:
    """Pump efficiency as a fraction, or ``None`` if it cannot be computed."""
    if setup is None:
        return None
    p2 = shaft_power_kw(setup, point)
    if p2 is None or p2 <= 0.0:
        return None
    return hydraulic_power_kw(point.flow_lps, point.head_m) / p2
