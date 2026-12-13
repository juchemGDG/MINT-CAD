# MINT-CAD – FreeCAD für den Schulunterricht

Basis: FreeCAD 1.1.4 (LGPL-2.1+). Branch `nitcad` (Änderungen), Tag `1.1.4` = unveränderte Basis.
Entwicklung auf SSD (APFS-Sparsebundle /Volumes/T7/MINTCAD.sparsebundle, Volume "MINTCAD").
Erste Zielplattform: macOS (arm64). Später: Windows, Linux.

## Entscheidungen
- Behalten: Sketcher, PartDesign, Part (Grundkörper), TechDraw, Draft (2D, einfache Maße), Assembly (einfache Baugruppen), FEM (Kursstufe), Spreadsheet.
- Entfernt: BIM, CAM, Robot, OpenSCAD, ReverseEngineering, Inspection, Points, Surface (Schalter in tools/mintcad/options.cmake). Mesh bleibt wegen STL-Export für den 3D-Druck.
- Vorgehen: erst CMake-Optionen/Konfiguration/Python, C++-Kern nur im Notfall.
- Design: PAP-Editor-Stil (siehe design/tokens.md).

## Phasen
0. Vorbereitung (Repo, Plan, Design-Tokens)                       <- erledigt
1. Baseline bauen (pixi, macOS arm64) und Build-Anleitung        <- erledigt
2. Umfang reduzieren (ein Modul je Commit)                      <- erledigt: BIM, CAM, Robot, OpenSCAD, ReverseEngineering, Inspection, Points, Surface aus; Mesh bleibt (STL für 3D-Druck)
3. Vereinfachte Workbenches (Mod/MintCAD, WorkbenchManipulator)       <- erledigt: Part Design, Sketcher, TechDraw, Draft, FEM, Assembly gekürzt
   (Abweichung: keine neue Gesamt-Workbench, da Skizzen-Leisten an Sketcher/PartDesign hängen)
4. Oberfläche vereinfachen                                          <- erledigt: Startseite (BIM-Knopf -> Technische Zeichnung), Deutsch/mm als Voreinstellung, Makro-Menü weg;
   offen: Einstellungsdialog kürzen (braucht C++-Eingriff), vertagt
5. Modernes Design (Theme "MINT-CAD": Stylesheet + Preference-Pack)    <- Teil 1 erledigt: Farben, Docks, Dialoge, Akzentblau;
   Icons: tools/mintcad/make_icons.py erzeugt beim Bauen einen flachen Icon-Satz (<Home>/icons hat Vorrang);
   Startseite: MINT-CAD-Kopf, neue Icons, ohne Einrichtungsassistent, BIM-/Test-Beispiele entfernt;
   offen: Einstellungsdialog;
   bekanntes Problem (auch ohne MINT-CAD-Theme): schwarze Hintergründe bei Sketcher-Constraint-Symbolen auf macOS
6. Unterrichtshilfen                                                <- erledigt: Vorlagen A4 quer/hoch + A3 quer (Schulschriftfeld), Beispiele Winkelstück/Welle/Platte, Kurzanleitung (Hilfe-Menü);
   Hilfsskripte: tools/mintcad/make_templates.py, make_examples.py
7. Branding & Paketierung (Name, Logo, Installer macOS/Windows/Linux)  <- macOS-DMG fertig; Windows-Installer und Linux-AppImage: Skripte geschrieben, Test auf Zielsystem offen (docs/nitcad/BUILD-windows-linux.md)
8. Fusion-artige Bedienung (nur Python in Mod/MintCAD)               <- umgesetzt, Test mit Schülern offen
   - MintCADFusion.py: Navigation (Revit-Stil = MMB schieben, Umschalt+MMB drehen, Zoom zum Zeiger), Einbuchstaben-Kürzel
     (E Pad, P Tasche, R Drehen, H Bohrung, F Rundung, C Fase, M Spiegeln, U Muster, S Skizze; in der Skizze L/T/O/A/W/D/X),
     Schnellleiste nach "Skizze beenden" (Pad/Tasche/Drehen/Nut). Abschalten: MintCAD/FusionShortcuts=false
   - MintCADTimeline.py: Zeitleiste unten (Part Design): Klick/Doppelklick/Rechtsklick (umbenennen, unterdrücken, zurückrollen, löschen). MintCAD/Timeline=false
   - MintCADRadial.py: Radialmenü auf Rechtsklick in Part Design (nicht im Skizzenmodus); "Mehr ..." = normales Menü. MintCAD/Radial=false
   - MintCADParams.py: Parameter-Dialog (Tabellenblatt "Parameter" + alle Skizzenmaße/Feature-Längen, Formeln mit =)
   Bewusst nicht: direktes Ziehen (Pad hat es schon), Kern-Fehlertoleranz (topologisches Benennungsproblem, C++/OCC)
9. Test mit Schülern, Upstream-Pflege
10. KI-Assistent: Skizze → Feature und Tutor-Modus (Grundlage: Arbeitsblatt „Konstruieren mit MINT-CAD“, OECD Digital Education Outlook 2026)  <- umgesetzt, Test mit Schülern offen
   - MintCADBau.py: Bausteine für Skripte. Skizzen an Basisebenen (XY/XZ/YZ) des Körpers gebunden und vollständig bestimmt
     (grün); Pad, Tasche, Drehen, Nut, Bohrung (PartDesign::Hole, auch Gewinde/Senkung), Rundung/Fase über Kantenpunkte,
     Spiegeln, Muster, Kreismuster. Start-Anweisung „Grundkörper, Part“ entfernt; alle 9 Musterlösungen umgestellt.
   - MintCADKITutor.py + MintCADKIPruefen.py: Modus „Tutor“ (Standard): Konstruktionsplan (im Dokument gespeichert),
     Konstruktions-Check nach den fünf Grundregeln ohne KI, Hinweise in drei Stufen (nur mit eigenem Lösungsversuch),
     Modellbericht der Zeitleiste für den Chat, Reflexion. Die KI gibt im Tutor-Modus keinen Code.
   - Einstellungen (MintCAD/KI): Modus = Tutor|Skript, SkriptErlaubt (false = nur Tutor), Musterloesungen (false = Knopf aus).
   - Menüband: „Grundkörper +/−“ ausgeblendet (MintCAD/Grundkoerper=true blendet sie ein).

## Commit-Konventionen
`docs:`, `build:`, `feat:`, `style:`, `chore:` – ein Thema pro Commit, Start jeweils geprüft.

## Ausgeblendete Befehle wieder einblenden
Liste in `src/Mod/MintCAD/MintCADSimplify.py` (HIDE_TOOLBARS, HIDE_COMMANDS, REPLACE_GROUPS):
Eintrag löschen, neu bauen. Die Befehle bleiben unter Einstellungen > Anpassen immer erreichbar.
