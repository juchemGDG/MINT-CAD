# SPDX-License-Identifier: LGPL-2.1-or-later
"""MINT-CAD-Version: FreeCAD-Version plus MINT-CAD-Stand, z. B. 1.1.4.1.

Für jedes MINT-CAD-Release REVISION erhöhen (bei einer neuen FreeCAD-Version wieder bei 1 beginnen).
Release-Tag auf GitHub: mintcad-<Version>, z. B. mintcad-1.1.4.1. Die Paketskripte unter tools/mintcad
lesen REVISION aus dieser Datei und hängen sie an die Versionsnummer in den Dateinamen an.
"""

REVISION = 2


def version():
    import FreeCAD

    return ".".join(FreeCAD.Version()[:3]) + "." + str(REVISION)
