"""UnitBox — Qt edition (PySide6).

A port of the CustomTkinter GUI (converter_gui.pyw) to Qt. The
calculation engine is unchanged — calculators.py and
conversion_functions.py are shared with the Tk edition — and so is
the state file: same converter_state.json, same schema, same
"Mode:Tool" keys, same compaction migration on load (unitbox_state),
so a state file written by either edition opens in the other.

Run:  py -m pip install PySide6 matplotlib
      python unitbox_qt.py
"""

import ast
import csv
import io
import json
import re
import sys
import threading
import time
from datetime import date, datetime
from pathlib import Path

# matplotlib is imported lazily, on the first chart: a plain
# converter launch never draws one, and the import + font-manager
# scan costs ~2 s — most of this app's cold-start time. _mpl()
# loads and configures it once, on demand.
_mpl_cache = {}


def _mpl():
    """(Figure, FigureCanvasQTAgg), importing matplotlib on demand."""
    if not _mpl_cache:
        import matplotlib
        matplotlib.use("QtAgg")
        from matplotlib.backends.backend_qtagg import \
            FigureCanvasQTAgg
        from matplotlib.figure import Figure
        fonts = {f.name for f in
                 matplotlib.font_manager.fontManager.ttflist}
        matplotlib.rcParams["font.family"] = \
            "Segoe UI" if "Segoe UI" in fonts else "DejaVu Sans"
        _mpl_cache["Figure"] = Figure
        _mpl_cache["Canvas"] = FigureCanvasQTAgg
    return _mpl_cache["Figure"], _mpl_cache["Canvas"]

from PySide6.QtCore import Qt, QTimer, Signal, QObject
from PySide6.QtGui import QFont, QGuiApplication, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication, QComboBox, QDialog, QFileDialog, QFrame, QGridLayout,
    QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem,
    QMainWindow, QMenu, QMessageBox, QPlainTextEdit, QPushButton,
    QScrollArea, QSlider, QSplitter, QVBoxLayout, QWidget,
)

import charts as chartlib
import unitbox_state
from unitbox_state import STATE_PATH, FALLBACK_STATE_PATH
from qt_data import (
    CATEGORIES, CURRENCIES, CURRENCY_NAMES, ENG_ABOUT, FIELD_PLACEHOLDERS,
    IMPERIAL_FIRST, LIGHT_THEMES, MODE_FOOTERS, MODE_FOOTER_SUB,
    MODE_GROUPS, MODE_ITEMS, MODES, MODE_BOOKS, PALETTES, PAIRS,
    PAIR_CATEGORY, THEMES, mode_accents, on_accent,
)
from calculators import (
    FORMULAS, SLIDERS, load_custom_tools, scratchpad_results,
)
from conversion_functions import (
    TEMPERATURE_UNITS, UNITS, convert, convert_temperature, unit_aliases,
    feet_inches_to_metres, kilograms_to_stone_pounds,
    metres_to_feet_inches, stone_pounds_to_kilograms,
)

CURRENCY_ITEM = "Currency Converter"

# user-defined tools from custom_tools.json, kept beside the state
# file: merged into the books (and the item lists rebuilt) exactly as
# the Tk edition does, so they get pins, history, presets and
# chaining like any built-in tool.
try:
    _custom_path = STATE_PATH.with_name("custom_tools.json")
    if not _custom_path.exists():
        _fallback_custom = FALLBACK_STATE_PATH.with_name("custom_tools.json")
        if _fallback_custom.exists():
            _custom_path = _fallback_custom
    for _mode, _tools in load_custom_tools(_custom_path).items():
        if _mode in MODE_BOOKS:
            MODE_BOOKS[_mode].update(_tools)
    MODE_ITEMS.update({mode: list(book)
                       for mode, book in MODE_BOOKS.items()})
    MODE_ITEMS["Money"] = [CURRENCY_ITEM] + MODE_ITEMS["Money"]
except Exception:
    pass


class _FormulaDict(dict):
    """format_map mapping that renders a missing (blank optional) field
    as — instead of raising KeyError."""

    def __missing__(self, key):
        return "—"


def system_theme():
    """The OS light/dark choice on Windows; dark anywhere else.
    (Same rule as the Tk edition.)"""
    try:
        import winreg
        key = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize")
        value, _kind = winreg.QueryValueEx(key, "AppsUseLightTheme")
        return "light" if value == 1 else "dark"
    except Exception:
        return "dark"


def eval_arith(tree, names=None):
    """Evaluate a + - * / % ** expression tree node by node. eval()
    on a whitelisted tree still hangs on 9**9**9 (a giant int), so
    powers are bounded: |exponent| <= 64 and |base| <= 1e6. Bare
    names resolve only against the supplied My Constants map —
    nothing else is reachable. (Verbatim from the Tk GUI.)"""
    def walk(node):
        if isinstance(node, ast.Expression):
            return walk(node.body)
        if isinstance(node, ast.Constant) and \
                isinstance(node.value, (int, float)):
            return node.value
        if isinstance(node, ast.Name):
            if names and node.id in names:
                return names[node.id]
            raise ValueError("unknown name")
        if isinstance(node, ast.UnaryOp) and \
                isinstance(node.op, (ast.USub, ast.UAdd)):
            value = walk(node.operand)
            return -value if isinstance(node.op, ast.USub) else value
        if isinstance(node, ast.BinOp):
            left, right = walk(node.left), walk(node.right)
            if isinstance(node.op, ast.Add):
                return left + right
            if isinstance(node.op, ast.Sub):
                return left - right
            if isinstance(node.op, ast.Mult):
                return left * right
            if isinstance(node.op, ast.Div):
                return left / right
            if isinstance(node.op, ast.Mod):
                return left % right
            if isinstance(node.op, ast.Pow):
                if abs(right) > 64 or abs(left) > 1e6:
                    raise ValueError("power too large")
                result = left ** right
                if isinstance(result, int) and \
                        result.bit_length() > 4096:
                    raise ValueError("power too large")
                return result
        raise ValueError("unsupported expression")
    return walk(tree)


