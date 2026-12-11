# SPDX-License-Identifier: LGPL-2.1-or-later
"""MINT-CAD KI-Assistent: Parameter im Skript erkennen und als Regler anzeigen.

Übernommen aus der CAD-Werkbank (params.py), hier nur für Python-Skripte. Erkannt werden
Zuweisungen auf oberster Ebene, z. B.
    breite = 40         # [10:1:200] Breite in mm
    hoehe = 12.5        # [5:0.5:50]
    typ = "rund"        # [rund, eckig]
    mit_loch = True
    groesse = [40, 20, 10]
Gruppen: eine Zeile  # [Abmessungen]  ·  # [Hidden] blendet die folgenden aus.
"""

import re
from dataclasses import dataclass, field

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QPalette
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDoubleSpinBox, QFormLayout, QHBoxLayout,
                               QLabel, QLineEdit, QScrollArea, QSlider, QVBoxLayout, QWidget)

NUM = r"-?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?"
VEC = rf"\[\s*{NUM}(?:\s*,\s*{NUM}){{0,3}}\s*\]"
PY_RE = re.compile(
    rf'^(?P<name>[A-Za-z_]\w*)\s*=\s*(?P<val>{VEC}|{NUM}|True|False|"[^"]*"|\'[^\']*\')\s*'
    rf'(?:#\s*(?P<comment>.*))?$')
GROUP_RE = re.compile(r"^\s*#\s*\[(?P<name>[^\]:]+)\]\s*$")


@dataclass
class Param:
    name: str
    kind: str                 # num, bool, str, vec, choice, numchoice
    value: object
    line: int                 # 0-basiert
    start: int                # Position des Werts in der Zeile
    end: int
    group: str = ""
    desc: str = ""
    lo: float = None
    hi: float = None
    step: float = None
    choices: list = field(default_factory=list)   # [(wert, anzeige)]
    is_int: bool = False

    def signature(self):
        return (self.name, self.kind, self.line, self.lo, self.hi, self.step, tuple(self.choices))


def _parse_comment(p, comment):
    comment = (comment or "").strip()
    m = re.match(r"^\[(.*?)\]\s*(.*)$", comment)
    if not m:
        if comment:
            p.desc = comment
        return
    inner, rest = m.group(1).strip(), m.group(2).strip()
    if rest:
        p.desc = rest
    rng = re.fullmatch(rf"\s*({NUM})\s*:\s*({NUM})\s*(?::\s*({NUM})\s*)?", inner)
    if rng and p.kind in ("num", "vec"):
        a, b, c = rng.group(1), rng.group(2), rng.group(3)
        if c is None:
            p.lo, p.hi = float(a), float(b)
        else:
            p.lo, p.step, p.hi = float(a), float(b), float(c)
        return
    if p.kind in ("num", "str") and inner:
        choices = []
        for it in (x.strip() for x in inner.split(",")):
            if not it:
                continue
            v, label = it.split(":", 1) if ":" in it else (it, it)
            choices.append((v.strip().strip("\"'"), label.strip()))
        if choices:
            p.choices = choices
            p.kind = "choice" if p.kind == "str" else "numchoice"


def parse_params(code):
    params = []
    group, hidden = "", False
    prev_comment = ""
    for i, line in enumerate(code.splitlines()):
        g = GROUP_RE.match(line)
        if g:
            group = g.group("name").strip()
            hidden = group.lower() == "hidden"
            prev_comment = ""
            continue
        if not line[:1].isspace():
            m = PY_RE.match(line)
            if m and not hidden:
                p = _make_param(m.group("name"), m.group("val"), i, m.start("val"), m.end("val"), group)
                _parse_comment(p, m.group("comment"))
                if not p.desc and prev_comment:
                    p.desc = prev_comment
                params.append(p)
        cm = re.match(r"^\s*#\s*(.+)$", line)
        prev_comment = cm.group(1).strip() if cm and not cm.group(1).strip().startswith("[") else ""
    return params


