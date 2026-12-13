# SPDX-License-Identifier: LGPL-2.1-or-later
"""MINT-CAD: Bausteine für Konstruktions-Skripte (KI-Assistent und Musterlösungen).

Ein Skript arbeitet damit wie man in der Oberfläche konstruiert:
    1. Körper anlegen,
    2. Skizze auf einer Basisebene (XY, XZ, YZ) des Körpers, Umriss zeichnen,
    3. Feature: Pad, Tasche, Drehen, Nut oder Bohrung,
    4. zuletzt Rundung und Fase.

Jede Skizze ist an eine Basisebene gebunden und vollständig bestimmt (in der Oberfläche grün):
Lage und Größe jedes Elements stehen als Maße in der Skizze. Ein Doppelklick auf die Skizze in der
Zeitleiste zeigt sie so, wie sie die Lernenden selbst gezeichnet hätten.

Beispiel:
    import MintCADBau as cad
    koerper = cad.koerper("Plaettchen")
    grundriss = cad.skizze(koerper, "Grundriss", "XY")
    cad.rechteck_mitte(grundriss, 0, 0, 60, 20)
    cad.pad(koerper, "Platte", grundriss, 3)
    loch = cad.skizze(koerper, "Lochbild", "XY", abstand=3)
    cad.punkt(loch, -24, 0)
    cad.bohrung(koerper, "Loch", loch, 5)

Koordinaten der Skizze (u, v) je Ebene:
    XY: u = x, v = y, Normale +z (Draufsicht)
    XZ: u = x, v = z, Normale −y (Vorderansicht)
    YZ: u = y, v = z, Normale +x (Seitenansicht von rechts)
„abstand“ verschiebt die Skizze entlang der Normalen. Pad wächst in Richtung der Normalen,
Tasche und Bohrung schneiden gegen die Normale.
"""

import math

import FreeCAD as App
import Part
import Sketcher

V = App.Vector
EBENEN = ("XY", "XZ", "YZ")
ACHSEN = {"X": "X_Axis", "Y": "Y_Axis", "Z": "Z_Axis"}
SCHRIFTART = "Mod/TechDraw/Resources/fonts/osifont-lgpl3fe.ttf"
_TOL = 1e-7


# ------------------------------------------------------------------ Körper und Skizze

def _doc():
    doc = App.ActiveDocument
    if doc is None:
        raise RuntimeError("Kein Dokument geöffnet.")
    return doc


def koerper(name="Koerper"):
    """Neuer Körper (PartDesign::Body). Ein Körper = ein Bauteil."""
    k = _doc().addObject("PartDesign::Body", _intern(name))
    k.Label = name
    return k


def _origin(k, rolle):
    for f in k.Origin.OriginFeatures:
        if getattr(f, "Role", "") == rolle:
            return f
    raise ValueError("Basiselement %s fehlt im Körper %s." % (rolle, k.Label))


def skizze(k, name, ebene="XY", abstand=0):
    """Skizze auf der Basisebene „XY“, „XZ“ oder „YZ“ des Körpers, um „abstand“ mm entlang der Normalen
    verschoben (z. B. auf die Oberseite einer Platte: abstand = dicke)."""
    ebene = str(ebene).upper()
    if ebene not in EBENEN:
        raise ValueError("Ebene muss XY, XZ oder YZ sein, nicht „%s“." % ebene)
    s = k.newObject("Sketcher::SketchObject", _intern(name))
    s.Label = name
    s.AttachmentSupport = [(_origin(k, ebene + "_Plane"), "")]
    s.MapMode = "FlatFace"
    s.AttachmentOffset = App.Placement(V(0, 0, abstand), App.Rotation())
    return s


