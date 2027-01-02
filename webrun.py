"""UnitBox web runtime: the Qt front-end's run semantics, minus Qt.

Everything here mirrors unitbox_qt.py's behaviour — number/expression
parsing (with My Constants and unit-aware paste), the fixed/sci/SI
formatter, the calculator/engineering/currency run paths, the
breakdown tables, and the state persistence (pins, saved inputs,
history with the same coalescing rule). The calculations themselves
live in calculators.py / conversion_functions.py, copied verbatim
from the Qt tree — this module only feeds them values the same way
the Qt UI does and renders what they return.
"""

import ast
import json
import math
import re
import threading
import time
from datetime import date, datetime
from decimal import Decimal
from fractions import Fraction

import calculators
import unitbox_state
from calculators import FORMULAS, load_custom_tools
from conversion_functions import (
    TEMPERATURE_UNITS, UNITS, convert, convert_temperature, unit_aliases,
    feet_inches_to_metres, kilograms_to_stone_pounds,
    metres_to_feet_inches, stone_pounds_to_kilograms,
)
from qt_data import (
    CATEGORIES, CURRENCY_ITEM, CURRENCY_NAMES, ENG_ABOUT, FIELD_PLACEHOLDERS,
    IMPERIAL_FIRST, MODE_BOOKS, MODE_FOOTER_SUB, MODE_FOOTERS, MODE_GROUPS,
    MODE_ITEMS, MODES, PAIRS, PAIR_CATEGORY, PALETTES, THEMES,
)

# ---------------------------------------------------------------------------
# user-defined tools from custom_tools.json beside the state file,
# merged exactly as the Qt edition does at import time
# ---------------------------------------------------------------------------
_custom_path = unitbox_state.STATE_PATH.with_name("custom_tools.json")
if not _custom_path.exists():
    _fallback_custom = unitbox_state.FALLBACK_STATE_PATH.with_name(
        "custom_tools.json")
    if _fallback_custom.exists():
        _custom_path = _fallback_custom
for _mode, _tools in load_custom_tools(_custom_path).items():
    if _mode in MODE_BOOKS:
        MODE_BOOKS[_mode].update(_tools)
        MODE_ITEMS[_mode] = list(MODE_BOOKS[_mode])
        if _mode == "Money" and CURRENCY_ITEM in MODE_ITEMS["Money"]:
            MODE_ITEMS["Money"].remove(CURRENCY_ITEM)
            MODE_ITEMS["Money"].insert(0, CURRENCY_ITEM)


# ---------------------------------------------------------------------------
# expression evaluation (verbatim from unitbox_qt.py)
# ---------------------------------------------------------------------------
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


class _FormulaDict(dict):
    def __missing__(self, key):
        return "—"


