"""UnitBox — graphical version (CustomTkinter).

Run with pythonw (the .pyw extension) to open it without a console window.
Dark, Apple-style interface with a category sidebar, live results, an
all-units table and matplotlib charts (breakdown and charts follow the
Details setting: automatic on large windows, or forced on/off).

Modes: Engineering (unit conversions), Body, Money, Date, Sport, Kitchen,
Maths, Workshop and Dev calculators — the calculator sets were picked
from Omni Calculator's catalogues. Each mode has its own accent colour.

Needs two packages:  py -m pip install customtkinter matplotlib
Without customtkinter a small window shows that command instead; without
matplotlib everything works except the charts.
"""

import ast
import base64
import io
import json
import re
import threading
import time
import tkinter as tk
import urllib.request
from datetime import date, datetime
from pathlib import Path

try:
    import customtkinter as ctk

    ctk.set_appearance_mode("dark")
    CTK_OK = True
except Exception:
    CTK_OK = False

try:
    import matplotlib

    matplotlib.use("Agg")
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure
    from matplotlib.ticker import FuncFormatter

    _fonts = {f.name for f in matplotlib.font_manager.fontManager.ttflist}
    matplotlib.rcParams["font.family"] = \
        "Segoe UI" if "Segoe UI" in _fonts else "DejaVu Sans"
    MPL_OK = True
except Exception:
    MPL_OK = False

from calculators import (
    BODY_CALCULATORS,
    DATE_CALCULATORS,
    DEV_CALCULATORS,
    FORMULAS,
    KITCHEN_CALCULATORS,
    MATHS_CALCULATORS,
    MONEY_CALCULATORS,
    SLIDERS,
    SPORT_CALCULATORS,
    WORKSHOP_CALCULATORS,
)
from conversion_functions import (
    TEMPERATURE_UNITS,
    UNITS,
    convert,
    convert_temperature,
    unit_aliases,
    feet_inches_to_metres,
    kilograms_to_stone_pounds,
    metres_to_feet_inches,
    stone_pounds_to_kilograms,
)

PAIR_CATEGORY = "Feet & inches, stone & pounds"
PAIRS = {
    "Metres to feet and inches": (None, "pair_m_to_ftin"),
    "Feet and inches to metres": (None, "pair_ftin_to_m"),
    "Kilograms to stone and pounds": (None, "pair_kg_to_stlb"),
    "Stone and pounds to kilograms": (None, "pair_stlb_to_kg"),
}

BG = "#1c1c1e"
SIDEBAR = "#141415"
PANEL = "#2c2c2e"
CONTROL = "#3a3a3c"
TEXT = "#ffffff"
SECONDARY = "#aeaeb2"
FAINT = "#98989d"
HOVER = "#48484a"
GRID = "#3a3a3c"

PALETTES = {
    "dark": {"BG": "#1c1c1e", "SIDEBAR": "#141415", "PANEL": "#2c2c2e",
             "CONTROL": "#3a3a3c", "TEXT": "#ffffff",
             "SECONDARY": "#aeaeb2", "FAINT": "#98989d",
             "HOVER": "#48484a", "GRID": "#3a3a3c",
             "BORDER": "#38383a"},
    "light": {"BG": "#f2f2f7", "SIDEBAR": "#e9e9ee", "PANEL": "#ffffff",
              "CONTROL": "#e2e2e8", "TEXT": "#1c1c1e",
              "SECONDARY": "#48484a", "FAINT": "#636366",
              "HOVER": "#cfcfd8", "GRID": "#d8d8de",
              "BORDER": "#d1d1d6"},
}

BORDER = "#38383a"

# Engineering defaults when the user prefers imperial first:
# category -> (from unit, to unit)
IMPERIAL_FIRST = {
    "Length": ("feet", "metres"),
    "Mass": ("pounds", "kilograms"),
    "Pressure": ("psi", "kilopascals"),
    "Power": ("horsepower (hp)", "kilowatts"),
    "Torque": ("pound-feet", "newton metres"),
    "Speed": ("miles/hour", "kilometres/hour"),
    "Volume": ("UK gallons", "litres"),
    "Force": ("pound-force", "newtons"),
    "Area": ("square feet", "square metres"),
    "Density": ("pounds per cubic foot", "kilograms per cubic metre"),
    "Flow Rate": ("US gallons per minute", "litres per second"),
    "Frequency": ("revolutions per minute", "hertz"),
}

CATEGORIES = list(UNITS) + ["Temperature", PAIR_CATEGORY]

MODES = ["Engineering", "Body", "Money", "Date", "Sport", "Kitchen", "Maths",
         "Workshop", "Dev"]
MODE_BOOKS = {
    "Body": BODY_CALCULATORS,
    "Money": MONEY_CALCULATORS,
    "Date": DATE_CALCULATORS,
    "Sport": SPORT_CALCULATORS,
    "Kitchen": KITCHEN_CALCULATORS,
    "Maths": MATHS_CALCULATORS,
    "Workshop": WORKSHOP_CALCULATORS,
    "Dev": DEV_CALCULATORS,
}
CURRENCY_ITEM = "Currency Converter"
MODE_ITEMS = {"Engineering": CATEGORIES}
MODE_ITEMS.update({mode: list(book) for mode, book in MODE_BOOKS.items()})
MODE_ITEMS["Money"] = [CURRENCY_ITEM] + MODE_ITEMS["Money"]
# (MODE_FOOTERS is defined after the custom-tools loader below, so
# its counts include any user-defined tools)

FIELD_PLACEHOLDERS = {
    "Colour": "#0A84FF or rgb(10, 132, 255)",
    "IP / CIDR": "192.168.1.10/24",
    "Cron expression": "*/15 9-17 * * 1-5",
    "Code": "e.g. 104",
    "Numbers": "e.g. 4, 8, 15, 16, 23, 42",
    "Time (HH:MM)": "HH:MM",
    "From pan size": "e.g. 20, or 20x30",
    "To pan size": "e.g. 25, or 25x35",
    "Serve at (HH:MM)": "HH:MM",
    "Resistances (Ω)": "e.g. 100, 220, 470",
    "Pie weights (%)": "e.g. 60, 25, 15",
    "Data pairs (x, y)": "one pair per line: 1, 2",
    "Target time": "MM:SS or HH:MM:SS",
    "Payments": "one per line: Alex: 42.50",
}

MODE_FOOTER_SUB = {
    "Body": "Standard clinical & coaching formulas",
    "Money": "UK tax figures: HMRC 2025/26 rates & bands",
    "Date": "Proleptic Gregorian calendar",
    "Sport": "Standard coaching formulas",
    "Kitchen": "Cup weights from standard density tables",
    "Maths": "Exact fractions where they matter",
    "Workshop": "Thermo, printing, mechanics & electrical formulas",
    "Dev": "Runs locally — nothing leaves the machine",
}

# Sidebar grouping (compaction step 3): with ~130 tools the flat
# per-mode lists got long, so each mode's tools sit under light
# section headings. Display order only — MODE_ITEMS order (and
# therefore quick-bar search, chaining and saved state) is
# untouched, and any item missing from a mode's groups (custom
# tools) is appended unheaded by _row_plan. Date stays flat: four
# tools don't need sections.
MODE_GROUPS = {
    "Engineering": [
        ("Everyday", ["Length", "Mass", "Temperature", "Area", "Volume",
                      "Speed", "Time", "Angle"]),
        ("Force & Power", ["Pressure", "Force", "Torque", "Power",
                           "Energy", "Frequency"]),
        ("Flow & Data", ["Density", "Flow Rate", "Data Storage",
                         "Data Transfer Rate"]),
        # the pair converter sits unheaded at the end (via _row_plan's
        # ungrouped append) — a heading for one item is just clutter,
        # and a group named after the mode itself only confused
    ],
    "Body": [
        ("Body & Weight", ["BMI", "Body Fat", "Ideal Weight",
                           "Weight-Loss Trajectory"]),
        ("Calories & Nutrition", ["BMR & TDEE", "Macros", "Protein",
                                  "Water Intake"]),
        ("Training & Sleep", ["Sleep Cycles"]),
    ],
    "Money": [
        ("Pay, Tax & Offers", ["UK Take-Home Pay", "Salary Converter",
                               "Pay Rise", "Graduate Offer Comparator"]),
        ("Saving & Investing", ["Compound Interest", "Savings Goal",
                                "ROI & CAGR", "Rule of 72", "Inflation",
                                "Emergency Fund", "Net Worth"]),
        ("Borrowing & Property", ["Mortgage", "Loan Payment",
                                  "Credit Card Payoff", "Stamp Duty",
                                  "Student Loan Projector"]),
        ("Everyday & Splitting", [CURRENCY_ITEM,
                                  "Discount & VAT", "Unit Price",
                                  "Tip & Split", "Break-Even",
                                  "Club Treasurer Splitter",
                                  "Bill Settler", "Journey Cost"]),
    ],
    "Sport": [
        ("Running & Fitness", ["Pace", "Race Splits", "Race Predictor",
                               "VO2 Max", "Heart Rate Zones",
                               "Calories Burned"]),
        ("Football & Fantasy", ["Passer Rating", "Fantasy Points",
                                "Kicking & Punting"]),
        ("Gym & Ratings", ["Plate Loader", "One-Rep Max",
                           "Elo Rating"]),
    ],
    "Kitchen": [
        ("Conversion & Scaling", ["Grams to Cups", "Oven Temperature",
                                  "Recipe Scaler", "Baker's Percentages",
                                  "Air Fryer Converter"]),
        ("Cooking & Prep", ["Rice & Pasta", "Roast Timer",
                            "Meal-Prep Splitter"]),
    ],
    "Maths": [
        ("Numbers & Algebra", ["Fraction", "Ratio", "Percentage",
                               "GCD & LCM", "Combinations",
                               "Quadratic Solver"]),
        ("Geometry & Data", ["Pythagoras", "Section Properties",
                             "Statistics", "Linear Regression"]),
    ],
    "Workshop": [
        ("Thermo & Fluids", ["Brayton Cycle", "Compressible Flow",
                             "Heat Exchanger (LMTD & NTU)",
                             "Flue Gas & FGR"]),
        ("3D Printing", ["Filament & Spool", "Print Job Cost",
                         "Volumetric Flow", "E-Steps Calibration",
                         "Input Shaper & PA"]),
        ("Mechanics", ["Thread & Tap Drill", "Bolt Torque & Preload",
                       "Gear Ratio", "Stress & Safety Factor",
                       "Beam Bending"]),
        ("Electrical", ["Ohm's Law", "Voltage Divider", "LED Resistor",
                        "Resistor Code", "Resistors in Series / Parallel",
                        "RC Filter Cutoff", "Capacitor Code", "555 Timer",
                        "Battery Runtime", "Wire Gauge (AWG)",
                        "Electricity Cost"]),
        ("DIY & Home", ["Paint Calculator", "Concrete Calculator",
                        "Tile & Flooring Estimator", "Fuel Economy"]),
    ],
    "Dev": [
        ("Text & Encoding", ["Colour Converter", "Base64 / URL Codec",
                             "Character Info", "Hash"]),
        ("Time & Data", ["Unix Timestamp", "Cron Explainer",
                         "Transfer Time"]),
        ("Numbers & Network", ["Bitwise", "Base Converter",
                               "CIDR / Subnet"]),
    ],
}

# Each mode gets its own accent colour (Apple system colours)
THEMES = {
    "Engineering": ("#0a84ff", "#0060df"),   # system blue
    "Body": ("#30d158", "#1f9d43"),          # system green
    "Money": ("#ff9f0a", "#cc7a00"),         # system orange
    "Date": ("#ff453a", "#d92c20"),          # system red
    "Sport": ("#bf5af2", "#9d2ee0"),         # system purple
    "Kitchen": ("#ff375f", "#d92050"),       # system pink
    "Maths": ("#30b0c7", "#1f8a9e"),         # teal
    "Workshop": ("#5e5ce6", "#46449e"),      # system indigo
    "Dev": ("#64d2ff", "#3aa7d6"),           # system sky blue
}

# Darker variants for the light theme: the dark-theme accents sit
# at 1.7–2.6:1 against white panels — too faint wherever the accent
# is drawn on the panel itself (chart lines especially). These are
# the same hues taken down to shades that hold up on white.
LIGHT_THEMES = {
    "Engineering": ("#0060df", "#004fc4"),
    "Body": ("#1f9d43", "#177a35"),
    "Money": ("#cc7a00", "#a36200"),
    "Date": ("#d92c20", "#b02318"),
    "Sport": ("#9d2ee0", "#7f27bd"),
    "Kitchen": ("#d92050", "#b01a44"),
    "Maths": ("#1f8a9e", "#176b7d"),
    "Workshop": ("#46449e", "#37357f"),
    "Dev": ("#1a759e", "#145a7c"),
}


def mode_accents(mode, theme):
    """(accent, pressed accent) for a mode in the resolved theme."""
    return (LIGHT_THEMES if theme == "light" else THEMES)[mode]

def on_accent(colour):
    """Readable text colour on a mode accent, by WCAG relative
    luminance: dark text wherever it beats white on contrast (the old
    Rec.601 luma threshold left white text at ~3.5:1 on the blue, red,
    purple and pink accents — under the 4.5:1 AA line)."""
    def linear(channel):
        c = channel / 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = (int(colour[i:i + 2], 16) for i in (1, 3, 5))
    luminance = 0.2126 * linear(r) + 0.7152 * linear(g) + 0.0722 * linear(b)
    return "#141415" if luminance > 0.179 else "white"


STATE_PATH = Path(__file__).with_name("converter_state.json")
FALLBACK_STATE_PATH = Path.home() / ".converter" / "converter_state.json"

# user-defined tools from custom_tools.json, kept beside the state
# file: merged into the books (and the item lists rebuilt) so they get
# pins, history, presets and chaining like any built-in tool. Look
# beside the fallback state too — on a read-only install the state
# lives there, and the tools file belongs with it.
try:
    from calculators import load_custom_tools as _load_custom_tools
    _custom_path = STATE_PATH.with_name("custom_tools.json")
    if not _custom_path.exists():
        _fallback_custom = FALLBACK_STATE_PATH.with_name(
            "custom_tools.json")
        if _fallback_custom.exists():
            _custom_path = _fallback_custom
    for _mode, _tools in _load_custom_tools(_custom_path).items():
        if _mode in MODE_BOOKS:
            MODE_BOOKS[_mode].update(_tools)
    MODE_ITEMS.update({mode: list(book)
                       for mode, book in MODE_BOOKS.items()})
    MODE_ITEMS["Money"] = [CURRENCY_ITEM] + MODE_ITEMS["Money"]
except Exception:
    pass

MODE_FOOTERS = {
    "Engineering": None,  # built from the unit tables
    "Body": f"{len(BODY_CALCULATORS)} health & fitness calculators",
    "Money": f"{len(MONEY_CALCULATORS) + 1} finance calculators",
    "Date": f"{len(DATE_CALCULATORS)} date & time calculators",
    "Sport": f"{len(SPORT_CALCULATORS)} sport calculators",
    "Kitchen": f"{len(KITCHEN_CALCULATORS)} kitchen calculators",
    "Maths": f"{len(MATHS_CALCULATORS)} maths calculators",
    "Workshop": f"{len(WORKSHOP_CALCULATORS)} bench calculators",
    "Dev": f"{len(DEV_CALCULATORS)} developer tools",
}


class _FormulaDict(dict):
    """format_map mapping that renders a missing (blank optional) field
    as — instead of raising KeyError."""

    def __missing__(self, key):
        return "—"


# --- compaction migration ---------------------------------------------------
# The Dec 2026 compaction trimmed four tools and merged six pairs.
# State (pins, history, presets, notes, saved inputs) is keyed
# "Mode:Tool", so old keys are remapped on load — nothing the user
# saved is lost. State belonging to trimmed tools is dropped: its
# pins and presets would point at tools that no longer exist.
# Table order matters for saved inputs: when two old tools land on
# one merged tool, the source listed first wins field collisions
# (its fields are the superset, or the surviving half of the pair).
# The audit #5 follow-up folded Mortgage Overpayment into Mortgage
# and rehoused three tools (Base Converter, One-Rep Max, Percentage)
# — plain key remaps, no field renames: their labels match the
# surviving tools' exactly.

STATE_KEY_REMAPS = {
    "Body:TDEE & Calories": "Body:BMR & TDEE",
    "Body:BMR": "Body:BMR & TDEE",
    "Body:Weight Change": "Body:Weight-Loss Trajectory",
    "Money:VAT": "Money:Discount & VAT",
    "Money:ROI": "Money:ROI & CAGR",
    "Money:CAGR": "Money:ROI & CAGR",
    "Workshop:Filament Cost": "Workshop:Filament & Spool",
    "Workshop:Filament Length & Spool": "Workshop:Filament & Spool",
    "Workshop:Resistor Finder": "Workshop:Resistor Code",
    "Money:Mortgage Overpayment": "Money:Mortgage",
    "Maths:Base Converter": "Dev:Base Converter",
    "Body:One-Rep Max": "Sport:One-Rep Max",
    "Money:Percentage": "Maths:Percentage",
}

STATE_KEY_DROPS = {"Sport:Steps", "Workshop:Board Feet",
                   "Workshop:Square Footage", "Dev:Generator"}

# field labels that changed name inside a tool's snapshot — mostly
# merged tools, plus E-Steps, whose first box was relabelled when it
# gained the Klipper direction (the tool itself survived)
_SNAPSHOT_RENAMES = {
    "Money:VAT": {"Amount (£)": "Price (£)"},
    "Money:CAGR": {"Start value (£)": "Amount invested (£)",
                   "End value (£)": "Amount returned (£)",
                   "Years": "Years held (optional)"},
    "Workshop:Filament Length & Spool": {"Weight (g)":
                                         "Filament used (g)"},
    "Workshop:E-Steps Calibration": {
        "Current E-steps": "Current E-steps / rotation_distance"},
}

# mode/direction markers so a restored snapshot opens the merged
# tool in the shape the user last used the old one in
_SNAPSHOT_MARKERS = {
    "Body:Weight Change": {"Mode": "Change between two weights"},
    "Workshop:Resistor Finder": {"Direction": "Value → bands"},
}


def _remap_snapshot(old_key, snapshot):
    if not isinstance(snapshot, dict):
        return snapshot
    out = dict(snapshot)
    for before, after in _SNAPSHOT_RENAMES.get(old_key, {}).items():
        if before in out and after not in out:
            out[after] = out.pop(before)
        else:
            out.pop(before, None)
    for label, value in _SNAPSHOT_MARKERS.get(old_key, {}).items():
        out[label] = value
    return out


def _migrate_inputs(inputs):
    out = {}
    surviving = {key for key in inputs
                 if key not in STATE_KEY_REMAPS
                 and key not in STATE_KEY_DROPS}
    # surviving tools' own snapshots first (highest priority)
    for key, snap in inputs.items():
        if key in surviving:
            if key in _SNAPSHOT_RENAMES:
                snap = _remap_snapshot(key, snap)
            out[key] = snap
    # then the remapped sources, field by field, in table order
    for old_key, new_key in STATE_KEY_REMAPS.items():
        if old_key not in inputs:
            continue
        snap = _remap_snapshot(old_key, inputs[old_key])
        if not isinstance(snap, dict):
            out.setdefault(new_key, snap)
            continue
        if new_key in surviving:
            # the surviving tool's own snapshot is in charge: a
            # merged-in source's mode/direction marker must not
            # hijack it (a Resistor Finder snapshot used to flip a
            # bands-first Resistor Code snapshot to Value → bands,
            # a direction the user never chose for that tool)
            for label in _SNAPSHOT_MARKERS.get(old_key, {}):
                snap.pop(label, None)
        merged = dict(out.get(new_key) or {})
        for label, value in snap.items():
            merged.setdefault(label, value)
        out[new_key] = merged
    return out


