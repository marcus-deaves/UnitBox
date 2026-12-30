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

try:
    import matplotlib

    matplotlib.use("TkAgg")
    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
    from matplotlib.figure import Figure
    from matplotlib.ticker import FuncFormatter

    _fonts = {f.name for f in matplotlib.font_manager.fontManager.ttflist}
    matplotlib.rcParams["font.family"] = "Segoe UI" if "Segoe UI" in _fonts else "DejaVu Sans"
    MPL_OK = True
except Exception:
    MPL_OK = False

from calculators import (
    BODY_CALCULATORS,
    KITCHEN_CALCULATORS,
    MATHS_CALCULATORS,
    MONEY_CALCULATORS,
    SPORT_CALCULATORS,
    WORKSHOP_CALCULATORS,
)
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

MODES = ["Engineering", "Body", "Money", "Sport", "Kitchen", "Maths", "Workshop"]
MODE_BOOKS = {
    "Body": BODY_CALCULATORS,
    "Money": MONEY_CALCULATORS,
    "Sport": SPORT_CALCULATORS,
    "Kitchen": KITCHEN_CALCULATORS,
    "Maths": MATHS_CALCULATORS,
    "Workshop": WORKSHOP_CALCULATORS,
}
MODE_ITEMS = {"Engineering": CATEGORIES}
MODE_ITEMS.update({mode: list(book) for mode, book in MODE_BOOKS.items()})
MODE_FOOTERS = {
    "Engineering": None,  # built from the unit tables
    "Body": f"{len(BODY_CALCULATORS)} health & fitness calculators",
    "Money": f"{len(MONEY_CALCULATORS)} finance calculators",
    "Sport": f"{len(SPORT_CALCULATORS)} sport calculators",
    "Kitchen": f"{len(KITCHEN_CALCULATORS)} kitchen calculators",
    "Maths": f"{len(MATHS_CALCULATORS)} maths calculators",
    "Workshop": f"{len(WORKSHOP_CALCULATORS)} bench calculators",
}

# Each mode gets its own accent colour (Apple system colours)
THEMES = {
    "Engineering": ("#0a84ff", "#0060df"),   # system blue
    "Body": ("#30d158", "#1f9d43"),          # system green
    "Money": ("#ff9f0a", "#cc7a00"),         # system orange
    "Sport": ("#bf5af2", "#9d2ee0"),         # system purple
    "Kitchen": ("#ff375f", "#d92050"),       # system pink
    "Maths": ("#30b0c7", "#1f8a9e"),         # teal
    "Workshop": ("#5e5ce6", "#46449e"),      # system indigo
}

ENG_ABOUT = {
    "Length": "Distances and sizes, metric and imperial, on exact definitions "
              "(1 inch = 25.4 mm exactly).",
    "Mass": "Weights from grams to tonnes, including imperial pounds and stone.",
    "Pressure": "Force per unit area — tyres, weather, hydraulics. Bar and psi "
                "are the workshop pair; pascals are the SI base.",
    "Power": "How fast energy moves. 1 mechanical horsepower = 745.7 W; the "
             "metric PS is a touch less.",
    "Torque": "Turning force — wrench and engine numbers. Watch the unit: "
              "pound-feet and newton metres are close but not equal.",
    "Speed": "Metres per second is the SI unit; knots are nautical miles per hour.",
    "Volume": "Liquids and capacities. UK and US gallons differ — a UK gallon "
              "is about 20% bigger — so both are listed separately.",
    "Energy": "Joules, the engineer's kilowatt-hour, food calories and BTU.",
    "Force": "Newtons are kg·m/s² — the push itself, before it meets an area "
             "and becomes pressure.",
    "Angle": "Degrees for humans, radians for maths, revolutions for machinery.",
    "Temperature": "The one conversion that isn't a simple ratio — Fahrenheit "
                   "has an offset as well as a scale.",
    PAIR_CATEGORY: "The two classic two-part answers: metres as feet and inches, "
                   "kilograms as stone and pounds, and back again.",
}


