# SPDX-License-Identifier: LGPL-2.1-or-later
"""MINT-CAD KI-Assistent: führt ein KI-Skript im geöffneten Dokument aus.

Jeder Lauf ist ein Rückgängig-Schritt („KI-Modell“):
  1. Die Objekte des letzten Laufs werden entfernt.
  2. Das Skript läuft im Dokument (App.ActiveDocument ist das Zieldokument).
  3. Skript und Liste der erzeugten Objekte werden im Objekt „KI_Skript“ (App::TextDocument)
     im Dokument gespeichert. Damit funktionieren die Regler auch nach dem Speichern und Öffnen.
Vorher läuft das Skript probeweise in einem unsichtbaren Hilfsdokument (check). Bei einem Fehler
bleibt das Dokument unberührt, das vorige Modell bleibt erhalten.

Ohne Oberfläche nutzbar (Test mit FreeCADCmd).
"""

import traceback

import FreeCAD as App

SCRIPT_OBJ = "KI_Skript"
SRC_NAME = "ki_modell.py"


class Result:
    def __init__(self):
        self.ok = False
        self.errors = []      # [(zeile, text)]  zeile 0 = unbekannt
        self.warnings = []
        self.info = ""
        self.size = None      # (x, y, z) in mm
        self.created = []     # Objektnamen
        self.body = None      # erster neuer PartDesign-Körper
        self.first = False    # erster Lauf in diesem Dokument


class _Abort(Exception):
    pass


def stored_code(doc):
    obj = doc.getObject(SCRIPT_OBJ) if doc else None
    return obj.Text if obj is not None else None


def tracked(doc):
    obj = doc.getObject(SCRIPT_OBJ)
    return list(getattr(obj, "KIObjekte", None) or []) if obj is not None else []


def foreign_dependents(doc):
    """Objekte, die nicht vom KI-Skript stammen, aber von dessen Objekten abhängen
    (z. B. eine selbst ergänzte Rundung). Sie würden beim Neuberechnen ihre Grundlage verlieren."""
    own = set(tracked(doc))
    if not own:
        return []
    return [o for o in doc.Objects
            if o.Name not in own and o.Name != SCRIPT_OBJ and any(x.Name in own for x in o.OutList)]


def _remove(doc, names):
    left = [n for n in names if doc.getObject(n) is not None]
    for _ in range(len(left) + 1):
        if not left:
            return
        names_left = set(left)
        # zuerst Objekte, von denen keine anderen der Liste abhängen
        leaves = [n for n in left if not any(p.Name in names_left for p in doc.getObject(n).InList)] or left
        for n in leaves:
            try:
                doc.removeObject(n)
            except Exception:
                pass
        left = [n for n in left if doc.getObject(n) is not None]


def _has_solid(o):
    s = getattr(o, "Shape", None)
    try:
        return s is not None and not s.isNull() and len(s.Solids) > 0
    except Exception:
        return False


def _summary(doc, names, res):
    objs = [doc.getObject(n) for n in names]
    objs = [o for o in objs if o is not None and _has_solid(o) and o.Visibility is not False]
    # Endergebnisse: Körper bzw. Formen, von denen kein anderer Volumenkörper abhängt
    finals = [o for o in objs if not [p for p in o.InList if _has_solid(p)]]
    bodies = [o for o in finals if o.TypeId == "PartDesign::Body"]
    if bodies:
        finals = bodies + [o for o in finals if o not in bodies and not any(o in b.Group for b in bodies)]
    if not finals:
        res.warnings.append((0, "Kein Volumenkörper erzeugt. Fehlt das Pad? Eine Skizze allein ist noch kein Körper."))
        return
    shapes = [o.Shape for o in finals]
    import Part
    shape = shapes[0] if len(shapes) == 1 else Part.makeCompound(shapes)
    if not shape.isValid():
        res.warnings.append((0, "Die Form ist geometrisch nicht sauber (isValid = False)."))
    try:   # genau, ohne die Darstellungsdreiecke (BoundBox ist mit Oberfläche bei Kreisen etwas zu klein)
        bb = shape.optimalBoundingBox(False, False)
    except Exception:
        bb = shape.BoundBox
    res.size = (bb.XLength, bb.YLength, bb.ZLength)
    res.info = "%d Körper, Volumen %.1f mm³, Maße %.1f × %.1f × %.1f mm" % (
        len(shapes), shape.Volume, bb.XLength, bb.YLength, bb.ZLength)


