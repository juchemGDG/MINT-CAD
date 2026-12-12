# SPDX-License-Identifier: LGPL-2.1-or-later
"""MINT-CAD: KI-Assistent als Bereich am rechten Rand.

Arbeitsweise wie in der CAD-Werkbank, aber direkt in MINT-CAD:
  1. Chat → „Start-Anweisung kopieren“, im KI-Chat (Browser) einfügen und absenden.
  2. Bauteil im Chat beschreiben.
  3. Den Code im Chat kopieren. Mit „Auto-Übernahme“ erscheint er sofort hier und wird berechnet:
     Skizzen und Features landen im geöffneten Dokument und in der Zeitleiste.
  4. Maße mit den Reglern ändern; Fehler mit „Fehler kopieren“ zurück in den Chat geben.

Der Chat läuft im normalen Browser, weil MINT-CAD keinen eingebetteten Browser (QtWebEngine) enthält.
Die Ausführung steht in MintCADKIRunner.py, die Regler in MintCADKIParams.py, die Festigkeitsrechnung
(Reiter FEM) in MintCADKIFem.py, die Sicherheitsprüfung in MintCADKISicherheit.py.
"""

import keyword
import os
import sys

import FreeCAD
import FreeCADGui as Gui
from PySide6 import QtCore, QtGui, QtWidgets

import MintCADKIPrompts as KP
import MintCADKIRunner as Runner
import MintCADKISicherheit as Sicherheit
from MintCADKIFem import FemPanel
from MintCADKIParams import ParamPanel, parse_params

PREFS = "User parameter:BaseApp/Preferences/MintCAD/KI"
DEFAULT_CHAT_URL = "https://app.ais-chat.schule"
COLORS = {"error": "#dc2626", "warn": "#d97706", "ok": "#16a34a", "info": None}
SYMBOLS = {"error": "✖", "warn": "⚠", "ok": "✔", "info": "ℹ"}


def _prefs():
    return FreeCAD.ParamGet(PREFS)


# ------------------------------------------------------------------ Code-Editor

class _Highlighter(QtGui.QSyntaxHighlighter):
    def __init__(self, doc):
        super().__init__(doc)

        def fmt(color, bold=False, italic=False):
            f = QtGui.QTextCharFormat()
            f.setForeground(QtGui.QColor(color))
            if bold:
                f.setFontWeight(QtGui.QFont.Weight.Bold)
            f.setFontItalic(italic)
            return f
        kw = r"\b(" + "|".join(keyword.kwlist) + r")\b"
        self.rules = [
            (QtCore.QRegularExpression(kw), fmt("#7c3aed", bold=True)),
            (QtCore.QRegularExpression(r"\b(App|FreeCAD|Part|Sketcher|PartDesign|Vector)\b"), fmt("#0891b2")),
            (QtCore.QRegularExpression(r"\b\d+(\.\d+)?\b"), fmt("#ea580c")),
            (QtCore.QRegularExpression(r"\"[^\"\n]*\"|'[^'\n]*'"), fmt("#16a34a")),
            (QtCore.QRegularExpression(r"#[^\n]*"), fmt("#64748b", italic=True)),
        ]

    def highlightBlock(self, text):
        for rx, f in self.rules:
            it = rx.globalMatch(text)
            while it.hasNext():
                m = it.next()
                self.setFormat(m.capturedStart(), m.capturedLength(), f)


