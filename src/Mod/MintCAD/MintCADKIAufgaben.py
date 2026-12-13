# SPDX-License-Identifier: LGPL-2.1-or-later
"""MINT-CAD KI-Assistent: Aufgabensammlung mit Kontrollmaßen, Hilfen und Musterlösung.

Aufgaben 1–9, Maße, Kontrollwerte und Hilfen stammen aus NIT-CAD (docs/anleitung/aufgaben.md, app/beispiele/)
von Volker Rust, MIT-Lizenz. Die Musterlösungen sind für MINT-CAD neu geschrieben (dort OpenSCAD, PythonSCAD
oder FreeCAD-Part): Skizze + Part Design,
damit die Lernenden jeden Schritt in der Zeitleiste sehen und weiterbearbeiten können.
Die Skripte liegen im Unterordner Aufgaben/.
"""

import os

import FreeCAD
import FreeCADGui as Gui
from PySide6 import QtCore, QtWidgets

import MintCADKIPrompts as KP

ORDNER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "Aufgaben")

AUFGABEN = [
    {
        "titel": "Namensschild",
        "stufe": "🟢 Stufe 1 · Einstieg",
        "datei": "aufgabe1_namensschild.py",
        "dokument": "Namensschild",
        "lernziel": "Skizze → Aufpolsterung → Tasche, Schrift als Skizze, Maße als Parameter.",
        "auftrag": [
            "ein Schild für die Zimmertür oder den Spind",
            "Platte 80 × 25 × 3 mm",
            "zwei Löcher Ø 4 mm zum Anschrauben, die Lochmitten 6 mm vom linken und rechten Rand, mittig in der Breite",
            "dein Name in der Mitte, 10 mm hoch, 1 mm erhaben (er steht oben vor)",
        ],
        "kontrolle": "Maße 80 × 25 × 4 mm. Mit dem Messwerkzeug vom linken Rand des einen Lochs zum linken Rand des "
                     "anderen: 68 mm.",
        "hilfen": [
            ("Das Gerüst",
             "Die Platte ist symmetrisch: Rechteck mittig um den Ursprung skizzieren und 3 mm aufpolstern (Pad). "
             "Die zwei Lochmitten liegen auf der Oberseite bei x = ±(80/2 − 6) = ±34. Eine <b>Bohrung</b> "
             "„durch alles“ schneidet sie ganz durch – so bleibt keine hauchdünne Haut im Loch stehen."),
            ("Die Schrift",
             "In der Oberfläche: im Arbeitsbereich Draft den Befehl ShapeString (Text als Form) verwenden und die Form im Körper aufpolstern. Im Skript "
             "zeichnet <code>cad.schrift(skizze, name, 10, x, y)</code> den Umriss der Buchstaben in "
             "eine Skizze auf der Oberseite; ein Pad mit der Länge <code>erhaben</code> macht daraus einen Körper."),
        ],
        "chat": "Ich möchte in MINT-CAD ein Namensschild konstruieren: Platte 80 × 25 × 3 mm, zwei Löcher Ø 4 mm, "
                "die Lochmitten 6 mm vom Rand, mein Name 10 mm hoch und 1 mm erhaben in der Mitte. Bitte alle Maße als "
                "Parameter und erkläre mir kurz, was jeder Schritt macht.",
        "weiter": "Ändere den Namen im Reiter Parameter: Passt er noch auf die Platte? Wie musst du "
                  "<code>laenge</code> wählen, damit ein langer Name Platz hat?",
    },
    {
        "titel": "Untersetzer",
        "stufe": "🟢 Stufe 1 · Einstieg",
        "datei": "aufgabe2_untersetzer.py",
        "dokument": "Untersetzer",
        "lernziel": "Kreis skizzieren und aufpolstern, eine Mulde als Tasche herausschneiden.",
        "auftrag": [
            "ein runder Untersetzer für Gläser; ein Rand hält Tropfen auf",
            "Scheibe Ø 90 mm, 5 mm dick",
            "oben eine Mulde, 2 mm tief, mit 5 mm breitem Rand (die Mulde hat also Ø 80 mm)",
        ],
        "kontrolle": "Maße 90 × 90 × 5 mm, Volumen etwa 21 700 mm³ (21,7 cm³).",
        "hilfen": [
            ("Wo beginnt die Mulde?",
             "Die Mulde ist ein Kreis in einer Skizze auf der Oberseite (XY-Ebene, Abstand 5 mm). Die Tasche "
             "schneidet von dort <code>tiefe</code> = 2 mm nach unten. Ihr Durchmesser ist "
             "<code>durchmesser - 2 * rand</code>."),
            ("Ganz rund – oder eckig?",
             "MINT-CAD rechnet mit echten Kreisen, nicht mit Vielecken. Erst beim Export als STL für den 3D-Drucker "
             "wird der Kreis in Dreiecke zerlegt. Wie fein, stellst du beim Export ein."),
        ],
        "chat": "Ich brauche in MINT-CAD einen Untersetzer: Ø 90 mm, 5 mm dick, oben eine 2 mm tiefe Mulde mit 5 mm "
                "Rand. Was ist der Unterschied zwischen einer Aufpolsterung (Pad) und einer Tasche (Pocket)?",
        "weiter": "Erstelle im Arbeitsbereich TechDraw eine Zeichnung: In der Vorderansicht ist die Mulde "
                  "gestrichelt, weil man sie von vorn nicht sieht. Wie viel cm³ Material sparst du durch die Mulde?",
    },
    {
        "titel": "Stiftehalter",
        "stufe": "🟢 Stufe 1 · Einstieg",
        "datei": "aufgabe3_stiftehalter.py",
        "dokument": "Stiftehalter",
        "lernziel": "Skizze → Aufpolsterung → Tasche: einen Körper aufbauen und Positionen aus Maßen ausrechnen.",
        "auftrag": [
            "Klotz 60 × 40 × 50 mm (Länge × Breite × Höhe)",
            "sechs Bohrungen Ø 10 mm von oben, 40 mm tief, in zwei Reihen zu je drei",
            "Abstand der Bohrungen 18 mm, in beiden Richtungen; die Gruppe sitzt in der Mitte der Oberseite",
        ],
        "kontrolle": "Maße 60 × 40 × 50 mm, Volumen etwa 101 150 mm³ (101,2 cm³) – steht nach dem Berechnen unten "
                     "im KI-Assistenten. Mit dem Messwerkzeug von einem Lochrand zum gleichen Rand des Nachbarlochs: "
                     "18 mm.",
        "hilfen": [
            ("Wo liegt der Ursprung?",
             "Der Klotz ist symmetrisch: Leg den Ursprung in die Mitte des Grundrisses (Rechteck mittig, "
             "Randbedingung „symmetrisch“ zum Ursprung). Dann ist auch die Mitte der Oberseite bei x = 0, y = 0."),
            ("Wo liegen die Lochmitten?",
             "Die drei Löcher einer Reihe liegen bei x = −18, 0 und 18. Die zwei Reihen liegen 9 mm vor und hinter "
             "der Mitte: y = −9 und 9. Die Punkte kommen in eine Skizze auf der Oberseite (Abstand 50 mm)."),
            ("Bohrung statt Tasche",
             "Für runde Löcher gibt es das Werkzeug <b>Bohrung</b>: Es setzt an jedem Kreismittelpunkt ein Loch mit "
             "Durchmesser und Tiefe. Mit Tiefe 40 mm liegt der Boden bei z = 50 − 40 = 10."),
        ],
        "chat": "Schreib mir ein MINT-CAD-Skript (Skizze + Bohrung) für einen Stiftehalter: Klotz 60 × 40 × 50 mm, "
                "sechs Bohrungen Ø 10 mm und 40 mm tief von oben, 2 Reihen zu 3, Abstand 18 mm, mittig. Rechne die "
                "Positionen bitte aus den Parametern aus, nicht mit festen Zahlen.",
        "weiter": "Doppelklick auf die Skizze „Bohrbild“ in der Zeitleiste: Dort siehst du die sechs Kreise. Ergänze "
                  "eine dritte Reihe: Wie groß darf <code>abstand</code> höchstens sein, damit vorn und hinten noch "
                  "2 mm Wand stehen bleiben?",
    },
    {
        "titel": "Handyständer",
        "stufe": "🟡 Stufe 2 · Fortgeschritten",
        "datei": "aufgabe4_handystaender.py",
        "dokument": "Handystaender",
        "lernziel": "Profile in der Seitenansicht skizzieren, eine gekippte Lehne berechnen (Sinus, Kosinus), eine "
                    "Bedingung mit <code>if</code>.",
        "auftrag": [
            "ein Ständer, in dem das Handy schräg steht; das Ladekabel geht unten durch",
            "Bodenplatte 80 mm tief, 70 mm breit, 5 mm dick",
            "vorn eine Lippe, 15 mm hoch, damit das Handy nicht wegrutscht",
            "22 mm hinter der Vorderkante eine Lehne: 90 mm lang, 5 mm dick, um 65° gegen den Tisch geneigt",
            "in der Mitte ein Kabelschlitz, 12 mm breit, durch Lippe und Boden bis zur Lehne; bei "
            "<code>kabel = 0</code> gibt es keinen Schlitz",
        ],
        "kontrolle": "Maße 80 × 70 × 86,6 mm, Volumen etwa 60 700 mm³ (60,7 cm³).",
        "hilfen": [
            ("Die Lehne kippen",
             "Die Lehne ist ein Rechteck 5 × 90 mm in der Seitenansicht, um 90° − 65° = 25° nach hinten gekippt. "
             "Jede Ecke (u, v) des aufrechten Rechtecks landet bei x = 22 + u · cos 25° + v · sin 25° und "
             "z = 5 − u · sin 25° + v · cos 25°. Die Hilfsfunktion <code>gekippt(u, v)</code> rechnet das aus."),
            ("Schlitz nur, wenn gewünscht",
             "<code>if kabel &gt; 0:</code> – nur dann entstehen Skizze und Tasche für den Schlitz. Die Skizze liegt "
             "in Höhe der Lippe, die Tasche „durch alles“ schneidet durch Lippe und Boden."),
        ],
        "chat": "Ich möchte in MINT-CAD einen Handyständer bauen. Erkläre mir zuerst nur, wie ich ein Rechteck um "
                "65° kippe und wie man die neuen Eckpunkte mit Sinus und Kosinus ausrechnet. Den Rest baue ich selbst.",
        "weiter": "Miss die Öffnung zwischen Lippe und Lehne: Passt dein Handy mit Hülle? Teste Winkel von 55° bis 75° "
                  "mit dem Schieberegler. Wie legst du das Teil am besten auf das Druckbett?",
    },
    {
        "titel": "Bohrerständer",
        "stufe": "🟡 Stufe 2 · Fortgeschritten",
        "datei": "aufgabe5_bohrerstaender.py",
        "dokument": "Bohrerstaender",
        "lernziel": "Eine <code>for</code>-Schleife zeichnet viele ähnliche Kreise. Rechnen mit der Laufvariablen, "
                    "Text aus Zahlen, Gravur als Tasche.",
        "auftrag": [
            "ein Block für acht Bohrer von 3 bis 10 mm; vor jedem Loch steht der Durchmesser",
            "acht Bohrungen: Ø 3, 4, 5 … 10 mm, jede 0,3 mm größer (Spiel), 15 mm tief",
            "Abstand der Lochmitten 15 mm, die erste und letzte Lochmitte 10 mm von der Stirnseite",
            "Block 25 mm breit und 20 mm hoch; die Länge ergibt sich aus der Anzahl",
            "vor jedem Loch die Zahl (3, 4, …), 4 mm hoch und 0,6 mm tief eingraviert",
        ],
        "kontrolle": "Maße 125 × 25 × 20 mm, Volumen etwa 57 600 mm³ (57,6 cm³). Stell <code>anzahl</code> auf 5: "
                     "Der Block wird 80 mm lang.",
        "hilfen": [
            ("Die Schleife",
             "<code>for i in range(int(anzahl)):</code><br><code>d = kleinster + i * schritt</code> (3, 4, 5, …)<br>"
             "<code>x = rand + i * abstand</code> (10, 25, 40, …)<br>Jeder Durchlauf fügt der Skizze „Bohrbild“ einen "
             "Kreis mit dem Durchmesser <code>d + spiel</code> hinzu. Weil jedes Loch einen anderen Durchmesser hat, "
             "schneidet sie EINE Tasche aus – eine Bohrung hätte nur einen Durchmesser."),
            ("Die Länge des Blocks",
             "Zwischen der ersten und letzten Lochmitte liegen <code>anzahl - 1</code> Abstände. Dazu kommt vorn und "
             "hinten der Rand: <code>laenge = (anzahl - 1) * abstand + 2 * rand</code>."),
        ],
        "chat": "Ich baue in MINT-CAD einen Bohrerständer mit einer for-Schleife. Wie schreibe ich die Zahl d als Text "
                "vor jedes Loch, und wie wird er 0,6 mm tief in die Oberseite graviert?",
        "weiter": "Druck zuerst ein Teststück mit nur drei Löchern (<code>anzahl = 3</code>). Passen die Bohrer? Dann "
                  "<code>spiel</code> anpassen. In einer TechDraw-Zeichnung kannst du die gleichen Abstände als "
                  "Teilung bemaßen: „7× 15 (= 105)“.",
    },
    {
        "titel": "Winkel mit Fase und Bohrungen",
        "stufe": "🟡 Stufe 2 · Fortgeschritten",
        "datei": "aufgabe6_winkel.py",
        "dokument": "Winkel",
        "lernziel": "Ein Profil skizzieren und aufpolstern, eine bestimmte Kante finden und anfasen (Chamfer), "
                    "Bohrungen in zwei Richtungen.",
        "auftrag": [
            "ein Haltewinkel, wie ihn Maschinenbauer oft zeichnen",
            "Grundplatte 60 × 40 × 8 mm; am rechten Ende ein aufrechter Schenkel, 12 mm dick, Gesamthöhe 30 mm",
            "an der oberen Innenkante des Schenkels eine Fase 3 mm",
            "in der Mitte der freien Platte eine Bohrung Ø 8 mm, senkrecht",
            "zwei Befestigungslöcher Ø 5 mm, je 8 mm vom linken und vorderen bzw. hinteren Rand",
            "eine Querbohrung Ø 6 mm waagerecht durch den Schenkel, mittig in der Breite und auf halber Höhe "
            "zwischen Platte und Oberkante",
        ],
        "kontrolle": "Maße 60 × 40 × 30 mm, Volumen etwa 28 500 mm³ (28,5 cm³).",
        "hilfen": [
            ("Ein Profil statt zwei Quader",
             "Platte und Schenkel sind zusammen ein Profil in der Vorderansicht (Ebene XZ): (0, 0), (60, 0), "
             "(60, 30), (48, 30), (48, 8), (0, 8). Ein Pad zieht es 40 mm in die Breite – symmetrisch zur Skizze, "
             "dann liegt die Mitte der Breite bei y = 0."),
            ("Die richtige Kante finden",
             "In der Oberfläche: die Kante anklicken und auf <b>Fase</b> klicken – als letzten Schritt (Regel 2). "
             "Im Skript: Die gesuchte Kante liegt ganz oben (z = 30) und innen (x = 60 − 12 = 48). "
             "<code>cad.fase(koerper, \"Fase_Innenkante\", fase, [(48, 0, 30)])</code> nimmt die Kante, die dem "
             "Punkt (48, 0, 30) am nächsten liegt."),
            ("Waagerecht bohren",
             "Für die Querbohrung kommt der Mittelpunkt in eine Skizze auf der YZ-Ebene, 60 mm verschoben (Außenseite "
             "des Schenkels). Eine Bohrung „durch alles“ geht von dort waagerecht durch den Schenkel."),
        ],
        "chat": "Wie wähle ich in meinem MINT-CAD-Skript die obere Innenkante meines Winkels, um nur diese eine "
                "Kante mit cad.fase anzufasen? Erklär es mir an meinem Code.",
        "weiter": "Erstelle im Arbeitsbereich <b>TechDraw</b> eine technische Zeichnung mit drei Ansichten: Fase, "
                  "Stufe und alle Bohrungen erscheinen, verdeckte Kanten gestrichelt. Vergleiche sie mit einer "
                  "Zeichnung, die du von Hand gemacht hast.",
    },
    {
        "titel": "Regalwinkel (mit FEM)",
        "stufe": "🔴 Stufe 3 · Oberstufe",
        "datei": "aufgabe7_regalwinkel.py",
        "dokument": "Regalwinkel",
        "lernziel": "Profil in der Vorderansicht skizzieren, Rundung (Fillet) und Rippe; mit FEM nachweisen, was "
                    "beides bringt.",
        "auftrag": [
            "ein L-Winkel trägt ein Regalbrett: ein Schenkel kommt an die Wand, einer unter das Brett",
            "beide Schenkel 80 mm lang, 30 mm breit, 5 mm dick",
            "in der Innenecke eine Rundung mit Radius 4 mm",
            "in der Mitte eine dreieckige Rippe, 4 mm dick, die an beiden Schenkeln 50 mm weit reicht; mit "
            "<code>mit_rippe = False</code> gibt es keine Rippe",
            "je Schenkel zwei Schraubenlöcher Ø 5 mm bei 3/4 der Schenkellänge, links und rechts neben der Rippe",
        ],
        "kontrolle": "Maße 80 × 30 × 80 mm, Volumen etwa 27 000 mm³ (27 cm³).",
        "hilfen": [
            ("Das L-Profil",
             "Skizziere das L in der Vorderansicht (Ebene XZ) als geschlossenen Linienzug mit sechs Punkten: "
             "(0, 0), (80, 0), (80, 5), (5, 5), (5, 80), (0, 80). Ein Pad zieht es 30 mm in die Breite."),
            ("Die Rippe",
             "Die Rippe ist ein Dreieck in derselben Ebene: (5, 5), (50, 5), (5, 50). Ein Pad 4 mm, symmetrisch zur "
             "Skizze, setzt sie genau in die Mitte der Breite."),
            ("So rechnest du mit FEM",
             "Öffne im KI-Assistenten den Reiter <b>FEM</b>. Klicke im 3D-Fenster die Rückseite des senkrechten "
             "Schenkels an (sie liegt an der Wand) → <b>📌 Einspannung</b>. Dann die Oberseite des waagerechten "
             "Schenkels (dort liegt das Brett) → <b>➜ Kraftfläche</b>. Kraft 100 N nach unten (etwa 10 kg Bücher), "
             "Werkstoff PLA, dann <b>▶ FEM berechnen</b>."),
        ],
        "chat": "Ich habe einen Regalwinkel in MINT-CAD. Warum wird die Spannung in einer scharfen Innenecke so groß "
                "(Kerbwirkung), und warum hilft eine Rundung? Erkläre es für die Oberstufe.",
        "weiter": "<b>Forschungsauftrag:</b> Rechne vier Fälle mit FEM und trage die größte Spannung und die größte "
                  "Verschiebung in eine Tabelle ein: mit und ohne Rippe, mit Rundung 4 mm und mit "
                  "<code>rundung = 0</code>. Was bringt mehr? Wie viel Material kostet die Rippe (Volumen)? "
                  "Tipp: Nach dem Ändern eines Reglers findet der Reiter FEM die gewählten Flächen selbst wieder.",
    },
    {
        "titel": "Box mit Deckel",
        "stufe": "🔴 Stufe 3 · Oberstufe",
        "datei": "aufgabe8_box.py",
        "dokument": "Box",
        "lernziel": "Eine eigene Funktion mit Parametern schreiben und zweimal verwenden. Passungen: Wie viel Luft "
                    "braucht ein Deckel?",
        "auftrag": [
            "eine Box mit Stülpdeckel; beide Teile liegen nebeneinander, so wie sie gedruckt werden",
            "Innenmaß der Box 60 × 40 × 25 mm, Wand und Boden 2 mm",
            "schreibe eine Funktion <code>schale(name, l, b, h, w)</code> für eine oben offene Schale mit Innenmaß "
            "l × b × h und Wandstärke w",
            "die Box ist eine Schale; der Deckel ist auch eine Schale, 8 mm hoch, innen so groß wie die Box außen plus "
            "0,3 mm Spiel an jeder Seite",
            "der Deckel liegt 10 mm neben der Box",
        ],
        "kontrolle": "Maße 142,6 × 48,6 × 27 mm, Volumen etwa 26 300 mm³ (26,3 cm³), 2 Körper. Im Modellbaum steht "
                     "„Box (außen 64,0 × 44,0 mm)“ und „Deckel (innen 64,6 × 44,6 mm)“.",
        "hilfen": [
            ("Die Schale",
             "Jede Schale ist ein eigener Körper: Außenrechteck skizzieren und <code>h + w</code> hoch aufpolstern, "
             "dann ein Innenrechteck (um w nach innen versetzt) oben skizzieren und als Tasche <code>h</code> tief "
             "herausschneiden – unten bleibt der Boden w stehen."),
            ("Das Innenmaß des Deckels",
             "Die Box ist außen <code>l + 2 * w</code> lang. Der Deckel soll innen noch 2 × Spiel größer sein: "
             "<code>schale(\"Deckel\", l + 2 * w + 2 * spiel, b + 2 * w + 2 * spiel, rand_h, w, x0=…)</code>. "
             "Gedreht wird er nicht; auf dem Druckbett liegt er mit der offenen Seite nach oben."),
        ],
        "chat": "Ich konstruiere in MINT-CAD eine Box mit Deckel. Wie viel Spiel braucht ein Stülpdeckel beim "
                "3D-Druck, damit er weder klemmt noch wackelt? Erkläre, was eine Passung ist.",
        "weiter": "Druck zwei Deckel mit 0,2 und 0,4 mm Spiel. Welcher passt besser? Erweitere die Funktion um einen "
                  "Parameter <code>fach</code>, der eine Trennwand in die Box setzt.",
    },
    {
        "titel": "Wabenuntersetzer",
        "stufe": "🔴 Stufe 3 · Oberstufe",
        "datei": "aufgabe9_waben.py",
        "dokument": "Wabenuntersetzer",
        "lernziel": "Zwei verschachtelte Schleifen, eine Bedingung, Geometrie des Sechsecks (√3).",
        "auftrag": [
            "ein runder Untersetzer mit sechseckigen Löchern, wie Bienenwaben",
            "Scheibe Ø 100 mm, 4 mm dick; am Rand 6 mm volles Material",
            "Waben mit 10 mm Schlüsselweite (von Seite zu Seite), 2 mm Steg dazwischen",
            "Reihen im Abstand (10 + 2) · √3 / 2 mm, jede zweite Reihe um eine halbe Wabe versetzt",
            "nur Waben, die ganz in den Kreis passen; die Anzahl steht im Modellbaum",
        ],
        "kontrolle": "Maße 100 × 100 × 4 mm, Volumen etwa 18 600 mm³ (18,6 cm³). Im Modellbaum heißt die Tasche "
                     "„37 Waben“.",
        "hilfen": [
            ("Ein Sechseck",
             "Der Radius bis zur Ecke ist <code>r_ecke = wabe / math.sqrt(3)</code>. Die sechs Ecken liegen bei "
             "30°, 90°, 150° … (eine Spitze nach oben): x = r · cos(w), y = r · sin(w). So liegen die Waben einer "
             "Reihe Seite an Seite, und die nächste Reihe greift versetzt in die Lücken."),
            ("Passt die Wabe in den Kreis?",
             "Die Wabenmitte darf höchstens <code>grenze = durchmesser / 2 - rand - r_ecke</code> von der Mitte "
             "entfernt sein. <code>math.hypot(x, y)</code> rechnet den Abstand aus (Satz des Pythagoras)."),
        ],
        "chat": "Ich setze in MINT-CAD Sechsecke in versetzten Reihen. Warum ist der Reihenabstand (Wabe + Steg) · √3 / 2? "
                "Zeig es mir mit einer Skizze aus Text.",
        "weiter": "Eine volle Scheibe hätte π · 50² · 4 mm³ ≈ 31,4 cm³. Wie viel Prozent Material sparen die Waben? "
                  "Doppelklick auf die Skizze „Wabenmuster“ zeigt alle Sechsecke.",
    },
]


