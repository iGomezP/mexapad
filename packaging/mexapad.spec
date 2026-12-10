# PyInstaller build for MexaPad: `pyinstaller packaging/mexapad.spec`
# One folder (starts fast, fewer antivirus false alarms); the installer wraps it.
from pathlib import Path

ROOT = Path(SPECPATH).parent

a = Analysis(
    [str(ROOT / "packaging" / "launcher.py")],
    pathex=[str(ROOT)],
    datas=[(str(ROOT / "mexapad" / "assets"), "mexapad/assets")],
    hiddenimports=["hid"],
    excludes=["pytest", "mypy", "PIL"],
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="MexaPad",
    icon=str(ROOT / "mexapad" / "assets" / "mexapad.ico"),
    console=False,
    upx=False,
)
coll = COLLECT(exe, a.binaries, a.datas, name="MexaPad", upx=False)