class CodeEditor(QtWidgets.QPlainTextEdit):
    run_requested = QtCore.Signal()
    # „Erklär mir das“: Zeilen, erste und letzte Zeilennummer (ab 1), markierter Teil einer Zeile
    explain = QtCore.Signal(str, int, int, str)

    def __init__(self, parent=None):
        super().__init__(parent)
        font = QtGui.QFontDatabase.systemFont(QtGui.QFontDatabase.SystemFont.FixedFont)
        font.setPointSize(max(11, font.pointSize()))
        self.setFont(font)
        self.setLineWrapMode(QtWidgets.QPlainTextEdit.LineWrapMode.NoWrap)
        self.setTabStopDistance(4 * self.fontMetrics().horizontalAdvance(" "))
        self.setPlaceholderText("Hier erscheint das Skript aus dem KI-Chat.")
        self._hl = _Highlighter(self.document())

    @staticmethod
    def _is_run_key(e):
        ctrl = e.modifiers() & QtCore.Qt.KeyboardModifier.ControlModifier
        return e.key() == QtCore.Qt.Key.Key_F5 or (ctrl and e.key() in (QtCore.Qt.Key.Key_Return, QtCore.Qt.Key.Key_Enter))

    def event(self, e):
        # F5 ist in FreeCAD „Neu berechnen“: im Editor gehört die Taste dem Assistenten
        if e.type() == QtCore.QEvent.Type.ShortcutOverride and self._is_run_key(e):
            e.accept()
            return True
        return super().event(e)

    def keyPressEvent(self, e):
        if self._is_run_key(e):
            self.run_requested.emit()
            return
        if e.key() == QtCore.Qt.Key.Key_Tab and not e.modifiers():
            self.insertPlainText("    ")
            return
        super().keyPressEvent(e)

    def contextMenuEvent(self, e):
        menu = self.createStandardContextMenu()
        menu.insertSeparator(menu.actions()[0] if menu.actions() else None)
        act = QtGui.QAction("💬 Erklär mir das (Frage für den Chat kopieren)", menu)
        act.triggered.connect(self.request_explain)
        menu.insertAction(menu.actions()[0], act)
        menu.exec(e.globalPos())

    def request_explain(self):
        """Markierte Zeilen (oder die Zeile am Cursor) als Frage für den Chat."""
        cur = self.textCursor()
        doc = self.document()
        a, b = sorted((cur.selectionStart(), cur.selectionEnd()))
        first = doc.findBlock(a).blockNumber()
        last = doc.findBlock(max(a, b - 1) if b > a else a).blockNumber()
        lines = [doc.findBlockByNumber(i).text() for i in range(first, last + 1)]
        focus = cur.selectedText().strip() if first == last and cur.hasSelection() else ""
        if focus == lines[0].strip():
            focus = ""
        if "".join(lines).strip():
            self.explain.emit("\n".join(lines), first + 1, last + 1, focus)

    def replace_all(self, text):
        """Text ersetzen, ohne den Rückgängig-Verlauf des Editors zu löschen."""
        cur = self.textCursor()
        cur.select(QtGui.QTextCursor.SelectionType.Document)
        cur.insertText(text)
        self.moveCursor(QtGui.QTextCursor.MoveOperation.Start)

    def mark_line(self, line):
        """Zeile (1-basiert) rot hinterlegen; 0 = Markierung entfernen."""
        if not line:
            self.setExtraSelections([])
            return
        block = self.document().findBlockByNumber(line - 1)
        if not block.isValid():
            return
        sel = QtWidgets.QTextEdit.ExtraSelection()
        sel.format.setBackground(QtGui.QColor(220, 38, 38, 60))
        sel.format.setProperty(QtGui.QTextFormat.Property.FullWidthSelection, True)
        sel.cursor = QtGui.QTextCursor(block)
        self.setExtraSelections([sel])
        self.setTextCursor(QtGui.QTextCursor(block))
        self.centerCursor()


# ------------------------------------------------------------------ Bereich