def code(aufgabe):
    with open(os.path.join(ORDNER, aufgabe["datei"]), encoding="utf-8") as fh:
        return fh.read()


class AufgabenDialog(QtWidgets.QDialog):
    """Aufgabenliste links, Auftrag rechts; Hilfen klappen per Klick auf."""

    def __init__(self, panel, parent=None):
        super().__init__(parent)
        self.panel = panel
        self.offen = set()
        self.setWindowTitle("MINT-CAD – Aufgaben")
        self.setWindowFlag(QtCore.Qt.WindowType.Tool, True)
        self.resize(880, 680)

        lay = QtWidgets.QHBoxLayout(self)
        self.liste = QtWidgets.QListWidget()
        self.liste.setMaximumWidth(220)
        for a in AUFGABEN:
            self.liste.addItem("%s\n%s" % (a["titel"], a["stufe"]))
        self.liste.currentRowChanged.connect(self._zeigen)
        lay.addWidget(self.liste)

        rechts = QtWidgets.QVBoxLayout()
        self.text = QtWidgets.QTextBrowser()
        self.text.setOpenLinks(False)
        self.text.anchorClicked.connect(self._link)
        rechts.addWidget(self.text, 1)
        knoepfe = QtWidgets.QHBoxLayout()
        self.b_chat = QtWidgets.QPushButton("💬 Für den Chat kopieren")
        self.b_chat.clicked.connect(self._chat)
        self.b_loesung = QtWidgets.QPushButton("▶ Musterlösung laden")
        self.b_loesung.setToolTip("Erst selbst probieren! Die Lösung entsteht in einem neuen Dokument.")
        self.b_loesung.clicked.connect(self._loesung)
        self.b_loesung.setVisible(FreeCAD.ParamGet("User parameter:BaseApp/Preferences/MintCAD/KI")
                                  .GetBool("Musterloesungen", True))
        schliessen = QtWidgets.QPushButton("Schließen")
        schliessen.clicked.connect(self.close)
        knoepfe.addWidget(self.b_chat)
        knoepfe.addWidget(self.b_loesung)
        knoepfe.addStretch(1)
        knoepfe.addWidget(schliessen)
        rechts.addLayout(knoepfe)
        lay.addLayout(rechts, 1)
        self.liste.setCurrentRow(0)

    def aufgabe(self):
        return AUFGABEN[max(self.liste.currentRow(), 0)]

    def _zeigen(self, _row=None):
        a = self.aufgabe()
        h = ["<h2>%s</h2><p>%s</p>" % (a["titel"], a["stufe"]),
             "<p><b>Lernziel:</b> %s</p>" % a["lernziel"],
             "<p><b>Auftrag:</b></p><ul>%s</ul>" % "".join("<li>%s</li>" % x for x in a["auftrag"]),
             "<p><b>Kontrolle:</b> %s</p>" % a["kontrolle"],
             self._vorgehen(),
             "<p><b>Hilfen</b> (nur aufklappen, wenn du nicht weiterkommst):</p>"]
        for i, (titel, text) in enumerate(a["hilfen"]):
            key = "%s:%d" % (a["datei"], i)
            if key in self.offen:
                h.append("<p>▼ <a href='hilfe:%d'>Hilfe %d: %s</a><br>%s</p>" % (i, i + 1, titel, text))
            else:
                h.append("<p>▶ <a href='hilfe:%d'>Hilfe %d: %s</a></p>" % (i, i + 1, titel))
        if self._tutor():
            h.append("<p><b>Für den Tutor:</b> „Für den Chat kopieren“ schickt den Auftrag an den Tutor. Er hilft "
                     "dir beim Planen, verrät aber keine Lösung.</p>")
        else:
            h.append("<p><b>Idee für den Chat:</b><br><i>%s</i></p>" % a["chat"])
        h.append("<p><b>Weiterdenken:</b> %s</p>" % a["weiter"])
        bar = self.text.verticalScrollBar().value()
        self.text.setHtml("".join(h))
        self.text.verticalScrollBar().setValue(bar)

    def _link(self, url):
        s = url.toString()
        if s.startswith("hilfe:"):
            key = "%s:%s" % (self.aufgabe()["datei"], s.split(":", 1)[1])
            self.offen ^= {key}
            self._zeigen()

    @staticmethod
    def _tutor():
        import MintCADKI
        return MintCADKI.modus() == "Tutor"

    def _vorgehen(self):
        if self._tutor():
            return ("<p><b>So gehst du vor:</b> Skizze auf Papier machen, dann im KI-Assistenten (Reiter Tutor) "
                    "deinen Plan aufschreiben und selbst konstruieren. Mit „🔍 Konstruktion prüfen“ kontrollierst "
                    "du dein Modell. Erst wenn du nicht weiterkommst: Hilfen hier oder Hinweise beim Tutor.</p>")
        return ("<p><b>So gehst du vor:</b> Skizze auf Papier machen, dann selbst konstruieren – in der "
                "MINT-CAD-Oberfläche oder mit der KI im Chat. Verstehst du eine Zeile nicht, markiere sie im Reiter "
                "Code und wähle im Rechtsklick-Menü „Erklär mir das“.</p>")

    def showEvent(self, e):
        self._zeigen()
        super().showEvent(e)

    def _chat(self):
        a = self.aufgabe()
        if self._tutor():
            import re
            auftrag = [re.sub(r"<[^>]+>", "", x).replace("&gt;", ">").replace("&lt;", "<") for x in a["auftrag"]]
            lernziel = re.sub(r"<[^>]+>", "", a["lernziel"])
            self.panel._copy(KP.task_report(a["titel"], auftrag, lernziel), "Aufgabe für den Tutor")
        else:
            self.panel._copy(a["chat"], "Idee für den Chat")

    def _loesung(self):
        a = self.aufgabe()
        ans = QtWidgets.QMessageBox.question(
            self, "Musterlösung",
            "Erst selbst probieren!\n\nDie Musterlösung „%s“ wird in einem neuen Dokument berechnet; "
            "deine eigene Arbeit bleibt unverändert. Laden?" % a["titel"])
        if ans != QtWidgets.QMessageBox.StandardButton.Yes:
            return
        FreeCAD.newDocument(a["dokument"])
        Gui.SendMsgToActiveView("ViewFit")
        self.panel.load_code(code(a), "Musterlösung " + a["titel"])
        self.panel.run(source="Musterlösung")