def _blend(fg, bg, t):
    """fg over bg at fraction t, as a hex colour — for accent tints
    (selected rows, pressed states) the stylesheet needs as solids."""
    f = [int(fg[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(bg[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(
        f"{round(fc * t + bc * (1 - t)):02x}" for fc, bc in zip(f, b))


def build_stylesheet(pal, accent, accent_press, zoom=1.0):
    """The one coherent stylesheet: layered surfaces, one type scale,
    the mode accent spent on the few things that matter.

    `pal` is a PALETTES entry (BG/SIDEBAR/PANEL/CONTROL/INPUT/…);
    sizes scale with the UI zoom setting, as widget scaling did in Tk.
    """
    def z(px):
        return max(1, round(px * zoom))
    accent_text = on_accent(accent)
    row_tint = _blend(accent, pal['SIDEBAR'], 0.22)
    row_tint_hover = _blend(accent, pal['SIDEBAR'], 0.32)
    return f"""
    * {{ font-family: "Segoe UI", "DejaVu Sans", sans-serif;
         font-size: {z(13)}px; color: {pal['TEXT']}; }}
    QMainWindow, QDialog {{ background: {pal['BG']}; }}
    QWidget#sidebar {{ background: {pal['SIDEBAR']}; }}
    QWidget#sidebarfooter {{ background: {pal['SIDEBAR']};
        border-top: 1px solid {pal['BORDER']}; }}
    QWidget#card, QFrame#card {{ background: {pal['PANEL']};
        border: 1px solid {pal['BORDER']}; border-radius: 12px; }}
    QFrame#resultcard {{ background: {pal['PANEL']};
        border: 1px solid {pal['BORDER']}; border-top: 3px solid {accent};
        border-radius: 12px; }}
    QLabel#section {{ color: {pal['FAINT']}; font-size: {z(11)}px;
                     font-weight: bold; letter-spacing: 2px; }}
    QLabel#group {{ color: {pal['FAINT']}; font-size: {z(11)}px;
                    font-weight: bold; letter-spacing: 2px; }}
    QLabel#about {{ color: {pal['SECONDARY']}; font-size: {z(12)}px; }}
    QLabel#note {{ color: {pal['FAINT']}; font-size: {z(12)}px; }}
    QLabel#fieldlabel {{ color: {pal['SECONDARY']}; }}
    QLabel#footer {{ color: {pal['FAINT']}; font-size: {z(12)}px; }}
    QLabel#tooltitle {{ font-size: {z(22)}px; font-weight: bold; }}
    QLabel#modepill {{ background: {accent}; color: {accent_text};
                      border-radius: 11px; padding: 4px 11px;
                      font-size: {z(11)}px; font-weight: bold; }}
    QLabel#readout {{ font-family: "Segoe UI Light", "Segoe UI";
                      font-weight: 300; color: {accent}; }}
    QLabel#readoutunit {{ color: {pal['SECONDARY']}; font-size: {z(17)}px;
                         font-family: "Segoe UI Light", "Segoe UI"; }}
    QLabel#tablerow {{ color: {pal['SECONDARY']}; }}
    QWidget#trow {{ border-radius: 6px; }}
    QWidget#trow[alt="true"] {{ background: {pal['ALT']}; }}
    QLabel#tablevalue {{ font-family: Consolas, "DejaVu Sans Mono", monospace;
                         font-size: {z(13)}px; color: {pal['TEXT']}; }}
    QLabel#tablevalue:hover {{ color: {accent}; }}
    QLineEdit, QPlainTextEdit, QComboBox {{
        background: {pal['INPUT']}; border: 1px solid {pal['BORDER']};
        border-radius: 8px; padding: 7px 11px; font-size: {z(15)}px;
        selection-background-color: {accent};
        selection-color: {accent_text}; }}
    QLineEdit:hover, QPlainTextEdit:hover, QComboBox:hover {{
        border: 1px solid {pal['HOVER']}; }}
    QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus {{
        border: 1px solid {accent}; }}
    QLineEdit[invalid="true"] {{ border: 1px solid #ff453a; }}
    QPlainTextEdit {{ font-size: {z(13)}px; }}
    QComboBox {{ padding-right: 26px; }}
    QComboBox::drop-down {{ border: none; width: 24px; }}
    QComboBox QAbstractItemView {{
        background: {pal['PANEL']}; border: 1px solid {pal['BORDER']};
        border-radius: 8px; selection-background-color: {accent};
        selection-color: {accent_text}; outline: none; padding: 4px; }}
    QPushButton {{
        background: {pal['CONTROL']}; border: 1px solid {pal['BORDER']};
        border-radius: 8px; padding: 7px 13px; }}
    QPushButton:hover {{ background: {pal['HOVER']}; }}
    QPushButton:pressed {{ background: {pal['BORDER']}; }}
    QPushButton#accent {{ background: {accent}; color: {accent_text};
                         font-weight: bold; border: 1px solid {accent_press}; }}
    QPushButton#accent:hover {{ background: {accent_press}; }}
    QPushButton#sidebtn {{ background: {pal['CONTROL']};
        border: 1px solid {pal['BORDER']}; border-radius: 9px;
        padding: 8px 12px; text-align: left; }}
    QPushButton#sidebtn:hover {{ background: {pal['HOVER']}; }}
    QPushButton#toolrow {{ background: transparent; text-align: left;
        border: none; border-left: 3px solid transparent;
        padding: 7px 10px 7px 7px; border-radius: 8px; }}
    QPushButton#toolrow:hover {{ background: {pal['CONTROL']}; }}
    QPushButton#toolrow[current="true"] {{ background: {row_tint};
        color: {pal['TEXT']}; font-weight: bold;
        border-left: 3px solid {accent}; }}
    QPushButton#toolrow[current="true"]:hover {{ background: {row_tint_hover}; }}
    QPushButton#pinrow {{ background: transparent; text-align: left;
        border: none; color: {pal['SECONDARY']};
        padding: 6px 10px; border-radius: 8px; }}
    QPushButton#pinrow:hover {{ background: {pal['CONTROL']};
        color: {pal['TEXT']}; }}
    QPushButton#pill {{ background: {pal['CONTROL']};
        border: 1px solid {pal['BORDER']}; border-radius: 12px;
        padding: 6px 2px; font-size: {z(12)}px; }}
    QPushButton#pill:hover {{ background: {pal['HOVER']}; }}
    QPushButton#pill[current="true"] {{ font-weight: bold; }}
    QPushButton#ghost {{ background: transparent; color: {pal['SECONDARY']};
                        text-align: left; border: none; border-radius: 8px;
                        padding: 5px 8px; }}
    QPushButton#ghost:hover {{ background: {pal['CONTROL']};
        color: {pal['TEXT']}; }}
    QSlider::groove:horizontal {{ height: 4px; background: {pal['CONTROL']};
                                  border-radius: 2px; }}
    QSlider::sub-page:horizontal {{ background: {accent};
                                    border-radius: 2px; }}
    QSlider::handle:horizontal {{ width: 14px; height: 14px; margin: -5px 0;
        border-radius: 7px; background: {accent}; }}
    QSlider::handle:horizontal:hover {{ background: {accent_press}; }}
    QScrollArea {{ background: transparent; border: none; }}
    QScrollArea > QWidget > QWidget {{ background: transparent; }}
    QScrollBar:vertical {{ background: transparent; width: 9px;
                            margin: 2px; }}
    QScrollBar::handle:vertical {{ background: {pal['BORDER']};
        border-radius: 4px; min-height: 28px; }}
    QScrollBar::handle:vertical:hover {{ background: {pal['HOVER']}; }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
        height: 0; }}
    QScrollBar:horizontal {{ background: transparent; height: 9px;
                              margin: 2px; }}
    QScrollBar::handle:horizontal {{ background: {pal['BORDER']};
        border-radius: 4px; min-width: 28px; }}
    QScrollBar::handle:horizontal:hover {{ background: {pal['HOVER']}; }}
    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
        width: 0; }}
    QListWidget {{ background: {pal['PANEL']}; border: 1px solid
        {pal['BORDER']}; border-radius: 10px; padding: 5px; outline: none; }}
    QListWidget::item {{ padding: 7px 9px; border-radius: 6px; }}
    QListWidget::item:hover {{ background: {pal['CONTROL']}; }}
    QListWidget::item:selected {{ background: {accent};
        color: {accent_text}; }}
    QMenu {{ background: {pal['PANEL']}; border: 1px solid {pal['BORDER']};
             padding: 5px; }}
    QMenu::item {{ padding: 5px 22px 5px 12px; border-radius: 5px; }}
    QMenu::item:selected {{ background: {accent}; color: {accent_text}; }}
    QToolTip {{ background: {pal['PANEL']}; border: 1px solid
        {pal['BORDER']}; padding: 4px 8px; }}
    """


class _RatesBridge(QObject):
    """Thread → GUI bridge for the currency-rate fetch."""
    done = Signal(object)




def _discard(widget):
    """Detach a widget NOW and delete it when the loop allows.

    Plain deleteLater() leaves the widget parented and painting
    until the deferred-delete event lands — in rebuild-heavy code
    (panel, sidebar rows, pins) that shows up as ghost rows stacked
    over the new content whenever the loop is busy, and under the
    offscreen test platform the events may not land at all. Hiding
    and unparenting first makes the rebuild atomic; deleteLater
    still handles the actual destruction safely (a rebuild can be
    triggered from inside the widget's own signal handler)."""
    if widget is None:
        return
    widget.hide()
    widget.setParent(None)
    widget.deleteLater()


class ClickableLabel(QLabel):
    """A label that emits clicked — breakdown values click-to-copy."""
    clicked = Signal()

    def mousePressEvent(self, event):
        self.clicked.emit()
        super().mousePressEvent(event)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("UnitBox")
        self.resize(1080, 720)
        self.setMinimumSize(980, 660)

        self.mode = "Engineering"
        self.category = "Pressure"
        self.selection = "Pressure"
        # persisted state: pins, history, last inputs, currency rates
        self._state = unitbox_state.load_state()
        self.pins = self._state.get("pins", [])
        self.history = self._state.get("history", [])
        self.notes = self._state.get("notes", {})
        # round 2 platform state: My Constants, home contexts, pin groups
        self.constants = self._state.get("constants", {})
        if not isinstance(self.constants, dict):
            self.constants = {}
        self.contexts = self._state.get("contexts")
        if not isinstance(self.contexts, dict):
            self.contexts = {"Liverpool": {}, "Sheffield": {}}
        self.context_name = self._state.get("context") or ""
        if self.context_name not in self.contexts:
            self.context_name = ""
        self.pin_groups = self._state.get("pin_groups", {})
        if not isinstance(self.pin_groups, dict):
            self.pin_groups = {}
        self.pin_group_filter = ""
        self.saved_inputs = self._state.get("inputs", {})
        self.rates_cache = self._state.get("rates")
        self._rates_fetching = False
        self._rates_bridge = _RatesBridge()
        self._rates_bridge.done.connect(self._rates_fetched)
        self._pending_summary = None
        self._last_log_sig = None
        self._currency_names = None
        self._last_table_names = []
        self._last_table_texts = None
        self._dynamic_names = None
        self._table_visible = False
        self._current_chart = None
        self._mpl_fig = None
        self._mpl_ax = None
        self._hover_artists = []
        self._readout_base = 42
        self._wide = False
        self._last_reset = None
        self._clear_armed = False
        self.places = self._state.get("places", 4)
        self.fmt_mode = self._state.get("fmt_mode", "fixed")
        self.calc_widgets = []      # [{field, kind, edit/combo/area, slider}]
        self.entries = []           # QLineEdits, engineering-style panels
        self.pair_from = None       # pair-converter combo state
        self._dialogs = {}

        saved_mode = self._state.get("last_mode")
        saved_item = self._state.get("last_item")
        if saved_mode in MODES and saved_item in MODE_ITEMS.get(saved_mode, []):
            self.mode = saved_mode
            self.selection = saved_item
            if saved_mode == "Engineering":
                self.category = saved_item
        startup = self._state.get("startup_mode")
        if startup in MODES and startup != self.mode:
            # a fixed startup mode only changes the mode — when it
            # names the mode the user was already in, their last
            # tool within it survives
            self.mode = startup
            self.selection = MODE_ITEMS[startup][0]
            if startup == "Engineering":
                self.category = self.selection
        self.accent, self.accent_press = mode_accents(
            self.mode, self._resolved_theme())

        self._persist_timer = QTimer(self)
        self._persist_timer.setSingleShot(True)
        self._persist_timer.timeout.connect(
            lambda: self._persist_now(self._pending_summary))
        self._note_timer = QTimer(self)
        self._note_timer.setSingleShot(True)
        self._note_timer.timeout.connect(self._save_state)
        self._chart_timer = QTimer(self)
        self._chart_timer.setSingleShot(True)
        self._chart_timer.timeout.connect(self._draw_chart)

        self._build_ui()
        self._install_shortcuts()
        self._restore_geometry()
        if self._state.get("topmost"):
            self.setWindowFlag(Qt.WindowStaysOnTopHint, True)
        self.build_panel()
        self.update_result()
        self._apply_details_pref()
        # refresh stale currency rates in the background on launch
        if not self.rates_cache or \
                time.time() - self.rates_cache.get("fetched", 0) > 24 * 3600:
            self._fetch_rates()
        QApplication.instance().installEventFilter(self)

    # --- theme / palette -----------------------------------------------------

    def _resolved_theme(self):
        setting = self._state.get("theme", "dark")
        return system_theme() if setting == "system" else setting

    def _pal(self):
        return PALETTES[self._resolved_theme()]

    def _apply_stylesheet(self):
        pal = self._pal()
        zoom = float(self._state.get("zoom", 1.0))
        self.setStyleSheet(build_stylesheet(
            pal, self.accent, self.accent_press, zoom))
        if hasattr(self, "content_col"):
            self.content_col.setMaximumWidth(int(1060 * zoom))
        self._paint_mode_pills()
        self._paint_rows()

    # --- persisted state -------------------------------------------------------

    def _save_state(self):
        self._state.update({
            "pins": self.pins,
            "history": self.history[-200:],
            "notes": self.notes,
            "constants": self.constants,
            "contexts": self.contexts,
            "context": self.context_name,
            "pin_groups": self.pin_groups,
            "inputs": self.saved_inputs,
            "rates": self.rates_cache,
            "last_mode": self.mode,
            "last_item": self.selection,
            "places": self.places,
            "geometry": self._geometry_string(),
            "zoomed": self.isMaximized(),
        })
        unitbox_state.save_state_dict(self._state)

    def _geometry_string(self):
        g = self.geometry()
        return f"{g.width()}x{g.height()}{g.x():+d}{g.y():+d}"

    def _restore_geometry(self):
        saved = self._state.get("geometry")
        if saved:
            # signed offsets need a real parse: a maximised window saves
            # e.g. "1739x907+-8+-8"
            match = re.fullmatch(r"(\d+)x(\d+)([+-]\d+)([+-]\d+)", saved)
            if match:
                width, height = int(match.group(1)), int(match.group(2))
                x, y = int(match.group(3)), int(match.group(4))
                # only restore if the saved position is on a current
                # screen (monitors come and go) — measured against
                # the virtual desktop, so a monitor left of or above
                # the primary (negative coordinates) still counts
                virtual = QGuiApplication.primaryScreen().virtualGeometry()
                vx, vy, vw, vh = (virtual.x(), virtual.y(),
                                  virtual.width(), virtual.height())
                if vx - 50 < x < vx + vw - 100 and \
                        vy - 50 < y < vy + vh - 60 and \
                        900 <= width <= 4000 and 600 <= height <= 4000:
                    self.setGeometry(x, y, width, height)
            if self._state.get("zoomed"):
                self.showMaximized()

    def closeEvent(self, event):
        # flush a pending debounced persist, or the last <900 ms of edits
        # (and their history entry) would be lost
        if self._persist_timer.isActive():
            self._persist_timer.stop()
        self._persist_now(self._pending_summary)
        super().closeEvent(event)

    def _flush_persist(self):
        """Run any debounced persist NOW, under the tool that scheduled
        it. Switching tools first would log the old tool's summary
        against the new tool's name and inputs."""
        if self._persist_timer.isActive():
            self._persist_timer.stop()
            self._persist_now(self._pending_summary)

    def _schedule_persist(self, summary=None):
        """Debounced: snapshot inputs, log to history, save state."""
        self._pending_summary = summary
        self._persist_timer.start(900)

    def _inputs_key(self):
        """Per-item memory key; pair conversions key per pair so each
        pair keeps its own inputs and switching pairs never reverts."""
        key = f"{self.mode}:{self.selection}"
        if self.mode == "Engineering" and \
                getattr(self, "category", None) == PAIR_CATEGORY:
            key += f":{self.pair_combo.currentText()}"
        return key

    def _persist_now(self, summary=None):
        self._pending_summary = None
        snapshot = self._snapshot_inputs()
        if snapshot is not None:
            self.saved_inputs[self._inputs_key()] = snapshot
        if summary:
            signature = (self.mode, self.selection,
                         json.dumps(snapshot, sort_keys=True, default=str),
                         summary)
            if signature != self._last_log_sig:
                self._last_log_sig = signature
                entry = {
                    "time": datetime.now().strftime("%d %b %H:%M"),
                    "ts": time.time(),
                    "mode": self.mode, "item": self.selection,
                    "summary": summary, "inputs": snapshot,
                }
                # coalesce rapid-fire edits to the same calculator: typing
                # one stat line shouldn't log a dozen history rows
                if self.history and \
                        self.history[-1].get("mode") == self.mode and \
                        self.history[-1].get("item") == self.selection and \
                        time.time() - self.history[-1].get("ts", 0) < 15:
                    self.history[-1] = entry
                else:
                    self.history.append(entry)
                self.history = self.history[-200:]
        self._save_state()

    # --- widget value accessors ------------------------------------------------

    @staticmethod
    def _fw_get(fw):
        if fw["kind"] == "choice":
            return fw["combo"].currentText()
        if fw["kind"] == "area":
            return fw["area"].toPlainText()
        return fw["edit"].text()

    @staticmethod
    def _fw_set(fw, text):
        if fw["kind"] == "choice":
            index = fw["combo"].findText(text)
            if index >= 0:
                fw["combo"].setCurrentIndex(index)
        elif fw["kind"] == "area":
            fw["area"].setPlainText(text)
        else:
            fw["edit"].setText(text)

    def _snapshot_inputs(self):
        try:
            if self.mode == "Money" and self.selection == CURRENCY_ITEM:
                return {"amount": self.cur_amount.text(),
                        "from": self.cur_from.currentText(),
                        "to": self.cur_to.currentText(),
                        "custom": self.cur_custom.text()}
            if self.mode == "Engineering":
                if self.category == PAIR_CATEGORY:
                    snap = {"pair": self.pair_combo.currentText()}
                    for i, entry in enumerate(self.entries):
                        snap[f"e{i}"] = entry.text()
                    return snap
                return {"value": self.value_entry.text(),
                        "from": self.from_combo.currentText(),
                        "to": self.to_combo.currentText()}
            snap = {}
            for fw in self.calc_widgets:
                snap[fw["field"]["label"]] = self._fw_get(fw)
            return snap
        except Exception:
            return None

    def _apply_snapshot(self, snapshot):
        if not snapshot:
            return
        try:
            if self.mode == "Money" and self.selection == CURRENCY_ITEM:
                self.cur_amount.setText(snapshot.get("amount", ""))
                for combo, name in ((self.cur_from, "from"),
                                    (self.cur_to, "to")):
                    index = combo.findText(snapshot.get(name, ""))
                    if index >= 0:
                        combo.setCurrentIndex(index)
                self.cur_custom.setText(snapshot.get("custom", ""))
                return
            if self.mode == "Engineering":
                if self.category == PAIR_CATEGORY:
                    pair = snapshot.get("pair")
                    if pair and pair != self.pair_combo.currentText():
                        index = self.pair_combo.findText(pair)
                        if index >= 0:
                            self.pair_combo.setCurrentIndex(index)
                            self.build_panel()
                    for i, entry in enumerate(self.entries):
                        raw = snapshot.get(f"e{i}")
                        if raw is not None:
                            entry.setText(raw)
                    return
                self.value_entry.setText(snapshot.get("value", ""))
                for combo, name in ((self.from_combo, "from"),
                                    (self.to_combo, "to")):
                    value = snapshot.get(name)
                    if value:
                        index = combo.findText(value)
                        if index >= 0:
                            combo.setCurrentIndex(index)
                return
            for fw in self.calc_widgets:
                raw = snapshot.get(fw["field"]["label"])
                if raw is None:
                    continue
                self._fw_set(fw, raw)
            # restored text doesn't fire change events, so sync slider
            # handles explicitly or they sit at the wrong value
            self._sync_all_sliders()
        except Exception:
            pass

    def _restore_inputs(self):
        self._apply_snapshot(self.saved_inputs.get(self._inputs_key()))

    def _sync_all_sliders(self):
        for fw in self.calc_widgets:
            if fw.get("slider") is not None and fw["kind"] == "number":
                self._sync_slider(fw)

    @staticmethod
    def _sync_slider(fw):
        slider = fw["slider"]
        try:
            value = float(fw["edit"].text())
        except (ValueError, TypeError):
            return
        lo = slider.property("_ub_lo")
        step = slider.property("_ub_step")
        if lo is None or not step:
            return
        index = int(round((value - lo) / step))
        index = max(slider.minimum(), min(slider.maximum(), index))
        slider.blockSignals(True)
        slider.setValue(index)
        slider.blockSignals(False)

    # --- layout ------------------------------------------------------------------

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(self._build_sidebar())
        main = QWidget()
        main_layout = QVBoxLayout(main)
        main_layout.setContentsMargins(18, 14, 18, 14)
        main_layout.setSpacing(0)
        root.addWidget(main, 1)
        self._build_main(main_layout)
        self._apply_stylesheet()

    def _build_sidebar(self):
        bar = QWidget()
        bar.setObjectName("sidebar")
        bar.setFixedWidth(264)
        layout = QVBoxLayout(bar)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        inner = QWidget()
        inner_layout = QVBoxLayout(inner)
        inner_layout.setContentsMargins(16, 16, 16, 0)
        inner_layout.setSpacing(0)
        title = QLabel("UnitBox")
        title.setStyleSheet("font-size: 22px; font-weight: bold;")
        inner_layout.addWidget(title)
        inner_layout.addSpacing(12)
        quick_btn = QPushButton("⌕  Search or calculate…   Ctrl+K")
        quick_btn.setObjectName("sidebtn")
        quick_btn.clicked.connect(self._open_quick)
        inner_layout.addWidget(quick_btn)
        inner_layout.addSpacing(8)
        scratch_btn = QPushButton("✎  Scratchpad   Ctrl+W")
        scratch_btn.setObjectName("sidebtn")
        scratch_btn.clicked.connect(self._open_scratchpad)
        inner_layout.addWidget(scratch_btn)
        inner_layout.addSpacing(12)
        # 3x3 mode pill grid: one click, each mode in its own colour
        pills = QWidget()
        grid = QGridLayout(pills)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(2)
        self.mode_pills = {}
        for index, mode_name in enumerate(MODES):
            pill = QPushButton(mode_name)
            pill.setObjectName("pill")
            pill.clicked.connect(lambda _=False, i=index: self._jump_mode(i))
            grid.addWidget(pill, index // 3, index % 3)
            self.mode_pills[mode_name] = pill
        inner_layout.addWidget(pills)
        layout.addWidget(inner)

        self.pins_area = QWidget()
        self.pins_layout = QVBoxLayout(self.pins_area)
        self.pins_layout.setContentsMargins(8, 0, 8, 0)
        self.pins_layout.setSpacing(0)
        layout.addWidget(self.pins_area)

        side_title_wrap = QWidget()
        st_layout = QVBoxLayout(side_title_wrap)
        st_layout.setContentsMargins(16, 12, 16, 0)
        self.side_title = QLabel("CONVERT")
        self.side_title.setObjectName("section")
        st_layout.addWidget(self.side_title)
        layout.addWidget(side_title_wrap)
        layout.addSpacing(8)

        self.rows_scroll = QScrollArea()
        self.rows_scroll.setWidgetResizable(True)
        self.rows_scroll.setFrameShape(QFrame.NoFrame)
        self.rows_scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarAlwaysOff)
        self.rows_host = QWidget()
        self.rows_layout = QVBoxLayout(self.rows_host)
        self.rows_layout.setContentsMargins(8, 0, 8, 0)
        self.rows_layout.setSpacing(0)
        self.rows_layout.addStretch(1)
        self.rows_scroll.setWidget(self.rows_host)
        layout.addWidget(self.rows_scroll, 1)
        self.row_buttons = {}

        footer = QWidget()
        footer.setObjectName("sidebarfooter")
        footer_layout = QVBoxLayout(footer)
        footer_layout.setContentsMargins(16, 12, 16, 14)
        footer_layout.setSpacing(5)
        settings_row = QHBoxLayout()
        settings_btn = QPushButton("⚙ Settings…")
        settings_btn.clicked.connect(self._open_settings)
        settings_row.addWidget(settings_btn, 1)
        presets_btn = QPushButton("Presets…")
        presets_btn.clicked.connect(self._open_presets)
        settings_row.addWidget(presets_btn)
        footer_layout.addLayout(settings_row)
        footer_layout.addSpacing(5)
        self.context_button = QPushButton("")
        self.context_button.setObjectName("ghost")
        self.context_button.clicked.connect(self._cycle_context)
        footer_layout.addWidget(self.context_button)
        self._refresh_context_button()
        self.footer_line1 = QLabel("")
        self.footer_line1.setObjectName("footer")
        footer_layout.addWidget(self.footer_line1)
        self.footer_line2 = QLabel("")
        self.footer_line2.setObjectName("footer")
        footer_layout.addWidget(self.footer_line2)
        layout.addWidget(footer)

        self.build_pins()
        self.build_rows()
        self.update_footer()
        return bar

    def _paint_mode_pills(self):
        pal = self._pal()
        for mode_name, pill in self.mode_pills.items():
            if mode_name == self.mode:
                accent, press = mode_accents(mode_name,
                                             self._resolved_theme())
                pill.setProperty("current", True)
                pill.setStyleSheet(
                    "QPushButton {"
                    f" background: {accent}; color: {on_accent(accent)};"
                    " font-weight: bold; border-radius: 12px;"
                    f" border: 1px solid {press}; padding: 6px 2px; }}"
                    "QPushButton:hover {"
                    f" background: {press}; }}")
            else:
                pill.setProperty("current", False)
                pill.setStyleSheet(
                    "QPushButton {"
                    f" background: {pal['CONTROL']}; color: {pal['TEXT']};"
                    " border-radius: 12px; padding: 6px 2px;"
                    f" border: 1px solid {pal['BORDER']}; }}"
                    "QPushButton:hover {"
                    f" background: {pal['HOVER']}; }}")

    def _row_plan(self):
        """Sidebar display plan: ("group", title) and ("item", name)
        pairs. Grouped tools sit under their MODE_GROUPS heading;
        anything not in a group (custom tools) is appended unheaded,
        so nothing in MODE_ITEMS can ever vanish from the sidebar."""
        items = MODE_ITEMS[self.mode]
        groups = MODE_GROUPS.get(self.mode)
        if not groups:
            return [("item", name) for name in items]
        plan, seen = [], set()
        for title, names in groups:
            present = [n for n in names if n in items and n not in seen]
            if not present:
                continue
            plan.append(("group", title))
            for name in present:
                plan.append(("item", name))
                seen.add(name)
        for name in items:
            if name not in seen:
                plan.append(("item", name))
        return plan

    def build_rows(self):
        # clear everything above the trailing stretch
        while self.rows_layout.count() > 1:
            item = self.rows_layout.takeAt(0)
            if item.widget():
                _discard(item.widget())
        self.row_buttons = {}
        for kind, value in self._row_plan():
            if kind == "group":
                label = QLabel(value.upper())
                label.setObjectName("group")
                label.setContentsMargins(10, 15, 0, 4)
                self.rows_layout.insertWidget(
                    self.rows_layout.count() - 1, label)
                continue
            button = QPushButton(value.replace("&", "&&"))
            button.setObjectName("toolrow")
            button.clicked.connect(
                lambda _=False, n=value: self.select_item(n))
            self.rows_layout.insertWidget(
                self.rows_layout.count() - 1, button)
            self.row_buttons[value] = button
        self._paint_rows()

    def _paint_rows(self):
        for name, button in getattr(self, "row_buttons", {}).items():
            button.setProperty("current", name == self.selection)
            button.style().unpolish(button)
            button.style().polish(button)

    def build_pins(self):
        while self.pins_layout.count():
            item = self.pins_layout.takeAt(0)
            if item.widget():
                _discard(item.widget())
        self.pins_area.setVisible(bool(self.pins))
        if not self.pins:
            return
        heading = QLabel("PINNED")
        heading.setObjectName("section")
        heading.setContentsMargins(8, 14, 0, 4)
        self.pins_layout.addWidget(heading)
        # pin groups: a filter row above the list once any pin
        # carries a group (right-click a pin to assign one)
        groups = sorted({g for g in self.pin_groups.values() if g})
        visible = self.pins
        if groups:
            if self.pin_group_filter and \
                    self.pin_group_filter not in groups:
                self.pin_group_filter = ""
            filter_row = QWidget()
            row_layout = QHBoxLayout(filter_row)
            row_layout.setContentsMargins(8, 0, 8, 4)
            row_layout.setSpacing(4)
            for name in ["All"] + groups:
                btn = QPushButton(name.replace("&", "&&"))
                btn.setObjectName("pill")
                if (name == "All" and not self.pin_group_filter) or \
                        name == self.pin_group_filter:
                    btn.setStyleSheet(
                        f"background: {self.accent};"
                        f" color: {on_accent(self.accent)};"
                        " border-radius: 12px; font-weight: bold;")
                btn.clicked.connect(
                    lambda _=False, n=name: self._set_pin_group_filter(n))
                row_layout.addWidget(btn)
            row_layout.addStretch(1)
            self.pins_layout.addWidget(filter_row)
            if self.pin_group_filter:
                visible = [p for p in self.pins
                           if self.pin_groups.get(p) ==
                           self.pin_group_filter]
                if not visible:
                    visible = self.pins
        for pin in visible:
            mode, _, item = pin.partition(":")
            button = QPushButton(
                f"★  {item}  ·  {mode}".replace("&", "&&"))
            button.setObjectName("pinrow")
            button.clicked.connect(
                lambda _=False, m=mode, i=item: self._jump_to(m, i))
            button.setContextMenuPolicy(Qt.CustomContextMenu)
            button.customContextMenuRequested.connect(
                lambda pos, p=pin, b=button: self._pin_menu(pos, p, b))
            self.pins_layout.addWidget(button)

    def _set_pin_group_filter(self, value):
        self.pin_group_filter = "" if value == "All" else value
        self.build_pins()

    def _set_pin_group(self, pin, group):
        if group:
            self.pin_groups[pin] = group
        else:
            self.pin_groups.pop(pin, None)
        self.build_pins()
        self._save_state()

    def _pin_menu(self, pos, pin, button):
        menu = QMenu(self)
        menu.addAction("Unpin", lambda: self._unpin(pin))
        menu.addAction("Move up", lambda: self._move_pin(pin, -1))
        menu.addAction("Move down", lambda: self._move_pin(pin, 1))
        menu.addSeparator()
        groups_menu = menu.addMenu("Group")
        current = self.pin_groups.get(pin, "")
        groups_menu.addAction(
            ("✓ " if not current else "") + "No group",
            lambda: self._set_pin_group(pin, ""))
        for name in sorted({g for g in self.pin_groups.values() if g}):
            groups_menu.addAction(
                ("✓ " if name == current else "") + name,
                lambda n=name: self._set_pin_group(pin, n))
        groups_menu.addAction(
            "New group…", lambda: self._new_pin_group(pin))
        menu.exec(button.mapToGlobal(pos))

    def _unpin(self, pin):
        if pin in self.pins:
            self.pins.remove(pin)
        self.pin_groups.pop(pin, None)
        self.build_pins()
        self._refresh_pin_button()
        self._save_state()

    def _move_pin(self, pin, delta):
        index = self.pins.index(pin)
        other = index + delta
        if 0 <= other < len(self.pins):
            self.pins[index], self.pins[other] = \
                self.pins[other], self.pins[index]
            self.build_pins()
            self._save_state()

    def _new_pin_group(self, pin):
        from PySide6.QtWidgets import QInputDialog
        existing = sorted({g for g in self.pin_groups.values() if g})
        name, ok = QInputDialog.getText(self, "New pin group",
                                        "Group name")
        if not ok:
            return
        name = name.strip()
        if not name:
            self.note_label.setText("Give the group a name first.")
            return
        if name not in existing and len(existing) >= 4:
            self.note_label.setText(
                "Four groups is the cap — the sidebar stays uncluttered.")
            return
        self._set_pin_group(pin, name)

    def _toggle_pin(self):
        key = f"{self.mode}:{self.selection}"
        if key in self.pins:
            self.pins.remove(key)
            self.pin_groups.pop(key, None)
        else:
            self.pins.append(key)
        self.build_pins()
        self._refresh_pin_button()
        self._save_state()

    def _refresh_pin_button(self):
        pinned = f"{self.mode}:{self.selection}" in self.pins
        self.pin_button.setText("★ Pinned" if pinned else "☆ Pin")

    def update_footer(self):
        if self.mode == "Engineering":
            total = sum(len(u) for u in UNITS.values()) + \
                len(TEMPERATURE_UNITS)
            self.footer_line1.setText(
                f"{total} units · {len(CATEGORIES)} categories")
            self.footer_line2.setText("Exact SI conversion factors")
        else:
            self.footer_line1.setText(MODE_FOOTERS[self.mode])
            self.footer_line2.setText(MODE_FOOTER_SUB.get(self.mode, ""))

    def _refresh_context_button(self):
        if self.context_name:
            self.context_button.setText(
                f"⌂  {self.context_name}  ·  switch")
        else:
            self.context_button.setText("⌂  Home context: off  ·  switch")

    def _cycle_context(self):
        """Cycle the home context: off → each defined context → off.
        Only constant resolution changes (expressions re-evaluate on
        the current tool) — fields already typed are never rewritten."""
        options = [""] + sorted(self.contexts)
        try:
            index = options.index(self.context_name)
        except ValueError:
            index = -1
        self.context_name = options[(index + 1) % len(options)]
        self._save_state()
        self._refresh_context_button()
        self.update_result()


    # --- main area -------------------------------------------------------------

    def _build_main(self, layout):
        header = QHBoxLayout()
        header.setContentsMargins(0, 2, 0, 0)
        self.tool_title = QLabel("")
        self.tool_title.setObjectName("tooltitle")
        header.addWidget(self.tool_title)
        self.mode_pill = QLabel("")
        self.mode_pill.setObjectName("modepill")
        header.addWidget(self.mode_pill)
        header.addStretch(1)
        for text, command in (("Reset", self.reset_current),
                              ("Snapshot", self._take_snapshot),
                              ("Chain →", self._open_chain)):
            btn = QPushButton(text)
            btn.clicked.connect(command)
            header.addWidget(btn)
        self.pin_button = QPushButton("☆ Pin")
        self.pin_button.clicked.connect(self._toggle_pin)
        header.addWidget(self.pin_button)
        layout.addLayout(header)

        self.about_label = QLabel("")
        self.about_label.setObjectName("about")
        self.about_label.setWordWrap(True)
        layout.addWidget(self.about_label)
        layout.addSpacing(8)

        # first-run welcome strip (dismissible, shown once)
        self.welcome_frame = QFrame()
        self.welcome_frame.setObjectName("card")
        welcome_layout = QHBoxLayout(self.welcome_frame)
        welcome_layout.setContentsMargins(12, 8, 10, 8)
        welcome_text = (
            "New here? Press Ctrl+K and type things like “75 kg in lb” or "
            "“1200 gbp to usd”. Fields accept maths (150*1.2), breakdown "
            "rows click-to-copy, and My Profile (in Settings) prefills "
            "your Body tools.")
        welcome_label = QLabel(welcome_text)
        welcome_label.setObjectName("about")
        welcome_label.setWordWrap(True)
        welcome_layout.addWidget(welcome_label, 1)
        got_it = QPushButton("Got it")
        got_it.clicked.connect(self._dismiss_welcome)
        welcome_layout.addWidget(got_it)
        self.welcome_frame.setVisible(not self._state.get("welcomed"))
        layout.addWidget(self.welcome_frame)
        if self.welcome_frame.isVisible():
            layout.addSpacing(10)

        # scrollable workspace: tall forms and forced Details never clip
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        workspace = QWidget()
        ws = QVBoxLayout(workspace)
        ws.setContentsMargins(0, 0, 6, 0)
        ws.setSpacing(0)

        # the content column: forms and cards stop stretching at a
        # readable width instead of spanning a maximised window
        self.content_col = QWidget()
        self.content_col.setMaximumWidth(
            int(1060 * float(self._state.get("zoom", 1.0))))
        cl = QVBoxLayout(self.content_col)
        cl.setContentsMargins(0, 0, 0, 0)
        cl.setSpacing(0)
        ws.addWidget(self.content_col, 0, Qt.AlignLeft)

        self.panel = QWidget()
        self.panel.setObjectName("card")
        self.panel_layout = QGridLayout(self.panel)
        self.panel_layout.setContentsMargins(18, 14, 18, 14)
        self.panel_layout.setHorizontalSpacing(16)
        self.panel_layout.setVerticalSpacing(10)
        cl.addWidget(self.panel)

        cl.addSpacing(18)
        result_title = QLabel("RESULT")
        result_title.setObjectName("section")
        cl.addWidget(result_title)
        cl.addSpacing(7)
        self.result_frame = QFrame()
        self.result_frame.setObjectName("resultcard")
        result_layout = QVBoxLayout(self.result_frame)
        result_layout.setContentsMargins(18, 14, 18, 12)
        result_layout.setSpacing(6)
        readout_row = QHBoxLayout()
        readout_row.addStretch(1)
        self.readout = QLabel("—")
        self.readout.setObjectName("readout")
        readout_row.addWidget(self.readout)
        self.readout_unit_label = QLabel("")
        self.readout_unit_label.setObjectName("readoutunit")
        readout_row.addWidget(self.readout_unit_label)
        result_layout.addLayout(readout_row)
        self.note_label = QLabel("")
        self.note_label.setObjectName("note")
        self.note_label.setWordWrap(True)
        result_layout.addWidget(self.note_label)
        cl.addWidget(self.result_frame)

        self.compare_label = QLabel("")
        self.compare_label.setObjectName("about")
        self.compare_label.setVisible(False)
        self.compare_label.mousePressEvent = \
            lambda _e: self._clear_compare()
        cl.addWidget(self.compare_label)

        self.disclosure_button = QPushButton("")
        self.disclosure_button.setObjectName("ghost")
        self.disclosure_button.clicked.connect(self._show_details)
        self.disclosure_button.setVisible(False)
        cl.addWidget(self.disclosure_button)

        cl.addSpacing(16)
        self.table_title = QLabel("BREAKDOWN")
        self.table_title.setObjectName("section")
        self.table_title.setVisible(False)
        cl.addWidget(self.table_title)
        cl.addSpacing(7)
        self.table_panel = QFrame()
        self.table_panel.setObjectName("card")
        table_layout = QHBoxLayout(self.table_panel)
        table_layout.setContentsMargins(10, 6, 10, 6)
        table_layout.setSpacing(18)
        self.table_cols = []
        for _ in range(2):
            col = QWidget()
            col_layout = QVBoxLayout(col)
            col_layout.setContentsMargins(0, 0, 0, 0)
            col_layout.setSpacing(0)
            col_layout.addStretch(1)
            table_layout.addWidget(col, 1)
            self.table_cols.append(col_layout)
        self.table_panel.setVisible(False)
        cl.addWidget(self.table_panel)
        self.table_labels = []

        cl.addSpacing(16)
        self.chart_title = QLabel("CHART")
        self.chart_title.setObjectName("section")
        self.chart_title.setVisible(False)
        cl.addWidget(self.chart_title)
        cl.addSpacing(7)
        self.chart_frame = QFrame()
        self.chart_frame.setObjectName("card")
        self.chart_frame.setFixedHeight(208)
        chart_layout = QVBoxLayout(self.chart_frame)
        chart_layout.setContentsMargins(6, 6, 6, 6)
        self.chart_canvas = None  # built lazily on first chart
        self.chart_placeholder = QLabel(
            "Charts appear here when a tool provides one.")
        self.chart_placeholder.setObjectName("note")
        chart_layout.addWidget(self.chart_placeholder)
        self.chart_frame.setVisible(False)
        cl.addWidget(self.chart_frame)
        ws.addStretch(1)
        self.scroll.setWidget(workspace)
        layout.addWidget(self.scroll, 1)

        # a second, quieter row above the main controls: context tools
        controls2 = QHBoxLayout()
        controls2.setContentsMargins(0, 10, 0, 0)
        history_btn = QPushButton("History")
        history_btn.clicked.connect(self._open_history)
        controls2.addWidget(history_btn)
        self.batch_button = QPushButton("Batch…")
        self.batch_button.clicked.connect(self._open_batch)
        controls2.addWidget(self.batch_button)
        self.schedule_button = QPushButton("Schedule")
        self.schedule_button.clicked.connect(self._open_schedule)
        self.schedule_button.setVisible(False)
        controls2.addWidget(self.schedule_button)
        self.save_chart_button = QPushButton("Save Chart")
        self.save_chart_button.clicked.connect(self._save_chart_dialog)
        self.save_chart_button.setVisible(False)
        controls2.addWidget(self.save_chart_button)
        controls2.addStretch(1)
        layout.addLayout(controls2)

        # controls bar (stays at the bottom)
        controls = QHBoxLayout()
        controls.setContentsMargins(0, 12, 0, 0)
        controls.addWidget(QLabel("Decimal places"))
        minus = QPushButton("−")
        minus.setFixedWidth(34)
        minus.clicked.connect(lambda: self.change_places(-1))
        controls.addWidget(minus)
        self.places_label = QLabel(str(self.places))
        self.places_label.setFixedWidth(18)
        self.places_label.setAlignment(Qt.AlignCenter)
        controls.addWidget(self.places_label)
        plus = QPushButton("+")
        plus.setFixedWidth(34)
        plus.clicked.connect(lambda: self.change_places(1))
        controls.addWidget(plus)
        self.format_button = QPushButton(
            f"Format: {self._format_label()}")
        self.format_button.clicked.connect(self._cycle_format)
        controls.addWidget(self.format_button)
        self.details_button = QPushButton(
            f"Details: {self._state.get('details', 'auto').capitalize()}")
        self.details_button.clicked.connect(self._cycle_details)
        controls.addWidget(self.details_button)
        controls.addStretch(1)
        self.copy_all_button = QPushButton("Copy All")
        self.copy_all_button.clicked.connect(self.copy_all)
        controls.addWidget(self.copy_all_button)
        self.copy_button = QPushButton("Copy Result")
        self.copy_button.setObjectName("accent")
        self.copy_button.clicked.connect(self.copy_result)
        controls.addWidget(self.copy_button)
        layout.addLayout(controls)

    def _dismiss_welcome(self):
        self._state["welcomed"] = True
        self._save_state()
        self.welcome_frame.setVisible(False)

    # --- mode / selection ---------------------------------------------------------

    def switch_mode(self, mode=None):
        self._flush_persist()
        if mode is not None:
            self.mode = mode
        self.accent, self.accent_press = mode_accents(
            self.mode, self._resolved_theme())
        self.selection = MODE_ITEMS[self.mode][0]
        if self.mode == "Engineering":
            self.category = self.selection
        self.side_title.setText(
            "CONVERT" if self.mode == "Engineering" else "CALCULATORS")
        self.build_rows()
        self.update_footer()
        self._apply_stylesheet()
        self.build_panel()
        self.update_result()

    def select_item(self, name):
        self._flush_persist()
        self.selection = name
        if self.mode == "Engineering":
            self.category = name
        self._paint_rows()
        self.build_panel()
        self.update_result()

    def _jump_mode(self, index):
        self.switch_mode(MODES[index])

    def _jump_to(self, mode, item):
        if mode != self.mode:
            self.switch_mode(mode)
        if item != self.selection:
            self.select_item(item)
        else:
            self.update_result()

    # --- panels -------------------------------------------------------------------

    def _clear_panel(self):
        while self.panel_layout.count():
            item = self.panel_layout.takeAt(0)
            if item.widget():
                _discard(item.widget())
        for column in range(6):
            self.panel_layout.setColumnStretch(column, 0)

    def build_panel(self):
        self._clear_panel()
        self.entries = []
        self.calc_widgets = []
        self._dynamic_names = None
        if self.mode == "Engineering":
            self._build_eng_controls()
            self.about_label.setText(ENG_ABOUT[self.category])
        elif self.mode == "Money" and self.selection == CURRENCY_ITEM:
            self._build_currency_panel()
            self.about_label.setText(
                "Live exchange rates, cached so it still works offline "
                "— or type your own rate.")
        else:
            self._build_calc_panel()
            spec = MODE_BOOKS[self.mode][self.selection]
            self.about_label.setText(spec.get("about", ""))
        self._add_note_row()
        # batch runs don't apply to the live currency panel
        self.batch_button.setVisible(
            not (self.mode == "Money" and self.selection == CURRENCY_ITEM))
        self._rebuild_table_rows()
        self._sync_table_visibility()
        self._restore_inputs()
        self._apply_profile()
        self._refresh_pin_button()
        # header + context tools follow the active tool
        self.tool_title.setText(self.selection)
        self.mode_pill.setText(self.mode)
        self.mode_pill.setStyleSheet(
            f"background: {self.accent}; color: {on_accent(self.accent)};"
            " border-radius: 11px; padding: 4px 11px; font-weight: bold;")
        self.schedule_button.setVisible(self.selection in (
            "Mortgage", "Loan Payment", "Compound Interest"))
        # a new tool starts at the top of the workspace
        self.scroll.verticalScrollBar().setValue(0)

    def _label_cell(self, row, colbase, text):
        label = QLabel(text)
        label.setObjectName("fieldlabel")
        label.setWordWrap(True)
        label.setFixedWidth(212)
        self.panel_layout.addWidget(label, row, colbase,
                                    Qt.AlignVCenter)
        self.panel_layout.setColumnStretch(colbase + 1, 1)

    def _entry_row(self, row, label_text, default="", colbase=0,
                   placeholder=None):
        self._label_cell(row, colbase, label_text)
        entry = QLineEdit()
        if default:
            entry.setText(str(default))
        if placeholder:
            entry.setPlaceholderText(placeholder)
        entry.textChanged.connect(lambda _t: self.update_result())
        self.panel_layout.addWidget(entry, row, colbase + 1)
        return entry

    def _picker_row(self, row, label_text, options, default_index=0,
                    colbase=0):
        self._label_cell(row, colbase, label_text)
        combo = QComboBox()
        combo.addItems(list(options))
        if 0 <= default_index < len(options):
            combo.setCurrentIndex(default_index)
        combo.currentIndexChanged.connect(lambda _i: self.update_result())
        self.panel_layout.addWidget(combo, row, colbase + 1)
        return combo

    def _build_eng_controls(self):
        category = self.category
        if category == PAIR_CATEGORY:
            self.pair_combo = self._picker_row(
                0, "Conversion", list(PAIRS),
                default_index=list(PAIRS).index(
                    getattr(self, "_pair_current", list(PAIRS)[0])))
            self._pair_current = self.pair_combo.currentText()
            self.pair_combo.currentIndexChanged.connect(
                lambda _i: self._pair_changed())
            kind = PAIRS[self.pair_combo.currentText()][1]
            labels = {"pair_m_to_ftin": ["Metres"],
                      "pair_ftin_to_m": ["Feet", "Inches"],
                      "pair_kg_to_stlb": ["Kilograms"],
                      "pair_stlb_to_kg": ["Stone", "Pounds"]}[kind]
            for i, label in enumerate(labels):
                self.entries.append(self._entry_row(i + 1, label))
            return
        self.value_entry = self._entry_row(0, "Value")
        self.entries.append(self.value_entry)
        if category == "Temperature":
            options = list(TEMPERATURE_UNITS)
        else:
            options = list(UNITS[category])
        from_index, to_index = 0, 1 if len(options) > 1 else 0
        # imperial-first preference, until the user picks their own units
        if self._state.get("units_pref") == "Imperial" and \
                category in IMPERIAL_FIRST and \
                f"Engineering:{category}" not in self.saved_inputs:
            first, second = IMPERIAL_FIRST[category]
            if first in options and second in options:
                from_index = options.index(first)
                to_index = options.index(second)
        self.from_combo = self._picker_row(1, "From", options,
                                           default_index=from_index)
        self.to_combo = self._picker_row(2, "To", options,
                                         default_index=to_index)
        swap = QPushButton("Swap ⇅")
        swap.clicked.connect(self.swap_units)
        self.panel_layout.addWidget(swap, 3, 1, Qt.AlignLeft)

    def _pair_changed(self):
        self._pair_current = self.pair_combo.currentText()
        self.build_panel()
        self.update_result()

    def _build_calc_panel(self):
        spec = MODE_BOOKS[self.mode][self.selection]
        fields = spec["fields"]
        # wide windows lay short forms out in two columns
        two_col = self._wide and len(fields) >= 4 and \
            all(field["type"] != "area" for field in fields)
        row = 0
        for i, field in enumerate(fields):
            if two_col:
                place_row, colbase = divmod(i, 2)
                colbase = colbase * 2
            else:
                place_row, colbase = row, 0
                row += 1
            if field["type"] == "choice":
                combo = self._picker_row(
                    place_row, field["label"], field["options"],
                    default_index=field["options"].index(field["default"]),
                    colbase=colbase)
                self.calc_widgets.append(
                    {"field": field, "kind": "choice", "combo": combo})
            elif field["type"] == "date":
                default = field["default"]
                if default == "today":
                    default = date.today().isoformat()
                entry = self._entry_row(
                    place_row, field["label"], default, colbase=colbase,
                    placeholder="YYYY-MM-DD")
                self.calc_widgets.append(
                    {"field": field, "kind": "date", "edit": entry})
                self.entries.append(entry)
            elif field["type"] == "area":
                label = QLabel(field["label"])
                label.setObjectName("fieldlabel")
                label.setWordWrap(True)
                label.setFixedWidth(212)
                label.setAlignment(Qt.AlignTop)
                self.panel_layout.addWidget(label, place_row, colbase)
                box = QPlainTextEdit()
                box.setFixedHeight(118)
                if field["default"]:
                    box.setPlainText(field["default"])
                box.textChanged.connect(lambda: self.update_result())
                self.panel_layout.addWidget(box, place_row, colbase + 1)
                self.panel_layout.setColumnStretch(colbase + 1, 1)
                self.calc_widgets.append(
                    {"field": field, "kind": "area", "area": box})
            else:
                label = field["label"] + \
                    (" (optional)" if field["optional"] else "")
                if field["type"] == "text" and field["label"] in (
                        "Numbers", "Resistances (Ω)"):
                    label += " — comma-separated"
                slider_range = SLIDERS.get((self.selection, field["label"]))
                if slider_range is None:
                    entry = self._entry_row(
                        place_row, label, field["default"], colbase=colbase,
                        placeholder=FIELD_PLACEHOLDERS.get(field["label"]))
                    self.calc_widgets.append(
                        {"field": field, "kind": field["type"],
                         "edit": entry, "slider": None})
                else:
                    entry, slider = self._entry_with_slider(
                        place_row, label, field, slider_range,
                        colbase=colbase)
                    self.calc_widgets.append(
                        {"field": field, "kind": field["type"],
                         "edit": entry, "slider": slider})
                self.entries.append(entry)
        # inline helpers: Today for date tools, Now for the timestamp
        helper = None
        if self.selection == "Unix Timestamp":
            helper = ("Now", self._fill_now)
        elif self.mode == "Date":
            helper = ("Today", self._fill_today)
        if helper is not None:
            rows_used = (len(fields) + 1) // 2 if two_col else row
            btn = QPushButton(helper[0])
            btn.clicked.connect(helper[1])
            self.panel_layout.addWidget(btn, rows_used, 1, Qt.AlignLeft)
        # focus the main text box on area tools, else the first entry
        area_fw = next((fw for fw in self.calc_widgets
                        if fw["kind"] == "area"), None)
        if area_fw is not None:
            area_fw["area"].setFocus()
        elif self.entries:
            self.entries[0].setFocus()

    def _entry_with_slider(self, row, label_text, field, slider_range,
                           colbase=0):
        """An entry with a what-if slider underneath it in the same cell."""
        self._label_cell(row, colbase, label_text)
        cell = QWidget()
        cell_layout = QVBoxLayout(cell)
        cell_layout.setContentsMargins(0, 0, 0, 0)
        cell_layout.setSpacing(4)
        entry = QLineEdit()
        if field["default"]:
            entry.setText(str(field["default"]))
        entry.textChanged.connect(lambda _t: self.update_result())
        cell_layout.addWidget(entry)
        lo, hi = slider_range[0], slider_range[1]
        step = slider_range[2] if len(slider_range) > 2 else None
        slider = QSlider(Qt.Horizontal)
        slider.setMinimum(0)
        steps = int(round((hi - lo) / step)) if step else 200
        slider.setMaximum(max(1, steps))
        slider.setProperty("_ub_lo", lo)
        slider.setProperty("_ub_step",
                           step if step else (hi - lo) / steps)
        slider.valueChanged.connect(
            lambda v, e=entry, s=slider: self._slider_moved(e, s, v))
        cell_layout.addWidget(slider)
        self.panel_layout.addWidget(cell, row, colbase + 1)
        fw_slider = {"edit": entry, "slider": slider}
        try:
            start = float(field["default"] or lo)
        except (ValueError, TypeError):
            start = lo
        step_now = slider.property("_ub_step")
        if step_now:
            index = int(round((start - lo) / step_now))
            slider.setValue(max(slider.minimum(),
                                min(slider.maximum(), index)))
        entry.textChanged.connect(
            lambda _t, fw=fw_slider: self._sync_slider(fw))
        return entry, slider

    def _slider_moved(self, entry, slider, raw_value):
        lo = slider.property("_ub_lo")
        step = slider.property("_ub_step")
        value = lo + raw_value * step
        entry.setText(f"{value:.0f}" if step and step >= 1
                      else f"{value:g}")
        self.update_result()

    def _fill_today(self):
        today = date.today().isoformat()
        for fw in self.calc_widgets:
            if fw["kind"] == "date":
                fw["edit"].setText(today)
        self.update_result()

    def _fill_now(self):
        for fw in self.calc_widgets:
            if fw["kind"] == "text":
                fw["edit"].setText(str(int(time.time())))
                break
        self.update_result()

    # --- per-tool personal notes -------------------------------------------------

    def _add_note_row(self):
        """A one-line 'My note…' entry at the foot of every panel,
        saved per mode:item in the state file."""
        key = f"{self.mode}:{self.selection}"
        label = QLabel("My note")
        label.setObjectName("note")
        label.setFixedWidth(212)
        entry = QLineEdit()
        entry.setPlaceholderText("My note for this tool…")
        existing = self.notes.get(key)
        if existing:
            entry.setText(existing)
        entry.textChanged.connect(lambda _t: self._note_changed(key, entry))
        # place below every form row
        row = self.panel_layout.rowCount()
        self.panel_layout.addWidget(label, row, 0, Qt.AlignVCenter)
        self.panel_layout.addWidget(entry, row, 1)
        self.panel_layout.setColumnStretch(1, 1)

    def _note_changed(self, key, entry):
        text = entry.text().strip()
        if text:
            self.notes[key] = text
        else:
            self.notes.pop(key, None)
        self._note_timer.start(800)


    # --- formatting ----------------------------------------------------------------

    def _fmt(self, value):
        mode = getattr(self, "fmt_mode", "fixed")
        if mode == "sci":
            return f"{value:.{self.places}e}"
        if mode == "si":
            return self._fmt_si(value)
        return f"{value:.{self.places}f}"

    def _fmt_si(self, value):
        """Engineering notation: 1234567 -> '1.235 M', 0.00045 -> '450 µ'."""
        import math
        if value == 0:
            return "0"
        prefixes = {12: "T", 9: "G", 6: "M", 3: "k", 0: "",
                    -3: "m", -6: "µ", -9: "n", -12: "p"}
        exponent = int(math.floor(math.log10(abs(value)) / 3) * 3)
        exponent = max(-12, min(12, exponent))
        scaled = value / 10 ** exponent
        digits = len(str(int(abs(scaled)))) if abs(scaled) >= 1 else 1
        decimals = max(0, self.places - digits)
        text = f"{scaled:.{decimals}f}"
        if decimals:
            text = text.rstrip("0").rstrip(".")
        return f"{text} {prefixes[exponent]}" if prefixes[exponent] \
            else text

    def _format_label(self):
        return {"fixed": "Fixed", "sci": "Sci", "si": "SI"}.get(
            getattr(self, "fmt_mode", "fixed"), "Fixed")

    def _cycle_format(self):
        order = ["fixed", "sci", "si"]
        current = getattr(self, "fmt_mode", "fixed")
        self.fmt_mode = order[(order.index(current) + 1) % 3]
        self._state["fmt_mode"] = self.fmt_mode
        self._save_state()
        self.format_button.setText(f"Format: {self._format_label()}")
        self.update_result()

    def _set_readout(self, text):
        """Set the headline, shrinking the font when the text is long
        so results like plate combinations never clip the card."""
        self.readout.setText(text)
        base = getattr(self, "_readout_base", 42)
        zoom = float(self._state.get("zoom", 1.0))
        length = len(text or "")
        size = base if length <= 14 else max(19, int(base * 14 / length))
        self.readout.setStyleSheet(f"font-size: {int(size * zoom)}px;")

    def _set_invalid(self, edit, bad):
        edit.setProperty("invalid", bool(bad))
        edit.style().unpolish(edit)
        edit.style().polish(edit)

    # --- value parsing ---------------------------------------------------------------

    def _constants_map(self):
        """My Constants as {name: float} for expression evaluation,
        with the active home context's overrides applied on top.
        Malformed entries are skipped, never fatal."""
        out = {}
        for name, entry in (self.constants or {}).items():
            try:
                out[name] = float(entry.get("value"))
            except (AttributeError, TypeError, ValueError):
                continue
        for name, value in (self.contexts or {}).get(
                self.context_name or "", {}).items():
            try:
                out[name] = float(value)
            except (TypeError, ValueError):
                continue
        return out

    def _num_or_expr(self, raw):
        """Parse a number — or a small expression like 150*1.2 or 500/2,
        evaluated with the quick bar's bounded evaluator. My Constants
        names (staff_disc, petg_nozzle…) resolve here too."""
        import math
        raw = (raw or "").strip()
        if not raw:
            return None
        try:
            value = float(raw)
            # float() accepts "inf" and "nan" — neither is a usable
            # input, and both poison downstream maths and charts
            return value if math.isfinite(value) else None
        except ValueError:
            pass
        constants = self._constants_map()
        if constants and re.fullmatch(r"[A-Za-z_]\w*", raw):
            return constants.get(raw)
        if re.fullmatch(r"[\d\s.+\-*/%()^A-Za-z_]+", raw) and \
                any(op in raw for op in "+-*/%^"):
            try:
                value = float(eval_arith(
                    ast.parse(raw.replace("^", "**"), mode="eval"),
                    constants))
                return value if math.isfinite(value) else None
            except Exception:
                return None
        return None

    def _unit_aliases(self):
        return unit_aliases()

    def _unit_aware_value(self, field, raw):
        """Resolve '<number> <unit>' against the unit named in the
        field's label — '(kPa)', '(kg)', '(°C)'. Only fires when the
        pasted unit and the label unit resolve unambiguously to the
        same category and differ from each other; anything else
        returns None and the input is treated as before."""
        match = re.fullmatch(r"(-?\d+(?:\.\d+)?)\s*([a-zA-Z°µ][a-zA-Z°µ /]*)",
                             (raw or "").strip())
        if not match:
            return None
        label_match = re.search(r"\(([^()]*)\)\s*$", field["label"])
        if not label_match:
            return None
        aliases = self._unit_aliases()
        source = aliases.get(match.group(2).strip().lower())
        target = aliases.get(
            label_match.group(1).strip().lower().replace("°", ""))
        if not source or not target or source[0] != target[0] \
                or source[1] == target[1]:
            return None
        try:
            if source[0] == "Temperature":
                return convert_temperature(float(match.group(1)),
                                           source[1], target[1])
            return convert(float(match.group(1)), source[0], source[1],
                           target[1])
        except (ValueError, KeyError):
            return None

    def _collect_values(self):
        """Current panel inputs as a compute-ready values dict, plus a
        validity flag — the same reading _update_calc does, factored
        out so Batch mode can reuse it."""
        values = {}
        valid = True
        for fw in self.calc_widgets:
            field = fw["field"]
            if fw["kind"] == "choice":
                values[field["label"]] = fw["combo"].currentText()
            elif fw["kind"] == "date":
                raw = fw["edit"].text().strip()
                try:
                    values[field["label"]] = date.fromisoformat(raw)
                except ValueError:
                    values[field["label"]] = None
                    if not field["optional"]:
                        valid = False
            elif fw["kind"] == "text":
                values[field["label"]] = fw["edit"].text().strip()
                if not values[field["label"]] and not field["optional"]:
                    valid = False
            elif fw["kind"] == "area":
                values[field["label"]] = fw["area"].toPlainText().strip()
                if not values[field["label"]] and not field["optional"]:
                    valid = False
            else:
                raw = fw["edit"].text()
                if raw == "":
                    values[field["label"]] = None
                    if not field["optional"]:
                        valid = False
                else:
                    values[field["label"]] = self._num_or_expr(raw)
                    if values[field["label"]] is None:
                        # unit-aware paste: "12.5 bar" typed or pasted
                        # into a "(kPa)" field converts instead of
                        # failing — the field is rewritten with the
                        # converted value so what you see is what
                        # was used
                        converted = self._unit_aware_value(field, raw)
                        if converted is not None:
                            values[field["label"]] = converted
                            fw["edit"].setText(f"{converted:g}")
                        else:
                            valid = False
        return values, valid

    def _current_values(self):
        values = {}
        for fw in self.calc_widgets:
            field = fw["field"]
            if fw["kind"] == "choice":
                values[field["label"]] = fw["combo"].currentText()
            elif fw["kind"] in ("text", "area"):
                values[field["label"]] = self._fw_get(fw).strip()
            elif fw["kind"] == "date":
                try:
                    values[field["label"]] = date.fromisoformat(
                        fw["edit"].text().strip())
                except ValueError:
                    values[field["label"]] = None
            else:
                values[field["label"]] = self._num_or_expr(
                    fw["edit"].text())
        return values

    # --- results ------------------------------------------------------------------

    def update_result(self):
        if self.mode == "Engineering":
            self._update_engineering()
        elif self.mode == "Money" and self.selection == CURRENCY_ITEM:
            self._update_currency()
        else:
            self._update_calc()
        self._update_compare()

    def _update_engineering(self):
        values = [self._num_or_expr(entry.text())
                  for entry in self.entries]
        for entry, value in zip(self.entries, values):
            bad = value is None and entry.text().strip() != ""
            self._set_invalid(entry, bad)
        if not values or any(v is None for v in values):
            self._set_readout("—")
            self.readout_unit_label.setText("")
            self.note_label.setText("")
            self._set_table(None)
            self._set_chart(None)
            return
        category = self.category
        if category == PAIR_CATEGORY:
            kind = PAIRS[self.pair_combo.currentText()][1]
            if kind == "pair_m_to_ftin":
                feet, inches = metres_to_feet_inches(values[0])
                headline, unit = f"{feet} ft  {inches:g} in", ""
            elif kind == "pair_ftin_to_m":
                headline = self._fmt(feet_inches_to_metres(
                    values[0], values[1]))
                unit = "metres"
            elif kind == "pair_kg_to_stlb":
                stone, pounds = kilograms_to_stone_pounds(values[0])
                headline, unit = f"{stone} st  {pounds} lb", ""
            else:
                headline = self._fmt(stone_pounds_to_kilograms(
                    values[0], values[1]))
                unit = "kilograms"
            self._set_readout(headline)
            self.readout_unit_label.setText(unit)
            self.note_label.setText("")
            self._set_table(self._table_texts(values))
            self._set_chart(None)
            self._schedule_persist(
                f"{self.pair_combo.currentText()}: {headline} {unit}"
                .strip())
            return
        if category == "Temperature":
            source = self.from_combo.currentText()
            celsius = (values[0] - 32.0) * 5.0 / 9.0 \
                if source == "fahrenheit" else \
                values[0] - 273.15 if source == "kelvin" else values[0]
            if celsius < -273.15 - 1e-9:
                self._set_readout("—")
                self.readout_unit_label.setText("")
                self.note_label.setText(
                    "Below absolute zero (−273.15 °C) — nothing can "
                    "be colder than that.")
                self._set_table(None)
                self._set_chart(None)
                return
            result = convert_temperature(values[0], source,
                                         self.to_combo.currentText())
            unit = self.to_combo.currentText()
        else:
            result = convert(values[0], category,
                             self.from_combo.currentText(),
                             self.to_combo.currentText())
            unit = self.to_combo.currentText()
        self._set_readout(self._fmt(result))
        self.readout_unit_label.setText(unit)
        factor = ""
        if category != "Temperature":
            f = UNITS[category][self.from_combo.currentText()] / \
                UNITS[category][self.to_combo.currentText()]
            factor = f"1 {self.from_combo.currentText()} = " \
                     f"{f:,.6g} {self.to_combo.currentText()}"
        self.note_label.setText(factor)
        self._set_table(self._table_texts(values))
        self._set_chart(None)
        self._schedule_persist(
            f"{values[0]:g} {self.from_combo.currentText()} → "
            f"{self._fmt(result)} {self.to_combo.currentText()}")

    def _update_calc(self):
        spec = MODE_BOOKS[self.mode][self.selection]
        values, valid = self._collect_values()
        # subtle red border on a field holding unusable input
        # (empty required fields just show —, as before)
        for fw in self.calc_widgets:
            if fw["kind"] not in ("date", "number"):
                continue
            raw = fw["edit"].text()
            bad = values[fw["field"]["label"]] is None and \
                raw.strip() != ""
            self._set_invalid(fw["edit"], bad)
        result = None
        if valid:
            try:
                result = spec["compute"](values, self._fmt)
            except Exception:
                result = None  # an impossible combination, not a crash
        if result is None:
            self._set_readout("—")
            self.readout_unit_label.setText("")
            if valid and not any(
                    values.get(fw["field"]["label"]) not in (None, "")
                    for fw in self.calc_widgets
                    if fw["kind"] != "choice"):
                # a completely blank all-optional form (Ohm's Law,
                # Pythagoras) isn't an error — just say nothing
                self.note_label.setText("")
            elif valid:
                # every field parsed, but the combination itself is
                # impossible (payment never clears the balance, deposit
                # bigger than the price, dates the wrong way round…)
                self.note_label.setText(
                    "That combination doesn't work — check the "
                    "values against each other.")
            elif any(fw["kind"] in ("number", "date", "text", "area")
                     and not fw["field"]["optional"]
                     for fw in self.calc_widgets):
                missing = [fw["field"]["label"] for fw in self.calc_widgets
                           if not fw["field"]["optional"] and
                           values.get(fw["field"]["label"]) in (None, "")]
                self.note_label.setText(
                    "Enter " + ", ".join(missing) +
                    " to calculate." if missing else "")
            else:
                self.note_label.setText("")
            self._set_table(None)
            self._set_chart(None)
            return
        if len(result) == 5:
            headline, unit, rows, note, row_names = result
            if row_names != self._dynamic_names:
                self._dynamic_names = row_names
                self._rebuild_table_rows()
        else:
            headline, unit, rows, note = result
        self._set_readout(headline)
        self.readout_unit_label.setText(unit)
        formula = None
        template = FORMULAS.get(self.selection)
        if template:
            # blank optional fields show as — rather than killing the
            # whole substituted formula
            formatted = _FormulaDict({
                label: (f"{v:g}" if isinstance(v, (int, float)) else str(v))
                for label, v in values.items() if v is not None})
            try:
                formula = template.format_map(formatted)
            except (IndexError, ValueError):
                formula = None
        self.note_label.setText(formula if formula else note)
        self._set_table(rows)
        chart_fn = spec.get("chart")
        try:
            chart = chart_fn(values) if chart_fn else None
        except Exception:
            chart = None
        self._set_chart(chart)
        self._schedule_persist(f"{headline} {unit}".strip())

    def _table_texts(self, values):
        category = self.category
        if category == PAIR_CATEGORY:
            kind = PAIRS[self.pair_combo.currentText()][1]
            if kind == "pair_m_to_ftin":
                feet, inches = metres_to_feet_inches(values[0])
                return [f"{values[0]:g}", f"{feet} ft  {inches:g} in",
                        self._fmt(values[0] / 0.0254),
                        self._fmt(values[0] * 100)]
            if kind == "pair_ftin_to_m":
                metres = feet_inches_to_metres(values[0], values[1])
                total_inches = values[0] * 12 + values[1]
                return [f"{values[0]:g} ft  {values[1]:g} in",
                        self._fmt(metres), self._fmt(total_inches),
                        self._fmt(metres * 100)]
            if kind == "pair_kg_to_stlb":
                stone, pounds = kilograms_to_stone_pounds(values[0])
                return [f"{values[0]:g}", f"{stone} st  {pounds} lb",
                        self._fmt(values[0] / 0.45359237),
                        self._fmt(values[0] * 1000)]
            kilograms = stone_pounds_to_kilograms(values[0], values[1])
            return [f"{values[0]:g} st  {values[1]:g} lb",
                    self._fmt(kilograms),
                    self._fmt(values[0] * 14 + values[1]),
                    self._fmt(kilograms * 1000)]
        if category == "Temperature":
            return [self._fmt(convert_temperature(
                values[0], self.from_combo.currentText(), unit))
                for unit in TEMPERATURE_UNITS]
        texts = [self._fmt(convert(values[0], category,
                                   self.from_combo.currentText(), unit))
                 for unit in UNITS[category]]
        if category == "Length":
            inches = convert(values[0], "Length",
                             self.from_combo.currentText(), "inches")
            texts.append(self._fractional_inches(inches))
        return texts

    @staticmethod
    def _fractional_inches(inches):
        """A length in inches as workshop fractions: nearest 1/16
        and nearest 1/32, simplified (5 13/16")."""
        from fractions import Fraction

        def render(denominator):
            frac = Fraction(round(abs(inches) * denominator), denominator)
            whole, rem = divmod(frac.numerator, frac.denominator)
            sign = "-" if inches < 0 and frac else ""
            if rem == 0:
                return f"{sign}{whole}\""
            if whole:
                return f"{sign}{whole} {rem}/{frac.denominator}\""
            return f"{sign}{rem}/{frac.denominator}\""

        return f"{render(16)}  ·  {render(32)} (to 1/32)"

    # --- breakdown table ------------------------------------------------------------

    def _table_names(self):
        category = self.category
        if category == PAIR_CATEGORY:
            kind = PAIRS[self.pair_combo.currentText()][1]
            if kind == "pair_m_to_ftin":
                return ["Metres", "Feet & inches", "Total inches",
                        "Centimetres"]
            if kind == "pair_ftin_to_m":
                return ["Feet & inches", "Metres", "Total inches",
                        "Centimetres"]
            if kind == "pair_kg_to_stlb":
                return ["Kilograms", "Stone & pounds", "Total pounds",
                        "Grams"]
            return ["Stone & pounds", "Kilograms", "Total pounds", "Grams"]
        if category == "Temperature":
            return list(TEMPERATURE_UNITS)
        names = list(UNITS[category])
        if category == "Length":
            names.append('Nearest 1/16" & 1/32"')
        return names

    def _rebuild_table_rows(self):
        for col_layout in self.table_cols:
            while col_layout.count() > 1:
                item = col_layout.takeAt(0)
                if item.widget():
                    _discard(item.widget())
        self.table_labels = []
        if self.mode == "Engineering":
            names = self._table_names()
        elif self.mode == "Money" and self.selection == CURRENCY_ITEM:
            names = self._currency_names or \
                ["Rate", "Inverse rate", "You have", "Converted"]
        else:
            names = self._dynamic_names or \
                MODE_BOOKS[self.mode][self.selection]["rows"]
        self._last_table_names = names
        self.table_title.setText(
            "ALL UNITS" if self.mode == "Engineering" else "BREAKDOWN")
        half = (len(names) + 1) // 2
        for i, name in enumerate(names):
            col_layout = self.table_cols[0] if i < half \
                else self.table_cols[1]
            row = QWidget()
            row.setObjectName("trow")
            row.setProperty("alt", i % 2 == 1)
            row_layout = QHBoxLayout(row)
            row_layout.setContentsMargins(8, 4, 8, 4)
            name_label = QLabel(name)
            name_label.setObjectName("tablerow")
            row_layout.addWidget(name_label)
            row_layout.addStretch(1)
            value = ClickableLabel("—")
            value.setObjectName("tablevalue")
            value.setCursor(Qt.PointingHandCursor)
            value.clicked.connect(
                lambda lab=value: self._copy_table_value(lab))
            row_layout.addWidget(value)
            col_layout.insertWidget(col_layout.count() - 1, row)
            self.table_labels.append(value)
        # re-apply the last texts to the fresh labels
        if self._last_table_texts:
            self._set_table(self._last_table_texts)

    def _set_table(self, texts):
        self._last_table_texts = texts
        for i, label in enumerate(self.table_labels):
            label.setText(texts[i] if texts and i < len(texts) else "—")

    def _copy_table_value(self, label):
        text = label.text()
        if not text or text == "—" or text == "Copied ✓":
            return
        QGuiApplication.clipboard().setText(text)
        label.setText("Copied ✓")
        QTimer.singleShot(900, lambda: label.setText(text)
                          if label.text() == "Copied ✓" else None)

    # --- snapshot compare ---------------------------------------------------------------

    @staticmethod
    def _readout_number(text):
        """The numeric value behind a readout, for Snapshot/Chain.
        Handles the Scientific and SI-prefix formats the readout can
        be in; times ("4:30") and pairs ("5 ft 10 in") have no single
        value, so they return None instead of a wrong fragment."""
        text = (text or "").replace("£", "").strip()
        if not text or ":" in text:
            return None
        match = re.fullmatch(
            r"(-?[\d,]+(?:\.\d+)?(?:e[+-]?\d+)?)\s*([kMGTmµn])?",
            text, flags=re.I)
        if not match:
            return None
        try:
            value = float(match.group(1).replace(",", ""))
        except ValueError:
            return None
        multipliers = {"k": 1e3, "M": 1e6, "G": 1e9, "T": 1e12,
                       "m": 1e-3, "µ": 1e-6, "n": 1e-9}
        if match.group(2) in multipliers:
            value *= multipliers[match.group(2)]
        return value

    def _take_snapshot(self):
        text = self.readout.text()
        if not text or text == "—":
            return
        self._state["compare"] = {
            "key": self._inputs_key(),
            "summary": f"{text} {self.readout_unit_label.text()}".strip(),
            "value": self._readout_number(text),
        }
        self._save_state()
        self._update_compare()

    def _clear_compare(self):
        self._state.pop("compare", None)
        self._save_state()
        self._update_compare()

    def _update_compare(self):
        compare = self._state.get("compare")
        if not compare or compare.get("key") != self._inputs_key():
            self.compare_label.setVisible(False)
            return
        now = self._readout_number(self.readout.text())
        delta = ""
        if now is not None and compare.get("value") is not None:
            diff = now - compare["value"]
            if diff != 0:
                delta = f" · Δ {diff:+,.4g} vs now"
        self.compare_label.setText(
            f"Snapshot: {compare['summary']}{delta}   (click to clear)")
        self.compare_label.setVisible(True)

    # --- details (breakdown & chart) visibility -------------------------------------------

    def _cycle_details(self):
        order = ["auto", "on", "off"]
        current = self._state.get("details", "auto")
        self._state["details"] = order[(order.index(current) + 1) % 3]
        self._save_state()
        self.details_button.setText(
            f"Details: {self._state['details'].capitalize()}")
        self._apply_details_pref()

    def _details_visible(self, width, height):
        pref = self._state.get("details", "auto")
        if pref == "on":
            return True
        if pref == "off":
            return False
        return self.isMaximized() or (width >= 1400 and height >= 950)

    def _apply_details_pref(self):
        self._apply_table_visibility(self._details_visible(
            self.width(), self.height()))

    def _show_details(self):
        self._state["details"] = "on"
        self._save_state()
        self.details_button.setText("Details: On")
        self._apply_details_pref()

    def _apply_table_visibility(self, visible):
        if visible != self._table_visible:
            self._table_visible = visible
            self._sync_table_visibility()
        self._refresh_disclosure()

    def _sync_table_visibility(self):
        self.table_title.setVisible(self._table_visible)
        self.table_panel.setVisible(self._table_visible)
        self._sync_chart_visibility()

    def _refresh_disclosure(self):
        if self._table_visible:
            self.disclosure_button.setVisible(False)
            return
        has_chart = self._current_chart is not None
        base = "▸ Show all units" if self.mode == "Engineering" \
            else "▸ Show breakdown"
        self.disclosure_button.setText(
            base + (" & chart" if has_chart else "") + "  (Ctrl+D)")
        self.disclosure_button.setVisible(True)

    # --- charts ---------------------------------------------------------------------------

    def _pal_with_accent(self):
        pal = dict(self._pal())
        pal["ACCENT"] = self.accent
        return pal

    def _set_chart(self, chart):
        self._current_chart = chart
        # the rendered figure belongs to the previous chart until the
        # debounced redraw runs — invalidate it so Save Chart can never
        # export a stale chart from another tool
        self._mpl_fig = None
        self._sync_chart_visibility()
        if self.chart_frame.isVisible():
            self._chart_timer.start(60)
        self.save_chart_button.setVisible(chart is not None)
        self._refresh_disclosure()

    def _sync_chart_visibility(self):
        show = bool(self._table_visible) and \
            self._current_chart is not None
        self.chart_title.setVisible(show)
        self.chart_frame.setVisible(show)
        if show:
            self._chart_timer.start(60)

    def _ensure_chart_canvas(self):
        if self.chart_canvas is not None:
            return
        Figure, FigureCanvasQTAgg = _mpl()
        self._mpl_fig = Figure(figsize=(8, 1.92),
                               facecolor=self._pal()["PANEL"])
        self.chart_canvas = FigureCanvasQTAgg(self._mpl_fig)
        self.chart_canvas.setFixedHeight(200)
        self.chart_canvas.setStyleSheet(
            f"background: {self._pal()['PANEL']};")
        layout = self.chart_frame.layout()
        layout.removeWidget(self.chart_placeholder)
        _discard(self.chart_placeholder)
        layout.addWidget(self.chart_canvas)
        self.chart_canvas.mpl_connect("motion_notify_event",
                                      self._on_chart_motion)
        self.chart_canvas.mpl_connect("figure_leave_event",
                                      lambda _e: self._clear_hover())

    def _draw_chart(self):
        chart = self._current_chart
        if chart is None or not self.chart_frame.isVisible():
            return
        self._ensure_chart_canvas()
        if self._mpl_fig is None:
            self._mpl_fig = self.chart_canvas.figure
        fig = self._mpl_fig
        width = max(self.chart_frame.width() - 16, 240)
        fig.set_size_inches(width / 100, 1.92)
        self.chart_canvas.setStyleSheet(
            f"background: {self._pal()['PANEL']};")
        self._mpl_ax = chartlib.draw_chart(fig, chart,
                                           self._pal_with_accent())
        self._hover_artists = []
        self.chart_canvas.draw()

    def _clear_hover(self):
        for artist in self._hover_artists:
            try:
                artist.remove()
            except Exception:
                pass
        self._hover_artists = []
        if self.chart_canvas is not None and self._mpl_ax is not None:
            self.chart_canvas.draw_idle()

    def _on_chart_motion(self, event):
        # hover guide + dots + tooltip, drawn as matplotlib artists
        # over the line chart (the Tk edition drew them natively on a
        # canvas over the rendered image; the Qt canvas is live, so
        # artists are the equivalent cheap path)
        ax = self._mpl_ax
        chart = self._current_chart
        if ax is None or chart is None or chart["type"] != "line" \
                or event.inaxes is not ax or event.xdata is None:
            return
        self._clear_hover()
        all_x = [p[0] for s in chart["series"] for p in s["points"]]
        x = min(max(event.xdata, min(all_x)), max(all_x))
        artists = [ax.axvline(x, color=self._pal()["SECONDARY"],
                              linestyle=(0, (3, 3)), linewidth=0.9)]
        lines = []
        if chart.get("x_unit") == "years":
            lines.append(f"Year {x:.1f}")
        for series in chart["series"]:
            points = series["points"]
            if x <= points[0][0]:
                y = points[0][1]
            elif x >= points[-1][0]:
                y = points[-1][1]
            else:
                y = points[-1][1]
                for (x1, y1), (x2, y2) in zip(points, points[1:]):
                    if x1 <= x <= x2:
                        y = y1 if x2 == x1 else \
                            y1 + (y2 - y1) * (x - x1) / (x2 - x1)
                        break
            color = self.accent if series["color"] == "accent" \
                else series["color"]
            artists += ax.plot([x], [y], marker="o", color=color,
                               markersize=7, markeredgecolor="white")
            name = series.get("label") or "Value"
            lines.append(f"{name}:  {chartlib.chart_value(chart, y)}")
        ylim = ax.get_ylim()
        artists.append(ax.annotate(
            "\n".join(lines), (x, ylim[1]), xytext=(8, -8),
            textcoords="offset points", va="top",
            color=self._pal()["TEXT"], fontsize=9,
            bbox=dict(boxstyle="round,pad=0.4",
                      facecolor=self._pal()["BG"],
                      edgecolor=self._pal()["BORDER"])))
        self._hover_artists = artists
        self.chart_canvas.draw_idle()

    def _save_chart_dialog(self):
        if self._current_chart is None:
            self.note_label.setText("No chart to save for this one.")
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Save chart as PNG", 
            f"{self.selection.replace(' ', '_')}_chart.png",
            "PNG image (*.png)")
        if path:
            self._save_chart_png(path)

    def _save_chart_png(self, path):
        if self._mpl_fig is None and self._current_chart is not None:
            # chart exists but was never drawn (details hidden): render
            # it offscreen just for the export
            Figure, _canvas = _mpl()
            fig = Figure(figsize=(8, 2.2),
                         facecolor=self._pal()["PANEL"])
            chartlib.draw_chart(fig, self._current_chart,
                                self._pal_with_accent())
            try:
                fig.savefig(path, dpi=300, facecolor=fig.get_facecolor())
            except Exception:
                self.note_label.setText("Couldn't save the chart there.")
                return
        else:
            try:
                self._mpl_fig.savefig(
                    path, dpi=300,
                    facecolor=self._mpl_fig.get_facecolor())
            except Exception:
                self.note_label.setText("Couldn't save the chart there.")
                return
        self.note_label.setText(f"Chart saved to {path}")


    # --- currency ---------------------------------------------------------------------------

    def _currency_options(self):
        """Every cached currency once rates exist; the short list before."""
        if self.rates_cache and self.rates_cache.get("rates"):
            return sorted(self.rates_cache["rates"])
        return CURRENCIES

    def _swap_currencies(self):
        source, target = self.cur_from.currentText(), \
            self.cur_to.currentText()
        for combo, value in ((self.cur_from, target),
                             (self.cur_to, source)):
            index = combo.findText(value)
            if index >= 0:
                combo.setCurrentIndex(index)
        self.update_result()

    def _filter_currencies(self):
        query = self.cur_filter.text().strip()
        options = self._currency_options()
        if query:
            options = [code for code in options
                       if query.upper() in code or
                       query.lower() in
                       CURRENCY_NAMES.get(code, "").lower()] or options
        for combo in (self.cur_from, self.cur_to):
            current = combo.currentText()
            combo.blockSignals(True)
            combo.clear()
            combo.addItems(options)
            index = combo.findText(current)
            if index >= 0:
                combo.setCurrentIndex(index)
            combo.blockSignals(False)

    def _build_currency_panel(self):
        self._label_cell(0, 0, "Filter currencies")
        self.cur_filter = QLineEdit()
        self.cur_filter.setPlaceholderText(
            "Type to filter the lists below…")
        self.cur_filter.textChanged.connect(
            lambda _t: self._filter_currencies())
        self.panel_layout.addWidget(self.cur_filter, 0, 1)
        self.panel_layout.setColumnStretch(1, 1)
        self.cur_amount = self._entry_row(1, "Amount")
        self.entries.append(self.cur_amount)
        options = self._currency_options()
        self.cur_from = self._picker_row(
            2, "From", options,
            default_index=options.index("GBP") if "GBP" in options else 0)
        self.cur_to = self._picker_row(
            3, "To", options,
            default_index=options.index("USD") if "USD" in options else 1)
        self.cur_custom = self._entry_row(4, "Custom rate (optional)")
        self.entries.append(self.cur_custom)
        row = QWidget()
        row_layout = QHBoxLayout(row)
        row_layout.setContentsMargins(0, 2, 0, 8)
        row_layout.setSpacing(8)
        self.cur_refresh_btn = QPushButton("Refresh rates")
        self.cur_refresh_btn.clicked.connect(
            lambda: self._fetch_rates(manual=True))
        row_layout.addWidget(self.cur_refresh_btn)
        swap_btn = QPushButton("Swap ⇅")
        swap_btn.clicked.connect(self._swap_currencies)
        row_layout.addWidget(swap_btn)
        self.cur_status = QLabel("")
        self.cur_status.setObjectName("note")
        row_layout.addWidget(self.cur_status)
        row_layout.addStretch(1)
        self.panel_layout.addWidget(row, 5, 1)
        self._currency_status_text()
        self.cur_amount.setFocus()

    def _currency_status_text(self):
        if not hasattr(self, "cur_status"):
            return
        if self.rates_cache:
            when = datetime.fromtimestamp(
                self.rates_cache["fetched"]).strftime("%d %b %H:%M")
            text = f"Rates as of {when} · open.er-api.com"
            if time.time() - self.rates_cache["fetched"] > 24 * 3600:
                text += " · stale — hit Refresh rates"
            self.cur_status.setText(text)
        else:
            self.cur_status.setText("No rates cached yet")

    def _fetch_rates(self, manual=False):
        if self._rates_fetching:
            return
        self._rates_fetching = True
        if hasattr(self, "cur_status"):
            self.cur_status.setText("Fetching live rates…")
        if hasattr(self, "cur_refresh_btn"):
            self.cur_refresh_btn.setEnabled(False)

        def work():
            try:
                import urllib.request
                with urllib.request.urlopen(
                        "https://open.er-api.com/v6/latest/USD",
                        timeout=6) as response:
                    data = json.loads(response.read().decode("utf-8"))
                rates = data["rates"]
            except Exception:
                rates = None
            self._rates_bridge.done.emit(rates)

        threading.Thread(target=work, daemon=True).start()

    def _rates_fetched(self, rates):
        self._rates_fetching = False
        if hasattr(self, "cur_refresh_btn"):
            self.cur_refresh_btn.setEnabled(True)
        if rates:
            self.rates_cache = {"rates": rates, "fetched": time.time()}
            self._save_state()
            self._currency_status_text()
            # the From/To menus were built from the short list
            # (or an older cache): refresh them with the full
            # fetched set
            if self.mode == "Money" and self.selection == CURRENCY_ITEM:
                self._filter_currencies()
            self.update_result()
        elif hasattr(self, "cur_status"):
            self.cur_status.setText(
                "Couldn't fetch — offline, using cached rates"
                if self.rates_cache else
                "Couldn't fetch rates — check your connection")

    def _update_currency(self):
        amount = self._num_or_expr(self.cur_amount.text())
        custom_raw = self.cur_custom.text().strip()
        custom = self._num_or_expr(custom_raw) if custom_raw else None
        for entry, value in ((self.cur_amount, amount),
                             (self.cur_custom, custom)):
            bad = value is None and entry.text().strip() != ""
            self._set_invalid(entry, bad)
        source, target = self.cur_from.currentText(), \
            self.cur_to.currentText()
        rate = custom
        if rate is None and self.rates_cache:
            rates = self.rates_cache["rates"]
            if rates.get(source) and rates.get(target):
                rate = rates[target] / rates[source]
        if amount is None or rate is None or rate == 0:
            self._set_readout("—")
            self.readout_unit_label.setText("")
            self.note_label.setText(
                "Enter an amount — rates download once, then work offline.")
            if self._currency_names is not None:
                self._currency_names = None
                self._rebuild_table_rows()
            self._set_table(None)
            self._set_chart(None)
            if amount is not None and self.rates_cache is None:
                self._fetch_rates()
            return
        result = amount * rate
        self._set_readout(f"{result:,.{self.places}f}")
        self.readout_unit_label.setText(target)
        if custom is not None:
            origin = "your custom rate"
        else:
            fetched = self.rates_cache["fetched"]
            origin = f"rates as of " \
                     f"{datetime.fromtimestamp(fetched).strftime('%d %b %H:%M')}"
            if time.time() - fetched > 24 * 3600:
                origin += " · stale (over 24h old) — hit Refresh rates"
        source_name = CURRENCY_NAMES.get(source, "")
        target_name = CURRENCY_NAMES.get(target, "")
        label = f"1 {source} = {rate:,.6g} {target}"
        if source_name and target_name:
            label += f"  ({source_name} → {target_name})"
        self.note_label.setText(f"{label} · {origin}")
        # with live rates the breakdown becomes a major-currencies table
        majors = None
        if custom is None and self.rates_cache:
            rates = self.rates_cache["rates"]
            majors = [code for code in
                      ("USD", "EUR", "GBP", "JPY", "CAD", "AUD", "CHF",
                       "CNY")
                      if code != source and code in rates]
        if majors:
            if self._currency_names != majors:
                self._currency_names = majors
                self._rebuild_table_rows()
            rates = self.rates_cache["rates"]
            self._set_table([f"{amount / rates[source] * rates[code]:,.2f}"
                             for code in majors])
        else:
            if self._currency_names is not None:
                self._currency_names = None
                self._rebuild_table_rows()
            self._set_table([f"{rate:,.6g}", f"{1 / rate:,.6g}",
                             f"{amount:,.2f} {source}",
                             f"{result:,.2f} {target}"])
        self._set_chart(None)
        self._schedule_persist(
            f"{amount:g} {source} → {result:,.2f} {target}")

    # --- controls bar actions ---------------------------------------------------------------

    def swap_units(self):
        current_from = self.from_combo.currentText()
        current_to = self.to_combo.currentText()
        for combo, value in ((self.from_combo, current_to),
                             (self.to_combo, current_from)):
            index = combo.findText(value)
            if index >= 0:
                combo.setCurrentIndex(index)
        self.update_result()

    def _swap_shortcut(self):
        if self.mode == "Engineering" and self.category != PAIR_CATEGORY:
            self.swap_units()
        elif self.mode == "Money" and self.selection == CURRENCY_ITEM:
            self._swap_currencies()

    def change_places(self, delta):
        self.places = min(8, max(0, self.places + delta))
        self.places_label.setText(str(self.places))
        self.update_result()

    def copy_result(self):
        text = self.readout.text()
        if text and text != "—":
            unit = self.readout_unit_label.text()
            QGuiApplication.clipboard().setText(f"{text} {unit}".strip())
            self.copy_button.setText("Copied ✓")
            QTimer.singleShot(
                1200, lambda: self.copy_button.setText("Copy Result"))

    def copy_all(self):
        """Copy the whole calculation: inputs, result and breakdown."""
        text = self.readout.text()
        if not text or text == "—":
            return
        lines = [f"{self.selection} · {self.mode}"]
        snapshot = self._snapshot_inputs() or {}
        for key, value in snapshot.items():
            if value not in ("", None):
                lines.append(f"{key}: {value}")
        unit = self.readout_unit_label.text()
        lines.append(f"Result: {text} {unit}".strip())
        note = self.note_label.text()
        if note:
            lines.append(note)
        texts = self._last_table_texts
        if self._last_table_names and texts:
            pairs = [f"{name}: {value}" for name, value
                     in zip(self._last_table_names, texts)
                     if value and value != "—"]
            if pairs:
                lines.append("")
                lines.extend(pairs)
        QGuiApplication.clipboard().setText("\n".join(lines))
        self.copy_all_button.setText("Copied ✓")
        QTimer.singleShot(
            1200, lambda: self.copy_all_button.setText("Copy All"))

    def reset_current(self):
        """Forget this item's remembered inputs and rebuild it fresh.
        The cleared inputs are kept for one Ctrl+Z undo."""
        key = self._inputs_key()
        current = self._snapshot_inputs()
        if current:
            self._last_reset = (key, current)
        self.saved_inputs.pop(key, None)
        self._last_log_sig = None
        self.build_panel()
        self.update_result()
        self.note_label.setText("Reset — Ctrl+Z brings the inputs back.")

    def _undo_reset(self):
        saved = getattr(self, "_last_reset", None)
        if not saved:
            return
        key, snapshot = saved
        self._last_reset = None
        if key != self._inputs_key():
            # keys are "Mode:Item" (plus ":Pair" for the classic pairs)
            parts = key.split(":")
            if len(parts) >= 2:
                self._jump_to(parts[0], parts[1])
        self._apply_snapshot(snapshot)
        self.update_result()

    def _ctrl_z(self):
        """Ctrl+Z undoes a Reset — but not while editing a text box,
        where it must stay the text widget's own undo."""
        focus = QApplication.focusWidget()
        if isinstance(focus, QPlainTextEdit):
            focus.undo()
            return
        self._undo_reset()

    # --- profile -----------------------------------------------------------------------------

    def _apply_profile(self):
        profile = self._state.get("profile") or {}
        if not profile or self.mode in ("Engineering",):
            return
        if self.mode == "Money" and self.selection == CURRENCY_ITEM:
            return
        for fw in self.calc_widgets:
            label = fw["field"]["label"]
            if label not in profile:
                continue
            if fw["kind"] == "choice":
                if fw["combo"].currentText() == fw["field"]["default"]:
                    index = fw["combo"].findText(str(profile[label]))
                    if index >= 0:
                        fw["combo"].setCurrentIndex(index)
            elif fw["kind"] in ("number", "date"):
                if fw["edit"].text() == "":
                    value = profile[label]
                    fw["edit"].setText(
                        f"{value:g}" if isinstance(value, float)
                        else str(value))
        self._sync_all_sliders()

    # --- amortisation / growth schedule ---------------------------------------------------------

    def _schedule_rows(self):
        """Year-by-year rows for Mortgage / Loan Payment / Compound."""
        item = self.selection
        v = self._current_values()
        if item in ("Mortgage", "Loan Payment"):
            if item == "Mortgage":
                price, deposit = v.get("Price (£)"), v.get("Deposit (£)")
                rate, years = v.get("Annual rate (%)"), v.get("Years")
                if None in (price, deposit, rate, years):
                    return None
                balance = price - deposit
            else:
                balance = v.get("Loan amount (£)")
                rate, years = v.get("Annual rate (%)"), v.get("Years")
                if None in (balance, rate, years):
                    return None
            months = int(years * 12)
            if months <= 0 or balance <= 0:
                return None
            i = rate / 100 / 12
            payment = balance / months if i == 0 else \
                balance * i / (1 - (1 + i) ** -months)
            if item == "Mortgage":
                # an entered overpayment shortens the schedule too
                payment += v.get("Overpayment (£/month)") or 0
            rows = []
            month = 0
            while month < months and balance > 0:
                start, interest = balance, 0.0
                for _ in range(min(12, months - month)):
                    month_interest = balance * i
                    interest += month_interest
                    balance -= payment - month_interest
                    month += 1
                    if balance <= 0:
                        balance = 0.0
                        break
                rows.append(((month + 11) // 12, start, interest,
                             (start - balance), balance))
            return ("Year", "Start", "Interest", "Principal",
                    "Balance"), rows
        if item == "Compound Interest":
            principal = v.get("Starting amount (£)")
            monthly = v.get("Monthly contribution (£)") or 0
            rate, years = v.get("Annual return (%)"), v.get("Years")
            if None in (principal, rate, years):
                return None
            # monthly compounding, contributions at month end — the
            # same maths as the calculator itself
            i = rate / 100 / 12
            total_months = int(years * 12)
            if total_months <= 0:
                return None
            balance = principal
            rows = []
            month = 0
            while month < total_months:
                start = balance
                added = 0.0
                for _ in range(min(12, total_months - month)):
                    balance = balance * (1 + i) + monthly
                    added += monthly
                    month += 1
                rows.append(((month + 11) // 12, start,
                             balance - start - added, added, balance))
            return ("Year", "Start", "Growth", "Added", "Balance"), rows
        return None

    # --- settings actions ---------------------------------------------------------------------------

    def _toggle_theme(self):
        order = ["dark", "light", "system"]
        current = self._state.get("theme", "dark")
        self._state["theme"] = order[(order.index(current) + 1) % 3]
        self._save_state()
        # Qt restyles live — no widget rebuild needed (the Tk edition
        # had to destroy and rebuild the whole window here)
        self.accent, self.accent_press = mode_accents(
            self.mode, self._resolved_theme())
        self._apply_stylesheet()
        self.build_rows()
        self.build_pins()
        self.mode_pill.setStyleSheet(
            f"background: {self.accent}; color: {on_accent(self.accent)};"
            " border-radius: 11px; padding: 4px 11px; font-weight: bold;")
        self._mpl_fig = None
        self._draw_chart()

    def _cycle_units(self):
        current = self._state.get("units_pref", "Metric")
        self._state["units_pref"] = \
            "Imperial" if current == "Metric" else "Metric"
        self._save_state()
        if self.mode == "Engineering":
            self.build_panel()
            self.update_result()

    def _cycle_startup(self):
        options = ["Last used"] + MODES
        current = self._state.get("startup_mode") or "Last used"
        nxt = options[(options.index(current) + 1) % len(options)]
        if nxt == "Last used":
            self._state.pop("startup_mode", None)
        else:
            self._state["startup_mode"] = nxt
        self._save_state()

    def _set_zoom(self, zoom):
        zoom = max(0.8, min(1.5, round(zoom, 2)))
        self._state["zoom"] = zoom
        self._save_state()
        self._apply_stylesheet()
        self._set_readout(self.readout.text())

    def _toggle_topmost(self):
        enabled = not bool(self._state.get("topmost"))
        self._state["topmost"] = enabled
        self._save_state()
        self.setWindowFlag(Qt.WindowStaysOnTopHint, enabled)
        self.show()
        self.note_label.setText(
            "Always on top: " + ("on (Ctrl+T)" if enabled else "off"))

    def _open_data_folder(self):
        import os
        import subprocess
        folder = str(STATE_PATH.parent)
        try:
            os.startfile(folder)  # Windows
        except AttributeError:
            opener = "open" if sys.platform == "darwin" else "xdg-open"
            subprocess.run([opener, folder], check=False)

    def _export_backup(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Export UnitBox backup", "unitbox_backup.json",
            "JSON (*.json)")
        if not path:
            return
        self._save_state()
        try:
            Path(path).write_text(json.dumps(self._state, indent=1),
                                  encoding="utf-8")
        except OSError:
            self.note_label.setText("Couldn't write the backup there.")

    def _import_backup(self, win=None):
        path, _ = QFileDialog.getOpenFileName(
            self, "Import UnitBox backup", "", "JSON (*.json)")
        if not path:
            return
        try:
            data = json.loads(Path(path).read_text(encoding="utf-8"))
            if not isinstance(data, dict) or "inputs" not in data:
                raise ValueError("not a UnitBox backup")
        except Exception:
            self.note_label.setText("That file isn't a UnitBox backup.")
            return
        # apply it to the LIVE state: writing the file and restarting
        # would let close-time saving overwrite the import
        self._flush_persist()
        self._state = data
        self.pins = data.get("pins", [])
        self.history = data.get("history", [])
        self.notes = data.get("notes", {})
        self.constants = data.get("constants", {}) \
            if isinstance(data.get("constants", {}), dict) else {}
        self.contexts = data.get("contexts", {}) \
            if isinstance(data.get("contexts", {}), dict) else {}
        self.context_name = data.get("context") or ""
        if self.context_name not in self.contexts:
            self.context_name = ""
        self.pin_groups = data.get("pin_groups", {}) \
            if isinstance(data.get("pin_groups", {}), dict) else {}
        self.pin_group_filter = ""
        self.saved_inputs = data.get("inputs", {})
        self.rates_cache = data.get("rates")
        self.places = data.get("places", 4) \
            if isinstance(data.get("places", 4), int) else 4
        self.fmt_mode = data.get("fmt_mode", "fixed")
        self.places_label.setText(str(self.places))
        self.format_button.setText(f"Format: {self._format_label()}")
        self._save_state()
        self.build_pins()
        self._refresh_context_button()
        self.build_panel()
        self.update_result()
        if win is not None:
            win.close()
        self.note_label.setText("Backup imported.")

    # --- shortcuts, resize, wheel ---------------------------------------------------------------------

    def _install_shortcuts(self):
        def bind(sequence, handler):
            shortcut = QShortcut(QKeySequence(sequence), self)
            shortcut.activated.connect(handler)
            return shortcut
        bind("Ctrl+K", self._open_quick)
        bind("Ctrl+W", self._open_scratchpad)
        bind("Ctrl+H", self._open_history)
        for index in range(len(MODES)):
            bind(f"Ctrl+{index + 1}",
                 lambda i=index: self._jump_mode(i))
        bind("Ctrl+D", self._cycle_details)
        bind("Ctrl+R", self.reset_current)
        bind("Ctrl+Z", self._ctrl_z)
        bind("Ctrl+P", self._toggle_pin)
        bind("Ctrl+T", self._toggle_topmost)
        bind("Ctrl+Shift+C", self.copy_result)
        bind("Ctrl+,", self._open_settings)
        bind("Alt+S", self._swap_shortcut)
        bind("F1", self._open_shortcuts)
        bind("Ctrl+=", lambda: self._set_zoom(
            float(self._state.get("zoom", 1.0)) + 0.1))
        bind("Ctrl+-", lambda: self._set_zoom(
            float(self._state.get("zoom", 1.0)) - 0.1))
        bind("Ctrl+0", lambda: self._set_zoom(1.0))

    def eventFilter(self, obj, event):
        from PySide6.QtCore import QEvent
        if event.type() == QEvent.Wheel and \
                event.modifiers() & Qt.ControlModifier:
            zoom = float(self._state.get("zoom", 1.0))
            delta = event.angleDelta().y()
            if delta:
                self._set_zoom(zoom + (0.1 if delta > 0 else -0.1))
            return True
        return super().eventFilter(obj, event)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        width, height = event.size().width(), event.size().height()
        size = 34 if width < 950 else 42 if width < 1200 else 52
        if self._readout_base != size:
            self._readout_base = size
            self._set_readout(self.readout.text())
        wide = width >= 1400
        if wide != self._wide:
            self._wide = wide
            # crossing the threshold re-flows calculator forms between
            # one and two columns; inputs are preserved via the snapshot
            self._persist_now()
            self.build_panel()
            self.update_result()
        # breakdown + charts: automatic on big windows, but the Details
        # setting can force them on or off at any size
        self._apply_table_visibility(
            self._details_visible(width, height))


    # --- dialogs -----------------------------------------------------------------------------------

    def _dialog(self, name, title, width, height):
        """Singleton dialog helper: raise the open one, else build it."""
        existing = self._dialogs.get(name)
        if existing is not None and existing.isVisible():
            existing.raise_()
            existing.activateWindow()
            return None
        win = QDialog(self)
        win.setWindowTitle(title)
        win.resize(width, height)
        win.setStyleSheet(self.styleSheet())
        self._dialogs[name] = win
        return win

    def _open_shortcuts(self):
        win = self._dialog("shortcuts", "Keyboard shortcuts", 430, 470)
        if win is None:
            return
        layout = QVBoxLayout(win)
        layout.setContentsMargins(16, 14, 16, 14)
        lines = [
            ("Ctrl+K", "Quick bar — search & instant answers"),
            ("Ctrl+W", "Scratchpad — multi-line calculations"),
            ("Ctrl+H", "History"),
            ("Ctrl+1…9", "Jump to a mode"),
            ("Ctrl+D", "Details (breakdown & charts): auto/on/off"),
            ("Ctrl+R", "Reset the current tool"),
            ("Ctrl+Z", "Undo a reset"),
            ("Ctrl+P", "Pin / unpin the current tool"),
            ("Ctrl+T", "Always on top"),
            ("Ctrl+Shift+C", "Copy the result"),
            ("Ctrl+,", "Settings"),
            ("Alt+S", "Swap units or currencies"),
            ("Ctrl+scroll / +/−/0", "Zoom the interface"),
            ("F1", "This list"),
        ]
        for keys, what in lines:
            row = QHBoxLayout()
            key_label = QLabel(keys)
            key_label.setFixedWidth(130)
            row.addWidget(key_label)
            row.addWidget(QLabel(what))
            row.addStretch(1)
            layout.addLayout(row)
        layout.addStretch(1)
        win.show()

    def _open_settings(self):
        win = self._dialog("settings", "Settings", 430, 640)
        if win is None:
            return
        layout = QVBoxLayout(win)
        layout.setContentsMargins(16, 14, 16, 14)
        title = QLabel("Settings")
        title.setObjectName("tooltitle")
        layout.addWidget(title)
        layout.addSpacing(8)
        buttons = {}

        def row(label, key, command):
            frame = QHBoxLayout()
            label_widget = QLabel(label)
            label_widget.setFixedWidth(130)
            frame.addWidget(label_widget)
            button = QPushButton("")
            button.clicked.connect(command)
            frame.addWidget(button, 1)
            layout.addLayout(frame)
            buttons[key] = button
            return button

        def refresh():
            buttons["theme"].setText(
                self._state.get("theme", "dark").capitalize())
            buttons["units"].setText(
                self._state.get("units_pref", "Metric") + " first")
            buttons["startup"].setText(
                self._state.get("startup_mode") or "Last used")
            buttons["zoom"].setText(
                f"{float(self._state.get('zoom', 1.0)):.0%}")
            buttons["topmost"].setText(
                "On" if self._state.get("topmost") else "Off")
            buttons["profile"].setText(
                "Saved ✓" if self._state.get("profile") else "Not set")
            buttons["constants"].setText(
                f"{len(self.constants)} saved"
                if self.constants else "Not set")

        def cycle_zoom():
            steps = [0.8, 0.9, 1.0, 1.1, 1.25, 1.5]
            current = float(self._state.get("zoom", 1.0))
            nearest = min(range(len(steps)),
                          key=lambda i: abs(steps[i] - current))
            self._set_zoom(steps[(nearest + 1) % len(steps)])
            refresh()

        row("Theme", "theme", lambda: (self._toggle_theme(), refresh()))
        row("Default units", "units",
            lambda: (self._cycle_units(), refresh()))
        row("Start in", "startup",
            lambda: (self._cycle_startup(), refresh()))
        row("UI zoom", "zoom", cycle_zoom)
        row("Always on top", "topmost",
            lambda: (self._toggle_topmost(), refresh()))
        row("My Profile", "profile",
            lambda: (win.close(), self._open_profile()))
        row("My Constants", "constants",
            lambda: (win.close(), self._open_constants()))
        refresh()
        info = QLabel(
            "Your data — presets, pins, profile, notes, history and "
            "inputs all live in one file. Your own calculators can be "
            "defined in custom_tools.json in the same folder (they "
            "load at startup).")
        info.setObjectName("about")
        info.setWordWrap(True)
        layout.addWidget(info)
        layout.addSpacing(10)

        def plain_row(label, button_text, command):
            frame = QHBoxLayout()
            label_widget = QLabel(label)
            label_widget.setFixedWidth(130)
            frame.addWidget(label_widget)
            button = QPushButton(button_text)
            button.clicked.connect(command)
            frame.addWidget(button, 1)
            layout.addLayout(frame)

        plain_row("Backup", "Export…", self._export_backup)
        plain_row("Restore", "Import…", lambda: self._import_backup(win))
        plain_row("Data file", "Open folder", self._open_data_folder)
        plain_row("Custom tools", "Open folder", self._open_data_folder)
        layout.addStretch(1)
        win.show()

    def _open_constants(self):
        """My Constants editor: named numbers usable in any field
        expression, the quick bar and the scratchpad, plus the two
        home contexts' override sets."""
        win = self._dialog("constants", "My Constants", 620, 680)
        if win is None:
            return
        layout = QVBoxLayout(win)
        layout.setContentsMargins(16, 14, 16, 14)
        title = QLabel("My Constants")
        title.setObjectName("tooltitle")
        layout.addWidget(title)
        info = QLabel(
            "Name a number once — petg_nozzle = 240, staff_disc = 15 — "
            "then use the name in any field expression "
            "(38.50 * (1 - staff_disc/100)), in the quick bar (Ctrl+K) "
            "or in the scratchpad. Names are letters, digits and "
            "underscores.")
        info.setObjectName("about")
        info.setWordWrap(True)
        layout.addWidget(info)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        rows_host = QWidget()
        rows_layout = QVBoxLayout(rows_host)
        rows_layout.setContentsMargins(0, 0, 0, 0)
        rows_layout.addStretch(1)
        scroll.setWidget(rows_host)
        layout.addWidget(scroll, 1)
        rows = []

        def add_row(name="", value="", note=""):
            frame = QWidget()
            row_layout = QHBoxLayout(frame)
            row_layout.setContentsMargins(0, 2, 0, 2)
            row_layout.setSpacing(6)
            name_e = QLineEdit(name)
            name_e.setPlaceholderText("name")
            name_e.setFixedWidth(150)
            row_layout.addWidget(name_e)
            value_e = QLineEdit(value)
            value_e.setPlaceholderText("value")
            value_e.setFixedWidth(90)
            row_layout.addWidget(value_e)
            note_e = QLineEdit(note)
            note_e.setPlaceholderText("unit / note")
            row_layout.addWidget(note_e, 1)
            record = {"frame": frame, "name": name_e,
                      "value": value_e, "note": note_e}
            del_btn = QPushButton("✕")
            del_btn.setFixedWidth(32)
            del_btn.clicked.connect(lambda: (
                frame.setParent(None), rows.remove(record)))
            row_layout.addWidget(del_btn)
            rows_layout.insertWidget(rows_layout.count() - 1, frame)
            rows.append(record)

        for name in sorted(self.constants):
            entry = self.constants[name]
            if isinstance(entry, dict):
                raw = entry.get("value", "")
                add_row(name, f"{raw:g}" if isinstance(raw, (int, float))
                        else str(raw), str(entry.get("note", "")))
            else:
                add_row(name, str(entry), "")
        if not rows:
            add_row()
        add_btn = QPushButton("＋ Add constant")
        add_btn.clicked.connect(lambda: add_row())
        layout.addWidget(add_btn)

        heading = QLabel("Home contexts — overrides")
        heading.setObjectName("tooltitle")
        heading.setStyleSheet("font-size: 15px;")
        layout.addWidget(heading)
        info2 = QLabel(
            "A context overrides constants while it's active — switch "
            "with the ⌂ pill in the sidebar. One 'name = value' per line.")
        info2.setObjectName("about")
        info2.setWordWrap(True)
        layout.addWidget(info2)
        context_boxes = {}
        for ctx_name in ("Liverpool", "Sheffield"):
            layout.addWidget(QLabel(ctx_name))
            box = QPlainTextEdit()
            box.setFixedHeight(52)
            overrides = self.contexts.get(ctx_name) or {}
            if overrides:
                box.setPlainText("\n".join(
                    f"{key} = {val:g}" if isinstance(val, (int, float))
                    else f"{key} = {val}"
                    for key, val in sorted(overrides.items())))
            layout.addWidget(box)
            context_boxes[ctx_name] = box
        status = QLabel("")
        status.setStyleSheet("color: #ff453a;")
        layout.addWidget(status)
        buttons_row = QHBoxLayout()
        buttons_row.addStretch(1)
        cancel = QPushButton("Cancel")
        cancel.clicked.connect(win.close)
        buttons_row.addWidget(cancel)

        def save():
            new_constants = {}
            for record in rows:
                name = record["name"].text().strip()
                raw_value = record["value"].text().strip()
                if not name and not raw_value:
                    continue
                if not re.fullmatch(r"[A-Za-z_]\w*", name):
                    status.setText(
                        f"'{name}' isn't a usable name — letters, "
                        "digits and underscores, not starting "
                        "with a digit.")
                    return
                if name in new_constants:
                    status.setText(f"'{name}' is listed twice.")
                    return
                try:
                    value = float(raw_value)
                except ValueError:
                    status.setText(f"'{name}' needs a numeric value.")
                    return
                new_constants[name] = {
                    "value": value, "note": record["note"].text().strip()}
            new_contexts = {}
            for ctx_name, box in context_boxes.items():
                overrides = {}
                for line in box.toPlainText().splitlines():
                    line = line.strip()
                    if not line:
                        continue
                    match = re.fullmatch(
                        r"([A-Za-z_]\w*)\s*[=:]\s*(-?[\d.]+)", line)
                    if not match:
                        status.setText(
                            f"{ctx_name}: can't read '{line}' — "
                            "use name = value.")
                        return
                    overrides[match.group(1)] = float(match.group(2))
                new_contexts[ctx_name] = overrides
            for key, val in self.contexts.items():
                new_contexts.setdefault(key, val)
            self.constants = new_constants
            self.contexts = new_contexts
            if self.context_name not in self.contexts:
                self.context_name = ""
            self._save_state()
            self._refresh_context_button()
            self.update_result()
            win.close()

        save_btn = QPushButton("Save constants")
        save_btn.setObjectName("accent")
        save_btn.clicked.connect(save)
        buttons_row.addWidget(save_btn)
        layout.addLayout(buttons_row)
        win.show()

    def _open_profile(self):
        profile = dict(self._state.get("profile") or {})
        win = self._dialog("profile", "My Profile", 380, 360)
        if win is None:
            return
        layout = QVBoxLayout(win)
        layout.setContentsMargins(16, 14, 16, 14)
        info = QLabel(
            "Prefills the Body calculators — weight, height, age and "
            "sex, so you're not typing them into every tool.")
        info.setObjectName("about")
        info.setWordWrap(True)
        layout.addWidget(info)
        sex_combo = QComboBox()
        sex_combo.addItems(["Male", "Female"])
        sex_combo.setCurrentText(profile.get("Sex", "Male"))
        layout.addWidget(sex_combo)
        entries = {}
        for label in ("Weight (kg)", "Height (cm)", "Age"):
            entry = QLineEdit()
            entry.setPlaceholderText(label)
            if profile.get(label):
                entry.setText(str(profile[label]))
            layout.addWidget(entry)
            entries[label] = entry

        def save():
            saved = {"Sex": sex_combo.currentText()}
            for label, entry in entries.items():
                raw = entry.text().strip()
                if raw:
                    try:
                        saved[label] = float(raw)
                    except ValueError:
                        pass
            self._state["profile"] = saved
            self._save_state()
            win.close()
            self._apply_profile()
            self.update_result()

        save_btn = QPushButton("Save profile")
        save_btn.setObjectName("accent")
        save_btn.clicked.connect(save)
        layout.addWidget(save_btn)
        layout.addStretch(1)
        win.show()

    def _open_presets(self):
        presets = self._state.get("presets", {})
        win = self._dialog("presets", "Presets", 460, 480)
        if win is None:
            return
        layout = QVBoxLayout(win)
        layout.setContentsMargins(14, 12, 14, 12)
        info = QLabel("Saved input combinations — one click restores "
                      "the tool exactly as you left it.")
        info.setObjectName("about")
        info.setWordWrap(True)
        layout.addWidget(info)
        listing = QListWidget()
        names = sorted(presets)
        for name in names:
            preset = presets[name]
            listing.addItem(f"{name}   ·   {preset['item']}")
        layout.addWidget(listing, 1)
        name_entry = QLineEdit()
        name_entry.setPlaceholderText("Name for the current inputs…")
        layout.addWidget(name_entry)

        def apply(_item=None):
            row = listing.currentRow()
            if row < 0:
                return
            preset = presets[names[row]]
            win.close()
            self._jump_to(preset["mode"], preset["item"])
            self._apply_snapshot(preset.get("inputs"))
            self.update_result()

        def save():
            name = name_entry.text().strip()
            if not name:
                return
            self._persist_now()
            presets[name] = {"mode": self.mode, "item": self.selection,
                             "inputs": self._snapshot_inputs()}
            self._state["presets"] = presets
            self._save_state()
            win.close()
            self._open_presets()

        def delete():
            row = listing.currentRow()
            if row < 0:
                return
            presets.pop(names[row], None)
            self._state["presets"] = presets
            self._save_state()
            win.close()
            self._open_presets()

        row_layout = QHBoxLayout()
        for text, command in (("Apply", apply), ("Save current", save),
                              ("Delete", delete)):
            btn = QPushButton(text)
            btn.clicked.connect(command)
            row_layout.addWidget(btn)
        row_layout.addStretch(1)
        layout.addLayout(row_layout)
        listing.itemDoubleClicked.connect(apply)
        win.show()

    def _open_chain(self):
        number = self._readout_number(self.readout.text())
        if number is None:
            return
        value = f"{number:.10g}"
        targets = []
        for mode, book in MODE_BOOKS.items():
            for item, spec in book.items():
                if mode == self.mode and item == self.selection:
                    continue
                for field in spec["fields"]:
                    if field["type"] == "number":
                        targets.append((mode, item, field["label"]))
        # Engineering categories and the Currency Converter are valid
        # chain targets too
        for category in CATEGORIES:
            if category == PAIR_CATEGORY:
                continue
            if not (self.mode == "Engineering" and
                    self.selection == category):
                targets.append(("Engineering", category, "Value"))
        if not (self.mode == "Money" and self.selection == CURRENCY_ITEM):
            targets.append(("Money", CURRENCY_ITEM, "Amount"))
        win = self._dialog("chain", "Use result in…", 540, 460)
        if win is None:
            return
        layout = QVBoxLayout(win)
        layout.setContentsMargins(14, 12, 14, 14)
        layout.addWidget(QLabel(f"Send {value} into:"))
        filter_entry = QLineEdit()
        filter_entry.setPlaceholderText("Filter targets…")
        layout.addWidget(filter_entry)
        listing = QListWidget()
        layout.addWidget(listing, 1)
        shown = list(targets)

        def render():
            query = filter_entry.text().strip().lower()
            shown.clear()
            shown.extend(t for t in targets
                         if query in f"{t[1]} {t[2]} {t[0]}".lower())
            listing.clear()
            for mode, item, label in shown:
                listing.addItem(f"{item} · {label}   ({mode})")
            if listing.count():
                listing.setCurrentRow(0)

        filter_entry.textChanged.connect(lambda _t: render())
        render()

        def activate(_item=None):
            row = listing.currentRow()
            if row < 0:
                return
            mode, item, label = shown[row]
            win.close()
            self._jump_to(mode, item)
            if mode == "Engineering":
                if self.entries:
                    self.entries[0].setText(value)
            elif mode == "Money" and item == CURRENCY_ITEM:
                self.cur_amount.setText(value)
            else:
                for fw in self.calc_widgets:
                    if fw["field"]["label"] == label and \
                            fw["kind"] == "number":
                        fw["edit"].setText(value)
                        break
            self._sync_all_sliders()
            self.update_result()

        listing.itemDoubleClicked.connect(activate)
        filter_entry.returnPressed.connect(activate)
        listing.itemActivated.connect(activate)
        filter_entry.setFocus()
        win.show()

    # --- history --------------------------------------------------------------------------------------

    def _open_history(self):
        win = self._dialog("history", "History", 560, 500)
        if win is None:
            return
        layout = QVBoxLayout(win)
        layout.setContentsMargins(16, 14, 16, 12)
        title = QLabel("History")
        title.setObjectName("tooltitle")
        layout.addWidget(title)
        sub = QLabel("Click an entry to restore it.")
        sub.setObjectName("about")
        layout.addWidget(sub)
        filter_entry = QLineEdit()
        filter_entry.setPlaceholderText("Filter history…")
        layout.addWidget(filter_entry)
        listing = QListWidget()
        layout.addWidget(listing, 1)
        shown = {"count": 40}
        entries_cache = []

        def render():
            listing.clear()
            entries_cache.clear()
            query = filter_entry.text().strip().lower()
            entries = [e for e in reversed(self.history)
                       if query in f"{e['item']} {e['summary']}".lower()]
            if not entries:
                listing.addItem(
                    "Nothing matches — results land here as you calculate.")
                return
            for entry in entries[:shown["count"]]:
                item = QListWidgetItem(
                    f"{entry['item']} — {entry['summary']}\n{entry['time']}")
                item.setData(Qt.UserRole, entry)
                listing.addItem(item)
                entries_cache.append(entry)
            if len(entries) > shown["count"]:
                listing.addItem(
                    f"Show more ({len(entries) - shown['count']} more)")

        def render_debounced():
            shown["count"] = 40
            QTimer.singleShot(120, render)

        filter_entry.textChanged.connect(lambda _t: render_debounced())

        def clicked(item):
            entry = item.data(Qt.UserRole)
            if entry is None:
                shown["count"] += 40
                render()
                return
            self._restore_history(entry)
            win.close()

        listing.itemClicked.connect(clicked)
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        export_btn = QPushButton("Export CSV")
        export_btn.clicked.connect(self._export_history_dialog)
        buttons.addWidget(export_btn)
        clear_btn = QPushButton("Clear history")
        self._clear_btn = clear_btn

        def clear():
            # two-click confirm: first click arms, second (within 3 s)
            # clears
            if not self._clear_armed:
                self._clear_armed = True
                clear_btn.setText("Click again to confirm")
                QTimer.singleShot(3000, self._disarm_clear)
                return
            self._clear_armed = False
            self.history = []
            self._last_log_sig = None
            self._save_state()
            win.close()

        clear_btn.clicked.connect(clear)
        buttons.addWidget(clear_btn)
        buttons.addStretch(1)
        layout.addLayout(buttons)
        render()
        win.show()

    def _disarm_clear(self):
        self._clear_armed = False
        button = getattr(self, "_clear_btn", None)
        if button is not None:
            try:
                button.setText("Clear history")
            except RuntimeError:
                pass

    def _export_history_dialog(self):
        if not self.history:
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Export history as CSV", "converter_history.csv",
            "CSV (*.csv)")
        if path:
            self._export_history(path)

    def _export_history(self, path):
        try:
            with open(path, "w", newline="", encoding="utf-8") as handle:
                writer = csv.writer(handle)
                writer.writerow(["time", "mode", "calculator", "result"])
                for entry in self.history:
                    writer.writerow([entry.get("time", ""),
                                     entry.get("mode", ""),
                                     entry.get("item", ""),
                                     entry.get("summary", "")])
        except OSError:
            self.note_label.setText(
                "Couldn't write the history export there.")

    def _restore_history(self, entry):
        self._jump_to(entry["mode"], entry["item"])
        self._apply_snapshot(entry.get("inputs"))
        self.update_result()

    # --- batch mode --------------------------------------------------------------------------------------

    def _batch_engineering(self, number, base):
        category = self.category
        try:
            if category == "Temperature":
                result = convert_temperature(number, base["from"],
                                             base["to"])
            elif category == PAIR_CATEGORY:
                return None
            else:
                result = convert(number, category, base["from"],
                                 base["to"])
        except Exception:
            return None
        return f"{self._fmt(result)} {base['to']}"

    def _open_batch(self):
        if self.mode == "Money" and self.selection == CURRENCY_ITEM:
            self.note_label.setText(
                "Batch mode doesn't cover the live currency panel.")
            return
        if self.mode == "Engineering" and \
                self.category == PAIR_CATEGORY:
            self.note_label.setText(
                "Batch mode doesn't cover the classic pairs — "
                "pick a unit category first.")
            return
        win = self._dialog("batch", f"Batch — {self.selection}",
                           660, 580)
        if win is None:
            return
        layout = QVBoxLayout(win)
        layout.setContentsMargins(16, 14, 16, 14)
        title = QLabel(f"Batch — {self.selection}")
        title.setObjectName("tooltitle")
        layout.addWidget(title)
        if self.mode == "Engineering":
            vary_options = ["Value"]
            spec = None
        else:
            spec = MODE_BOOKS[self.mode][self.selection]
            vary_options = [f["label"] for f in spec["fields"]
                            if f["type"] == "number"]
            if not vary_options:
                info = QLabel("This tool has no numeric field to vary.")
                info.setObjectName("about")
                layout.addWidget(info)
                win.show()
                return
        row = QHBoxLayout()
        row.addWidget(QLabel("Vary field"))
        vary_combo = QComboBox()
        vary_combo.addItems(vary_options)
        row.addWidget(vary_combo, 1)
        layout.addLayout(row)
        hint = QLabel("One value per line (or paste a CSV column — "
                      "the first column is used):")
        hint.setObjectName("about")
        layout.addWidget(hint)
        input_box = QPlainTextEdit()
        input_box.setFixedHeight(110)
        layout.addWidget(input_box)
        results = QListWidget()
        layout.addWidget(results, 1)
        batch_rows = []
        batch_header = {"value": None}

        def run_batch():
            results.clear()
            batch_rows.clear()
            vary = vary_combo.currentText()
            if self.mode == "Engineering":
                base = {"value": None,
                        "from": self.from_combo.currentText(),
                        "to": self.to_combo.currentText()}
            else:
                base, _valid = self._collect_values()
            for line in input_box.toPlainText().splitlines():
                cell = line.split(",")[0].strip()
                if not cell:
                    continue
                try:
                    number = float(cell)
                except ValueError:
                    results.addItem(f"{cell}  →  (not a number)")
                    batch_rows.append([cell, "not a number"])
                    continue
                if self.mode == "Engineering":
                    headline = self._batch_engineering(number, base)
                    rows_out = []
                else:
                    trial = dict(base)
                    trial[vary] = number
                    try:
                        out = spec["compute"](trial, self._fmt)
                    except Exception:
                        out = None
                    if out is None:
                        headline, rows_out = None, []
                    else:
                        headline = f"{out[0]} {out[1]}".strip()
                        rows_out = list(out[2])
                        names = out[4] if len(out) == 5 else spec["rows"]
                        batch_header["value"] = [vary, "Result"] + \
                            list(names)
                if headline is None:
                    results.addItem(f"{cell}  →  —")
                    batch_rows.append([cell, "—"])
                else:
                    results.addItem(f"{cell}  →  {headline}")
                    batch_rows.append([cell, headline] + rows_out)

        def batch_csv(header):
            buffer = io.StringIO()
            writer = csv.writer(buffer)
            writer.writerow(header)
            writer.writerows(batch_rows)
            return buffer.getvalue()

        def current_header():
            if self.mode == "Engineering":
                return ["Value", "Result"]
            return batch_header["value"] or \
                [vary_combo.currentText(), "Result"] + list(spec["rows"])

        def copy_csv():
            if batch_rows:
                QGuiApplication.clipboard().setText(
                    batch_csv(current_header()))

        def export_csv():
            if not batch_rows:
                return
            path, _ = QFileDialog.getSaveFileName(
                win, "Export batch results", "unitbox_batch.csv",
                "CSV (*.csv)")
            if not path:
                return
            try:
                Path(path).write_text(batch_csv(current_header()),
                                      encoding="utf-8")
            except OSError:
                pass

        buttons = QHBoxLayout()
        run_btn = QPushButton("Run")
        run_btn.setObjectName("accent")
        run_btn.clicked.connect(run_batch)
        buttons.addWidget(run_btn)
        copy_btn = QPushButton("Copy CSV")
        copy_btn.clicked.connect(copy_csv)
        buttons.addWidget(copy_btn)
        export_btn = QPushButton("Export CSV…")
        export_btn.clicked.connect(export_csv)
        buttons.addWidget(export_btn)
        buttons.addStretch(1)
        layout.addLayout(buttons)
        input_box.setFocus()
        win.show()

    # --- scratchpad --------------------------------------------------------------------------------------

    def _open_scratchpad(self):
        win = self._dialog("scratchpad", "Scratchpad", 560, 520)
        if win is None:
            return
        layout = QVBoxLayout(win)
        layout.setContentsMargins(14, 12, 14, 14)
        title = QLabel("Scratchpad")
        title.setObjectName("tooltitle")
        layout.addWidget(title)
        info = QLabel(
            "One calculation per line. Set variables (d = 12 mm), "
            "convert (d in m), use your constants — results appear "
            "on the right as you type.")
        info.setObjectName("about")
        info.setWordWrap(True)
        layout.addWidget(info)
        panes = QHBoxLayout()
        box = QPlainTextEdit()
        out = QPlainTextEdit()
        out.setReadOnly(True)
        panes.addWidget(box, 1)
        panes.addWidget(out, 1)
        layout.addLayout(panes, 1)
        existing = self._state.get("scratchpad")
        if existing:
            box.setPlainText(existing)

        def evaluate():
            text = box.toPlainText()
            lines = scratchpad_results(text, self._constants_map())
            out.setPlainText("\n".join(lines))
            self._state["scratchpad"] = text
            self._save_state()

        box.textChanged.connect(evaluate)
        evaluate()
        win.show()

    # --- schedule viewer --------------------------------------------------------------------------------------

    def _open_schedule(self):
        try:
            built = self._schedule_rows()
        except Exception:
            built = None
        if built is None:
            self.note_label.setText(
                "Schedules are available for Mortgage, Loan Payment "
                "and Compound Interest — with valid inputs.")
            return
        header, rows = built
        win = self._dialog("schedule", f"{self.selection} — schedule",
                           580, 460)
        if win is None:
            return
        layout = QVBoxLayout(win)
        layout.setContentsMargins(12, 12, 12, 12)
        box = QPlainTextEdit()
        box.setReadOnly(True)
        box.setStyleSheet(
            'font-family: Consolas, "DejaVu Sans Mono", monospace;')
        lines = [f"{header[0]:<6}{header[1]:>13}{header[2]:>13}"
                 f"{header[3]:>13}{header[4]:>13}", "─" * 58]
        for row in rows:
            lines.append(f"{row[0]:<6}{row[1]:>13,.2f}{row[2]:>13,.2f}"
                         f"{row[3]:>13,.2f}{row[4]:>13,.2f}")
        box.setPlainText("\n".join(lines))
        layout.addWidget(box, 1)

        def copy_all():
            QGuiApplication.clipboard().setText("\n".join(lines))

        def export_csv():
            path, _ = QFileDialog.getSaveFileName(
                win, "Export schedule as CSV",
                f"{self.selection.replace(' ', '_')}_schedule.csv",
                "CSV (*.csv)")
            if not path:
                return
            try:
                with open(path, "w", newline="",
                          encoding="utf-8") as handle:
                    writer = csv.writer(handle)
                    writer.writerow(header)
                    writer.writerows(rows)
            except OSError:
                pass

        buttons = QHBoxLayout()
        copy_btn = QPushButton("Copy")
        copy_btn.clicked.connect(copy_all)
        buttons.addWidget(copy_btn)
        csv_btn = QPushButton("Export CSV…")
        csv_btn.clicked.connect(export_csv)
        buttons.addWidget(csv_btn)
        buttons.addStretch(1)
        layout.addLayout(buttons)
        win.show()

    # --- quick bar (Ctrl+K) --------------------------------------------------------------------------------------

    def _quick_answer(self, text):
        """Return (display, payload) for a quick expression, or None.

        Payload kinds: ('jump-convert', category, value, from_unit, to_unit)
        or ('info', None) for answers that are just shown.
        (Ported verbatim from the Tk GUI.)"""
        text = text.strip().lower()
        if not text:
            return None
        match = re.fullmatch(r"(-?[\d.]+)\s*%\s*of\s+(-?[\d.]+)", text)
        if match:
            value = float(match.group(1)) / 100 * float(match.group(2))
            return (f"{match.group(1)}% of {match.group(2)} = {value:,.6g}",
                    ("info", None))
        # live currency: "1200 gbp to usd" against the cached rates
        match = re.fullmatch(
            r"(-?[\d.]+)\s*([a-z]{3})\s+(?:in|to|->|as)\s+([a-z]{3})", text)
        if match and self.rates_cache:
            rates = self.rates_cache.get("rates") or {}
            src, dst = match.group(2).upper(), match.group(3).upper()
            if src in rates and dst in rates and rates[src]:
                amount = float(match.group(1))
                result = amount / rates[src] * rates[dst]
                return (f"{amount:g} {src} = {result:,.4g} {dst}",
                        ("jump-currency", src, dst, amount))
        # compound targets: "80 kg in st lb", "180 cm in ft in"
        match = re.fullmatch(
            r"(-?[\d.]+)\s*(kg|kilograms|g|grams)\s+(?:in|to)\s+"
            r"(?:st|stone)(?:\s*(?:lb|lbs|pounds))?", text)
        if match:
            kilos = float(match.group(1))
            if match.group(2) in ("g", "grams"):
                kilos /= 1000
            stone, pounds = kilograms_to_stone_pounds(kilos)
            return (f"{match.group(1)} {match.group(2)} = "
                    f"{stone} st {pounds} lb",
                    ("jump-convert", "Mass", kilos, "kilograms", "pounds"))
        match = re.fullmatch(
            r"(-?[\d.]+)\s*(cm|centimetres|m|metres)\s+(?:in|to)\s+"
            r"(?:ft|feet)(?:\s*(?:in|inches))?", text)
        if match:
            metres = float(match.group(1))
            if match.group(2) in ("cm", "centimetres"):
                metres /= 100
            feet, inches = metres_to_feet_inches(metres)
            return (f"{match.group(1)} {match.group(2)} = "
                    f"{feet} ft {inches:g} in",
                    ("jump-convert", "Length", metres, "metres", "feet"))
        match = re.fullmatch(
            r"(-?[\d.]+)\s*([a-zA-Z°µ0-9/ ]+?)\s+(?:in|to|->|as)\s+([a-zA-Z°µ0-9/ ]+)",
            text)
        if match:
            aliases = self._unit_aliases()
            source = aliases.get(match.group(2).strip())
            target = aliases.get(match.group(3).strip())
            # "kn" is knots, unless the other side is a force — then it's
            # kilonewtons (case is lost by the lowercasing, so use context)
            if match.group(2).strip() == "kn" and target and \
                    target[0] == "Force":
                source = ("Force", "kilonewtons")
            if match.group(3).strip() == "kn" and source and \
                    source[0] == "Force":
                target = ("Force", "kilonewtons")
            if source and target and source[0] == target[0]:
                value = float(match.group(1))
                category = source[0]
                if category == "Temperature":
                    try:
                        result = convert_temperature(value, source[1],
                                                     target[1])
                    except ValueError:
                        return None  # below absolute zero
                    display = f"{value:g} {source[1]} = {result:,.6g} {target[1]}"
                elif category == "Mass" and target[1].startswith("stone") \
                        and source[1].startswith("kilogram"):
                    stone, pounds = kilograms_to_stone_pounds(value)
                    display = f"{value:g} kg = {stone} st {pounds} lb"
                else:
                    result = convert(value, category, source[1], target[1])
                    display = f"{value:g} {source[1]} = {result:,.6g} {target[1]}"
                return (display, ("jump-convert", category, value,
                                  source[1], target[1]))
            return None
        compound = re.fullmatch(
            r"(\d+(?:\.\d+)?)\s*(?:ft|feet)\s*(\d+(?:\.\d+)?)\s*(?:in|inches)",
            text)
        if compound:
            feet, inches = float(compound.group(1)), float(compound.group(2))
            metres = feet_inches_to_metres(feet, inches)
            display = (f"{feet:g} ft {inches:g} in = {metres:,.4g} m "
                       f"({feet * 12 + inches:g} in total)")
            return (display, ("jump-convert", "Length", metres,
                              "metres", "feet"))
        compound = re.fullmatch(
            r"(\d+(?:\.\d+)?)\s*(?:st|stone)\s*(\d+(?:\.\d+)?)\s*(?:lb|lbs|pounds)",
            text)
        if compound:
            stone, pounds = float(compound.group(1)), \
                float(compound.group(2))
            kilos = stone_pounds_to_kilograms(stone, pounds)
            display = (f"{stone:g} st {pounds:g} lb = {kilos:,.4g} kg")
            return (display, ("jump-convert", "Mass", kilos,
                              "kilograms", "pounds"))
        # My Constants: a bare name answers with its value, and names
        # work inside arithmetic too (the quick bar lowercases its
        # input, so match and evaluate against lowered names)
        lowered = {name.lower(): (name, value) for name, value
                   in self._constants_map().items()}
        if text in lowered:
            original, value = lowered[text]
            note = ""
            entry = self.constants.get(original)
            if isinstance(entry, dict):
                note = entry.get("note") or ""
            display = f"{original} = {value:,.6g}"
            if note:
                display += f"  ({note})"
            return (display, ("info", None))
        arith = text.replace("^", "**")
        if re.fullmatch(r"[\d\s.+\-*/%()a-z_]+", arith) and \
                any(op in arith for op in "+-*/%"):
            try:
                value = eval_arith(
                    ast.parse(arith, mode="eval"),
                    {name: value for name, (_orig, value)
                     in lowered.items()})
                return (f"{text} = {value:,.6g}", ("info", None))
            except Exception:
                return None
        return None

    def _quick_tool_args(self, query):
        """'ohm 12 0.5' / 'bmi 85 175' / 'esteps 93 100 97.5': a tool
        name (or the start of one) plus positional numbers for its
        numeric fields, answered inline. Returns (display, payload)
        or None."""
        query = (query or "").strip().lower()
        tokens = query.split()
        if len(tokens) < 2:
            return None
        books = [(mode, item, MODE_BOOKS[mode][item])
                 for mode in MODES if mode != "Engineering"
                 for item in MODE_ITEMS[mode] if item != CURRENCY_ITEM]
        for k in range(len(tokens) - 1, 0, -1):
            candidate = " ".join(tokens[:k])
            rest = tokens[k:]
            if not all(re.fullmatch(r"-?[\d.]+", t) for t in rest):
                continue
            cand_key = re.sub(r"[^a-z0-9]", "", candidate)
            matches = [entry for entry in books
                       if entry[1].lower().startswith(candidate)
                       or re.sub(r"[^a-z0-9]", "",
                                 entry[1].lower()).startswith(cand_key)]
            if len(matches) != 1:
                continue
            mode, item, spec = matches[0]
            fields = spec["fields"]
            if any(f["type"] in ("text", "area", "date")
                   and not f.get("optional") for f in fields):
                return None
            numeric = [f for f in fields if f["type"] == "number"]
            required = [f for f in numeric if not f["optional"]]
            if not len(required) <= len(rest) <= len(numeric):
                return None
            values = {}
            for f in fields:
                if f["type"] == "choice":
                    values[f["label"]] = f["default"]
                elif f["type"] == "number":
                    values[f["label"]] = None
                elif f["type"] in ("text", "area"):
                    values[f["label"]] = f.get("default", "")
                elif f["type"] == "date":
                    values[f["label"]] = date.today()
            for f, token in zip(numeric, rest):
                values[f["label"]] = float(token)
            try:
                out = spec["compute"](values, self._fmt)
            except Exception:
                return None
            if out is None:
                return None
            headline = f"{out[0]} {out[1]}".strip()
            snapshot = {}
            for f in fields:
                if f["type"] == "date":
                    continue
                value = values[f["label"]]
                snapshot[f["label"]] = "" if value is None else \
                    f"{value:g}" if isinstance(value, float) else str(value)
            return (f"{item}: {headline}",
                    (mode, item, snapshot, headline))
        return None

    def _open_quick(self):
        win = self._dialog("quick", "Search or calculate", 600, 450)
        if win is None:
            self._quick_entry.setFocus()
            return
        layout = QVBoxLayout(win)
        layout.setContentsMargins(14, 14, 14, 14)
        entry = QLineEdit()
        entry.setPlaceholderText(
            "Try: 75 kg in lb · 20% of 85 · 12 * 9.5 · or a calculator name")
        entry.setStyleSheet("font-size: 15px; padding: 10px;")
        layout.addWidget(entry)
        listing = QListWidget()
        layout.addWidget(listing, 1)
        self._quick_entry = entry
        self._quick_rows = []
        all_items = [(mode, item) for mode in MODES
                     for item in MODE_ITEMS[mode]]

        def refresh():
            query = entry.text().strip()
            listing.clear()
            self._quick_rows = []
            tool_hit = self._quick_tool_args(query)
            if tool_hit:
                listing.addItem(f"➜  {tool_hit[0]}")
                self._quick_rows.append(
                    ("toolargs", tool_hit[1], tool_hit[0]))
            answer = self._quick_answer(query)
            if answer:
                listing.addItem(f"➜  {answer[0]}")
                self._quick_rows.append(("answer", answer[1], answer[0]))
            lowered = query.lower()
            scored = []
            if not lowered:
                # empty query: most recently used tools first
                seen = []
                for past in reversed(self.history):
                    key = (past["mode"], past["item"])
                    if key in all_items and key not in seen:
                        seen.append(key)
                for mode, item in seen[:8]:
                    scored.append((0, mode, item))
                for mode, item in all_items:
                    if (mode, item) not in seen:
                        scored.append((1, mode, item))
            for mode, item in all_items:
                if not lowered:
                    continue
                name = item.lower()
                if mode == "Engineering":
                    about = ENG_ABOUT.get(item, "")
                elif item == CURRENCY_ITEM:
                    about = "Live exchange rates for around 160 currencies."
                else:
                    about = MODE_BOOKS[mode].get(item, {}).get("about", "")
                haystack = f"{name} {mode.lower()} {about.lower()}"
                if lowered in name:
                    scored.append((0 if name.startswith(lowered) else 1,
                                   mode, item))
                elif all(part in name for part in lowered.split()):
                    scored.append((2, mode, item))
                elif all(part in haystack for part in lowered.split()):
                    # matches the description/mode: "tax", "3d print",
                    # "running" find tools whose titles lack the words
                    scored.append((3, mode, item))
            scored.sort(key=lambda row: row[0])
            for _score, mode, item in scored[:14]:
                listing.addItem(f"{item}   ·   {mode}")
                self._quick_rows.append(("item", (mode, item), None))
            if listing.count():
                listing.setCurrentRow(0)

        def activate(item=None):
            row = listing.currentRow()
            if row < 0 or row >= len(self._quick_rows):
                return
            kind, payload, display = self._quick_rows[row]
            shift = bool(QApplication.keyboardModifiers()
                         & Qt.ShiftModifier)
            win.close()
            if kind == "item":
                self._jump_to(payload[0], payload[1])
            elif kind == "toolargs":
                mode, item_name, snapshot, headline = payload
                if shift:
                    QGuiApplication.clipboard().setText(headline)
                else:
                    self._jump_to(mode, item_name)
                    self._apply_snapshot(snapshot)
                    self.update_result()
            elif kind == "answer" and payload and \
                    payload[0] == "jump-convert":
                _tag, category, value, from_unit, to_unit = payload
                self._jump_to("Engineering", category)
                if category == PAIR_CATEGORY:
                    return
                self.value_entry.setText(f"{value:g}")
                for combo, unit in ((self.from_combo, from_unit),
                                    (self.to_combo, to_unit)):
                    index = combo.findText(unit)
                    if index >= 0:
                        combo.setCurrentIndex(index)
                self.update_result()
            elif kind == "answer" and payload and \
                    payload[0] == "jump-currency":
                _tag, src, dst, amount = payload
                self._jump_to("Money", CURRENCY_ITEM)
                self.cur_amount.setText(f"{amount:g}")
                for combo, code in ((self.cur_from, src),
                                    (self.cur_to, dst)):
                    index = combo.findText(code)
                    if index >= 0:
                        combo.setCurrentIndex(index)
                self.update_result()
            elif kind == "answer" and display:
                # plain answer: Enter copies just the value;
                # Shift+Enter copies the whole equation
                text = display if shift or " = " not in display \
                    else display.rsplit(" = ", 1)[1]
                QGuiApplication.clipboard().setText(text)

        entry.textChanged.connect(lambda _t: refresh())
        entry.returnPressed.connect(activate)
        listing.itemDoubleClicked.connect(activate)
        listing.itemActivated.connect(activate)
        refresh()
        entry.setFocus()
        win.show()


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("UnitBox")
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
