# Aufgabe 6 (Stufe 2): Winkel mit Fase und Bohrungen – MINT-CAD-Skript (Skizze + Part Design)
# Grundplatte mit aufrechtem Schenkel. Fase an der oberen Innenkante, drei Bohrungen von oben, eine Querbohrung.
import FreeCAD as App
import Part
import Sketcher

laenge = 60  # [40:1:120] Länge der Grundplatte in mm
breite = 40  # [20:1:80] Breite in mm
dicke = 8  # [4:1:15] Dicke der Grundplatte in mm
schenkel = 12  # [6:1:20] Dicke des aufrechten Schenkels in mm
hoehe = 30  # [20:1:80] Gesamthöhe in mm
fase = 3  # [0:0.5:6] Fase an der oberen Innenkante in mm (0 = keine)
bohrung = 8  # [4:0.5:14] Große Bohrung in mm
schraube = 5  # [3:0.5:8] Befestigungslöcher in mm
rand = 8  # [5:0.5:15] Abstand der Befestigungslöcher vom Rand in mm
quer = 6  # [3:0.5:10] Querbohrung im Schenkel in mm

doc = App.ActiveDocument
koerper = doc.addObject("PartDesign::Body", "Winkel")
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

# 1. Profil in der Vorderansicht (u = x, v = z): Grundplatte und rechts der aufrechte Schenkel,
#    dann in die Breite ziehen (Skizze bei y = breite, das Pad wächst nach −y bis y = 0)
xi = laenge - schenkel                     # Innenseite des Schenkels
profil = skizze("Profil", "XZ", V(0, breite, 0))
vieleck(profil, [(0, 0), (laenge, 0), (laenge, hoehe), (xi, hoehe), (xi, dicke), (0, dicke)])
winkel = koerper.newObject("PartDesign::Pad", "Grundkoerper")
winkel.Profile = profil
winkel.Length = breite

# 2. Fase an der oberen Innenkante: die Kante, die ganz oben (z = hoehe) und innen (x = xi) liegt
if fase > 0:
    doc.recompute()
    kanten = [i for i, k in enumerate(winkel.Shape.Edges)
              if abs(k.BoundBox.ZMin - hoehe) < 1e-6 and abs(k.BoundBox.ZMax - hoehe) < 1e-6
              and abs(k.BoundBox.XMin - xi) < 1e-6 and abs(k.BoundBox.XMax - xi) < 1e-6]
    schraege = koerper.newObject("PartDesign::Chamfer", "Fase")
    schraege.Base = (winkel, ["Edge%d" % (i + 1) for i in kanten])
    schraege.Size = fase

# 3. Drei Bohrungen von oben: große Bohrung mitten in der freien Platte, zwei Befestigungslöcher links
oben = skizze("Bohrbild_oben", "XY", V(0, 0, dicke))
oben.addGeometry(Part.Circle(V(xi / 2, breite / 2, 0), V(0, 0, 1), bohrung / 2))
oben.addGeometry(Part.Circle(V(rand, rand, 0), V(0, 0, 1), schraube / 2))
oben.addGeometry(Part.Circle(V(rand, breite - rand, 0), V(0, 0, 1), schraube / 2))
senkrecht = koerper.newObject("PartDesign::Pocket", "Bohrungen")
senkrecht.Profile = oben
senkrecht.Type = "ThroughAll"

# 4. Querbohrung: Kreis auf der Außenseite des Schenkels (u = y, v = z), waagerecht durch den Schenkel
aussen = skizze("Querbohrung_Skizze", "YZ", V(laenge, 0, 0))
aussen.addGeometry(Part.Circle(V(breite / 2, (dicke + hoehe) / 2, 0), V(0, 0, 1), quer / 2))
waagerecht = koerper.newObject("PartDesign::Pocket", "Querbohrung")
waagerecht.Profile = aussen
waagerecht.Type = "ThroughAll"

doc.recompute()