def pill_menu(parent, variable, options, width=22, bg=FIELD, accent=ACCENT):
    """A flat dropdown styled as a filled pill."""
    button = tk.OptionMenu(parent, variable, *options)
    button.config(font=LABEL_MED, bg=bg, fg=TEXT, activebackground=accent,
                  activeforeground="white", relief="flat", highlightthickness=0,
                  borderwidth=0, width=width, anchor="w", padx=10, pady=5,
                  cursor="hand2")
    menu = button.nametowidget(button.menuname)
    menu.config(bg=PANEL, fg=TEXT, activebackground=accent, activeforeground="white",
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
        self.accent, self.accent_press = THEMES["Engineering"]
        self.category = "Pressure"
        self.selection = "Pressure"
        self._current_chart = None
        self.stepper_buttons = []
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
        self.mode_menu = pill_menu(bar, self.mode_var, MODES, width=24,
                                   accent=self.accent)
        self.mode_menu.pack(fill="x", padx=14, pady=(8, 14))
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
        self.about_label = tk.Label(main, text="", font=SUBTITLE, bg=BG,
                                    fg=SECONDARY, anchor="w", justify="left",
                                    wraplength=520)
        self.about_label.pack(fill="x", pady=(10, 0))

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
                                     bg=self.accent, fg="white",
                                     activebackground=self.accent_press,
                                     activeforeground="white", relief="flat", padx=16,
                                     pady=5, cursor="hand2", command=self.copy_result)
        self.copy_button.pack(side="right")

        self.table_title = tk.Label(main, text="ALL UNITS", font=SECTION, bg=BG,
                                    fg=FAINT, anchor="w")
        self.table_panel = tk.Frame(main, bg=PANEL)
        self.table_labels = []
        self.chart_title = tk.Label(main, text="CHART", font=SECTION, bg=BG,
                                    fg=FAINT, anchor="w")
        self.chart_frame = tk.Frame(main, bg=PANEL, height=216)
        self.chart_frame.bind("<Configure>", self._on_chart_frame_resize)
        self._mpl_canvas = None
        self._mpl_fig = None
        self._hover_artists = []
        self._mpl_line_data = None
        self._chart_drawn_size = None
        if not MPL_OK:
            tk.Label(self.chart_frame,
                     text="Charts need matplotlib.\nInstall it with:  py -m pip install matplotlib",
                     font=LABEL, bg=PANEL, fg=SECONDARY, justify="center").pack(
                         expand=True)

    def _stepper_button(self, parent, text, delta):
        button = tk.Button(parent, text=text, font=LABEL_MED, bg=FIELD, fg=TEXT,
                           activebackground=self.accent, activeforeground="white",
                           relief="flat", width=3, cursor="hand2",
                           command=lambda: self.change_places(delta))
        self.stepper_buttons.append(button)
        return button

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
                row.config(bg=self.accent, fg="white", font=("Segoe UI", 11, "bold"))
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
        self.accent, self.accent_press = THEMES[mode]
        self.selection = MODE_ITEMS[mode][0]
        if mode == "Engineering":
            self.category = self.selection
        self.copy_button.config(bg=self.accent, activebackground=self.accent_press)
        for button in self.stepper_buttons:
            button.config(activebackground=self.accent)
        self.mode_menu.config(activebackground=self.accent)
        menu = self.mode_menu.nametowidget(self.mode_menu.menuname)
        menu.config(activebackground=self.accent)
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
        pill_menu(parent, variable, units, accent=self.accent).grid(
            row=row, column=1, sticky="w", pady=7)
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
            self.about_label.config(text=ENG_ABOUT.get(self.category, ""))
        else:
            self._build_calc_panel()
            spec = MODE_BOOKS[self.mode][self.selection]
            self.about_label.config(text=spec.get("about", ""))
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
            pill_menu(self.panel, self.pair_var, list(PAIRS), width=30,
                      accent=self.accent).grid(row=0, column=1, sticky="w", pady=7)
            labels, _kind = PAIRS[self.pair_var.get()]
            for i, label in enumerate(labels):
                self.entries.append(self._entry(self.panel, i + 1, label))
        else:
            units = TEMPERATURE_UNITS if category == "Temperature" else list(UNITS[category])
            self.entries.append(self._entry(self.panel, 0, "Value"))
            self.from_var = self._picker_row(self.panel, 1, "From", units)
            swap = tk.Button(self.panel, text="⇅  Swap", font=LABEL_MED, bg=PANEL,
                             fg=self.accent, activebackground=FIELD,
                             activeforeground=self.accent,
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
                if field["type"] == "text":
                    label += " — comma-separated"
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
            self._sync_chart_visibility()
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
        self._sync_chart_visibility()

    def _sync_chart_visibility(self):
        show = bool(self._table_visible) and self._current_chart is not None
        packed = self.chart_frame.winfo_manager() == "pack"
        if show and not packed:
            self.chart_title.pack(fill="x", pady=(18, 6), before=self.controls)
            self.chart_frame.pack(fill="x", before=self.controls)
            self._draw_chart()
        elif not show and packed:
            self.chart_title.pack_forget()
            self.chart_frame.pack_forget()

    def _set_chart(self, chart):
        self._current_chart = chart
        self._sync_chart_visibility()
        if self.chart_frame.winfo_manager() == "pack":
            self._draw_chart()

    def _on_chart_frame_resize(self, event):
        if self.chart_frame.winfo_manager() != "pack":
            return
        size = (event.width, event.height)
        if self._chart_drawn_size and \
                abs(size[0] - self._chart_drawn_size[0]) < 12:
            return
        self._draw_chart()

    def _fmt(self, value):
        return f"{value:.{self.places}f}"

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
            if abs(value) >= 10000:
                return f"£{value / 1000:,.1f}k"
            return f"£{value:,.0f}"
        return f"{value:,.0f}{chart.get('unit', '')}"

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
        self.about_label.config(wraplength=max(300, event.width - 320))
        try:
            self._apply_table_visibility(self.state() == "zoomed")
        except tk.TclError:
            pass

    # --- chart drawing (matplotlib) --------------------------------------------

    def _mpl_ensure(self):
        if self._mpl_canvas is not None or not MPL_OK:
            return
        self._mpl_fig = Figure(facecolor=PANEL)
        self._mpl_canvas = FigureCanvasTkAgg(self._mpl_fig, master=self.chart_frame)
        self._mpl_canvas.get_tk_widget().pack(fill="both", expand=True)
        self._mpl_canvas.mpl_connect("motion_notify_event", self._on_mpl_motion)
        self._mpl_canvas.mpl_connect("figure_leave_event",
                                     lambda _e: self._clear_hover())

    def _draw_chart(self):
        if not MPL_OK or self.chart_frame.winfo_manager() != "pack":
            return
        chart = self._current_chart
        if chart is None:
            return
        self._mpl_ensure()
        if self._mpl_canvas is None:
            return
        width = max(self.chart_frame.winfo_width(), 240)
        self._chart_drawn_size = (width, self.chart_frame.winfo_height())
        # A fresh figure every draw: reusing one across resizes left stale
        # axes and wrong limits on newer matplotlib versions.
        fig = Figure(figsize=(width / 100, 2.16), facecolor=PANEL)
        self._mpl_fig = fig
        self._hover_artists = []
        self._mpl_line_data = None
        if chart["type"] == "gauge":
            self._mpl_gauge(chart)
        elif chart["type"] == "bars":
            self._mpl_bars(chart)
        elif chart["type"] == "line":
            self._mpl_line(chart)
        try:
            self._mpl_canvas.figure = fig
        except Exception:
            pass
        self._mpl_canvas.draw_idle()

    def _mpl_style_ax(self, ax):
        ax.set_facecolor(PANEL)
        for spine in ax.spines.values():
            spine.set_visible(False)
        ax.tick_params(colors=SECONDARY, labelsize=9, length=0)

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
        value = min(max(chart["value"], lo), hi)
        ax.plot([value], [0], marker="x", color="white", markersize=15,
                markeredgewidth=3, clip_on=False, zorder=5)
        ax.annotate(f"{value:.1f}", (value, 0.30), ha="center", va="bottom",
                    color=TEXT, fontsize=13, fontweight="bold")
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
        ax.grid(axis="y", color="#3a3a3c", linewidth=0.7)
        ax.set_axisbelow(True)
        ax.set_ylim(0, max(values) * 1.22)
        ax.tick_params(axis="x", colors=SECONDARY, labelsize=9.5)

    def _mpl_line(self, chart):
        ax = self._mpl_fig.add_axes([0.075, 0.13, 0.90, 0.80])
        self._mpl_style_ax(ax)
        self._mpl_line_data = {"chart": chart, "ax": ax}
        for idx, series in enumerate(chart["series"]):
            xs = [p[0] for p in series["points"]]
            ys = [p[1] for p in series["points"]]
            color = self._chart_color(series["color"])
            ax.plot(xs, ys, color=color, linewidth=2.4,
                    label=series.get("label") or None)
            if idx == 0:
                ax.fill_between(xs, ys, color=color, alpha=0.16)
            ax.plot([xs[-1]], [ys[-1]], marker="o", color=color, markersize=5)
        if chart.get("hline"):
            hy, hlabel = chart["hline"]
            ax.axhline(hy, color="#ff453a", linestyle=(0, (5, 4)), linewidth=1.4)
            ax.text(0.99, hy, f" {hlabel}", transform=ax.get_yaxis_transform(),
                    color="#ff453a", fontsize=9, ha="right", va="bottom")
        ax.grid(color="#3a3a3c", linewidth=0.7)
        ax.set_axisbelow(True)
        # Fixed limits from the data — never let autoscale wander
        all_x = [p[0] for s in chart["series"] for p in s["points"]]
        all_y = [p[1] for s in chart["series"] for p in s["points"]]
        if chart.get("hline"):
            all_y.append(chart["hline"][0])
        x_span = (max(all_x) - min(all_x)) or 1
        ax.set_xlim(min(all_x) - x_span * 0.02, max(all_x) + x_span * 0.02)
        ax.set_ylim(0, max(all_y) * 1.10 if max(all_y) > 0 else 1)
        ax.yaxis.set_major_formatter(
            FuncFormatter(lambda v, _p: self._chart_value(chart, v)))
        if chart.get("x_unit") == "years":
            ax.set_xlabel("years", color=FAINT, fontsize=9)
        if any(s.get("label") for s in chart["series"]):
            legend = ax.legend(loc="upper left", frameon=False, fontsize=9)
            for text in legend.get_texts():
                text.set_color(TEXT)

    def _clear_hover(self):
        for artist in self._hover_artists:
            try:
                artist.remove()
            except (ValueError, NotImplementedError):
                pass
        self._hover_artists = []
        if self._mpl_canvas is not None:
            self._mpl_canvas.draw_idle()

    def _on_mpl_motion(self, event):
        data = self._mpl_line_data
        if data is None or event.inaxes is not data["ax"] or event.xdata is None:
            return
        chart, ax = data["chart"], data["ax"]
        all_x = [p[0] for s in chart["series"] for p in s["points"]]
        x = min(max(event.xdata, min(all_x)), max(all_x))
        self._clear_hover()
        artists = [ax.axvline(x, color="#aeaeb2", linestyle=(0, (3, 3)),
                              linewidth=1)]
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
            color = self._chart_color(series["color"])
            artists.append(ax.plot([x], [y], marker="o", color=color,
                                   markersize=7, markeredgecolor="white",
                                   markeredgewidth=1.4, zorder=6)[0])
            name = series.get("label") or "Value"
            lines.append(f"{name}:  {self._chart_value(chart, y)}")
        x_lo, x_hi = ax.get_xlim()
        ha = "left" if x < (x_lo + x_hi) / 2 else "right"
        offset = 10 if ha == "left" else -10
        artists.append(ax.annotate(
            "\n".join(lines), (x, ax.get_ylim()[1]),
            xytext=(offset, -8), textcoords="offset points", ha=ha, va="top",
            color=TEXT, fontsize=9.5,
            bbox={"boxstyle": "round,pad=0.45", "facecolor": "#1c1c1e",
                  "edgecolor": "#48484a"}))
        self._hover_artists = artists
        self._mpl_canvas.draw_idle()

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
            self._set_chart(None)
            return
        if any(v < 0 for v in values) and category != "Temperature":
            self._set_readout("—")
            self.factor.config(text="Values must be zero or more.")
            self._set_table(None)
            self._set_chart(None)
            return

        if category == PAIR_CATEGORY:
            text, note = self._pair_result(values)
            self._set_readout(text)
            self.factor.config(text=note)
            self._set_table(self._table_texts(values))
            self._set_chart(None)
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
        # No chart in Engineering mode: a unit conversion is a straight line
        # through the origin, so the graph adds nothing over the table.
        self._set_chart(None)

    def _update_calc(self):
        spec = MODE_BOOKS[self.mode][self.selection]
        values = {}
        valid = True
        for field, widget in self.calc_widgets:
            if field["type"] == "choice":
                values[field["label"]] = widget.get()
            elif field["type"] == "text":
                values[field["label"]] = widget.get().strip()
                if not values[field["label"]] and not field["optional"]:
                    valid = False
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
            self._set_chart(None)
            return
        try:
            result = spec["compute"](values, self._fmt)
        except (ValueError, ZeroDivisionError, OverflowError, KeyError, TypeError):
            result = None
        if result is None:
            self._set_readout("—")
            self.factor.config(text="Check the inputs.")
            self._set_table(None)
            self._set_chart(None)
            return
        headline, unit, rows, note = result
        self._set_readout(headline, unit)
        self.factor.config(text=note)
        self._set_table(rows)
        chart = None
        if "chart" in spec:
            try:
                chart = spec["chart"](values)
            except (ValueError, ZeroDivisionError, OverflowError, KeyError, TypeError):
                chart = None
        self._set_chart(chart)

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
