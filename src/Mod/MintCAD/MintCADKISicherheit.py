# SPDX-License-Identifier: LGPL-2.1-or-later
"""MINT-CAD KI-Assistent: Sicherheitsprüfung für Skripte aus dem Chat.

Ein KI-Skript ist echtes Python und läuft mit allen Rechten von MINT-CAD: Es könnte Dateien löschen,
Programme starten oder Daten ins Internet schicken. Für eine Konstruktion braucht man nichts davon.
Findet die Prüfung solche Befehle, übernimmt der KI-Assistent den Code nur in den Editor und rechnet erst,
wenn die Lernenden nach einem Blick auf die markierten Zeilen ausdrücklich zustimmen.

Die Prüfung ist ein Stolperstein, kein vollständiger Schutz: Wer es darauf anlegt, kann Code verschleiern.

Regeln übernommen aus NIT-CAD (app/sicherheit.py, Volker Rust, MIT-Lizenz) und für MINT-CAD ergänzt
(Dokumente schließen/öffnen, Objekte löschen, Einstellungen ändern).
"""

import re

# (Muster, Erklärung) – geprüft wird Zeile für Zeile, Kommentare werden vorher entfernt
REGELN = [
    (r"\bimport\s+(os|sys|subprocess|shutil|socket|ctypes|winreg|_winreg|pathlib|glob|tempfile|importlib|"
     r"urllib|http|requests|ftplib|smtplib|webbrowser|pickle|marshal|base64|zlib|codecs|signal|threading|"
     r"multiprocessing|asyncio|platform|getpass|pty|shelve|sqlite3)\b",
     "lädt ein Modul für Dateien, Programme oder Internet – für eine Konstruktion nicht nötig"),
    (r"\bfrom\s+(os|sys|subprocess|shutil|socket|ctypes|winreg|pathlib|glob|tempfile|importlib|urllib|http|"
     r"requests|webbrowser|pickle|marshal|base64|zlib|codecs)\b",
     "lädt ein Modul für Dateien, Programme oder Internet – für eine Konstruktion nicht nötig"),
    (r"\b(remove|unlink|rmdir|removedirs|rmtree|truncate)\s*\(", "löscht Dateien oder Ordner"),
    (r"\b(system|popen|Popen|spawn\w*|exec[lv]p?e?|startfile|call|check_output|check_call|run)\s*\(",
     "startet andere Programme"),
    (r"(?<![\w.])open\s*\(", "öffnet eine Datei (lesen oder überschreiben)"),
    (r"\b(write_text|write_bytes|read_text|read_bytes|rename|chmod|copyfile|copytree)\s*\(",
     "liest, schreibt, verschiebt oder ändert Dateien"),
    (r"(?<![\w.])(eval|exec|compile|__import__)\s*\(", "führt versteckten oder nachgeladenen Code aus"),
    (r"\b(getattr|setattr|globals|locals|vars)\s*\(", "greift über Umwege auf Programmteile zu"),
    (r"__(?!name__|main__|init__)\w+__", "nutzt interne Python-Namen (oft zum Verstecken von Befehlen)"),
    (r"\b(urlopen|urlretrieve|socket|connect|sendall)\s*\(", "baut eine Internetverbindung auf"),
    (r"\b(b64decode|decompress|fromhex|unhexlify)\s*\(", "entschlüsselt versteckte Daten"),
    (r"\b(saveAs|save|saveCopy|exportStep|exportStl|export|write)\s*\(",
     "speichert Dateien (das erledigt MINT-CAD selbst)"),
    (r"\b(closeDocument|openDocument|loadFile)\s*\(", "schließt oder öffnet Dokumente und Dateien"),
    (r"\bremoveObject\s*\(", "löscht Objekte im Dokument (auch eigene Arbeit)"),
    (r"\b(ParamGet|addCommand|addWorkbench|addModule)\b", "verändert Einstellungen oder Befehle von MINT-CAD"),
    (r"FreeCADGui|\bGui\.", "steuert die MINT-CAD-Oberfläche – für eine Konstruktion nicht nötig"),
]
_COMPILED = [(re.compile(p), msg) for p, msg in REGELN]
# harmlose Ausnahmen
_OK = re.compile(r"^\s*(import\s+(FreeCAD|Part|Mesh|MeshPart|math|random|Draft|Sketcher|PartDesign|MintCADBau)\b"
                 r"(\s+as\s+\w+)?\s*$|from\s+(FreeCAD|math|MintCADBau)\s+import\b)")


def _strip_comment(line):
    out, quote = [], ""
    for i, ch in enumerate(line):
        if quote:
            if ch == quote and line[i - 1] != "\\":
                quote = ""
        elif ch in "\"'":
            quote = ch
        elif ch == "#":
            break
        out.append(ch)
    return "".join(out)


def scan_python(code):
    """Auffällige Zeilen: [(Zeilennummer ab 1, Erklärung)] – je Zeile höchstens eine Meldung."""
    found = []
    for n, raw in enumerate((code or "").splitlines(), 1):
        line = _strip_comment(raw)
        if not line.strip() or _OK.match(line):
            continue
        for rx, msg in _COMPILED:
            m = rx.search(line)
            if m:
                found.append((n, "„%s“ %s" % (m.group(0).strip(), msg)))
                break
    return found


def flagged_lines(code):
    """Inhalt der auffälligen Zeilen (ohne Leerraum) – zum Merken einer Zustimmung, unabhängig von Reglerwerten
    und Zeilennummern."""
    lines = (code or "").splitlines()
    return {lines[n - 1].strip() for n, _m in scan_python(code)}
