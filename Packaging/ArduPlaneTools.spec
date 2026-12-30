# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller definition for the unsigned native macOS application."""

import os
from pathlib import Path


project_root = Path(SPECPATH).parent
scripts_root = project_root / "Scripts"
version = os.environ.get("APT_VERSION", "1.0.0")
macos_short_version = os.environ.get("APT_MACOS_SHORT_VERSION", version)
macos_bundle_version = os.environ.get("APT_MACOS_BUNDLE_VERSION", version)
source_commit = os.environ.get("APT_SOURCE_COMMIT", "unknown")

analysis = Analysis(
    [str(scripts_root / "gui_app.py")],
    pathex=[str(scripts_root)],
    binaries=[],
    datas=[
        (str(project_root / "Config"), "Config"),
        (str(project_root / "Docs" / "gui_help"), "Docs/gui_help"),
    ],
    hiddenimports=[
        "pymavlink.dialects.v10.ardupilotmega",
        "pymavlink.dialects.v20.ardupilotmega",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "MAVProxy", "PySide6.QtVirtualKeyboard", "lxml.isoschematron",
        "PySide6.QtPdf", "PySide6.QtPdfWidgets",
        "PySide6.QtQml", "PySide6.QtQmlModels", "PySide6.QtQmlWorkerScript",
        "PySide6.QtQuick",
    ],
    noarchive=False,
    optimize=0,
)

# Qt's hook can collect input plugins without a Python import. Neither the
# virtual keyboard nor Schematron is used by APT; retain other Qt plugins and
# lxml.objectify for normal GUI and BIN decoding paths.
def _unused_resource(entry):
    destination = entry[0].replace("\\", "/").lower()
    if entry[2] == "SYMLINK" and destination in (
        "qtpdf", "qtquick", "qtqml", "qtqmlmeta", "qtqmlmodels",
        "qtqmlworkerscript", "qtvirtualkeyboard", "qtvirtualkeyboardqml",
    ):
        return entry[1].replace("\\", "/").lower().startswith(
            f"pyside6/qt/lib/{destination}.framework/"
        )
    for prefix in ("contents/frameworks/", "contents/resources/", "_internal/"):
        if destination.startswith(prefix):
            destination = destination[len(prefix):]
            break
    if destination.startswith("lxml/isoschematron/"):
        return True
    if destination.startswith("pyside6/qt/plugins/virtualkeyboard/"):
        return True
    if destination.startswith("pyside6/plugins/virtualkeyboard/"):
        return True
    if destination.startswith("pyside6/qt/lib/qtvirtualkeyboard.framework/"):
        return True
    if destination.startswith("pyside6/qt/lib/qtvirtualkeyboardqml.framework/"):
        return True
    if destination == "pyside6/qt6virtualkeyboard.dll":
        return True
    if destination in (
        "pyside6/plugins/platforminputcontexts/qtvirtualkeyboardplugin.dll",
        "pyside6/qt/plugins/platforminputcontexts/libqtvirtualkeyboardplugin.dylib",
    ):
        return True
    if destination.startswith("pyside6/qt/lib/qtpdf.framework/"):
        return True
    if destination.startswith(("pyside6/qt/qml/", "pyside6/qt/plugins/qmltooling/")):
        return True
    if destination.startswith("pyside6/") and destination.count("/") == 1:
        module = destination.split("/", 1)[1].split(".", 1)[0]
        if module in (
            "qtpdf", "qtpdfwidgets", "qtqml", "qtqmlmodels",
            "qtqmlworkerscript", "qtquick",
        ) and destination.endswith((".so", ".pyd")):
            return True
    if destination in (
        "pyside6/qt6pdf.dll",
        "pyside6/plugins/imageformats/qpdf.dll",
        "pyside6/qt/plugins/imageformats/libqpdf.dylib",
    ):
        return True
    if destination.startswith("pyside6/qt/lib/"):
        return any(destination.startswith(f"pyside6/qt/lib/{name}.framework/") for name in (
            "qtquick", "qtqml", "qtqmlmeta", "qtqmlmodels", "qtqmlworkerscript",
        ))
    return destination in (
        "pyside6/qt6quick.dll", "pyside6/qt6qml.dll",
        "pyside6/qt6qmlmeta.dll", "pyside6/qt6qmlmodels.dll",
        "pyside6/qt6qmlworkerscript.dll",
    )


analysis.binaries = [entry for entry in analysis.binaries if not _unused_resource(entry)]
analysis.datas = [entry for entry in analysis.datas if not _unused_resource(entry)]

python_archive = PYZ(analysis.pure)

executable = EXE(
    python_archive,
    analysis.scripts,
    [],
    exclude_binaries=True,
    name="ArduPlaneTools",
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

collected = COLLECT(
    executable,
    analysis.binaries,
    analysis.datas,
    strip=False,
    upx=False,
    name="ArduPlaneTools",
)

application = BUNDLE(
    collected,
    name="ArduPlaneTools.app",
    icon=None,
    bundle_identifier="org.arduplanetools.app",
    info_plist={
        "CFBundleDisplayName": "ArduPlaneTools",
        "CFBundleShortVersionString": macos_short_version,
        "CFBundleVersion": macos_bundle_version,
        "APTBuildVersion": version,
        "APTSourceCommit": source_commit,
        "NSHighResolutionCapable": True,
    },
)
