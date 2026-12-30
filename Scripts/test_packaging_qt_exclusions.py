"""Check PyInstaller exclusion policy without performing a native build."""

import ast
from pathlib import Path

import pytest

SPECS = ("ArduPlaneTools.spec", "ArduPlaneTools-Windows.spec")
PACKAGING = Path(__file__).resolve().parents[1] / "Packaging"


def _policy(spec):
    tree = ast.parse((PACKAGING / spec).read_text(encoding="utf-8"))
    analysis = next(n for n in ast.walk(tree) if isinstance(n, ast.Call)
                    and isinstance(n.func, ast.Name) and n.func.id == "Analysis")
    excludes = ast.literal_eval(next(k.value for k in analysis.keywords if k.arg == "excludes"))
    function = next(n for n in tree.body if isinstance(n, ast.FunctionDef)
                    and n.name == "_unused_resource")
    scope = {}
    exec(compile(ast.Module(body=[function], type_ignores=[]), spec, "exec"), scope)  # noqa: S102
    return set(excludes), scope["_unused_resource"]


@pytest.mark.parametrize("spec", SPECS)
def test_python_modules(spec):
    excludes, _ = _policy(spec)
    assert {"MAVProxy", "PySide6.QtVirtualKeyboard", "lxml.isoschematron",
            "PySide6.QtPdf", "PySide6.QtPdfWidgets", "PySide6.QtQml",
            "PySide6.QtQmlModels", "PySide6.QtQmlWorkerScript", "PySide6.QtQuick"} <= excludes
    assert not {"PySide6.QtCore", "PySide6.QtGui", "PySide6.QtWidgets"} & excludes


@pytest.mark.parametrize("spec", SPECS)
@pytest.mark.parametrize("path", ("Contents/Frameworks/PySide6/Qt/lib/QtPdf.framework/Versions/A/QtPdf",
    "Contents/Frameworks/PySide6/Qt/plugins/imageformats/libqpdf.dylib", "_internal/PySide6/Qt6Pdf.dll",
    "_internal/PySide6/plugins/imageformats/qpdf.dll", "PySide6/QtPdf.abi3.so",
    "Contents/Frameworks/PySide6/Qt/lib/QtQuick.framework/Versions/A/QtQuick",
    "Contents/Frameworks/PySide6/Qt/lib/QtQml.framework/Versions/A/QtQml",
    "Contents/Frameworks/PySide6/Qt/lib/QtQmlMeta.framework/Versions/A/QtQmlMeta",
    "Contents/Frameworks/PySide6/Qt/lib/QtQmlModels.framework/Versions/A/QtQmlModels",
    "Contents/Frameworks/PySide6/Qt/lib/QtQmlWorkerScript.framework/Versions/A/QtQmlWorkerScript",
    "_internal/PySide6/Qt6Quick.dll", "_internal/PySide6/Qt6Qml.dll", "_internal/PySide6/Qt6QmlMeta.dll",
    "_internal/PySide6/Qt6QmlModels.dll", "_internal/PySide6/Qt6QmlWorkerScript.dll",
    "PySide6/QtQml.abi3.so", "PySide6/QtQuick.pyd", "PySide6/Qt/qml/QtQuick/Controls/plugin.dll"))
def test_excluded_paths(spec, path):
    _, unused = _policy(spec)
    assert unused((path, "source", "BINARY"))


@pytest.mark.parametrize("spec", SPECS)
@pytest.mark.parametrize("path", ("_internal/PySide6/Qt6Core.dll", "_internal/PySide6/Qt6Widgets.dll",
    "_internal/PySide6/plugins/platforms/qwindows.dll", "_internal/PySide6/plugins/imageformats/qpng.dll",
    "_internal/PySide6/plugins/imageformats/qjpeg.dll", "_internal/matplotlib/mpl-data/images/back.pdf",
    "PySide6/QtQuicklyDifferent.pyd", "PySide6/plugins/imageformats/qpdf2.dll", "unrelated/virtualkeyboard-notes.txt"))
def test_retained_paths(spec, path):
    _, unused = _policy(spec)
    assert not unused((path, "source", "BINARY"))


@pytest.mark.parametrize("name", (
    "QtPdf", "QtQuick", "QtQml", "QtQmlMeta", "QtQmlModels",
    "QtQmlWorkerScript", "QtVirtualKeyboard", "QtVirtualKeyboardQml",
))
def test_macos_removed_framework_aliases(name):
    _, unused = _policy(SPECS[0])
    assert unused((name, f"PySide6/Qt/lib/{name}.framework/Versions/A/{name}", "SYMLINK"))
    assert not unused((name, f"unrelated/{name}.framework/Versions/A/{name}", "SYMLINK"))


def test_macos_retained_framework_alias():
    _, unused = _policy(SPECS[0])
    assert not unused(("QtGui", "PySide6/Qt/lib/QtGui.framework/Versions/A/QtGui", "SYMLINK"))