def _intern(name):
    """Interner Objektname: nur Buchstaben, Ziffern und _ (der sichtbare Name bleibt unverändert)."""
    ersatz = {"ä": "ae", "ö": "oe", "ü": "ue", "Ä": "Ae", "Ö": "Oe", "Ü": "Ue", "ß": "ss"}
    out = "".join(ersatz.get(c, c) if (c.isalnum() and c.isascii()) or c in ersatz else "_" for c in name)
    return out if out and not out[0].isdigit() else "_" + out


# ------------------------------------------------------------------ Skizzen-Elemente (vollständig bestimmt)

def _K(*args):
    return Sketcher.Constraint(*args)


def _fest(g, pos, u, v):
    """Randbedingungen, die den Punkt (g, pos) auf die Lage (u, v) bemaßen (bezogen auf den Ursprung)."""
    if abs(u) < _TOL and abs(v) < _TOL:
        return [_K("Coincident", g, pos, -1, 1)]
    out = [_K("PointOnObject", g, pos, -2) if abs(u) < _TOL else _K("DistanceX", -1, 1, g, pos, float(u))]
    out.append(_K("PointOnObject", g, pos, -1) if abs(v) < _TOL else _K("DistanceY", -1, 1, g, pos, float(v)))
    return out


def _einfuegen(s, geos, bedingungen):
    """Geometrie und Randbedingungen gebündelt einfügen: Die Skizze wird nur einmal gelöst (schnell,
    auch bei vielen Elementen). bedingungen(n) liefert die Liste mit n = Index der ersten neuen Geometrie."""
    n = s.GeometryCount
    s.addGeometry(geos)
    s.addConstraint(bedingungen(n))
    return list(range(n, n + len(geos)))


def rechteck(s, u0, v0, u1, v1):
    """Rechteck mit den Ecken (u0, v0) und (u1, v1): waagerecht/senkrecht, Breite, Höhe und Lage bemaßt."""
    u0, u1 = sorted((float(u0), float(u1)))
    v0, v1 = sorted((float(v0), float(v1)))
    if u1 - u0 < _TOL or v1 - v0 < _TOL:
        raise ValueError("Rechteck mit Breite oder Höhe 0 in Skizze %s." % s.Label)
    p = [V(u0, v0, 0), V(u1, v0, 0), V(u1, v1, 0), V(u0, v1, 0)]

    def bed(n):
        out = [_K("Coincident", n + i, 2, n + (i + 1) % 4, 1) for i in range(4)]
        out += [_K(art, n + i) for i, art in enumerate(("Horizontal", "Vertical", "Horizontal", "Vertical"))]
        out += [_K("DistanceX", n, 1, n, 2, u1 - u0), _K("DistanceY", n + 1, 1, n + 1, 2, v1 - v0)]
        return out + _fest(n, 1, u0, v0)
    return _einfuegen(s, [Part.LineSegment(p[i], p[(i + 1) % 4]) for i in range(4)], bed)


def rechteck_mitte(s, um, vm, breite, hoehe):
    """Rechteck mit der Mitte (um, vm), „breite“ in u- und „hoehe“ in v-Richtung."""
    return rechteck(s, um - breite / 2, vm - hoehe / 2, um + breite / 2, vm + hoehe / 2)


def kreis(s, u, v, durchmesser):
    """Kreis mit Mittelpunkt (u, v) und Durchmesser (bemaßt)."""
    if durchmesser <= 0:
        raise ValueError("Kreis mit Durchmesser %g in Skizze %s." % (durchmesser, s.Label))
    geo = Part.Circle(V(u, v, 0), V(0, 0, 1), durchmesser / 2)
    return _einfuegen(s, [geo], lambda n: [_K("Diameter", n, float(durchmesser))] + _fest(n, 3, u, v))[0]


def punkt(s, u, v):
    """Mittelpunkt einer Bohrung (für bohrung()). Ein kleiner Kreis, dessen Mitte die Bohrung setzt."""
    return kreis(s, u, v, 1)


