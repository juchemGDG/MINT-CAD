# Aufgabe 7 (Stufe 3): Regalwinkel für die FEM-Rechnung – MINT-CAD-Skript (Skizze + Part Design)
# Ein L-Winkel: ein Schenkel an die Wand (bei x = 0), einer unter das Brett. Rundung und Rippe machen ihn steifer.
import FreeCAD as App
import Part
import Sketcher

schenkel = 80  # [40:1:150] Länge beider Schenkel in mm
breite = 30  # [15:1:60] Breite in mm
dicke = 5  # [2:0.5:12] Materialstärke in mm
rundung = 4  # [0:0.5:10] Rundung in der Innenecke in mm (0 = scharfe Ecke)
mit_rippe = True  # Rippe in der Mitte
rippe_dicke = 4  # [2:0.5:10] Dicke der Rippe in mm
rippe_laenge = 50  # [20:1:140] Wie weit die Rippe an den Schenkeln entlang reicht (mm)
loch = 5  # [3:0.5:8] Schraubenlöcher in mm

doc = App.ActiveDocument
koerper = doc.addObject("PartDesign::Body", "Regalwinkel")
V = App.Vector

# Skizzen-Ebenen: XY = Draufsicht (Normale +Z), XZ = Vorderansicht (Normale −Y), YZ = Seitenansicht (Normale +X)
DREHUNG = {"XY": App.Rotation(), "XZ": App.Rotation(V(1, 0, 0), 90), "YZ": App.Rotation(V(1, 1, 1), 120)}

def skizze(name, ebene="XY", position=V(0, 0, 0)):
    s = koerper.newObject("Sketcher::SketchObject", name)
    s.Placement = App.Placement(position, DREHUNG[ebene])
    return s

def vieleck(s, punkte):
    """Geschlossener Linienzug durch die Punkte (u, v) der Skizze."""
    p = [V(u, v, 0) for u, v in punkte]
    n, k = s.GeometryCount, len(p)
    for i in range(k):
        s.addGeometry(Part.LineSegment(p[i], p[(i + 1) % k]))
    for i in range(k):
        s.addConstraint(Sketcher.Constraint("Coincident", n + i, 2, n + (i + 1) % k, 1))

# 1. L-Profil in der Vorderansicht (u = x, v = z) skizzieren und in die Breite ziehen
#    (die Skizze liegt bei y = breite, das Pad wächst entlang der Normalen nach −y bis y = 0)
profil = skizze("L_Profil", "XZ", V(0, breite, 0))
vieleck(profil, [(0, 0), (schenkel, 0), (schenkel, dicke), (dicke, dicke), (dicke, schenkel), (0, schenkel)])
winkel = koerper.newObject("PartDesign::Pad", "Winkel")
winkel.Profile = profil
winkel.Length = breite
letztes = winkel

# 2. Innenecke runden: Dort ist die Spannung am größten (Kerbwirkung)
if rundung > 0:
    doc.recompute()
    innen = [i for i, k in enumerate(winkel.Shape.Edges)
             if abs(k.BoundBox.XMin - dicke) < 1e-6 and abs(k.BoundBox.XMax - dicke) < 1e-6
             and abs(k.BoundBox.ZMin - dicke) < 1e-6 and abs(k.BoundBox.ZMax - dicke) < 1e-6]
    ecke = koerper.newObject("PartDesign::Fillet", "Rundung")
    ecke.Base = (winkel, ["Edge%d" % (i + 1) for i in innen])
    ecke.Radius = rundung
    letztes = ecke

# 3. Rippe: Dreieck in der Mitte, das beide Schenkel verbindet
if mit_rippe:
    y0 = (breite - rippe_dicke) / 2
    dreieck = skizze("Rippenskizze", "XZ", V(0, y0 + rippe_dicke, 0))
    vieleck(dreieck, [(dicke, dicke), (rippe_laenge, dicke), (dicke, rippe_laenge)])
    rippe = koerper.newObject("PartDesign::Pad", "Rippe")
    rippe.Profile = dreieck
    rippe.Length = rippe_dicke

# 4. Je zwei Schraubenlöcher links und rechts neben der Rippe, bei 3/4 der Schenkellänge
lochstelle = schenkel * 0.75
unten = skizze("Loecher_Brett", "XY", V(0, 0, dicke))
wand = skizze("Loecher_Wand", "YZ", V(dicke, 0, 0))
for y in (breite / 4, breite * 3 / 4):
    unten.addGeometry(Part.Circle(V(lochstelle, y, 0), V(0, 0, 1), loch / 2))
    wand.addGeometry(Part.Circle(V(y, lochstelle, 0), V(0, 0, 1), loch / 2))
for name, s in (("Brettloecher", unten), ("Wandloecher", wand)):
    tasche = koerper.newObject("PartDesign::Pocket", name)
    tasche.Profile = s
    tasche.Type = "ThroughAll"

doc.recompute()
