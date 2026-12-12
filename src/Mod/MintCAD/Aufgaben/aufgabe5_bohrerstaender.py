# Aufgabe 5 (Stufe 2): Bohrerständer mit Beschriftung – MINT-CAD-Skript (Skizze + Part Design)
# Ein Block mit Bohrungen von 3 bis 10 mm. Eine for-Schleife zeichnet alle Löcher und die Zahlen davor.
import FreeCAD as App
import Part
import Sketcher

anzahl = 8  # [3:1:12] Anzahl der Bohrungen
kleinster = 3  # [1:0.5:6] Kleinster Durchmesser in mm
schritt = 1  # [0.5:0.5:2] So viel größer wird jedes nächste Loch (mm)
abstand = 15  # [10:1:25] Abstand der Lochmitten in mm
breite = 25  # [18:1:40] Breite des Blocks in mm
hoehe = 20  # [10:1:40] Höhe des Blocks in mm
tiefe = 15  # [5:1:35] Tiefe der Bohrungen in mm
spiel = 0.3  # [0:0.05:0.6] Luft, damit der Bohrer hineinpasst (mm)

doc = App.ActiveDocument
koerper = doc.addObject("PartDesign::Body", "Bohrerstaender")
V = App.Vector
rand = 10                                      # Lochmitte bis Stirnseite
laenge = (int(anzahl) - 1) * abstand + 2 * rand   # wächst mit der Anzahl

def skizze(name, z=0):
    s = koerper.newObject("Sketcher::SketchObject", name)
    s.Placement = App.Placement(V(0, 0, z), App.Rotation())
    return s

def rechteck(s, x0, y0, x1, y1):
    p = [V(x0, y0, 0), V(x1, y0, 0), V(x1, y1, 0), V(x0, y1, 0)]
    n = s.GeometryCount
    for i in range(4):
        s.addGeometry(Part.LineSegment(p[i], p[(i + 1) % 4]))
    for i in range(4):
        s.addConstraint(Sketcher.Constraint("Coincident", n + i, 2, n + (i + 1) % 4, 1))
    for i, art in enumerate(("Horizontal", "Vertical", "Horizontal", "Vertical")):
        s.addConstraint(Sketcher.Constraint(art, n + i))

# Schriftart, die MINT-CAD mitbringt
SCHRIFTART = App.getResourceDir() + "Mod/TechDraw/Resources/fonts/osifont-lgpl3fe.ttf"

def schrift(s, text, groesse, x, y):
    """Text als Umriss in die Skizze s: genau „groesse“ mm hoch, mittig um den Punkt (x, y)."""
    zeichen = [w for z in Part.makeWireString(text, SCHRIFTART, groesse, 0) for w in z]
    if not zeichen:
        return
    umriss = Part.makeCompound(zeichen)
    umriss.scale(groesse / umriss.BoundBox.YLength)
    mitte = umriss.BoundBox.Center
    umriss.translate(V(x - mitte.x, y - mitte.y, 0))
    for kante in umriss.Edges:
        if isinstance(kante.Curve, Part.Line):
            s.addGeometry(Part.LineSegment(kante.Vertexes[0].Point, kante.Vertexes[-1].Point))
        else:
            kurve = kante.Curve.copy()
            kurve.segment(kante.FirstParameter, kante.LastParameter)
            s.addGeometry(kurve)

# 1. Block
grundriss = skizze("Grundriss")
rechteck(grundriss, 0, 0, laenge, breite)
block = koerper.newObject("PartDesign::Pad", "Block")
block.Profile = grundriss
block.Length = hoehe

# 2. Schleife: für jede Bohrung einen Kreis und davor die Zahl, beides in einer Skizze auf der Oberseite
kreise = skizze("Bohrbild", hoehe)
zahlen = skizze("Beschriftung", hoehe)
for i in range(int(anzahl)):
    d = kleinster + i * schritt                # Durchmesser des i-ten Lochs: 3, 4, 5, …
    x = rand + i * abstand                     # Lage: 10, 25, 40, …
    kreise.addGeometry(Part.Circle(V(x, breite / 2 + 3, 0), V(0, 0, 1), (d + spiel) / 2))
    schrift(zahlen, "%g" % d, 4, x, 6)        # Zahl 4 mm hoch, mittig bei y = 6

# 3. Bohrungen „tiefe“ mm, Zahlen 0,6 mm tief eingraviert
bohrungen = koerper.newObject("PartDesign::Pocket", "Bohrungen")
bohrungen.Profile = kreise
bohrungen.Length = tiefe
gravur = koerper.newObject("PartDesign::Pocket", "Gravur")
gravur.Profile = zahlen
gravur.Length = 0.6

doc.recompute()
