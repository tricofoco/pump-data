import json

import pytest

from pump_curves.models import Curve, DataPoint, DriveSetup, MeasurementMode, Project
from pump_curves.project_io import load_project, save_project
from pump_curves.ui.formatting import fmt, parse_number
from pump_curves.units import IMPERIAL, METRIC


@pytest.mark.parametrize("units", [METRIC, IMPERIAL])
def test_round_trip(units):
    for value in (0.0, 1.0, 12.345, 9999.9):
        assert units.flow_in(units.flow_out(value)) == pytest.approx(value)
        assert units.head_in(units.head_out(value)) == pytest.approx(value)
        assert units.power_in(units.power_out(value)) == pytest.approx(value)


def test_imperial_factors():
    assert IMPERIAL.flow_out(1.0) == pytest.approx(15.850323, rel=1e-6)  # l/s -> gpm
    assert IMPERIAL.head_out(1.0) == pytest.approx(1.4223343, rel=1e-6)  # m -> psi
    assert IMPERIAL.power_out(1.0) == pytest.approx(1.3410221, rel=1e-6)  # kW -> HP


def test_project_round_trip(tmp_path):
    project = Project(
        unit_system="imperial",
        curves=[
            Curve(
                "A",
                "#ff0000",
                DriveSetup(MeasurementMode.MOTOR_CURRENT, 0.9, None, 0.85, 400.0),
                [DataPoint(10, 30, current_a=12.5), DataPoint(5, 40, current_a=10)],
            ),
            Curve("B", "#00ff00", DriveSetup(MeasurementMode.VFD_POWER, 0.92, 0.97)),
        ],
    )
    path = tmp_path / "p.json"
    save_project(project, path)
    loaded = load_project(path)
    assert loaded.unit_system == "imperial"
    assert loaded.curves[0].setup == project.curves[0].setup
    assert [p.flow_lps for p in loaded.curves[0].points] == [5, 10]  # sorted by Q
    assert loaded.curves[1].setup.vfd_efficiency == 0.97


def test_loads_v1_file(tmp_path):
    path = tmp_path / "old.json"
    path.write_text(
        json.dumps(
            {"unit": "metric", "curves": [{"name": "Old", "color": "#123456",
                                           "points": [[10, 20], [0, 30]]}]}
        )
    )
    project = load_project(path)
    curve = project.curves[0]
    assert curve.setup is None
    assert [(p.flow_lps, p.head_m, p.power_kw) for p in curve.points] == [
        (0, 30, None),
        (10, 20, None),
    ]


def test_bad_file(tmp_path):
    path = tmp_path / "bad.json"
    path.write_text("[1, 2]")
    with pytest.raises(ValueError):
        load_project(path)


def test_fmt_and_parse():
    assert fmt(15850.32) == "15850"
    assert fmt(1.58503) == "1.585"
    assert fmt(0.00123456) == "0.001235"
    assert fmt(50.0) == "50"
    assert fmt(None) == ""
    assert parse_number(" 12,5 ") == 12.5
    assert parse_number("") is None
    with pytest.raises(ValueError):
        parse_number("abc")
