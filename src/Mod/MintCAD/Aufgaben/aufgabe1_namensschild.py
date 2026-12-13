# Aufgabe 1 (Stufe 1): Namensschild – MINT-CAD-Skript (Skizze + Part Design)
# Eine Platte mit zwei Löchern zum Anschrauben, obendrauf steht der Name 1 mm vor.
# Die Platte ist symmetrisch: Der Ursprung liegt in ihrer Mitte.
import MintCADBau as cad

laenge = 80  # [50:1:150] Länge der Platte in mm
breite = 25  # [15:1:50] Breite der Platte in mm
dicke = 3  # [2:0.5:6] Dicke der Platte in mm
loch = 4  # [2:0.5:6] Durchmesser der Löcher in mm
rand = 6  # [4:0.5:12] Abstand Lochmitte bis Rand in mm
schrifthoehe = 10  # [5:0.5:16] Höhe der Buchstaben in mm
erhaben = 1  # [0.5:0.5:3] So weit steht die Schrift vor (mm)
name = "Kim"  # Dein Name

koerper = cad.koerper("Namensschild")

# 1. Grundform: Rechteck auf der XY-Ebene, mittig um den Ursprung, dann aufpolstern (Pad)
grundriss = cad.skizze(koerper, "Grundriss", "XY")
cad.rechteck_mitte(grundriss, 0, 0, laenge, breite)
cad.pad(koerper, "Platte", grundriss, dicke)

# 2. Zwei Bohrungen: Mittelpunkte auf der Oberseite (abstand = dicke), ganz durch die Platte
lochbild = cad.skizze(koerper, "Lochbild", "XY", abstand=dicke)
for x in (-(laenge / 2 - rand), laenge / 2 - rand):
    cad.punkt(lochbild, x, 0)
cad.bohrung(koerper, "Befestigungsloecher", lochbild, loch)

# 3. Name: Umriss der Buchstaben auf der Oberseite skizzieren und „erhaben“ mm aufpolstern
schriftzug = cad.skizze(koerper, "Schriftzug", "XY", abstand=dicke)
if cad.schrift(schriftzug, name, schrifthoehe, 0, 0):
    cad.pad(koerper, "Schrift", schriftzug, erhaben)
