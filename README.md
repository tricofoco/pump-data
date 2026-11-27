# Pump Curve Designer

Windows desktop app for drawing pump curves from measured operating points and
deriving the **pump efficiency curve**. It ships as a **single portable `.exe`**:
no Python and no installation are needed on the target PC, and nothing is
written to the registry.

Built with Python, **PySide6 (Qt 6)** for the interface and **pyqtgraph** for
the interactive charts.

## Features

- **Curves**, each with its own name, colour and **drive setup**, chosen in a
  dialog when you create the curve (edit it later with *Settings…* / F2):
  - **VFD – read input power P**: data points are **Q, H, P**.
    Constants: motor efficiency η<sub>motor</sub>, VFD efficiency η<sub>VFD</sub>.
  - **No VFD – read motor current I**: data points are **Q, H, I**.
    Constants: motor efficiency η<sub>motor</sub>, power factor cosφ, voltage V
    (line-to-line, three-phase).
- **Pump efficiency** is computed for every point (water: ρ = 1000 kg/m³,
  g = 9.80665 m/s²; Q in m³/h, H in m, P in kW):

  | Mode   | Formula |
  |--------|---------|
  | VFD    | η = Q·H·ρ·g / (3.6·10⁶ · P<sub>VFD in</sub> · η<sub>VFD</sub> · η<sub>motor</sub>) |
  | No VFD | η = Q·H·ρ·g / (3.6·10³ · √3 · V · I · cosφ · η<sub>motor</sub>) |

- **Three linked charts** over flow Q: head H, pump efficiency η (with the best
  efficiency point, BEP, marked) and electrical input power P₁. You can hide the
  efficiency and power charts in the *View* menu. Hover a point to see its
  values. Use the mouse wheel to zoom and drag to pan. Right-click → *View All*
  resets the view.
- **Units**: Metric (Q l/s, H m, P **kW**) or Imperial (Q gpm, H psi, P **HP**).
  Values are stored in metric internally, so switching never loses precision.
  Current (A), voltage (V) and efficiencies don't depend on the unit system.
- **Editable table** of points (double-click a cell). η is shown per point and
  turns red if it comes out above 100 %, which means an input is wrong.
- **Save / Open** projects as `.json`. Files from the old version open too: their
  curves just need a drive setup (*Settings…*) before efficiency appears.
- **Export chart image** (PNG/JPEG) for reports.

## Project layout

```
pyproject.toml              package metadata, dependencies, pytest/ruff config
build.bat                   builds the portable exe (dist\PumpCurveDesigner.exe)
run.bat                     runs the app from source
packaging/                  PyInstaller spec + launcher script
src/pump_curves/
    units.py                unit systems & conversions
    models.py               Curve, DataPoint, DriveSetup, Project
    efficiency.py           hydraulic / shaft power and pump efficiency
    project_io.py           JSON load/save
    app.py                  entry point
    ui/                     Qt windows, dialog and charts
tests/                      pytest tests (formulas, units, file I/O)
legacy/pump_curves_tk.py    the previous tkinter version, kept for reference
```

## Development

All dependencies go into a local virtual environment (`.venv`), never into your
global Python.

```bat
py -3 -m venv .venv
.venv\Scripts\python -m pip install -e ".[dev,build]"
.venv\Scripts\python -m pump_curves      &REM run the app
.venv\Scripts\python -m pytest           &REM run tests
.venv\Scripts\python -m ruff check src tests
```

Or just double-click **`run.bat`**, which creates `.venv` on first use.

## Build the portable .exe

```bat
build.bat
```

This creates or updates `.venv`, installs the dependencies, runs the tests and
produces **`dist\PumpCurveDesigner.exe`** (about 50 MB). Copy that single file
anywhere (USB stick, network share) and double-click it.
