# Aufgabe 9 (Stufe 3): Untersetzer mit Wabenmuster – MINT-CAD-Skript (Skizze + Part Design)
# Zwei verschachtelte Schleifen zeichnen sechseckige Löcher in Reihen, jede zweite Reihe um eine halbe Wabe versetzt.
# Eine Bedingung lässt nur die Waben stehen, die ganz in den Kreis passen.
import FreeCAD as App
import Part
import Sketcher
import math

durchmesser = 100  # [60:1:150] Durchmesser des Untersetzers in mm
dicke = 4  # [2:0.5:8] Dicke in mm
rand = 6  # [3:0.5:15] Volles Material am Rand in mm
wabe = 10  # [5:0.5:20] Größe einer Wabe von Seite zu Seite in mm
steg = 2  # [1:0.5:5] Steg zwischen zwei Waben in mm

doc = App.ActiveDocument
koerper = doc.addObject("PartDesign::Body", "Wabenuntersetzer")
V = App.Vector
r_ecke = wabe / math.sqrt(3)              # Mitte bis Ecke eines Sechsecks mit dieser Schlüsselweite
dx = wabe + steg                          # Abstand der Wabenmitten in einer Reihe
dy = dx * math.sqrt(3) / 2                # Abstand der Reihen
grenze = durchmesser / 2 - rand - r_ecke  # so weit darf eine Wabenmitte höchstens von der Mitte weg sein

def skizze(name, z=0):
    s = koerper.newObject("Sketcher::SketchObject", name)
    s.Placement = App.Placement(V(0, 0, z), App.Rotation())
    return s

def vieleck(s, punkte):
    """Geschlossener Linienzug durch die Punkte (u, v) der Skizze."""
    p = [V(u, v, 0) for u, v in punkte]
    n, k = s.GeometryCount, len(p)
    for i in range(k):
        s.addGeometry(Part.LineSegment(p[i], p[(i + 1) % k]))
    for i in range(k):
        s.addConstraint(Sketcher.Constraint("Coincident", n + i, 2, n + (i + 1) % k, 1))


def sechseck(s, x, y):
    """Sechseck um (x, y), eine Spitze nach oben: Ecken bei 30°, 90°, 150°, …"""
    ecken = [(x + r_ecke * math.cos(math.radians(30 + 60 * k)), y + r_ecke * math.sin(math.radians(30 + 60 * k)))
             for k in range(6)]
    vieleck(s, ecken)


# 1. Scheibe
umriss = skizze("Umriss")
umriss.addGeometry(Part.Circle(V(0, 0, 0), V(0, 0, 1), durchmesser / 2))
teller = koerper.newObject("PartDesign::Pad", "Teller")
teller.Profile = umriss
teller.Length = dicke

# 2. Waben: zwei Schleifen (Reihen und Spalten), Bedingung „passt ganz hinein“
muster = skizze("Wabenmuster", dicke)
n = int(grenze / dy) + 1
anzahl = 0
for reihe in range(-n, n + 1):
    y = reihe * dy
    versatz = dx / 2 if reihe % 2 else 0  # jede zweite Reihe versetzt
    for spalte in range(-n - 1, n + 2):
        x = spalte * dx + versatz
        if math.hypot(x, y) <= grenze:    # nur Waben, die ganz hineinpassen
            sechseck(muster, x, y)
            anzahl += 1

# 3. Durch die Scheibe schneiden; statt print steht die Anzahl im Modellbaum
if anzahl:
    waben = koerper.newObject("PartDesign::Pocket", "Waben")
    waben.Profile = muster
    waben.Type = "ThroughAll"
    waben.Label = "%d Waben" % anzahl

doc.recompute()