# ---------------------------------------------------------------------------
# state
# ---------------------------------------------------------------------------
class State:
    """The converter_state.json dict, loaded/saved through
    unitbox_state exactly as the Qt app does."""

    def __init__(self):
        self.lock = threading.RLock()
        self.data = unitbox_state.load_state()

    # -- simple accessors -------------------------------------------------
    @property
    def places(self):
        places = self.data.get("places", 4)
        return places if isinstance(places, int) and 0 <= places <= 8 else 4

    @property
    def fmt_mode(self):
        mode = self.data.get("fmt_mode", "fixed")
        return mode if mode in ("fixed", "sci", "si") else "fixed"

    @property
    def pins(self):
        pins = self.data.get("pins")
        return pins if isinstance(pins, list) else []

    # -- profile (the desktop app's body-stats prefill) ----------------
    PROFILE_KEYS = ("Sex", "Weight (kg)", "Height (cm)", "Age")

    @property
    def profile(self):
        profile = self.data.get("profile")
        return profile if isinstance(profile, dict) else {}

    def set_profile(self, profile):
        """Store a sanitised profile: Sex as Male/Female, the rest as
        positive numbers; anything else is dropped, never stored."""
        with self.lock:
            clean = {}
            if isinstance(profile, dict):
                if profile.get("Sex") in ("Male", "Female"):
                    clean["Sex"] = profile["Sex"]
                for key in ("Weight (kg)", "Height (cm)", "Age"):
                    raw = profile.get(key)
                    if raw in (None, ""):
                        continue
                    try:
                        value = float(raw)
                    except (TypeError, ValueError):
                        continue
                    if math.isfinite(value) and value > 0:
                        clean[key] = value
            self.data["profile"] = clean
            self.save()
            return clean

    @property
    def history(self):
        history = self.data.get("history")
        return history if isinstance(history, list) else []

    @property
    def saved_inputs(self):
        inputs = self.data.get("inputs")
        return inputs if isinstance(inputs, dict) else {}

    @property
    def rates_cache(self):
        rates = self.data.get("rates")
        return rates if isinstance(rates, dict) else None

    def constants_map(self):
        out = {}
        for name, entry in (self.data.get("constants") or {}).items():
            try:
                out[name] = float(entry.get("value"))
            except (AttributeError, TypeError, ValueError):
                continue
        contexts = self.data.get("contexts") or {}
        for name, value in contexts.get(self.data.get("context") or "",
                                        {}).items():
            try:
                out[name] = float(value)
            except (TypeError, ValueError):
                continue
        return out

    # -- persistence --------------------------------------------------------
    def save(self):
        with self.lock:
            self.data["pins"] = self.pins
            self.data["history"] = self.history[-200:]
            if not isinstance(self.data.get("inputs"), dict):
                self.data["inputs"] = {}
            unitbox_state.save_state_dict(self.data)

    def set_pin(self, key, pinned):
        with self.lock:
            pins = list(self.pins)
            if pinned and key not in pins:
                pins.append(key)
            if not pinned and key in pins:
                pins.remove(key)
            self.data["pins"] = pins
            self.save()

    # -- saved places (the desktop app's "home contexts") ------------------
    @property
    def contexts(self):
        contexts = self.data.get("contexts")
        return contexts if isinstance(contexts, dict) else {}

    def remove_context(self, name):
        """Delete one saved place and its constant overrides. If it
        was the active place, no place is active afterwards — the
        same end state the desktop app saves in that case."""
        with self.lock:
            contexts = dict(self.contexts)
            if name not in contexts:
                return False
            del contexts[name]
            self.data["contexts"] = contexts
            if self.data.get("context") == name:
                self.data["context"] = ""
            self.save()
            return True

    # -- history management -------------------------------------------------
    def clear_history(self):
        with self.lock:
            self.data["history"] = []
            self.save()

    def delete_history_entry(self, ts, mode, item, summary=None):
        """Remove the newest history entry matching the identity the
        /api/history view displays: (ts, mode, item), falling back to
        the summary for old entries that carry no timestamp."""
        with self.lock:
            history = self.history
            for i in range(len(history) - 1, -1, -1):
                entry = history[i]
                if entry.get("mode") != mode or entry.get("item") != item:
                    continue
                if ts is not None:
                    if entry.get("ts") != ts:
                        continue
                elif entry.get("summary") != summary:
                    continue
                del history[i]
                self.data["history"] = history
                self.save()
                return True
            return False

    def persist_run(self, mode, item, inputs_key, snapshot, summary,
                    log=True, save_inputs=False):
        """The Qt app's _persist_now, with the web layer's one gate:
        Save is the single persistence gate. A run that neither saves
        inputs nor logs a history entry writes NOTHING — no state
        mutation, no file write — so ephemeral runs (the automatic
        run on tool open, every debounced edit run) leave
        converter_state.json untouched.
        save_inputs — inputs are only remembered when the user
        explicitly saves (the tool page's Save button); otherwise a
        run is ephemeral and the tool reopens on its defaults.
        log — when a result summary is given, append a history entry;
        an identical earlier entry (same tool, same inputs) is
        replaced, not duplicated. Explicit saves are deliberate, so
        there is no time-based coalescing and no last-signature
        suppression: save, delete, save again works."""
        with self.lock:
            will_save = snapshot is not None and save_inputs
            will_log = bool(summary and log)
            if not will_save and not will_log:
                return
            if will_save:
                inputs = self.saved_inputs
                inputs[inputs_key] = snapshot
                self.data["inputs"] = inputs
            if will_log:
                entry = {
                    "time": datetime.now().strftime("%d %b %H:%M"),
                    "ts": time.time(),
                    "mode": mode, "item": item,
                    "summary": summary, "inputs": snapshot,
                }
                snap_json = json.dumps(
                    snapshot, sort_keys=True, default=str)
                history = [e for e in self.history
                           if not (e.get("mode") == mode
                                   and e.get("item") == item
                                   and json.dumps(
                                       e.get("inputs"),
                                       sort_keys=True,
                                       default=str) == snap_json)]
                history.append(entry)
                self.data["history"] = history[-200:]
            self.data["last_mode"] = mode
            self.data["last_item"] = item
            self.save()