def _store(doc, code, names):
    obj = doc.getObject(SCRIPT_OBJ)
    if obj is None:
        obj = doc.addObject("App::TextDocument", SCRIPT_OBJ)
        obj.Label = "KI-Skript"
    if not hasattr(obj, "KIObjekte"):
        obj.addProperty("App::PropertyStringList", "KIObjekte", "KI", "Vom KI-Skript erzeugte Objekte")
        obj.setEditorMode("KIObjekte", 2)  # im Eigenschaften-Fenster ausblenden
    obj.Text = code
    obj.KIObjekte = names


def _execute(code, doc, res):
    """Führt code mit doc als aktivem Dokument aus. Liefert die Namen der neuen Objekte; bei Fehler _Abort."""
    before = {o.Name for o in doc.Objects}
    App.setActiveDocument(doc.Name)
    real_new = App.newDocument
    # Skripte, die trotzdem App.newDocument() aufrufen, landen im selben Dokument
    App.newDocument = lambda *a, **k: doc
    ns = {"__name__": "__main__", "App": App, "FreeCAD": App, "Vector": App.Vector}
    try:
        exec(compile(code, SRC_NAME, "exec"), ns)
    except SystemExit:
        pass
    except SyntaxError as exc:
        res.errors.append((exc.lineno or 0, "Syntaxfehler: %s" % exc.msg))
        raise _Abort()
    except Exception as exc:
        line = 0
        for fr in traceback.extract_tb(exc.__traceback__):
            if fr.filename == SRC_NAME:
                line = fr.lineno
        res.errors.append((line, "%s: %s" % (type(exc).__name__, exc)))
        raise _Abort()
    finally:
        App.newDocument = real_new
    doc.recompute()
    new = [o.Name for o in doc.Objects if o.Name not in before and o.Name != SCRIPT_OBJ]
    if not new:
        res.errors.append((0, "Das Skript hat nichts erzeugt."))
        raise _Abort()
    return new


def check(code):
    """Probelauf in einem unsichtbaren Hilfsdokument. Liefert ein Result mit den Fehlern (ok = fehlerfrei).

    So bleibt das Dokument der Lernenden bei einem Fehler unberührt. (Ein verworfener Rückgängig-Schritt
    würde die Objekte zwar wiederherstellen, im Modellbaum fehlen sie danach aber.)"""
    res = Result()
    active = App.ActiveDocument
    tmp = App.newDocument("KI_Probelauf", hidden=True, temp=True)
    try:
        _execute(code, tmp, res)
        res.ok = True
    except _Abort:
        pass
    except Exception as exc:
        res.errors.append((0, "%s: %s" % (type(exc).__name__, exc)))
    finally:
        App.closeDocument(tmp.Name)
        if active is not None and active.Name in App.listDocuments():
            App.setActiveDocument(active.Name)
    return res


def run(code, doc, also_remove=()):
    """Führt code in doc aus und ersetzt das Ergebnis des vorigen Laufs. Liefert ein Result."""
    res = check(code)
    if not res.ok:
        return res
    res = Result()
    old = tracked(doc)
    res.first = not old
    if not doc.UndoMode:
        doc.UndoMode = 1
    doc.openTransaction("KI-Modell")
    committed = False
    try:
        _remove(doc, list(also_remove) + old)
        new = _execute(code, doc, res)
        for n in new:
            o = doc.getObject(n)
            if o is not None and "Invalid" in o.State:
                msg = ""
                try:
                    msg = o.getStatusString()
                except Exception:
                    pass
                res.warnings.append((0, "%s konnte nicht berechnet werden%s" % (o.Label, ": " + msg if msg else "")))
            if res.body is None and o is not None and o.TypeId == "PartDesign::Body":
                res.body = n
        _summary(doc, new, res)
        _store(doc, code, new)
        doc.commitTransaction()
        committed = True
        res.created = new
        res.ok = True
    except _Abort:
        pass
    except Exception as exc:  # Fehler beim Aufräumen/Zusammenfassen
        res.errors.append((0, "%s: %s" % (type(exc).__name__, exc)))
    finally:
        if not committed:
            # Nur falls der Probelauf klappte, der echte Lauf aber nicht: über Rückgängig zurück,
            # damit Modellbaum und 3D-Ansicht stimmen
            doc.commitTransaction()
            doc.undo()
            doc.recompute()
    return res
