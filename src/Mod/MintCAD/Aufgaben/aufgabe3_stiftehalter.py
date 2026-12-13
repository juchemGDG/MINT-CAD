# Aufgabe 3 (Stufe 1): Stiftehalter – MINT-CAD-Skript (Skizze + Part Design)
# Ein Klotz mit sechs Bohrungen von oben: zwei Reihen zu je drei. Der Ursprung liegt in der Mitte des Klotzes.
import MintCADBau as cad

laenge = 60  # [40:1:100] Länge des Klotzes in mm
breite = 40  # [30:1:80] Breite in mm
hoehe = 50  # [30:1:100] Höhe in mm
loch = 10  # [6:0.5:16] Durchmesser der Bohrungen in mm
tiefe = 40  # [10:1:90] Tiefe der Bohrungen in mm
abstand = 18  # [12:1:30] Abstand der Bohrungen in mm

koerper = cad.koerper("Stiftehalter")

# 1. Grundform: Rechteck mittig um den Ursprung, zum Klotz aufpolstern
grundriss = cad.skizze(koerper, "Grundriss", "XY")
cad.rechteck_mitte(grundriss, 0, 0, laenge, breite)
cad.pad(koerper, "Klotz", grundriss, hoehe)

# 2. Sechs Bohrungsmitten auf der Oberseite: x = −18, 0, 18 und y = −9, 9
bohrbild = cad.skizze(koerper, "Bohrbild", "XY", abstand=hoehe)
for x in (-abstand, 0, abstand):
    for y in (-abstand / 2, abstand / 2):
        cad.punkt(bohrbild, x, y)

# 3. Bohrung: „tiefe“ mm tief, flacher Boden
cad.bohrung(koerper, "Stiftloecher", bohrbild, loch, tiefe=tiefe)
