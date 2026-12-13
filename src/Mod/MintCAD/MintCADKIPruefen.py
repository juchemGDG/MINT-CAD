# SPDX-License-Identifier: LGPL-2.1-or-later
"""MINT-CAD: Konstruktions-Check und Modellbericht (ohne KI).

pruefen(doc)      prüft das Modell nach den fünf Grundregeln (Arbeitsblatt „Konstruieren mit MINT-CAD“):
                  Skizzen geschlossen und vollständig bestimmt, Skizzen auf Basis- oder Bezugsebenen,
                  Fasen und Rundungen am Ende, sinnvolle Namen, ein Bauteil pro Datei, Fehler in der Zeitleiste.
beschreiben(doc)  beschreibt die Zeitleiste als Text. Den schicken die Lernenden an den KI-Tutor, damit er
                  Rückmeldung zu ihrem eigenen Modell geben kann, ohne es selbst zu bauen.

Ohne Oberfläche nutzbar (Test mit FreeCADCmd).
"""

import re

# Lesbare Namen der Feature-Typen
TYPEN = {
    "Sketcher::SketchObject": "Skizze",
    "PartDesign::Pad": "Pad",
    "PartDesign::Pocket": "Tasche",
    "PartDesign::Revolution": "Drehen",
    "PartDesign::Groove": "Nut",
    "PartDesign::Hole": "Bohrung",
    "PartDesign::Fillet": "Rundung",
    "PartDesign::Chamfer": "Fase",
    "PartDesign::Draft": "Formschräge",
    "PartDesign::Thickness": "Aushöhlen",
    "PartDesign::Mirrored": "Spiegeln",
    "PartDesign::LinearPattern": "Muster",
    "PartDesign::PolarPattern": "Kreismuster",
    "PartDesign::MultiTransform": "Mehrfach-Transformation",
    "PartDesign::Plane": "Bezugsebene",
    "PartDesign::Line": "Referenzlinie",
    "PartDesign::Point": "Bezugspunkt",
    "PartDesign::AdditivePipe": "Rohr",
    "PartDesign::AdditiveLoft": "Ausformung",
    "PartDesign::SubtractivePipe": "Rohr (abziehen)",
    "PartDesign::SubtractiveLoft": "Ausformung (abziehen)",
}
EINZAHL = {"Linien": "Linie", "Kreise": "Kreis", "Bögen": "Bogen", "Kurven": "Kurve", "Ellipsen": "Ellipse",
           "Ellipsenbögen": "Ellipsenbogen", "Punkte": "Punkt"}
DRESSUP = ("PartDesign::Fillet", "PartDesign::Chamfer")
EBENEN = {"XY_Plane": "XY-Ebene", "XZ_Plane": "XZ-Ebene", "YZ_Plane": "YZ-Ebene"}
# Vorgabenamen, die man umbenennen sollte (englisch und deutsch, mit oder ohne Nummer)
VORGABE = re.compile(
    r"^(Sketch|Skizze|Pad|Pocket|Tasche|Hole|Bohrung|Revolution|Drehung|Groove|Nut|Fillet|Verrundung|Rundung|"
    r"Chamfer|Fase|Mirrored|Spiegelung|LinearPattern|Muster|PolarPattern|Kreismuster|Body|Körper|Koerper|"
    r"Aufpolsterung|Additive\w*|Subtractive\w*|Datum\w*|DatumPlane|Box|Cylinder|Cube|Würfel|Zylinder)"
    r"\d{0,3}$", re.I)


def _typ(o):
    if o.TypeId.startswith("PartDesign::Additive") and "Pipe" not in o.TypeId and "Loft" not in o.TypeId:
        return "Grundkörper + (%s)" % o.TypeId.split("Additive")[-1]
    if o.TypeId.startswith("PartDesign::Subtractive") and "Pipe" not in o.TypeId and "Loft" not in o.TypeId:
        return "Grundkörper − (%s)" % o.TypeId.split("Subtractive")[-1]
    return TYPEN.get(o.TypeId, o.TypeId.split("::")[-1])


def _mm(x):
    try:
        x = float(getattr(x, "Value", x))
    except Exception:
        return str(x)
    return ("%.2f" % x).rstrip("0").rstrip(".").replace(".", ",") + " mm"


def _grad(x):
    return ("%.1f" % float(getattr(x, "Value", x))).rstrip("0").rstrip(".").replace(".", ",") + "°"


def _invalid(o):
    return "Invalid" in o.State or "Error" in o.State


def _status(o):
    try:
        return o.getStatusString()
    except Exception:
        return ""


def _ist_grundkoerper(o):
    t = o.TypeId
    return ((t.startswith("PartDesign::Additive") or t.startswith("PartDesign::Subtractive"))
            and "Pipe" not in t and "Loft" not in t and "Helix" not in t)