def _make_param(name, raw, line, start, end, group):
    if raw in ("True", "False"):
        return Param(name, "bool", raw == "True", line, start, end, group)
    if raw[0] in "\"'":
        return Param(name, "str", raw[1:-1], line, start, end, group)
    if raw.startswith("["):
        nums = re.findall(NUM, raw)
        p = Param(name, "vec", [float(x) for x in nums], line, start, end, group)
        p.is_int = all("." not in x for x in nums)
        return p
    p = Param(name, "num", float(raw), line, start, end, group)
    p.is_int = "." not in raw and "e" not in raw.lower()
    return p


def fmt_num(v, decimals=4):
    s = f"{v:.{decimals}f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def fmt_value(p, value):
    if p.kind == "bool":
        return "True" if value else "False"
    if p.kind in ("str", "choice"):
        return '"' + str(value).replace('"', '\\"') + '"'
    if p.kind == "vec":
        return "[" + ", ".join(fmt_num(v) for v in value) + "]"
    return fmt_num(float(value))


def _muted(label):
    label.setForegroundRole(QPalette.ColorRole.PlaceholderText)
    return label


class ParamPanel(QScrollArea):
    """Zeigt Regler für die erkannten Parameter. Signal: changed(Param, neuer_text)."""

    changed = Signal(object, str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWidgetResizable(True)
        # Hintergrund wie der Bereich (das Design färbt Scrollflächen sonst hell, die Schrift wäre unlesbar)
        self.setObjectName("MintKIParams")
        self.setFrameShape(QScrollArea.Shape.NoFrame)
        self.setStyleSheet("#MintKIParams, #MintKIParams > QWidget, #MintKIParams > QWidget > QWidget "
                           "{ background: transparent; }")
        self.params = []
        self._sig = None
        self._editors = {}
        self._updating = False
        self._show_empty()

    def _show_empty(self):
        w = _muted(QLabel(
            "Keine Parameter erkannt.\n\nTipp: Die KI soll Maße als Variablen an den Anfang schreiben, z. B.\n"
            "    breite = 40   # [10:1:200] Breite in mm\n(Start-Anweisung im Menü „Chat“)."))
        w.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        w.setWordWrap(True)
        w.setContentsMargins(12, 12, 12, 12)
        self.setWidget(w)

    def update_from_code(self, code):
        params = parse_params(code)
        sig = tuple(p.signature() for p in params)
        self.params = params
        if sig == self._sig:
            self._set_values(params)
            return
        self._sig = sig
        self._build(params)

    def _set_values(self, params):
        self._updating = True
        try:
            for p in params:
                ed = self._editors.get(p.name)
                if ed:
                    ed(p.value)
        finally:
            self._updating = False

    def _build(self, params):
        self._editors.clear()
        if not params:
            self._show_empty()
            return
        host = QWidget()
        outer = QVBoxLayout(host)
        outer.setContentsMargins(10, 8, 10, 8)
        form, current_group = None, None
        for p in params:
            if form is None or p.group != current_group:
                current_group = p.group
                if p.group:
                    h = QLabel(p.group)
                    h.setStyleSheet("font-weight:600; margin-top:6px;")
                    outer.addWidget(h)
                form = QFormLayout()
                form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
                outer.addLayout(form)
            label = QLabel(p.name)
            if p.desc:
                label.setToolTip(p.desc)
            row = QWidget()
            rl = QVBoxLayout(row)
            rl.setContentsMargins(0, 0, 0, 0)
            rl.setSpacing(0)
            rl.addWidget(self._make_editor(p))
            if p.desc:
                d = _muted(QLabel(p.desc))
                d.setStyleSheet("font-size:11px;")
                d.setWordWrap(True)
                rl.addWidget(d)
            form.addRow(label, row)
        outer.addStretch(1)
        self.setWidget(host)

    def _emit(self, p, value):
        if self._updating:
            return
        p.value = value
        self.changed.emit(p, fmt_value(p, value))

    def _spin(self, p, value):
        sb = QDoubleSpinBox()
        step = p.step or (1.0 if p.is_int else _auto_step(value))
        decimals = 0 if (p.is_int and float(step).is_integer()) else max(1, _decimals(step))
        sb.setDecimals(min(decimals, 4))
        sb.setSingleStep(step)
        lo = p.lo if p.lo is not None else -1e6
        hi = p.hi if p.hi is not None else 1e6
        sb.setRange(min(lo, value), max(hi, value))
        sb.setValue(value)
        sb.setKeyboardTracking(False)
        sb.setMinimumWidth(70)
        return sb

    def _make_editor(self, p):
        if p.kind == "bool":
            cb = QCheckBox()
            cb.setChecked(bool(p.value))
            cb.toggled.connect(lambda v, p=p: self._emit(p, v))
            self._editors[p.name] = lambda v, cb=cb: cb.setChecked(bool(v))
            return cb
        if p.kind in ("choice", "numchoice"):
            combo = QComboBox()
            for v, label in p.choices:
                combo.addItem(label, v)
            _select_choice(combo, p.value)
            combo.currentIndexChanged.connect(lambda i, p=p, c=combo: self._emit(p, c.itemData(i)))
            self._editors[p.name] = lambda v, c=combo: _select_choice(c, v)
            return combo
        if p.kind == "str":
            le = QLineEdit(str(p.value))
            le.editingFinished.connect(lambda p=p, le=le: self._emit(p, le.text()))
            self._editors[p.name] = lambda v, le=le: le.setText(str(v))
            return le
        if p.kind == "vec":
            w = QWidget()
            hl = QHBoxLayout(w)
            hl.setContentsMargins(0, 0, 0, 0)
            spins = [self._spin(p, v) for v in p.value]
            for sb in spins:
                sb.setMinimumWidth(55)
                hl.addWidget(sb)
                sb.valueChanged.connect(lambda _v, p=p, spins=spins: self._emit(p, [s.value() for s in spins]))

            def set_vec(vals, spins=spins):
                for s, v in zip(spins, vals):
                    s.setValue(v)
            self._editors[p.name] = set_vec
            return w
        # Zahl: Drehfeld, mit Schieberegler wenn ein Bereich angegeben ist
        sb = self._spin(p, float(p.value))
        if p.lo is None or p.hi is None or p.hi <= p.lo:
            sb.valueChanged.connect(lambda v, p=p: self._emit(p, v))
            self._editors[p.name] = lambda v, sb=sb: sb.setValue(float(v))
            return sb
        w = QWidget()
        hl = QHBoxLayout(w)
        hl.setContentsMargins(0, 0, 0, 0)
        step = sb.singleStep()
        sl = QSlider(Qt.Orientation.Horizontal)
        sl.setRange(0, max(1, round((p.hi - p.lo) / step)))
        sl.setValue(round((float(p.value) - p.lo) / step))
        hl.addWidget(sl, 1)
        hl.addWidget(sb)
        # Beim Ziehen erst rechnen, wenn der Regler kurz stillsteht
        pending = QTimer(w)
        pending.setSingleShot(True)
        pending.setInterval(150)
        pending.timeout.connect(lambda sb=sb, p=p: self._emit(p, sb.value()))

        def from_slider(i, sb=sb, p=p, step=step):
            sb.blockSignals(True)
            sb.setValue(p.lo + i * step)
            sb.blockSignals(False)
            pending.start()
        sl.valueChanged.connect(from_slider)

        def from_spin(v, sl=sl, p=p, step=step):
            sl.blockSignals(True)
            sl.setValue(round((v - p.lo) / step))
            sl.blockSignals(False)
            self._emit(p, v)
        sb.valueChanged.connect(from_spin)

        def set_num(v, sb=sb, sl=sl, p=p, step=step):
            sb.setValue(float(v))
            sl.blockSignals(True)
            sl.setValue(round((float(v) - p.lo) / step))
            sl.blockSignals(False)
        self._editors[p.name] = set_num
        return w


def _select_choice(combo, value):
    for i in range(combo.count()):
        d = combo.itemData(i)
        try:
            same = float(d) == float(value)
        except (TypeError, ValueError):
            same = str(d) == str(value)
        if same:
            combo.blockSignals(True)
            combo.setCurrentIndex(i)
            combo.blockSignals(False)
            return


def _decimals(x):
    s = fmt_num(x, 6)
    return len(s.split(".")[1]) if "." in s else 0


def _auto_step(v):
    v = abs(v)
    if v == 0 or v >= 10:
        return 1.0
    if v >= 1:
        return 0.5
    return 0.1
