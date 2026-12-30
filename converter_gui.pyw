"""Unit Converter - GUI version (engineering edition).

An Apple-style dark interface with three modes, switched from the menu
under the title:

- Engineering: the unit converter (12 categories, exact SI factors)
- Body: health & fitness calculators (BMI, BMR, TDEE, body fat, macros,
  protein, water, one-rep max, pace, ...) picked from Omni Calculator
- Money: finance calculators (compound interest, savings goal, salary,
  loan, ROI, pay rise, CAGR, ...) picked from Omni Calculator

Results update live as you type. The table under the result (all units,
or a calculator's breakdown) only appears when the window is maximised,
so the normal window stays compact. Plain tk widgets only, so the theme
renders identically on Windows.
"""

import tkinter as tk

from calculators import BODY_CALCULATORS, MONEY_CALCULATORS
from conversion_functions import (
    TEMPERATURE_UNITS,
    UNITS,
    convert,
    convert_temperature,
    feet_inches_to_metres,
    kilograms_to_stone_pounds,
    metres_to_feet_inches,
    stone_pounds_to_kilograms,
)

# Apple dark-mode palette
BG = "#1c1c1e"          # content background
SIDEBAR = "#141415"     # structural region, heavier material
PANEL = "#2c2c2e"       # grouped inset panel
FIELD = "#3a3a3c"       # control fill
TEXT = "#ffffff"
SECONDARY = "#aeaeb2"   # secondary text
FAINT = "#636366"       # tertiary text
ACCENT = "#0a84ff"      # system blue
ACCENT_PRESS = "#0060df"

TITLE = ("Segoe UI", 17, "bold")
SUBTITLE = ("Segoe UI", 10)
SECTION = ("Segoe UI", 9, "bold")
LABEL = ("Segoe UI", 10)
LABEL_MED = ("Segoe UI", 10, "bold")
SIDEBAR_FONT = ("Segoe UI", 11)
READOUT = ("Segoe UI Light", 34)
READOUT_UNIT = ("Segoe UI", 15)
INPUT = ("Segoe UI", 17)

PAIR_CATEGORY = "Feet & inches, stone & pounds"

PAIRS = {
    "Metres to feet and inches": (["Metres"], "pair_m_to_ftin"),
    "Feet and inches to metres": (["Feet", "Inches"], "pair_ftin_to_m"),
    "Kilograms to stone and pounds": (["Kilograms"], "pair_kg_to_stlb"),
    "Stone and pounds to kilograms": (["Stone", "Pounds"], "pair_stlb_to_kg"),
}

CATEGORIES = list(UNITS) + ["Temperature", PAIR_CATEGORY]

MODES = ["Engineering", "Body", "Money"]
MODE_ITEMS = {
    "Engineering": CATEGORIES,
    "Body": list(BODY_CALCULATORS),
    "Money": list(MONEY_CALCULATORS),
}
MODE_BOOKS = {"Body": BODY_CALCULATORS, "Money": MONEY_CALCULATORS}
MODE_FOOTERS = {
    "Engineering": None,  # built from the unit tables
    "Body": f"{len(BODY_CALCULATORS)} health & fitness calculators",
    "Money": f"{len(MONEY_CALCULATORS)} finance calculators",
}


def pill_menu(parent, variable, options, width=22, bg=FIELD):
    """A flat dropdown styled as a filled pill."""
    button = tk.OptionMenu(parent, variable, *options)
    button.config(font=LABEL_MED, bg=bg, fg=TEXT, activebackground=ACCENT,
                  activeforeground="white", relief="flat", highlightthickness=0,
                  borderwidth=0, width=width, anchor="w", padx=10, pady=5,
                  cursor="hand2")
    menu = button.nametowidget(button.menuname)
    menu.config(bg=PANEL, fg=TEXT, activebackground=ACCENT, activeforeground="white",
                font=LABEL, relief="flat", borderwidth=0)
    return button


class ConverterApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Converter")
        self.configure(bg=BG)
        self.geometry("780x560")
        self.resizable(True, True)
        self.minsize(720, 520)
        self.bind("<Configure>", self._on_resize)

        self.mode = "Engineering"
        self.category = "Pressure"
        self.selection = "Pressure"
        self.entries = []
        self.from_var = None
        self.to_var = None
        self.pair_var = None
        self.calc_widgets = []
        self.result_unit = ""
        self.places = 4
        self._table_visible = None

        self._build_sidebar()
        self._build_main()
        self.rebuild_rows()
        self.build_panel()
        self._apply_table_visibility(False)

    # --- layout -------------------------------------------------------------

    def _build_sidebar(self):
        bar = tk.Frame(self, bg=SIDEBAR, width=252)
        bar.pack(side="left", fill="y")
        bar.pack_propagate(False)
        tk.Label(bar, text="Converter", font=TITLE, bg=SIDEBAR, fg=TEXT,
                 anchor="w").pack(fill="x", padx=18, pady=(18, 0))
        self.mode_var = tk.StringVar(value="Engineering")
        self.mode_var.trace_add("write", lambda *_a: self.switch_mode())
        pill_menu(bar, self.mode_var, MODES, width=24).pack(
            fill="x", padx=14, pady=(8, 14))
        self.rows_header = tk.Label(bar, text="CATEGORIES", font=SECTION,
                                    bg=SIDEBAR, fg=FAINT, anchor="w")
        self.rows_header.pack(fill="x", padx=18, pady=(0, 6))
        self.rows_frame = tk.Frame(bar, bg=SIDEBAR)
        self.rows_frame.pack(fill="x")
        tk.Frame(bar, bg=SIDEBAR).pack(fill="both", expand=True)
        self.footer_label = tk.Label(bar, text="", font=("Segoe UI", 9),
                                     bg=SIDEBAR, fg=FAINT, justify="left",
                                     anchor="w")
        self.footer_label.pack(fill="x", padx=18, pady=(0, 14))
        self.rows = {}

    def _build_main(self):
        main = tk.Frame(self, bg=BG)
        main.pack(side="left", fill="both", expand=True, padx=22, pady=18)
        self.main = main

        tk.Label(main, text="CONVERT", font=SECTION, bg=BG, fg=FAINT,
                 anchor="w").pack(fill="x", pady=(2, 6))
        self.panel = tk.Frame(main, bg=PANEL)
        self.panel.pack(fill="x", ipady=6)

        tk.Label(main, text="RESULT", font=SECTION, bg=BG, fg=FAINT,
                 anchor="w").pack(fill="x", pady=(18, 6))
        self.result_panel = tk.Frame(main, bg=PANEL)
        self.result_panel.pack(fill="x", ipady=8)
        readout_row = tk.Frame(self.result_panel, bg=PANEL)
        readout_row.pack(fill="x", padx=16)
        self.readout = tk.Label(readout_row, text="—", font=READOUT, bg=PANEL,
                                fg=TEXT, anchor="e")
        self.readout.pack(side="left", fill="x", expand=True)
        self.readout_unit_label = tk.Label(readout_row, text="", font=READOUT_UNIT,
                                            bg=PANEL, fg=SECONDARY, anchor="w")
        self.readout_unit_label.pack(side="left", padx=(8, 0))
        self.factor = tk.Label(self.result_panel, text="", font=SUBTITLE, bg=PANEL,
                               fg=FAINT, anchor="w")
        self.factor.pack(fill="x", padx=16, pady=(2, 0))

        controls = tk.Frame(main, bg=BG)
        controls.pack(side="bottom", fill="x", pady=(12, 0))
        self.controls = controls
        tk.Label(controls, text="Decimal places", font=LABEL, bg=BG,
                 fg=SECONDARY).pack(side="left")
        stepper = tk.Frame(controls, bg=FIELD)
        stepper.pack(side="left", padx=(10, 0))
        self._stepper_button(stepper, "−", -1).pack(side="left")
        self.places_label = tk.Label(stepper, text="4", font=LABEL_MED, bg=FIELD,
                                     fg=TEXT, width=3)
        self.places_label.pack(side="left")
        self._stepper_button(stepper, "+", 1).pack(side="left")
        self.copy_button = tk.Button(controls, text="Copy Result", font=LABEL_MED,
                                     bg=ACCENT, fg="white", activebackground=ACCENT_PRESS,
                                     activeforeground="white", relief="flat", padx=16,
                                     pady=5, cursor="hand2", command=self.copy_result)
        self.copy_button.pack(side="right")

        self.table_title = tk.Label(main, text="ALL UNITS", font=SECTION, bg=BG,
                                    fg=FAINT, anchor="w")
        self.table_panel = tk.Frame(main, bg=PANEL)
        self.table_labels = []

    def _stepper_button(self, parent, text, delta):
        return tk.Button(parent, text=text, font=LABEL_MED, bg=FIELD, fg=TEXT,
                         activebackground=ACCENT, activeforeground="white",
                         relief="flat", width=3, cursor="hand2",
                         command=lambda: self.change_places(delta))

    # --- sidebar behaviour ----------------------------------------------------

    def rebuild_rows(self):
        for widget in self.rows_frame.winfo_children():
            widget.destroy()
        self.rows = {}
        for name in MODE_ITEMS[self.mode]:
            row = tk.Label(self.rows_frame, text=name, font=SIDEBAR_FONT,
                           bg=SIDEBAR, fg=TEXT, anchor="w", padx=12, pady=6,
                           cursor="hand2")
            row.pack(fill="x", padx=8, pady=1)
            row.bind("<ButtonPress-1>", lambda _e, n=name: self._press_row(n))
            row.bind("<ButtonRelease-1>", lambda _e, n=name: self.select_item(n))
            self.rows[name] = row
        self._paint_rows()
        self.rows_header.config(
            text="CATEGORIES" if self.mode == "Engineering" else "CALCULATORS")
        if self.mode == "Engineering":
            total_units = sum(len(v) for v in UNITS.values())
            footer = f"{total_units} units · {len(CATEGORIES)} categories\n" \
                     "Exact SI conversion factors"
        else:
            footer = MODE_FOOTERS[self.mode] + "\nPicked from Omni Calculator"
        self.footer_label.config(text=footer)

    def _paint_rows(self):
        for name, row in self.rows.items():
            if name == self.selection:
                row.config(bg=ACCENT, fg="white", font=("Segoe UI", 11, "bold"))
            else:
                row.config(bg=SIDEBAR, fg=TEXT, font=SIDEBAR_FONT)

    def _press_row(self, name):
        if name != self.selection:
            self.rows[name].config(bg=FIELD)

    def select_item(self, name):
        self.selection = name
        if self.mode == "Engineering":
            self.category = name
        self._paint_rows()
        self.build_panel()

    def switch_mode(self):
        mode = self.mode_var.get()
        if mode == self.mode:
            return
        self.mode = mode
        self.selection = MODE_ITEMS[mode][0]
        if mode == "Engineering":
            self.category = self.selection
        self.rebuild_rows()
        self.build_panel()

    # --- panels ---------------------------------------------------------------

    def _entry(self, parent, row, label, default=""):
        tk.Label(parent, text=label, font=LABEL, bg=PANEL, fg=SECONDARY).grid(
            row=row, column=0, sticky="w", padx=(16, 8), pady=7)
        entry = tk.Entry(parent, font=INPUT, bg=FIELD, fg=TEXT, width=14,
                         insertbackground="white", relief="flat")
        entry.grid(row=row, column=1, sticky="ew", pady=7, padx=(0, 16))
        if default:
            entry.insert(0, default)
        entry.bind("<KeyRelease>", lambda _e: self.update_result())
        entry.bind("<Return>", lambda _e: self.update_result())
        entry.bind("<Escape>", lambda _e: (entry.delete(0, "end"), self.update_result()))
        return entry

    def _picker_row(self, parent, row, label, units, default_index=0):
        tk.Label(parent, text=label, font=LABEL, bg=PANEL, fg=SECONDARY).grid(
            row=row, column=0, sticky="w", padx=(16, 8), pady=7)
        variable = tk.StringVar(value=units[default_index])
        variable.trace_add("write", lambda *_a: self.update_result())
        pill_menu(parent, variable, units).grid(row=row, column=1, sticky="w", pady=7)
        return variable

    def build_panel(self):
        for widget in self.panel.winfo_children():
            widget.destroy()
        self.entries = []
        self.calc_widgets = []
        self.from_var = None
        self.to_var = None
        previous_pair = self.pair_var.get() if self.pair_var is not None else None
        self.pair_var = None
        self._previous_pair = previous_pair
        self.panel.columnconfigure(1, weight=1)
        if self.mode == "Engineering":
            self._build_engineering_panel()
        else:
            self._build_calc_panel()
        if self.entries:
            self.entries[0].focus_set()
        self.build_table()
        self.update_result()

    def _build_engineering_panel(self):
        category = self.category
        if category == PAIR_CATEGORY:
            current = self._previous_pair or list(PAIRS)[0]
            self.pair_var = tk.StringVar(value=current)
            self.pair_var.trace_add("write", lambda *_a: self.build_panel())
            tk.Label(self.panel, text="Conversion", font=LABEL, bg=PANEL,
                     fg=SECONDARY).grid(row=0, column=0, sticky="w", padx=(16, 8), pady=7)
            pill_menu(self.panel, self.pair_var, list(PAIRS), width=30).grid(
                row=0, column=1, sticky="w", pady=7)
            labels, _kind = PAIRS[self.pair_var.get()]
            for i, label in enumerate(labels):
                self.entries.append(self._entry(self.panel, i + 1, label))
        else:
            units = TEMPERATURE_UNITS if category == "Temperature" else list(UNITS[category])
            self.entries.append(self._entry(self.panel, 0, "Value"))
            self.from_var = self._picker_row(self.panel, 1, "From", units)
            swap = tk.Button(self.panel, text="⇅  Swap", font=LABEL_MED, bg=PANEL,
                             fg=ACCENT, activebackground=FIELD, activeforeground=ACCENT,
                             relief="flat", cursor="hand2", command=self.swap_units)
            swap.grid(row=2, column=1, sticky="w", pady=2)
            self.to_var = self._picker_row(self.panel, 3, "To", units,
                                           default_index=1 if len(units) > 1 else 0)

    def _build_calc_panel(self):
        spec = MODE_BOOKS[self.mode][self.selection]
        for i, field in enumerate(spec["fields"]):
            if field["type"] == "choice":
                variable = self._picker_row(
                    self.panel, i, field["label"], field["options"],
                    default_index=field["options"].index(field["default"]))
                self.calc_widgets.append((field, variable))
            else:
                label = field["label"] + (" (optional)" if field["optional"] else "")
                entry = self._entry(self.panel, i, label, field["default"])
                self.calc_widgets.append((field, entry))
                self.entries.append(entry)

    def swap_units(self):
        from_value, to_value = self.from_var.get(), self.to_var.get()
        self.from_var.set(to_value)
        self.to_var.set(from_value)
        self.update_result()

    # --- table (only visible when maximised) -----------------------------------

    def _table_names(self):
        if self.mode != "Engineering":
            return list(MODE_BOOKS[self.mode][self.selection]["rows"])
        category = self.category
        if category == PAIR_CATEGORY:
            kind = PAIRS[self.pair_var.get()][1]
            return {
                "pair_m_to_ftin": ["Metres", "Feet and inches", "Total inches", "Centimetres"],
                "pair_ftin_to_m": ["Feet and inches", "Metres", "Total inches", "Centimetres"],
                "pair_kg_to_stlb": ["Kilograms", "Stone and pounds", "Total pounds", "Grams"],
                "pair_stlb_to_kg": ["Stone and pounds", "Kilograms", "Total pounds", "Grams"],
            }[kind]
        if category == "Temperature":
            return list(TEMPERATURE_UNITS)
        return list(UNITS[category])

    def build_table(self):
        for widget in self.table_panel.winfo_children():
            widget.destroy()
        self.table_labels = []
        self.table_panel.columnconfigure(1, weight=1)
        self.table_panel.columnconfigure(3, weight=1)
        self.table_title.config(
            text="ALL UNITS" if self.mode == "Engineering" else "BREAKDOWN")
        for i, name in enumerate(self._table_names()):
            row, col = divmod(i, 2)
            tk.Label(self.table_panel, text=name, font=LABEL, bg=PANEL,
                     fg=SECONDARY).grid(row=row, column=col * 2, sticky="w",
                                        padx=(16 if col == 0 else 28, 8), pady=4)
            value = tk.Label(self.table_panel, text="—", font=LABEL_MED, bg=PANEL,
                             fg=TEXT, anchor="e")
            value.grid(row=row, column=col * 2 + 1, sticky="e",
                       padx=(0, 16 if col == 1 else 8), pady=4)
            self.table_labels.append(value)

    def _apply_table_visibility(self, zoomed):
        if self._table_visible == zoomed:
            return
        self._table_visible = zoomed
        if zoomed:
            self.result_panel.pack_configure(expand=False, fill="x")
            self.table_title.pack(fill="x", pady=(18, 6), before=self.controls)
            self.table_panel.pack(fill="both", expand=True, ipady=6,
                                  before=self.controls)
        else:
            self.table_title.pack_forget()
            self.table_panel.pack_forget()
            self.result_panel.pack_configure(expand=True, fill="both")

    def _fmt(self, value):
        return f"{value:.{self.places}f}"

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
        return [self._fmt(convert(values[0], category, self.from_var.get(), unit))
                for unit in UNITS[category]]

    def _set_table(self, texts):
        for i, label in enumerate(self.table_labels):
            label.config(text=texts[i] if texts and i < len(texts) else "—")

    def _on_resize(self, event):
        if event.widget is not self:
            return
        size = 34 if event.width < 950 else 42 if event.width < 1200 else 52
        if getattr(self, "_readout_size", 34) != size:
            self._readout_size = size
            self.readout.config(font=("Segoe UI Light", size))
        try:
            self._apply_table_visibility(self.state() == "zoomed")
        except tk.TclError:
            pass

    # --- results --------------------------------------------------------------

    def change_places(self, delta):
        self.places = max(0, min(8, self.places + delta))
        self.places_label.config(text=str(self.places))
        self.update_result()

    def _set_readout(self, text, unit=""):
        self.readout.config(text=text)
        self.readout_unit_label.config(text=unit)

    def update_result(self):
        if self.mode == "Engineering":
            self._update_engineering()
        else:
            self._update_calc()

    def _update_engineering(self):
        category = self.category
        try:
            values = [float(entry.get()) for entry in self.entries]
        except (ValueError, tk.TclError):
            self._set_readout("—")
            self.factor.config(text="Enter a number to convert.")
            self._set_table(None)
            return
        if any(v < 0 for v in values) and category != "Temperature":
            self._set_readout("—")
            self.factor.config(text="Values must be zero or more.")
            self._set_table(None)
            return

        if category == PAIR_CATEGORY:
            text, note = self._pair_result(values)
            self._set_readout(text)
            self.factor.config(text=note)
            self._set_table(self._table_texts(values))
            return

        if category == "Temperature":
            result = convert_temperature(values[0], self.from_var.get(), self.to_var.get())
            note = f"{self.from_var.get()} to {self.to_var.get()}"
        else:
            result = convert(values[0], category, self.from_var.get(), self.to_var.get())
            factor = UNITS[category][self.from_var.get()] / UNITS[category][self.to_var.get()]
            note = f"1 {self.from_var.get()} = {factor:.6g} {self.to_var.get()}"
        self.factor.config(text=note)
        self.result_unit = self.to_var.get()
        self._set_readout(f"{result:.{self.places}f}", self.result_unit)
        self._set_table(self._table_texts(values))

    def _update_calc(self):
        spec = MODE_BOOKS[self.mode][self.selection]
        values = {}
        valid = True
        for field, widget in self.calc_widgets:
            if field["type"] == "choice":
                values[field["label"]] = widget.get()
            else:
                text = widget.get().strip()
                if not text:
                    values[field["label"]] = None
                    if not field["optional"]:
                        valid = False
                else:
                    try:
                        values[field["label"]] = float(text)
                    except ValueError:
                        valid = False
        if not valid:
            self._set_readout("—")
            self.factor.config(text="Fill in the fields to calculate.")
            self._set_table(None)
            return
        try:
            result = spec["compute"](values, self._fmt)
        except (ValueError, ZeroDivisionError, OverflowError, KeyError, TypeError):
            result = None
        if result is None:
            self._set_readout("—")
            self.factor.config(text="Check the inputs.")
            self._set_table(None)
            return
        headline, unit, rows, note = result
        self._set_readout(headline, unit)
        self.factor.config(text=note)
        self._set_table(rows)

    def _pair_result(self, values):
        kind = PAIRS[self.pair_var.get()][1]
        if kind == "pair_m_to_ftin":
            feet, inches = metres_to_feet_inches(values[0])
            return f"{feet} ft  {inches:g} in", "metres to feet and inches"
        if kind == "pair_ftin_to_m":
            metres = feet_inches_to_metres(values[0], values[1])
            return f"{metres:g}", "metres, from feet and inches"
        if kind == "pair_kg_to_stlb":
            stone, pounds = kilograms_to_stone_pounds(values[0])
            return f"{stone} st  {pounds} lb", "kilograms to stone and pounds"
        kilograms = stone_pounds_to_kilograms(values[0], values[1])
        return f"{kilograms:g}", "kilograms, from stone and pounds"

    def copy_result(self):
        text = self.readout.cget("text")
        if text != "—":
            unit = self.readout_unit_label.cget("text")
            self.clipboard_clear()
            self.clipboard_append(f"{text} {unit}".strip())
            self.copy_button.config(text="Copied ✓")
            self.after(1200, lambda: self.copy_button.config(text="Copy Result"))


if __name__ == "__main__":
    ConverterApp().mainloop()