STATE = State()


# ---------------------------------------------------------------------------
# formatting (the Qt app's _fmt / _fmt_si)
# ---------------------------------------------------------------------------
def _trim_zeros(text):
    """'25000.0000' -> '25000', '2.5000' -> '2.5' (display only)."""
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return "0" if text in ("-0", "") else text


def fmt(value):
    mode = STATE.fmt_mode
    if mode == "sci":
        mantissa, _, exponent = f"{value:.{STATE.places}e}".partition("e")
        return f"{_trim_zeros(mantissa)}e{exponent}"
    if mode == "si":
        return _fmt_si(value)
    text = f"{value:.{STATE.places}f}"
    if value != 0 and float(text) == 0:
        # a real value too small for the chosen precision — show it
        # in full instead of a misleading 0.0000
        if abs(value) >= 1e-9:
            return _trim_zeros(f"{value:.12f}")
        mantissa, _, exponent = f"{value:.2e}".partition("e")
        return f"{_trim_zeros(mantissa)}e{exponent}"
    return _trim_zeros(text)


def fmt_sig(value):
    """All-units table values at one consistent precision: up to 6
    significant figures, trailing zeros trimmed, small values in
    full decimal. fmt() mixes decimal places with a small-value
    fallback, which put 0.9843 next to 0.00001553428 in one table."""
    if not math.isfinite(value):
        return str(value)
    if value == 0:
        return "0"
    text = f"{value:.6g}"
    if "e" in text or "E" in text:
        # :g switches to exponent form outside [1e-4, 1e6); expand
        # it — a table row should read 0.0000155343, not 1.55343e-05.
        # Only for modest exponents: expanding 1e+308 would print a
        # 309-digit string, so extreme values keep exponent form.
        exponent = int(text.lower().split("e")[1])
        if -30 <= exponent <= 30:
            text = format(Decimal(text), "f")
    return text


def _tfmt(value):
    """Table formatter: fmt_sig in fixed mode; the sci/SI modes keep
    fmt(), which is already self-consistent there."""
    return fmt_sig(value) if STATE.fmt_mode == "fixed" else fmt(value)


def _singular(unit):
    """Singular form of a unit name, for a value of exactly 1:
    'millimetres' -> 'millimetre', 'inches' -> 'inch'. Temperature
    names, parenthesised names and non-plurals are left alone."""
    if unit in TEMPERATURE_UNITS or unit.endswith(")"):
        return unit
    if unit.endswith("inches"):
        return unit[:-2]
    if unit.endswith("s") and not unit.endswith("ss"):
        return unit[:-1]
    return unit


def _fmt_si(value):
    """Engineering notation: 1234567 -> '1.235 M', 0.00045 -> '450 µ'."""
    places = STATE.places
    if value == 0:
        return "0"
    if not math.isfinite(value):
        return str(value)
    prefixes = {12: "T", 9: "G", 6: "M", 3: "k", 0: "",
                -3: "m", -6: "µ", -9: "n", -12: "p"}
    exponent = int(math.floor(math.log10(abs(value)) / 3) * 3)
    exponent = max(-12, min(12, exponent))
    scaled = value / 10 ** exponent
    digits = len(str(int(abs(scaled)))) if abs(scaled) >= 1 else 1
    decimals = max(0, places - digits)
    text = f"{scaled:.{decimals}f}"
    if decimals:
        text = text.rstrip("0").rstrip(".")
    return f"{text} {prefixes[exponent]}" if prefixes[exponent] else text


# ---------------------------------------------------------------------------
# value parsing (the Qt app's _num_or_expr / _unit_aware_value /
# _collect_values)
# ---------------------------------------------------------------------------
def num_or_expr(raw):
    raw = (raw or "").strip()
    if not raw:
        return None
    try:
        value = float(raw)
        return value if math.isfinite(value) else None
    except ValueError:
        pass
    constants = STATE.constants_map()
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


def unit_aware_value(field, raw):
    match = re.fullmatch(r"(-?\d+(?:\.\d+)?)\s*([a-zA-Z°µ][a-zA-Z°µ /]*)",
                         (raw or "").strip())
    if not match:
        return None
    label_match = re.search(r"\(([^()]*)\)\s*$", field["label"])
    if not label_match:
        return None
    aliases = unit_aliases()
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


