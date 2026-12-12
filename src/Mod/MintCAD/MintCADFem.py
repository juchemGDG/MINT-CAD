# SPDX-License-Identifier: LGPL-2.1-or-later
"""MINT-CAD: Festigkeitsrechnung (FEM) für ein Bauteil im geöffneten Dokument.

Anders als in NIT-CAD entsteht eine echte FEM-Analyse im Dokument (Analyse, Werkstoff, Einspannung, Kraft,
Gmsh-Netz, CalculiX). Die Lernenden können sie danach im Arbeitsbereich FEM weiter untersuchen.

Ablauf (die Oberfläche steht in MintCADKIFem.py):
  build()          Analyse mit Einspannung, Kraft und Werkstoff anlegen bzw. ersetzen
  mesh_command()   Gmsh-Eingabedateien schreiben → Befehl, den die Oberfläche als eigenen Prozess startet
  mesh_finish()    Netz einlesen
  solve_command()  CalculiX-Eingabedatei schreiben → Befehl
  solve_finish()   Ergebnis einlesen und auswerten → Summary
Gmsh und CalculiX laufen als eigene Prozesse, damit MINT-CAD während der Rechnung bedienbar bleibt.

Werkstoffe, Kraftrichtungen, Netzgrößen und die Bewertung der Sicherheit stammen aus NIT-CAD
(app/fem.py, app/fem_runner.py, app/fem_panel.py) von Volker Rust, MIT-Lizenz:
https://github.com/teacherrust/NIT-CAD

Ohne Oberfläche nutzbar (Test mit FreeCADCmd: run_blocking).
"""

import math
import multiprocessing
import os
import shutil
import subprocess
import tempfile
from collections import namedtuple

import FreeCAD as App

MARK = "MintFEM"            # Eigenschaft der Analyse, an der MINT-CAD „seine“ Analyse erkennt
ANALYSIS_LABEL = "FEM-Analyse"


class FemError(Exception):
    """Fehler mit einer verständlichen Meldung für die Lernenden."""


Werkstoff = namedtuple("Werkstoff", "name E nu rho R R_name hinweis")

# Richtwerte für den Unterricht (Datenblätter schwanken; 3D-Druck-Teile sind schwächer als das Material)
WERKSTOFFE = [
    Werkstoff("PLA (3D-Druck)", 3500, 0.36, 1240, 50, "Zugfestigkeit",
              "gedruckte Teile sind quer zu den Schichten deutlich schwächer"),
    Werkstoff("PETG (3D-Druck)", 2100, 0.38, 1270, 45, "Zugfestigkeit",
              "gedruckte Teile sind quer zu den Schichten deutlich schwächer"),
    Werkstoff("ABS (3D-Druck)", 2200, 0.35, 1040, 40, "Zugfestigkeit",
              "gedruckte Teile sind quer zu den Schichten deutlich schwächer"),
    Werkstoff("Baustahl S235", 210000, 0.30, 7850, 235, "Streckgrenze", ""),
    Werkstoff("Aluminium EN AW-6060", 70000, 0.33, 2700, 150, "Streckgrenze", ""),
    Werkstoff("Messing CuZn39Pb3", 97000, 0.35, 8470, 250, "Streckgrenze", ""),
    Werkstoff("Holz, Fichte (längs zur Faser)", 11000, 0.30, 470, 40, "Festigkeit",
              "stark vereinfacht: Holz verhält sich quer zur Faser ganz anders"),
]

# Anzeige-Text, Richtung (None = senkrecht in die Fläche drücken)
RICHTUNGEN = [
    ("↓ nach unten (−Z)", (0, 0, -1)),
    ("↑ nach oben (+Z)", (0, 0, 1)),
    ("→ nach rechts (+X)", (1, 0, 0)),
    ("← nach links (−X)", (-1, 0, 0)),
    ("↗ nach hinten (+Y)", (0, 1, 0)),
    ("↙ nach vorne (−Y)", (0, -1, 0)),
    ("⊥ senkrecht auf die Fläche drücken", None),
]

NETZE = [("grob (schnell)", "grob"), ("mittel", "mittel"), ("fein (genauer, langsamer)", "fein")]
MESH_K = {"grob": (12, 1.0), "mittel": (22, 0.6), "fein": (35, 0.35)}   # (Teile der Diagonale, × dünnste Wand)
MAX_NODES = 400000


def needed_safety(w):
    """Empfohlene Mindestsicherheit: 2 für 3D-Druck-Kunststoffe und Holz, 1,5 für Metalle."""
    return 2.0 if ("3D-Druck" in w.name or "Holz" in w.name) else 1.5