# ------------------------------------------------------------------ Skizzen

def skizzen_info(s):
    """Lage, Inhalt und Zustand einer Skizze."""
    info = {"ebene": "", "art": "", "dof": None, "offen": 0, "konflikt": [], "redundant": [], "geo": {}}
    sup = list(getattr(s, "AttachmentSupport", None) or [])
    mode = getattr(s, "MapMode", "Deactivated")
    if not sup or mode == "Deactivated":
        info["art"] = "frei"
        info["ebene"] = "nicht angebunden (frei im Raum)"
    else:
        obj, subs = sup[0][0], [x for x in (sup[0][1] or []) if x]
        role = getattr(obj, "Role", "")
        if role in EBENEN:
            info["art"] = "basis"
            info["ebene"] = EBENEN[role]
        elif obj.TypeId == "PartDesign::Plane":
            info["art"] = "bezug"
            info["ebene"] = "Bezugsebene „%s“" % obj.Label
        elif subs and subs[0].startswith("Face"):
            info["art"] = "flaeche"
            info["ebene"] = "Fläche %s von „%s“" % (subs[0], obj.Label)
        else:
            info["art"] = "sonst"
            info["ebene"] = "„%s“ %s" % (obj.Label, " ".join(subs))
        off = getattr(s, "AttachmentOffset", None)
        if off is not None and abs(off.Base.z) > 1e-9:
            info["ebene"] += ", um %s verschoben" % _mm(off.Base.z)
    try:
        s.solve()
    except Exception:
        pass
    info["dof"] = getattr(s, "DoF", None)
    info["offen"] = len(getattr(s, "OpenVertices", []) or [])
    for name, key in (("Conflicting", "konflikt"), ("Redundant", "redundant")):
        try:
            info[key] = list(getattr(s, name, []) or [])
        except Exception:
            pass
    geo = {}
    for g in s.Geometry:
        if getattr(g, "Construction", False):
            continue
        n = type(g).__name__
        n = {"LineSegment": "Linien", "Circle": "Kreise", "ArcOfCircle": "Bögen", "BSplineCurve": "Kurven",
             "Ellipse": "Ellipsen", "ArcOfEllipse": "Ellipsenbögen", "Point": "Punkte"}.get(n, n)
        geo[n] = geo.get(n, 0) + 1
    info["geo"] = geo
    return info


# ------------------------------------------------------------------ Features beschreiben

def _feature_text(o):
    t = o.TypeId
    teile = []
    prof = getattr(o, "Profile", None)
    if prof and prof[0] is not None:
        teile.append("aus Skizze „%s“" % prof[0].Label)
    if t in ("PartDesign::Pad", "PartDesign::Pocket"):
        typ = getattr(o, "Type", "Length")
        if typ in ("ThroughAll",):
            teile.append("durch alles")
        elif typ in ("UpToFirst", "UpToFace", "UpToShape"):
            teile.append("bis %s" % typ.replace("UpTo", "zu "))
        else:
            teile.append("Länge %s" % _mm(o.Length))
        side = getattr(o, "SideType", "One side")
        if side == "Symmetric":
            teile.append("symmetrisch")
        elif side == "Two sides":
            teile.append("zweiseitig")
        if getattr(o, "Reversed", False):
            teile.append("umgekehrt")
    elif t in ("PartDesign::Revolution", "PartDesign::Groove"):
        ax = getattr(o, "ReferenceAxis", None)
        if ax and ax[0] is not None:
            teile.append("Achse %s %s" % (ax[0].Label, " ".join(ax[1] or [])))
        teile.append("Winkel %s" % _grad(o.Angle))
    elif t == "PartDesign::Hole":
        if getattr(o, "Threaded", False):
            teile.append("Gewinde %s" % str(o.ThreadSize).split("x")[0])
        else:
            teile.append("Ø %s" % _mm(o.Diameter))
        teile.append("durch alles" if o.DepthType == "ThroughAll" else "Tiefe %s" % _mm(o.Depth))
        if getattr(o, "HoleCutType", "None") != "None":
            teile.append({"Counterbore": "Zylindersenkung", "Countersink": "Kegelsenkung"}.get(o.HoleCutType,
                                                                                               o.HoleCutType))
    elif t in DRESSUP:
        base = getattr(o, "Base", None)
        n = len(base[1]) if base and base[1] else 0
        wert = _mm(o.Radius) if t == "PartDesign::Fillet" else _mm(o.Size)
        teile.append("%d Kante%s, %s" % (n, "" if n == 1 else "n", wert))
    elif t in ("PartDesign::Mirrored", "PartDesign::LinearPattern", "PartDesign::PolarPattern"):
        orig = [x.Label for x in (getattr(o, "Originals", None) or [])]
        teile.append("von %s" % ", ".join("„%s“" % x for x in orig) if orig else "ohne Original")
        if hasattr(o, "Occurrences"):
            teile.append("%d Stück" % o.Occurrences)
    elif _ist_grundkoerper(o):
        teile.append("ohne Skizze")
    return ", ".join(teile)


