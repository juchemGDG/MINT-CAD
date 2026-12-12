# SPDX-License-Identifier: LGPL-2.1-or-later
"""MINT-CAD KI-Assistent, Reiter „FEM“: Festigkeit eines Bauteils berechnen.

1. Flächen im 3D-Fenster anklicken → „Einspannung“ bzw. „Kraftfläche“.
2. Kraft, Richtung, Werkstoff und Netz wählen → die Analyse entsteht im Dokument (mit Symbolen im 3D-Fenster).
3. „▶ FEM berechnen“: Gmsh und CalculiX laufen als eigene Prozesse, MINT-CAD bleibt bedienbar.
4. Ergebnis: Vergleichsspannung, Verschiebung, Sicherheit; Farben im 3D-Fenster (rot = Festigkeit erreicht).
   „Ergebnis kopieren“ gibt die Werte mit einer Bitte um Verbesserungsvorschläge an den KI-Chat.

Wird das KI-Skript neu berechnet, sucht der Reiter die gewählten Flächen am neuen Körper wieder (rebind).
Rechenteil: MintCADFem.py. Idee und Bewertung aus NIT-CAD (Volker Rust, MIT-Lizenz).
"""

import json
import time

import FreeCAD
import FreeCADGui as Gui
from PySide6 import QtCore, QtWidgets

import MintCADFem as F

SETUP_PROP = "MintFEMSetup"      # Einstellungen der Lernenden an der Analyse (JSON), für Speichern/Öffnen
TIMEOUT_S = 600


def _owner(obj):
    """Bauteil zu einem angeklickten Objekt: bei Part Design der Körper, sonst das Objekt selbst."""
    try:
        body = obj.getParentGeoFeatureGroup()
    except Exception:
        body = None
    if body is not None and body.TypeId == "PartDesign::Body":
        return body
    return obj