def safety(w, vm_max):
    """(S, empfohlen, Stufe) mit Stufe „ok“, „knapp“ oder „versagt“."""
    need = needed_safety(w)
    S = w.R / vm_max if vm_max > 0 else float("inf")
    return S, need, ("ok" if S >= need else "knapp" if S >= 1 else "versagt")


# ------------------------------------------------------------------ Flächen wiederfinden

def face_signature(face, shape=None):
    """Merkmale einer Fläche, um sie nach dem Neuberechnen wiederzufinden: Mitte, Inhalt, Normale, Art und die
    Lage der Mitte relativ zum Umriss des Bauteils (0…1 je Achse – bleibt gleich, wenn Maße sich ändern)."""
    c = face.CenterOfMass
    try:
        u0, u1, v0, v1 = face.ParameterRange
        n = face.normalAt((u0 + u1) / 2, (v0 + v1) / 2)
        n = (n.x, n.y, n.z)
    except Exception:
        n = None
    rel = None
    if shape is not None:
        bb = shape.BoundBox
        rel = tuple((v - lo) / ln if ln > 1e-9 else 0.5
                    for v, lo, ln in ((c.x, bb.XMin, bb.XLength), (c.y, bb.YMin, bb.YLength),
                                      (c.z, bb.ZMin, bb.ZLength)))
    return ((c.x, c.y, c.z), face.Area, n, type(face.Surface).__name__, rel)


def match_face(shape, sig, diag=None):
    """Index (ab 0) der Fläche in shape, die am besten zu sig passt, sonst None.
    Zuerst genau (gleiche Lage), sonst über Normale und relative Lage im Bauteil (Maße geändert)."""
    (cx, cy, cz), area, n, kind = sig[:4]
    rel = sig[4] if len(sig) > 4 else None
    diag = diag or max(shape.BoundBox.DiagonalLength, 1.0)
    cands = [(i, face_signature(f, shape)) for i, f in enumerate(shape.Faces)]
    cands = [(i, s) for i, s in cands if s[3] == kind]
    best, best_score = None, None
    for i, s in cands:
        d = math.dist(s[0], (cx, cy, cz)) / diag
        a = abs(s[1] - area) / max(area, 1e-9)
        if d > 0.05 or a > 0.25:
            continue
        score = d + a
        if n is not None and s[2] is not None:
            score += (1 - sum(p * q for p, q in zip(n, s[2]))) * 0.1
        if best_score is None or score < best_score:
            best, best_score = i, score
    if best is not None or rel is None:
        return best
    for i, s in cands:
        if n is not None and s[2] is not None and sum(p * q for p, q in zip(n, s[2])) < 0.95:
            continue
        d = math.dist(s[4], rel)
        if d > 0.15:
            continue
        score = d + 0.05 * min(abs(math.log(max(s[1], 1e-9) / max(area, 1e-9))), 2)
        if best_score is None or score < best_score:
            best, best_score = i, score
    return best


# ------------------------------------------------------------------ Analyse im Dokument

def find_analysis(doc):
    if doc is None:
        return None
    for o in doc.Objects:
        if o.TypeId == "Fem::FemAnalysis" and hasattr(o, MARK):
            return o
    return None


def member_names(doc):
    """Namen aller Objekte der MINT-CAD-Analyse (inkl. Hilfslinie und Ergebnis-Pipeline)."""
    an = find_analysis(doc)
    if an is None:
        return set()
    names = {an.Name}
    todo = list(an.Group)
    while todo:
        o = todo.pop()
        if o.Name in names:
            continue
        names.add(o.Name)
        todo += list(getattr(o, "Group", []) or [])
        mesh = getattr(o, "Mesh", None)          # Ergebnisnetz eines Ergebnisobjekts
        if mesh is not None and hasattr(mesh, "Name"):
            todo.append(mesh)
    for n in getattr(an, MARK) or []:
        if doc.getObject(n) is not None:
            names.add(n)
    return names


def remove(doc):
    """MINT-CAD-Analyse samt Zubehör aus dem Dokument entfernen."""
    names = member_names(doc)
    for _ in range(len(names) + 1):
        left = [n for n in names if doc.getObject(n) is not None]
        if not left:
            break
        rest = set(left)
        leaves = [n for n in left if not any(p.Name in rest for p in doc.getObject(n).InList)] or left
        for n in leaves:
            try:
                doc.removeObject(n)
            except Exception:
                pass