def beschreiben(doc):
    """Zeitleiste aller Körper als Text (für den KI-Tutor). Keine Geometrie-Koordinaten, nur der Aufbau."""
    if doc is None:
        return "Kein Dokument geöffnet."
    zeilen = []
    bodies = [o for o in doc.Objects if o.TypeId == "PartDesign::Body"]
    for b in bodies:
        zeilen.append("Körper „%s“:" % b.Label)
        group = list(b.Group)
        if not group:
            zeilen.append("  (leer)")
        for i, o in enumerate(group, 1):
            if o.TypeId == "Sketcher::SketchObject":
                si = skizzen_info(o)
                inhalt = ", ".join("%d %s" % (n, EINZAHL.get(k, k) if n == 1 else k)
                                   for k, n in si["geo"].items()) or "leer"
                zustand = []
                if si["dof"] == 0 and not si["konflikt"] and not si["redundant"]:
                    zustand.append("vollständig bestimmt")
                elif si["dof"] is not None:
                    zustand.append("noch %d Freiheitsgrad%s" % (si["dof"], "" if si["dof"] == 1 else "e"))
                if si["konflikt"]:
                    zustand.append("widersprüchliche Bedingungen")
                if si["redundant"]:
                    zustand.append("doppelte Bedingungen")
                if si["offen"]:
                    zustand.append("%d offene Enden" % si["offen"])
                zeilen.append("  %d. Skizze „%s“ auf %s: %s; %s" % (i, o.Label, si["ebene"], inhalt,
                                                                   ", ".join(zustand)))
            else:
                text = _feature_text(o)
                zeilen.append("  %d. %s „%s“%s" % (i, _typ(o), o.Label, ": " + text if text else ""))
            if _invalid(o):
                zeilen.append("     FEHLER: %s" % (_status(o) or "konnte nicht berechnet werden"))
        tip = getattr(b, "Tip", None)
        if tip is not None and group and tip is not group[-1]:
            zeilen.append("  Arbeitsposition (Tip) steht bei „%s“, nicht am Ende." % tip.Label)
        try:
            shp = b.Shape
            if not shp.isNull() and shp.Solids:
                try:   # genau, ohne Darstellungsdreiecke (BoundBox ist bei Kreisen etwas zu klein)
                    bb = shp.optimalBoundingBox(False, False)
                except Exception:
                    bb = shp.BoundBox
                zeilen.append("  Ergebnis: %s × %s × %s (x × y × z), Volumen %.0f mm³" % (
                    _mm(bb.XLength), _mm(bb.YLength), _mm(bb.ZLength), shp.Volume))
        except Exception:
            pass
    andere = [o for o in doc.Objects if o.TypeId.startswith("Part::") and o.TypeId != "Part::Part2DObjectPython"
              and not o.getParentGeoFeatureGroup()]
    for o in andere:
        zeilen.append("Einzelobjekt „%s“ (%s) außerhalb eines Körpers" % (o.Label, o.TypeId.split("::")[-1]))
    if not zeilen:
        return "Das Dokument „%s“ enthält noch keinen Körper." % doc.Label
    return "\n".join(zeilen)


# ------------------------------------------------------------------ Konstruktions-Check

