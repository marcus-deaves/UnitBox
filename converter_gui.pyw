"""Unit Converter - GUI version (engineering edition).

An Apple-style dark interface over conversion_functions.py: a sidebar of
categories, grouped inset panels, and a readout that updates live the
instant a digit is typed or a unit changes. Plain tk widgets only, so
the theme renders identically on Windows.
"""

import tkinter as tk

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


def pill_menu(parent, variable, options, width=22):
    """A flat dropdown styled as a filled pill."""
    button = tk.OptionMenu(parent, variable, *options)
    button.config(font=LABEL_MED, bg=FIELD, fg=TEXT, activebackground=ACCENT,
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

        self.category = "Pressure"
        self.entries = []
        self.from_var = None
        self.to_var = None
        self.pair_var = None
        self.result_unit = ""
        self.places = 4

        self._build_sidebar()
        self._build_main()
        self.build_panel()

    # --- layout -------------------------------------------------------------

    def _build_sidebar(self):
        bar = tk.Frame(self, bg=SIDEBAR, width=252)
        bar.pack(side="left", fill="y")
        bar.pack_propagate(False)
        tk.Label(bar, text="Converter", font=TITLE, bg=SIDEBAR, fg=TEXT,
                 anchor="w").pack(fill="x", padx=18, pady=(18, 0))
        tk.Label(bar, text="Engineering Edition", font=SUBTITLE, bg=SIDEBAR,
                 fg=SECONDARY, anchor="w").pack(fill="x", padx=18, pady=(0, 16))
        tk.Label(bar, text="CATEGORIES", font=SECTION, bg=SIDEBAR, fg=FAINT,
                 anchor="w").pack(fill="x", padx=18, pady=(0, 6))
        self.rows = {}
        for name in CATEGORIES:
            row = tk.Label(bar, text=name, font=SIDEBAR_FONT, bg=SIDEBAR, fg=TEXT,
                           anchor="w", padx=12, pady=6, cursor="hand2")
            row.pack(fill="x", padx=8, pady=1)
            row.bind("<ButtonPress-1>", lambda _e, n=name: self._press_row(n))
            row.bind("<ButtonRelease-1>", lambda _e, n=name: self.select_category(n))
            self.rows[name] = row
        self._paint_rows()
        tk.Frame(bar, bg=SIDEBAR).pack(fill="both", expand=True)
        total_units = sum(len(v) for v in UNITS.values())
        tk.Label(bar, text=f"{total_units} units · {len(CATEGORIES)} categories\n"
                           "Exact SI conversion factors",
                 font=("Segoe UI", 9), bg=SIDEBAR, fg=FAINT, justify="left",
                 anchor="w").pack(fill="x", padx=18, pady=(0, 14))

    def _build_main(self):
        main = tk.Frame(self, bg=BG)
        main.pack(side="left", fill="both", expand=True, padx=22, pady=18)

        tk.Label(main, text="CONVERT", font=SECTION, bg=BG, fg=FAINT,
                 anchor="w").pack(fill="x", pady=(2, 6))
        self.panel = tk.Frame(main, bg=PANEL)
        self.panel.pack(fill="x", ipady=6)

        tk.Label(main, text="RESULT", font=SECTION, bg=BG, fg=FAINT,
                 anchor="w").pack(fill="x", pady=(18, 6))
        result_panel = tk.Frame(main, bg=PANEL)
        result_panel.pack(fill="x", ipady=8)
        readout_row = tk.Frame(result_panel, bg=PANEL)
        readout_row.pack(fill="x", padx=16)
        self.readout = tk.Label(readout_row, text="—", font=READOUT, bg=PANEL,
                                fg=TEXT, anchor="e")
        self.readout.pack(side="left", fill="x", expand=True)
        self.readout_unit_label = tk.Label(readout_row, text="", font=READOUT_UNIT,
                                            bg=PANEL, fg=SECONDARY, anchor="w")
        self.readout_unit_label.pack(side="left", padx=(8, 0))
        self.factor = tk.Label(result_panel, text="", font=SUBTITLE, bg=PANEL,
                               fg=FAINT, anchor="w")
        self.factor.pack(fill="x", padx=16, pady=(2, 0))

        controls = tk.Frame(main, bg=BG)
        controls.pack(side="bottom", fill="x", pady=(12, 0))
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

        # All-units table: fills whatever space a larger window offers
        tk.Label(main, text="ALL UNITS", font=SECTION, bg=BG, fg=FAINT,
                 anchor="w").pack(fill="x", pady=(18, 6))
        self.table_panel = tk.Frame(main, bg=PANEL)
        self.table_panel.pack(fill="both", expand=True, ipady=6)
        self.table_labels = []

    def _stepper_button(self, parent, text, delta):
        return tk.Button(parent, text=text, font=LABEL_MED, bg=FIELD, fg=TEXT,
                         activebackground=ACCENT, activeforeground="white",
                         relief="flat", width=3, cursor="hand2",
                         command=lambda: self.change_places(delta))

    # --- sidebar behaviour ----------------------------------------------------

    def _paint_rows(self):
        for name, row in self.rows.items():
            if name == self.category:
                row.config(bg=ACCENT, fg="white", font=("Segoe UI", 11, "bold"))
            else:
                row.config(bg=SIDEBAR, fg=TEXT, font=SIDEBAR_FONT)

    def _press_row(self, name):
        if name != self.category:
            self.rows[name].config(bg=FIELD)

    def select_category(self, name):
        self.category = name
        self._paint_rows()
        self.build_panel()

    # --- conversion panel -----------------------------------------------------

    def _entry(self, parent, row, label):
        tk.Label(parent, text=label, font=LABEL, bg=PANEL, fg=SECONDARY).grid(
            row=row, column=0, sticky="w", padx=(16, 8), pady=7)
        entry = tk.Entry(parent, font=INPUT, bg=FIELD, fg=TEXT, width=14,
                         insertbackground="white", relief="flat")
        entry.grid(row=row, column=1, sticky="ew", pady=7, padx=(0, 16))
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
        previous_pair = self.pair_var.get() if self.pair_var is not None else None
        for widget in self.panel.winfo_children():
            widget.destroy()
        self.entries = []
        self.from_var = None
        self.to_var = None
        self.pair_var = None
        self._previous_pair = previous_pair
        self.panel.columnconfigure(1, weight=1)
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
        if self.entries:
            self.entries[0].focus_set()
        self.build_table()
        self.update_result()

    def swap_units(self):
        from_value, to_value = self.from_var.get(), self.to_var.get()
        self.from_var.set(to_value)
        self.to_var.set(from_value)
        self.update_result()

    # --- all-units table --------------------------------------------------------

    def _table_names(self):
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

    def _update_table(self, values):
        texts = None
        if values is not None:
            try:
                texts = self._table_texts(values)
            except (tk.TclError, KeyError, TypeError):
                texts = None
        for i, label in enumerate(self.table_labels):
            label.config(text=texts[i] if texts and i < len(texts) else "—")

    def _on_resize(self, event):
        if event.widget is not self:
            return
        size = 34 if event.width < 950 else 42 if event.width < 1200 else 52
        if getattr(self, "_readout_size", 34) != size:
            self._readout_size = size
            self.readout.config(font=("Segoe UI Light", size))

    # --- results --------------------------------------------------------------

    def change_places(self, delta):
        self.places = max(0, min(8, self.places + delta))
        self.places_label.config(text=str(self.places))
        self.update_result()

    def _set_readout(self, text, unit=""):
        self.readout.config(text=text)
        self.readout_unit_label.config(text=unit)

    def update_result(self):
        category = self.category
        try:
            values = [float(entry.get()) for entry in self.entries]
        except (ValueError, tk.TclError):
            self._set_readout("—")
            self.factor.config(text="Enter a number to convert.")
            self._update_table(None)
            return
        if any(v < 0 for v in values) and category != "Temperature":
            self._set_readout("—")
            self.factor.config(text="Values must be zero or more.")
            self._update_table(None)
            return

        if category == PAIR_CATEGORY:
            text, note = self._pair_result(values)
            self._set_readout(text)
            self.factor.config(text=note)
            self._update_table(values)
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
        self._update_table(values)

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
