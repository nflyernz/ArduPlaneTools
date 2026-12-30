# Third-party notices for prospective APT distributions

This is a source-side inventory and notice draft for APT at `d280e898`.
The exact notice set for a release must be reconciled with each frozen macOS
and Windows manifest. Installed packages are not automatically distributed.
APT's own GPL-3.0-or-later terms are in `LICENSE`; historical MIT terms remain
in `LICENSE-MIT-HISTORICAL.txt`.

`THIRD-PARTY-LICENSES/` contains available version-matched wheel/source licence
texts for Python dependencies, the PyInstaller 6.22.3 COPYING file,
Matplotlib font notices and canonical FSF LGPLv3/Apache-2.0 texts. The
repository GPLv3 text was compared byte-for-byte with the FSF plain-text
original at `https://www.gnu.org/licenses/gpl-3.0.txt`. These texts are a
preparation set; Qt/PySide6, CPython, OpenSSL and native subcomponent notices
still need exact release-source matching before binary distribution. The
installed pyserial 3.5 wheel has no separate licence file; retrieve its
authoritative source licence before treating this set as complete.

| Component (pinned version) | Licence evidence and attribution | Expected role / distribution duty |
| --- | --- | --- |
| pymavlink 2.4.49 | File headers: `mavutil.py` LGPL-3.0-or-later; `mavexpression.py`, `mavextra.py`, `DFReader.py`, `CSVReader.py`, `generator/mavgen.py` GPL-3.0-or-later; `generator/mavcrc.py` LGPL-3.0-or-later; `rotmat.py` LGPL-2.1-or-later. Generated dialects described upstream as MIT. Wheel `COPYING` alone does not describe this mixture. Copyright ArduPilot contributors, as retained in each source file. | Runtime BIN parsing; matching source, copyright and GPL/LGPL notices, plus applicable replacement/relink provisions. |
| PySide6, PySide6_Essentials, PySide6_Addons, shiboken6 6.12.0 | Qt for Python wheel licence choices: LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only; Qt Company and contributors. Exact Qt modules have their own terms. | Runtime GUI/native Qt. Select compatible terms per module, provide notices/source and a viable LGPL replacement route where chosen. |
| PySide6_Pdf, PySide6_WebEngine 6.12.0.140 | Installed with PySide6; Qt PDF has LGPLv3/GPLv2 choices and PDFium notices. WebEngine was not found in prior macOS beta. | Inclusion and exact native licence scope require frozen-manifest check. |
| pandas 3.0.3; NumPy 2.5.0 | pandas BSD-3-Clause; NumPy BSD-3-Clause plus included third-party notices under wheel `licenses/`. Copyright respective contributors. | Runtime data processing; retain notices, native-library attribution. |
| Matplotlib 3.11.0 | Matplotlib licence and bundled DejaVu/STIX font notices; copyright respective contributors. | Range-walk PNG rendering; preserve font and native notices. |
| contourpy 1.3.3; cycler 0.12.1; fonttools 4.63.0; kiwisolver 1.5.0 | Respectively BSD-3-Clause, BSD-like, MIT, BSD-like; package source licence files and contributor copyrights. | Plotting dependencies when frozen; retain exact licence texts. |
| pillow 12.3.0; packaging 26.2; pyparsing 3.3.2 | Pillow MIT-CMU plus native codecs; packaging Apache-2.0 OR BSD-2-Clause; pyparsing MIT. Source licence files/copyright holders. | Runtime/transitive candidates; native codec and dual-licence choices require release review. |
| python-dateutil 2.9.0.post0; six 1.17.0 | dateutil Apache-2.0 OR BSD-3-Clause by contribution; six MIT. Package licence files and contributor copyrights. | Data dependencies; retain notices for frozen content. |
| lxml 6.1.1; fastcrc 0.3.6 | lxml BSD-3-Clause with `LICENSES.txt` exceptions, copyright Infrae and named contributors; fastcrc MIT, package `LICENSE`. lxml wheel embeds libxml2 2.14.6 and libxslt 1.1.43. | Runtime pymavlink dependencies. Retain lxml notices and investigate embedded libiconv/LGPL-2.1 and linked codecs/relink materials. |
| pyserial 3.5; pynmeagps 1.1.5; PyYAML 6.0.3 | BSD-3-Clause, BSD-3-Clause, MIT respectively; package licence/source copyright notices. | Pinned dependencies; verify frozen inclusion. PyYAML is directly used by APT. |
| CPython 3.13.x; OpenSSL 3.x | PSF License v2 and Apache-2.0 respectively, with their copyright and notices. Exact runtime patch/native builds must be read from each artifact. | Embedded runtime/crypto; include notices and source/build provenance as required. |
| PyInstaller 6.22.3; pyinstaller-hooks-contrib 2026.8 | PyInstaller GPL-2.0-or-later with bootloader distribution exception; hooks include GPL build hooks and Apache-2.0 runtime hooks. PyInstaller source `COPYING` and bootloader exception control. | Primarily build-only; bootloader and any runtime hooks are distributed. Exception does not waive obligations for bundled application dependencies. |

The prior beta carried MAVProxy 1.8.74, Qt Virtual Keyboard, and lxml
Schematron resources. Current specs intend to exclude them; their absence
from a new frozen package is **unverified**. Do not carry their prior-beta
notices into a future asset list without first inspecting that asset, and do
not treat the exclusions as a cure for historical binaries.

## Native and resource inventory still requiring release matching

Prior macOS manifest includes QtCore/Gui/Widgets, QtPDF, Qml/Quick, DBus,
Network, OpenGL and Svg frameworks, Qt platform/image/TLS plugins, Python,
OpenSSL, Pillow codecs (`libavif`, JPEG, LCMS, OpenJPEG, TIFF, WebP), X11/XCB,
zlib-ng, lzma and ncurses. Windows prior manifest includes Qt DLLs/plugins,
NumPy OpenBLAS, Visual C/UCRT, OpenGL software renderer, codecs and Python.
The exact component versions, licences, source archives, modifications and
system-library classifications are not established by these prior manifests.
The project's `Config/` and `Docs/gui_help/` resources are APT-controlled;
Matplotlib fonts and dependency data need their original notices.

## Next distribution phase

Generate a per-platform frozen bill of materials, including the Python
archive, plugins, native libraries and data. Match each item to the actual
wheel/source version and licence text. Supply corresponding source and build
scripts for GPL-bearing components and APT, record LGPL library replacement
or relink instructions, and provide each release's required notices and source
access route alongside the binary. Check the macOS re-signing route for
replaced libraries. Review lxml's libiconv linkage and Qt PDF/PDFium terms.
Do not claim distribution compliance until these materials are present and
verified against both finished packages.
