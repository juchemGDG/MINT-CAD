# SPDX-License-Identifier: LGPL-2.1-or-later
"""MINT-CAD KI-Assistent, Modus Tutor: Die Lernenden konstruieren selbst, die KI hilft beim Denken.

Der Reiter folgt dem Arbeitsblatt „Konstruieren mit MINT-CAD“ und den Folgerungen aus dem OECD Digital Education
Outlook 2026:
  ① Mein Plan          Erst denken, dann klicken: die sechs Fragen aus Abschnitt 1 und die eigene Schrittliste.
                       Der Plan wird im Dokument gespeichert (Objekt „Konstruktionsplan“).
  ② Selbst prüfen      Konstruktions-Check nach den fünf Grundregeln – ohne KI. Erst danach den Modellstand an den
                       Tutor schicken.
  ③ Nicht weiter?      Hinweise in drei Stufen (Denkanstoß → Werkzeug → ein Schritt). Ein Hinweis braucht einen
                       eigenen Lösungsversuch; die nächste Stufe gibt es erst nach der vorigen.
  ④ Abschluss          Reflexionsfragen und Begriffe erklären lassen.
Jeder Knopf legt eine Nachricht in die Zwischenablage, die im KI-Chat (Browser) eingefügt wird.
"""

import FreeCAD
import FreeCADGui as Gui
from PySide6 import QtCore, QtGui, QtWidgets

import MintCADKIPrompts as KP
import MintCADKIPruefen as Pruefen

PLAN_OBJ = "Konstruktionsplan"
MIN_VERSUCH = 20          # Zeichen: so viel eigener Lösungsversuch muss beschrieben sein
ART_AUSWAHL = ("", "prismatisch → Pad", "rund um eine Achse → Drehen", "beides (Grundform … , dann …)", "weiß noch nicht")
COLORS = {"error": "#dc2626", "warn": "#d97706", "ok": "#16a34a", "info": None}
SYMBOLS = {"error": "✖", "warn": "⚠", "ok": "✔", "info": "ℹ"}


def _box(title):
    g = QtWidgets.QGroupBox(title)
    g.setStyleSheet("QGroupBox { font-weight:600; margin-top:8px; } "
                    "QGroupBox::title { subcontrol-origin: margin; left: 4px; padding: 0 3px; }")
    return g


def _hint(text):
    lab = QtWidgets.QLabel(text)
    lab.setWordWrap(True)
    lab.setForegroundRole(QtGui.QPalette.ColorRole.PlaceholderText)
    lab.setStyleSheet("font-size:11px; font-weight:400;")
    return lab


