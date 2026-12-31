"""UnitBox state file: load, save and the compaction key migration.

The migration tables and functions below are copied verbatim from
the CustomTkinter GUI so a state file written by either edition is
read identically by the other: same converter_state.json schema, same
"Mode:Tool" keys, same remaps on load. Load/save replicate the Tk
app's _load_state/_write_state_file semantics (newest of main and
fallback file wins, enum fields sanitised, atomic replace on write).
"""

import json
import os
import sys
from pathlib import Path

# In a PyInstaller onefile build __file__ lives in the temp unpack
# folder, which is wiped on exit — state must sit next to the .exe
# itself so pins/history survive between runs (and so an existing
# state file dropped beside the .exe is picked up).
if getattr(sys, "frozen", False):
    APP_DIR = Path(sys.executable).resolve().parent
else:
    APP_DIR = Path(__file__).resolve().parent

STATE_PATH = APP_DIR / "converter_state.json"
FALLBACK_STATE_PATH = Path.home() / ".converter" / "converter_state.json"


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




def load_state():
    """The Tk app's _load_state, as a module function."""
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
    # the fallback, the fallback is the live one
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


def write_state_file(path, payload):
    """Atomic write: temp file + os.replace, so a crash mid-save
    can never truncate the real state file. The temp name carries
    the pid so two running instances can't race on one .tmp."""
    temp = path.with_suffix(f".{os.getpid()}.tmp")
    temp.write_text(payload, encoding="utf-8")
    os.replace(temp, path)


def save_state_dict(state):
    """Write the state dict to STATE_PATH, falling back to the
    per-user path when the app folder is read-only."""
    payload = json.dumps(state)
    try:
        write_state_file(STATE_PATH, payload)
    except Exception:
        try:
            FALLBACK_STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
            write_state_file(FALLBACK_STATE_PATH, payload)
        except Exception:
            pass