def migrate_state_keys(data):
    """Remap tool-keyed state from before the compaction, in place."""
    if not isinstance(data, dict):
        return data
    if isinstance(data.get("pins"), list):
        pins = []
        for key in data["pins"]:
            if key in STATE_KEY_DROPS:
                continue
            new = STATE_KEY_REMAPS.get(key, key)
            if new not in pins:
                pins.append(new)
        data["pins"] = pins
    if isinstance(data.get("pin_groups"), dict):
        groups = {}
        for key, group in data["pin_groups"].items():
            if key not in STATE_KEY_DROPS:
                groups.setdefault(STATE_KEY_REMAPS.get(key, key), group)
        data["pin_groups"] = groups
    if isinstance(data.get("notes"), dict):
        notes = {}
        for key, text in data["notes"].items():
            if key in STATE_KEY_DROPS:
                continue
            new = STATE_KEY_REMAPS.get(key, key)
            if new in notes and notes[new] != text:
                notes[new] = notes[new] + "\n" + text
            else:
                notes.setdefault(new, text)
        data["notes"] = notes
    if isinstance(data.get("inputs"), dict):
        data["inputs"] = _migrate_inputs(data["inputs"])
    if isinstance(data.get("history"), list):
        history = []
        for entry in data["history"]:
            if not isinstance(entry, dict):
                continue
            key = f"{entry.get('mode')}:{entry.get('item')}"
            if key in STATE_KEY_DROPS:
                continue
            new = STATE_KEY_REMAPS.get(key)
            if new:
                mode, _, item = new.partition(":")
                entry = {**entry, "mode": mode, "item": item}
            if (new or key in _SNAPSHOT_RENAMES) and \
                    isinstance(entry.get("inputs"), dict):
                # the snapshot inside a history entry needs the same
                # field renames and markers as a preset's — without
                # them, restoring the entry drops renamed fields
                entry = {**entry, "inputs": _remap_snapshot(
                    key, entry["inputs"])}
            history.append(entry)
        data["history"] = history
    if isinstance(data.get("presets"), dict):
        presets = {}
        for name, preset in data["presets"].items():
            if not isinstance(preset, dict):
                continue
            key = f"{preset.get('mode')}:{preset.get('item')}"
            if key in STATE_KEY_DROPS:
                continue
            new = STATE_KEY_REMAPS.get(key)
            if new:
                mode, _, item = new.partition(":")
                preset = {**preset, "mode": mode, "item": item}
            if (new or key in _SNAPSHOT_RENAMES) and \
                    isinstance(preset.get("inputs"), dict):
                preset = {**preset, "inputs": _remap_snapshot(
                    key, preset["inputs"])}
            presets[name] = preset
        data["presets"] = presets
    last_key = f"{data.get('last_mode')}:{data.get('last_item')}"
    if last_key in STATE_KEY_DROPS:
        data.pop("last_item", None)
    elif last_key in STATE_KEY_REMAPS:
        mode, _, item = STATE_KEY_REMAPS[last_key].partition(":")
        data["last_mode"], data["last_item"] = mode, item
    return data


CURRENCIES = ["GBP", "USD", "EUR", "JPY", "AUD", "CAD", "CHF", "CNY", "INR",
              "NZD", "SEK", "NOK", "DKK", "PLN", "HKD", "SGD"]

CURRENCY_NAMES = {
    "GBP": "British Pound", "USD": "US Dollar", "EUR": "Euro",
    "JPY": "Japanese Yen", "AUD": "Australian Dollar",
    "CAD": "Canadian Dollar", "CHF": "Swiss Franc",
    "CNY": "Chinese Yuan", "INR": "Indian Rupee",
    "NZD": "New Zealand Dollar", "SEK": "Swedish Krona",
    "NOK": "Norwegian Krone", "DKK": "Danish Krone",
    "PLN": "Polish Zloty", "HKD": "Hong Kong Dollar",
    "SGD": "Singapore Dollar", "KRW": "South Korean Won",
    "MXN": "Mexican Peso", "BRL": "Brazilian Real",
    "ZAR": "South African Rand", "TRY": "Turkish Lira",
    "AED": "UAE Dirham", "THB": "Thai Baht", "IDR": "Indonesian Rupiah",
    "MYR": "Malaysian Ringgit", "PHP": "Philippine Peso",
    "CZK": "Czech Koruna", "HUF": "Hungarian Forint",
    "ISK": "Icelandic Krona", "ILS": "Israeli Shekel",
    "RUB": "Russian Ruble", "UAH": "Ukrainian Hryvnia",
}

# One-line summary per engineering category, shown under the panel
ENG_ABOUT = {
    "Length": "Distances and sizes, metric and imperial — exact SI-based factors.",
    "Mass": "Weights from grams to tonnes, including stone for body weight.",
    "Pressure": "Tyres, hydraulics and weather — pascals, bar, psi and atmospheres.",
    "Power": "Engines and motors — watts, kilowatts, horsepower and metric PS.",
    "Torque": "Spanners and engines — newton metres and pound-feet.",
    "Speed": "Metres per second, km/h, mph and knots.",
    "Volume": "Liquids and tanks — litres, UK and US gallons, UK pints.",
    "Energy": "Joules, kilowatt-hours, calories and BTU.",
    "Force": "Newtons, kilonewtons and pounds-force.",
    "Angle": "Degrees, radians and full revolutions.",
    "Area": "Floor space, land and plots — square metres to acres and hectares.",
    "Data Storage": "Bytes and bits, decimal (KB, MB) and binary (KiB, MiB) side by side.",
    "Density": "How heavy a volume is — water is 1,000 kg/m³, or 1 g/cm³.",
    "Flow Rate": "Pumps, taps and ventilation — litres per second to CFM.",
    "Frequency": "Hertz to gigahertz, plus revolutions per minute.",
    "Time": "Nanoseconds to years — timing, durations and delays.",
    "Data Transfer Rate": "Bits vs bytes per second, decimal and binary — "
                          "why your 100 Mbps line downloads at 12.5 MB/s.",
    "Temperature": "Celsius, Fahrenheit and kelvin — offset scales, handled exactly.",
    PAIR_CATEGORY: "The two classic pairs: metres as feet and inches, "
                   "kilograms as stone and pounds.",
}


class ConverterApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("UnitBox")
        self.geometry("1080x720")
        self.minsize(980, 660)
        self.configure(fg_color=BG)

        self.mode = "Engineering"
        self.category = "Pressure"
        self.selection = "Pressure"
        # persisted state: pins, history, last inputs, currency rates
        self._state = self._load_state()
        saved_geometry = self._state.get("geometry")
        if saved_geometry:
            # signed offsets need a real parse: a maximised window saves
            # e.g. "1739x907+-8+-8", which the old split-on-"+" turned
            # into empty strings and threw the geometry away
            match = re.fullmatch(r"(\d+)x(\d+)([+-]\d+)([+-]\d+)",
                                 saved_geometry)
            if match:
                width, height = int(match.group(1)), \
                    int(match.group(2))
                x, y = int(match.group(3)), int(match.group(4))
                # only restore if the saved position is on a current
                # screen (monitors come and go) — measured against
                # the virtual desktop, so a monitor left of or above
                # the primary (negative coordinates) still counts
                vx, vy = self.winfo_vrootx(), self.winfo_vrooty()
                vw = self.winfo_vrootwidth()
                vh = self.winfo_vrootheight()
                if vx - 50 < x < vx + vw - 100 and \
                        vy - 50 < y < vy + vh - 60 and \
                        900 <= width <= 4000 and \
                        600 <= height <= 4000:
                    self.geometry(saved_geometry)
            if self._state.get("zoomed"):
                try:
                    self.state("zoomed")
                except tk.TclError:
                    pass
        if self._state.get("topmost"):
            self.attributes("-topmost", True)
        if self._resolved_theme() == "light":
            globals().update(PALETTES["light"])
            self.configure(fg_color=BG)
            ctk.set_appearance_mode("light")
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
        self._const_win = None
        self._note_after = None
        self._batch_win = None
        self._scratch_win = None
        self.saved_inputs = self._state.get("inputs", {})
        self.rates_cache = self._state.get("rates")
        self._rates_fetching = False
        self._persist_after = None
        self._pending_summary = None
        self._currency_names = None
        self._last_table_names = []
        self._last_table_texts = None
        self._last_log_sig = None
        self._slider_pairs = []
        self._quick_win = None
        self._history_win = None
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
            # tool within it survives (the Settings cycle's "Last
            # used" choice stores nothing here at all)
            self.mode = startup
            self.selection = MODE_ITEMS[startup][0]
            if startup == "Engineering":
                self.category = self.selection
        self.accent, self.accent_press = mode_accents(
            self.mode, self._resolved_theme())
        self.places = self._state.get("places", 4)
        self.fmt_mode = self._state.get("fmt_mode", "fixed")
        self.entries = []
        self.calc_widgets = []
        self.pair_widgets = []
        self._table_visible = False
        self._current_chart = None
        self._mpl_fig = None
        self._mpl_line_data = None
        self._hover_artists = []
        self._hover_after = None
        self._chart_drawn_width = None
        self._readout_size = 34

        self.font_title = ctk.CTkFont(family="Segoe UI", size=21, weight="bold")
        self.font_section = ctk.CTkFont(family="Segoe UI", size=11, weight="bold")
        self.font_label = ctk.CTkFont(family="Segoe UI", size=13)
        self.font_entry = ctk.CTkFont(family="Segoe UI", size=15)
        self.font_note = ctk.CTkFont(family="Segoe UI", size=12)
        self.font_readout = ctk.CTkFont(family="Segoe UI Light", size=34)
        self.font_tool = ctk.CTkFont(family="Segoe UI", size=20,
                                     weight="bold")
        self.font_mono = ctk.CTkFont(family="Consolas", size=13)
        self.font_unit = ctk.CTkFont(family="Segoe UI Light", size=17)

        self.mode_var = tk.StringVar(value=self.mode)
        self.from_var = tk.StringVar(value="pascals")
        self.to_var = tk.StringVar(value="kilopascals")
        self.pair_var = tk.StringVar(value="Metres to feet and inches")

        self.build_sidebar()
        self.build_main()
        zoom = self._state.get("zoom")
        if zoom:
            try:
                ctk.set_widget_scaling(float(zoom))
            except Exception:
                pass
        self.bind("<Configure>", self._on_resize)
        self.bind_all("<Control-MouseWheel>", self._on_ctrl_wheel)
        self.bind_all("<Alt-s>", lambda _e: self._swap_shortcut())
        self.bind_all("<Alt-S>", lambda _e: self._swap_shortcut())
        for index in range(len(MODES)):
            self.bind_all(f"<Control-Key-{index + 1}>",
                          lambda _e, i=index: self._jump_mode(i))
        self.bind_all("<Control-r>", lambda _e: self.reset_current())
        self.bind_all("<Control-R>", lambda _e: self.reset_current())
        self.bind_all("<Control-p>", lambda _e: self._toggle_pin())
        self.bind_all("<Control-P>", lambda _e: self._toggle_pin())
        self.bind_all("<Control-d>", lambda _e: self._cycle_details())
        self.bind_all("<Control-D>", lambda _e: self._cycle_details())
        self.bind_all("<Control-t>", lambda _e: self._toggle_topmost())
        self.bind_all("<Control-T>", lambda _e: self._toggle_topmost())
        self.bind_all("<Control-z>", lambda _e: self._ctrl_z())
        self.bind_all("<Control-Z>", lambda _e: self._ctrl_z())
        self.bind_all("<Control-equal>", lambda _e: self._set_zoom(
            float(self._state.get("zoom", 1.0)) + 0.1))
        self.bind_all("<Control-plus>", lambda _e: self._set_zoom(
            float(self._state.get("zoom", 1.0)) + 0.1))
        self.bind_all("<Control-KP_Add>", lambda _e: self._set_zoom(
            float(self._state.get("zoom", 1.0)) + 0.1))
        self.bind_all("<Control-KP_Subtract>", lambda _e: self._set_zoom(
            float(self._state.get("zoom", 1.0)) - 0.1))
        self.bind_all("<Control-minus>", lambda _e: self._set_zoom(
            float(self._state.get("zoom", 1.0)) - 0.1))
        self.bind_all("<Control-0>", lambda _e: self._set_zoom(1.0))
        self.bind_all("<Control-Shift-Key-C>",
                      lambda _e: self.copy_result())
        self.bind_all("<Control-comma>", lambda _e: self._open_settings())
        self.bind_all("<F1>", lambda _e: self._open_shortcuts())
        self.bind_all("<Control-k>", lambda _e: self._open_quick())
        self.bind_all("<Control-K>", lambda _e: self._open_quick())
        self.bind_all("<Control-h>", lambda _e: self._open_history())
        self.bind_all("<Control-H>", lambda _e: self._open_history())
        self.bind_all("<Control-w>", lambda _e: self._open_scratchpad())
        self.bind_all("<Control-W>", lambda _e: self._open_scratchpad())
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.build_panel()
        self.update_result()
        # refresh stale currency rates in the background on launch
        if not self.rates_cache or \
                time.time() - self.rates_cache.get("fetched", 0) > 24 * 3600:
            self._fetch_rates()

    def _jump_mode(self, index):
        self.mode_var.set(MODES[index])
        self.switch_mode()

    def _open_shortcuts(self):
        win = ctk.CTkToplevel(self, fg_color=BG)
        win.title("Keyboard shortcuts")
        win.geometry("400x430")
        win.transient(self)
        win.bind("<Escape>", lambda _e: win.destroy())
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
            row = ctk.CTkFrame(win, fg_color="transparent")
            row.pack(fill="x", padx=16, pady=3)
            ctk.CTkLabel(row, text=keys, font=self.font_label,
                         text_color=TEXT, anchor="w", width=110).pack(
                             side="left")
            ctk.CTkLabel(row, text=what, font=self.font_note,
                         text_color=SECONDARY, anchor="w").pack(side="left")

    # --- persisted state --------------------------------------------------------

    @staticmethod
    def _load_state():
        candidates = []
        for path in (STATE_PATH, FALLBACK_STATE_PATH):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    candidates.append((path.stat().st_mtime, data))
            except Exception:
                continue
        if not candidates:
            return {}
        # newest wins: if the main file was read-only and saves went to
        # the fallback, the fallback is the live one — reading the main
        # file first would silently discard everything saved there
        data = max(candidates, key=lambda c: c[0])[1]
        # sanitise the enum-ish fields: a hand-edited or corrupt value
        # must not crash the theme/format/details cycling later
        if data.get("theme") not in ("dark", "light", "system"):
            data.pop("theme", None)
        if data.get("details") not in ("auto", "on", "off"):
            data.pop("details", None)
        if data.get("fmt_mode") not in ("fixed", "sci", "si"):
            data.pop("fmt_mode", None)
        if not isinstance(data.get("places", 4), int) or \
                not 0 <= data.get("places", 4) <= 8:
            data.pop("places", None)
        # remap pins/history/presets/notes/inputs saved under tool
        # names the compaction trimmed or merged away
        return migrate_state_keys(data)

    @staticmethod
    def _write_state_file(path, payload):
        """Atomic write: temp file + os.replace, so a crash mid-save
        can never truncate the real state file. The temp name carries
        the pid so two running instances can't race on one .tmp."""
        import os
        temp = path.with_suffix(f".{os.getpid()}.tmp")
        temp.write_text(payload, encoding="utf-8")
        os.replace(temp, path)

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
            "geometry": self.geometry(),
            "zoomed": self.state() == "zoomed",
        })
        payload = json.dumps(self._state)
        try:
            self._write_state_file(STATE_PATH, payload)
        except Exception:
            # the app folder may be read-only (Program Files, a bundle):
            # fall back to a per-user state file instead of losing state
            try:
                FALLBACK_STATE_PATH.parent.mkdir(parents=True,
                                                 exist_ok=True)
                self._write_state_file(FALLBACK_STATE_PATH, payload)
            except Exception:
                pass

    def _on_close(self):
        # flush a pending debounced persist, or the last <900 ms of edits
        # (and their history entry) would be lost
        if self._persist_after is not None:
            self.after_cancel(self._persist_after)
            self._persist_after = None
        self._persist_now(self._pending_summary)
        self.destroy()

    def _flush_persist(self):
        """Run any debounced persist NOW, under the tool that scheduled
        it. Switching tools first would log the old tool's summary
        against the new tool's name and inputs."""
        if self._persist_after is not None:
            try:
                self.after_cancel(self._persist_after)
            except tk.TclError:
                pass
            self._persist_after = None
            self._persist_now(self._pending_summary)

    def _schedule_persist(self, summary=None):
        """Debounced: snapshot inputs, log to history, save state."""
        self._pending_summary = summary
        if self._persist_after is not None:
            self.after_cancel(self._persist_after)
        self._persist_after = self.after(
            900, lambda: self._persist_now(summary))

    def _inputs_key(self):
        """Per-item memory key; pair conversions key per pair so each
        pair keeps its own inputs and switching pairs never reverts."""
        key = f"{self.mode}:{self.selection}"
        if self.mode == "Engineering" and \
                getattr(self, "category", None) == PAIR_CATEGORY:
            key += f":{self.pair_var.get()}"
        return key

    def _persist_now(self, summary=None):
        self._persist_after = None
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

    def _snapshot_inputs(self):
        try:
            if self.mode == "Money" and self.selection == CURRENCY_ITEM:
                return {"amount": self.cur_amount.get(),
                        "from": self.cur_from.get(), "to": self.cur_to.get(),
                        "custom": self.cur_custom.get()}
            if self.mode == "Engineering":
                if self.category == PAIR_CATEGORY:
                    snap = {"pair": self.pair_var.get()}
                    for i, entry in enumerate(self.entries):
                        snap[f"e{i}"] = entry.get()
                    return snap
                return {"value": self.value_entry.get(),
                        "from": self.from_var.get(), "to": self.to_var.get()}
            snap = {}
            for field, widget in self.calc_widgets:
                if field["type"] == "area":
                    snap[field["label"]] = widget.get("1.0", "end-1c")
                else:
                    snap[field["label"]] = widget.get()
            return snap
        except Exception:
            return None

    def _sync_all_sliders(self):
        for entry, slider in self._slider_pairs:
            self._sync_slider(entry, slider)

    def _apply_snapshot(self, snapshot):
        if not snapshot:
            return
        try:
            if self.mode == "Money" and self.selection == CURRENCY_ITEM:
                self.cur_amount.delete(0, "end")
                self.cur_amount.insert(0, snapshot.get("amount", ""))
                self.cur_from.set(snapshot.get("from", "GBP"))
                self.cur_to.set(snapshot.get("to", "USD"))
                self.cur_custom.delete(0, "end")
                self.cur_custom.insert(0, snapshot.get("custom", ""))
                return
            if self.mode == "Engineering":
                if self.category == PAIR_CATEGORY:
                    if snapshot.get("pair") and \
                            snapshot["pair"] != self.pair_var.get():
                        self.pair_var.set(snapshot["pair"])
                        self.build_panel()
                    for i, entry in enumerate(self.entries):
                        raw = snapshot.get(f"e{i}")
                        if raw is not None:
                            entry.delete(0, "end")
                            entry.insert(0, raw)
                    return
                self.value_entry.delete(0, "end")
                self.value_entry.insert(0, snapshot.get("value", ""))
                if snapshot.get("from"):
                    self.from_var.set(snapshot["from"])
                if snapshot.get("to"):
                    self.to_var.set(snapshot["to"])
                return
            for field, widget in self.calc_widgets:
                raw = snapshot.get(field["label"])
                if raw is None:
                    continue
                if field["type"] == "choice":
                    widget.set(raw)
                elif field["type"] == "area":
                    widget.delete("1.0", "end")
                    widget.insert("1.0", raw)
                else:
                    widget.delete(0, "end")
                    widget.insert(0, raw)
            # restored text doesn't fire KeyRelease, so sync slider
            # handles explicitly or they sit at the wrong value
            for entry, slider in self._slider_pairs:
                self._sync_slider(entry, slider)
        except Exception:
            pass

    def _restore_inputs(self):
        self._apply_snapshot(self.saved_inputs.get(self._inputs_key()))

    # --- layout ---------------------------------------------------------------

    def build_sidebar(self):
        bar = ctk.CTkFrame(self, width=264, fg_color=SIDEBAR, corner_radius=0)
        bar.pack(side="left", fill="y")
        bar.pack_propagate(False)

        ctk.CTkLabel(bar, text="UnitBox", font=self.font_title,
                     text_color=TEXT, anchor="w").pack(fill="x", padx=16,
                                                       pady=(16, 10))
        ctk.CTkButton(bar, text="⌕  Search or calculate…   Ctrl+K",
                      font=self.font_label, anchor="w", height=36,
                      corner_radius=9, fg_color=CONTROL,
                      hover_color=HOVER, text_color=SECONDARY,
                      command=self._open_quick).pack(fill="x", padx=16,
                                                     pady=(0, 10))
        ctk.CTkButton(bar, text="✎  Scratchpad   Ctrl+W",
                      font=self.font_label, anchor="w", height=36,
                      corner_radius=9, fg_color=CONTROL,
                      hover_color=HOVER, text_color=SECONDARY,
                      command=self._open_scratchpad).pack(
                          fill="x", padx=16, pady=(0, 10))
        # 3x3 mode pill grid: one click, each mode in its own colour
        pills = ctk.CTkFrame(bar, fg_color="transparent")
        pills.pack(padx=16, anchor="w")
        self.mode_pills = {}
        for index, mode_name in enumerate(MODES):
            pill = ctk.CTkButton(
                pills, text=mode_name, width=76, height=30, corner_radius=8,
                fg_color=CONTROL, hover_color=HOVER, text_color=TEXT,
                font=self.font_note,
                command=lambda i=index: self._jump_mode(i))
            pill.grid(row=index // 3, column=index % 3, padx=1, pady=1)
            self.mode_pills[mode_name] = pill
        self._paint_mode_pills()

        self.pins_frame = ctk.CTkFrame(bar, fg_color="transparent")
        self.pins_frame.pack(fill="x", padx=8)
        self.build_pins()

        self.side_title = ctk.CTkLabel(bar, text="CONVERT",
                                       font=self.font_section,
                                       text_color=FAINT, anchor="w")
        self.side_title.pack(fill="x", padx=16, pady=(18, 6))
        # scrollable: with 16 items in a mode, a plain frame gets squeezed
        # and its last rows collapse on shorter windows
        self.rows_frame = ctk.CTkScrollableFrame(
            bar, fg_color="transparent", width=232,
            scrollbar_button_color=CONTROL,
            scrollbar_button_hover_color=HOVER)
        self.rows_frame.pack(fill="both", expand=True, padx=8)
        self.rows = []
        self.row_headings = []
        self.build_rows()

        footer = ctk.CTkFrame(bar, fg_color="transparent")
        footer.pack(side="bottom", fill="x", padx=16, pady=12)
        settings_row = ctk.CTkFrame(footer, fg_color="transparent")
        settings_row.pack(fill="x", pady=(0, 10))
        ctk.CTkButton(settings_row, text="⚙ Settings…", height=32,
                      corner_radius=8, fg_color=CONTROL, hover_color=HOVER,
                      text_color=TEXT, font=self.font_label,
                      command=self._open_settings).pack(side="left",
                                                        fill="x",
                                                        expand=True)
        ctk.CTkButton(settings_row, text="Presets…", height=32, width=92,
                      corner_radius=8, fg_color=CONTROL, hover_color=HOVER,
                      text_color=TEXT, font=self.font_label,
                      command=self._open_presets).pack(side="left",
                                                       padx=(8, 0))
        self.context_button = ctk.CTkButton(
            footer, text="", height=30, corner_radius=8,
            fg_color="transparent", hover_color=CONTROL,
            text_color=SECONDARY, font=self.font_note, anchor="w",
            command=self._cycle_context)
        self.context_button.pack(fill="x", pady=(0, 8))
        self._refresh_context_button()
        self.footer_line1 = ctk.CTkLabel(footer, text="", font=self.font_note,
                                         text_color=FAINT, anchor="w")
        self.footer_line1.pack(fill="x")
        self.footer_line2 = ctk.CTkLabel(footer, text="",
                                         font=self.font_note, text_color=FAINT,
                                         anchor="w")
        self.footer_line2.pack(fill="x")
        self.update_footer()

    def _paint_mode_pills(self):
        for mode_name, pill in self.mode_pills.items():
            if mode_name == self.mode:
                accent, press = mode_accents(
                    mode_name, self._resolved_theme())
                pill.configure(fg_color=accent, hover_color=press,
                               text_color=on_accent(accent))
            else:
                pill.configure(fg_color=CONTROL, hover_color=HOVER,
                               text_color=TEXT)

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
        for row in self.rows:
            row.destroy()
        self.rows = []
        for heading in self.row_headings:
            heading.destroy()
        self.row_headings = []
        for kind, value in self._row_plan():
            if kind == "group":
                label = ctk.CTkLabel(
                    self.rows_frame, text=value.upper(),
                    font=self.font_section, text_color=FAINT, anchor="w")
                label.pack(fill="x", padx=8, pady=(12, 2))
                self.row_headings.append(label)
                continue
            button = ctk.CTkButton(
                self.rows_frame, text=value, font=self.font_label,
                anchor="w", height=34, corner_radius=8,
                fg_color="transparent", hover_color=CONTROL,
                text_color=TEXT,
                command=lambda n=value: self.select_item(n))
            button.pack(fill="x", pady=1)
            self.rows.append(button)
        self.paint_rows()

    def build_pins(self):
        for child in self.pins_frame.winfo_children():
            child.destroy()
        if not self.pins:
            # an empty CTkFrame still claims its default 200px height —
            # un-pack it entirely so it leaves no gap in the sidebar
            self.pins_frame.pack_forget()
            return
        if not self.pins_frame.winfo_manager():
            try:
                self.pins_frame.pack(fill="x", padx=8, before=self.side_title)
            except (tk.TclError, AttributeError):
                self.pins_frame.pack(fill="x", padx=8)
        ctk.CTkLabel(self.pins_frame, text="PINNED", font=self.font_section,
                     text_color=FAINT, anchor="w").pack(fill="x", padx=8,
                                                        pady=(14, 4))
        # pin groups: a segmented filter above the list once any pin
        # carries a group (right-click a pin to assign one)
        groups = sorted({g for g in self.pin_groups.values() if g})
        visible = self.pins
        if groups:
            if self.pin_group_filter and \
                    self.pin_group_filter not in groups:
                self.pin_group_filter = ""
            seg = ctk.CTkSegmentedButton(
                self.pins_frame, values=["All"] + groups,
                font=self.font_note, height=26, corner_radius=8,
                fg_color=CONTROL, selected_color=self.accent,
                selected_hover_color=self.accent_press,
                unselected_color=CONTROL, unselected_hover_color=HOVER,
                text_color=TEXT,
                command=self._set_pin_group_filter)
            seg.set(self.pin_group_filter or "All")
            seg.pack(fill="x", padx=8, pady=(0, 4))
            if self.pin_group_filter:
                visible = [p for p in self.pins
                           if self.pin_groups.get(p) ==
                           self.pin_group_filter]
                if not visible:
                    visible = self.pins
        for pin in visible:
            mode, _, item = pin.partition(":")
            button = ctk.CTkButton(
                self.pins_frame, text=f"★  {item}  ·  {mode}",
                font=self.font_label,
                anchor="w", height=30, corner_radius=8, fg_color="transparent",
                hover_color=CONTROL, text_color=SECONDARY,
                command=lambda m=mode, i=item: self._jump_to(m, i))
            button.pack(fill="x", pady=1)
            button.bind("<Button-3>", lambda event, p=pin:
                        self._pin_menu(event, p))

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

    def _new_pin_group(self, pin):
        existing = sorted({g for g in self.pin_groups.values() if g})
        win = ctk.CTkToplevel(self, fg_color=BG)
        win.title("New pin group")
        win.geometry("320x190")
        win.transient(self)
        win.bind("<Escape>", lambda _e: win.destroy())
        ctk.CTkLabel(win, text="Group name", font=self.font_label,
                     text_color=TEXT, anchor="w").pack(fill="x", padx=16,
                                                       pady=(14, 6))
        entry = ctk.CTkEntry(win, font=self.font_label, height=34,
                             corner_radius=8, fg_color=CONTROL,
                             border_width=0, text_color=TEXT)
        entry.pack(fill="x", padx=16)
        entry.focus_set()
        status = ctk.CTkLabel(win, text="", font=self.font_note,
                              text_color="#ff453a", anchor="w")
        status.pack(fill="x", padx=16, pady=(6, 0))

        def create():
            name = entry.get().strip()
            if not name:
                status.configure(text="Give the group a name first.")
                return
            if name not in existing and len(existing) >= 4:
                status.configure(
                    text="Four groups is the cap — the sidebar stays "
                         "uncluttered.")
                return
            self._set_pin_group(pin, name)
            win.destroy()

        entry.bind("<Return>", lambda _e: create())
        ctk.CTkButton(win, text="Create group", height=34,
                      corner_radius=8, fg_color=self.accent,
                      hover_color=self.accent_press,
                      text_color=on_accent(self.accent),
                      font=self.font_label, command=create).pack(
                          fill="x", padx=16, pady=(10, 14))

    def _pin_menu(self, event, pin):
        menu = tk.Menu(self, tearoff=0, bg=PANEL, fg=TEXT,
                       activebackground=self.accent,
                       activeforeground=on_accent(self.accent), bd=0)

        def move(delta):
            index = self.pins.index(pin)
            other = index + delta
            if 0 <= other < len(self.pins):
                self.pins[index], self.pins[other] = \
                    self.pins[other], self.pins[index]
                self.build_pins()
                self._save_state()

        menu.add_command(label="Unpin", command=lambda: (
            self.pins.remove(pin), self.pin_groups.pop(pin, None),
            self.build_pins(),
            self._refresh_pin_button(), self._save_state()))
        menu.add_command(label="Move up", command=lambda: move(-1))
        menu.add_command(label="Move down", command=lambda: move(1))
        menu.add_separator()
        groups_menu = tk.Menu(menu, tearoff=0, bg=PANEL, fg=TEXT,
                              activebackground=self.accent,
                              activeforeground=on_accent(self.accent),
                              bd=0)
        current = self.pin_groups.get(pin, "")
        groups_menu.add_command(
            label=("✓ " if not current else "") + "No group",
            command=lambda: self._set_pin_group(pin, ""))
        for name in sorted({g for g in self.pin_groups.values() if g}):
            groups_menu.add_command(
                label=("✓ " if name == current else "") + name,
                command=lambda n=name: self._set_pin_group(pin, n))
        groups_menu.add_command(
            label="New group…",
            command=lambda: self._new_pin_group(pin))
        menu.add_cascade(label="Group", menu=groups_menu)
        menu.tk_popup(event.x_root, event.y_root)

    def _jump_to(self, mode, item):
        if mode != self.mode:
            self.mode_var.set(mode)
            self.switch_mode()
        if item != self.selection:
            self.select_item(item)
        else:
            self.update_result()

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
        self.pin_button.configure(text="★ Pinned" if pinned else "☆ Pin")

    def paint_rows(self):
        for button in self.rows:
            if button.cget("text") == self.selection:
                button.configure(fg_color=self.accent,
                                 hover_color=self.accent_press,
                                 text_color=on_accent(self.accent))
            else:
                button.configure(fg_color="transparent", hover_color=CONTROL,
                                 text_color=TEXT)

    def update_footer(self):
        if self.mode == "Engineering":
            total = sum(len(u) for u in UNITS.values()) + len(TEMPERATURE_UNITS)
            self.footer_line1.configure(
                text=f"{total} units · {len(CATEGORIES)} categories")
            self.footer_line2.configure(text="Exact SI conversion factors")
        else:
            self.footer_line1.configure(text=MODE_FOOTERS[self.mode])
            self.footer_line2.configure(
                text=MODE_FOOTER_SUB.get(self.mode, ""))

    def build_main(self):
        main = ctk.CTkFrame(self, fg_color=BG, corner_radius=0)
        main.pack(side="left", fill="both", expand=True, padx=18, pady=14)
        self.main = main

        # header: active tool title + mode pill + tool actions
        header = ctk.CTkFrame(main, fg_color="transparent")
        header.pack(fill="x", pady=(2, 0))
        self.tool_title = ctk.CTkLabel(header, text="", font=self.font_tool,
                                       text_color=TEXT, anchor="w")
        self.tool_title.pack(side="left")
        self.mode_pill = ctk.CTkLabel(
            header, text="", font=self.font_section, text_color="white",
            fg_color=self.accent, corner_radius=8, width=86, height=22)
        self.mode_pill.pack(side="left", padx=(10, 0))
        self.pin_button = ctk.CTkButton(
            header, text="☆ Pin", width=76, height=30, corner_radius=8,
            fg_color=CONTROL, hover_color=HOVER, text_color=TEXT,
            font=self.font_note, command=self._toggle_pin)
        self.pin_button.pack(side="right")
        for text, command in (("Snapshot", self._take_snapshot),
                              ("Chain →", self._open_chain),
                              ("Reset", self.reset_current)):
            ctk.CTkButton(header, text=text, width=84, height=30,
                          corner_radius=8, fg_color=CONTROL,
                          hover_color=HOVER, text_color=TEXT,
                          font=self.font_note,
                          command=command).pack(side="right", padx=(0, 8))

        self.about_label = ctk.CTkLabel(main, text="", font=self.font_note,
                                        text_color=SECONDARY, anchor="w",
                                        justify="left", wraplength=520)
        self.about_label.pack(fill="x", pady=(4, 8))

        # first-run welcome strip (dismissible, shown once)
        self.welcome_frame = ctk.CTkFrame(main, fg_color=PANEL,
                                          corner_radius=10)
        welcome_text = (
            "New here? Press Ctrl+K and type things like “75 kg in lb” or "
            "“1200 gbp to usd”. Fields accept maths (150*1.2), breakdown "
            "rows click-to-copy, and My Profile (in Settings) prefills "
            "your Body tools.")
        ctk.CTkLabel(self.welcome_frame, text=welcome_text,
                     font=self.font_note, text_color=SECONDARY, anchor="w",
                     justify="left", wraplength=560).pack(
                         side="left", fill="x", expand=True,
                         padx=(12, 6), pady=8)
        ctk.CTkButton(self.welcome_frame, text="Got it", width=64,
                      height=28, corner_radius=8, fg_color=CONTROL,
                      hover_color=HOVER, text_color=TEXT,
                      font=self.font_note,
                      command=self._dismiss_welcome).pack(
                          side="right", padx=(0, 10), pady=8)
        if not self._state.get("welcomed"):
            self.welcome_frame.pack(fill="x", pady=(0, 10))

        # scrollable workspace: tall forms and forced Details never clip
        scroll = ctk.CTkScrollableFrame(
            main, fg_color="transparent", corner_radius=0,
            scrollbar_button_color=CONTROL,
            scrollbar_button_hover_color=HOVER)
        scroll.pack(fill="both", expand=True)
        self.scroll = scroll

        self.panel = ctk.CTkFrame(scroll, fg_color=PANEL, corner_radius=14,
                                  border_width=1, border_color=BORDER)
        self.panel.pack(fill="x", padx=(0, 6))

        ctk.CTkLabel(scroll, text="RESULT", font=self.font_section,
                     text_color=FAINT, anchor="w").pack(fill="x",
                                                        pady=(12, 6))
        result = ctk.CTkFrame(scroll, fg_color=PANEL, corner_radius=14,
                              height=118, border_width=1,
                              border_color=BORDER)
        result.pack(fill="x", padx=(0, 6))
        result.pack_propagate(False)
        self.result_frame = result
        readout_row = ctk.CTkFrame(result, fg_color="transparent")
        readout_row.pack(fill="both", expand=True, padx=16, pady=(10, 0))
        self.readout = ctk.CTkLabel(readout_row, text="—",
                                    font=self.font_readout, text_color=TEXT,
                                    anchor="e")
        self.readout.pack(side="left", fill="both", expand=True)
        self.readout_unit_label = ctk.CTkLabel(readout_row, text="",
                                               font=self.font_unit,
                                               text_color=SECONDARY, anchor="sw")
        self.readout_unit_label.pack(side="left", padx=(8, 0), pady=(0, 8))
        self.note_label = ctk.CTkLabel(result, text="", font=self.font_note,
                                       text_color=FAINT, anchor="w")
        self.note_label.pack(fill="x", padx=16, pady=(0, 10))

        # compare strip + details disclosure (packed on demand, below
        # the result card)
        self.compare_label = ctk.CTkLabel(
            scroll, text="", font=self.font_note, text_color=SECONDARY,
            anchor="w", cursor="hand2")
        self.compare_label.bind("<Button-1>",
                                lambda _e: self._clear_compare())
        self.disclosure_button = ctk.CTkButton(
            scroll, text="▸ Show breakdown & chart  (Ctrl+D)", height=30,
            corner_radius=8, fg_color="transparent", hover_color=CONTROL,
            text_color=SECONDARY, font=self.font_note, anchor="w",
            command=self._show_details)

        # breakdown table + chart: packed by _apply_table_visibility
        self.table_title = ctk.CTkLabel(scroll, text="ALL UNITS",
                                        font=self.font_section,
                                        text_color=FAINT, anchor="w")
        self.table_panel = ctk.CTkFrame(scroll, fg_color=PANEL,
                                        corner_radius=14, border_width=1,
                                        border_color=BORDER)
        self.table_labels = []
        cols = [ctk.CTkFrame(self.table_panel, fg_color="transparent")
                for _ in range(2)]
        for col in cols:
            col.pack(side="left", fill="both", expand=True, padx=14, pady=8)
        self.table_cols = cols

        self.chart_title = ctk.CTkLabel(scroll, text="CHART",
                                        font=self.font_section,
                                        text_color=FAINT, anchor="w")
        self.chart_frame = ctk.CTkFrame(scroll, fg_color=PANEL,
                                        corner_radius=14, height=208,
                                        border_width=1, border_color=BORDER)
        self.chart_frame.pack_propagate(False)
        # The chart picture sits on a canvas so the hover guide line, dots and
        # tooltip can be drawn natively on top of it — no re-rendering the
        # matplotlib figure on every mouse move (that was the lag).
        self.chart_canvas = tk.Canvas(self.chart_frame, bg=PANEL, bd=0,
                                      highlightthickness=0)
        self.chart_canvas.pack(fill="both", expand=True)
        self.chart_canvas.bind("<Motion>", self._on_chart_motion)
        self.chart_canvas.bind("<Leave>", lambda _e: self._clear_hover())
        self.chart_frame.bind("<Configure>", self._on_chart_frame_resize)
        if not MPL_OK:
            self.chart_canvas.create_text(
                24, 24, anchor="nw", fill=SECONDARY, font=("Segoe UI", 12),
                text="Charts need matplotlib.\n"
                     "Install it with:  py -m pip install matplotlib")

        # controls bar (packed last so it stays at the bottom)
        self.controls = ctk.CTkFrame(main, fg_color="transparent")
        self.controls.pack(side="bottom", fill="x", pady=(12, 0))
        # a second, quieter row above the main controls: context tools
        self.controls2 = ctk.CTkFrame(main, fg_color="transparent")
        self.controls2.pack(side="bottom", fill="x", pady=(10, 0))
        ctk.CTkButton(self.controls2, text="History", width=92, height=30,
                      corner_radius=8, fg_color=CONTROL, hover_color=HOVER,
                      text_color=SECONDARY, font=self.font_note,
                      command=self._open_history).pack(side="left",
                                                       padx=(0, 8))
        self.batch_button = ctk.CTkButton(
            self.controls2, text="Batch…", width=84, height=30,
            corner_radius=8, fg_color=CONTROL, hover_color=HOVER,
            text_color=SECONDARY, font=self.font_note,
            command=self._open_batch)
        self.batch_button.pack(side="left", padx=(0, 8))
        self.schedule_button = ctk.CTkButton(
            self.controls2, text="Schedule", width=92, height=30,
            corner_radius=8, fg_color=CONTROL, hover_color=HOVER,
            text_color=SECONDARY, font=self.font_note,
            command=self._open_schedule)
        self.save_chart_button = ctk.CTkButton(
            self.controls2, text="Save Chart", width=104, height=30,
            corner_radius=8, fg_color=CONTROL, hover_color=HOVER,
            text_color=SECONDARY, font=self.font_note,
            command=self._save_chart_dialog)
        ctk.CTkLabel(self.controls, text="Decimal places",
                     font=self.font_label, text_color=SECONDARY).pack(side="left")
        ctk.CTkButton(self.controls, text="−", width=34, height=32,
                      corner_radius=8, fg_color=CONTROL,
                      hover_color=HOVER, text_color=TEXT,
                      font=self.font_label,
                      command=lambda: self.change_places(-1)).pack(
                          side="left", padx=(10, 6))
        self.places_label = ctk.CTkLabel(self.controls,
                                         text=str(self.places),
                                         font=self.font_label, text_color=TEXT,
                                         width=18)
        self.places_label.pack(side="left")
        ctk.CTkButton(self.controls, text="+", width=34, height=32,
                      corner_radius=8, fg_color=CONTROL,
                      hover_color=HOVER, text_color=TEXT,
                      font=self.font_label,
                      command=lambda: self.change_places(1)).pack(
                          side="left", padx=(6, 0))
        self.format_button = ctk.CTkButton(
            self.controls, text=f"Format: {self._format_label()}",
            width=118, height=32, corner_radius=8, fg_color=CONTROL,
            hover_color=HOVER, text_color=TEXT, font=self.font_label,
            command=self._cycle_format)
        self.format_button.pack(side="left", padx=(14, 0))
        self.details_button = ctk.CTkButton(
            self.controls,
            text=f"Details: {self._state.get('details', 'auto').capitalize()}",
            width=110, height=32, corner_radius=8, fg_color=CONTROL,
            hover_color=HOVER, text_color=TEXT, font=self.font_label,
            command=self._cycle_details)
        self.details_button.pack(side="left", padx=(8, 0))
        self.copy_button = ctk.CTkButton(
            self.controls, text="Copy Result", width=118, height=34,
            corner_radius=9, fg_color=self.accent,
            hover_color=self.accent_press,
            text_color=on_accent(self.accent),
            font=self.font_label, command=self.copy_result)
        self.copy_button.pack(side="right")
        self.copy_all_button = ctk.CTkButton(
            self.controls, text="Copy All", width=92, height=34,
            corner_radius=9, fg_color=CONTROL, hover_color=HOVER,
            text_color=TEXT, font=self.font_label, command=self.copy_all)
        self.copy_all_button.pack(side="right", padx=(0, 8))

        # NOTE: the bottom bars stay packed LAST with side="bottom", and
        # the scrollable workspace fills whatever space is left — never
        # pack workspace content into `main` after this point.

    # --- shared panel widgets ---------------------------------------------------

    def _entry(self, parent, row, label_text, default="", colbase=0,
               placeholder=None):
        ctk.CTkLabel(parent, text=label_text, font=self.font_label,
                     text_color=SECONDARY, anchor="w", width=212).grid(
                         row=row, column=colbase, sticky="w",
                         padx=(16, 8), pady=5)
        entry = ctk.CTkEntry(parent, font=self.font_entry, height=38,
                             corner_radius=9, fg_color=CONTROL, border_width=0,
                             text_color=TEXT,
                             placeholder_text=placeholder or "")
        entry.grid(row=row, column=colbase + 1, sticky="ew",
                   padx=(0, 16), pady=5)
        parent.grid_columnconfigure(colbase + 1, weight=1)
        if default:
            entry.insert(0, default)
        entry.bind("<KeyRelease>", lambda _e: self.update_result())
        self._bind_focus_ring(entry)
        return entry

    def _bind_focus_ring(self, entry):
        """Accent focus ring on entries — unless the field is flagged
        invalid (red), which always wins."""
        def focus_in(_event):
            if entry.cget("border_color") != "#ff453a":
                entry.configure(border_width=2, border_color=self.accent)

        def focus_out(_event):
            if entry.cget("border_color") != "#ff453a":
                entry.configure(border_width=0)
            else:
                entry.configure(border_width=1)

        entry.bind("<FocusIn>", focus_in)
        entry.bind("<FocusOut>", focus_out)

    def _picker_row(self, parent, row, label_text, options, default_index=0,
                    variable=None, command=None, colbase=0):
        ctk.CTkLabel(parent, text=label_text, font=self.font_label,
                     text_color=SECONDARY, anchor="w", width=212).grid(
                         row=row, column=colbase, sticky="w",
                         padx=(16, 8), pady=5)
        if variable is None:
            variable = tk.StringVar(value=options[default_index])
        menu = ctk.CTkOptionMenu(
            parent, values=list(options), variable=variable,
            command=command or (lambda _v: self.update_result()), height=38,
            corner_radius=9, fg_color=CONTROL, button_color=CONTROL,
            button_hover_color=HOVER, text_color=TEXT,
            dropdown_fg_color=PANEL, dropdown_text_color=TEXT,
            dropdown_hover_color=CONTROL, font=self.font_label)
        menu.grid(row=row, column=colbase + 1, sticky="ew",
                  padx=(0, 16), pady=5)
        parent.grid_columnconfigure(colbase + 1, weight=1)
        if not hasattr(self, "_picker_menus"):
            self._picker_menus = {}
        self._picker_menus[label_text] = menu
        return variable

    # --- mode / selection ---------------------------------------------------------

    def switch_mode(self):
        self._flush_persist()
        self.mode = self.mode_var.get()
        self.accent, self.accent_press = mode_accents(
            self.mode, self._resolved_theme())
        self.selection = MODE_ITEMS[self.mode][0]
        if self.mode == "Engineering":
            self.category = self.selection
        self.side_title.configure(
            text="CONVERT" if self.mode == "Engineering" else "CALCULATORS")
        self.copy_button.configure(fg_color=self.accent,
                                   hover_color=self.accent_press,
                                   text_color=on_accent(self.accent))
        self.build_rows()
        self.update_footer()
        self._paint_mode_pills()
        self.build_panel()
        self.update_result()

    def select_item(self, name):
        self._flush_persist()
        self.selection = name
        if self.mode == "Engineering":
            self.category = name
        self.paint_rows()
        self.build_panel()
        self.update_result()

    # --- panels -------------------------------------------------------------------

    def build_panel(self):
        for child in self.panel.winfo_children():
            child.destroy()
        # reset the grid weights too: a two-column form configures
        # column 3, and without this the next one-column form splits
        # its width with an empty weighted column and shrinks
        for column in range(6):
            self.panel.grid_columnconfigure(column, weight=0)
        self.entries = []
        self.calc_widgets = []
        self._slider_pairs = []
        self.pair_widgets = []
        self._picker_menus = {}
        self._dynamic_names = None
        if self.mode == "Engineering":
            self._build_eng_controls()
            self.about_label.configure(text=ENG_ABOUT[self.category])
        elif self.mode == "Money" and self.selection == CURRENCY_ITEM:
            self._build_currency_panel()
            self.about_label.configure(
                text="Live exchange rates, cached so it still works offline "
                     "— or type your own rate.")
        else:
            self._build_calc_panel()
            spec = MODE_BOOKS[self.mode][self.selection]
            self.about_label.configure(text=spec.get("about", ""))
        self._add_note_row()
        # batch runs don't apply to the live currency panel
        if self.mode == "Money" and self.selection == CURRENCY_ITEM:
            self.batch_button.pack_forget()
        elif not self.batch_button.winfo_manager():
            self.batch_button.pack(side="left", padx=(0, 8),
                                   after=self.controls2.winfo_children()[0])
        self._rebuild_table_rows()
        self._sync_table_visibility()
        self._restore_inputs()
        self._apply_profile()
        self._refresh_pin_button()
        # header + context tools follow the active tool
        self.tool_title.configure(text=self.selection)
        self.mode_pill.configure(text=self.mode, fg_color=self.accent,
                                 text_color=on_accent(self.accent))
        if self.selection in ("Mortgage", "Loan Payment",
                              "Compound Interest"):
            if not self.schedule_button.winfo_manager():
                self.schedule_button.pack(side="left", padx=(0, 8),
                                            after=self.controls2.winfo_children()[0])
        else:
            self.schedule_button.pack_forget()
        # a new tool starts at the top of the workspace, not wherever
        # the previous tool was scrolled to
        try:
            self.scroll._parent_canvas.yview_moveto(0)
        except Exception:
            pass

    def _rebuild_table_rows(self):
        for col in self.table_cols:
            for child in col.winfo_children():
                child.destroy()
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
        self.table_title.configure(
            text="ALL UNITS" if self.mode == "Engineering" else "BREAKDOWN")
        half = (len(names) + 1) // 2
        for i, name in enumerate(names):
            col = self.table_cols[0] if i < half else self.table_cols[1]
            row = ctk.CTkFrame(col, fg_color="transparent")
            row.pack(fill="x", pady=3)
            ctk.CTkLabel(row, text=name, font=self.font_label,
                         text_color=SECONDARY, anchor="w").pack(side="left")
            value = ctk.CTkLabel(row, text="—", font=self.font_mono,
                                 text_color=TEXT, anchor="e", cursor="hand2")
            value.pack(side="right")
            value.bind("<Button-1>", lambda _e, lab=value:
                       self._copy_table_value(lab))
            self.table_labels.append(value)

    def _copy_table_value(self, label):
        text = label.cget("text")
        if not text or text == "—" or text == "Copied ✓":
            return
        self.clipboard_clear()
        self.clipboard_append(text)
        label.configure(text="Copied ✓")
        self.after(900, lambda: label.configure(
            text=text) if label.cget("text") == "Copied ✓" else None)

    def _table_names(self):
        category = self.category
        if category == PAIR_CATEGORY:
            kind = PAIRS[self.pair_var.get()][1]
            if kind == "pair_m_to_ftin":
                return ["Metres", "Feet & inches", "Total inches", "Centimetres"]
            if kind == "pair_ftin_to_m":
                return ["Feet & inches", "Metres", "Total inches", "Centimetres"]
            if kind == "pair_kg_to_stlb":
                return ["Kilograms", "Stone & pounds", "Total pounds", "Grams"]
            return ["Stone & pounds", "Kilograms", "Total pounds", "Grams"]
        if category == "Temperature":
            return list(TEMPERATURE_UNITS)
        names = list(UNITS[category])
        if category == "Length":
            names.append('Nearest 1/16" & 1/32"')
        return names

    def _build_eng_controls(self):
        category = self.category
        if category == PAIR_CATEGORY:
            self.pair_widgets = []
            pair_var = self._picker_row(
                self.panel, 0, "Conversion", list(PAIRS),
                default_index=list(PAIRS).index(self.pair_var.get()),
                variable=self.pair_var,
                command=lambda _v: (self.build_panel(), self.update_result()))
            kind = PAIRS[pair_var.get()][1]
            labels = {"pair_m_to_ftin": ["Metres"],
                      "pair_ftin_to_m": ["Feet", "Inches"],
                      "pair_kg_to_stlb": ["Kilograms"],
                      "pair_stlb_to_kg": ["Stone", "Pounds"]}[kind]
            for i, label in enumerate(labels):
                self.entries.append(self._entry(self.panel, i + 1, label))
            self.pair_widgets.append(pair_var)
            return
        self.value_entry = self._entry(self.panel, 0, "Value")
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
        self.from_var = self._picker_row(self.panel, 1, "From", options,
                                         default_index=from_index)
        self.to_var = self._picker_row(self.panel, 2, "To", options,
                                       default_index=to_index)
        swap = ctk.CTkButton(self.panel, text="Swap ⇅", width=96, height=32,
                             corner_radius=8, fg_color=CONTROL,
                             hover_color=HOVER, text_color=TEXT,
                             font=self.font_label, command=self.swap_units)
        swap.grid(row=3, column=1, sticky="w", padx=(0, 16), pady=(2, 8))

    def _build_calc_panel(self):
        spec = MODE_BOOKS[self.mode][self.selection]
        fields = spec["fields"]
        # wide windows lay short forms out in two columns
        two_col = getattr(self, "_wide", False) and len(fields) >= 4 and \
            all(field["type"] != "area" for field in fields)
        row = 0
        for i, field in enumerate(fields):
            if two_col:
                place_row, colbase = divmod(i, 2)
                place_row, colbase = place_row, colbase * 2
            else:
                place_row, colbase = row, 0
                row += 1
            if field["type"] == "choice":
                variable = self._picker_row(
                    self.panel, place_row, field["label"], field["options"],
                    default_index=field["options"].index(field["default"]),
                    colbase=colbase)
                self.calc_widgets.append((field, variable))
            elif field["type"] == "date":
                default = field["default"]
                if default == "today":
                    default = date.today().isoformat()
                entry = self._entry(self.panel, place_row, field["label"],
                                    default, colbase=colbase,
                                    placeholder="YYYY-MM-DD")
                self.calc_widgets.append((field, entry))
                self.entries.append(entry)
            elif field["type"] == "area":
                ctk.CTkLabel(self.panel, text=field["label"],
                             font=self.font_label, text_color=SECONDARY,
                             anchor="w", width=212).grid(
                                 row=place_row, column=0, sticky="nw",
                                 padx=(16, 8), pady=5)
                box = ctk.CTkTextbox(
                    self.panel, font=self.font_entry, height=118,
                    corner_radius=9, fg_color=CONTROL, border_width=0,
                    text_color=TEXT, wrap="word")
                box.grid(row=place_row, column=1, sticky="ew",
                         padx=(0, 16), pady=5)
                self.panel.grid_columnconfigure(1, weight=1)
                if field["default"]:
                    box.insert("1.0", field["default"])
                box.bind("<KeyRelease>", lambda _e: self.update_result())
                # Tab should move focus, not insert a tab character
                box.bind("<Tab>", lambda _e, b=box:
                         (b.tk_focusNext().focus_set(), "break")[1])
                box.bind("<Shift-Tab>", lambda _e, b=box:
                         (b.tk_focusPrev().focus_set(), "break")[1])
                self.calc_widgets.append((field, box))
            else:
                label = field["label"] + (" (optional)" if field["optional"] else "")
                if field["type"] == "text" and field["label"] in (
                        "Numbers", "Resistances (Ω)"):
                    label += " — comma-separated"
                slider = SLIDERS.get((self.selection, field["label"]))
                if slider is None:
                    entry = self._entry(
                        self.panel, place_row, label, field["default"],
                        colbase=colbase,
                        placeholder=FIELD_PLACEHOLDERS.get(field["label"]))
                else:
                    entry = self._entry_with_slider(place_row, label, field,
                                                    slider, colbase=colbase)
                self.calc_widgets.append((field, entry))
                self.entries.append(entry)
        # focus the main text box on area tools (Recipe Scaler, Base64)
        # — it isn't in self.entries, so without this the focus lands
        # on a minor field or nowhere
        area_box = next((w for f, w in self.calc_widgets
                         if f["type"] == "area"), None)
        if area_box is not None:
            area_box.focus_set()
        elif self.entries:
            self.entries[0].focus_set()
        # inline helpers: Today for date tools, Now for the timestamp
        helper = None
        if self.selection == "Unix Timestamp":
            helper = ("Now", lambda: self._fill_now())
        elif self.mode == "Date":
            helper = ("Today", lambda: self._fill_today())
        if helper is not None:
            rows_used = (len(fields) + 1) // 2 if two_col else row
            ctk.CTkButton(self.panel, text=helper[0], width=130, height=30,
                          corner_radius=8, fg_color=CONTROL,
                          hover_color=HOVER, text_color=TEXT,
                          font=self.font_note,
                          command=helper[1]).grid(
                              row=rows_used, column=1, sticky="w",
                              padx=(0, 16), pady=(2, 8))

    # --- per-tool personal notes -------------------------------------------

    def _add_note_row(self):
        """A one-line 'My note…' entry at the foot of every panel,
        saved per mode:item in the state file — machine constants,
        your ISA rate, whatever belongs with this exact tool."""
        key = f"{self.mode}:{self.selection}"
        frame = ctk.CTkFrame(self.panel, fg_color="transparent")
        frame.grid(row=90, column=0, columnspan=4, sticky="ew",
                   padx=(16, 16), pady=(8, 10))
        ctk.CTkLabel(frame, text="My note", font=self.font_note,
                     text_color=FAINT, anchor="w", width=64).pack(
                         side="left")
        entry = ctk.CTkEntry(frame, font=self.font_note, height=30,
                             corner_radius=8, fg_color=CONTROL,
                             border_width=0, text_color=TEXT,
                             placeholder_text="My note for this tool…")
        entry.pack(side="left", fill="x", expand=True)
        existing = self.notes.get(key)
        if existing:
            entry.insert(0, existing)

        def changed(_event=None):
            text = entry.get().strip()
            if text:
                self.notes[key] = text
            else:
                self.notes.pop(key, None)
            if self._note_after is not None:
                self.after_cancel(self._note_after)
            self._note_after = self.after(800, self._save_state)

        entry.bind("<KeyRelease>", changed)

    # --- batch mode ----------------------------------------------------------

    def _collect_values(self):
        """Current panel inputs as a compute-ready values dict, plus a
        validity flag — the same reading _update_calc does, factored
        out so Batch mode can reuse it."""
        values = {}
        valid = True
        for field, widget in self.calc_widgets:
            if field["type"] == "choice":
                values[field["label"]] = widget.get()
            elif field["type"] == "date":
                raw = widget.get().strip()
                try:
                    values[field["label"]] = date.fromisoformat(raw)
                except ValueError:
                    values[field["label"]] = None
                    if not field["optional"]:
                        valid = False
            elif field["type"] == "text":
                values[field["label"]] = widget.get().strip()
                if not values[field["label"]] and not field["optional"]:
                    valid = False
            elif field["type"] == "area":
                values[field["label"]] = widget.get("1.0", "end-1c").strip()
                if not values[field["label"]] and not field["optional"]:
                    valid = False
            else:
                raw = widget.get()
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
                            try:
                                widget.delete(0, "end")
                                widget.insert(0, f"{converted:g}")
                            except Exception:
                                pass
                        else:
                            valid = False
        return values, valid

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

    def _open_batch(self):
        if self._batch_win is not None:
            try:
                self._batch_win.lift()
                return
            except tk.TclError:
                self._batch_win = None
        if self.mode == "Money" and self.selection == CURRENCY_ITEM:
            self.note_label.configure(
                text="Batch mode doesn't cover the live currency panel.")
            return
        if self.mode == "Engineering" and self.category == PAIR_CATEGORY:
            self.note_label.configure(
                text="Batch mode doesn't cover the classic pairs — "
                     "pick a unit category first.")
            return
        win = ctk.CTkToplevel(self, fg_color=BG)
        win.title(f"Batch — {self.selection}")
        win.geometry("640x560")
        win.transient(self)
        win.protocol("WM_DELETE_WINDOW",
                     lambda: (win.destroy(),
                              setattr(self, "_batch_win", None)))
        win.bind("<Escape>", lambda _e: (win.destroy(),
                                         setattr(self, "_batch_win", None)))
        self._batch_win = win
        self._batch_rows = []
        ctk.CTkLabel(win, text=f"Batch — {self.selection}",
                     font=self.font_title, text_color=TEXT,
                     anchor="w").pack(fill="x", padx=16, pady=(14, 4))
        if self.mode == "Engineering":
            vary_options = ["Value"]
            spec = None
        else:
            spec = MODE_BOOKS[self.mode][self.selection]
            vary_options = [f["label"] for f in spec["fields"]
                            if f["type"] == "number"]
            if not vary_options:
                ctk.CTkLabel(
                    win, text="This tool has no numeric field to vary.",
                    font=self.font_note, text_color=SECONDARY,
                    anchor="w").pack(fill="x", padx=16, pady=8)
                return
        row = ctk.CTkFrame(win, fg_color="transparent")
        row.pack(fill="x", padx=16, pady=4)
        ctk.CTkLabel(row, text="Vary field", font=self.font_label,
                     text_color=SECONDARY, anchor="w",
                     width=110).pack(side="left")
        vary_var = tk.StringVar(value=vary_options[0])
        ctk.CTkOptionMenu(
            row, values=vary_options, variable=vary_var, height=34,
            corner_radius=8, fg_color=CONTROL, button_color=CONTROL,
            button_hover_color=HOVER, text_color=TEXT,
            dropdown_fg_color=PANEL, dropdown_text_color=TEXT,
            dropdown_hover_color=CONTROL,
            font=self.font_label).pack(side="left", fill="x", expand=True)
        ctk.CTkLabel(win, text="One value per line (or paste a CSV "
                               "column — the first column is used):",
                     font=self.font_note, text_color=SECONDARY,
                     anchor="w").pack(fill="x", padx=16, pady=(8, 2))
        input_box = ctk.CTkTextbox(win, font=self.font_entry, height=110,
                                   corner_radius=9, fg_color=CONTROL,
                                   border_width=0, text_color=TEXT,
                                   wrap="word")
        input_box.pack(fill="x", padx=16)
        results = tk.Listbox(win, bg=PANEL, fg=TEXT, bd=0,
                             highlightthickness=0,
                             font=("Consolas", 11), activestyle="none")
        results.pack(fill="both", expand=True, padx=16, pady=10)

        def run_batch():
            results.delete(0, "end")
            self._batch_rows = []
            vary = vary_var.get()
            if self.mode == "Engineering":
                base = {"value": None, "from": self.from_var.get(),
                        "to": self.to_var.get()}
            else:
                base, _valid = self._collect_values()
            for line in input_box.get("1.0", "end-1c").splitlines():
                cell = line.split(",")[0].strip()
                if not cell:
                    continue
                try:
                    number = float(cell)
                except ValueError:
                    results.insert("end", f"{cell}  →  (not a number)")
                    self._batch_rows.append([cell, "not a number"])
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
                        self._batch_header = [vary, "Result"] + list(names)
                if headline is None:
                    results.insert("end", f"{cell}  →  —")
                    self._batch_rows.append([cell, "—"])
                else:
                    results.insert("end", f"{cell}  →  {headline}")
                    self._batch_rows.append([cell, headline] + rows_out)

        def batch_csv(header):
            import csv as _csv
            import io as _io
            buffer = _io.StringIO()
            writer = _csv.writer(buffer)
            writer.writerow(header)
            writer.writerows(self._batch_rows)
            return buffer.getvalue()

        def current_header():
            if self.mode == "Engineering":
                return ["Value", "Result"]
            return getattr(self, "_batch_header",
                           [vary_var.get(), "Result"] + list(spec["rows"]))

        def copy_csv():
            if not self._batch_rows:
                return
            self.clipboard_clear()
            self.clipboard_append(batch_csv(current_header()))

        def export_csv():
            from tkinter import filedialog
            if not self._batch_rows:
                return
            path = filedialog.asksaveasfilename(
                title="Export batch results", defaultextension=".csv",
                filetypes=[("CSV", "*.csv")],
                initialfile="unitbox_batch.csv")
            if not path:
                return
            try:
                Path(path).write_text(batch_csv(current_header()),
                                      encoding="utf-8")
            except OSError:
                pass

        buttons = ctk.CTkFrame(win, fg_color="transparent")
        buttons.pack(fill="x", padx=16, pady=(0, 14))
        ctk.CTkButton(buttons, text="Run", width=90, height=32,
                      corner_radius=8, fg_color=self.accent,
                      hover_color=self.accent_press,
                      text_color=on_accent(self.accent),
                      font=self.font_label, command=run_batch).pack(
                          side="left")
        ctk.CTkButton(buttons, text="Copy CSV", width=100, height=32,
                      corner_radius=8, fg_color=CONTROL,
                      hover_color=HOVER, text_color=TEXT,
                      font=self.font_label, command=copy_csv).pack(
                          side="left", padx=(8, 0))
        ctk.CTkButton(buttons, text="Export CSV…", width=110, height=32,
                      corner_radius=8, fg_color=CONTROL,
                      hover_color=HOVER, text_color=TEXT,
                      font=self.font_label, command=export_csv).pack(
                          side="left", padx=(8, 0))
        input_box.focus_set()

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

    # --- scratchpad ------------------------------------------------------------

    def _open_scratchpad(self):
        if self._scratch_win is not None:
            try:
                self._scratch_win.lift()
                self._scratch_box.focus_set()
                return
            except tk.TclError:
                self._scratch_win = None
        from calculators import scratchpad_results
        win = ctk.CTkToplevel(self, fg_color=BG)
        win.title("Scratchpad")
        win.geometry("680x480")
        win.transient(self)
        win.protocol("WM_DELETE_WINDOW",
                     lambda: (win.destroy(),
                              setattr(self, "_scratch_win", None)))
        win.bind("<Escape>", lambda _e: (win.destroy(),
                                          setattr(self, "_scratch_win",
                                                  None)))
        self._scratch_win = win
        ctk.CTkLabel(
            win, text="One calculation per line — expressions, "
                      "conversions (12 mm in m) and variables "
                      "(d = 12 mm in m, then area = pi * (d/2)^2 · "
                      "ans = last result).",
            font=self.font_note, text_color=SECONDARY, anchor="w",
            justify="left", wraplength=640).pack(fill="x", padx=14,
                                                 pady=(12, 6))
        body = ctk.CTkFrame(win, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=14, pady=(0, 14))
        box = ctk.CTkTextbox(body, font=self.font_mono, corner_radius=9,
                             fg_color=CONTROL, border_width=0,
                             text_color=TEXT, wrap="none")
        box.pack(side="left", fill="both", expand=True)
        gutter = ctk.CTkTextbox(body, font=self.font_mono, width=210,
                                corner_radius=9, fg_color=PANEL,
                                border_width=0, text_color=SECONDARY,
                                wrap="none")
        gutter.pack(side="left", fill="y", padx=(8, 0))
        self._scratch_box = box
        saved = self._state.get("scratchpad")
        if saved:
            box.insert("1.0", saved)

        def sync_scroll(*_args):
            gutter.yview_moveto(box.yview()[0])

        def evaluate(_event=None):
            text = box.get("1.0", "end-1c")
            self._state["scratchpad"] = text
            self._save_state()
            try:
                lines = scratchpad_results(text, self._constants_map())
            except Exception:
                lines = []
            gutter.configure(state="normal")
            gutter.delete("1.0", "end")
            gutter.insert("1.0", "\n".join(
                f"= {line}" if line and not line.startswith("⚠")
                else line for line in lines))
            gutter.configure(state="disabled")
            sync_scroll()

        box.bind("<KeyRelease>", evaluate)
        box.bind("<MouseWheel>", sync_scroll)
        evaluate()
        box.focus_set()

    def _fill_today(self):
        for field, widget in self.calc_widgets:
            if field["type"] == "date":
                widget.delete(0, "end")
                widget.insert(0, date.today().isoformat())
        self.update_result()

    def _fill_now(self):
        import time as _time
        for field, widget in self.calc_widgets:
            if field["type"] == "text":
                widget.delete(0, "end")
                widget.insert(0, str(int(_time.time())))
                break
        self.update_result()

    def _entry_with_slider(self, row, label_text, field, slider_range,
                           colbase=0):
        """An entry with a what-if slider underneath it in the same cell."""
        ctk.CTkLabel(self.panel, text=label_text, font=self.font_label,
                     text_color=SECONDARY, anchor="w", width=212).grid(
                         row=row, column=colbase, sticky="w",
                         padx=(16, 8), pady=5)
        cell = ctk.CTkFrame(self.panel, fg_color="transparent")
        cell.grid(row=row, column=colbase + 1, sticky="ew",
                  padx=(0, 16), pady=5)
        self.panel.grid_columnconfigure(colbase + 1, weight=1)
        entry = ctk.CTkEntry(cell, font=self.font_entry, height=38,
                             corner_radius=9, fg_color=CONTROL, border_width=0,
                             text_color=TEXT)
        entry.pack(fill="x")
        self._bind_focus_ring(entry)
        if field["default"]:
            entry.insert(0, field["default"])
        entry.bind("<KeyRelease>", lambda _e: self.update_result())
        lo, hi = slider_range[0], slider_range[1]
        step = slider_range[2] if len(slider_range) > 2 else None
        steps = int(round((hi - lo) / step)) if step else 200
        slider = ctk.CTkSlider(
            cell, from_=lo, to=hi, number_of_steps=steps, height=14,
            fg_color=CONTROL, progress_color=self.accent,
            button_color=self.accent, button_hover_color=self.accent_press,
            command=lambda value, e=entry, s=step:
                self._slider_moved(e, value, s))
        slider.pack(fill="x", pady=(4, 0))
        self._slider_pairs.append((entry, slider))
        try:
            slider.set(float(field["default"] or lo))
        except ValueError:
            slider.set(lo)
        entry.bind("<KeyRelease>",
                   lambda _e, e=entry, s=slider: self._sync_slider(e, s),
                   add="+")
        return entry

    def _slider_moved(self, entry, value, step=None):
        entry.delete(0, "end")
        entry.insert(0, f"{value:.0f}" if step and step >= 1
                     else f"{value:g}")
        self.update_result()

    @staticmethod
    def _sync_slider(entry, slider):
        try:
            slider.set(float(entry.get()))
        except (ValueError, tk.TclError):
            pass

    def swap_units(self):
        current_from, current_to = self.from_var.get(), self.to_var.get()
        self.from_var.set(current_to)
        self.to_var.set(current_from)
        self.update_result()

    def change_places(self, delta):
        self.places = min(8, max(0, self.places + delta))
        self.places_label.configure(text=str(self.places))
        self.update_result()

    def copy_result(self):
        text = self.readout.cget("text")
        if text and text != "—":
            unit = self.readout_unit_label.cget("text")
            self.clipboard_clear()
            self.clipboard_append(f"{text} {unit}".strip())
            self.copy_button.configure(text="Copied ✓")
            self.after(1200, lambda: self.copy_button.configure(text="Copy Result"))

    def copy_all(self):
        """Copy the whole calculation: inputs, result and breakdown."""
        text = self.readout.cget("text")
        if not text or text == "—":
            return
        lines = [f"{self.selection} · {self.mode}"]
        snapshot = self._snapshot_inputs() or {}
        for key, value in snapshot.items():
            if value not in ("", None):
                lines.append(f"{key}: {value}")
        unit = self.readout_unit_label.cget("text")
        lines.append(f"Result: {text} {unit}".strip())
        note = self.note_label.cget("text")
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
        self.clipboard_clear()
        self.clipboard_append("\n".join(lines))
        self.copy_all_button.configure(text="Copied ✓")
        self.after(1200, lambda: self.copy_all_button.configure(
            text="Copy All"))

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
        self.note_label.configure(
            text="Reset — Ctrl+Z brings the inputs back.")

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
        try:
            if isinstance(self.focus_get(), tk.Text):
                return
        except Exception:
            pass
        self._undo_reset()

    # --- settings: theme, units, startup, profile, zoom ---------------------

    @staticmethod
    def _system_theme():
        """The OS light/dark choice on Windows; dark anywhere else."""
        try:
            import winreg
            key = winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Themes"
                r"\Personalize")
            value, _kind = winreg.QueryValueEx(key, "AppsUseLightTheme")
            return "light" if value == 1 else "dark"
        except Exception:
            return "dark"

    def _resolved_theme(self):
        setting = self._state.get("theme", "dark")
        return self._system_theme() if setting == "system" else setting

    def _refresh_setting_buttons(self):
        # the settings controls live in the Settings dialog now; it
        # refreshes its own labels when opened and after each change
        pass

    def _open_settings(self):
        win = ctk.CTkToplevel(self, fg_color=BG)
        win.title("Settings")
        win.geometry("400x615")
        win.transient(self)
        win.bind("<Escape>", lambda _e: win.destroy())
        ctk.CTkLabel(win, text="Settings", font=self.font_title,
                     text_color=TEXT, anchor="w").pack(fill="x", padx=16,
                                                       pady=(14, 8))

        def row(label, button_text, command):
            frame = ctk.CTkFrame(win, fg_color="transparent")
            frame.pack(fill="x", padx=16, pady=3)
            ctk.CTkLabel(frame, text=label, font=self.font_label,
                         text_color=SECONDARY, anchor="w",
                         width=130).pack(side="left")
            button = ctk.CTkButton(
                frame, text=button_text, height=32, corner_radius=8,
                fg_color=CONTROL, hover_color=HOVER, text_color=TEXT,
                font=self.font_label, command=command)
            button.pack(side="left", fill="x", expand=True)
            return button

        buttons = {}

        def refresh():
            buttons["theme"].configure(
                text=self._state.get("theme", "dark").capitalize())
            buttons["units"].configure(
                text=self._state.get("units_pref", "Metric") + " first")
            buttons["startup"].configure(
                text=self._state.get("startup_mode") or "Last used")
            buttons["zoom"].configure(
                text=f"{float(self._state.get('zoom', 1.0)):.0%}")
            buttons["topmost"].configure(
                text="On" if self._state.get("topmost") else "Off")
            buttons["profile"].configure(
                text="Saved ✓" if self._state.get("profile") else "Not set")
            buttons["constants"].configure(
                text=f"{len(self.constants)} saved"
                if self.constants else "Not set")

        def cycle_zoom():
            steps = [0.8, 0.9, 1.0, 1.1, 1.25, 1.5]
            current = float(self._state.get("zoom", 1.0))
            nearest = min(range(len(steps)),
                          key=lambda i: abs(steps[i] - current))
            self._set_zoom(steps[(nearest + 1) % len(steps)])
            refresh()

        def toggle_theme_and_close():
            self._toggle_theme()
            try:
                win.destroy()
            except tk.TclError:
                pass  # the theme rebuild already closed it

        buttons["theme"] = row("Theme", "", toggle_theme_and_close)
        buttons["units"] = row("Default units", "", lambda: (
            self._cycle_units(), refresh()))
        buttons["startup"] = row("Start in", "", lambda: (
            self._cycle_startup(), refresh()))
        buttons["zoom"] = row("UI zoom", "", cycle_zoom)
        buttons["topmost"] = row("Always on top", "", lambda: (
            self._toggle_topmost(), refresh()))
        buttons["profile"] = row("My Profile", "", lambda: (
            win.destroy(), self._open_profile()))
        buttons["constants"] = row("My Constants", "", lambda: (
            win.destroy(), self._open_constants()))
        refresh()
        ctk.CTkLabel(win, text="Your data — presets, pins, profile, "
                               "notes, history and inputs all live in "
                               "one file. Your own calculators can be "
                               "defined in custom_tools.json in the same "
                               "folder (they load at startup).",
                     font=self.font_note, text_color=SECONDARY, anchor="w",
                     wraplength=360, justify="left").pack(
                         fill="x", padx=16, pady=(14, 4))
        row("Backup", "Export…", self._export_backup)
        row("Restore", "Import…", lambda: self._import_backup(win))
        row("Data file", "Open folder", self._open_data_folder)
        row("Custom tools", "Open folder", self._open_data_folder)

    def _open_constants(self):
        """My Constants editor: named numbers usable in any field
        expression, the quick bar and the scratchpad, plus the two
        home contexts' override sets."""
        if self._const_win is not None:
            try:
                self._const_win.lift()
                return
            except tk.TclError:
                self._const_win = None
        win = ctk.CTkToplevel(self, fg_color=BG)
        win.title("My Constants")
        win.geometry("600x660")
        win.transient(self)
        self._const_win = win

        def close():
            self._const_win = None
            win.destroy()

        win.protocol("WM_DELETE_WINDOW", close)
        win.bind("<Escape>", lambda _e: close())
        ctk.CTkLabel(win, text="My Constants", font=self.font_title,
                     text_color=TEXT, anchor="w").pack(
                         fill="x", padx=16, pady=(14, 2))
        ctk.CTkLabel(
            win, text="Name a number once — petg_nozzle = 240, "
                      "staff_disc = 15 — then use the name in any "
                      "field expression (38.50 * (1 - staff_disc/100)), "
                      "in the quick bar (Ctrl+K) or in the scratchpad. "
                      "Names are letters, digits and underscores.",
            font=self.font_note, text_color=SECONDARY, anchor="w",
            wraplength=560, justify="left").pack(fill="x", padx=16,
                                                 pady=(0, 8))
        scroll = ctk.CTkScrollableFrame(win, fg_color="transparent",
                                        height=230)
        scroll.pack(fill="both", expand=True, padx=12)
        rows = []

        def add_row(name="", value="", note=""):
            frame = ctk.CTkFrame(scroll, fg_color="transparent")
            frame.pack(fill="x", pady=2)
            name_e = ctk.CTkEntry(
                frame, font=self.font_label, height=32, width=150,
                corner_radius=8, fg_color=CONTROL, border_width=0,
                text_color=TEXT, placeholder_text="name")
            name_e.pack(side="left", padx=(0, 6))
            value_e = ctk.CTkEntry(
                frame, font=self.font_label, height=32, width=90,
                corner_radius=8, fg_color=CONTROL, border_width=0,
                text_color=TEXT, placeholder_text="value")
            value_e.pack(side="left", padx=(0, 6))
            note_e = ctk.CTkEntry(
                frame, font=self.font_label, height=32,
                corner_radius=8, fg_color=CONTROL, border_width=0,
                text_color=TEXT, placeholder_text="unit / note")
            note_e.pack(side="left", fill="x", expand=True, padx=(0, 6))
            if name:
                name_e.insert(0, name)
            if value:
                value_e.insert(0, value)
            if note:
                note_e.insert(0, note)
            record = (frame, name_e, value_e, note_e)
            ctk.CTkButton(
                frame, text="✕", width=32, height=32, corner_radius=8,
                fg_color=CONTROL, hover_color=HOVER, text_color=TEXT,
                font=self.font_label,
                command=lambda: (frame.destroy(),
                                 rows.remove(record))).pack(side="left")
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
        ctk.CTkButton(win, text="＋ Add constant", height=32,
                      corner_radius=8, fg_color=CONTROL,
                      hover_color=HOVER, text_color=TEXT,
                      font=self.font_label,
                      command=lambda: add_row()).pack(
                          fill="x", padx=16, pady=(6, 2))
        ctk.CTkLabel(win, text="Home contexts — overrides",
                     font=self.font_section, text_color=TEXT,
                     anchor="w").pack(fill="x", padx=16, pady=(12, 2))
        ctk.CTkLabel(
            win, text="A context overrides constants while it's "
                      "active — switch with the ⌂ pill in the sidebar. "
                      "One 'name = value' per line.",
            font=self.font_note, text_color=SECONDARY, anchor="w",
            wraplength=560, justify="left").pack(fill="x", padx=16,
                                                 pady=(0, 6))
        context_boxes = {}
        for ctx_name in ("Liverpool", "Sheffield"):
            ctk.CTkLabel(win, text=ctx_name, font=self.font_label,
                         text_color=SECONDARY, anchor="w").pack(
                             fill="x", padx=16)
            box = ctk.CTkTextbox(win, font=self.font_label, height=52,
                                 corner_radius=8, fg_color=CONTROL,
                                 border_width=0, text_color=TEXT)
            box.pack(fill="x", padx=16, pady=(0, 6))
            overrides = self.contexts.get(ctx_name) or {}
            if overrides:
                box.insert("1.0", "\n".join(
                    f"{key} = {val:g}" if isinstance(val, (int, float))
                    else f"{key} = {val}"
                    for key, val in sorted(overrides.items())))
            context_boxes[ctx_name] = box
        status = ctk.CTkLabel(win, text="", font=self.font_note,
                              text_color="#ff453a", anchor="w")
        status.pack(fill="x", padx=16, pady=(2, 0))
        buttons = ctk.CTkFrame(win, fg_color="transparent")
        buttons.pack(fill="x", padx=16, pady=(4, 14))

        def save():
            new_constants = {}
            for _frame, name_e, value_e, note_e in rows:
                name = name_e.get().strip()
                raw_value = value_e.get().strip()
                if not name and not raw_value:
                    continue
                if not re.fullmatch(r"[A-Za-z_]\w*", name):
                    status.configure(
                        text=f"'{name}' isn't a usable name — letters, "
                             "digits and underscores, not starting "
                             "with a digit.")
                    return
                if name in new_constants:
                    status.configure(text=f"'{name}' is listed twice.")
                    return
                try:
                    value = float(raw_value)
                except ValueError:
                    status.configure(
                        text=f"'{name}' needs a numeric value.")
                    return
                new_constants[name] = {"value": value,
                                       "note": note_e.get().strip()}
            new_contexts = {}
            for ctx_name, box in context_boxes.items():
                overrides = {}
                for line in box.get("1.0", "end-1c").splitlines():
                    line = line.strip()
                    if not line:
                        continue
                    match = re.fullmatch(
                        r"([A-Za-z_]\w*)\s*[=:]\s*(-?[\d.]+)", line)
                    if not match:
                        status.configure(
                            text=f"{ctx_name}: can't read '{line}' — "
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
            close()

        ctk.CTkButton(buttons, text="Cancel", height=34, width=110,
                      corner_radius=8, fg_color=CONTROL,
                      hover_color=HOVER, text_color=TEXT,
                      font=self.font_label, command=close).pack(
                          side="right", padx=(8, 0))
        ctk.CTkButton(buttons, text="Save constants", height=34,
                      width=150, corner_radius=8, fg_color=self.accent,
                      hover_color=self.accent_press,
                      text_color=on_accent(self.accent),
                      font=self.font_label, command=save).pack(
                          side="right")

    def _refresh_context_button(self):
        button = getattr(self, "context_button", None)
        if button is None:
            return
        try:
            if self.context_name:
                button.configure(text=f"⌂  {self.context_name}  ·  switch")
            else:
                button.configure(text="⌂  Home context: off  ·  switch")
        except tk.TclError:
            pass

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

    def _export_backup(self):
        from tkinter import filedialog
        path = filedialog.asksaveasfilename(
            title="Export UnitBox backup", defaultextension=".json",
            filetypes=[("JSON", "*.json")], initialfile="unitbox_backup.json")
        if not path:
            return
        self._save_state()
        try:
            Path(path).write_text(json.dumps(self._state, indent=1),
                                  encoding="utf-8")
        except OSError:
            self.note_label.configure(
                text="Couldn't write the backup there.")

    def _import_backup(self, win=None):
        from tkinter import filedialog
        path = filedialog.askopenfilename(
            title="Import UnitBox backup",
            filetypes=[("JSON", "*.json")])
        if not path:
            return
        try:
            data = json.loads(Path(path).read_text(encoding="utf-8"))
            if not isinstance(data, dict) or "inputs" not in data:
                raise ValueError("not a UnitBox backup")
        except Exception:
            self.note_label.configure(
                text="That file isn't a UnitBox backup.")
            return
        # apply it to the LIVE state: the old version wrote the file
        # and asked for a restart, but _on_close then saved the old
        # in-memory state straight over the import — the backup was
        # silently lost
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
        self.places_label.configure(text=str(self.places))
        self.format_button.configure(
            text=f"Format: {self._format_label()}")
        self._save_state()
        self.build_pins()
        self._refresh_context_button()
        self.build_panel()
        self.update_result()
        if win is not None:
            win.destroy()
        self.note_label.configure(text="Backup imported.")

    def _open_data_folder(self):
        import os
        import subprocess
        import sys
        folder = str(STATE_PATH.parent)
        try:
            os.startfile(folder)  # Windows
        except AttributeError:
            opener = "open" if sys.platform == "darwin" else "xdg-open"
            subprocess.run([opener, folder], check=False)

    def _set_palette(self, theme):
        globals().update(PALETTES[theme])
        self.configure(fg_color=BG)
        ctk.set_appearance_mode(theme)

    def _toggle_theme(self):
        order = ["dark", "light", "system"]
        current = self._state.get("theme", "dark")
        self._state["theme"] = order[(order.index(current) + 1) % 3]
        self._save_state()
        self._refresh_setting_buttons()
        resolved = self._resolved_theme()
        if PALETTES[resolved]["BG"] == BG:
            return  # palette unchanged (e.g. System already matches)
        self._persist_now()
        self._set_palette(resolved)
        self.accent, self.accent_press = mode_accents(self.mode,
                                                      resolved)
        for child in self.winfo_children():
            child.destroy()
        self._table_visible = False
        self._current_chart = None
        self._mpl_fig = None
        self._mpl_line_data = None
        self.build_sidebar()
        self.build_main()
        self.build_panel()
        self.update_result()
        # the rebuild starts from _table_visible = False; re-apply the
        # Details preference or an "on" setting stays hidden until the
        # user happens to resize the window
        self._apply_details_pref()

    def _cycle_units(self):
        current = self._state.get("units_pref", "Metric")
        self._state["units_pref"] = \
            "Imperial" if current == "Metric" else "Metric"
        self._save_state()
        self._refresh_setting_buttons()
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
        self._refresh_setting_buttons()

    def _swap_shortcut(self):
        if self.mode == "Engineering" and self.category != PAIR_CATEGORY:
            self.swap_units()
        elif self.mode == "Money" and self.selection == CURRENCY_ITEM:
            self._swap_currencies()

    def _set_zoom(self, zoom):
        zoom = max(0.8, min(1.5, round(zoom, 2)))
        self._state["zoom"] = zoom
        self._save_state()
        try:
            ctk.set_widget_scaling(zoom)
        except Exception:
            pass

    def _on_ctrl_wheel(self, event):
        zoom = float(self._state.get("zoom", 1.0))
        self._set_zoom(zoom + (0.1 if event.delta > 0 else -0.1))

    def _toggle_topmost(self):
        enabled = not bool(self._state.get("topmost"))
        self._state["topmost"] = enabled
        self._save_state()
        self.attributes("-topmost", enabled)
        self.note_label.configure(
            text="Always on top: " + ("on (Ctrl+T)" if enabled else "off"))

    def _open_profile(self):
        profile = dict(self._state.get("profile") or {})
        win = ctk.CTkToplevel(self, fg_color=BG)
        win.title("My Profile")
        win.geometry("360x330")
        win.transient(self)
        ctk.CTkLabel(win, text="Prefills the Body calculators — weight, "
                               "height, age and sex, so you're not typing "
                               "them into every tool.",
                     font=self.font_note, text_color=SECONDARY,
                     wraplength=320, justify="left").pack(
                         fill="x", padx=16, pady=(14, 8))
        sex_var = tk.StringVar(value=profile.get("Sex", "Male"))
        ctk.CTkOptionMenu(
            win, values=["Male", "Female"], variable=sex_var, height=36,
            corner_radius=9, fg_color=CONTROL, button_color=CONTROL,
            button_hover_color=HOVER, text_color=TEXT,
            dropdown_fg_color=PANEL, dropdown_text_color=TEXT,
            dropdown_hover_color=CONTROL, font=self.font_label).pack(
                fill="x", padx=16, pady=4)
        entries = {}
        for label in ("Weight (kg)", "Height (cm)", "Age"):
            entry = ctk.CTkEntry(win, font=self.font_entry, height=36,
                                 corner_radius=9, fg_color=CONTROL,
                                 border_width=0, text_color=TEXT,
                                 placeholder_text=label)
            entry.pack(fill="x", padx=16, pady=4)
            if profile.get(label):
                entry.insert(0, str(profile[label]))
            entries[label] = entry

        def save():
            saved = {"Sex": sex_var.get()}
            for label, entry in entries.items():
                raw = entry.get().strip()
                if raw:
                    try:
                        saved[label] = float(raw)
                    except ValueError:
                        pass
            self._state["profile"] = saved
            self._save_state()
            self._refresh_setting_buttons()
            win.destroy()
            self._apply_profile()
            self.update_result()

        ctk.CTkButton(win, text="Save profile", height=36, corner_radius=9,
                      fg_color=self.accent, hover_color=self.accent_press,
                      text_color=on_accent(self.accent),
                      font=self.font_label,
                      command=save).pack(fill="x", padx=16, pady=(10, 14))

    def _apply_profile(self):
        profile = self._state.get("profile") or {}
        if not profile or self.mode in ("Engineering",):
            return
        if self.mode == "Money" and self.selection == CURRENCY_ITEM:
            return
        for field, widget in self.calc_widgets:
            label = field["label"]
            if label not in profile:
                continue
            if field["type"] == "choice":
                if widget.get() == field["default"]:
                    widget.set(str(profile[label]))
            elif field["type"] in ("number", "date"):
                if widget.get() == "":
                    value = profile[label]
                    widget.insert(0, f"{value:g}" if isinstance(
                        value, float) else str(value))
        self._sync_all_sliders()

    # --- named presets --------------------------------------------------------

    def _open_presets(self):
        presets = self._state.get("presets", {})
        win = ctk.CTkToplevel(self, fg_color=BG)
        win.title("Presets")
        win.geometry("440x460")
        win.transient(self)
        ctk.CTkLabel(win, text="Saved input combinations — one click "
                               "restores the tool exactly as you left it.",
                     font=self.font_note, text_color=SECONDARY,
                     wraplength=400, justify="left", anchor="w").pack(
                         fill="x", padx=14, pady=(12, 8))
        listing = tk.Listbox(win, bg=PANEL, fg=TEXT, bd=0,
                             highlightthickness=0, font=("Segoe UI", 12),
                             selectbackground=self.accent,
                             selectforeground=on_accent(self.accent), activestyle="none")
        listing.pack(fill="both", expand=True, padx=14)
        names = sorted(presets)
        for name in names:
            preset = presets[name]
            listing.insert("end", f"{name}   ·   {preset['item']}")
        name_entry = ctk.CTkEntry(
            win, font=self.font_entry, height=34, corner_radius=9,
            fg_color=CONTROL, border_width=0, text_color=TEXT,
            placeholder_text="Name for the current inputs…")
        name_entry.pack(fill="x", padx=14, pady=(10, 6))

        def apply(_event=None):
            selection = listing.curselection()
            if not selection:
                return
            preset = presets[names[selection[0]]]
            win.destroy()
            self._jump_to(preset["mode"], preset["item"])
            self._apply_snapshot(preset.get("inputs"))
            self.update_result()

        def save():
            name = name_entry.get().strip()
            if not name:
                return
            self._persist_now()
            presets[name] = {"mode": self.mode, "item": self.selection,
                             "inputs": self._snapshot_inputs()}
            self._state["presets"] = presets
            self._save_state()
            win.destroy()
            self._open_presets()

        def delete():
            selection = listing.curselection()
            if not selection:
                return
            presets.pop(names[selection[0]], None)
            self._state["presets"] = presets
            self._save_state()
            win.destroy()
            self._open_presets()

        row = ctk.CTkFrame(win, fg_color="transparent")
        row.pack(fill="x", padx=14, pady=(0, 12))
        for text, command in (("Apply", apply), ("Save current", save),
                              ("Delete", delete)):
            ctk.CTkButton(row, text=text, width=110, height=34,
                          corner_radius=9, fg_color=CONTROL,
                          hover_color=HOVER, text_color=TEXT,
                          font=self.font_label,
                          command=command).pack(side="left", padx=(0, 8))
        listing.bind("<Double-Button-1>", apply)
        win.bind("<Escape>", lambda _e: win.destroy())

    # --- chaining: send this result into another calculator -----------------

    def _open_chain(self):
        number = self._readout_number(self.readout.cget("text"))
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
        win = ctk.CTkToplevel(self, fg_color=BG)
        win.title("Use result in…")
        win.geometry("520x440")
        win.transient(self)
        ctk.CTkLabel(win, text=f"Send {value} into:",
                     font=self.font_label, text_color=TEXT,
                     anchor="w").pack(fill="x", padx=14, pady=(12, 6))
        filter_entry = ctk.CTkEntry(
            win, font=self.font_entry, height=34, corner_radius=9,
            fg_color=CONTROL, border_width=0, text_color=TEXT,
            placeholder_text="Filter targets…")
        filter_entry.pack(fill="x", padx=14, pady=(0, 8))
        listing = tk.Listbox(win, bg=PANEL, fg=TEXT, bd=0,
                             highlightthickness=0, font=("Segoe UI", 12),
                             selectbackground=self.accent,
                             selectforeground=on_accent(self.accent), activestyle="none")
        listing.pack(fill="both", expand=True, padx=14, pady=(0, 14))
        shown = list(targets)

        def render(*_args):
            query = filter_entry.get().strip().lower()
            shown.clear()
            shown.extend(t for t in targets
                         if query in f"{t[1]} {t[2]} {t[0]}".lower())
            listing.delete(0, "end")
            for mode, item, label in shown:
                listing.insert("end", f"{item} · {label}   ({mode})")
            if listing.size():
                listing.selection_set(0)

        filter_entry.bind("<KeyRelease>", render)
        render()

        def activate(_event=None):
            selection = listing.curselection()
            if not selection:
                return
            mode, item, label = shown[selection[0]]
            win.destroy()
            self._jump_to(mode, item)
            if mode == "Engineering":
                if self.entries:
                    self.entries[0].delete(0, "end")
                    self.entries[0].insert(0, value)
            elif mode == "Money" and item == CURRENCY_ITEM:
                self.cur_amount.delete(0, "end")
                self.cur_amount.insert(0, value)
            else:
                for field, widget in self.calc_widgets:
                    if field["label"] == label and \
                            field["type"] == "number":
                        widget.delete(0, "end")
                        widget.insert(0, value)
                        break
            self._sync_all_sliders()
            self.update_result()

        listing.bind("<Double-Button-1>", activate)
        listing.bind("<Return>", activate)
        filter_entry.bind("<Return>", activate)
        win.bind("<Escape>", lambda _e: win.destroy())
        filter_entry.focus_set()

    def _on_resize(self, event):
        if event.widget is not self:
            return
        size = 34 if event.width < 950 else 42 if event.width < 1200 else 52
        self._readout_base = size
        if self._readout_size != size:
            self._readout_size = size
            self._set_readout(self.readout.cget("text"))
        self.about_label.configure(wraplength=max(300, event.width - 320))
        wide = event.width >= 1400
        if wide != getattr(self, "_wide", False):
            self._wide = wide
            # crossing the threshold re-flows calculator forms between
            # one and two columns; inputs are preserved via the snapshot
            self._persist_now()
            self.build_panel()
            self.update_result()
        # breakdown + charts: automatic on big windows, but the Details
        # setting can force them on or off at any size
        self._apply_table_visibility(
            self._details_visible(event.width, event.height))

    def _dismiss_welcome(self):
        self._state["welcomed"] = True
        self._save_state()
        self.welcome_frame.pack_forget()

    def _show_details(self):
        self._state["details"] = "on"
        self._save_state()
        self.details_button.configure(text="Details: On")
        self._apply_details_pref()

    def _refresh_disclosure(self):
        if not hasattr(self, "disclosure_button"):
            return
        if self._table_visible:
            if self.disclosure_button.winfo_manager():
                self.disclosure_button.pack_forget()
            return
        has_chart = self._current_chart is not None
        base = "▸ Show all units" if self.mode == "Engineering" \
            else "▸ Show breakdown"
        self.disclosure_button.configure(
            text=base + (" & chart" if has_chart else "") + "  (Ctrl+D)")
        if not self.disclosure_button.winfo_manager():
            self.disclosure_button.pack(fill="x", pady=(8, 0),
                                        after=self.result_frame)

    def _apply_table_visibility(self, visible):
        if visible != self._table_visible:
            self._table_visible = visible
            self._sync_table_visibility()
            self._sync_chart_visibility()
        self._refresh_disclosure()

    def _sync_table_visibility(self):
        if self._table_visible:
            if self.table_panel.winfo_manager() != "pack":
                self.table_title.pack(fill="x", pady=(14, 6), padx=(0, 6))
                self.table_panel.pack(fill="x", padx=(0, 6))
        else:
            self.table_title.pack_forget()
            self.table_panel.pack_forget()
        self._sync_chart_visibility()

    # --- chart drawing (matplotlib, rendered to an image) ---------------------
    # The chart is drawn offscreen and shown as a picture in a plain label.
    # That sidesteps every live-canvas quirk (stale second plots, axes
    # rescaling themselves) and makes hover a simple pixel-to-data mapping.

    def _sync_chart_visibility(self):
        show = bool(self._table_visible) and self._current_chart is not None
        packed = self.chart_frame.winfo_manager() == "pack"
        if show and not packed:
            self.chart_title.pack(fill="x", pady=(14, 6), padx=(0, 6))
            self.chart_frame.pack(fill="x", padx=(0, 6))
            self._draw_chart()
        elif not show and packed:
            self.chart_title.pack_forget()
            self.chart_frame.pack_forget()

    def _set_chart(self, chart):
        self._current_chart = chart
        # the rendered figure belongs to the previous chart until the
        # debounced redraw runs — invalidate it so Save Chart can never
        # export a stale chart from another tool
        self._mpl_fig = None
        self._sync_chart_visibility()
        if self.chart_frame.winfo_manager() == "pack":
            self._schedule_chart_draw()
        # Save Chart only makes sense when a chart exists
        if hasattr(self, "save_chart_button"):
            if chart is not None:
                if not self.save_chart_button.winfo_manager():
                    self.save_chart_button.pack(side="left", padx=(0, 8))
            else:
                self.save_chart_button.pack_forget()
        self._refresh_disclosure()

    def _schedule_chart_draw(self, delay=60):
        """Debounce chart renders: slider drags and keystrokes update
        the numbers instantly but redraw the (expensive) chart once."""
        if getattr(self, "_chart_after", None) is not None:
            try:
                self.after_cancel(self._chart_after)
            except tk.TclError:
                pass
        self._chart_after = self.after(delay, self._draw_chart)

    def _on_chart_frame_resize(self, event):
        if self.chart_frame.winfo_manager() != "pack":
            return
        if self._chart_drawn_width and abs(event.width - self._chart_drawn_width) < 12:
            return
        self._schedule_chart_draw(100)

    def _draw_chart(self):
        if not MPL_OK or self.chart_frame.winfo_manager() != "pack":
            return
        chart = self._current_chart
        if chart is None:
            return
        width = max(self.chart_frame.winfo_width() - 16, 240)
        self._chart_drawn_width = self.chart_frame.winfo_width()
        # 1.92in at 100dpi = 192px, placed at y=8 inside the 208px
        # frame — the old 2.2in figure overhung and lost its bottom
        # ~20px (axis labels, gauge legend) to clipping
        fig = Figure(figsize=(width / 100, 1.92), facecolor=PANEL)
        FigureCanvasAgg(fig)
        self._mpl_fig = fig
        self._hover_artists = []
        self._mpl_line_data = None
        if chart["type"] == "gauge":
            self._mpl_gauge(chart)
        elif chart["type"] == "bars":
            self._mpl_bars(chart)
        elif chart["type"] == "line":
            self._mpl_line(chart)
        elif chart["type"] == "resistor":
            self._mpl_resistor(chart)
        elif chart["type"] == "swatch":
            self._mpl_swatch(chart)
        elif chart["type"] == "stack":
            self._mpl_stack(chart)
        self._render_chart_image()

    def _render_chart_image(self):
        fig = self._mpl_fig
        if fig is None:
            return
        fig.canvas.draw()
        if self._mpl_line_data is not None:
            self._mpl_line_data["bbox"] = self._mpl_line_data["ax"].bbox
            self._mpl_line_data["size"] = (fig.get_figwidth() * fig.dpi,
                                           fig.get_figheight() * fig.dpi)
        buffer = io.BytesIO()
        fig.savefig(buffer, format="png", dpi=fig.dpi, facecolor=PANEL)
        self._chart_photo = tk.PhotoImage(
            data=base64.b64encode(buffer.getvalue()).decode())
        self.chart_canvas.delete("chart")
        self.chart_canvas.create_image(8, 8, anchor="nw",
                                       image=self._chart_photo, tags="chart")
        self.chart_canvas.tag_lower("chart")

    def _mpl_style_ax(self, ax):
        ax.set_facecolor(PANEL)
        for spine in ax.spines.values():
            spine.set_visible(False)
        ax.tick_params(colors=SECONDARY, labelsize=9, length=0)

    def _chart_color(self, color):
        return self.accent if color == "accent" else color

    @staticmethod
    def _chart_value(chart, value):
        if chart.get("format") == "time" or chart.get("y_format") == "time":
            seconds = int(round(value))
            if seconds >= 3600:
                return f"{seconds // 3600}:{(seconds % 3600) // 60:02d}:{seconds % 60:02d}"
            return f"{seconds // 60}:{seconds % 60:02d}"
        if chart.get("format") == "money" or chart.get("y_format") == "money":
            if abs(value) >= 1e9:
                return f"£{value / 1e9:,.2f}B"
            if abs(value) >= 1e6:
                return f"£{value / 1e6:,.1f}M"
            if abs(value) >= 10000:
                return f"£{value / 1000:,.1f}k"
            return f"£{value:,.0f}"
        return f"{value:,.0f}{chart.get('unit', '')}"

    def _mpl_gauge(self, chart):
        ax = self._mpl_fig.add_axes([0.03, 0.30, 0.94, 0.52])
        ax.set_facecolor(PANEL)
        ax.axis("off")
        lo, hi = chart["min"], chart["max"]
        start = lo
        for to, color, label in chart["segments"]:
            ax.barh([0], [to - start], left=[start], height=0.52, color=color)
            ax.text(to, -0.52, f"{to:g}", ha="center", va="top",
                    color=SECONDARY, fontsize=9)
            if (to - start) / (hi - lo) > 0.13:
                ax.text((start + to) / 2, -0.85, label, ha="center", va="top",
                        color=SECONDARY, fontsize=9)
            start = to
        # the marker clamps to the scale, but the label always shows the
        # real value (a BMI of 10 on a 13-42 scale must not read "13.0")
        clamped = min(max(chart["value"], lo), hi)
        ax.plot([clamped], [0], marker="x", color=TEXT, markersize=15,
                markeredgewidth=3, clip_on=False, zorder=5)
        ax.annotate(f"{chart['value']:.1f}", (clamped, 0.30), ha="center",
                    va="bottom", color=TEXT, fontsize=13, fontweight="bold")
        ax.text(lo, -1.25, "✕ = your result", color=FAINT, fontsize=8.5)
        ax.set_xlim(lo, hi)
        ax.set_ylim(-1.45, 0.85)

    def _mpl_bars(self, chart):
        ax = self._mpl_fig.add_axes([0.06, 0.17, 0.91, 0.68])
        self._mpl_style_ax(ax)
        names = [item[0] for item in chart["items"]]
        values = [item[1] for item in chart["items"]]
        colors = [self._chart_color(item[2]) for item in chart["items"]]
        bars = ax.bar(names, values, color=colors, width=0.58)
        ax.bar_label(bars, labels=[self._chart_value(chart, v) for v in values],
                     color=TEXT, fontsize=10, fontweight="bold", padding=3)
        ax.grid(axis="y", color=GRID, linewidth=0.7)
        ax.set_axisbelow(True)
        # all-negative or all-zero data must not invert/collapse the axis
        lo = min(0.0, min(values))
        hi = max(0.0, max(values))
        if hi == lo:
            hi = lo + 1
        pad = (hi - lo) * 0.22
        ax.set_ylim(lo - pad if lo < 0 else 0, hi + pad)
        ax.tick_params(axis="x", colors=SECONDARY, labelsize=9.5)

    def _mpl_resistor(self, chart):
        """Draw the resistor body with its colour bands."""
        import matplotlib.patches as patches
        ax = self._mpl_fig.add_axes([0.02, 0.05, 0.96, 0.90])
        ax.set_xlim(0, 10)
        ax.set_ylim(0, 3)
        ax.axis("off")
        ax.plot([0, 1.6], [1.5, 1.5], color="#8e8e93", lw=3,
                solid_capstyle="round")
        ax.plot([8.4, 10], [1.5, 1.5], color="#8e8e93", lw=3,
                solid_capstyle="round")
        body = patches.FancyBboxPatch(
            (1.6, 0.7), 6.8, 1.6,
            boxstyle="round,pad=0,rounding_size=0.55",
            facecolor="#c9a15f", edgecolor="#8a6d3b", lw=1.2)
        ax.add_patch(body)
        positions = [2.6, 4.0, 5.4, 7.3]
        for x, colour, name in zip(positions, chart["bands"],
                                   chart["labels"]):
            ax.add_patch(patches.Rectangle(
                (x, 0.72), 0.72, 1.56, facecolor=colour,
                edgecolor="#00000033", lw=0.6))
            ax.text(x + 0.36, 0.28, name, ha="center", va="center",
                    color=TEXT, fontsize=9.5)

    def _mpl_swatch(self, chart):
        """Colour preview with WCAG contrast ratios for text on it."""
        import matplotlib.patches as patches
        ax = self._mpl_fig.add_axes([0.02, 0.05, 0.96, 0.90])
        ax.set_xlim(0, 10)
        ax.set_ylim(0, 3)
        ax.axis("off")
        r, g, b = (c / 255 for c in chart["rgb"])
        ax.add_patch(patches.FancyBboxPatch(
            (0.3, 0.5), 4.6, 2.0,
            boxstyle="round,pad=0,rounding_size=0.3",
            facecolor=(r, g, b), edgecolor=GRID, lw=1.0))
        text_colour = "white" if chart["contrast_white"] > \
            chart["contrast_black"] else "black"
        ax.text(2.6, 1.5, chart["hex"], ha="center", va="center",
                color=text_colour, fontsize=13, fontweight="bold")
        white, black = chart["contrast_white"], chart["contrast_black"]

        def grade(ratio):
            return "AAA" if ratio >= 7 else "AA" if ratio >= 4.5 else \
                "AA large" if ratio >= 3 else "fails AA"

        ax.text(5.4, 1.95, f"White text on it:  {white:.2f}:1  ({grade(white)})",
                color=TEXT, fontsize=11, va="center")
        ax.text(5.4, 1.15, f"Black text on it:  {black:.2f}:1  ({grade(black)})",
                color=TEXT, fontsize=11, va="center")

    def _mpl_stack(self, chart):
        """One horizontal stacked bar (e.g. where a salary goes)."""
        ax = self._mpl_fig.add_axes([0.02, 0.10, 0.96, 0.82])
        ax.axis("off")
        total = sum(value for _label, value, _c in chart["segments"])
        left = 0.0
        for label, value, colour in chart["segments"]:
            width = value / total * 10
            ax.barh([1.5], [width], left=left, height=0.85,
                    color=colour, edgecolor=PANEL, linewidth=1.2)
            share = value / total * 100
            if width > 0.55:
                ax.text(left + width / 2, 1.5,
                        f"{label}\n{chart['unit']}{value:,.0f} · {share:.0f}%",
                        ha="center", va="center",
                        color=on_accent(colour), fontsize=9.5)
            left += width
        ax.set_xlim(0, 10)
        ax.set_ylim(0.8, 2.2)

    def _mpl_line(self, chart):
        ax = self._mpl_fig.add_axes([0.075, 0.13, 0.90, 0.80])
        self._mpl_style_ax(ax)
        self._mpl_line_data = {"chart": chart, "ax": ax}
        for idx, series in enumerate(chart["series"]):
            xs = [p[0] for p in series["points"]]
            ys = [p[1] for p in series["points"]]
            color = self._chart_color(series["color"])
            if series.get("style") == "scatter":
                ax.plot(xs, ys, color=color, linestyle="none",
                        marker="o", markersize=5,
                        label=series.get("label") or None)
                continue
            style = (0, (5, 4)) if series.get("dashed") else "-"
            ax.plot(xs, ys, color=color, linewidth=2.4, linestyle=style,
                    label=series.get("label") or None)
            if idx == 0:
                ax.fill_between(xs, ys, color=color, alpha=0.16)
            ax.plot([xs[-1]], [ys[-1]], marker="o", color=color, markersize=5)
        if chart.get("hline"):
            hy, hlabel = chart["hline"]
            ax.axhline(hy, color="#ff453a", linestyle=(0, (5, 4)), linewidth=1.4)
            ax.text(0.99, hy, f" {hlabel}", transform=ax.get_yaxis_transform(),
                    color="#ff453a", fontsize=9, ha="right", va="bottom")
        ax.grid(color=GRID, linewidth=0.7)
        ax.set_axisbelow(True)
        all_x = [p[0] for s in chart["series"] for p in s["points"]]
        all_y = [p[1] for s in chart["series"] for p in s["points"]]
        if chart.get("hline"):
            all_y.append(chart["hline"][0])
        x_span = (max(all_x) - min(all_x)) or 1
        ax.set_xlim(min(all_x) - x_span * 0.02, max(all_x) + x_span * 0.02)
        # include negative values: a hard floor of 0 cut the dipping
        # half of parabolas (x² − 4) off entirely
        y_lo = min(0.0, min(all_y))
        y_hi = max(all_y)
        ax.set_ylim(y_lo * 1.10 if y_lo < 0 else 0,
                    y_hi * 1.10 if y_hi > 0 else (0 if y_lo < 0 else 1))
        ax.yaxis.set_major_formatter(
            FuncFormatter(lambda v, _p: self._chart_value(chart, v)))
        if chart.get("x_unit") == "years":
            ax.set_xlabel("years", color=FAINT, fontsize=9)
        if any(s.get("label") for s in chart["series"]):
            legend = ax.legend(loc="upper left", frameon=False, fontsize=9)
            for text in legend.get_texts():
                text.set_color(TEXT)

    def _clear_hover(self):
        if self._hover_after is not None:
            self.after_cancel(self._hover_after)
            self._hover_after = None
        self.chart_canvas.delete("hover")

    def _on_chart_motion(self, event):
        data = self._mpl_line_data
        if data is None or "bbox" not in data:
            return
        # native canvas drawing is cheap — draw immediately, no throttling
        self._draw_hover(event.x, event.y)

    def _draw_hover(self, canvas_x, canvas_y):
        data = self._mpl_line_data
        if data is None or "bbox" not in data or self._mpl_fig is None:
            return
        chart, ax = data["chart"], data["ax"]
        bbox, (fig_w, fig_h) = data["bbox"], data["size"]
        img_x = canvas_x - 8
        img_y = canvas_y - 8
        fig_x, fig_y = img_x, fig_h - img_y
        canvas = self.chart_canvas
        canvas.delete("hover")
        if not (bbox.x0 <= fig_x <= bbox.x1 and bbox.y0 <= fig_y <= bbox.y1):
            return
        inv = ax.transData.inverted()
        x = inv.transform((fig_x, fig_y))[0]
        all_x = [p[0] for s in chart["series"] for p in s["points"]]
        x = min(max(x, min(all_x)), max(all_x))

        def to_canvas(data_x, data_y):
            px, py = ax.transData.transform((data_x, data_y))
            return 8 + px, 8 + (fig_h - py)

        top = 8 + (fig_h - bbox.y1)
        bottom = 8 + (fig_h - bbox.y0)
        line_x, _ = to_canvas(x, 0)
        canvas.create_line(line_x, top, line_x, bottom, fill=SECONDARY,
                           dash=(3, 3), tags="hover")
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
                        y = y1 if x2 == x1 else y1 + (y2 - y1) * (x - x1) / (x2 - x1)
                        break
            dot_x, dot_y = to_canvas(x, y)
            canvas.create_oval(dot_x - 4, dot_y - 4, dot_x + 4, dot_y + 4,
                               fill=self._chart_color(series["color"]),
                               outline=TEXT, width=1, tags="hover")
            name = series.get("label") or "Value"
            lines.append(f"{name}:  {self._chart_value(chart, y)}")
        # tooltip: a native rectangle + text, flipped to the left half's side
        if not hasattr(self, "_hover_font"):
            import tkinter.font as tkfont

            self._hover_font = tkfont.Font(family="Segoe UI", size=9)
        measure = self._hover_font
        text = "\n".join(lines)
        width = max(measure.measure(line) for line in lines) + 16
        height = len(lines) * 15 + 10
        if line_x < 8 + bbox.width / 2:
            box_x = line_x + 10
        else:
            box_x = line_x - 10 - width
        box_y = top + 4
        canvas.create_rectangle(box_x, box_y, box_x + width, box_y + height,
                                fill=BG, outline=HOVER, tags="hover")
        canvas.create_text(box_x + 8, box_y + 5, anchor="nw", text=text,
                           fill=TEXT, font=("Segoe UI", 9), tags="hover")

    # --- results ------------------------------------------------------------------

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
        # fixed decimals sized to the digit count: the old :g format
        # flipped to scientific notation ("5e+02 k") at low precisions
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
        self.format_button.configure(
            text=f"Format: {self._format_label()}")
        self.update_result()

    def _cycle_details(self):
        order = ["auto", "on", "off"]
        current = self._state.get("details", "auto")
        self._state["details"] = order[(order.index(current) + 1) % 3]
        self._save_state()
        self.details_button.configure(
            text=f"Details: {self._state['details'].capitalize()}")
        self._apply_details_pref()

    def _details_visible(self, width, height):
        pref = self._state.get("details", "auto")
        if pref == "on":
            return True
        if pref == "off":
            return False
        try:
            return self.state() == "zoomed" or \
                (width >= 1400 and height >= 950)
        except tk.TclError:
            return False

    def _apply_details_pref(self):
        self._apply_table_visibility(self._details_visible(
            self.winfo_width(), self.winfo_height()))

    def update_result(self):
        if self.mode == "Engineering":
            self._update_engineering()
        elif self.mode == "Money" and self.selection == CURRENCY_ITEM:
            self._update_currency()
        else:
            self._update_calc()
        self._update_compare()

    # --- snapshot compare ---------------------------------------------------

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
        text = self.readout.cget("text")
        if not text or text == "—":
            return
        self._state["compare"] = {
            "key": self._inputs_key(),
            "summary": f"{text} {self.readout_unit_label.cget('text')}".strip(),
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
            if self.compare_label.winfo_manager():
                self.compare_label.pack_forget()
            return
        now = self._readout_number(self.readout.cget("text"))
        delta = ""
        if now is not None and compare.get("value") is not None:
            diff = now - compare["value"]
            if diff != 0:
                delta = f" · Δ {diff:+,.4g} vs now"
        self.compare_label.configure(
            text=f"Snapshot: {compare['summary']}{delta}   (click to clear)")
        if not self.compare_label.winfo_manager():
            self.compare_label.pack(fill="x", pady=(8, 0),
                                    after=self.result_frame)

    # --- chart PNG export -----------------------------------------------------

    def _save_chart_dialog(self):
        if self._current_chart is None:
            self.note_label.configure(
                text="No chart to save for this one.")
            return
        from tkinter import filedialog
        path = filedialog.asksaveasfilename(
            title="Save chart as PNG", defaultextension=".png",
            filetypes=[("PNG image", "*.png")],
            initialfile=f"{self.selection.replace(' ', '_')}_chart.png")
        if path:
            self._save_chart_png(path)

    def _save_chart_png(self, path):
        if not MPL_OK:
            self.note_label.configure(
                text="Charts need matplotlib — install it with: "
                     "py -m pip install matplotlib")
            return
        if self._mpl_fig is None and self._current_chart is not None:
            # chart exists but was never drawn (details hidden): render
            # it offscreen just for the export
            from matplotlib.figure import Figure
            from matplotlib.backends.backend_agg import FigureCanvasAgg
            fig = Figure(figsize=(8, 2.2), facecolor=PANEL)
            FigureCanvasAgg(fig)
            self._mpl_fig = fig
            chart = self._current_chart
            if chart["type"] == "gauge":
                self._mpl_gauge(chart)
            elif chart["type"] == "bars":
                self._mpl_bars(chart)
            elif chart["type"] == "line":
                self._mpl_line(chart)
            elif chart["type"] == "resistor":
                self._mpl_resistor(chart)
            elif chart["type"] == "swatch":
                self._mpl_swatch(chart)
            elif chart["type"] == "stack":
                self._mpl_stack(chart)
            try:
                fig.savefig(path, dpi=300, facecolor=fig.get_facecolor())
            except Exception:
                self.note_label.configure(
                    text="Couldn't save the chart there.")
                return
            finally:
                self._mpl_fig = None
                self._mpl_line_data = None
        else:
            try:
                self._mpl_fig.savefig(
                    path, dpi=300,
                    facecolor=self._mpl_fig.get_facecolor())
            except Exception:
                self.note_label.configure(
                    text="Couldn't save the chart there.")
                return
        self.note_label.configure(text=f"Chart saved to {path}")

    # --- amortisation / growth schedule ---------------------------------------

    def _current_values(self):
        values = {}
        for field, widget in self.calc_widgets:
            if field["type"] == "choice":
                values[field["label"]] = widget.get()
            elif field["type"] in ("text", "area"):
                values[field["label"]] = widget.get().strip() \
                    if field["type"] == "text" else \
                    widget.get("1.0", "end-1c").strip()
            elif field["type"] == "date":
                try:
                    values[field["label"]] = date.fromisoformat(
                        widget.get().strip())
                except ValueError:
                    values[field["label"]] = None
            else:
                values[field["label"]] = self._num_or_expr(widget.get())
        return values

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
            return ("Year", "Start", "Interest", "Principal", "Balance"), rows
        if item == "Compound Interest":
            principal = v.get("Starting amount (£)")
            monthly = v.get("Monthly contribution (£)") or 0
            rate, years = v.get("Annual return (%)"), v.get("Years")
            if None in (principal, rate, years):
                return None
            # monthly compounding, contributions at month end — the
            # same maths as the calculator itself, so the schedule's
            # final balance matches the headline (it used to compound
            # annually here and disagree by thousands)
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

    def _open_schedule(self):
        try:
            built = self._schedule_rows()
        except Exception:
            built = None
        if built is None:
            self.note_label.configure(
                text="Schedules are available for Mortgage, Loan Payment "
                     "and Compound Interest — with valid inputs.")
            return
        header, rows = built
        win = ctk.CTkToplevel(self, fg_color=BG)
        win.title(f"{self.selection} — schedule")
        win.geometry("560x440")
        win.transient(self)
        box = ctk.CTkTextbox(win, font=("Consolas", 12), fg_color=PANEL,
                             text_color=TEXT, corner_radius=10)
        box.pack(fill="both", expand=True, padx=12, pady=12)
        lines = [f"{header[0]:<6}{header[1]:>13}{header[2]:>13}"
                 f"{header[3]:>13}{header[4]:>13}", "─" * 58]
        for row in rows:
            lines.append(f"{row[0]:<6}{row[1]:>13,.2f}{row[2]:>13,.2f}"
                         f"{row[3]:>13,.2f}{row[4]:>13,.2f}")
        box.insert("1.0", "\n".join(lines))
        box.configure(state="disabled")

        def copy_all():
            self.clipboard_clear()
            self.clipboard_append("\n".join(lines))

        def export_csv():
            from tkinter import filedialog
            path = filedialog.asksaveasfilename(
                title="Export schedule as CSV", defaultextension=".csv",
                filetypes=[("CSV", "*.csv")],
                initialfile=f"{self.selection.replace(' ', '_')}_schedule.csv")
            if not path:
                return
            import csv
            try:
                with open(path, "w", newline="", encoding="utf-8") as handle:
                    writer = csv.writer(handle)
                    writer.writerow(header)
                    for row in rows:
                        writer.writerow(row)
            except OSError:
                self.note_label.configure(
                    text="Couldn't write the schedule export there.")

        buttons = ctk.CTkFrame(win, fg_color="transparent")
        buttons.pack(pady=(0, 12))
        ctk.CTkButton(buttons, text="Copy table", width=120, height=34,
                      corner_radius=9, fg_color=CONTROL, hover_color=HOVER,
                      text_color=TEXT, font=self.font_label,
                      command=copy_all).pack(side="left", padx=4)
        ctk.CTkButton(buttons, text="Export CSV", width=120, height=34,
                      corner_radius=9, fg_color=CONTROL, hover_color=HOVER,
                      text_color=TEXT, font=self.font_label,
                      command=export_csv).pack(side="left", padx=4)

    def _set_readout(self, text):
        """Set the headline, shrinking the font when the text is long
        so results like plate combinations never clip the card."""
        self.readout.configure(text=text)
        base = getattr(self, "_readout_base", 34)
        length = len(text or "")
        size = base if length <= 14 else \
            max(19, int(base * 14 / length))
        if self.font_readout.cget("size") != size:
            self.font_readout.configure(size=size)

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
                value = float(self._eval_arith(
                    ast.parse(raw.replace("^", "**"), mode="eval"),
                    constants))
                return value if math.isfinite(value) else None
            except Exception:
                return None
        return None

    def _update_engineering(self):
        values = [self._num_or_expr(entry.get()) for entry in self.entries]
        for entry, value in zip(self.entries, values):
            bad = value is None and entry.get().strip() != ""
            entry.configure(border_width=1 if bad else 0,
                            border_color="#ff453a" if bad else CONTROL)
        if not values or any(v is None for v in values):
            self._set_readout("—")
            self.readout_unit_label.configure(text="")
            self.note_label.configure(text="")
            self._set_table(None)
            self._set_chart(None)
            return
        category = self.category
        if category == PAIR_CATEGORY:
            kind = PAIRS[self.pair_var.get()][1]
            if kind == "pair_m_to_ftin":
                feet, inches = metres_to_feet_inches(values[0])
                headline, unit = f"{feet} ft  {inches:g} in", ""
            elif kind == "pair_ftin_to_m":
                headline = self._fmt(feet_inches_to_metres(values[0], values[1]))
                unit = "metres"
            elif kind == "pair_kg_to_stlb":
                stone, pounds = kilograms_to_stone_pounds(values[0])
                headline, unit = f"{stone} st  {pounds} lb", ""
            else:
                headline = self._fmt(stone_pounds_to_kilograms(values[0], values[1]))
                unit = "kilograms"
            self._set_readout(headline)
            self.readout_unit_label.configure(text=unit)
            self.note_label.configure(text="")
            self._set_table(self._table_texts(values))
            self._set_chart(None)
            self._schedule_persist(f"{self.pair_var.get()}: {headline} {unit}".strip())
            return
        if category == "Temperature":
            source = self.from_var.get()
            celsius = (values[0] - 32.0) * 5.0 / 9.0 \
                if source == "fahrenheit" else \
                values[0] - 273.15 if source == "kelvin" else values[0]
            if celsius < -273.15 - 1e-9:
                self._set_readout("—")
                self.readout_unit_label.configure(text="")
                self.note_label.configure(
                    text="Below absolute zero (−273.15 °C) — nothing can "
                         "be colder than that.")
                self._set_table(None)
                self._set_chart(None)
                return
            result = convert_temperature(values[0], source,
                                         self.to_var.get())
            unit = self.to_var.get()
        else:
            result = convert(values[0], category, self.from_var.get(),
                             self.to_var.get())
            unit = self.to_var.get()
        self._set_readout(self._fmt(result))
        self.readout_unit_label.configure(text=unit)
        factor = ""
        if category != "Temperature":
            f = UNITS[category][self.from_var.get()] / UNITS[category][self.to_var.get()]
            factor = f"1 {self.from_var.get()} = {f:,.6g} {self.to_var.get()}"
        self.note_label.configure(text=factor)
        self._set_table(self._table_texts(values))
        self._set_chart(None)
        self._schedule_persist(
            f"{values[0]:g} {self.from_var.get()} → "
            f"{self._fmt(result)} {self.to_var.get()}")

    def _update_calc(self):
        spec = MODE_BOOKS[self.mode][self.selection]
        values, valid = self._collect_values()
        # subtle red border on a field holding unusable input
        # (empty required fields just show —, as before)
        for field, widget in self.calc_widgets:
            if field["type"] not in ("date", "number") or \
                    not isinstance(widget, ctk.CTkEntry):
                continue
            raw = widget.get()
            bad = values[field["label"]] is None and raw.strip() != ""
            widget.configure(
                border_width=1 if bad else 0,
                border_color="#ff453a" if bad else CONTROL)
        result = None
        if valid:
            try:
                result = spec["compute"](values, self._fmt)
            except Exception:
                result = None  # an impossible combination, not a crash
        if result is None:
            self._set_readout("—")
            self.readout_unit_label.configure(text="")
            if valid and not any(
                    values.get(field["label"]) not in (None, "")
                    for field, _w in self.calc_widgets
                    if field["type"] != "choice"):
                # a completely blank all-optional form (Ohm's Law,
                # Pythagoras) isn't an error — just say nothing
                self.note_label.configure(text="")
            elif valid:
                # every field parsed, but the combination itself is
                # impossible (payment never clears the balance, deposit
                # bigger than the price, dates the wrong way round…)
                self.note_label.configure(
                    text="That combination doesn't work — check the "
                         "values against each other.")
            elif any(field["type"] in ("number", "date", "text", "area")
                     and not field["optional"] for field, _w
                     in self.calc_widgets):
                missing = [field["label"] for field, _w in self.calc_widgets
                           if not field["optional"] and
                           values.get(field["label"]) in (None, "")]
                self.note_label.configure(
                    text="Enter " + ", ".join(missing) +
                         " to calculate." if missing else "")
            else:
                self.note_label.configure(text="")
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
        self.readout_unit_label.configure(text=unit)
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
        self.note_label.configure(text=formula if formula else note)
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
            kind = PAIRS[self.pair_var.get()][1]
            if kind == "pair_m_to_ftin":
                feet, inches = metres_to_feet_inches(values[0])
                return [f"{values[0]:g}", f"{feet} ft  {inches:g} in",
                        self._fmt(values[0] / 0.0254), self._fmt(values[0] * 100)]
            if kind == "pair_ftin_to_m":
                metres = feet_inches_to_metres(values[0], values[1])
                total_inches = values[0] * 12 + values[1]
                return [f"{values[0]:g} ft  {values[1]:g} in", self._fmt(metres),
                        self._fmt(total_inches), self._fmt(metres * 100)]
            if kind == "pair_kg_to_stlb":
                stone, pounds = kilograms_to_stone_pounds(values[0])
                return [f"{values[0]:g}", f"{stone} st  {pounds} lb",
                        self._fmt(values[0] / 0.45359237), self._fmt(values[0] * 1000)]
            kilograms = stone_pounds_to_kilograms(values[0], values[1])
            return [f"{values[0]:g} st  {values[1]:g} lb", self._fmt(kilograms),
                    self._fmt(values[0] * 14 + values[1]), self._fmt(kilograms * 1000)]
        if category == "Temperature":
            return [self._fmt(convert_temperature(values[0], self.from_var.get(), unit))
                    for unit in TEMPERATURE_UNITS]
        texts = [self._fmt(convert(values[0], category, self.from_var.get(), unit))
                 for unit in UNITS[category]]
        if category == "Length":
            inches = convert(values[0], "Length", self.from_var.get(),
                             "inches")
            texts.append(self._fractional_inches(inches))
        return texts

    @staticmethod
    def _fractional_inches(inches):
        """A length in inches as workshop fractions: nearest 1/16
        and nearest 1/32, simplified (5 13/16")."""
        from fractions import Fraction

        def render(denominator):
            # round to the nearest multiple of 1/denominator, then
            # simplify (limit_denominator would give best rational
            # approximations like 10/27, not true sixteenths)
            frac = Fraction(round(abs(inches) * denominator), denominator)
            whole, rem = divmod(frac.numerator, frac.denominator)
            sign = "-" if inches < 0 and frac else ""
            if rem == 0:
                return f"{sign}{whole}\""
            if whole:
                return f"{sign}{whole} {rem}/{frac.denominator}\""
            return f"{sign}{rem}/{frac.denominator}\""

        return f"{render(16)}  ·  {render(32)} (to 1/32)"

    def _set_table(self, texts):
        self._last_table_texts = texts
        for i, label in enumerate(self.table_labels):
            label.configure(text=texts[i] if texts and i < len(texts) else "—")


    # --- currency -------------------------------------------------------------

    def _currency_options(self):
        """Every cached currency once rates exist; the short list before."""
        if self.rates_cache and self.rates_cache.get("rates"):
            return sorted(self.rates_cache["rates"])
        return CURRENCIES

    def _swap_currencies(self):
        source, target = self.cur_from.get(), self.cur_to.get()
        self.cur_from.set(target)
        self.cur_to.set(source)
        self.update_result()

    def _filter_currencies(self, *_args):
        query = self.cur_filter.get().strip()
        options = self._currency_options()
        if query:
            options = [code for code in options
                       if query.upper() in code or
                       query.lower() in
                       CURRENCY_NAMES.get(code, "").lower()] or options
        for label in ("From", "To"):
            menu = self._picker_menus.get(label)
            if menu is not None:
                menu.configure(values=options)

    def _build_currency_panel(self):
        ctk.CTkLabel(self.panel, text="Filter currencies",
                     font=self.font_label, text_color=SECONDARY,
                     anchor="w", width=212).grid(
                         row=0, column=0, sticky="w", padx=(16, 8), pady=5)
        self.cur_filter = ctk.CTkEntry(
            self.panel, font=self.font_entry, height=38, corner_radius=9,
            fg_color=CONTROL, border_width=0, text_color=TEXT,
            placeholder_text="Type to filter the lists below…")
        self.cur_filter.grid(row=0, column=1, sticky="ew",
                             padx=(0, 16), pady=5)
        self.panel.grid_columnconfigure(1, weight=1)
        self.cur_filter.bind("<KeyRelease>", self._filter_currencies)
        self.cur_amount = self._entry(self.panel, 1, "Amount")
        self.entries.append(self.cur_amount)
        options = self._currency_options()
        self.cur_from = self._picker_row(
            self.panel, 2, "From", options,
            default_index=options.index("GBP") if "GBP" in options else 0)
        self.cur_to = self._picker_row(
            self.panel, 3, "To", options,
            default_index=options.index("USD") if "USD" in options else 1)
        self.cur_custom = self._entry(self.panel, 4, "Custom rate (optional)")
        self.entries.append(self.cur_custom)
        row = ctk.CTkFrame(self.panel, fg_color="transparent")
        row.grid(row=5, column=1, sticky="w", padx=(0, 16), pady=(2, 8))
        self.cur_refresh_btn = ctk.CTkButton(
            row, text="Refresh rates", width=120, height=32,
            corner_radius=8, fg_color=CONTROL,
            hover_color=HOVER, text_color=TEXT,
            font=self.font_label,
            command=lambda: self._fetch_rates(manual=True))
        self.cur_refresh_btn.pack(side="left")
        ctk.CTkButton(row, text="Swap ⇅", width=92, height=32,
                      corner_radius=8, fg_color=CONTROL,
                      hover_color=HOVER, text_color=TEXT,
                      font=self.font_label,
                      command=self._swap_currencies).pack(
                          side="left", padx=(8, 0))
        self.cur_status = ctk.CTkLabel(row, text="", font=self.font_note,
                                       text_color=FAINT)
        self.cur_status.pack(side="left", padx=(12, 0))
        self._currency_status_text()
        self.cur_amount.focus_set()

    def _currency_status_text(self):
        if not hasattr(self, "cur_status"):
            return
        try:
            if self.rates_cache:
                when = datetime.fromtimestamp(
                    self.rates_cache["fetched"]).strftime("%d %b %H:%M")
                text = f"Rates as of {when} · open.er-api.com"
                if time.time() - self.rates_cache["fetched"] > 24 * 3600:
                    text += " · stale — hit Refresh rates"
                self.cur_status.configure(text=text)
            else:
                self.cur_status.configure(text="No rates cached yet")
        except tk.TclError:
            pass  # panel was rebuilt while a fetch was in flight

    def _fetch_rates(self, manual=False):
        if self._rates_fetching:
            return
        self._rates_fetching = True
        if hasattr(self, "cur_status"):
            self.cur_status.configure(text="Fetching live rates…")
        if hasattr(self, "cur_refresh_btn"):
            try:
                self.cur_refresh_btn.configure(state="disabled")
            except tk.TclError:
                pass

        def work():
            try:
                with urllib.request.urlopen(
                        "https://open.er-api.com/v6/latest/USD",
                        timeout=6) as response:
                    data = json.loads(response.read().decode("utf-8"))
                rates = data["rates"]
            except Exception:
                rates = None

            def done():
                self._rates_fetching = False
                if hasattr(self, "cur_refresh_btn"):
                    try:
                        self.cur_refresh_btn.configure(state="normal")
                    except tk.TclError:
                        pass
                if rates:
                    import time as _time
                    self.rates_cache = {"rates": rates,
                                        "fetched": _time.time()}
                    self._save_state()
                    self._currency_status_text()
                    # the From/To menus were built from the short list
                    # (or an older cache): refresh them with the full
                    # fetched set
                    if self.mode == "Money" and \
                            self.selection == CURRENCY_ITEM:
                        try:
                            self._filter_currencies()
                        except tk.TclError:
                            pass
                    self.update_result()
                elif hasattr(self, "cur_status"):
                    try:
                        self.cur_status.configure(
                            text="Couldn't fetch — offline, using cached rates"
                            if self.rates_cache else
                            "Couldn't fetch rates — check your connection")
                    except tk.TclError:
                        pass  # panel rebuilt while fetching
            try:
                self.after(0, done)
            except tk.TclError:
                pass  # window closed while the fetch was in flight

        threading.Thread(target=work, daemon=True).start()

    def _update_currency(self):
        try:
            amount = self._num_or_expr(self.cur_amount.get())
        except AttributeError:
            amount = None
        custom_raw = self.cur_custom.get().strip() \
            if hasattr(self, "cur_custom") else ""
        custom = self._num_or_expr(custom_raw) if custom_raw else None
        for entry, value in ((self.cur_amount, amount),
                             (self.cur_custom, custom)):
            bad = value is None and entry.get().strip() != ""
            entry.configure(border_width=1 if bad else 0,
                            border_color="#ff453a" if bad else CONTROL)
        source, target = self.cur_from.get(), self.cur_to.get()
        rate = custom
        if rate is None and self.rates_cache:
            rates = self.rates_cache["rates"]
            if rates.get(source) and rates.get(target):
                rate = rates[target] / rates[source]
        if amount is None or rate is None or rate == 0:
            self._set_readout("—")
            self.readout_unit_label.configure(text="")
            self.note_label.configure(
                text="Enter an amount — rates download once, then work offline.")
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
        self.readout_unit_label.configure(text=target)
        if custom is not None:
            origin = "your custom rate"
        else:
            fetched = self.rates_cache["fetched"]
            origin = f"rates as of {datetime.fromtimestamp(fetched).strftime('%d %b %H:%M')}"
            if time.time() - fetched > 24 * 3600:
                origin += " · stale (over 24h old) — hit Refresh rates"
        source_name = CURRENCY_NAMES.get(source, "")
        target_name = CURRENCY_NAMES.get(target, "")
        label = f"1 {source} = {rate:,.6g} {target}"
        if source_name and target_name:
            label += f"  ({source_name} → {target_name})"
        self.note_label.configure(text=f"{label} · {origin}")
        # with live rates the breakdown becomes a major-currencies table
        majors = None
        if custom is None and self.rates_cache:
            rates = self.rates_cache["rates"]
            majors = [code for code in
                      ("USD", "EUR", "GBP", "JPY", "CAD", "AUD", "CHF", "CNY")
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

    # --- history ----------------------------------------------------------------

    def _open_history(self):
        if self._history_win is not None:
            try:
                self._history_win.lift()
                self._history_win.focus_set()
                return
            except tk.TclError:
                self._history_win = None
        win = ctk.CTkToplevel(self, fg_color=BG)
        win.title("History")
        win.geometry("540x480")
        win.protocol("WM_DELETE_WINDOW",
                     lambda: (win.destroy(), setattr(self, "_history_win", None)))
        self._history_win = win
        ctk.CTkLabel(win, text="History", font=self.font_title,
                     text_color=TEXT, anchor="w").pack(fill="x", padx=16,
                                                       pady=(14, 4))
        ctk.CTkLabel(win, text="Click an entry to restore it.",
                     font=self.font_note, text_color=SECONDARY,
                     anchor="w").pack(fill="x", padx=16, pady=(0, 8))
        filter_entry = ctk.CTkEntry(
            win, font=self.font_entry, height=34, corner_radius=9,
            fg_color=CONTROL, border_width=0, text_color=TEXT,
            placeholder_text="Filter history…")
        filter_entry.pack(fill="x", padx=16, pady=(0, 8))
        frame = ctk.CTkScrollableFrame(win, fg_color="transparent")
        frame.pack(fill="both", expand=True, padx=8)

        shown = {"count": 40}

        def render(*_args):
            for child in frame.winfo_children():
                child.destroy()
            query = filter_entry.get().strip().lower()
            entries = [e for e in reversed(self.history)
                       if query in f"{e['item']} {e['summary']}".lower()]
            if not entries:
                ctk.CTkLabel(frame, text="Nothing matches — results land "
                                         "here as you calculate.",
                             font=self.font_label, text_color=SECONDARY,
                             anchor="w").pack(fill="x", padx=8, pady=8)
                return
            for entry in entries[:shown["count"]]:
                row = ctk.CTkFrame(frame, fg_color=PANEL, corner_radius=10)
                row.pack(fill="x", pady=3)
                accent, _press = THEMES.get(entry["mode"], ("#888888", ""))
                ctk.CTkFrame(row, fg_color=accent, width=4,
                             corner_radius=2).pack(side="left", fill="y",
                                                   padx=(6, 2), pady=8)
                text = f"{entry['item']} — {entry['summary']}\n{entry['time']}"
                ctk.CTkButton(
                    row, text=text, font=self.font_label, anchor="w",
                    fg_color="transparent", hover_color=CONTROL,
                    text_color=TEXT,
                    command=lambda e=entry: self._restore_history(e)).pack(
                        side="left", fill="x", expand=True)
                ctk.CTkButton(
                    row, text="Copy", width=52, height=30, corner_radius=8,
                    fg_color=CONTROL, hover_color=HOVER, text_color=TEXT,
                    font=self.font_note,
                    command=lambda e=entry: self._copy_history_entry(e)).pack(
                        side="right", padx=(0, 4))
                ctk.CTkButton(
                    row, text="×", width=30, height=30, corner_radius=8,
                    fg_color=CONTROL, hover_color=HOVER, text_color=TEXT,
                    font=self.font_note,
                    command=lambda e=entry: (
                        self.history.remove(e), self._save_state(),
                        render())).pack(side="right", padx=(0, 6))
            if len(entries) > shown["count"]:
                ctk.CTkButton(
                    frame, text=f"Show more ({len(entries) - shown['count']} "
                                "more)", font=self.font_label, height=34,
                    corner_radius=9, fg_color=CONTROL, hover_color=HOVER,
                    text_color=TEXT,
                    command=lambda: (shown.update(
                        count=shown["count"] + 40), render())).pack(
                            fill="x", pady=4)

        def render_debounced(*_args):
            shown["count"] = 40
            if getattr(self, "_history_after", None) is not None:
                try:
                    self.after_cancel(self._history_after)
                except tk.TclError:
                    pass
            self._history_after = self.after(120, render)

        filter_entry.bind("<KeyRelease>", render_debounced)
        render()
        buttons = ctk.CTkFrame(win, fg_color="transparent")
        buttons.pack(pady=12)
        ctk.CTkButton(buttons, text="Export CSV", width=120, height=34,
                      corner_radius=9, fg_color=CONTROL,
                      hover_color=HOVER, text_color=TEXT,
                      font=self.font_label,
                      command=self._export_history_dialog).pack(side="left",
                                                                padx=4)
        self._clear_btn = ctk.CTkButton(
            buttons, text="Clear history", width=140, height=34,
            corner_radius=9, fg_color=CONTROL,
            hover_color=HOVER, text_color=TEXT,
            font=self.font_label,
            command=self._clear_history)
        self._clear_btn.pack(side="left", padx=4)

    def _export_history_dialog(self):
        if not self.history:
            return
        from tkinter import filedialog
        path = filedialog.asksaveasfilename(
            title="Export history as CSV", defaultextension=".csv",
            filetypes=[("CSV", "*.csv")], initialfile="converter_history.csv")
        if path:
            self._export_history(path)

    def _export_history(self, path):
        import csv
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
            self.note_label.configure(
                text="Couldn't write the history export there.")

    def _copy_history_entry(self, entry):
        self.clipboard_clear()
        self.clipboard_append(entry["summary"])

    def _clear_history(self):
        # two-click confirm: first click arms, second (within 3 s) clears
        if not getattr(self, "_clear_armed", False):
            self._clear_armed = True
            if getattr(self, "_clear_btn", None) is not None:
                self._clear_btn.configure(text="Click again to confirm")
            self.after(3000, self._disarm_clear)
            return
        self._clear_armed = False
        self.history = []
        self._last_log_sig = None
        self._save_state()
        if self._history_win is not None:
            self._history_win.destroy()
            self._history_win = None

    def _disarm_clear(self):
        self._clear_armed = False
        button = getattr(self, "_clear_btn", None)
        if button is not None:
            try:
                button.configure(text="Clear history")
            except tk.TclError:
                pass

    def _restore_history(self, entry):
        if self._history_win is not None:
            self._history_win.destroy()
            self._history_win = None
        self._jump_to(entry["mode"], entry["item"])
        self._apply_snapshot(entry.get("inputs"))
        self.update_result()

    # --- quick bar (Ctrl+K) -------------------------------------------------------

    @staticmethod
    def _unit_aliases():
        return unit_aliases()

    def _quick_answer(self, text):
        """Return (display, payload) for a quick expression, or None.

        Payload kinds: ('jump-convert', category, value, from_unit, to_unit)
        or ('info', None) for answers that are just shown.
        """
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
            stone, pounds = float(compound.group(1)), float(compound.group(2))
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
                value = self._eval_arith(
                    ast.parse(arith, mode="eval"),
                    {name: value for name, (_orig, value)
                     in lowered.items()})
                return (f"{text} = {value:,.6g}", ("info", None))
            except Exception:
                return None
        return None

    @staticmethod
    def _eval_arith(tree, names=None):
        """Evaluate a + - * / % ** expression tree node by node. eval()
        on a whitelisted tree still hangs on 9**9**9 (a giant int), so
        powers are bounded: |exponent| <= 64 and |base| <= 1e6. Bare
        names resolve only against the supplied My Constants map —
        nothing else is reachable."""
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
        if self._quick_win is not None:
            try:
                self._quick_win.lift()
                self._quick_entry.focus_set()
                return
            except tk.TclError:
                self._quick_win = None
        win = ctk.CTkToplevel(self, fg_color=BG)
        win.title("Search or calculate")
        win.geometry("580x430")
        win.protocol("WM_DELETE_WINDOW",
                     lambda: (win.destroy(), setattr(self, "_quick_win", None)))
        self._quick_win = win
        self._quick_var = tk.StringVar()
        entry = ctk.CTkEntry(win, font=self.font_entry, height=44,
                             corner_radius=10, fg_color=CONTROL, border_width=0,
                             text_color=TEXT, textvariable=self._quick_var,
                             placeholder_text="Try: 75 kg in lb · 20% of 85 · "
                                              "12 * 9.5 · or a calculator name")
        entry.pack(fill="x", padx=14, pady=14)
        self._quick_entry = entry
        listing = tk.Listbox(win, bg=PANEL, fg=TEXT, bd=0,
                             highlightthickness=0, font=("Segoe UI", 12),
                             selectbackground=self.accent,
                             selectforeground=on_accent(self.accent), activestyle="none")
        listing.pack(fill="both", expand=True, padx=14, pady=(0, 14))
        self._quick_list = listing
        self._quick_rows = []
        all_items = [(mode, item) for mode in MODES
                     for item in MODE_ITEMS[mode]]

        def refresh(_event=None):
            # read the variable, not the widget: CTkEntry syncs its
            # text from the variable after the write trace fires
            query = self._quick_var.get().strip()
            listing.delete(0, "end")
            self._quick_rows = []
            tool_hit = self._quick_tool_args(query)
            if tool_hit:
                listing.insert("end", f"➜  {tool_hit[0]}")
                self._quick_rows.append(
                    ("toolargs", tool_hit[1], tool_hit[0]))
            answer = self._quick_answer(query)
            if answer:
                listing.insert("end", f"➜  {answer[0]}")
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
                listing.insert("end", f"{item}   ·   {mode}")
                self._quick_rows.append(("item", (mode, item), None))
            if listing.size():
                listing.selection_set(0)

        def move(delta):
            selection = listing.curselection()
            if not listing.size():
                return "break"
            idx = (selection[0] if selection else 0) + delta
            idx = max(0, min(listing.size() - 1, idx))
            listing.selection_clear(0, "end")
            listing.selection_set(idx)
            listing.see(idx)
            return "break"

        def activate(_event=None):
            selection = listing.curselection()
            if not selection or selection[0] >= len(self._quick_rows):
                return
            kind, payload, display = self._quick_rows[selection[0]]
            win.destroy()
            self._quick_win = None
            if kind == "item":
                self._jump_to(payload[0], payload[1])
            elif kind == "toolargs":
                mode, item, snapshot, headline = payload
                shift = _event is not None and (_event.state & 0x1)
                if shift:
                    self.clipboard_clear()
                    self.clipboard_append(headline)
                else:
                    self._jump_to(mode, item)
                    self._apply_snapshot(snapshot)
                    self.update_result()
            elif kind == "answer" and payload and \
                    payload[0] == "jump-convert":
                _tag, category, value, from_unit, to_unit = payload
                self._jump_to("Engineering", category)
                if category == PAIR_CATEGORY:
                    return
                self.value_entry.delete(0, "end")
                self.value_entry.insert(0, f"{value:g}")
                self.from_var.set(from_unit)
                self.to_var.set(to_unit)
                self.update_result()
            elif kind == "answer" and payload and \
                    payload[0] == "jump-currency":
                _tag, src, dst, amount = payload
                self._jump_to("Money", CURRENCY_ITEM)
                self.cur_amount.delete(0, "end")
                self.cur_amount.insert(0, f"{amount:g}")
                self.cur_from.set(src)
                self.cur_to.set(dst)
                self.update_result()
            elif kind == "answer" and display:
                # plain answer: Enter copies just the value;
                # Shift+Enter copies the whole equation
                shift = _event is not None and (_event.state & 0x1)
                text = display if shift or " = " not in display \
                    else display.rsplit(" = ", 1)[1]
                self.clipboard_clear()
                self.clipboard_append(text)

        self._quick_var.trace_add("write", lambda *_a: refresh())
        entry.bind("<Return>", activate)
        entry.bind("<Down>", lambda _e: move(1))
        entry.bind("<Up>", lambda _e: move(-1))
        listing.bind("<Double-Button-1>", activate)
        listing.bind("<Return>", activate)
        win.bind("<Escape>", lambda _e: (win.destroy(),
                                         setattr(self, "_quick_win", None)))
        refresh()
        entry.focus_set()


class _StubApp(tk.Tk):
    """Shown when customtkinter is not installed yet."""

    def __init__(self):
        super().__init__()
        self.title("UnitBox")
        self.geometry("520x220")
        self.configure(bg="#1c1c1e")
        tk.Label(self, text="UnitBox needs one more package.",
                 bg="#1c1c1e", fg="white", font=("Segoe UI", 14, "bold")).pack(
                     pady=(36, 8))
        tk.Label(self,
                 text="Run this in a terminal, then open the app again:\n\n"
                      "py -m pip install customtkinter",
                 bg="#1c1c1e", fg="#aeaeb2", font=("Segoe UI", 12)).pack()


if __name__ == "__main__":
    if CTK_OK:
        ConverterApp().mainloop()
    else:
        _StubApp().mainloop()
