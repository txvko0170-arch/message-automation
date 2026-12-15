# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for the Windows desktop build (onedir)."""

from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files

APP_NAME = "OmniReach"
FONTS = Path("omnireach/assets/fonts")

datas = [(str(path), "omnireach/assets/fonts") for path in FONTS.glob("*.ttf")]

# Qt WebEngine ships its own Chromium runtime (resources, locales, ICU).
# PyInstaller's PySide6 hooks collect it; these imports only make sure the
# modules are part of the analysis even though they are imported lazily.
hiddenimports = [
    "PySide6.QtWebEngineWidgets",
    "PySide6.QtWebEngineCore",
    "PySide6.QtWebChannel",
    "PySide6.QtNetwork",
    "PySide6.QtPrintSupport",
    "PySide6.QtTest",
]

a = Analysis(
    ["main.py"],
    pathex=[],
    binaries=[],
    datas=datas + collect_data_files("PySide6"),
    hiddenimports=hiddenimports,
    hookspath=[],
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)

pyz = PYZ(a.pure)

VERSION_FILE = Path("version_info.txt")

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name=APP_NAME,
    version=str(VERSION_FILE) if VERSION_FILE.exists() else None,
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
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
    name=APP_NAME,
)
