"""Unit Converter - GUI version (engineering edition).

A dark, instrument-panel style Tkinter window over conversion_functions.py.
Pick a category, pick the units, type a value - the result updates live,
displayed like a digital readout. Precision is adjustable, and the status
bar shows the exact factor behind each conversion.
"""

import tkinter as tk
from tkinter import ttk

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

# Instrument-panel palette
BG = "#10161d"        # window background, near-black blue
PANEL = "#1a2531"     # panel background, dark steel
FIELD = "#0a0e13"     # readout / entry background, black
AMBER = "#ffb000"     # readout digits, instrument amber
TEXT = "#d7e1ea"      # labels, pale grey-blue
MUTED = "#7d8fa3"     # secondary text
ACCENT = "#2e86ab"    # buttons and highlights, engineering blue

FONT_LABEL = ("Segoe UI", 10)
FONT_TITLE = ("Segoe UI", 15, "bold")
FONT_READOUT = ("Consolas", 20, "bold")
FONT_INPUT = ("Consolas", 13)

PAIR_CATEGORY = "Feet/inches & stone/pounds"

PAIRS = {
    "Metres to feet and inches": (["Metres"], "pair_m_to_ftin"),
    "Feet and inches to metres": (["Feet", "Inches"], "pair_ftin_to_m"),
    "Kilograms to stone and pounds": (["Kilograms"], "pair_kg_to_stlb"),
    "Stone and pounds to kilograms": (["Stone", "Pounds"], "pair_stlb_to_kg"),
}


class ConverterApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Unit Converter - Engineering Edition")
        self.configure(bg=BG)
        self.resizable(False, False)

        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("Dark.TCombobox", fieldbackground=PANEL, background=PANEL,
                        foreground=TEXT, arrowcolor=AMBER, bordercolor=PANEL)
        style.configure("Dark.TSpinbox", fieldbackground=PANEL, background=PANEL,
                        foreground=TEXT, arrowcolor=AMBER, bordercolor=PANEL)

        # Header
        header = tk.Frame(self, bg=PANEL)
        header.pack(fill="x")
        tk.Label(header, text="UNIT CONVERTER", font=FONT_TITLE, bg=PANEL,
                 fg=AMBER).pack(side="left", padx=12, pady=8)
        tk.Label(header, text="engineering edition", font=FONT_LABEL, bg=PANEL,
                 fg=MUTED).pack(side="left", pady=8)

        body = tk.Frame(self, bg=BG)
        body.pack(padx=14, pady=12)

        # Category picker
        tk.Label(body, text="Category", font=FONT_LABEL, bg=BG, fg=TEXT).grid(
            row=0, column=0, sticky="w", pady=(0, 4))
        categories = list(UNITS) + ["Temperature", PAIR_CATEGORY]
        self.category = ttk.Combobox(body, values=categories, state="readonly",
                                     width=34, style="Dark.TCombobox", font=FONT_LABEL)
        self.category.grid(row=1, column=0, columnspan=3, sticky="ew", pady=(0, 10))
        self.category.set("Pressure")
        self.category.bind("<<ComboboxSelected>>", lambda _e: self.build_panel())

        # Dynamic panel (unit pickers / pair fields)
        self.panel = tk.Frame(body, bg=BG)
        self.panel.grid(row=2, column=0, columnspan=3, sticky="ew")

        # Readout
        self.readout = tk.Label(body, text="---", font=FONT_READOUT, bg=FIELD,
                                fg=AMBER, anchor="e", padx=12, pady=10, width=30)
        self.readout.grid(row=3, column=0, columnspan=3, sticky="ew", pady=(12, 6))

        # Controls row: precision + copy
        tk.Label(body, text="Decimal places", font=FONT_LABEL, bg=BG, fg=TEXT).grid(
            row=4, column=0, sticky="w")
        self.places = ttk.Spinbox(body, from_=0, to=10, width=4, style="Dark.TSpinbox",
                                  font=FONT_INPUT)
        self.places.grid(row=4, column=1, sticky="w")
        self.places.set(4)
        self.places.bind("<<Increment>>", lambda _e: self.update_result())
        self.places.bind("<<Decrement>>", lambda _e: self.update_result())
        tk.Button(body, text="Copy result", font=FONT_LABEL, bg=ACCENT, fg="white",
                  activebackground=AMBER, activeforeground="black", relief="flat",
                  padx=10, command=self.copy_result).grid(row=4, column=2, sticky="e")

        # Status bar
        self.status = tk.Label(self, text="", font=("Segoe UI", 9), bg=PANEL,
                               fg=MUTED, anchor="w", padx=12, pady=4)
        self.status.pack(fill="x", side="bottom")

        self.entries = []
        self.from_unit = None
        self.to_unit = None
        self.pair_choice = None
        self.build_panel()

    # --- panel construction -------------------------------------------------

    def _entry(self, parent, row, label):
        tk.Label(parent, text=label, font=FONT_LABEL, bg=BG, fg=TEXT).grid(
            row=row, column=0, sticky="w", pady=3)
        entry = tk.Entry(parent, font=FONT_INPUT, bg=FIELD, fg=TEXT,
                         insertbackground=AMBER, relief="flat", width=16)
        entry.grid(row=row, column=1, sticky="ew", pady=3, padx=(8, 0))
        entry.bind("<KeyRelease>", lambda _e: self.update_result())
        entry.bind("<Return>", lambda _e: self.update_result())
        return entry

    def _unit_picker(self, parent, row, label, units):
        tk.Label(parent, text=label, font=FONT_LABEL, bg=BG, fg=TEXT).grid(
            row=row, column=0, sticky="w", pady=3)
        picker = ttk.Combobox(parent, values=units, state="readonly", width=24,
                              style="Dark.TCombobox", font=FONT_LABEL)
        picker.grid(row=row, column=1, sticky="ew", pady=3, padx=(8, 0))
        picker.set(units[0])
        picker.bind("<<ComboboxSelected>>", lambda _e: self.update_result())
        return picker

    def build_panel(self):
        for widget in self.panel.winfo_children():
            widget.destroy()
        self.entries = []
        category = self.category.get()
        self.panel.columnconfigure(1, weight=1)

        if category == PAIR_CATEGORY:
            self.pair_choice = ttk.Combobox(
                self.panel, values=list(PAIRS), state="readonly", width=34,
                style="Dark.TCombobox", font=FONT_LABEL)
            self.pair_choice.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 6))
            self.pair_choice.set(list(PAIRS)[0])
            self.pair_choice.bind("<<ComboboxSelected>>", lambda _e: self.build_panel())
            labels, _kind = PAIRS[self.pair_choice.get()]
            for i, label in enumerate(labels):
                self.entries.append(self._entry(self.panel, i + 1, label))
        else:
            units = TEMPERATURE_UNITS if category == "Temperature" else list(UNITS[category])
            self.entries.append(self._entry(self.panel, 0, "Value"))
            self.from_unit = self._unit_picker(self.panel, 1, "From", units)
            swap = tk.Button(self.panel, text="Swap", font=FONT_LABEL, bg=PANEL,
                             fg=AMBER, activebackground=ACCENT, relief="flat",
                             command=self.swap_units)
            swap.grid(row=2, column=1, sticky="e", pady=2)
            self.to_unit = self._unit_picker(self.panel, 3, "To", units)
            if len(units) > 1:
                self.to_unit.set(units[1])
        self.update_result()

    def swap_units(self):
        from_value, to_value = self.from_unit.get(), self.to_unit.get()
        self.from_unit.set(to_value)
        self.to_unit.set(from_value)
        self.update_result()

    # --- conversion ---------------------------------------------------------

    def _places(self):
        try:
            return max(0, min(10, int(self.places.get())))
        except (ValueError, tk.TclError):
            return 4

    def _format(self, value):
        return f"{value:.{self._places()}f}"

    def update_result(self):
        category = self.category.get()
        try:
            values = [float(entry.get()) for entry in self.entries]
        except ValueError:
            self.readout.config(text="---")
            self.status.config(text="Enter a number to convert.")
            return
        if any(v < 0 for v in values) and category != "Temperature":
            self.readout.config(text="---")
            self.status.config(text="Values must be zero or more.")
            return

        if category == PAIR_CATEGORY:
            text, note = self._pair_result(values)
        elif category == "Temperature":
            result = convert_temperature(values[0], self.from_unit.get(), self.to_unit.get())
            text = self._format(result)
            note = f"{self.from_unit.get()} to {self.to_unit.get()}"
        else:
            result = convert(values[0], category, self.from_unit.get(), self.to_unit.get())
            text = self._format(result)
            factor = UNITS[category][self.from_unit.get()] / UNITS[category][self.to_unit.get()]
            note = f"1 {self.from_unit.get()} = {factor:.6g} {self.to_unit.get()}"
        self.readout.config(text=text)
        self.status.config(text=note)

    def _pair_result(self, values):
        kind = PAIRS[self.pair_choice.get()][1]
        if kind == "pair_m_to_ftin":
            feet, inches = metres_to_feet_inches(values[0])
            return f"{feet} ft  {inches:g} in", "metres to feet and inches"
        if kind == "pair_ftin_to_m":
            metres = feet_inches_to_metres(values[0], values[1])
            return f"{metres:g} m", "feet and inches to metres"
        if kind == "pair_kg_to_stlb":
            stone, pounds = kilograms_to_stone_pounds(values[0])
            return f"{stone} st  {pounds} lb", "kilograms to stone and pounds"
        kilograms = stone_pounds_to_kilograms(values[0], values[1])
        return f"{kilograms:g} kg", "stone and pounds to kilograms"

    def copy_result(self):
        text = self.readout.cget("text")
        if text != "---":
            self.clipboard_clear()
            self.clipboard_append(text)
            self.status.config(text="Result copied to clipboard.")


if __name__ == "__main__":
    ConverterApp().mainloop()