def single_solid(obj):
    """Prüft, dass obj genau einen zusammenhängenden Volumenkörper hat."""
    shape = getattr(obj, "Shape", None)
    if shape is None or shape.isNull() or not shape.Solids:
        raise FemError("„%s“ ist kein Volumenkörper." % obj.Label)
    if len(shape.Solids) > 1:
        raise FemError("„%s“ besteht aus %d getrennten Körpern. Für FEM muss es ein zusammenhängendes Teil sein."
                       % (obj.Label, len(shape.Solids)))
    return shape


def element_size(shape, netz):
    bb = shape.BoundBox
    k_diag, k_thin = MESH_K.get(netz, MESH_K["mittel"])
    thinnest = min(d for d in (bb.XLength, bb.YLength, bb.ZLength) if d > 1e-6)
    return max(min(bb.DiagonalLength / k_diag, thinnest * k_thin), 0.2)


def build(doc, target, fixed, load, force, direction, werkstoff, netz):
    """Legt die Analyse an (ersetzt eine vorhandene). fixed/load: Flächennummern ab 0.
    Ohne Flächen fehlt die jeweilige Randbedingung (die Lernenden wählen sie nach und nach)."""
    import ObjectsFem

    shape = single_solid(target)
    nfaces = len(shape.Faces)
    fixed = sorted(i for i in set(fixed) if 0 <= i < nfaces)
    load = sorted(i for i in set(load) if 0 <= i < nfaces)
    remove(doc)
    extra = []

    an = ObjectsFem.makeAnalysis(doc, "FEM_Analyse")
    an.Label = ANALYSIS_LABEL
    an.addProperty("App::PropertyStringList", MARK, "MINT-CAD", "Zubehör der Analyse (von MINT-CAD angelegt)")
    an.setEditorMode(MARK, 2)

    solver = ObjectsFem.makeSolverCalculiXCcxTools(doc, "CalculiX")
    solver.AnalysisType = "static"
    solver.GeometricalNonlinearity = "linear"
    solver.ThermoMechSteadyState = False
    solver.MatrixSolverType = "default"
    solver.IterationsControlParameterTimeUse = False
    solver.SplitInputWriter = False
    an.addObject(solver)

    w = werkstoff
    mat = ObjectsFem.makeMaterialSolid(doc, "Werkstoff")
    mat.Label = "Werkstoff: " + w.name
    d = dict(mat.Material)
    d["Name"] = w.name
    d["YoungsModulus"] = "%g MPa" % w.E
    d["PoissonRatio"] = "%g" % w.nu
    d["Density"] = "%g kg/m^3" % w.rho
    mat.Material = d
    an.addObject(mat)

    if fixed:
        fix = ObjectsFem.makeConstraintFixed(doc, "Einspannung")
        fix.References = [(target, ["Face%d" % (i + 1) for i in fixed])]
        an.addObject(fix)

    if load:
        refs = [(target, ["Face%d" % (i + 1) for i in load])]
        if direction:
            import Part
            line = doc.addObject("Part::Feature", "Kraftrichtung")
            line.Shape = Part.makeLine(App.Vector(0, 0, 0), App.Vector(*direction))
            line.Visibility = False
            extra.append(line.Name)
            con = ObjectsFem.makeConstraintForce(doc, "Kraft")
            con.References = refs
            con.Force = "%g N" % force
            con.Direction = (line, ["Edge1"])
            con.Reversed = False
            con.Label = "Kraft %g N" % force
        else:   # senkrecht auf die Fläche drücken: Druck = Kraft / Fläche
            area = sum(shape.Faces[i].Area for i in load)
            con = ObjectsFem.makeConstraintPressure(doc, "Druck")
            con.References = refs
            con.Pressure = "%g MPa" % (force / area)
            con.Reversed = False
            con.Label = "Druck (%g N)" % force
        an.addObject(con)

    size = element_size(shape, netz)
    mesh = ObjectsFem.makeMeshGmsh(doc, "Netz")
    mesh.Shape = target
    mesh.ElementOrder = "2nd"
    mesh.CharacteristicLengthMax = "%g mm" % size
    # Ohne Mindestgröße verfeinert Gmsh an Rundungen und Schrift endlos (Minuten statt Sekunden)
    mesh.CharacteristicLengthMin = "%g mm" % (0.3 * size)
    if hasattr(mesh, "MeshSizeFromCurvature"):
        mesh.MeshSizeFromCurvature = 0
    an.addObject(mesh)

    setattr(an, MARK, extra)
    doc.recompute()
    return an


def _member(an, type_id):
    for o in an.Group:
        if o.isDerivedFrom(type_id):
            return o
    return None


