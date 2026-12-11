# SPDX-License-Identifier: LGPL-2.1-or-later
"""MINT-CAD: Update-Logik (ohne Oberfläche), angelehnt an den Updater von Koalino.

Fragt das neueste Release im MINT-CAD-Repository ab, vergleicht es mit der eigenen Version und bereitet
das passende Paket vor:

- macOS: MINT-CAD.app in einem beschreibbaren Ordner (z. B. /Applications): die DMG wird geladen, die
  neue App neben die alte kopiert; ein Hilfsskript tauscht sie nach dem Beenden aus und startet neu.
  Ist der Ordner nicht beschreibbar, wird die DMG nur geöffnet.
- Windows, per Installer installiert: der Installer läuft nach dem Beenden still in denselben Ordner,
  danach startet MINT-CAD neu. Ohne Schreibrecht (Installation für alle Benutzer) läuft er mit
  Oberfläche, damit Windows nach Administratorrechten fragen kann.
- Linux-AppImage in einem beschreibbaren Ordner: das neue AppImage ersetzt nach dem Beenden das alte.
- Sonst (portables Windows-Archiv, Entwicklungs-Build): nur die Download-Seite.

Jede Datei wird mit der veröffentlichten SHA-256-Prüfsumme kontrolliert. Eigene Daten (Einstellungen,
Makros, Dokumente) liegen außerhalb des Programmordners und bleiben erhalten.
"""

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request

RELEASE_REPO = "juchemGDG/MINT-CAD"
LATEST_API = "https://api.github.com/repos/%s/releases/latest" % RELEASE_REPO
RELEASES_PAGE = "https://github.com/%s/releases/latest" % RELEASE_REPO

MACOS_APP = "macos-app"      # MINT-CAD.app, Ordner beschreibbar
MACOS_DMG = "macos-dmg"      # MINT-CAD.app, Ordner nicht beschreibbar (oder aus der DMG gestartet)
WIN_SETUP = "win-setup"      # per Installer installiert
WIN_PORTABLE = "win-portable"
LINUX_APPIMAGE = "linux-appimage"
OTHER = "other"              # Entwicklungs-Build, AppImage ohne Schreibrecht …


# ------------------------------------------------------------------ Versionen

def parse_version(text):
    """'mintcad-1.1.4.1' oder 'v1.1.4' → (1, 1, 4, 1). Anhänge wie '-rc1' werden ignoriert."""
    m = re.search(r"\d+(?:\.\d+)*", text or "")
    return tuple(int(p) for p in m.group().split(".")) if m else ()


def is_newer(remote, local):
    r, l = parse_version(remote), parse_version(local)
    if not r:
        return False
    n = max(len(r), len(l))
    return r + (0,) * (n - len(r)) > l + (0,) * (n - len(l))


class ReleaseInfo:
    def __init__(self, version, page_url, notes="", assets=None, sizes=None):
        self.version = version
        self.page_url = page_url
        self.notes = notes
        self.assets = assets or {}   # Name → Download-URL
        self.sizes = sizes or {}


def _ssl_context():
    # Die gebündelte Python-Umgebung kennt den Zertifikatspfad des Build-Rechners nicht: certifi verwenden
    import ssl
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        return ssl.create_default_context()


def _open(url, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": "MINT-CAD-Updater",
                                               "Accept": "application/vnd.github+json"})
    return urllib.request.urlopen(req, timeout=timeout, context=_ssl_context())


def fetch_latest_release(timeout=15):
    """Neuestes veröffentlichtes Release (keine Entwürfe, keine Vorabversionen)."""
    with _open(LATEST_API, timeout) as resp:
        data = json.load(resp)
    assets = {a["name"]: a["browser_download_url"] for a in data.get("assets", [])}
    sizes = {a["name"]: int(a.get("size") or 0) for a in data.get("assets", [])}
    return ReleaseInfo(".".join(str(p) for p in parse_version(data.get("tag_name", ""))),
                       data.get("html_url") or RELEASES_PAGE, data.get("body") or "", assets, sizes)


# ------------------------------------------------------------------ Wie ist MINT-CAD installiert?

def _writable(path):
    """Tatsächlich beschreibbar? (os.access ist unter Windows bei Programmordnern unzuverlässig.)"""
    try:
        fd, probe = tempfile.mkstemp(prefix=".mintcad-probe-", dir=path)
        os.close(fd)
        os.remove(probe)
        return True
    except OSError:
        return False


def home_path():
    import FreeCAD
    return os.path.abspath(FreeCAD.getHomePath())


