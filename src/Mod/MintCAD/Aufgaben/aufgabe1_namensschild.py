# Aufgabe 1 (Stufe 1): Namensschild – MINT-CAD-Skript (Skizze + Part Design)
# Eine Platte mit zwei Löchern zum Anschrauben, obendrauf steht der Name 1 mm vor.
import FreeCAD as App
import Part
import Sketcher

laenge = 80  # [50:1:150] Länge der Platte in mm
breite = 25  # [15:1:50] Breite der Platte in mm
dicke = 3  # [2:0.5:6] Dicke der Platte in mm
loch = 4  # [2:0.5:6] Durchmesser der Löcher in mm
rand = 6  # [4:0.5:12] Abstand Lochmitte bis Rand in mm
schrifthoehe = 10  # [5:0.5:16] Höhe der Buchstaben in mm
erhaben = 1  # [0.5:0.5:3] So weit steht die Schrift vor (mm)
name = "Kim"  # Dein Name

doc = App.ActiveDocument
koerper = doc.addObject("PartDesign::Body", "Namensschild")
V = App.Vector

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

# 1. Platte: Rechteck skizzieren und aufpolstern
grundriss = skizze("Grundriss")
rechteck(grundriss, 0, 0, laenge, breite)
platte = koerper.newObject("PartDesign::Pad", "Platte")
platte.Profile = grundriss
platte.Length = dicke

# 2. Zwei Löcher: Kreise auf der Oberseite, durch die Platte schneiden
kreise = skizze("Lochskizze", dicke)
for x in (rand, laenge - rand):
    kreise.addGeometry(Part.Circle(V(x, breite / 2, 0), V(0, 0, 1), loch / 2))
loecher = koerper.newObject("PartDesign::Pocket", "Loecher")
loecher.Profile = kreise
loecher.Type = "ThroughAll"

# 3. Name: Umriss der Buchstaben auf der Oberseite skizzieren und „erhaben“ mm aufpolstern
text = skizze("Schriftzug", dicke)
schrift(text, name, schrifthoehe, laenge / 2, breite / 2)
if text.GeometryCount:
    relief = koerper.newObject("PartDesign::Pad", "Schrift")
    relief.Profile = text
    relief.Length = erhaben

doc.recompute()
