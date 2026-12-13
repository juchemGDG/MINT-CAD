# Aufgabe 7 (Stufe 3): Regalwinkel für die FEM-Rechnung – MINT-CAD-Skript (Skizze + Part Design)
# Ein L-Winkel: ein Schenkel an die Wand (bei x = 0), einer unter das Brett. Rundung und Rippe machen ihn steifer.
import MintCADBau as cad

schenkel = 80  # [40:1:150] Länge beider Schenkel in mm
breite = 30  # [15:1:60] Breite in mm
dicke = 5  # [2:0.5:12] Materialstärke in mm
rundung = 4  # [0:0.5:10] Rundung in der Innenecke in mm (0 = scharfe Ecke)
mit_rippe = True  # Rippe in der Mitte
rippe_dicke = 4  # [2:0.5:10] Dicke der Rippe in mm
rippe_laenge = 50  # [20:1:140] Wie weit die Rippe an den Schenkeln entlang reicht (mm)
loch = 5  # [3:0.5:8] Schraubenlöcher in mm

koerper = cad.koerper("Regalwinkel")

# 1. Grundform: L-Profil in der Vorderansicht (Ebene XZ: u = x, v = z), beidseitig in die Breite ziehen
profil = cad.skizze(koerper, "L_Profil", "XZ")
cad.vieleck(profil, [(0, 0), (schenkel, 0), (schenkel, dicke), (dicke, dicke), (dicke, schenkel), (0, schenkel)])
cad.pad(koerper, "Winkel", profil, breite, beidseitig=True)

# 2. Innenecke runden: Dort ist die Spannung am größten (Kerbwirkung). Die Rundung kommt hier ausnahmsweise
#    vor der Rippe, weil die Rippe auf der gerundeten Ecke aufsitzt.
if rundung > 0:
    cad.rundung(koerper, "Rundung", rundung, [(dicke, 0, dicke)])

# 3. Rippe: Dreieck in derselben Ebene, das beide Schenkel verbindet; beidseitig, also mittig
if mit_rippe:
    rippen_skizze = cad.skizze(koerper, "Rippen_Skizze", "XZ")
    cad.vieleck(rippen_skizze, [(dicke, dicke), (rippe_laenge, dicke), (dicke, rippe_laenge)])
    cad.pad(koerper, "Rippe", rippen_skizze, rippe_dicke, beidseitig=True)

# 4. Je zwei Schraubenlöcher links und rechts neben der Rippe, bei 3/4 der Schenkellänge
lochstelle = schenkel * 0.75
brett = cad.skizze(koerper, "Brett_Lochbild", "XY", abstand=dicke)    # Oberseite des waagerechten Schenkels
wand = cad.skizze(koerper, "Wand_Lochbild", "YZ", abstand=dicke)      # Innenseite des senkrechten Schenkels
for y in (-breite / 4, breite / 4):
    cad.punkt(brett, lochstelle, y)
    cad.punkt(wand, y, lochstelle)
cad.bohrung(koerper, "Brettloecher", brett, loch)
cad.bohrung(koerper, "Wandloecher", wand, loch)
