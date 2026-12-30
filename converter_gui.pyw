"""Unit Converter - GUI version (engineering edition).

A dark, instrument-panel style Tkinter window over conversion_functions.py.
Pick a category, pick the units, type a value - the result updates live,
displayed like a digital readout. Precision is adjustable, and the status
bar shows the exact factor behind each conversion.

Built with plain tk widgets (not ttk) so the dark theme renders the same
on Windows, where ttk dropdowns ignore custom colours.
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


def dark_menu(parent, variable, options, width=26):
    """A dropdown (tk.OptionMenu) styled to match the dark theme."""
    menu_button = tk.OptionMenu(parent, variable, *options)
    menu_button.config(font=FONT_LABEL, bg=PANEL, fg=TEXT, activebackground=ACCENT,
                       activeforeground="white", relief="flat", highlightthickness=0,
                       width=width, anchor="w")
    menu = menu_button.nametowidget(menu_button.menuname)
    menu.config(bg=PANEL, fg=TEXT, activebackground=ACCENT, activeforeground="white",
                font=FONT_LABEL)
    return menu_button


class ConverterApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Unit Converter - Engineering Edition")
        self.configure(bg=BG)
        self.resizable(False, False)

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
        self.category_var = tk.StringVar(value="Pressure")
        self.category_var.trace_add("write", lambda *_a: self.build_panel())
        dark_menu(body, self.category_var, categories, width=34).grid(
            row=1, column=0, columnspan=3, sticky="ew", pady=(0, 10))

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
        self.places = tk.Spinbox(body, from_=0, to=10, width=4, font=FONT_INPUT,
                                  bg=PANEL, fg=TEXT, buttonbackground=PANEL,
                                  insertbackground=AMBER, relief="flat",
                                  command=self.update_result)
        self.places.grid(row=4, column=1, sticky="w")
        self.places.delete(0, "end")
        self.places.insert(0, "4")
        self.places.bind("<KeyRelease>", lambda _e: self.update_result())
        tk.Button(body, text="Copy result", font=FONT_LABEL, bg=ACCENT, fg="white",
                  activebackground=AMBER, activeforeground="black", relief="flat",
                  padx=10, command=self.copy_result).grid(row=4, column=2, sticky="e")

        # Status bar
        self.status = tk.Label(self, text="", font=("Segoe UI", 9), bg=PANEL,
                               fg=MUTED, anchor="w", padx=12, pady=4)
        self.status.pack(fill="x", side="bottom")

        self.entries = []
        self.from_var = None
        self.to_var = None
        self.pair_var = None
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

    def _unit_picker(self, parent, row, label, units, default_index=0):
        tk.Label(parent, text=label, font=FONT_LABEL, bg=BG, fg=TEXT).grid(
            row=row, column=0, sticky="w", pady=3)
        variable = tk.StringVar(value=units[default_index])
        variable.trace_add("write", lambda *_a: self.update_result())
        dark_menu(parent, variable, units, width=24).grid(
            row=row, column=1, sticky="ew", pady=3, padx=(8, 0))
        return variable

    def build_panel(self):
        for widget in self.panel.winfo_children():
            widget.destroy()
        self.entries = []
        self.from_var = None
        self.to_var = None
        self.pair_var = None
        category = self.category_var.get()
        self.panel.columnconfigure(1, weight=1)

        if category == PAIR_CATEGORY:
            self.pair_var = tk.StringVar(value=list(PAIRS)[0])
            self.pair_var.trace_add("write", lambda *_a: self.build_panel())
            dark_menu(self.panel, self.pair_var, list(PAIRS), width=34).grid(
                row=0, column=0, columnspan=2, sticky="ew", pady=(0, 6))
            labels, _kind = PAIRS[self.pair_var.get()]
            for i, label in enumerate(labels):
                self.entries.append(self._entry(self.panel, i + 1, label))
        else:
            units = TEMPERATURE_UNITS if category == "Temperature" else list(UNITS[category])
            self.entries.append(self._entry(self.panel, 0, "Value"))
            self.from_var = self._unit_picker(self.panel, 1, "From", units)
            tk.Button(self.panel, text="Swap", font=FONT_LABEL, bg=PANEL,
                      fg=AMBER, activebackground=ACCENT, relief="flat",
                      command=self.swap_units).grid(row=2, column=1, sticky="e", pady=2)
            self.to_var = self._unit_picker(self.panel, 3, "To", units,
                                            default_index=1 if len(units) > 1 else 0)
        self.update_result()

    def swap_units(self):
        from_value, to_value = self.from_var.get(), self.to_var.get()
        self.from_var.set(to_value)
        self.to_var.set(from_value)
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
        category = self.category_var.get()
        try:
            values = [float(entry.get()) for entry in self.entries]
        except (ValueError, tk.TclError):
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
            result = convert_temperature(values[0], self.from_var.get(), self.to_var.get())
            text = self._format(result)
            note = f"{self.from_var.get()} to {self.to_var.get()}"
        else:
            result = convert(values[0], category, self.from_var.get(), self.to_var.get())
            text = self._format(result)
            factor = UNITS[category][self.from_var.get()] / UNITS[category][self.to_var.get()]
            note = f"1 {self.from_var.get()} = {factor:.6g} {self.to_var.get()}"
        self.readout.config(text=text)
        self.status.config(text=note)

    def _pair_result(self, values):
        kind = PAIRS[self.pair_var.get()][1]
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
