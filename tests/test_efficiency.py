import math

import pytest

from pump_curves.efficiency import (
    electrical_input_power_kw,
    hydraulic_power_kw,
    pump_efficiency,
    shaft_power_kw,
)
from pump_curves.models import DataPoint, DriveSetup, MeasurementMode
from pump_curves.units import GRAVITY, WATER_DENSITY

RHO_G = WATER_DENSITY * GRAVITY


def test_vfd_formula_matches_reference():
    # Reference: eta = Q*H*rho*g / (3.6e6 * P_VFD_in * eta_VFD * eta_motor), Q in m3/h.
    setup = DriveSetup(MeasurementMode.VFD_POWER, motor_efficiency=0.93, vfd_efficiency=0.97)
    point = DataPoint(flow_lps=12.0, head_m=35.0, power_kw=7.5)
    q_m3h = 12.0 * 3.6
    expected = q_m3h * 35.0 * RHO_G / (3.6e6 * 7.5 * 0.97 * 0.93)
    assert pump_efficiency(setup, point) == pytest.approx(expected, rel=1e-12)


def test_current_formula_matches_reference():
    # Reference: eta = Q*H*rho*g / (3.6e3 * sqrt(3) * V * I * PF * eta_motor), Q in m3/h.
    setup = DriveSetup(
        MeasurementMode.MOTOR_CURRENT, motor_efficiency=0.9, cos_phi=0.86, voltage=400.0
    )
    point = DataPoint(flow_lps=12.0, head_m=35.0, current_a=14.0)
    q_m3h = 12.0 * 3.6
    expected = q_m3h * 35.0 * RHO_G / (3.6e3 * math.sqrt(3) * 400.0 * 14.0 * 0.86 * 0.9)
    assert pump_efficiency(setup, point) == pytest.approx(expected, rel=1e-12)


def test_hydraulic_power():
    # 10 l/s at 10 m: 1000 * 9.80665 * 0.01 * 10 W = 980.665 W
    assert hydraulic_power_kw(10.0, 10.0) == pytest.approx(0.980665)


def test_shaft_power_vfd():
    setup = DriveSetup(MeasurementMode.VFD_POWER, motor_efficiency=0.9, vfd_efficiency=0.95)
    assert shaft_power_kw(setup, DataPoint(1, 1, power_kw=10)) == pytest.approx(8.55)


def test_input_power_from_current():
    setup = DriveSetup(MeasurementMode.MOTOR_CURRENT, 0.9, cos_phi=0.8, voltage=400)
    expected = math.sqrt(3) * 400 * 10 * 0.8 / 1000
    assert electrical_input_power_kw(setup, DataPoint(1, 1, current_a=10)) == pytest.approx(
        expected
    )


@pytest.mark.parametrize(
    "setup, point",
    [
        (None, DataPoint(10, 10, power_kw=5)),
        (DriveSetup(MeasurementMode.VFD_POWER, 0.9, 0.97), DataPoint(10, 10)),
        (DriveSetup(MeasurementMode.VFD_POWER, 0.9, 0.97), DataPoint(10, 10, current_a=5)),
        (DriveSetup(MeasurementMode.MOTOR_CURRENT, 0.9, None, 0.85, 400), DataPoint(10, 10)),
    ],
)
def test_missing_inputs_give_none(setup, point):
    assert pump_efficiency(setup, point) is None


def test_zero_flow_is_zero_efficiency():
    setup = DriveSetup(MeasurementMode.VFD_POWER, 0.9, 0.97)
    assert pump_efficiency(setup, DataPoint(0, 50, power_kw=3)) == 0.0


def test_setup_validation():
    DriveSetup(MeasurementMode.VFD_POWER, 0.9, 0.97).validate()
    DriveSetup(MeasurementMode.MOTOR_CURRENT, 0.9, None, 0.85, 400).validate()
    with pytest.raises(ValueError):
        DriveSetup(MeasurementMode.VFD_POWER, 0.9, None).validate()
    with pytest.raises(ValueError):
        DriveSetup(MeasurementMode.MOTOR_CURRENT, 0.9, None, 0.85, None).validate()
    with pytest.raises(ValueError):
        DriveSetup(MeasurementMode.VFD_POWER, 1.2, 0.97).validate()