def vieleck(s, punkte):
    """Geschlossener Linienzug durch die Punkte [(u, v), …]; jede Ecke ist bemaßt."""
    pts = []
    for u, v in punkte:
        q = (float(u), float(v))
        if not pts or abs(q[0] - pts[-1][0]) > _TOL or abs(q[1] - pts[-1][1]) > _TOL:
            pts.append(q)
    if len(pts) > 1 and abs(pts[0][0] - pts[-1][0]) < _TOL and abs(pts[0][1] - pts[-1][1]) < _TOL:
        pts.pop()
    k = len(pts)
    if k < 3:
        raise ValueError("Ein Vieleck braucht mindestens 3 verschiedene Punkte (Skizze %s)." % s.Label)
    geos = [Part.LineSegment(V(pts[i][0], pts[i][1], 0), V(pts[(i + 1) % k][0], pts[(i + 1) % k][1], 0))
            for i in range(k)]

    def bed(n):
        out = [_K("Coincident", n + i, 2, n + (i + 1) % k, 1) for i in range(k)]
        for i, (u, v) in enumerate(pts):
            out += _fest(n + i, 1, u, v)
        return out
    return _einfuegen(s, geos, bed)


def sechseck(s, um, vm, schluesselweite, drehung=0):
    """Regelmäßiges Sechseck um (um, vm); „schluesselweite“ = Abstand gegenüberliegender Seiten.
    drehung = 0: eine Spitze zeigt nach oben."""
    r = schluesselweite / math.sqrt(3)
    return vieleck(s, [(um + r * math.cos(math.radians(30 + 60 * i + drehung)),
                        vm + r * math.sin(math.radians(30 + 60 * i + drehung))) for i in range(6)])


def schrift(s, text, hoehe, u, v):
    """Umriss eines Textes, „hoehe“ mm hoch, mittig um (u, v). Die Buchstaben sind als Block fixiert."""
    text = str(text).strip()
    if not text:
        return []
    font = App.getResourceDir() + SCHRIFTART
    zeichen = [w for z in Part.makeWireString(text, font, hoehe, 0) for w in z]
    if not zeichen:
        return []
    umriss = Part.makeCompound(zeichen)
    umriss.scale(hoehe / umriss.BoundBox.YLength)
    mitte = umriss.BoundBox.Center
    umriss.translate(V(u - mitte.x, v - mitte.y, 0))
    geos = []
    for kante in umriss.Edges:
        if isinstance(kante.Curve, Part.Line):
            geo = Part.LineSegment(kante.Vertexes[0].Point, kante.Vertexes[-1].Point)
        else:
            geo = kante.Curve.copy()
            geo.segment(kante.FirstParameter, kante.LastParameter)
        geos.append(geo)
    return _einfuegen(s, geos, lambda n: [_K("Block", n + i) for i in range(len(geos))])


# ------------------------------------------------------------------ Features

def _profil(f, sk, refine=True):
    f.Profile = sk
    if refine and hasattr(f, "Refine"):
        f.Refine = True
    sk.Visibility = False
    return f


def _neu(k, typ, name):
    f = k.newObject(typ, _intern(name))
    f.Label = name
    return f


def pad(k, name, sk, laenge, beidseitig=False, umkehren=False):
    """Skizze „laenge“ mm in Richtung der Normalen aufpolstern.
    beidseitig=True: symmetrisch zur Skizze; umkehren=True: in die Gegenrichtung."""
    f = _profil(_neu(k, "PartDesign::Pad", name), sk)
    f.Length = laenge
    f.SideType = "Symmetric" if beidseitig else "One side"
    f.Reversed = bool(umkehren)
    return f


def tasche(k, name, sk, tiefe=None, beidseitig=False, umkehren=False):
    """Skizze aus dem Körper herausschneiden, „tiefe“ mm gegen die Normale; tiefe=None: durch alles."""
    f = _profil(_neu(k, "PartDesign::Pocket", name), sk)
    if tiefe is None:
        f.Type = "ThroughAll"
    else:
        f.Length = tiefe
    f.SideType = "Symmetric" if beidseitig else "One side"
    f.Reversed = bool(umkehren)
    return f


