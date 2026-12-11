# SPDX-License-Identifier: LGPL-2.1-or-later
"""MINT-CAD: Hilfe → „Nach Updates suchen …“ und stille Prüfung beim Start (höchstens einmal am Tag).

Die Logik (Release abfragen, Paket wählen, laden, prüfen, austauschen) steht in MintCADUpdater.py.

Einstellungen (User parameter:BaseApp/Preferences/MintCAD/Update):
  Erlaubt (bool, Standard True)      – False: keine Updates aus MINT-CAD heraus, z. B. bei zentraler
                                       Verteilung in der Schule (opsi, Intune …)
  BeimStartPruefen (bool, True)      – einmal am Tag still prüfen und in der Statusleiste melden
"""

import os
import shutil
import sys
import tempfile
import time

import FreeCAD
import FreeCADGui as Gui
from PySide6 import QtCore, QtGui, QtWidgets

import MintCADUpdater as U
from MintCADVersion import version

PREFS = "User parameter:BaseApp/Preferences/MintCAD/Update"
TITLE = "MINT-CAD aktualisieren"


def _prefs():
    return FreeCAD.ParamGet(PREFS)


def _mw():
    return Gui.getMainWindow()


class _Task(QtCore.QThread):
    """Führt fn im Hintergrund aus. Signale: progress(geladen, gesamt), finished_ok(ergebnis), failed(text)."""
    progress = QtCore.Signal(object, object)
    finished_ok = QtCore.Signal(object)
    failed = QtCore.Signal(str)

    def __init__(self, fn, parent=None):
        super().__init__(parent)
        self.fn = fn
        self.cancel = False

    def run(self):
        try:
            self.finished_ok.emit(self.fn(self))
        except Exception as exc:
            self.failed.emit(str(exc) or type(exc).__name__)


def _mb(n):
    return "%d MB" % round(n / 1e6)


