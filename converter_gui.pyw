"""Unit Converter - GUI version (engineering edition).

An Apple-style dark interface over conversion_functions.py: a sidebar of
categories, grouped inset panels, a spring-animated readout that moves
from its current value whenever the result changes (and can be grabbed
mid-flight by new input), and instant press feedback on every control.

Motion follows spring physics - damping ratio 1.0 for moves, a touch of
bounce (0.85) on the readout, which carries momentum. Plain tk widgets
only, so the theme renders identically on Windows.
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


class Spring:
    """A value animated by spring physics (damping ratio + response time).

    Retargeting keeps the current value and velocity, so an animation can
    be interrupted and reversed without a jump - the core fluid-interface
    rule. Response is in seconds; damping 1.0 never overshoots.
    """

    def __init__(self, value=0.0, damping=0.85, response=0.35):
        self.value = value
        self.velocity = 0.0
        self.target = value
        self.damping = damping
        self.response = response

    def snap(self, value):
        self.value = self.target = value
        self.velocity = 0.0

    def step(self, dt):
        omega = 2.0 * 3.141592653589793 / self.response
        stiffness = omega * omega
        damping_coeff = 2.0 * self.damping * omega
        accel = -stiffness * (self.value - self.target) - damping_coeff * self.velocity
        self.velocity += accel * dt
        self.value += self.velocity * dt
        return abs(self.value - self.target) > 0.0001 or abs(self.velocity) > 0.001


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
        self.geometry("760x460")
        self.resizable(False, False)

        self.category = "Pressure"
        self.spring = Spring()
        self.displayed = None        # (category, to_unit) the readout shows
        self.animating = False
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
        bar = tk.Frame(self, bg=SIDEBAR, width=218)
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
        controls.pack(fill="x", pady=(18, 0))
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
        self.displayed = None
        self.update_result()

    def swap_units(self):
        from_value, to_value = self.from_var.get(), self.to_var.get()
        self.from_var.set(to_value)
        self.to_var.set(from_value)
        self.update_result()

    # --- results and motion ---------------------------------------------------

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
            self.spring.snap(0.0)
            self.displayed = None
            self._set_readout("—")
            self.factor.config(text="Enter a number to convert.")
            return
        if any(v < 0 for v in values) and category != "Temperature":
            self.displayed = None
            self._set_readout("—")
            self.factor.config(text="Values must be zero or more.")
            return

        if category == PAIR_CATEGORY:
            text, note = self._pair_result(values)
            self.displayed = None
            self._set_readout(text)
            self.factor.config(text=note)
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

        key = (category, self.to_var.get())
        if self.displayed != key:
            self.spring.snap(result)  # new context: no spring across meanings
            self.displayed = key
            self._set_readout(f"{result:.{self.places}f}", self.result_unit)
        else:
            self.spring.target = result
            if not self.animating:
                self.animating = True
                self.after(16, self._tick)

    def _tick(self):
        self.spring.step(0.016)
        shown = f"{self.spring.value:.{self.places}f}"
        self._set_readout(shown, self.result_unit)
        # Stop when the digits on screen match the target exactly - the
        # spring's invisible tail is not worth animating.
        if shown == f"{self.spring.target:.{self.places}f}":
            self.spring.snap(self.spring.target)
            self.animating = False
        else:
            self.after(16, self._tick)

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
