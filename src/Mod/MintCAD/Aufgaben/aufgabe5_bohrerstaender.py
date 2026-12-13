# Aufgabe 5 (Stufe 2): Bohrerständer mit Beschriftung – MINT-CAD-Skript (Skizze + Part Design)
# Ein Block mit Löchern von 3 bis 10 mm. Eine for-Schleife zeichnet alle Löcher und die Zahlen davor.
# Die Löcher haben verschiedene Durchmesser: Darum sind sie Kreise in EINER Tasche
# (eine Bohrung hat immer nur einen Durchmesser).
import MintCADBau as cad

anzahl = 8  # [3:1:12] Anzahl der Bohrungen
kleinster = 3  # [1:0.5:6] Kleinster Durchmesser in mm
schritt = 1  # [0.5:0.5:2] So viel größer wird jedes nächste Loch (mm)
abstand = 15  # [10:1:25] Abstand der Lochmitten in mm
breite = 25  # [18:1:40] Breite des Blocks in mm
hoehe = 20  # [10:1:40] Höhe des Blocks in mm
tiefe = 15  # [5:1:35] Tiefe der Bohrungen in mm
spiel = 0.3  # [0:0.05:0.6] Luft, damit der Bohrer hineinpasst (mm)

rand = 10                                          # Lochmitte bis Stirnseite
laenge = (int(anzahl) - 1) * abstand + 2 * rand    # wächst mit der Anzahl

koerper = cad.koerper("Bohrerstaender")

# 1. Grundform: Block (die linke vordere Ecke liegt im Ursprung)
grundriss = cad.skizze(koerper, "Grundriss", "XY")
cad.rechteck(grundriss, 0, 0, laenge, breite)
cad.pad(koerper, "Block", grundriss, hoehe)

# 2. Schleife: für jedes Loch einen Kreis und davor die Zahl, beides auf der Oberseite
bohrbild = cad.skizze(koerper, "Bohrbild", "XY", abstand=hoehe)
beschriftung = cad.skizze(koerper, "Beschriftung", "XY", abstand=hoehe)
for i in range(int(anzahl)):
    d = kleinster + i * schritt                    # Durchmesser des i-ten Lochs: 3, 4, 5, …
    x = rand + i * abstand                         # Lage: 10, 25, 40, …
    cad.kreis(bohrbild, x, breite / 2 + 3, d + spiel)
    cad.schrift(beschriftung, "%g" % d, 4, x, 6)  # Zahl 4 mm hoch, mittig bei y = 6

# 3. Löcher „tiefe“ mm tief, Zahlen 0,6 mm tief eingraviert
cad.tasche(koerper, "Bohrerloecher", bohrbild, tiefe)
cad.tasche(koerper, "Gravur", beschriftung, 0.6)