def _skizzenachse(sk, achse):
    achse = str(achse).upper()
    if achse not in ("V", "H"):
        raise ValueError("Achse muss „V“ (senkrechte Skizzenachse) oder „H“ (waagerechte) sein.")
    return (sk, ["V_Axis" if achse == "V" else "H_Axis"])


def drehen(k, name, sk, winkel=360, achse="V"):
    """Halben Längsschnitt um eine Achse der Skizze drehen (Rad, Achse, Knopf).
    achse = „V“: senkrechte Skizzenachse (u = 0), „H“: waagerechte (v = 0)."""
    f = _profil(_neu(k, "PartDesign::Revolution", name), sk)
    f.ReferenceAxis = _skizzenachse(sk, achse)
    f.Angle = winkel
    return f


def nut(k, name, sk, winkel=360, achse="V"):
    """Umlaufende Rille: Querschnitt um eine Achse der Skizze drehen und abziehen."""
    f = _profil(_neu(k, "PartDesign::Groove", name), sk)
    f.ReferenceAxis = _skizzenachse(sk, achse)
    f.Angle = winkel
    return f


def bohrung(k, name, sk, durchmesser, tiefe=None, gewinde=None, senkung=None, senktiefe=None,
            kegelsenkung=None):
    """Bohrung an jedem Kreismittelpunkt der Skizze, gegen die Normale.
    tiefe=None: durch alles. gewinde=„M4“: Gewindebohrung (Durchmesser aus der Norm).
    senkung=Ø und senktiefe=mm: Zylindersenkung; kegelsenkung=Ø: Senkung für Senkkopfschrauben."""
    _doc().recompute()  # Gewinde- und Senkungsdaten brauchen den fertig berechneten Körper davor
    f = _profil(_neu(k, "PartDesign::Hole", name), sk, refine=False)
    if gewinde:
        f.Threaded = True
        f.ThreadType = "ISOMetricProfile"
        groessen = f.getEnumerationsOfProperty("ThreadSize")
        wunsch = str(gewinde).replace(" ", "").upper().replace("X", "x")
        passend = [g for g in groessen if g == wunsch or g.split("x")[0] == wunsch]
        if not passend:
            raise ValueError("Gewinde „%s“ unbekannt. Möglich: %s" % (gewinde, ", ".join(
                g.split("x")[0] for g in groessen if g.count("x") == 1)[:200]))
        f.ThreadSize = passend[0]
        f.ModelThread = False
    else:
        f.Threaded = False
        f.Diameter = durchmesser
    if tiefe is None:
        f.DepthType = "ThroughAll"
    else:
        f.DepthType = "Dimension"
        f.Depth = tiefe
        f.DrillPoint = "Flat"
    if senkung:
        f.HoleCutType = "Counterbore"
        f.HoleCutDiameter = senkung
        f.HoleCutDepth = senktiefe or 3
    elif kegelsenkung:
        f.HoleCutType = "Countersink"
        f.HoleCutDiameter = kegelsenkung
    return f


# ------------------------------------------------------------------ Kanten wählen, Rundung, Fase