def mesh_of(an):
    return _member(an, "Fem::FemMeshObject")


def solver_of(an):
    return _member(an, "Fem::FemSolverObjectPython")


def missing(an):
    """Was für die Rechnung noch fehlt (Text) oder ""."""
    types = {o.TypeId for o in an.Group}
    if "Fem::ConstraintFixed" not in types:
        return "Noch keine Einspannung gewählt."
    if not types & {"Fem::ConstraintForce", "Fem::ConstraintPressure"}:
        return "Noch keine Kraftfläche gewählt."
    return ""


# ------------------------------------------------------------------ Gmsh

def _ensure_tool_path():
    """FreeCAD sucht gmsh und ccx nur im PATH. MINT-CAD bringt beide in <Programmordner>/bin mit;
    beim Start aus Finder, Startmenü oder AppImage steht dieser Ordner nicht immer im PATH."""
    exe = ".exe" if os.name == "nt" else ""
    home = os.path.normpath(App.getHomePath())
    cands = [os.path.join(home, "bin"), os.path.join(home, "Library", "bin")]
    # Entwickler-Build: Hilfsprogramme liegen in der pixi-Umgebung des Quellordners
    d = home
    for _ in range(4):
        d = os.path.dirname(d)
        cands += [os.path.join(d, ".pixi", "envs", "default", "bin"),
                  os.path.join(d, ".pixi", "envs", "default", "Library", "bin")]
    path = os.environ.get("PATH", "").split(os.pathsep)
    for tool in ("gmsh", "ccx"):
        if shutil.which(tool):
            continue
        for c in cands:
            if os.path.isfile(os.path.join(c, tool + exe)) and c not in path:
                path.insert(0, c)
                break
    os.environ["PATH"] = os.pathsep.join(path)


def mesh_command(an):
    """Schreibt die Gmsh-Dateien. Liefert (tool, [Programm, Argumente …])."""
    from femmesh import gmshtools

    _ensure_tool_path()
    mesh = mesh_of(an)
    tool = gmshtools.GmshTools(mesh)
    try:
        tool.prepare()
    except gmshtools.GmshError:
        raise FemError("Gmsh wurde nicht gefunden (gehört zu MINT-CAD – evtl. unvollständig installiert).")
    if not tool.gmsh_bin or not (os.path.isfile(tool.gmsh_bin) or shutil.which(tool.gmsh_bin)):
        raise FemError("Gmsh wurde nicht gefunden (gehört zu MINT-CAD – evtl. unvollständig installiert).")
    return tool, [tool.gmsh_bin, "-", tool.temp_file_geo]


def mesh_finish(tool, an, returncode, output=""):
    if returncode != 0 or not os.path.isfile(tool.temp_file_mesh):
        tail = [ln for ln in (output or "").splitlines() if "rror" in ln][-2:]
        raise FemError("Das Netz konnte nicht erzeugt werden (Gmsh). " + " / ".join(tail))
    tool.update_properties()
    fm = mesh_of(an).FemMesh
    if fm.VolumeCount == 0:
        raise FemError("Das Netz konnte nicht erzeugt werden (Gmsh): keine Volumenelemente.")
    if fm.NodeCount > MAX_NODES:
        raise FemError("Das Netz ist zu fein (mehr als 400 000 Knoten). Bitte „grob“ oder „mittel“ wählen.")
    return fm.NodeCount, fm.VolumeCount


# ------------------------------------------------------------------ CalculiX

def solve_command(an, work_dir=None):
    """Schreibt die CalculiX-Eingabedatei. Liefert (fea, [Programm, Argumente …], Arbeitsordner)."""
    from femtools import ccxtools

    solver = solver_of(an)
    work_dir = work_dir or tempfile.mkdtemp(prefix="mintcad_fem_")
    solver.WorkingDir = work_dir
    fea = ccxtools.FemToolsCcx(an, solver)
    fea.purge_results()
    fea.update_objects()
    fea.setup_working_dir(work_dir)
    msg = fea.check_prerequisites()
    if msg:
        raise FemError("Die Rechnung kann nicht starten: " + msg.strip())
    fea.write_inp_file()
    if not fea.inp_file_name:
        raise FemError("Die Eingabedatei für CalculiX konnte nicht geschrieben werden.")
    _ensure_tool_path()
    try:
        fea.setup_ccx()
    except FileNotFoundError:
        fea.ccx_binary_present = False
    if not fea.ccx_binary_present:
        raise FemError("CalculiX (ccx) wurde nicht gefunden (gehört zu MINT-CAD – evtl. unvollständig installiert).")
    folder, base = os.path.split(os.path.splitext(fea.inp_file_name)[0])
    return fea, [fea.ccx_binary, "-i", base], folder


