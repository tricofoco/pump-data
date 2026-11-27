"""Unit systems and conversions.

Values are always stored in a metric *base*:

* flow  -> litres per second (l/s)
* head  -> metres of water column (m)
* power -> kilowatts (kW)

Only what is shown to / typed by the user is converted, so switching unit
systems never loses precision. All factors derive from exact definitions.
"""

from __future__ import annotations

from dataclasses import dataclass

# Physical constants (water is always assumed).
WATER_DENSITY = 1000.0  # rho, kg/m^3
GRAVITY = 9.80665  # g, m/s^2 (standard gravity)

# Flow: 1 US gallon = 3.785411784 L  ->  1 l/s = 60 / 3.785411784 gpm.
GPM_PER_LPS = 60.0 / 3.785411784

# Head: a 1 m water column exerts rho * g * 1 m = 9806.65 Pa; 1 psi = 6894.757293168 Pa.
PA_PER_PSI = 6894.757293168
PSI_PER_M_HEAD = WATER_DENSITY * GRAVITY / PA_PER_PSI

# Power: 1 mechanical horsepower = 745.69987158227022 W.
W_PER_HP = 745.69987158227022
HP_PER_KW = 1000.0 / W_PER_HP


@dataclass(frozen=True)
class UnitSystem:
    """Display units and the multiplicative factors from base units."""

    key: str
    label: str
    flow_unit: str
    head_unit: str
    power_unit: str
    flow_factor: float
    head_factor: float
    power_factor: float

    # base -> display
    def flow_out(self, q_lps: float) -> float:
        return q_lps * self.flow_factor

    def head_out(self, h_m: float) -> float:
        return h_m * self.head_factor

    def power_out(self, p_kw: float) -> float:
        return p_kw * self.power_factor

    # display -> base
    def flow_in(self, q: float) -> float:
        return q / self.flow_factor

    def head_in(self, h: float) -> float:
        return h / self.head_factor

    def power_in(self, p: float) -> float:
        return p / self.power_factor


METRIC = UnitSystem(
    key="metric",
    label="Metric",
    flow_unit="l/s",
    head_unit="m",
    power_unit="kW",
    flow_factor=1.0,
    head_factor=1.0,
    power_factor=1.0,
)

IMPERIAL = UnitSystem(
    key="imperial",
    label="Imperial",
    flow_unit="gpm",
    head_unit="psi",
    power_unit="HP",
    flow_factor=GPM_PER_LPS,
    head_factor=PSI_PER_M_HEAD,
    power_factor=HP_PER_KW,
)

UNIT_SYSTEMS: dict[str, UnitSystem] = {u.key: u for u in (METRIC, IMPERIAL)}