def app_location(kind=None, home=None):
    """macOS: MINT-CAD.app · Windows: Programmordner · Linux: die AppImage-Datei."""
    home = home or home_path()
    if sys.platform == "darwin":
        p = home
        while p and p != os.path.dirname(p):
            if p.endswith(".app"):
                return p
            p = os.path.dirname(p)
        return None
    if sys.platform == "win32":
        return home
    return os.environ.get("APPIMAGE")


def install_kind(home=None):
    loc = app_location(home=home)
    if sys.platform == "darwin":
        if not loc:
            return OTHER
        if ("AppTranslocation" not in loc and not loc.startswith("/Volumes/")
                and _writable(os.path.dirname(loc)) and _writable(loc)):
            return MACOS_APP
        return MACOS_DMG
    if sys.platform == "win32":
        return WIN_SETUP if os.path.isfile(os.path.join(loc, "Uninstall-MINT-CAD.exe")) else WIN_PORTABLE
    if loc and os.path.isfile(loc) and _writable(os.path.dirname(loc)):
        return LINUX_APPIMAGE
    return OTHER


def asset_for(kind, assets):
    """Name des passenden Pakets im Release (None: nur Download-Seite öffnen)."""
    patterns = {
        MACOS_APP: r"^MINT-CAD.*macOS-arm64\.dmg$",
        MACOS_DMG: r"^MINT-CAD.*macOS-arm64\.dmg$",
        WIN_SETUP: r"^MINT-CAD.*Windows-x86_64-installer\.exe$",
        LINUX_APPIMAGE: r"^MINT-CAD.*Linux-x86_64\.AppImage$",
    }
    rx = patterns.get(kind)
    if rx is None:
        return None
    return next((n for n in sorted(assets) if re.match(rx, n)), None)


# ------------------------------------------------------------------ Laden und prüfen

def download(url, target, progress=None, cancelled=None, chunk=1 << 20):
    """Lädt url nach target. progress(geladen, gesamt); cancelled() → True bricht ab (Datei wird gelöscht)."""
    with _open(url, timeout=60) as resp, open(target, "wb") as fh:
        total = int(resp.headers.get("Content-Length") or 0)
        done = 0
        while True:
            if cancelled and cancelled():
                break
            block = resp.read(chunk)
            if not block:
                return target
            fh.write(block)
            done += len(block)
            if progress:
                progress(done, total)
    os.remove(target)
    return None


def expected_sha256(info, asset):
    """Prüfsumme aus '<asset>.sha256' (Format von sha256sum/shasum: erstes Wort)."""
    url = info.assets.get(asset + ".sha256")
    if not url:
        return None
    with _open(url) as resp:
        text = resp.read().decode("utf-8", "replace")
    m = re.match(r"\s*([0-9a-fA-F]{64})\b", text)
    return m.group(1).lower() if m else None


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


# ------------------------------------------------------------------ Vorbereiten

def prepare_macos(dmg, app):
    """Neue App aus der DMG neben die alte kopieren (gleiches Dateisystem: Tausch per Umbenennen)."""
    stage = tempfile.mkdtemp(prefix=".MINT-CAD-update-", dir=os.path.dirname(app))
    mnt = tempfile.mkdtemp(prefix="mintcad-dmg-")
    subprocess.run(["hdiutil", "attach", "-nobrowse", "-readonly", "-noautoopen", "-mountpoint", mnt, dmg],
                   check=True, capture_output=True)
    try:
        src = next((os.path.join(mnt, n) for n in os.listdir(mnt) if n.endswith(".app")), None)
        if not src or not os.path.isdir(os.path.join(src, "Contents", "MacOS")):
            raise OSError("In der DMG wurde keine MINT-CAD.app gefunden.")
        new = os.path.join(stage, os.path.basename(app))
        # ditto erhält Symlinks, Rechte und Signatur
        subprocess.run(["ditto", src, new], check=True, capture_output=True)
    except Exception:
        shutil.rmtree(stage, ignore_errors=True)
        raise
    finally:
        subprocess.run(["hdiutil", "detach", "-quiet", mnt], capture_output=True)
        shutil.rmtree(mnt, ignore_errors=True)
    return new


def stage_dir_linux(appimage):
    return tempfile.mkdtemp(prefix=".MINT-CAD-update-", dir=os.path.dirname(appimage))


# ------------------------------------------------------------------ Austausch nach dem Beenden

def _sh_quote(s):
    return "'" + s.replace("'", "'\"'\"'") + "'"


