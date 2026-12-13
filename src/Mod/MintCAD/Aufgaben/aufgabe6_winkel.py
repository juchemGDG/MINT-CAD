# Aufgabe 6 (Stufe 2): Winkel mit Fase und Bohrungen – MINT-CAD-Skript (Skizze + Part Design)
# Grundplatte mit aufrechtem Schenkel. Bohrungen von oben, eine Querbohrung, zuletzt die Fase.
import MintCADBau as cad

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

koerper = cad.koerper("Winkel")
xi = laenge - schenkel                     # Innenseite des Schenkels

# 1. Grundform: Profil in der Vorderansicht (Ebene XZ: u = x, v = z), beidseitig in die Breite ziehen
profil = cad.skizze(koerper, "Profil", "XZ")
cad.vieleck(profil, [(0, 0), (laenge, 0), (laenge, hoehe), (xi, hoehe), (xi, dicke), (0, dicke)])
cad.pad(koerper, "Grundkoerper", profil, breite, beidseitig=True)

# 2. Bohrungen von oben (Skizze auf der Oberseite der Platte): große Bohrung mitten in der freien Platte,
#    zwei Befestigungslöcher links
mitte = cad.skizze(koerper, "Mittelbohrung_Skizze", "XY", abstand=dicke)
cad.punkt(mitte, xi / 2, 0)
cad.bohrung(koerper, "Mittelbohrung", mitte, bohrung)
befestigung = cad.skizze(koerper, "Befestigung_Skizze", "XY", abstand=dicke)
for y in (-(breite / 2 - rand), breite / 2 - rand):
    cad.punkt(befestigung, rand, y)
cad.bohrung(koerper, "Befestigungsloecher", befestigung, schraube)

# 3. Querbohrung: Skizze auf der Außenseite des Schenkels (Ebene YZ bei x = laenge: u = y, v = z)
aussen = cad.skizze(koerper, "Querbohrung_Skizze", "YZ", abstand=laenge)
cad.punkt(aussen, 0, (dicke + hoehe) / 2)
cad.bohrung(koerper, "Querbohrung", aussen, quer)

# 4. Zuletzt: Fase an der oberen Innenkante – die Kante, die dem Punkt (xi, 0, hoehe) am nächsten liegt
if fase > 0:
    cad.fase(koerper, "Fase_Innenkante", fase, [(xi, 0, hoehe)])