def _kanten(k, auswahl):
    """Kantennamen der aktuellen Form: Liste von Punkten [(x, y, z), …] (die nächste Kante zu jedem Punkt)
    oder „senkrecht“, „oben“, „unten“, „alle“."""
    _doc().recompute()
    form = k.Tip.Shape if k.Tip is not None else k.Shape
    kanten = form.Edges
    if isinstance(auswahl, str):
        bb = form.BoundBox
        w = auswahl.lower()

        def gerade_senkrecht(e):
            d = e.Vertexes[-1].Point - e.Vertexes[0].Point
            return isinstance(e.Curve, Part.Line) and d.Length > _TOL and abs(abs(d.normalize().z) - 1) < 1e-6
        tests = {
            "alle": lambda e: True,
            "senkrecht": gerade_senkrecht,
            "oben": lambda e: abs(e.BoundBox.ZMin - bb.ZMax) < 1e-6 and abs(e.BoundBox.ZMax - bb.ZMax) < 1e-6,
            "unten": lambda e: abs(e.BoundBox.ZMin - bb.ZMin) < 1e-6 and abs(e.BoundBox.ZMax - bb.ZMin) < 1e-6,
        }
        if w not in tests:
            raise ValueError("Kantenauswahl „%s“ unbekannt: Punkte, „senkrecht“, „oben“, „unten“ oder „alle“."
                             % auswahl)
        # Nahtkanten (z. B. die Längsnaht einer Bohrung) gehören nur zu einer Fläche: nicht runden
        echt = [len({f.hashCode() for f in form.ancestorsOfType(e, Part.Face)}) > 1 for e in kanten]
        namen = ["Edge%d" % (i + 1) for i, e in enumerate(kanten) if echt[i] and tests[w](e)]
    else:
        namen = []
        for p in auswahl:
            pv = V(*p)
            i = min(range(len(kanten)), key=lambda j: kanten[j].distToShape(Part.Vertex(pv))[0])
            if "Edge%d" % (i + 1) not in namen:
                namen.append("Edge%d" % (i + 1))
    if not namen:
        raise ValueError("Keine passende Kante gefunden (%s)." % (auswahl,))
    return namen


def rundung(k, name, radius, kanten):
    """Kanten runden. kanten: Punkte auf oder nahe den Kanten [(x, y, z), …] oder „senkrecht“, „oben“, „alle“."""
    basis = k.Tip
    namen = _kanten(k, kanten)
    f = _neu(k, "PartDesign::Fillet", name)
    f.Base = (basis, namen)
    f.Radius = radius
    return f


def fase(k, name, groesse, kanten):
    """Kanten anfasen (brechen). kanten wie bei rundung()."""
    basis = k.Tip
    namen = _kanten(k, kanten)
    f = _neu(k, "PartDesign::Chamfer", name)
    f.Base = (basis, namen)
    f.Size = groesse
    return f


# ------------------------------------------------------------------ Anordnen

def _transform(k, typ, name, features):
    """Spiegeln/Muster: erst die Originale setzen, dann in den Körper einfügen. (Ein Transform-Feature ohne
    Originale hält FreeCAD für einen Teil einer MultiTransform und hängt es nicht in die Feature-Kette.)"""
    f = _doc().addObject(typ, _intern(name))
    f.Label = name
    f.Originals = list(features)
    k.addObject(f)
    return f


def spiegeln(k, name, features, ebene="YZ"):
    """Features an einer Basisebene des Körpers spiegeln (YZ spiegelt x → −x)."""
    f = _transform(k, "PartDesign::Mirrored", name, features)
    f.MirrorPlane = (_origin(k, str(ebene).upper() + "_Plane"), [""])
    return f


def muster(k, name, features, richtung="X", laenge=50, anzahl=3):
    """Features in Richtung einer Basisachse wiederholen: „anzahl“ Stück auf „laenge“ mm (erstes bis letztes)."""
    f = _transform(k, "PartDesign::LinearPattern", name, features)
    f.Direction = (_origin(k, ACHSEN[str(richtung).upper()]), [""])
    f.Length = laenge
    f.Occurrences = int(anzahl)
    return f


def kreismuster(k, name, features, anzahl=6, winkel=360, achse="Z"):
    """Features um eine Basisachse wiederholen (bei 360° gleichmäßig verteilt)."""
    f = _transform(k, "PartDesign::PolarPattern", name, features)
    f.Axis = (_origin(k, ACHSEN[str(achse).upper()]), [""])
    f.Angle = winkel
    f.Occurrences = int(anzahl)
    return f