def collect_values(spec, raw_values):
    """raw_values maps field label -> the raw string submitted.
    Returns (values, valid) exactly as the Qt _collect_values does."""
    values = {}
    valid = True
    for field in spec["fields"]:
        label = field["label"]
        raw = raw_values.get(label, "")
        if raw is None:
            raw = ""
        raw = str(raw)
        if field["type"] == "choice":
            values[label] = raw if raw in field["options"] \
                else field["default"]
        elif field["type"] == "date":
            try:
                values[label] = date.fromisoformat(raw.strip())
            except ValueError:
                values[label] = None
                if not field["optional"]:
                    valid = False
        elif field["type"] in ("text", "area"):
            values[label] = raw.strip()
            if not values[label] and not field["optional"]:
                valid = False
        else:  # number
            if isinstance(raw, str) and not raw.strip():
                values[label] = None
                if not field["optional"]:
                    valid = False
            else:
                values[label] = num_or_expr(raw)
                if values[label] is None:
                    converted = unit_aware_value(field, raw)
                    if converted is not None:
                        values[label] = converted
                    else:
                        valid = False
    return values, valid


def _json_safe(obj):
    if isinstance(obj, dict):
        return {str(k): _json_safe(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_json_safe(v) for v in obj]
    if isinstance(obj, (str, int, float, bool)) or obj is None:
        if isinstance(obj, float) and not math.isfinite(obj):
            return str(obj)
        return obj
    return str(obj)


# ---------------------------------------------------------------------------
# calculator tools
# ---------------------------------------------------------------------------
def run_calculator(mode, item, raw_values, log=True, save=False):
    spec = MODE_BOOKS[mode][item]
    values, valid = collect_values(spec, raw_values)
    snapshot = {f["label"]: str(raw_values.get(f["label"], ""))
                for f in spec["fields"]}
    out = {"ok": False, "headline": None, "unit": "", "rows": [],
           "note": "", "chart": None}
    result = None
    if valid:
        try:
            result = spec["compute"](values, fmt)
        except Exception:
            result = None  # an impossible combination, not a crash
    if result is None:
        if valid and not any(
                values.get(f["label"]) not in (None, "")
                for f in spec["fields"] if f["type"] != "choice"):
            out["note"] = ""
        elif valid:
            out["note"] = ("That combination doesn't work — check the "
                           "values against each other.")
        elif any(f["type"] in ("number", "date", "text", "area")
                 and not f["optional"] for f in spec["fields"]):
            missing = [f["label"] for f in spec["fields"]
                       if not f["optional"]
                       and values.get(f["label"]) in (None, "")]
            out["note"] = ("Enter " + ", ".join(missing) +
                           " to calculate.") if missing else ""
        STATE.persist_run(mode, item, f"{mode}:{item}", snapshot, None,
                          save_inputs=save)
        return out
    if len(result) == 5:
        headline, unit, rows, note, row_names = result
    else:
        headline, unit, rows, note = result
        row_names = spec["rows"]
    out["ok"] = True
    out["headline"] = headline
    out["unit"] = unit
    out["rows"] = [{"name": n, "value": v}
                   for n, v in zip(row_names, rows)]
    display_note = note
    template = FORMULAS.get(item)
    if template:
        formatted = _FormulaDict({
            label: (f"{v:,g}" if isinstance(v, (int, float)) else str(v))
            for label, v in values.items() if v is not None})
        try:
            formula_note = template.format_map(formatted)
        except (IndexError, ValueError):
            formula_note = None
        if formula_note:
            # The formula line is the standard note, but a dynamic
            # note from compute (an overpayment warning, a unit
            # mismatch) carries information the formula cannot —
            # keep both rather than discarding it.
            if note and note != formula_note:
                display_note = f"{formula_note} — {note}"
            else:
                display_note = formula_note
    out["note"] = display_note
    chart_fn = spec.get("chart")
    if chart_fn:
        try:
            chart = chart_fn(values)
        except Exception:
            chart = None
        if chart:
            out["chart"] = _json_safe(chart)
    STATE.persist_run(mode, item, f"{mode}:{item}", snapshot,
                      f"{headline} {unit}".strip(), log=log,
                      save_inputs=save)
    return out


# ---------------------------------------------------------------------------
# engineering conversions
# ---------------------------------------------------------------------------
PAIR_FIELDS = {
    "pair_m_to_ftin": ["Metres"],
    "pair_ftin_to_m": ["Feet", "Inches"],
    "pair_kg_to_stlb": ["Kilograms"],
    "pair_stlb_to_kg": ["Stone", "Pounds"],
}


def _fractional_inches(inches):
    """A length in inches as workshop fractions (the Qt _table_texts)."""
    if not math.isfinite(inches):
        return str(inches)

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


def _eng_table(category, values, source, pair_name=None):
    """(names, texts) for the all-units breakdown, as the Qt app."""
    if category == PAIR_CATEGORY:
        kind = PAIRS[pair_name][1]
        if kind == "pair_m_to_ftin":
            feet, inches = metres_to_feet_inches(values[0])
            return (["Metres", "Feet & inches", "Total inches",
                     "Centimetres"],
                    [f"{values[0]:g}", f"{feet} ft  {inches:g} in",
                     _tfmt(values[0] / 0.0254), _tfmt(values[0] * 100)])
        if kind == "pair_ftin_to_m":
            metres = feet_inches_to_metres(values[0], values[1])
            total_inches = values[0] * 12 + values[1]
            return (["Feet & inches", "Metres", "Total inches",
                     "Centimetres"],
                    [f"{values[0]:g} ft  {values[1]:g} in",
                     _tfmt(metres), _tfmt(total_inches), _tfmt(metres * 100)])
        if kind == "pair_kg_to_stlb":
            stone, pounds = kilograms_to_stone_pounds(values[0])
            return (["Kilograms", "Stone & pounds", "Total pounds",
                     "Grams"],
                    [f"{values[0]:g}", f"{stone} st  {pounds} lb",
                     _tfmt(values[0] / 0.45359237), _tfmt(values[0] * 1000)])
        kilograms = stone_pounds_to_kilograms(values[0], values[1])
        return (["Stone & pounds", "Kilograms", "Total pounds", "Grams"],
                [f"{values[0]:g} st  {values[1]:g} lb",
                 _tfmt(kilograms), _tfmt(values[0] * 14 + values[1]),
                 _tfmt(kilograms * 1000)])
    if category == "Temperature":
        return (list(TEMPERATURE_UNITS),
                [_tfmt(convert_temperature(values[0], source, unit))
                 for unit in TEMPERATURE_UNITS])
    texts = [_tfmt(convert(values[0], category, source, unit))
             for unit in UNITS[category]]
    names = list(UNITS[category])
    if category == "Length":
        inches = convert(values[0], "Length", source, "inches")
        texts.append(_fractional_inches(inches))
        names.append('Nearest 1/16" & 1/32"')
    return names, texts


def run_engineering(category, raw, log=True, save=False):
    out = {"ok": False, "headline": None, "unit": "", "rows": [],
           "note": "", "chart": None}
    if category == PAIR_CATEGORY:
        pair_name = raw.get("pair") or next(iter(PAIRS))
        if pair_name not in PAIRS:
            pair_name = next(iter(PAIRS))
        kind = PAIRS[pair_name][1]
        raws = raw.get("values") or []
        values = [num_or_expr(str(r)) if r is not None else None
                  for r in raws]
        while len(values) < len(PAIR_FIELDS[kind]):
            values.append(None)
        if any(v is None for v in values[:len(PAIR_FIELDS[kind])]):
            STATE.persist_run(
                "Engineering", category,
                f"Engineering:{category}:{pair_name}",
                {"pair": pair_name,
                 **{f"e{i}": ("" if r is None else str(r))
                    for i, r in enumerate(raws)}}, None,
                save_inputs=save)
            return out
        values = values[:len(PAIR_FIELDS[kind])]
        if kind == "pair_m_to_ftin":
            feet, inches = metres_to_feet_inches(values[0])
            headline, unit = f"{feet} ft  {inches:g} in", ""
        elif kind == "pair_ftin_to_m":
            headline = fmt(feet_inches_to_metres(values[0], values[1]))
            unit = "metres"
        elif kind == "pair_kg_to_stlb":
            stone, pounds = kilograms_to_stone_pounds(values[0])
            headline, unit = f"{stone} st  {pounds} lb", ""
        else:
            headline = fmt(stone_pounds_to_kilograms(values[0],
                                                      values[1]))
            unit = "kilograms"
        names, texts = _eng_table(category, values, None, pair_name)
        out.update(ok=True, headline=headline, unit=unit,
                   rows=[{"name": n, "value": v}
                         for n, v in zip(names, texts)])
        STATE.persist_run(
            "Engineering", category,
            f"Engineering:{category}:{pair_name}",
            {"pair": pair_name,
             **{f"e{i}": str(r) for i, r in enumerate(raws)}},
            f"{pair_name}: {headline} {unit}".strip(), log=log,
            save_inputs=save)
        return out

    source = raw.get("from")
    target = raw.get("to")
    units = list(TEMPERATURE_UNITS) if category == "Temperature" \
        else list(UNITS[category])
    if source not in units:
        source = units[0]
    if target not in units:
        target = units[1] if len(units) > 1 else units[0]
    value = num_or_expr(str(raw.get("value", "")))
    snapshot = {"value": str(raw.get("value", "")), "from": source,
                "to": target}
    if value is None:
        STATE.persist_run("Engineering", category,
                          f"Engineering:{category}", snapshot, None,
                          save_inputs=save)
        return out
    if category == "Temperature":
        celsius = (value - 32.0) * 5.0 / 9.0 if source == "fahrenheit" \
            else value - 273.15 if source == "kelvin" else value
        if celsius < -273.15 - 1e-9:
            out["note"] = ("Below absolute zero (−273.15 °C) — nothing "
                           "can be colder than that.")
            STATE.persist_run("Engineering", category,
                              f"Engineering:{category}", snapshot, None,
                              save_inputs=save)
            return out
        result = convert_temperature(value, source, target)
        unit = target
        factor = ""
    else:
        result = convert(value, category, source, target)
        unit = _singular(target) if result == 1 else target
        f = UNITS[category][source] / UNITS[category][target]
        factor = f"1 {_singular(source)} = {f:,.6g} " \
                 f"{_singular(target) if f == 1 else target}"
    names, texts = _eng_table(category, [value], source)
    out.update(ok=True, headline=fmt(result), unit=unit, note=factor,
               rows=[{"name": n, "value": v}
                     for n, v in zip(names, texts)])
    STATE.persist_run("Engineering", category, f"Engineering:{category}",
                      snapshot,
                      f"{value:g} {source} → {fmt(result)} {target}",
                      log=log, save_inputs=save)
    return out


# ---------------------------------------------------------------------------
# currency converter (rates from open.er-api.com, cached in state,
# exactly as the Qt app: fetched once, then works offline)
# ---------------------------------------------------------------------------
_rates_fetching = False
_rates_lock = threading.Lock()


def fetch_rates_async():
    global _rates_fetching
    with _rates_lock:
        if _rates_fetching:
            return
        _rates_fetching = True

    def work():
        global _rates_fetching
        rates = None
        try:
            import urllib.request
            with urllib.request.urlopen(
                    "https://open.er-api.com/v6/latest/USD",
                    timeout=6) as response:
                data = json.loads(response.read().decode("utf-8"))
            rates = data["rates"]
        except Exception:
            rates = None
        with _rates_lock:
            _rates_fetching = False
        if rates:
            with STATE.lock:
                STATE.data["rates"] = {"rates": rates,
                                       "fetched": time.time()}
                STATE.save()

    threading.Thread(target=work, daemon=True).start()


def rates_stale():
    cache = STATE.rates_cache
    return not cache or time.time() - cache.get("fetched", 0) > 24 * 3600


def run_currency(raw, log=True, save=False):
    out = {"ok": False, "headline": None, "unit": "", "rows": [],
           "note": "", "chart": None}
    amount = num_or_expr(str(raw.get("amount", "")))
    custom_raw = str(raw.get("custom", "")).strip()
    custom = num_or_expr(custom_raw) if custom_raw else None
    source = raw.get("from") or "GBP"
    target = raw.get("to") or "USD"
    snapshot = {"amount": str(raw.get("amount", "")), "from": source,
                "to": target, "custom": custom_raw}
    cache = STATE.rates_cache
    rate = custom
    if rate is None and cache:
        rates = cache["rates"]
        if rates.get(source) and rates.get(target):
            rate = rates[target] / rates[source]
    if amount is None or rate is None or rate == 0:
        out["note"] = ("Enter an amount — rates download once, then "
                       "work offline.")
        if amount is not None and cache is None:
            fetch_rates_async()
        STATE.persist_run("Money", CURRENCY_ITEM,
                          f"Money:{CURRENCY_ITEM}", snapshot, None,
                          save_inputs=save)
        return out
    result = amount * rate
    out["ok"] = True
    out["headline"] = f"{result:,.{STATE.places}f}"
    out["unit"] = target
    if custom is not None:
        origin = "your custom rate"
    else:
        fetched = cache["fetched"]
        origin = "rates as of " + datetime.fromtimestamp(fetched) \
            .strftime("%d %b %H:%M")
        if time.time() - fetched > 24 * 3600:
            origin += " · stale (over 24h old) — hit Refresh rates"
    source_name = CURRENCY_NAMES.get(source, "")
    target_name = CURRENCY_NAMES.get(target, "")
    label = f"1 {source} = {rate:,.6g} {target}"
    if source_name and target_name:
        label += f"  ({source_name} → {target_name})"
    out["note"] = f"{label} · {origin}"
    majors = None
    if custom is None and cache:
        rates = cache["rates"]
        majors = [code for code in
                  ("USD", "EUR", "GBP", "JPY", "CAD", "AUD", "CHF", "CNY")
                  if code != source and code in rates]
    if majors:
        rates = cache["rates"]
        out["rows"] = [{"name": code,
                        "value": f"{amount / rates[source] * rates[code]:,.2f}"}
                       for code in majors]
    else:
        out["rows"] = [
            {"name": "Rate", "value": f"{rate:,.6g}"},
            {"name": "Inverse rate", "value": f"{1 / rate:,.6g}"},
            {"name": "You have", "value": f"{amount:,.2f} {source}"},
            {"name": "Converted", "value": f"{result:,.2f} {target}"},
        ]
    STATE.persist_run("Money", CURRENCY_ITEM, f"Money:{CURRENCY_ITEM}",
                      snapshot, f"{amount:g} {source} → "
                                f"{result:,.2f} {target}", log=log,
                      save_inputs=save)
    return out


# ---------------------------------------------------------------------------
# metadata for the front end
# ---------------------------------------------------------------------------
def tool_kind(mode, item):
    if mode == "Engineering":
        return "engineering"
    if mode == "Money" and item == CURRENCY_ITEM:
        return "currency"
    return "calculator"


def _home_mode():
    """The category Home should open on: the mode of the newest
    history entry, so the first paint matches where the bench will
    land instead of flashing the first mode and jumping."""
    with STATE.lock:
        history = list(STATE.history)
    if history and history[-1].get("mode") in MODES:
        return history[-1]["mode"]
    return MODES[0]


def meta():
    groups = {}
    for mode in MODES:
        plan = []
        grouped = set()
        for name, items in MODE_GROUPS.get(mode, []):
            plan.append({"heading": name, "items": items})
            grouped.update(items)
        rest = [i for i in MODE_ITEMS[mode] if i not in grouped]
        if rest:
            plan.append({"heading": None, "items": rest})
        groups[mode] = plan
    return {
        "modes": MODES,
        "items": MODE_ITEMS,
        "groups": groups,
        "kinds": {mode: {item: tool_kind(mode, item)
                         for item in MODE_ITEMS[mode]}
                  for mode in MODES},
        "charts": {mode: [item for item in MODE_ITEMS[mode]
                          if "chart" in MODE_BOOKS.get(mode, {}).get(
                              item, {})]
                   for mode in MODES},
        "home_mode": _home_mode(),
        "accents": {mode: THEMES[mode][0] for mode in MODES},
        "palette": PALETTES["dark"],
        "footers": MODE_FOOTERS,
        "footer_subs": MODE_FOOTER_SUB,
        "eng_about": ENG_ABOUT,
        "pair_category": PAIR_CATEGORY,
        "pairs": list(PAIRS),
        "pair_kinds": {name: kind for name, (_x, kind) in PAIRS.items()},
        "pair_fields": PAIR_FIELDS,
        "categories": CATEGORIES,
        "units": {cat: list(UNITS[cat]) for cat in UNITS},
        "temperature_units": list(TEMPERATURE_UNITS),
        "imperial_first": IMPERIAL_FIRST,
        "placeholders": FIELD_PLACEHOLDERS,
        "pins": STATE.pins,
        "places": STATE.places,
        "fmt_mode": STATE.fmt_mode,
        "contexts": sorted(STATE.contexts),
        "context": STATE.data.get("context") or "",
        "units_pref": STATE.data.get("units_pref"),
        "profile": STATE.profile,
        "last": {"mode": STATE.data.get("last_mode"),
                 "item": STATE.data.get("last_item")},
    }


# Web-layer presentation extras the desktop data doesn't carry:
# a one-line explanation under a field whose label alone is cryptic,
# and first-run unit defaults for the engineering categories whose
# table order starts somewhere unhelpful (Length opens on millimetres
# -> micrometres, Time on nanoseconds -> microseconds).
FIELD_HINTS = {
    "Pie weights (%)":
        "Optional — split across the holdings in an investment pie, "
        "e.g. 60, 25, 15. Fills the two “(pie)” rows: the monthly "
        "contribution and the end balance split those ways.",
}

DEFAULT_UNITS = {
    "Length": ("metres", "centimetres"),
    "Time": ("seconds", "minutes"),
}


def tool_spec(mode, item):
    kind = tool_kind(mode, item)
    key = f"{mode}:{item}"
    spec = {"mode": mode, "item": item, "kind": kind,
            "pinned": key in STATE.pins,
            "saved": STATE.saved_inputs.get(key)}
    if kind == "calculator":
        book = MODE_BOOKS[mode][item]
        fields = []
        for f in book["fields"]:
            entry = {"label": f["label"], "type": f["type"],
                     "optional": bool(f.get("optional")),
                     "default": f.get("default", "")}
            # Profile prefill: a field whose label matches a profile
            # key opens with the profile value, unless the tool has a
            # saved input for it (the frontend prefers saved inputs).
            profile_value = STATE.profile.get(f["label"])
            if profile_value is not None:
                entry["default"] = profile_value if isinstance(
                    profile_value, str) else f"{profile_value:g}"
            if f["type"] == "choice":
                entry["options"] = list(f["options"])
            if f["type"] == "date" and entry["default"] == "today":
                entry["default"] = date.today().isoformat()
            placeholder = FIELD_PLACEHOLDERS.get(f["label"])
            if placeholder:
                entry["placeholder"] = placeholder
            hint = FIELD_HINTS.get(f["label"])
            if hint:
                entry["hint"] = hint
            fields.append(entry)
        spec["fields"] = fields
        spec["about"] = book.get("about", "")
        spec["has_chart"] = "chart" in book
    elif kind == "engineering":
        spec["about"] = ENG_ABOUT.get(item, "")
        if item == PAIR_CATEGORY:
            spec["pairs"] = list(PAIRS)
            spec["pair_fields"] = PAIR_FIELDS
            with STATE.lock:
                saved_inputs = dict(STATE.saved_inputs)
            saved_pairs = {}
            for pair_name in PAIRS:
                snap = saved_inputs.get(
                    f"Engineering:{item}:{pair_name}")
                if snap:
                    saved_pairs[pair_name] = snap
            spec["saved_pairs"] = saved_pairs
            spec["saved_pair"] = next(iter(saved_pairs.values()), None)
        else:
            spec["units"] = list(TEMPERATURE_UNITS) \
                if item == "Temperature" else list(UNITS[item])
            if item in DEFAULT_UNITS:
                spec["default_from"], spec["default_to"] = \
                    DEFAULT_UNITS[item]
    else:  # currency
        spec["about"] = ("Live mid-market rates (open.er-api.com), "
                         "downloaded once and cached — or type your "
                         "own rate.")
        cache = STATE.rates_cache
        if cache and cache.get("rates"):
            spec["currencies"] = sorted(cache["rates"])
        else:
            from qt_data import CURRENCIES
            spec["currencies"] = list(CURRENCIES)
        spec["rates_fetching"] = _rates_fetching
    return spec


def run(mode, item, raw, log=True, save=False):
    kind = tool_kind(mode, item)
    # Save is the single gate for all persistence: a run that is not
    # an explicit save writes no history entry, whatever the client
    # claims. Unit conversions (lengths, temperatures, currency) and
    # date lookups never write history at all, even when saved.
    if not save:
        log = False
    if kind in ("engineering", "currency") or mode == "Date":
        log = False
    if kind == "engineering":
        return run_engineering(item, raw, log=log, save=save)
    if kind == "currency":
        return run_currency(raw, log=log, save=save)
    return run_calculator(mode, item, raw, log=log, save=save)
