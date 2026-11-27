# -*- mode: python ; coding: utf-8 -*-
# PyInstaller spec: builds one self-contained, portable PumpCurveDesigner.exe.
# Run via build.bat (or: pyinstaller --noconfirm --clean packaging\PumpCurveDesigner.spec)

from pathlib import Path

ROOT = Path(SPECPATH).parent

# Things pyqtgraph / numpy can optionally import that the app never uses.
# Excluding them keeps the .exe small and quick to start.
EXCLUDES = [
    "tkinter", "doctest",
    "PyQt5", "PyQt6", "PySide2",
    "matplotlib", "scipy", "pandas", "IPython", "OpenGL", "pyqtgraph.opengl",
    "pyqtgraph.examples", "pyqtgraph.jupyter", "cupy", "numba", "h5py", "colorcet",
    "PySide6.QtNetwork", "PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtPdf",
    "PySide6.QtWebEngineCore", "PySide6.QtMultimedia", "PySide6.Qt3DCore",
]

a = Analysis(
    [str(ROOT / "packaging" / "launcher.py")],
    pathex=[str(ROOT / "src")],
    binaries=[],
    datas=[],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=EXCLUDES,
    noarchive=False,
    optimize=1,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="PumpCurveDesigner",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
