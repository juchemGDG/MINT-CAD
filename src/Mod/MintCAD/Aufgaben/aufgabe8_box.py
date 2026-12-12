# Aufgabe 8 (Stufe 3): Box mit Deckel – MINT-CAD-Skript (Skizze + Part Design)
# Eine Funktion baut eine oben offene Schale. Box und Deckel sind zwei Schalen: Der Deckel stülpt sich über die Box,
# sein Innenmaß ist das Außenmaß der Box plus etwas Luft (Spiel). Beide liegen nebeneinander, wie sie gedruckt werden.
import FreeCAD as App
import Part
import Sketcher

innen_l = 60  # [20:1:150] Innenlänge der Box in mm
innen_b = 40  # [20:1:150] Innenbreite der Box in mm
innen_h = 25  # [10:1:100] Innenhöhe der Box in mm
wand = 2  # [1.2:0.2:5] Wandstärke in mm
spiel = 0.3  # [0:0.05:1] Luft zwischen Box und Deckel in mm (3D-Druck: 0,2 bis 0,4)
rand_h = 8  # [4:1:20] Höhe des Deckelrands in mm

doc = App.ActiveDocument
V = App.Vector

def rechteck(s, x0, y0, x1, y1):
    p = [V(x0, y0, 0), V(x1, y0, 0), V(x1, y1, 0), V(x0, y1, 0)]
    n = s.GeometryCount
    for i in range(4):
        s.addGeometry(Part.LineSegment(p[i], p[(i + 1) % 4]))
    for i in range(4):
        s.addConstraint(Sketcher.Constraint("Coincident", n + i, 2, n + (i + 1) % 4, 1))
    for i, art in enumerate(("Horizontal", "Vertical", "Horizontal", "Vertical")):
        s.addConstraint(Sketcher.Constraint(art, n + i))


def schale(name, l, b, h, w, x0=0):
    """Oben offene Schale mit den Innenmaßen l × b × h und der Wandstärke w als eigener Körper.
    x0 verschiebt die Schale nach rechts."""
    koerper = doc.addObject("PartDesign::Body", name)
    aussen = koerper.newObject("Sketcher::SketchObject", name + "_Umriss")
    rechteck(aussen, x0, 0, x0 + l + 2 * w, b + 2 * w)
    klotz = koerper.newObject("PartDesign::Pad", name + "_Klotz")
    klotz.Profile = aussen
    klotz.Length = h + w                      # Boden w plus Innenhöhe h
    innen = koerper.newObject("Sketcher::SketchObject", name + "_Innen")
    innen.Placement = App.Placement(V(0, 0, h + w), App.Rotation())
    rechteck(innen, x0 + w, w, x0 + w + l, w + b)
    hohl = koerper.newObject("PartDesign::Pocket", name + "_Hohlraum")
    hohl.Profile = innen
    hohl.Length = h                           # unten bleibt der Boden stehen
    return koerper


box_l, box_b = innen_l + 2 * wand, innen_b + 2 * wand          # Außenmaß der Box
deckel_l, deckel_b = box_l + 2 * spiel, box_b + 2 * spiel      # Innenmaß des Deckels
box = schale("Box", innen_l, innen_b, innen_h, wand)
deckel = schale("Deckel", deckel_l, deckel_b, rand_h, wand, x0=box_l + 10)

# Statt print: die Maße stehen im Modellbaum
def mm(x):
    return ("%.1f" % x).replace(".", ",")

box.Label = "Box (außen %s × %s mm)" % (mm(box_l), mm(box_b))
deckel.Label = "Deckel (innen %s × %s mm)" % (mm(deckel_l), mm(deckel_b))

doc.recompute()