class TutorPanel(QtWidgets.QWidget):
    """Reiter „Tutor“. copy_fn(text, was) legt eine Nachricht in die Zwischenablage."""

    def __init__(self, copy_fn, parent=None):
        super().__init__(parent)
        self.copy_fn = copy_fn
        self._stufe = 1            # nächste freigegebene Hinweisstufe für das aktuelle Problem
        self._doc_name = None
        self._loading = False
        self._build()

    # ---------- Aufbau
    def _build(self):
        outer = QtWidgets.QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        intro = QtWidgets.QLabel("<b>Erst denken, dann klicken.</b> Du konstruierst selbst – der Tutor gibt "
                                 "Hinweise und Rückmeldung, aber keine Lösung.")
        intro.setWordWrap(True)
        intro.setStyleSheet("background:#eff6ff; border:1px solid #bfdbfe; border-radius:6px; padding:6px; "
                            "color:#1e3a8a;")
        outer.addWidget(intro)

        host = QtWidgets.QWidget()
        lay = QtWidgets.QVBoxLayout(host)
        lay.setContentsMargins(0, 0, 4, 0)
        lay.addWidget(self._plan_box())
        lay.addWidget(self._check_box())
        lay.addWidget(self._hint_box())
        lay.addWidget(self._end_box())
        lay.addStretch(1)
        scroll = QtWidgets.QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setWidget(host)
        outer.addWidget(scroll, 1)

    def _plan_box(self):
        box = _box("① Mein Plan")
        v = QtWidgets.QVBoxLayout(box)
        v.addWidget(_hint("Beantworte die Fragen – am besten mit einer Handskizze daneben."))
        form = QtWidgets.QFormLayout()
        form.setFieldGrowthPolicy(QtWidgets.QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        form.setRowWrapPolicy(QtWidgets.QFormLayout.RowWrapPolicy.WrapAllRows)
        self.plan = {}
        for key, label, hilfe in KP.PLAN_FELDER:
            if key == "art":
                w = QtWidgets.QComboBox()
                w.setEditable(True)
                w.addItems(ART_AUSWAHL)
                w.currentTextChanged.connect(self._plan_changed)
            elif key == "schritte":
                w = QtWidgets.QPlainTextEdit()
                w.setPlaceholderText(hilfe)
                w.setFixedHeight(90)
                w.textChanged.connect(self._plan_changed)
            else:
                w = QtWidgets.QLineEdit()
                w.setPlaceholderText(hilfe)
                w.textChanged.connect(self._plan_changed)
            w.setToolTip(hilfe)
            self.plan[key] = w
            form.addRow(label + ":", w)
        v.addLayout(form)
        self.b_plan = QtWidgets.QPushButton("📋 Plan an Tutor schicken")
        self.b_plan.setToolTip("Grundform und Schritte ausfüllen. Der Plan wird auch im Dokument gespeichert.")
        self.b_plan.clicked.connect(self.send_plan)
        v.addWidget(self.b_plan)
        return box

    def _check_box(self):
        box = _box("② Selbst prüfen")
        v = QtWidgets.QVBoxLayout(box)
        v.addWidget(_hint("Der Check prüft dein Modell nach den fünf Grundregeln – ohne KI. Klick auf eine "
                          "Meldung markiert das Element."))
        row = QtWidgets.QHBoxLayout()
        b_check = QtWidgets.QPushButton("🔍 Konstruktion prüfen")
        b_check.clicked.connect(self.run_check)
        self.b_model = QtWidgets.QPushButton("Modellstand an Tutor")
        self.b_model.setToolTip("Zeitleiste und Check-Ergebnis für den Chat kopieren: Der Tutor fragt nach, "
                                "repariert aber nichts.")
        self.b_model.clicked.connect(self.send_model)
        row.addWidget(b_check, 1)
        row.addWidget(self.b_model)
        v.addLayout(row)
        self.befunde = QtWidgets.QListWidget()
        self.befunde.setWordWrap(True)
        self.befunde.setMinimumHeight(60)
        self.befunde.setMaximumHeight(170)
        self.befunde.itemClicked.connect(self._select)
        v.addWidget(self.befunde)
        return box

    def _hint_box(self):
        box = _box("③ Ich komme nicht weiter")
        v = QtWidgets.QVBoxLayout(box)
        v.addWidget(_hint("Hinweise gibt es in drei Stufen. Beschreib zuerst, was du schon versucht hast."))
        self.schritt = QtWidgets.QLineEdit()
        self.schritt.setPlaceholderText("Woran arbeitest du gerade? (z. B. Nabe am Rad)")
        self.schritt.textChanged.connect(self._problem_changed)
        self.versucht = QtWidgets.QPlainTextEdit()
        self.versucht.setPlaceholderText("Was hast du schon versucht, und was ist passiert?")
        self.versucht.setFixedHeight(70)
        self.versucht.textChanged.connect(self._update)
        v.addWidget(self.schritt)
        v.addWidget(self.versucht)
        self.mit_modell = QtWidgets.QCheckBox("Modellstand mitschicken")
        self.mit_modell.setChecked(True)
        v.addWidget(self.mit_modell)
        row = QtWidgets.QHBoxLayout()
        self.b_hint = []
        for n, text in ((1, "1 · Denkanstoß"), (2, "2 · Werkzeug"), (3, "3 · nächster Schritt")):
            b = QtWidgets.QPushButton(text)
            b.clicked.connect(lambda _=False, n=n: self.send_hint(n))
            self.b_hint.append(b)
            row.addWidget(b)
        v.addLayout(row)
        return box

    def _end_box(self):
        box = _box("④ Abschluss")
        v = QtWidgets.QVBoxLayout(box)
        row = QtWidgets.QHBoxLayout()
        self.begriff = QtWidgets.QLineEdit()
        self.begriff.setPlaceholderText("Begriff, z. B. Bezugsebene")
        self.begriff.returnPressed.connect(self.send_term)
        b_term = QtWidgets.QPushButton("Erklären lassen")
        b_term.clicked.connect(self.send_term)
        row.addWidget(self.begriff, 1)
        row.addWidget(b_term)
        v.addLayout(row)
        b_done = QtWidgets.QPushButton("🏁 Fertig – Reflexionsfragen holen")
        b_done.clicked.connect(self.send_done)
        v.addWidget(b_done)
        self._update()
        return box

    # ---------- Zustand
    def _plan_values(self):
        out = {}
        for key, w in self.plan.items():
            if isinstance(w, QtWidgets.QComboBox):
                out[key] = w.currentText()
            elif isinstance(w, QtWidgets.QPlainTextEdit):
                out[key] = w.toPlainText()
            else:
                out[key] = w.text()
        return out

    def _plan_changed(self, *_):
        if not self._loading:
            self._update()

    def _problem_changed(self, *_):
        self._stufe = 1   # neues Problem: wieder mit dem Denkanstoß beginnen
        self._update()

    def _update(self):
        if not hasattr(self, "b_hint"):
            return
        p = self._plan_values() if hasattr(self, "plan") else {}
        self.b_plan.setEnabled(bool(p.get("grundform", "").strip() and p.get("schritte", "").strip()))
        genug = len(self.versucht.toPlainText().strip()) >= MIN_VERSUCH and bool(self.schritt.text().strip())
        for n, b in enumerate(self.b_hint, 1):
            b.setEnabled(genug and n <= self._stufe)
            if not genug:
                b.setToolTip("Erst beschreiben, woran du arbeitest und was du schon versucht hast.")
            elif n > self._stufe:
                b.setToolTip("Erst Stufe %d ausprobieren." % (n - 1))
            else:
                b.setToolTip("")

    # ---------- Plan im Dokument
    def sync(self, doc):
        """Dokument gewechselt: gespeicherten Plan laden."""
        if doc is None or doc.Name == self._doc_name:
            return
        self._doc_name = doc.Name
        obj = doc.getObject(PLAN_OBJ)
        felder = dict(getattr(obj, "Felder", {}) or {}) if obj is not None else {}
        self._loading = True
        try:
            for key, w in self.plan.items():
                val = felder.get(key, "")
                if isinstance(w, QtWidgets.QComboBox):
                    w.setCurrentText(val)
                elif isinstance(w, QtWidgets.QPlainTextEdit):
                    w.setPlainText(val)
                else:
                    w.setText(val)
        finally:
            self._loading = False
        self.befunde.clear()
        self._update()

    def _store_plan(self, plan):
        doc = FreeCAD.ActiveDocument
        if doc is None:
            return
        obj = doc.getObject(PLAN_OBJ)
        if obj is None:
            obj = doc.addObject("App::TextDocument", PLAN_OBJ)
            obj.Label = "Konstruktionsplan"
        if not hasattr(obj, "Felder"):
            obj.addProperty("App::PropertyMap", "Felder", "Plan", "Felder des Konstruktionsplans")
            obj.setEditorMode("Felder", 2)
        obj.Text = KP.plan_report(plan).split("\n", 1)[1]
        obj.Felder = {k: v for k, v in plan.items()}

    # ---------- Nachrichten
    def _modell(self):
        doc = FreeCAD.ActiveDocument
        return Pruefen.beschreiben(doc) if doc is not None else ""

    def send_plan(self):
        plan = self._plan_values()
        self._store_plan(plan)
        self.copy_fn(KP.plan_report(plan), "Plan")

    def run_check(self):
        doc = FreeCAD.ActiveDocument
        befunde = Pruefen.pruefen(doc)
        self.befunde.clear()
        for kind, text, name in befunde:
            it = QtWidgets.QListWidgetItem("%s %s" % (SYMBOLS.get(kind, "-"), text))
            if COLORS.get(kind):
                it.setForeground(QtGui.QColor(COLORS[kind]))
            it.setData(QtCore.Qt.ItemDataRole.UserRole, name)
            self.befunde.addItem(it)
        return befunde

    def send_model(self):
        doc = FreeCAD.ActiveDocument
        befunde = self.run_check()
        self.copy_fn(KP.model_report(Pruefen.beschreiben(doc), Pruefen.als_text(befunde)), "Modellstand")

    def send_hint(self, n):
        if n > self._stufe:
            return
        modell = self._modell() if self.mit_modell.isChecked() else ""
        self.copy_fn(KP.hint_request(n, self.schritt.text(), self.versucht.toPlainText(), modell),
                     "Bitte um Hinweis %d" % n)
        self._stufe = max(self._stufe, min(3, n + 1))
        self._update()

    def send_term(self):
        if self.begriff.text().strip():
            self.copy_fn(KP.term_request(self.begriff.text()), "Frage nach dem Begriff")

    def send_done(self):
        self.copy_fn(KP.finished_report(self._modell()), "Abschluss")

    def _select(self, item):
        name = item.data(QtCore.Qt.ItemDataRole.UserRole)
        doc = FreeCAD.ActiveDocument
        if not name or doc is None or doc.getObject(name) is None:
            return
        try:
            Gui.Selection.clearSelection()
            Gui.Selection.addSelection(doc.Name, name)
        except Exception:
            pass
