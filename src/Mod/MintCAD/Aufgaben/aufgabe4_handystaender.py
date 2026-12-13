# Aufgabe 4 (Stufe 2): Handyständer – MINT-CAD-Skript (Skizze + Part Design)
# Bodenplatte, vorn eine Lippe, dahinter eine schräge Lehne. Ein Schlitz in der Mitte lässt das Ladekabel durch.
import math

import MintCADBau as cad

breite = 70  # [50:1:120] Breite des Ständers in mm
tiefe = 80  # [60:1:120] Tiefe der Bodenplatte in mm
dicke = 5  # [3:0.5:8] Materialstärke in mm
lippe = 15  # [8:1:30] Höhe der Lippe vorn in mm
abstand = 22  # [12:1:40] Abstand Vorderkante bis Lehne in mm (Platz für das Handy)
lehne = 90  # [50:1:140] Länge der Lehne in mm
winkel = 65  # [50:1:80] Neigung der Lehne gegen den Tisch in Grad
kabel = 12  # [0:1:20] Breite des Kabelschlitzes in mm (0 = keiner)

koerper = cad.koerper("Handystaender")

# Die Profile liegen in der Vorderansicht (Ebene XZ: u = x nach hinten, v = z nach oben).
# Die Pads wachsen beidseitig, so liegt der Ständer symmetrisch zur Mitte (y = 0).

# 1. Grundform: Bodenplatte und Lippe als ein L-Profil
boden_profil = cad.skizze(koerper, "Boden_Profil", "XZ")
cad.vieleck(boden_profil, [(0, 0), (tiefe, 0), (tiefe, dicke), (dicke, dicke), (dicke, lippe), (0, lippe)])
cad.pad(koerper, "Boden", boden_profil, breite, beidseitig=True)

# 2. Lehne: ein Rechteck dicke × lehne, um (90° − winkel) nach hinten gekippt.
#    Gekippt wird um die untere vordere Ecke bei x = abstand, z = dicke.
a = math.radians(90 - winkel)


def gekippt(u, v):
    return (abstand + u * math.cos(a) + v * math.sin(a), dicke - u * math.sin(a) + v * math.cos(a))


lehnen_profil = cad.skizze(koerper, "Lehnen_Profil", "XZ")
cad.vieleck(lehnen_profil, [gekippt(0, 0), gekippt(dicke, 0), gekippt(dicke, lehne), gekippt(0, lehne)])
cad.pad(koerper, "Lehne", lehnen_profil, breite, beidseitig=True)

# 3. Kabelschlitz (nur wenn kabel > 0): Rechteck von oben, durch Lippe und Boden bis zur Lehne
if kabel > 0:
    schlitz = cad.skizze(koerper, "Schlitz_Skizze", "XY", abstand=lippe)
    cad.rechteck(schlitz, -1, -kabel / 2, abstand, kabel / 2)
    cad.tasche(koerper, "Kabelschlitz", schlitz)
