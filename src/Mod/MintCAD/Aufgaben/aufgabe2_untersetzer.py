# Aufgabe 2 (Stufe 1): Untersetzer mit Rand – MINT-CAD-Skript (Skizze + Part Design)
# Eine runde Scheibe, oben eine flache Mulde, damit kein Tropfen auf den Tisch läuft.
import MintCADBau as cad

durchmesser = 90  # [60:1:120] Durchmesser in mm
dicke = 5  # [3:0.5:10] Dicke in mm
rand = 5  # [2:0.5:15] Breite des Rands in mm
tiefe = 2  # [0.5:0.5:4] Tiefe der Mulde in mm

koerper = cad.koerper("Untersetzer")

# 1. Grundform: Kreis um den Ursprung skizzieren und aufpolstern
umriss = cad.skizze(koerper, "Umriss", "XY")
cad.kreis(umriss, 0, 0, durchmesser)
cad.pad(koerper, "Scheibe", umriss, dicke)

# 2. Mulde: kleinerer Kreis auf der Oberseite, „tiefe“ mm herausschneiden (Tasche)
muldenskizze = cad.skizze(koerper, "Muldenskizze", "XY", abstand=dicke)
cad.kreis(muldenskizze, 0, 0, durchmesser - 2 * rand)
cad.tasche(koerper, "Mulde", muldenskizze, tiefe)
