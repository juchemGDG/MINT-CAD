# Aufgabe 2 (Stufe 1): Untersetzer mit Rand – MINT-CAD-Skript (Skizze + Part Design)
# Eine runde Scheibe, oben eine flache Mulde, damit kein Tropfen auf den Tisch läuft.
import FreeCAD as App
import Part
import Sketcher

durchmesser = 90  # [60:1:120] Durchmesser in mm
dicke = 5  # [3:0.5:10] Dicke in mm
rand = 5  # [2:0.5:15] Breite des Rands in mm
tiefe = 2  # [0.5:0.5:4] Tiefe der Mulde in mm

doc = App.ActiveDocument
koerper = doc.addObject("PartDesign::Body", "Untersetzer")
V = App.Vector

def skizze(name, z=0):
    s = koerper.newObject("Sketcher::SketchObject", name)
    s.Placement = App.Placement(V(0, 0, z), App.Rotation())
    return s

# 1. Scheibe: Kreis skizzieren und aufpolstern
kreis = skizze("Umriss")
kreis.addGeometry(Part.Circle(V(0, 0, 0), V(0, 0, 1), durchmesser / 2))
scheibe = koerper.newObject("PartDesign::Pad", "Scheibe")
scheibe.Profile = kreis
scheibe.Length = dicke

# 2. Mulde: kleinerer Kreis auf der Oberseite, „tiefe“ mm herausschneiden
innen = skizze("Muldenskizze", dicke)
innen.addGeometry(Part.Circle(V(0, 0, 0), V(0, 0, 1), durchmesser / 2 - rand))
mulde = koerper.newObject("PartDesign::Pocket", "Mulde")
mulde.Profile = innen
mulde.Length = tiefe

doc.recompute()
