# SPDX-License-Identifier: LGPL-2.1-or-later
"""MINT-CAD KI-Assistent: Aufgabensammlung mit Kontrollmaßen, Hilfen und Musterlösung.

Aufgaben, Maße, Kontrollwerte und Hilfen stammen aus NIT-CAD (docs/anleitung/aufgaben.md,
app/beispiele/aufgabe3_stiftehalter_freecad.py, aufgabe6_winkel_freecad.py,
aufgabe7_regalwinkel_freecad.py) von Volker Rust,
MIT-Lizenz. Die Musterlösungen sind für MINT-CAD neu geschrieben: Skizze + Part Design statt Part,
damit die Lernenden jeden Schritt in der Zeitleiste sehen und weiterbearbeiten können.
Die Skripte liegen im Unterordner Aufgaben/.
"""

import os

import FreeCAD
import FreeCADGui as Gui
from PySide6 import QtCore, QtWidgets

ORDNER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "Aufgaben")

AUFGABEN = [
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
            ("Radius, nicht Durchmesser",
             "Part.Circle(Mitte, Normale, radius) will den <b>Radius</b>, also <code>loch / 2</code>. "
             "Die Kreise kommen in eine Skizze auf der Oberseite: <code>skizze(\"Bohrbild\", hoehe)</code>."),
            ("Wo liegen die Lochmitten?",
             "Die Mitte der Oberseite liegt bei x = 30, y = 20. Die drei Löcher einer Reihe liegen bei "
             "x = 30 − 18, 30 und 30 + 18. Die zwei Reihen liegen 9 mm vor und hinter der Mitte: y = 20 − 9 und "
             "20 + 9."),
            ("Wie tief schneidet die Tasche?",
             "Eine Tasche (PartDesign::Pocket) schneidet von der Skizze aus nach unten. Mit "
             "<code>Length = tiefe</code> ist die Bohrung genau 40 mm tief; der Boden liegt bei z = 50 − 40 = 10."),
        ],
        "chat": "Schreib mir ein MINT-CAD-Skript (Skizze + Part Design) für einen Stiftehalter: Klotz 60 × 40 × 50 mm, "
                "sechs Bohrungen Ø 10 mm und 40 mm tief von oben, 2 Reihen zu 3, Abstand 18 mm, mittig. Rechne die "
                "Positionen bitte aus den Parametern aus, nicht mit festen Zahlen.",
        "weiter": "Doppelklick auf die Skizze „Bohrbild“ in der Zeitleiste: Dort siehst du die sechs Kreise. Ergänze "
                  "eine dritte Reihe: Wie groß darf <code>abstand</code> höchstens sein, damit vorn und hinten noch "
                  "2 mm Wand stehen bleiben?",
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
             "(60, 30), (48, 30), (48, 8), (0, 8). Ein Pad zieht es 40 mm in die Breite."),
            ("Die richtige Kante finden",
             "In der Oberfläche: die Kante anklicken und auf <b>Fase</b> klicken. Im Skript: Ein Körper hat viele "
             "Kanten (<code>winkel.Shape.Edges</code>). Die gesuchte liegt ganz oben (z = 30) und innen "
             "(x = 60 − 12 = 48): Liegen <code>ZMin</code> und <code>ZMax</code> ihrer <code>BoundBox</code> bei 30 "
             "und <code>XMin</code> und <code>XMax</code> bei 48, ist es die richtige. Dann "
             "<code>PartDesign::Chamfer</code> mit <code>Base = (winkel, [\"EdgeN\"])</code> und "
             "<code>Size = fase</code>."),
            ("Waagerecht bohren",
             "Für die Querbohrung kommt der Kreis in eine Skizze auf der Außenseite des Schenkels (Ebene YZ bei "
             "x = 60). Die Tasche „ThroughAll“ schneidet von dort waagerecht durch den Schenkel."),
        ],
        "chat": "Wie finde ich in meinem MINT-CAD-Skript die obere Innenkante meines Winkels, um nur diese eine "
                "Kante mit PartDesign::Chamfer anzufasen? Erklär es mir an meinem Code.",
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
             "Die Rippe ist ein Dreieck in derselben Ebene: (5, 5), (50, 5), (5, 50). Die Skizze liegt in der Mitte "
             "der Breite, das Pad ist 4 mm lang."),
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
        self.resize(820, 640)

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
        self.b_chat = QtWidgets.QPushButton("💬 Idee für den Chat kopieren")
        self.b_chat.clicked.connect(self._chat)
        self.b_loesung = QtWidgets.QPushButton("▶ Musterlösung laden")
        self.b_loesung.setToolTip("Erst selbst probieren! Die Lösung entsteht in einem neuen Dokument.")
        self.b_loesung.clicked.connect(self._loesung)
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
             "<p><b>So gehst du vor:</b> Skizze auf Papier machen, dann selbst konstruieren – in der "
             "MINT-CAD-Oberfläche oder mit der KI im Chat. Verstehst du eine Zeile nicht, markiere sie im Reiter "
             "Code und wähle im Rechtsklick-Menü „Erklär mir das“.</p>",
             "<p><b>Hilfen</b> (nur aufklappen, wenn du nicht weiterkommst):</p>"]
        for i, (titel, text) in enumerate(a["hilfen"]):
            key = "%s:%d" % (a["datei"], i)
            if key in self.offen:
                h.append("<p>▼ <a href='hilfe:%d'>Hilfe %d: %s</a><br>%s</p>" % (i, i + 1, titel, text))
            else:
                h.append("<p>▶ <a href='hilfe:%d'>Hilfe %d: %s</a></p>" % (i, i + 1, titel))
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

    def _chat(self):
        self.panel._copy(self.aufgabe()["chat"], "Idee für den Chat")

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
