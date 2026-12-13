# Aufgabe 9 (Stufe 3): Untersetzer mit Wabenmuster – MINT-CAD-Skript (Skizze + Part Design)
# Zwei verschachtelte Schleifen zeichnen sechseckige Löcher in Reihen, jede zweite Reihe um eine halbe Wabe versetzt.
# Eine Bedingung lässt nur die Waben stehen, die ganz in den Kreis passen.
import math

import MintCADBau as cad

durchmesser = 100  # [60:1:150] Durchmesser des Untersetzers in mm
dicke = 4  # [2:0.5:8] Dicke in mm
rand = 6  # [3:0.5:15] Volles Material am Rand in mm
wabe = 10  # [5:0.5:20] Größe einer Wabe von Seite zu Seite in mm
steg = 2  # [1:0.5:5] Steg zwischen zwei Waben in mm

r_ecke = wabe / math.sqrt(3)              # Mitte bis Ecke eines Sechsecks mit dieser Schlüsselweite
dx = wabe + steg                          # Abstand der Wabenmitten in einer Reihe
dy = dx * math.sqrt(3) / 2                # Abstand der Reihen
grenze = durchmesser / 2 - rand - r_ecke  # so weit darf eine Wabenmitte höchstens von der Mitte weg sein

koerper = cad.koerper("Wabenuntersetzer")

# 1. Grundform: Scheibe
umriss = cad.skizze(koerper, "Umriss", "XY")
cad.kreis(umriss, 0, 0, durchmesser)
cad.pad(koerper, "Teller", umriss, dicke)

# 2. Waben: zwei Schleifen (Reihen und Spalten), Bedingung „passt ganz hinein“
wabenmuster = cad.skizze(koerper, "Wabenmuster", "XY", abstand=dicke)
n = int(grenze / dy) + 1
anzahl = 0
for reihe in range(-n, n + 1):
    y = reihe * dy
    versatz = dx / 2 if reihe % 2 else 0  # jede zweite Reihe versetzt
    for spalte in range(-n - 1, n + 2):
        x = spalte * dx + versatz
        if math.hypot(x, y) <= grenze:    # nur Waben, die ganz hineinpassen
            cad.sechseck(wabenmuster, x, y, wabe)
            anzahl += 1

# 3. Durch die Scheibe schneiden; statt print steht die Anzahl im Modellbaum
if anzahl:
    waben = cad.tasche(koerper, "Waben", wabenmuster)
    waben.Label = "%d Waben" % anzahl