def ccx_env():
    env = dict(os.environ)
    env.setdefault("OMP_NUM_THREADS", str(max(1, multiprocessing.cpu_count())))
    return env


def solve_finish(fea, an, target, werkstoff, returncode, output=""):
    """Ergebnis einlesen und auswerten. Liefert ein dict (siehe summarize)."""
    low = (output or "").lower()
    if "zero pivot" in low or "singular" in low or "nonpositive" in low:
        raise FemError("Das Teil ist nicht ausreichend eingespannt und kann sich frei bewegen. "
                       "Mehr Flächen als Einspannung wählen.")
    frd = os.path.splitext(fea.inp_file_name)[0] + ".frd"
    if returncode != 0 or not os.path.isfile(frd):
        tail = (output or "").strip()[-300:]
        raise FemError("CalculiX hat kein Ergebnis geliefert. " + tail)
    fea.ccx_stdout = output
    fea.load_results()
    res = result_of(an)
    if res is None or not res.vonMises:
        raise FemError("CalculiX hat kein Ergebnis geliefert.")
    return summarize(res, target, werkstoff)


def result_of(an):
    for o in an.Group:
        if o.isDerivedFrom("Fem::FemResultObject"):
            return o
    return None


def summarize(res, target, werkstoff):
    vm = list(res.vonMises)
    smax = max(vm)
    imax = vm.index(smax)
    nodes = res.Mesh.FemMesh.Nodes
    pmax = nodes[res.NodeNumbers[imax]]
    srt = sorted(vm)
    p99 = srt[min(len(srt) - 1, int(0.99 * len(srt)))]
    ulen = list(res.DisplacementLengths)
    shape = target.Shape
    fm = res.Mesh.FemMesh
    return {"vm_max": smax, "vm_p99": p99, "vm_max_at": (pmax.x, pmax.y, pmax.z),
            "u_max": max(ulen) if ulen else 0.0,
            "nodes": fm.NodeCount, "elements": fm.VolumeCount,
            "volume": shape.Volume, "mass_g": shape.Volume * 1e-9 * werkstoff.rho * 1000}


# ------------------------------------------------------------------ ohne Oberfläche (Tests)

def run_blocking(an, target, werkstoff, timeout=300):
    tool, cmd = mesh_command(an)
    p = subprocess.run(cmd, capture_output=True, text=True, errors="replace", timeout=timeout)
    mesh_finish(tool, an, p.returncode, p.stdout + p.stderr)
    fea, cmd, cwd = solve_command(an)
    p = subprocess.run(cmd, capture_output=True, text=True, errors="replace", timeout=timeout, cwd=cwd,
                       env=ccx_env())
    return solve_finish(fea, an, target, werkstoff, p.returncode, p.stdout + p.stderr)


# ------------------------------------------------------------------ Bericht für den Chat

def de(v, nd=2):
    return ("%.*f" % (nd, v)).replace(".", ",")


def report_text(s, w, n_fixed, n_load, force, richtung):
    S, need, _lvl = safety(w, s["vm_max"])
    verdict = {"ok": "ausreichend", "knapp": "knapp", "versagt": "das Teil versagt"}[_lvl]
    x, y, z = s["vm_max_at"]
    return ("Ich habe mein Bauteil mit FEM (MINT-CAD, CalculiX) berechnet:\n"
            "- Werkstoff: %s (E = %g N/mm², %s ≈ %g N/mm²)\n"
            "- Einspannung: %d Fläche(n), Kraft %s N auf %d Fläche(n), Richtung: %s\n"
            "- Größte Vergleichsspannung (von Mises): %s N/mm² bei x = %s, y = %s, z = %s mm\n"
            "- Größte Verschiebung: %s mm\n"
            "- Sicherheit S = %s (%s, empfohlen S ≥ %s)\n\n"
            "Erkläre mir das Ergebnis kurz. Wie kann ich die Konstruktion verbessern, damit sie stabiler wird "
            "(oder Material spart), ohne die Funktion zu verändern? Gib danach das vollständige geänderte "
            "Skript aus."
            % (w.name, w.E, w.R_name, w.R, n_fixed, de(force, 1), n_load, richtung,
               de(s["vm_max"]), de(x, 1), de(y, 1), de(z, 1), de(s["u_max"], 4), de(S), verdict, de(need, 1)))
