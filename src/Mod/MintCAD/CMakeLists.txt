# SPDX-License-Identifier: LGPL-2.1-or-later
# MINT-CAD: Anpassungen für den Schulbetrieb (Workbench-Auswahl, vereinfachte Werkzeugleisten, Design)

SET(MintCAD_SRCS
    InitGui.py
    MintCADSetup.py
    MintCADSimplify.py
    MintCADHelp.py
    MintCADRibbon.py
    MintCADFusion.py
    MintCADTimeline.py
    MintCADRadial.py
    MintCADParams.py
    MintCADFem.py
    MintCADBau.py
    MintCADKI.py
    MintCADKIAufgaben.py
    MintCADKIFem.py
    MintCADKIParams.py
    MintCADKIPruefen.py
    MintCADKIPrompts.py
    MintCADKIRunner.py
    MintCADKISicherheit.py
    MintCADKITutor.py
    MintCADUpdate.py
    MintCADUpdater.py
    MintCADVersion.py
)
SOURCE_GROUP("" FILES ${MintCAD_SRCS})

# Musterlösungen der Aufgabensammlung (KI-Assistent → Aufgaben)
SET(MintCAD_Aufgaben
    Aufgaben/aufgabe1_namensschild.py
    Aufgaben/aufgabe2_untersetzer.py
    Aufgaben/aufgabe3_stiftehalter.py
    Aufgaben/aufgabe4_handystaender.py
    Aufgaben/aufgabe5_bohrerstaender.py
    Aufgaben/aufgabe6_winkel.py
    Aufgaben/aufgabe7_regalwinkel.py
    Aufgaben/aufgabe8_box.py
    Aufgaben/aufgabe9_waben.py
)

ADD_CUSTOM_TARGET(MintCAD ALL
    SOURCES ${MintCAD_SRCS} ${MintCAD_Aufgaben}
)

fc_copy_sources(MintCAD "${CMAKE_BINARY_DIR}/Mod/MintCAD" ${MintCAD_SRCS} ${MintCAD_Aufgaben})

INSTALL(
    FILES
        ${MintCAD_SRCS}
    DESTINATION
        Mod/MintCAD
)

INSTALL(
    FILES
        ${MintCAD_Aufgaben}
    DESTINATION
        Mod/MintCAD/Aufgaben
)

# Einheitlicher MINT-CAD-Icon-Satz: aus den FreeCAD-Icons erzeugt und unter <Home>/icons abgelegt.
# Dieser Ordner hat in der BitmapFactory Vorrang vor den eingebetteten Icons.
set(MintCAD_ICON_DIR "${CMAKE_BINARY_DIR}/icons")
add_custom_target(MintCADIcons ALL
    COMMAND ${Python3_EXECUTABLE} -I "${CMAKE_SOURCE_DIR}/tools/mintcad/make_icons.py" "${MintCAD_ICON_DIR}"
    COMMENT "MINT-CAD: Icon-Satz erzeugen"
    VERBATIM
)
install(DIRECTORY "${MintCAD_ICON_DIR}/" DESTINATION icons FILES_MATCHING PATTERN "*.svg")