class KIPanel(QtWidgets.QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("MintKIPanel")
        self._result = None
        self._doc_name = None
        self._stored_seen = None
        self._last_clip = QtWidgets.QApplication.clipboard().text()  # alten Inhalt nicht übernehmen
        self._approved = set()   # auffällige Zeilen, denen zugestimmt wurde (MintCADKISicherheit)
        self._build()

        self._param_timer = QtCore.QTimer(self, singleShot=True, interval=200)
        self._param_timer.timeout.connect(lambda: self.run(source="Regler"))
        self._text_timer = QtCore.QTimer(self, singleShot=True, interval=400)
        self._text_timer.timeout.connect(lambda: self.params.update_from_code(self.editor.toPlainText()))
        self._poll = QtCore.QTimer(self, interval=800)
        self._poll.timeout.connect(self._tick)
        self._poll.start()

        self._log("info", "1. Chat → Start-Anweisung kopieren und im KI-Chat absenden.")
        self._log("info", "2. Bauteil im Chat beschreiben.")
        self._log("info", "3. Code im Chat kopieren – er erscheint hier und wird berechnet.")

    # ---------- Aufbau
    def _build(self):
        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(6, 6, 6, 6)
        lay.setSpacing(6)

        top = QtWidgets.QHBoxLayout()
        chat = QtWidgets.QToolButton()
        chat.setText("💬 Chat")
        chat.setPopupMode(QtWidgets.QToolButton.ToolButtonPopupMode.InstantPopup)
        chat.setToolButtonStyle(QtCore.Qt.ToolButtonStyle.ToolButtonTextOnly)
        m = QtWidgets.QMenu(chat)
        m.addAction("KI-Chat im Browser öffnen", self.open_chat)
        m.addSeparator()
        m.addAction("Start-Anweisung kopieren (Skizze + Part Design)",
                    lambda: self._copy(KP.START_PARTDESIGN, "Start-Anweisung"))
        m.addAction("Start-Anweisung kopieren (Grundkörper, Part)",
                    lambda: self._copy(KP.START_PART, "Start-Anweisung"))
        m.addSeparator()
        m.addAction("Aktuellen Stand kopieren", self.copy_state)
        self.act_error = m.addAction("Fehler kopieren", self.copy_error)
        m.addAction("Erklär mir das: markierte Zeilen erklären lassen", self.editor_explain)
        self.act_fem = m.addAction("FEM-Ergebnis kopieren", lambda: self.fem.copy_report())
        m.addSeparator()
        m.addAction("Für Lehrkräfte: Dialogpartner-Vorlage …", self.show_template)
        um = m.addMenu("KI-Chat-Adresse")
        for name, url, tip in KP.CHAT_PRESETS:
            a = um.addAction(name, lambda u=url: self.set_url(u))
            a.setToolTip(tip)
        um.addSeparator()
        um.addAction("Eigene Adresse …", self.change_url)
        um.setToolTipsVisible(True)
        m.aboutToShow.connect(self._update_buttons)
        chat.setMenu(m)
        top.addWidget(chat)

        files = QtWidgets.QToolButton()
        files.setText("Datei")
        files.setPopupMode(QtWidgets.QToolButton.ToolButtonPopupMode.InstantPopup)
        fm = QtWidgets.QMenu(files)
        fm.addAction("Code aus Zwischenablage einfügen", self.paste)
        fm.addAction("Skript öffnen …", self.open_file)
        fm.addAction("Skript speichern unter …", self.save_file)
        fm.addSeparator()
        fm.addAction("Editor leeren", lambda: self.editor.replace_all(""))
        files.setMenu(fm)
        top.addWidget(files)
        tasks = QtWidgets.QToolButton()
        tasks.setText("📚 Aufgaben")
        tasks.setToolTip("Aufgaben mit Kontrollmaßen, Hilfen und Musterlösung")
        tasks.setToolButtonStyle(QtCore.Qt.ToolButtonStyle.ToolButtonTextOnly)
        tasks.clicked.connect(self.show_tasks)
        top.addWidget(tasks)
        top.addStretch(1)

        self.auto = QtWidgets.QCheckBox("Auto-Übernahme")
        self.auto.setToolTip("Kopierten Code aus dem Chat sofort übernehmen und berechnen")
        self.auto.setChecked(_prefs().GetBool("AutoUebernahme", True))
        self.auto.toggled.connect(lambda v: _prefs().SetBool("AutoUebernahme", v))
        top.addWidget(self.auto)
        lay.addLayout(top)

        self.tabs = QtWidgets.QTabWidget()
        self.params = ParamPanel()
        self.params.changed.connect(self._on_param)
        self.editor = CodeEditor()
        self.editor.run_requested.connect(lambda: self.run(source="Editor"))
        self.editor.textChanged.connect(self._on_text)
        self.editor.explain.connect(self.explain)
        self.fem = FemPanel(self._copy)
        self.tabs.addTab(self.params, "Parameter")
        self.tabs.addTab(self.editor, "Code")
        self.tabs.addTab(self.fem, "FEM")
        self.tabs.setTabToolTip(2, "Festigkeit berechnen: Einspannung und Kraft wählen, Werkstoff, Ergebnis in Farbe")
        lay.addWidget(self.tabs, 1)

        row = QtWidgets.QHBoxLayout()
        self.btn_run = QtWidgets.QPushButton("▶ Berechnen")
        self.btn_run.setToolTip("Skript im geöffneten Dokument ausführen (F5 oder Strg+Enter im Code)")
        self.btn_run.setStyleSheet(
            "QPushButton { background:#2563eb; color:white; border-radius:5px; padding:5px 12px; font-weight:600; }"
            "QPushButton:hover { background:#1d4ed8; } QPushButton:disabled { background:#94a3b8; }")
        self.btn_run.clicked.connect(lambda: self.run(source="Editor"))
        self.btn_err = QtWidgets.QPushButton("Fehler kopieren")
        self.btn_err.setToolTip("Fehlermeldung für den KI-Chat in die Zwischenablage kopieren")
        self.btn_err.clicked.connect(self.copy_error)
        row.addWidget(self.btn_run, 1)
        row.addWidget(self.btn_err)
        lay.addLayout(row)

        self.log = QtWidgets.QListWidget()
        self.log.setWordWrap(True)
        self.log.setMaximumHeight(130)
        self.log.setToolTip("Klick auf eine Fehlermeldung zeigt die Zeile im Code")
        self.log.itemClicked.connect(self._goto)
        lay.addWidget(self.log)
        # Im Reiter FEM gelten eigene Knöpfe und Meldungen: KI-Knöpfe und Liste ausblenden
        self.tabs.currentChanged.connect(self._tab_changed)
        self._update_buttons()

    def _tab_changed(self, _i):
        ki = self.tabs.currentWidget() is not self.fem
        for w in (self.btn_run, self.btn_err, self.log):
            w.setVisible(ki)

    # ---------- Meldungen
    def _log(self, kind, text, line=0, clear=False):
        if clear:
            self.log.clear()
        prefix = SYMBOLS[kind] + " " + ("Zeile %d: " % line if line else "")
        it = QtWidgets.QListWidgetItem(prefix + text)
        if COLORS[kind]:
            it.setForeground(QtGui.QColor(COLORS[kind]))
        it.setData(QtCore.Qt.ItemDataRole.UserRole, line)
        self.log.addItem(it)
        self.log.scrollToBottom()

    def _status(self, text):
        Gui.getMainWindow().statusBar().showMessage("KI-Assistent: " + text, 6000)

    def _goto(self, item):
        line = item.data(QtCore.Qt.ItemDataRole.UserRole)
        if line:
            self.tabs.setCurrentWidget(self.editor)
            self.editor.mark_line(line)
            self.editor.setFocus()

    def _update_buttons(self):
        r = self._result
        has_problem = bool(r and (r.errors or r.warnings))
        self.btn_err.setEnabled(has_problem)
        self.act_error.setEnabled(has_problem)
        self.act_fem.setEnabled(bool(getattr(self, "fem", None) and self.fem.summary))

    # ---------- Code laden und ändern
    def load_code(self, code, source):
        self.editor.replace_all(code)
        self.params.update_from_code(code)
        self.editor.mark_line(0)
        self.tabs.setCurrentWidget(self.params if self.params.params else self.editor)
        self._log("info", "Code übernommen (%s)." % source, clear=True)

    def _on_text(self):
        self._text_timer.start()
        self.editor.setExtraSelections([])

    def _on_param(self, p, text):
        # Positionen frisch bestimmen: der Code kann sich seit dem Aufbau der Regler verschoben haben
        fresh = {q.name: q for q in parse_params(self.editor.toPlainText())}
        q = fresh.get(p.name)
        if q is None:
            return
        block = self.editor.document().findBlockByNumber(q.line)
        cur = QtGui.QTextCursor(block)
        cur.setPosition(block.position() + q.start)
        cur.setPosition(block.position() + q.end, QtGui.QTextCursor.MoveMode.KeepAnchor)
        cur.insertText(text)
        self._param_timer.start()

    # ---------- Ausführen
    def run(self, source="Editor"):
        self._param_timer.stop()
        code = self.editor.toPlainText()
        if not code.strip():
            self._log("warn", "Kein Code vorhanden. Code im Chat kopieren oder über Datei einfügen.", clear=True)
            return
        if not self._approve(code):
            return
        doc = FreeCAD.ActiveDocument
        if doc is None:
            doc = FreeCAD.newDocument("KI_Modell")
        # Die FEM-Analyse aus dem Reiter FEM wird mit entfernt und danach am neuen Körper neu angelegt
        fem_names = self.fem.fem_names(doc)
        foreign = [o for o in Runner.foreign_dependents(doc) if o.Name not in fem_names]
        if foreign:
            names = ", ".join(o.Label for o in foreign[:6])
            ans = QtWidgets.QMessageBox.question(
                Gui.getMainWindow(), "KI-Assistent",
                "Diese Objekte hast du selbst an das KI-Modell angefügt:\n\n%s\n\n"
                "Beim Neuberechnen verlieren sie ihre Grundlage und werden mit entfernt. Trotzdem berechnen?" % names)
            if ans != QtWidgets.QMessageBox.StandardButton.Yes:
                return
        gdoc = Gui.getDocument(doc.Name)
        if gdoc is not None and gdoc.getInEdit() is not None:
            gdoc.resetEdit()
        QtWidgets.QApplication.setOverrideCursor(QtCore.Qt.CursorShape.WaitCursor)
        try:
            res = Runner.run(code, doc, also_remove=[o.Name for o in foreign] + sorted(fem_names))
        finally:
            QtWidgets.QApplication.restoreOverrideCursor()
        self._result = res
        self._doc_name = doc.Name
        self._stored_seen = Runner.stored_code(doc)
        self._show_result(res, source)
        if res.ok:
            self._after_success(doc, res)
            self.fem.rebind(doc, res.body)
        self._update_buttons()

    def _approve(self, code):
        """Sicherheitsprüfung: Bei auffälligen Befehlen erst nach ausdrücklicher Zustimmung rechnen."""
        found = Sicherheit.scan_python(code)
        lines = Sicherheit.flagged_lines(code)
        if not found or lines <= self._approved:
            return True
        text = "\n".join("Zeile %d: %s" % (n, m) for n, m in found[:8])
        box = QtWidgets.QMessageBox(Gui.getMainWindow())
        box.setIcon(QtWidgets.QMessageBox.Icon.Warning)
        box.setWindowTitle("KI-Assistent – Sicherheitsprüfung")
        box.setText("Dieses Skript enthält Befehle, die für eine Konstruktion nicht nötig sind:")
        box.setInformativeText(text + "\n\nEin Skript läuft mit allen Rechten von MINT-CAD. Nur ausführen, wenn "
                               "du weißt, was diese Zeilen tun. Sonst im Chat um ein Skript ohne diese Befehle bitten.")
        run = box.addButton("Trotzdem ausführen", QtWidgets.QMessageBox.ButtonRole.DestructiveRole)
        box.addButton("Nicht ausführen", QtWidgets.QMessageBox.ButtonRole.RejectRole)
        box.exec()
        if box.clickedButton() is not run:
            self._log("warn", "Nicht ausgeführt (Sicherheitsprüfung).")
            return False
        self._approved |= lines
        return True

    def _warn_flagged(self, code):
        """Auffällige Zeilen rot melden; True, wenn es welche gibt (dann nicht automatisch rechnen)."""
        found = Sicherheit.scan_python(code)
        if not found or Sicherheit.flagged_lines(code) <= self._approved:
            return False
        self._log("error", "Sicherheitsprüfung: Das Skript enthält Befehle, die für eine Konstruktion nicht "
                           "nötig sind. Es wird nicht automatisch berechnet.")
        for n, m in found[:8]:
            self._log("warn", m, n)
        self._log("info", "Erst die markierten Zeilen ansehen, dann ▶ Berechnen – oder im Chat um ein Skript "
                          "ohne diese Befehle bitten.")
        self.tabs.setCurrentWidget(self.editor)
        self.editor.mark_line(found[0][0])
        return True

    def _show_result(self, res, source):
        self.log.clear()
        for line, msg in res.errors:
            self._log("error", msg, line)
        for line, msg in res.warnings:
            self._log("warn", msg, line)
        if res.ok:
            self._log("ok", res.info or "Berechnet.")
            self.editor.mark_line(0)
        else:
            self._log("info", "Das vorige Modell bleibt erhalten. „Fehler kopieren“ und im Chat einfügen.")
            line = next((ln for ln, _ in res.errors if ln), 0)
            if line and source != "Regler":
                self.tabs.setCurrentWidget(self.editor)
                self.editor.mark_line(line)

    def _after_success(self, doc, res):
        Gui.setActiveDocument(doc.Name)
        gdoc = Gui.getDocument(doc.Name)
        view = gdoc.activeView() if gdoc else None
        if res.body:
            if Gui.activeWorkbench().name() != "PartDesignWorkbench":
                Gui.activateWorkbench("PartDesignWorkbench")
            body = doc.getObject(res.body)
            if view is not None and body is not None and hasattr(view, "setActiveObject"):
                view.setActiveObject("pdbody", body)
        if res.first and view is not None:
            try:
                view.viewIsometric()
                view.fitAll()
            except Exception:
                pass

    # ---------- Zwischenablage und Dokumentwechsel (laufend abgefragt)
    def _tick(self):
        if not self.isVisible():
            return
        self._sync_document()
        if self.auto.isChecked():
            self._check_clipboard()

    def _check_clipboard(self):
        text = QtWidgets.QApplication.clipboard().text()
        if text == self._last_clip:
            return
        self._last_clip = text
        code = KP.extract_code(text)
        if code is None:
            if KP.looks_like_other_cad(text):
                self._log("warn", "Kopierter Code ist kein MINT-CAD-Skript (OpenSCAD oder Onshape?). "
                                  "Im Chat zuerst die Start-Anweisung für MINT-CAD verwenden.", clear=True)
            return
        if code.strip() == self.editor.toPlainText().strip():
            return
        self.load_code(code, "aus dem Chat")
        if not self._warn_flagged(code):
            self.run(source="Chat")

    def _sync_document(self):
        """Skript des aktiven Dokuments in den Editor holen (Dokument gewechselt, geöffnet oder Rückgängig)."""
        doc = FreeCAD.ActiveDocument
        if doc is None:
            return
        self.fem.sync(doc)
        stored = Runner.stored_code(doc)
        changed_doc = doc.Name != self._doc_name
        if changed_doc:
            self._doc_name = doc.Name
            self._result = None
            self._update_buttons()
        elif stored == self._stored_seen:
            return
        self._stored_seen = stored
        if stored and stored != self.editor.toPlainText():
            self.editor.replace_all(stored)
            self.params.update_from_code(stored)
            self._log("info", "Skript aus „%s“ geladen." % doc.Label, clear=True)

    # ---------- Chat
    def chat_url(self):
        return _prefs().GetString("ChatURL", DEFAULT_CHAT_URL) or DEFAULT_CHAT_URL

    def open_chat(self):
        QtGui.QDesktopServices.openUrl(QtCore.QUrl(self.chat_url()))

    def set_url(self, url):
        _prefs().SetString("ChatURL", url)
        self._log("info", "KI-Chat: " + url)

    def change_url(self):
        url, ok = QtWidgets.QInputDialog.getText(Gui.getMainWindow(), "KI-Chat", "Adresse des KI-Chats:",
                                                 text=self.chat_url())
        if ok and url.strip():
            self.set_url(url.strip())

    def show_template(self):
        dlg = getattr(self, "_template_dlg", None)
        if dlg is None:
            dlg = self._template_dlg = VorlageDialog(KP.VORLAGE_MINTCAD, self._copy_silent, Gui.getMainWindow())
        dlg.show()
        dlg.raise_()
        dlg.activateWindow()

    def show_tasks(self):
        dlg = getattr(self, "_tasks_dlg", None)
        if dlg is None:
            from MintCADKIAufgaben import AufgabenDialog
            dlg = self._tasks_dlg = AufgabenDialog(self, Gui.getMainWindow())
        dlg.show()
        dlg.raise_()
        dlg.activateWindow()

    def _copy_silent(self, text):
        self._last_clip = text  # Vorlagentext nicht als Code übernehmen
        QtWidgets.QApplication.clipboard().setText(text)

    def _copy(self, text, what):
        self._last_clip = text  # eigene Kopie nicht wieder übernehmen
        QtWidgets.QApplication.clipboard().setText(text)
        keys = "⌘V" if sys.platform == "darwin" else "Strg+V"
        self._log("info", "%s kopiert – im Chat mit %s einfügen und absenden." % (what, keys))

    def copy_error(self):
        r = self._result
        if r and (r.errors or r.warnings):
            self._copy(KP.error_report(r.errors, r.warnings), "Fehlermeldung")

    def editor_explain(self):
        self.editor.request_explain()

    def explain(self, snippet, first, last, focus):
        self._copy(KP.explain_report(snippet, first, last, focus), "Frage „Erklär mir das“")

    def copy_state(self):
        size = self._result.size if self._result and self._result.ok else None
        self._copy(KP.code_report(self.editor.toPlainText(), size), "Aktueller Stand")

    # ---------- Dateien
    def paste(self):
        text = QtWidgets.QApplication.clipboard().text()
        self._last_clip = text
        code = KP.extract_code(text) or text
        if code.strip():
            self.load_code(code, "Zwischenablage")
            if not self._warn_flagged(code):
                self.run(source="Chat")

    def open_file(self):
        path, _ = QtWidgets.QFileDialog.getOpenFileName(
            Gui.getMainWindow(), "Skript öffnen", "", "Python-Skript (*.py *.FCMacro);;Alle Dateien (*)")
        if path:
            with open(path, encoding="utf-8-sig") as fh:
                self.load_code(fh.read(), os.path.basename(path))

    def save_file(self):
        path, _ = QtWidgets.QFileDialog.getSaveFileName(
            Gui.getMainWindow(), "Skript speichern", "ki_modell.py", "Python-Skript (*.py)")
        if path:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(self.editor.toPlainText())
            self._status("gespeichert: " + path)


# ------------------------------------------------------------------ Vorlage für Lehrkräfte

class VorlageDialog(QtWidgets.QDialog):
    """Felder eines AIS.chat-Dialogpartners, jedes mit eigenem Kopieren-Knopf (aus der CAD-Werkbank)."""

    def __init__(self, vorlage, copy_fn, parent=None):
        super().__init__(parent)
        self.vorlage = vorlage
        self.copy_fn = copy_fn
        self.setWindowTitle("AIS.chat-Dialogpartner – " + vorlage["titel"])
        self.setWindowFlag(QtCore.Qt.WindowType.Tool, True)  # bleibt über dem Hauptfenster, nicht modal
        self.resize(760, 860)

        outer = QtWidgets.QVBoxLayout(self)
        title = QtWidgets.QLabel(vorlage["titel"])
        title.setStyleSheet("font-size:16px; font-weight:600;")
        outer.addWidget(title)
        info = QtWidgets.QLabel(KP.ANLEITUNG)
        info.setWordWrap(True)
        info.setStyleSheet("background:#eff6ff; border:1px solid #bfdbfe; border-radius:6px; "
                           "padding:8px; color:#1e3a8a;")
        outer.addWidget(info)

        host = QtWidgets.QWidget()
        lay = QtWidgets.QVBoxLayout(host)
        lay.setContentsMargins(0, 4, 8, 4)
        for label, text in vorlage["felder"]:
            lay.addWidget(self._field(label, text))
        lay.addStretch(1)
        scroll = QtWidgets.QScrollArea()
        scroll.setObjectName("MintKIVorlage")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QtWidgets.QScrollArea.Shape.NoFrame)
        scroll.setStyleSheet("#MintKIVorlage, #MintKIVorlage > QWidget, #MintKIVorlage > QWidget > QWidget "
                             "{ background: transparent; }")
        scroll.setWidget(host)
        outer.addWidget(scroll, 1)

        bottom = QtWidgets.QHBoxLayout()
        b_all = QtWidgets.QPushButton("Alles kopieren")
        b_all.setToolTip("Alle Felder mit Überschriften in die Zwischenablage (zum Ablegen/Weitergeben)")
        b_all.clicked.connect(lambda: self._copy(KP.as_text(vorlage), b_all))
        b_save = QtWidgets.QPushButton("Als Textdatei speichern …")
        b_save.clicked.connect(self._save)
        b_close = QtWidgets.QPushButton("Schließen")
        b_close.clicked.connect(self.close)
        bottom.addWidget(b_all)
        bottom.addWidget(b_save)
        bottom.addStretch(1)
        bottom.addWidget(b_close)
        outer.addLayout(bottom)

    def _field(self, label, text):
        w = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(w)
        v.setContentsMargins(0, 6, 0, 6)
        head = QtWidgets.QHBoxLayout()
        lab = QtWidgets.QLabel("<b>%s</b>" % label)
        lab.setWordWrap(True)
        limit = next((v for k, v in KP.GRENZEN.items() if label.startswith(k)), 0)
        count = QtWidgets.QLabel("%d / %d Zeichen" % (len(text), limit) if limit else "%d Zeichen" % len(text))
        count.setForegroundRole(QtGui.QPalette.ColorRole.PlaceholderText)
        count.setStyleSheet("font-size:11px;")
        btn = QtWidgets.QPushButton("Kopieren")
        btn.setFixedWidth(110)
        btn.clicked.connect(lambda: self._copy(text, btn))
        head.addWidget(lab, 1)
        head.addWidget(count)
        head.addWidget(btn)
        v.addLayout(head)
        box = QtWidgets.QPlainTextEdit(text)
        box.setReadOnly(True)
        box.setLineWrapMode(QtWidgets.QPlainTextEdit.LineWrapMode.WidgetWidth)
        box.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        lines =sum(max(1, -(-len(line) // 105)) for line in text.split("\n"))  # umbrochene Zeilen
        box.setFixedHeight(min(340, 16 + 19 * lines))
        v.addWidget(box)
        return w

    def _copy(self, text, btn):
        self.copy_fn(text)
        old = btn.text()
        btn.setText("✓ kopiert")
        btn.setEnabled(False)
        QtCore.QTimer.singleShot(1200, lambda: (btn.setText(old), btn.setEnabled(True)))

    def _save(self):
        start = os.path.join(os.path.expanduser("~"), "Documents", "AIS-Dialogpartner_MINT-CAD.txt")
        path, _ = QtWidgets.QFileDialog.getSaveFileName(self, "Vorlage speichern", start, "Textdatei (*.txt)")
        if path:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(KP.as_text(self.vorlage))


# ------------------------------------------------------------------ Einbinden

_dock = None


def _ensure_dock():
    global _dock
    mw = Gui.getMainWindow()
    if mw is None:
        return None
    if _dock is None:
        _dock = QtWidgets.QDockWidget("KI-Assistent", mw)
        _dock.setObjectName("MintKIDock")
        _dock.setWidget(KIPanel(_dock))
        _dock.setFeatures(QtWidgets.QDockWidget.DockWidgetFeature.DockWidgetClosable
                          | QtWidgets.QDockWidget.DockWidgetFeature.DockWidgetMovable
                          | QtWidgets.QDockWidget.DockWidgetFeature.DockWidgetFloatable)
        mw.addDockWidget(QtCore.Qt.RightDockWidgetArea, _dock)
        mw.resizeDocks([_dock], [380], QtCore.Qt.Horizontal)
        # Sichtbarkeit merken (Schließen-Knopf am Bereich oder Befehl)
        _dock.visibilityChanged.connect(
            lambda v: mw.isVisible() and not mw.isMinimized() and _prefs().SetBool("Sichtbar", _dock.isVisible()))
    return _dock


def install():
    """Legt den Bereich am rechten Rand an; sichtbar, wenn er beim letzten Mal offen war."""
    dock = _ensure_dock()
    if dock is not None:
        dock.setVisible(_prefs().GetBool("Sichtbar", True))


class _ToggleCommand:
    def GetResources(self):
        return {"MenuText": "KI-Assistent",
                "ToolTip": "Bereich für KI-Skripte ein-/ausblenden: Code aus dem KI-Chat übernehmen, "
                           "berechnen und mit Reglern anpassen",
                "Pixmap": "applications-python"}

    def IsActive(self):
        return True

    def Activated(self):
        dock = _ensure_dock()
        if dock is None:
            return
        dock.setVisible(not dock.isVisible())
        _prefs().SetBool("Sichtbar", dock.isVisible())
        if dock.isVisible():
            dock.raise_()


def register():
    Gui.addCommand("MintCAD_KI", _ToggleCommand())
