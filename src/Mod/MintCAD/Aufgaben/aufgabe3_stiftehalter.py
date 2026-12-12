# Aufgabe 3 (Stufe 1): Stiftehalter – MINT-CAD-Skript (Skizze + Part Design)
# Ein Klotz mit sechs Bohrungen von oben: zwei Reihen zu je drei.
import FreeCAD as App
import Part
import Sketcher

laenge = 60  # [40:1:100] Länge des Klotzes in mm
breite = 40  # [30:1:80] Breite in mm
hoehe = 50  # [30:1:100] Höhe in mm
loch = 10  # [6:0.5:16] Durchmesser der Bohrungen in mm
tiefe = 40  # [10:1:90] Tiefe der Bohrungen in mm
abstand = 18  # [12:1:30] Abstand der Bohrungen in mm

doc = App.ActiveDocument
koerper = doc.addObject("PartDesign::Body", "Stiftehalter")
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

# 1. Grundriss skizzieren und zum Klotz aufpolstern
grundriss = skizze("Grundriss")
rechteck(grundriss, 0, 0, laenge, breite)
klotz = koerper.newObject("PartDesign::Pad", "Klotz")
klotz.Profile = grundriss
klotz.Length = hoehe

# 2. Sechs Kreise auf der Oberseite skizzieren, Mitte der Oberseite als Bezug
mx, my = laenge / 2, breite / 2
kreise = skizze("Bohrbild", hoehe)
for dx in (-abstand, 0, abstand):
    for dy in (-abstand / 2, abstand / 2):
        kreise.addGeometry(Part.Circle(V(mx + dx, my + dy, 0), V(0, 0, 1), loch / 2))

# 3. Tasche: die Kreise „tiefe“ mm nach unten herausschneiden
bohrungen = koerper.newObject("PartDesign::Pocket", "Bohrungen")
bohrungen.Profile = kreise
bohrungen.Length = tiefe

doc.recompute()
