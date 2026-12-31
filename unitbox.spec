# PyInstaller spec for UnitBox (Qt edition).
# Build on Windows:  pyinstaller unitbox.spec
# Produces a dist/UnitBox/ folder: UnitBox.exe plus its libraries.
# Onedir (not onefile) on purpose: a onefile build unpacks itself to
# a temp folder on every launch, which cost ~5 s of startup. To go
# back to a single file, move a.binaries/a.datas into the EXE call,
# drop exclude_binaries and the COLLECT step — and take the slow
# start back with it.
from PyInstaller.utils.hooks import collect_submodules

hidden = []
# matplotlib backends: the Qt canvas plus the Agg fallback used for
# headless saves; PyInstaller's matplotlib hook usually finds these,
# but listing them keeps the build honest.
hidden += collect_submodules("matplotlib.backends")
hidden += [
    "matplotlib.backends.backend_qtagg",
    "matplotlib.backends.backend_agg",
]

a = Analysis(
    ["unitbox_qt.py"],
    pathex=[],
    binaries=[],
    datas=[],
    hiddenimports=hidden,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter", "customtkinter"],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="UnitBox",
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

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="UnitBox",
)