class Updater(QtCore.QObject):
    def __init__(self):
        super().__init__(_mw())
        self._busy = False
        self._tasks = []

    def _start(self, fn, ok, fail, progress=None):
        t = _Task(fn, self)
        t.finished_ok.connect(ok)
        t.failed.connect(fail)
        if progress:
            t.progress.connect(progress)
        t.finished.connect(lambda: self._tasks.remove(t) if t in self._tasks else None)
        self._tasks.append(t)
        t.start()
        return t

    # ---------- Prüfen
    def check(self, interactive=True):
        if self._busy:
            return
        if not _prefs().GetBool("Erlaubt", True):
            if interactive:
                QtWidgets.QMessageBox.information(
                    _mw(), TITLE, "Updates für MINT-CAD werden an dieser Schule zentral verteilt.\n"
                                  "Bitte wende dich an die Lehrkraft oder die Netzwerkbetreuung.")
            return
        self._busy = True
        _prefs().SetInt("LetztePruefung", int(time.time()))
        self._start(lambda t: U.fetch_latest_release(),
                    lambda info: self._checked(info, interactive),
                    lambda err: self._check_failed(err, interactive))

    def _check_failed(self, err, interactive):
        self._busy = False
        FreeCAD.Console.PrintLog("MINT-CAD: Update-Prüfung fehlgeschlagen: %s\n" % err)
        if interactive:
            QtWidgets.QMessageBox.warning(
                _mw(), TITLE, "Die Suche nach Updates hat nicht geklappt (keine Internetverbindung?).\n\n" + err)

    def _checked(self, info, interactive):
        self._busy = False
        local = version()
        if not U.is_newer(info.version, local):
            if interactive:
                QtWidgets.QMessageBox.information(
                    _mw(), TITLE, "MINT-CAD ist auf dem neuesten Stand (Version %s)." % local)
            return
        if not interactive:
            msg = "MINT-CAD %s ist verfügbar – Hilfe → Nach Updates suchen …" % info.version
            _mw().statusBar().showMessage(msg, 30000)
            FreeCAD.Console.PrintMessage(msg + "\n")
            return
        self._offer(info, local)

    # ---------- Anbieten
    def _offer(self, info, local):
        kind = U.install_kind()
        asset = U.asset_for(kind, info.assets)
        box = QtWidgets.QMessageBox(_mw())
        box.setWindowTitle(TITLE)
        box.setIcon(QtWidgets.QMessageBox.Icon.Information)
        box.setText("<b>MINT-CAD %s ist verfügbar.</b><br>Installiert ist Version %s." % (info.version, local))
        if info.notes:
            box.setDetailedText(info.notes)
        if asset is None:
            box.setInformativeText(
                "Diese MINT-CAD-Fassung lässt sich nicht automatisch aktualisieren (portable Version oder "
                "Entwicklungs-Build). Die neue Version gibt es auf der Download-Seite.")
            go = box.addButton("Download-Seite öffnen", QtWidgets.QMessageBox.ButtonRole.AcceptRole)
        elif kind == U.MACOS_DMG:
            box.setInformativeText(
                "Das Paket (%s) wird geladen und geöffnet. Ziehe danach MINT-CAD in den Ordner Programme "
                "und ersetze die alte Version." % _mb(info.sizes.get(asset, 0)))
            go = box.addButton("Laden und öffnen", QtWidgets.QMessageBox.ButtonRole.AcceptRole)
        else:
            extra = ""
            if kind == U.WIN_SETUP and not U._writable(U.app_location()):
                extra = " Windows fragt dabei nach Administratorrechten."
            box.setInformativeText(
                "Das Paket (%s) wird geladen und geprüft. Danach wird MINT-CAD beendet, aktualisiert und neu "
                "gestartet.%s Deine Einstellungen und Dateien bleiben erhalten." % (
                    _mb(info.sizes.get(asset, 0)), extra))
            go = box.addButton("Jetzt aktualisieren", QtWidgets.QMessageBox.ButtonRole.AcceptRole)
        box.addButton("Später", QtWidgets.QMessageBox.ButtonRole.RejectRole)
        box.exec()
        if box.clickedButton() is not go:
            return
        if asset is None:
            QtGui.QDesktopServices.openUrl(QtCore.QUrl(info.page_url))
            return
        self._download(info, kind, asset)

    # ---------- Laden, prüfen, vorbereiten
    def _download(self, info, kind, asset):
        self._busy = True
        if kind == U.LINUX_APPIMAGE:
            folder = U.stage_dir_linux(U.app_location())
        else:
            folder = tempfile.mkdtemp(prefix="mintcad-update-")
        target = os.path.join(folder, asset)
        dlg = QtWidgets.QProgressDialog("MINT-CAD %s wird geladen …" % info.version, "Abbrechen", 0, 1000, _mw())
        dlg.setWindowTitle(TITLE)
        dlg.setWindowModality(QtCore.Qt.WindowModality.WindowModal)
        dlg.setMinimumDuration(0)
        dlg.setAutoClose(False)
        dlg.setAutoReset(False)
        dlg.setValue(0)

        def work(task):
            path = U.download(info.assets[asset], target,
                              progress=lambda d, t: task.progress.emit(d, t), cancelled=lambda: task.cancel)
            if path is None:
                return None
            task.progress.emit(-1, 0)  # Prüfen
            want = U.expected_sha256(info, asset)
            if not want:
                raise OSError("Zu diesem Paket fehlt die Prüfsumme. Aus Sicherheitsgründen wird es nicht installiert.")
            if U.sha256_of(path) != want:
                raise OSError("Die Prüfsumme des geladenen Pakets stimmt nicht. Bitte später noch einmal versuchen.")
            if kind == U.MACOS_APP:
                task.progress.emit(-2, 0)  # Auspacken
                return U.prepare_macos(path, U.app_location())
            if kind == U.LINUX_APPIMAGE:
                os.chmod(path, 0o755)
            return path

        def progress(done, total):
            if done == -1:
                dlg.setLabelText("Prüfsumme wird kontrolliert …")
                dlg.setRange(0, 0)
            elif done == -2:
                dlg.setLabelText("Neue Version wird ausgepackt …")
            elif total:
                dlg.setValue(int(1000 * done / total))
                dlg.setLabelText("MINT-CAD %s wird geladen … %s von %s" % (info.version, _mb(done), _mb(total)))

        def cleanup():
            shutil.rmtree(folder, ignore_errors=True)

        def ok(prepared):
            dlg.close()
            self._busy = False
            if prepared is None:  # abgebrochen
                cleanup()
                return
            if kind == U.MACOS_DMG:
                U.open_file(prepared)
                return
            if kind == U.MACOS_APP:
                cleanup()  # die DMG wird nicht mehr gebraucht, die neue App liegt neben der alten
            self._restart(kind, prepared)

        def fail(err):
            dlg.close()
            self._busy = False
            cleanup()
            QtWidgets.QMessageBox.warning(_mw(), TITLE, "Das Update hat nicht geklappt.\n\n" + err)

        task = self._start(work, ok, fail, progress)
        dlg.canceled.connect(lambda: setattr(task, "cancel", True))

    # ---------- Beenden und austauschen
    def _restart(self, kind, prepared):
        ans = QtWidgets.QMessageBox.question(
            _mw(), TITLE, "Die neue Version ist bereit.\n\nMINT-CAD wird jetzt beendet und neu gestartet. "
                          "Ungespeicherte Dokumente werden vorher abgefragt.",
            QtWidgets.QMessageBox.StandardButton.Ok | QtWidgets.QMessageBox.StandardButton.Cancel)
        if ans == QtWidgets.QMessageBox.StandardButton.Ok and _mw().close():
            U.launch_swap(kind, prepared)
            QtWidgets.QApplication.instance().quit()
            return
        # nicht beendet: vorbereitete Dateien wieder entfernen
        stage = os.path.dirname(prepared)
        shutil.rmtree(stage, ignore_errors=True)
        _mw().statusBar().showMessage("Update abgebrochen. Später erneut über Hilfe → Nach Updates suchen.", 10000)


_updater = None


def _get():
    global _updater
    if _updater is None:
        _updater = Updater()
    return _updater


class _UpdateCommand:
    def GetResources(self):
        return {"Pixmap": "view-refresh", "MenuText": "Nach Updates suchen …",
                "ToolTip": "Prüft, ob es eine neue MINT-CAD-Version gibt, und installiert sie"}

    def IsActive(self):
        return True

    def Activated(self):
        _get().check(interactive=True)


def register():
    Gui.addCommand("MintCAD_Update", _UpdateCommand())


def install():
    """Stille Prüfung beim Start, höchstens einmal am Tag."""
    p = _prefs()
    if not (p.GetBool("Erlaubt", True) and p.GetBool("BeimStartPruefen", True)):
        return
    if time.time() - p.GetInt("LetztePruefung", 0) < 24 * 3600:
        return
    _get().check(interactive=False)
