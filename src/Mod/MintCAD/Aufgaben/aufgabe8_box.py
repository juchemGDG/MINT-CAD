# Aufgabe 8 (Stufe 3): Box mit Deckel – MINT-CAD-Skript (Skizze + Part Design)
# Eine Funktion baut eine oben offene Schale. Box und Deckel sind zwei Schalen: Der Deckel stülpt sich über die Box,
# sein Innenmaß ist das Außenmaß der Box plus etwas Luft (Spiel). Beide liegen nebeneinander, wie sie gedruckt werden.
import MintCADBau as cad

innen_l = 60  # [20:1:150] Innenlänge der Box in mm
innen_b = 40  # [20:1:150] Innenbreite der Box in mm
innen_h = 25  # [10:1:100] Innenhöhe der Box in mm
wand = 2  # [1.2:0.2:5] Wandstärke in mm
spiel = 0.3  # [0:0.05:1] Luft zwischen Box und Deckel in mm (3D-Druck: 0,2 bis 0,4)
rand_h = 8  # [4:1:20] Höhe des Deckelrands in mm


def schale(name, l, b, h, w, x0=0):
    """Oben offene Schale als eigener Körper: Innenmaß l × b × h, Wand und Boden w.
    x0 verschiebt die Schale nach rechts."""
    koerper = cad.koerper(name)
    aussen = cad.skizze(koerper, name + "_Umriss", "XY")
    cad.rechteck(aussen, x0, 0, x0 + l + 2 * w, b + 2 * w)
    cad.pad(koerper, name + "_Klotz", aussen, h + w)          # Boden w plus Innenhöhe h
    innen = cad.skizze(koerper, name + "_Innen", "XY", abstand=h + w)
    cad.rechteck(innen, x0 + w, w, x0 + w + l, w + b)
    cad.tasche(koerper, name + "_Hohlraum", innen, h)          # unten bleibt der Boden stehen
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