def posix_swap_script(pid, current, new, launch, wait_s=600):
    """Shell-Skript: auf das Ende von pid warten, current durch new ersetzen (bei Fehler die alte Version
    zurückholen) und MINT-CAD neu starten. Läuft MINT-CAD nach wait_s Sekunden noch, wird nichts getauscht."""
    cur, nw, old = _sh_quote(current), _sh_quote(new), _sh_quote(current + ".alt")
    cmd = " ".join(_sh_quote(c) for c in launch)
    return """#!/bin/sh
# MINT-CAD-Update: Programm nach dem Beenden austauschen.
i=0
while kill -0 {pid} 2>/dev/null; do
  i=$((i+1))
  if [ $i -gt {wait} ]; then rm -rf "$(dirname {nw})"; rm -f "$0"; exit 1; fi
  sleep 1
done
sleep 1
rm -rf {old}
if mv {cur} {old}; then
  if mv {nw} {cur}; then
    rm -rf {old}
  else
    mv {old} {cur}
  fi
fi
rm -rf "$(dirname {nw})"
{cmd} >/dev/null 2>&1 &
rm -f "$0"
""".format(pid=pid, wait=wait_s, cur=cur, nw=nw, old=old, cmd=cmd)


def windows_setup_script(pid, setup, app_dir, silent=True):
    """Batch-Skript: auf das Ende von pid warten, Installer ausführen, MINT-CAD neu starten.
    Still (/S) nur mit Schreibrecht; /D= muss als letztes Argument ohne Anführungszeichen stehen (NSIS)."""
    import ntpath
    exe = ntpath.join(app_dir, "bin", "MINT-CAD.exe")  # Windows-Pfad, auch wenn der Test anderswo läuft
    args = "/S /D=%s" % app_dir if silent else ""
    return (
        "@echo off\r\n"
        "chcp 65001 >nul\r\n"
        ":warten\r\n"
        'tasklist /FI "PID eq {pid}" 2>nul | find "{pid}" >nul\r\n'
        "if not errorlevel 1 (\r\n"
        "  ping -n 2 127.0.0.1 >nul\r\n"
        "  goto warten\r\n"
        ")\r\n"
        'start "" /wait "{setup}" {args}\r\n'
        'if exist "{exe}" start "" "{exe}"\r\n'
        'del "{setup}"\r\n'
        '(goto) 2>nul & del "%~f0"\r\n'
    ).format(pid=pid, setup=setup, args=args, exe=exe)


def _clean_env():
    env = dict(os.environ)
    for var in ("PYTHONHOME", "PYTHONPATH", "DYLD_LIBRARY_PATH", "LD_LIBRARY_PATH", "QT_PLUGIN_PATH"):
        env.pop(var, None)
    return env


def launch_swap(kind, prepared, pid=None):
    """Startet das Hilfsskript, das nach dem Beenden von MINT-CAD austauscht bzw. installiert.
    Danach muss sich MINT-CAD beenden."""
    pid = pid or os.getpid()
    if kind == WIN_SETUP:
        app_dir = app_location()
        script = os.path.join(os.path.dirname(prepared), "mintcad-update.cmd")
        with open(script, "w", encoding="utf-8") as fh:
            fh.write(windows_setup_script(pid, prepared, app_dir, silent=_writable(app_dir)))
        flags = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0) | getattr(subprocess, "CREATE_NO_WINDOW", 0)
        subprocess.Popen(["cmd.exe", "/c", script], creationflags=flags, close_fds=True,
                         cwd=os.path.dirname(prepared), stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return
    loc = app_location()
    if kind == MACOS_APP:
        launch = ["open", loc]
    elif kind == LINUX_APPIMAGE:
        launch = [loc]
    else:
        raise ValueError(kind)
    script = os.path.join(tempfile.mkdtemp(prefix="mintcad-update-sh-"), "update.sh")
    with open(script, "w", encoding="utf-8") as fh:
        fh.write(posix_swap_script(pid, loc, prepared, launch))
    os.chmod(script, 0o755)
    subprocess.Popen(["/bin/sh", script], start_new_session=True, close_fds=True, env=_clean_env(),
                     cwd=os.path.dirname(script), stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def open_file(path):
    """DMG oder Ordner mit dem Standardprogramm öffnen."""
    if sys.platform == "darwin":
        subprocess.Popen(["open", path], env=_clean_env())
    elif sys.platform == "win32":
        os.startfile(path)
    else:
        subprocess.Popen(["xdg-open", path], env=_clean_env())