def pruefen(doc):
    """Liste von (art, text, objektname): art = "error", "warn", "ok" oder "info". Gibt Hinweise, keine Lösung."""
    out = []
    if doc is None:
        return [("info", "Kein Dokument geöffnet.", "")]
    bodies = [o for o in doc.Objects if o.TypeId == "PartDesign::Body"]
    if not bodies:
        return [("info", "Noch kein Körper. Regel 1: Erst planen, dann Körper anlegen und eine Skizze auf einer "
                         "Basisebene beginnen.", "")]

    # Fehler zuerst: das erste fehlerhafte Element der Zeitleiste
    for b in bodies:
        for o in b.Group:
            if _invalid(o):
                out.append(("error", "„%s“ hat einen Fehler (%s). Fang beim ersten fehlerhaften Element in der "
                                     "Zeitleiste an." % (o.Label, _status(o) or "nicht berechenbar"), o.Name))
                break

    skizzen = [o for b in bodies for o in b.Group if o.TypeId == "Sketcher::SketchObject"]
    gruen = 0
    for s in skizzen:
        si = skizzen_info(s)
        benutzt = any(getattr(x, "Profile", None) and x.Profile[0] is s for x in s.InList)
        if si["offen"] and benutzt:
            out.append(("error", "Skizze „%s“ ist nicht geschlossen (%d offene Enden). Ein Pad oder eine Tasche "
                                 "braucht einen geschlossenen Umriss." % (s.Label, si["offen"]), s.Name))
        if si["konflikt"]:
            out.append(("error", "Skizze „%s“ hat widersprüchliche Bedingungen. Lösche die zuletzt gesetzte."
                        % s.Label, s.Name))
        elif si["redundant"]:
            out.append(("warn", "Skizze „%s“ hat doppelte Bedingungen. Eine davon ist überflüssig." % s.Label,
                        s.Name))
        if si["dof"] and si["dof"] > 0:
            out.append(("warn", "Skizze „%s“ ist noch nicht vollständig bestimmt (%d Freiheitsgrade). Welche Lage "
                                "oder welches Maß fehlt noch? (Regel 3)" % (s.Label, si["dof"]), s.Name))
        elif si["dof"] == 0 and not si["konflikt"]:
            gruen += 1
        if si["art"] == "frei":
            out.append(("warn", "Skizze „%s“ ist an keine Ebene gebunden. Lege sie auf eine Basisebene (XY, XZ, YZ) "
                                "oder eine Bezugsebene." % s.Label, s.Name))
        elif si["art"] == "flaeche":
            out.append(("info", "Skizze „%s“ liegt auf %s. Ändert sich das Modell davor, kann sie springen. Robuster: "
                                "Basisebene mit Abstand oder Bezugsebene." % (s.Label, si["ebene"]), s.Name))
    if skizzen and gruen == len(skizzen):
        out.append(("ok", "Alle %d Skizzen sind vollständig bestimmt." % len(skizzen), ""))

    for b in bodies:
        group = [o for o in b.Group if o.TypeId != "Sketcher::SketchObject" and not o.TypeId.startswith("App::")]
        solid = [o for o in group if o.TypeId not in ("PartDesign::Plane", "PartDesign::Line", "PartDesign::Point")]
        # Fasen und Rundungen ans Ende
        for i, o in enumerate(solid):
            if o.TypeId in DRESSUP:
                spaeter = [x for x in solid[i + 1:] if x.TypeId not in DRESSUP]
                if spaeter:
                    out.append(("info", "„%s“ (%s) steht vor „%s“. Regel 2: Fasen und Rundungen möglichst zuletzt – "
                                        "ist das hier Absicht?" % (o.Label, _typ(o), spaeter[0].Label), o.Name))
        for o in solid:
            if _ist_grundkoerper(o):
                out.append(("info", "„%s“ ist ein Grundkörper ohne Skizze. Mit Skizze + Pad/Tasche/Drehen lassen sich "
                                    "Maße später leichter ändern." % o.Label, o.Name))
        tip = getattr(b, "Tip", None)
        if tip is not None and solid and tip is not solid[-1] and tip in solid:
            out.append(("warn", "In „%s“ steht die Arbeitsposition (Tip) bei „%s“. Die Elemente danach zählen nicht "
                                "zum Ergebnis." % (b.Label, tip.Label), b.Name))

    # Namen (Regel 4)
    namenlos = [o for b in bodies for o in [b] + list(b.Group)
                if not o.TypeId.startswith("App::") and VORGABE.match(o.Label.strip())]
    if namenlos:
        beispiele = ", ".join("„%s“" % o.Label for o in namenlos[:4]) + (" …" if len(namenlos) > 4 else "")
        out.append(("info", "%d Element%s mit Vorgabenamen: %s – benenne sie nach ihrer Aufgabe (z. B. „Achsbohrung“). "
                            "Regel 4" % (len(namenlos), "" if len(namenlos) == 1 else "e", beispiele), namenlos[0].Name))
    elif bodies:
        out.append(("ok", "Alle Elemente haben sprechende Namen.", ""))

    # Ein Bauteil pro Datei (Regel 4)
    if len(bodies) > 1:
        out.append(("info", "Die Datei enthält %d Körper. Regel 4: ein Bauteil pro Datei – Baugruppen setzt man im "
                            "Arbeitsbereich Assembly aus einzelnen Dateien zusammen." % len(bodies), ""))
    if not any(k == "error" for k, _t, _n in out):
        out.append(("ok", "Keine Fehler in der Zeitleiste.", ""))
    return out


def als_text(befunde):
    sym = {"error": "✖", "warn": "⚠", "ok": "✔", "info": "ℹ"}
    return "\n".join("%s %s" % (sym.get(k, "-"), t) for k, t, _n in befunde)