class FemPanel(QtWidgets.QScrollArea):
    def __init__(self, copy_fn, parent=None):
        super().__init__(parent)
        self.copy_fn = copy_fn
        self.target = None        # Objektname des Bauteils
        self.doc_name = None
        self.fixed = []           # Flächenmerkmale (face_signature)
        self.load = []
        self.summary = None
        self._proc = None
        self._stage = ""
        self._t0 = 0.0
        self._job = None
        self._loading = False
        self._build_timer = QtCore.QTimer(self, singleShot=True, interval=300)
        self._build_timer.timeout.connect(self.apply_setup)
        self._clock = QtCore.QTimer(self, interval=500)
        self._clock.timeout.connect(self._tick_clock)
        self._timeout = QtCore.QTimer(self, singleShot=True)
        self._timeout.timeout.connect(lambda: self.cancel("Abgebrochen nach %d s." % TIMEOUT_S))
        self._build_ui()

    # ------------------------------------------------------------------ Aufbau
    def _build_ui(self):
        self.setObjectName("MintKIFem")
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
        self.setStyleSheet("#MintKIFem, #MintKIFem > QWidget, #MintKIFem > QWidget > QWidget "
                           "{ background: transparent; }")
        host = QtWidgets.QWidget()
        lay = QtWidgets.QVBoxLayout(host)
        lay.setContentsMargins(2, 4, 6, 4)

        intro = QtWidgets.QLabel("Wie stark wird dein Bauteil belastet? Flächen im 3D-Fenster anklicken "
                                 "(mehrere mit Strg bzw. ⌘), dann hier zuordnen.")
        intro.setWordWrap(True)
        lay.addWidget(intro)
        self.lbl_target = QtWidgets.QLabel()
        self.lbl_target.setWordWrap(True)
        lay.addWidget(self.lbl_target)

        g1 = QtWidgets.QGroupBox("1. Flächen")
        f1 = QtWidgets.QGridLayout(g1)
        self.btn_fix = QtWidgets.QPushButton("📌 Einspannung")
        self.btn_fix.setToolTip("Angeklickte Flächen werden festgehalten (z. B. angeschraubt oder angeklebt)")
        self.btn_fix.clicked.connect(lambda: self.take_selection("fixed"))
        self.btn_load = QtWidgets.QPushButton("➜ Kraftfläche")
        self.btn_load.setToolTip("Auf die angeklickten Flächen wirkt die Kraft")
        self.btn_load.clicked.connect(lambda: self.take_selection("load"))
        self.lbl_fix = QtWidgets.QLabel()
        self.lbl_load = QtWidgets.QLabel()
        clr = QtWidgets.QToolButton()
        clr.setText("✖")
        clr.setToolTip("Gewählte Flächen zurücksetzen")
        clr.clicked.connect(self.clear_faces)
        f1.addWidget(self.btn_fix, 0, 0)
        f1.addWidget(self.lbl_fix, 0, 1)
        f1.addWidget(self.btn_load, 1, 0)
        f1.addWidget(self.lbl_load, 1, 1)
        f1.addWidget(clr, 0, 2, 2, 1)
        f1.setColumnStretch(1, 1)
        lay.addWidget(g1)

        g2 = QtWidgets.QGroupBox("2. Kraft")
        f2 = QtWidgets.QFormLayout(g2)
        self.force = QtWidgets.QDoubleSpinBox()
        self.force.setRange(0.1, 1000000)
        self.force.setDecimals(1)
        self.force.setValue(50)
        self.force.setSuffix(" N")
        self.force.setToolTip("10 N entsprechen etwa der Gewichtskraft von 1 kg")
        self.dir = QtWidgets.QComboBox()
        for text, _v in F.RICHTUNGEN:
            self.dir.addItem(text)
        f2.addRow("Kraft:", self.force)
        f2.addRow("Richtung:", self.dir)
        hint = QtWidgets.QLabel("10 N ≈ Gewichtskraft von 1 kg")
        hint.setStyleSheet("font-size:11px;")
        hint.setForegroundRole(self.foregroundRole())
        f2.addRow("", hint)
        lay.addWidget(g2)

        g3 = QtWidgets.QGroupBox("3. Werkstoff und Netz")
        f3 = QtWidgets.QFormLayout(g3)
        self.mat = QtWidgets.QComboBox()
        for w in F.WERKSTOFFE:
            self.mat.addItem(w.name)
        self.lbl_mat = QtWidgets.QLabel()
        self.lbl_mat.setWordWrap(True)
        self.lbl_mat.setStyleSheet("font-size:11px;")
        self.net = QtWidgets.QComboBox()
        for text, _k in F.NETZE:
            self.net.addItem(text)
        self.net.setCurrentIndex(1)
        f3.addRow("Werkstoff:", self.mat)
        f3.addRow("", self.lbl_mat)
        f3.addRow("Netz:", self.net)
        lay.addWidget(g3)

        row = QtWidgets.QHBoxLayout()
        self.btn_run = QtWidgets.QPushButton("▶ FEM berechnen")
        self.btn_run.setStyleSheet(
            "QPushButton { background:#2563eb; color:white; border-radius:5px; padding:5px 12px; font-weight:600; }"
            "QPushButton:hover { background:#1d4ed8; } QPushButton:disabled { background:#94a3b8; }")
        self.btn_run.clicked.connect(self.start)
        self.btn_cancel = QtWidgets.QPushButton("Abbrechen")
        self.btn_cancel.clicked.connect(lambda: self.cancel("Abgebrochen."))
        self.btn_cancel.hide()
        row.addWidget(self.btn_run, 1)
        row.addWidget(self.btn_cancel)
        lay.addLayout(row)
        self.lbl_status = QtWidgets.QLabel()
        self.lbl_status.setWordWrap(True)
        lay.addWidget(self.lbl_status)

        self.res_box = QtWidgets.QGroupBox("Ergebnis")
        f4 = QtWidgets.QVBoxLayout(self.res_box)
        self.lbl_res = QtWidgets.QLabel()
        self.lbl_res.setWordWrap(True)
        self.lbl_res.setTextFormat(QtCore.Qt.TextFormat.RichText)
        f4.addWidget(self.lbl_res)
        show = QtWidgets.QHBoxLayout()
        show.addWidget(QtWidgets.QLabel("Anzeige:"))
        self.view_mode = QtWidgets.QComboBox()
        self.view_mode.addItems(["Spannung (von Mises)", "Verschiebung", "Bauteil ohne Ergebnis"])
        self.view_mode.currentIndexChanged.connect(lambda _i: self.show_result())
        show.addWidget(self.view_mode, 1)
        f4.addLayout(show)
        self.legend = QtWidgets.QLabel()
        self.legend.setFixedHeight(14)
        self.legend.setStyleSheet("border-radius:3px; background: qlineargradient(x1:0, y1:0, x2:1, y2:0, "
                                  "stop:0 #0000ff, stop:0.25 #00ffff, stop:0.5 #00ff00, stop:0.75 #ffff00, "
                                  "stop:1 #ff0000);")
        f4.addWidget(self.legend)
        leg = QtWidgets.QHBoxLayout()
        self.leg_lo = QtWidgets.QLabel("0")
        self.leg_hi = QtWidgets.QLabel()
        self.leg_hi.setAlignment(QtCore.Qt.AlignmentFlag.AlignRight)
        leg.addWidget(self.leg_lo)
        leg.addWidget(self.leg_hi, 1)
        f4.addLayout(leg)
        defo = QtWidgets.QHBoxLayout()
        defo.addWidget(QtWidgets.QLabel("Verformung übertrieben:"))
        self.exag = QtWidgets.QSlider(QtCore.Qt.Orientation.Horizontal)
        self.exag.setRange(0, 100)
        self.exag.setValue(50)
        self.exag.setToolTip("0 = unverformt. Die echte Verformung ist meist viel kleiner.")
        self.exag.valueChanged.connect(lambda _v: self.show_result())
        defo.addWidget(self.exag, 1)
        f4.addLayout(defo)
        btns = QtWidgets.QHBoxLayout()
        b_chat = QtWidgets.QPushButton("💬 Ergebnis kopieren")
        b_chat.setToolTip("Ergebnis mit der Bitte um Verbesserungsvorschläge für den KI-Chat kopieren")
        b_chat.clicked.connect(self.copy_report)
        b_wb = QtWidgets.QPushButton("Arbeitsbereich FEM")
        b_wb.setToolTip("Analyse im Arbeitsbereich FEM von MINT-CAD genauer untersuchen")
        b_wb.clicked.connect(self.open_workbench)
        btns.addWidget(b_chat)
        btns.addWidget(b_wb)
        f4.addLayout(btns)
        lay.addWidget(self.res_box)
        self.res_box.hide()
        lay.addStretch(1)
        self.setWidget(host)

        self.force.valueChanged.connect(self._changed)
        self.dir.currentIndexChanged.connect(self._changed)
        self.mat.currentIndexChanged.connect(self._changed)
        self.net.currentIndexChanged.connect(self._changed)
        self._update_labels()

    # ------------------------------------------------------------------ Hilfen
    def _doc(self):
        return FreeCAD.getDocument(self.doc_name) if self.doc_name in FreeCAD.listDocuments() else None

    def _target(self):
        doc = self._doc()
        return doc.getObject(self.target) if doc is not None and self.target else None

    def _analysis(self):
        return F.find_analysis(self._doc())

    def werkstoff(self):
        return F.WERKSTOFFE[self.mat.currentIndex()]

    def _indices(self, sigs, shape):
        out = []
        for s in sigs:
            i = F.match_face(shape, s)
            if i is not None and i not in out:
                out.append(i)
        return out

    def _update_labels(self):
        t = self._target()
        if t is None:
            self.lbl_target.setText("<i>Bauteil: noch keine Fläche gewählt</i>")
        else:
            self.lbl_target.setText("Bauteil: <b>%s</b>" % t.Label)
        self.lbl_fix.setText("%d Fläche(n)" % len(self.fixed) if self.fixed else "–")
        self.lbl_load.setText("%d Fläche(n)" % len(self.load) if self.load else "–")
        w = self.werkstoff()
        txt = "E = %g N/mm², %s ≈ %g N/mm²" % (w.E, w.R_name, w.R)
        self.lbl_mat.setText(txt + ("<br><i>%s</i>" % w.hinweis if w.hinweis else ""))
        busy = self._proc is not None
        ready = bool(t is not None and self.fixed and self.load)
        self.btn_run.setEnabled(ready and not busy)
        self.btn_run.setVisible(not busy)
        self.btn_cancel.setVisible(busy)
        for wdg in (self.btn_fix, self.btn_load, self.force, self.dir, self.mat, self.net):
            wdg.setEnabled(not busy)

    def _status(self, text, kind="info"):
        color = {"error": "#dc2626", "warn": "#d97706", "ok": "#16a34a"}.get(kind)
        self.lbl_status.setText("<span style='color:%s'>%s</span>" % (color, text) if color else text)

    # ------------------------------------------------------------------ Flächen wählen
    def take_selection(self, which):
        picks = []
        for sel in Gui.Selection.getSelectionEx():
            for sub, shp in zip(sel.SubElementNames, sel.SubObjects):
                if sub.split(".")[-1].startswith("Face"):
                    picks.append((_owner(sel.Object), shp))
        if not picks:
            self._status("Erst im 3D-Fenster eine oder mehrere Flächen anklicken.", "warn")
            return
        owners = {o.Name for o, _s in picks}
        if len(owners) > 1:
            self._status("Die Flächen gehören zu verschiedenen Bauteilen. Bitte nur ein Bauteil verwenden.", "warn")
            return
        obj = picks[0][0]
        try:
            shape = F.single_solid(obj)
        except F.FemError as exc:
            self._status(str(exc), "warn")
            return
        if obj.Name != self.target or obj.Document.Name != self.doc_name:
            self.target, self.doc_name = obj.Name, obj.Document.Name
            self.fixed, self.load = [], []
        sigs = []
        for _o, f in picks:
            i = F.match_face(shape, F.face_signature(f))
            if i is not None:
                sigs.append(F.face_signature(shape.Faces[i], shape))
        if which == "fixed":
            self.fixed = sigs
            self.load = [s for s in self.load if s not in sigs]
        else:
            self.load = sigs
            self.fixed = [s for s in self.fixed if s not in sigs]
        Gui.Selection.clearSelection()
        self._status("")
        self._changed()

    def clear_faces(self):
        self.fixed, self.load = [], []
        doc = self._doc()
        if doc is not None and self._analysis() is not None:
            doc.openTransaction("FEM entfernen")
            F.remove(doc)
            doc.commitTransaction()
            doc.recompute()
            self._show_target()
        self.summary = None
        self.res_box.hide()
        self._status("")
        self._update_labels()

    # ------------------------------------------------------------------ Analyse anlegen
    def _changed(self, *_a):
        if self._loading:
            return
        self._update_labels()
        if self._target() is not None and (self.fixed or self.load):
            self._build_timer.start()

    def apply_setup(self):
        """Analyse im Dokument nach den aktuellen Einstellungen (neu) anlegen."""
        doc, t = self._doc(), self._target()
        if doc is None or t is None or self._proc is not None:
            return None
        try:
            shape = F.single_solid(t)
        except F.FemError as exc:
            self._status(str(exc), "warn")
            return None
        gdoc = Gui.getDocument(doc.Name)
        if gdoc is not None and gdoc.getInEdit() is not None:
            gdoc.resetEdit()
        fixed, load = self._indices(self.fixed, shape), self._indices(self.load, shape)
        doc.openTransaction("FEM einrichten")
        try:
            an = F.build(doc, t, fixed, load, self.force.value(), F.RICHTUNGEN[self.dir.currentIndex()][1],
                         self.werkstoff(), F.NETZE[self.net.currentIndex()][1])
            an.addProperty("App::PropertyString", SETUP_PROP, "MINT-CAD", "Einstellungen im KI-Assistenten")
            an.setEditorMode(SETUP_PROP, 2)
            setattr(an, SETUP_PROP, self._setup_json())
            doc.commitTransaction()
        except Exception as exc:
            doc.abortTransaction()
            self._status("FEM konnte nicht eingerichtet werden: %s" % exc, "error")
            return None
        self._hide_mesh(an)
        if self.summary is not None:
            self.summary = None
            self.res_box.hide()
            self._show_target()
            self._status("Einstellungen geändert – bitte neu berechnen.")
        return an

    def _hide_mesh(self, an):
        m = F.mesh_of(an)
        if m is not None and m.ViewObject is not None:
            m.ViewObject.Visibility = False

    # ------------------------------------------------------------------ Dokument wechseln, KI-Neulauf
    def sync(self, doc):
        """Beim Wechsel des Dokuments: Einstellungen aus einer gespeicherten Analyse übernehmen."""
        if doc is None or doc.Name == self.doc_name:
            return
        if self._proc is not None:
            self.cancel("Abgebrochen (anderes Dokument).")
        self.doc_name, self.target = doc.Name, None
        self.fixed, self.load, self.summary = [], [], None
        self.res_box.hide()
        self._status("")
        an = F.find_analysis(doc)
        raw = getattr(an, SETUP_PROP, "") if an is not None else ""
        if raw:
            try:
                st = json.loads(raw)
                self._loading = True
                self.target = st["target"]
                self.fixed = [tuple(tuple(x) if isinstance(x, list) else x for x in s) for s in st["fixed"]]
                self.load = [tuple(tuple(x) if isinstance(x, list) else x for x in s) for s in st["load"]]
                self.force.setValue(st.get("force", 50))
                self.dir.setCurrentIndex(st.get("dir", 0))
                names = [w.name for w in F.WERKSTOFFE]
                if st.get("mat") in names:
                    self.mat.setCurrentIndex(names.index(st["mat"]))
                self.net.setCurrentIndex(st.get("net", 1))
            except Exception:
                self.target, self.fixed, self.load = None, [], []
            finally:
                self._loading = False
            res = F.result_of(an)
            if res is not None and self._target() is not None and res.vonMises:
                try:
                    self.summary = F.summarize(res, self._target(), self.werkstoff())
                    self._show_summary()
                except Exception:
                    self.summary = None
        self._update_labels()

    def fem_names(self, doc):
        return F.member_names(doc)

    def rebind(self, doc, main_obj):
        """Nach einem KI-Neulauf: gewählte Flächen am neuen Körper wiederfinden und die Analyse neu anlegen."""
        if doc is None or doc.Name != self.doc_name or not (self.fixed or self.load):
            return
        t = doc.getObject(self.target) if self.target else None
        if t is None and main_obj:
            t = doc.getObject(main_obj)
        if t is None:
            self._status("Das Bauteil für FEM gibt es nicht mehr – bitte Flächen neu wählen.", "warn")
            self.target, self.fixed, self.load = None, [], []
            self._update_labels()
            return
        self.target = t.Name
        try:
            shape = F.single_solid(t)
        except F.FemError as exc:
            self._status(str(exc), "warn")
            return
        lost = 0
        for name in ("fixed", "load"):
            sigs = getattr(self, name)
            idx = self._indices(sigs, shape)
            lost += len(sigs) - len(idx)
            setattr(self, name, [F.face_signature(shape.Faces[i], shape) for i in idx])
        self.summary = None
        self.res_box.hide()
        self.apply_setup()
        self._update_labels()
        if lost:
            self._status("Das Bauteil hat sich verändert: %d Fläche(n) für FEM nicht wiedergefunden – bitte "
                         "prüfen und neu wählen." % lost, "warn")
        else:
            self._status("Bauteil neu berechnet – FEM-Flächen übernommen. Für ein neues Ergebnis "
                         "„▶ FEM berechnen“.")

    # ------------------------------------------------------------------ Rechnen
    def _setup_json(self):
        return json.dumps({
            "target": self.target, "fixed": self.fixed, "load": self.load, "force": self.force.value(),
            "dir": self.dir.currentIndex(), "mat": self.werkstoff().name, "net": self.net.currentIndex()})

    def start(self):
        an = self._analysis()
        if an is None or getattr(an, SETUP_PROP, "") != self._setup_json():
            an = self.apply_setup()
        if an is None:
            return
        miss = F.missing(an)
        if miss:
            self._status(miss, "warn")
            return
        doc = self._doc()
        self.summary = None
        self.res_box.hide()
        try:
            tool, cmd = F.mesh_command(an)
        except F.FemError as exc:
            self._status(str(exc), "error")
            return
        self._job = {"an": an.Name, "tool": tool}
        self._t0 = time.time()
        self._launch("Netz wird erzeugt (Gmsh)", cmd, None, None)

    def _launch(self, stage, cmd, cwd, env):
        self._stage = stage
        proc = QtCore.QProcess(self)
        proc.setProcessChannelMode(QtCore.QProcess.ProcessChannelMode.MergedChannels)
        if cwd:
            proc.setWorkingDirectory(cwd)
        if env:
            penv = QtCore.QProcessEnvironment()
            for k, v in env.items():
                penv.insert(k, v)
            proc.setProcessEnvironment(penv)
        proc.finished.connect(self._finished)
        proc.errorOccurred.connect(self._error)
        self._proc = proc
        self._out = []
        proc.readyRead.connect(lambda: self._out.append(bytes(proc.readAll().data()).decode("utf-8", "replace")))
        proc.start(cmd[0], cmd[1:])
        self._clock.start()
        self._timeout.start(TIMEOUT_S * 1000)
        self._tick_clock()
        self._update_labels()

    def _tick_clock(self):
        if self._proc is not None:
            self._status("%s … %d s" % (self._stage, time.time() - self._t0))

    def _stop_proc(self):
        proc, self._proc = self._proc, None
        self._clock.stop()
        self._timeout.stop()
        if proc is not None:
            try:
                proc.finished.disconnect()
                proc.errorOccurred.disconnect()
            except (RuntimeError, TypeError):
                pass
            if proc.state() != QtCore.QProcess.ProcessState.NotRunning:
                proc.kill()
                proc.waitForFinished(2000)
            proc.deleteLater()
        return proc

    def _fail(self, text):
        self._job = None
        self._status(text, "error")
        self._update_labels()

    def cancel(self, text):
        if self._proc is None:
            return
        self._stop_proc()
        self._fail(text)

    def _error(self, err):
        if err == QtCore.QProcess.ProcessError.FailedToStart and self._proc is not None:
            self._stop_proc()
            self._fail("Gmsh bzw. CalculiX konnte nicht gestartet werden.")

    def _finished(self, code, _status=None):
        proc = self._proc
        if proc is not None:
            self._out.append(bytes(proc.readAll().data()).decode("utf-8", "replace"))
        self._stop_proc()
        output = "".join(self._out)
        doc, t = self._doc(), self._target()
        an = doc.getObject(self._job["an"]) if doc is not None and self._job else None
        if an is None or t is None:
            self._fail("Die Analyse wurde inzwischen verändert – bitte neu berechnen.")
            return
        # jeder Schritt ist ein eigener, kurzer Rückgängig-Schritt (während der Prozesse bleibt nichts offen)
        doc.openTransaction("FEM-Rechnung")
        try:
            if "fea" not in self._job:
                nodes, elems = F.mesh_finish(self._job["tool"], an, code, output)
                self._hide_mesh(an)
                fea, cmd, cwd = F.solve_command(an)
                self._job["fea"] = fea
                self._launch("CalculiX rechnet (%s Knoten)" % "{:,}".format(nodes).replace(",", "."),
                             cmd, cwd, F.ccx_env())
                return
            self.summary = F.solve_finish(self._job["fea"], an, t, self.werkstoff(), code, output)
        except F.FemError as exc:
            self._fail(str(exc))
            return
        except Exception as exc:
            self._fail("Fehler bei der FEM-Rechnung: %s" % exc)
            return
        finally:
            doc.commitTransaction()
        self.summary["seconds"] = time.time() - self._t0
        self._job = None
        self._show_summary()
        self._update_labels()

    # ------------------------------------------------------------------ Ergebnis
    def _show_summary(self):
        s, w = self.summary, self.werkstoff()
        S, need, lvl = F.safety(w, s["vm_max"])
        col = {"ok": "#16a34a", "knapp": "#d97706", "versagt": "#dc2626"}[lvl]
        verdict = {"ok": "✔ ausreichend (empfohlen S ≥ %s)" % F.de(need, 1),
                   "knapp": "⚠ knapp – empfohlen S ≥ %s" % F.de(need, 1),
                   "versagt": "✖ das Teil versagt (bleibende Verformung oder Bruch)"}[lvl]
        x, y, z = s["vm_max_at"]
        peak = ""
        if s["vm_p99"] > 0 and s["vm_max"] > 1.6 * s["vm_p99"]:
            peak = ("<br><i>Die Spitze ist viel höher als im Rest des Teils (99 %% der Knoten liegen unter %s N/mm²) – "
                    "an scharfen Innenecken und direkt an der Einspannung überschätzt FEM die Spannung "
                    "(Singularität). Eine Rundung an der Ecke hilft auch dem echten Teil.</i>" % F.de(s["vm_p99"]))
        self.lbl_res.setText(
            "Größte Vergleichsspannung σ<sub>v,max</sub> = <b>%s N/mm²</b><br>"
            "<span style='font-size:11px'>(bei x = %s, y = %s, z = %s mm, im 3D-Fenster markiert)</span><br>"
            "Größte Verschiebung u<sub>max</sub> = <b>%s mm</b><br>"
            "Sicherheit S = %s / σ<sub>v,max</sub> = %s / %s = <b style='color:%s'>%s</b><br>"
            "<span style='color:%s'>%s</span><br>"
            "<span style='font-size:11px'>%s · %s N · Masse %s g · Netz %s Knoten · %s s</span>%s"
            % (F.de(s["vm_max"]), F.de(x, 1), F.de(y, 1), F.de(z, 1), F.de(s["u_max"], 3),
               w.R_name, F.de(w.R, 0), F.de(s["vm_max"]), col, F.de(S, 1) if S < 1000 else "> 1000",
               col, verdict, w.name, F.de(self.force.value(), 1), F.de(s["mass_g"], 1),
               "{:,}".format(s["nodes"]).replace(",", "."), F.de(s.get("seconds", 0), 1), peak))
        self.res_box.show()
        self._status("Fertig.", "ok")
        self.show_result()

    def _show_target(self):
        t = self._target()
        if t is not None and t.ViewObject is not None:
            t.ViewObject.Visibility = True
        an = self._analysis()
        res = F.result_of(an) if an is not None else None
        if res is not None and res.Mesh is not None and res.Mesh.ViewObject is not None:
            res.Mesh.ViewObject.Visibility = False

    def show_result(self):
        an = self._analysis()
        res = F.result_of(an) if an is not None else None
        t = self._target()
        if res is None or res.Mesh is None or res.Mesh.ViewObject is None or self.summary is None:
            return
        mode = self.view_mode.currentIndex()
        for o in an.Group:   # Ergebnis-Pipeline von FreeCAD ausblenden (eigene Farben, feste Skala)
            if o.isDerivedFrom("Fem::FemPostObject") and o.ViewObject is not None:
                o.ViewObject.Visibility = False
        if mode == 2:
            self._show_target()
            self.leg_hi.setText("")
            return
        if t is not None and t.ViewObject is not None:
            t.ViewObject.Visibility = False
        vo = res.Mesh.ViewObject
        vo.Visibility = True
        ids = list(res.NodeNumbers)
        if mode == 0:
            w = self.werkstoff()
            vals, top = list(res.vonMises), w.R
            self.leg_hi.setText("%s N/mm² = %s" % (F.de(w.R, 0), w.R_name))
        else:
            vals = list(res.DisplacementLengths)
            top = max(vals) or 1.0
            self.leg_hi.setText("%s mm" % F.de(top, 3))
        # FreeCAD färbt −1 … +1 blau → cyan → grün → gelb → rot (wie die Legende). Zwei Ankerwerte auf der
        # unbenutzten Knotennummer 0 legen die Skala auf 0 … top fest (sonst skaliert FreeCAD auf den Höchstwert).
        scaled = [2.0 * min(max(v / top, 0.0), 1.0) - 1.0 for v in vals]
        vo.setNodeColorByScalars(ids + [0, 0], scaled + [-1.0, 1.0])
        u_max = self.summary["u_max"]
        if u_max > 0 and self.exag.value() > 0:
            diag = t.Shape.BoundBox.DiagonalLength if t is not None else 100.0
            factor = 0.08 * diag / u_max * self.exag.value() / 50.0
            vo.setNodeDisplacementByVectors(ids, [(v.x, v.y, v.z) for v in res.DisplacementVectors])
            vo.applyDisplacement(factor)
        else:
            vo.resetNodeDisplacement()
        vm = list(res.vonMises)
        try:
            vo.HighlightedNodes = [ids[vm.index(max(vm))]]
        except Exception:
            pass

    def report(self):
        if not self.summary:
            return ""
        return F.report_text(self.summary, self.werkstoff(), len(self.fixed), len(self.load),
                             self.force.value(), self.dir.currentText())

    def copy_report(self):
        text = self.report()
        if text:
            self.copy_fn(text, "FEM-Ergebnis")

    def open_workbench(self):
        an = self._analysis()
        Gui.activateWorkbench("FemWorkbench")
        if an is not None:
            try:
                import FemGui
                FemGui.setActiveAnalysis(an)
            except Exception:
                pass
