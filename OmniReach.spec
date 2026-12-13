# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for the Windows desktop build (onedir)."""

from pathlib import Path

APP_NAME = "OmniReach"
FONTS = Path("omnireach/assets/fonts")

datas = [(str(path), "omnireach/assets/fonts") for path in FONTS.glob("*.ttf")]

a = Analysis(
    ["main.py"],
    pathex=[],
    binaries=[],
    datas=datas,
    hiddenimports=["openpyxl"],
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
