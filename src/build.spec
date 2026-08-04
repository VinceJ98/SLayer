# -*- mode: python ; coding: utf-8 -*-
#
# Starter PyInstaller spec for a CustomTkinter + librosa app.
# Build with:  pyinstaller build.spec
#
# Notes:
# - Change ENTRY_SCRIPT to your actual entry point.
# - Run from a clean virtualenv containing ONLY your app's dependencies.
# - This uses --onedir behavior (COLLECT), not --onefile, for faster startup.

import sys
from PyInstaller.utils.hooks import collect_data_files

block_cipher = None

ENTRY_SCRIPT = "SLayer.py"   
APP_NAME = "SLayer"       

# ---------------------------------------------------------------------------
# EXCLUDES
# Packages commonly pulled in transitively that you almost certainly don't
# need at runtime. Test thoroughly after building — if something breaks with
# an ImportError, remove the offending entry and rebuild.
# ---------------------------------------------------------------------------
excludes = [
    # dev / notebook tooling
    "IPython", "notebook", "jupyter", "jupyter_client", "jupyter_core",
    "pytest", "sphinx", "setuptools", "pip", "wheel",
    # unused GUI toolkits (you're using CTk/Tkinter)
    "PyQt5", "PyQt6", "PySide2", "PySide6", "wx",
    # unused plotting/data (remove from this list if you actually use them)
    "matplotlib", "pandas",
    # unused audio/video backends librosa can pull in
    "IPython.display",
]

# ---------------------------------------------------------------------------
# HIDDEN IMPORTS
# librosa and its deps sometimes lazy-import things PyInstaller's static
# analysis can't see. Add here if you hit runtime ModuleNotFoundErrors.
# ---------------------------------------------------------------------------
hiddenimports = [
    "librosa",
    "soundfile",
    "scipy.signal",
    "scipy.special.cython_special",
    "pooch",  # librosa uses this for example-data fetching; safe to keep even if unused
]

# ---------------------------------------------------------------------------
# DATA FILES
# librosa ships small data files (e.g. example filter banks); customtkinter
# ships its theme JSON files. Both need to be collected explicitly.
# ---------------------------------------------------------------------------
datas = []
datas += collect_data_files("librosa")
datas += collect_data_files("customtkinter")
datas += [("resources", "resources")]  # bundles the whole resources-folder, preserving its name

a = Analysis(
    [ENTRY_SCRIPT],
    pathex=[],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name=APP_NAME,
    debug=False,
    bootloader_ignore_signals=False,
    strip=sys.platform != "win32",   # strip symbols on macOS/Linux only
    upx=True,                         # requires --upx-dir or UPX on PATH
    console=False,                    # set True while debugging, False for release
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=sys.platform != "win32",
    upx=True,
    upx_exclude=[],
    name=APP_NAME,
)

# ---------------------------------------------------------------------------
# macOS only: uncomment to produce a .app bundle on top of the onedir build
# ---------------------------------------------------------------------------
if sys.platform != "win32":
    app = BUNDLE(
        coll,
        name=f"{APP_NAME}.app",
        icon="resources/icon.icns",
        bundle_identifier=None,
    )
