# Aufgabe 4 (Stufe 2): Handyständer – MINT-CAD-Skript (Skizze + Part Design)
# Bodenplatte, vorn eine Lippe, dahinter eine schräge Lehne. Ein Schlitz in der Mitte lässt das Ladekabel durch.
import FreeCAD as App
import Part
import Sketcher
import math

breite = 70  # [50:1:120] Breite des Ständers in mm
tiefe = 80  # [60:1:120] Tiefe der Bodenplatte in mm
dicke = 5  # [3:0.5:8] Materialstärke in mm
lippe = 15  # [8:1:30] Höhe der Lippe vorn in mm
abstand = 22  # [12:1:40] Abstand Vorderkante bis Lehne in mm (Platz für das Handy)
lehne = 90  # [50:1:140] Länge der Lehne in mm
winkel = 65  # [50:1:80] Neigung der Lehne gegen den Tisch in Grad
kabel = 12  # [0:1:20] Breite des Kabelschlitzes in mm (0 = keiner)

doc = App.ActiveDocument
koerper = doc.addObject("PartDesign::Body", "Handystaender")
V = App.Vector

# Skizzen-Ebenen: XY = Draufsicht (Normale +Z), XZ = Vorderansicht (Normale −Y), YZ = Seitenansicht (Normale +X)
DREHUNG = {"XY": App.Rotation(), "XZ": App.Rotation(V(1, 0, 0), 90), "YZ": App.Rotation(V(1, 1, 1), 120)}

def skizze(name, ebene="XY", position=V(0, 0, 0)):
    s = koerper.newObject("Sketcher::SketchObject", name)
    s.Placement = App.Placement(position, DREHUNG[ebene])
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

def vieleck(s, punkte):
    """Geschlossener Linienzug durch die Punkte (u, v) der Skizze."""
    p = [V(u, v, 0) for u, v in punkte]
    n, k = s.GeometryCount, len(p)
    for i in range(k):
        s.addGeometry(Part.LineSegment(p[i], p[(i + 1) % k]))
    for i in range(k):
        s.addConstraint(Sketcher.Constraint("Coincident", n + i, 2, n + (i + 1) % k, 1))

# Alle Profile liegen in der Seitenansicht (u = x nach hinten, v = z nach oben) bei y = breite;
# die Pads wachsen nach −y bis y = 0.

# 1. Bodenplatte und Lippe als ein L-Profil
boden = skizze("Boden_Lippe", "XZ", V(0, breite, 0))
vieleck(boden, [(0, 0), (tiefe, 0), (tiefe, dicke), (dicke, dicke), (dicke, lippe), (0, lippe)])
grund = koerper.newObject("PartDesign::Pad", "Boden")
grund.Profile = boden
grund.Length = breite

# 2. Lehne: ein Rechteck dicke × lehne, um (90° − winkel) nach hinten gekippt.
#    Gekippt wird um die untere vordere Ecke bei x = abstand, z = dicke.
a = math.radians(90 - winkel)
def gekippt(u, v):
    return (abstand + u * math.cos(a) + v * math.sin(a), dicke - u * math.sin(a) + v * math.cos(a))
profil = skizze("Lehnenprofil", "XZ", V(0, breite, 0))
vieleck(profil, [gekippt(0, 0), gekippt(dicke, 0), gekippt(dicke, lehne), gekippt(0, lehne)])
rueckenlehne = koerper.newObject("PartDesign::Pad", "Lehne")
rueckenlehne.Profile = profil
rueckenlehne.Length = breite

# 3. Kabelschlitz (nur wenn kabel > 0): Rechteck von oben, durch Lippe und Boden bis zur Lehne
if kabel > 0:
    schlitz = skizze("Schlitzskizze", "XY", V(0, 0, lippe))
    rechteck(schlitz, -1, (breite - kabel) / 2, abstand, (breite + kabel) / 2)
    kabelschlitz = koerper.newObject("PartDesign::Pocket", "Kabelschlitz")
    kabelschlitz.Profile = schlitz
    kabelschlitz.Type = "ThroughAll"

doc.recompute()
