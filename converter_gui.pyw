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

# Each mode gets its own accent colour (Apple system colours)
THEMES = {
    "Engineering": ("#0a84ff", "#0060df"),   # system blue
    "Body": ("#30d158", "#1f9d43"),          # system green
    "Money": ("#ff9f0a", "#cc7a00"),         # system orange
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
        self.chart_canvas = tk.Canvas(main, bg=PANEL, height=190,
                                      highlightthickness=0)
        self.chart_canvas.bind("<Configure>", lambda _e: self._draw_chart())
        self.chart_canvas.bind("<Motion>", self._on_chart_motion)
        self.chart_canvas.bind("<Leave>", lambda _e: self._draw_chart())
        self._line_plot = None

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
        packed = self.chart_canvas.winfo_manager() == "pack"
        if show and not packed:
            self.chart_title.pack(fill="x", pady=(18, 6), before=self.controls)
            self.chart_canvas.pack(fill="x", before=self.controls)
            self._draw_chart()
        elif not show and packed:
            self.chart_title.pack_forget()
            self.chart_canvas.pack_forget()

    def _set_chart(self, chart):
        self._current_chart = chart
        self._sync_chart_visibility()
        if self.chart_canvas.winfo_manager() == "pack":
            self._draw_chart()

    def _fmt(self, value):
        return f"{value:.{self.places}f}"

    # --- chart drawing ---------------------------------------------------------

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

    def _draw_chart(self):
        canvas = self.chart_canvas
        canvas.delete("all")
        chart = self._current_chart
        if chart is None or canvas.winfo_manager() != "pack":
            return
        width = max(canvas.winfo_width(), 200)
        height = max(canvas.winfo_height(), 120)
        if chart["type"] == "gauge":
            self._draw_gauge(canvas, chart, width, height)
        elif chart["type"] == "bars":
            self._draw_bars(canvas, chart, width, height)
        elif chart["type"] == "line":
            self._draw_line(canvas, chart, width, height)

    def _draw_gauge(self, canvas, chart, width, height):
        lo, hi = chart["min"], chart["max"]
        x0, x1 = 18, width - 18
        bar_y, bar_h = 52, 26

        def px(value):
            return x0 + (value - lo) / (hi - lo) * (x1 - x0)

        start = lo
        for to, color, label in chart["segments"]:
            canvas.create_rectangle(px(start), bar_y, px(to), bar_y + bar_h,
                                    fill=color, outline="")
            canvas.create_text(px(to), bar_y + bar_h + 14, text=f"{to:g}",
                               fill=SECONDARY, font=("Segoe UI", 9))
            if px(to) - px(start) > 64:
                canvas.create_text((px(start) + px(to)) / 2, bar_y + bar_h + 34,
                                   text=label, fill=SECONDARY, font=("Segoe UI", 9))
            start = to
        value = min(max(chart["value"], lo), hi)
        mx = px(value)
        canvas.create_line(mx - 7, bar_y - 16, mx + 7, bar_y - 2, fill="white", width=3)
        canvas.create_line(mx - 7, bar_y - 2, mx + 7, bar_y - 16, fill="white", width=3)
        canvas.create_text(mx, 16, text=f"{value:.1f}", fill=TEXT,
                           font=("Segoe UI", 13, "bold"))
        canvas.create_text(x0, height - 8, text="✕ = your result", fill=FAINT,
                           font=("Segoe UI", 9), anchor="w")

    def _draw_bars(self, canvas, chart, width, height):
        items = chart["items"]
        top, bottom = 30, height - 26
        left, right = 14, width - 14
        peak = max(value for _n, value, _c in items) * 1.18 or 1
        slot = (right - left) / len(items)
        bar_w = min(slot * 0.55, 90)
        for i, (name, value, color) in enumerate(items):
            cx = left + slot * i + slot / 2
            bar_h = max((value / peak) * (bottom - top), 1)
            canvas.create_rectangle(cx - bar_w / 2, bottom - bar_h,
                                    cx + bar_w / 2, bottom,
                                    fill=self._chart_color(color), outline="")
            canvas.create_text(cx, bottom - bar_h - 12,
                               text=self._chart_value(chart, value), fill=TEXT,
                               font=("Segoe UI", 10, "bold"))
            canvas.create_text(cx, bottom + 13, text=name, fill=SECONDARY,
                               font=("Segoe UI", 9))
        canvas.create_line(left, bottom, right, bottom, fill=FAINT)

    @staticmethod
    def _dim(hex_color, factor=0.35):
        """Blend a #rrggbb colour towards the panel background."""
        r = int(hex_color[1:3], 16)
        g = int(hex_color[3:5], 16)
        b = int(hex_color[5:7], 16)
        br, bg_, bb = 0x2C, 0x2C, 0x2E
        return "#{:02x}{:02x}{:02x}".format(
            int(br + (r - br) * factor), int(bg_ + (g - bg_) * factor),
            int(bb + (b - bb) * factor))

    def _draw_line(self, canvas, chart, width, height):
        left, right, top, bottom = 58, width - 14, 16, height - 24
        points = [p for s in chart["series"] for p in s["points"]]
        xs = [p[0] for p in points]
        ys = [p[1] for p in points]
        if chart.get("hline"):
            ys.append(chart["hline"][0])
        x_lo, x_hi = min(xs), max(xs)
        y_lo, y_hi = min(ys), max(ys)
        if y_lo > 0:
            y_lo = 0
        y_hi = y_hi * 1.08 if y_hi > 0 else y_hi + 1
        if x_hi == x_lo:
            x_hi = x_lo + 1
        if y_hi == y_lo:
            y_hi = y_lo + 1
        self._line_plot = {"chart": chart, "left": left, "right": right,
                           "top": top, "bottom": bottom, "x_lo": x_lo,
                           "x_hi": x_hi, "y_lo": y_lo, "y_hi": y_hi}

        def px(x):
            return left + (x - x_lo) / (x_hi - x_lo) * (right - left)

        def py(y):
            return bottom - (y - y_lo) / (y_hi - y_lo) * (bottom - top)

        # soft horizontal gridlines with value labels
        for frac in (0, 0.25, 0.5, 0.75, 1.0):
            gy = bottom - frac * (bottom - top)
            gvalue = y_lo + frac * (y_hi - y_lo)
            canvas.create_line(left, gy, right, gy,
                               fill="#3a3a3c" if frac else FAINT)
            canvas.create_text(left - 6, gy, text=self._chart_value(chart, gvalue),
                               fill=FAINT, font=("Segoe UI", 8), anchor="e")
        if chart.get("hline"):
            hy, hlabel = chart["hline"]
            canvas.create_line(left, py(hy), right, py(hy), fill="#ff453a",
                               dash=(5, 4), width=1.5)
            canvas.create_text(right, py(hy) - 10, text=hlabel, fill="#ff453a",
                               font=("Segoe UI", 9), anchor="e")
        for idx, series in enumerate(chart["series"]):
            color = self._chart_color(series["color"])
            coords = []
            for x, y in series["points"]:
                coords += [px(x), py(y)]
            if idx == 0 and len(coords) >= 4:
                area = coords + [px(series["points"][-1][0]), bottom,
                                 px(series["points"][0][0]), bottom]
                canvas.create_polygon(*area, fill=self._dim(color), outline="",
                                      smooth=True)
            if len(coords) >= 4:
                canvas.create_line(*coords, fill=color, width=2.5, smooth=True)
            ex, ey = series["points"][-1]
            canvas.create_oval(px(ex) - 3, py(ey) - 3, px(ex) + 3, py(ey) + 3,
                               fill=color, outline="")
            if series.get("label"):
                canvas.create_text(px(ex) - 6, py(ey) - 12, text=series["label"],
                                   fill=color, font=("Segoe UI", 9, "bold"),
                                   anchor="e")

    def _on_chart_motion(self, event):
        plot = self._line_plot
        chart = self._current_chart
        if plot is None or chart is None or chart.get("type") != "line":
            return
        if self.chart_canvas.winfo_manager() != "pack":
            return
        left, right = plot["left"], plot["right"]
        if not (left <= event.x <= right):
            return
        x_data = plot["x_lo"] + (event.x - left) / (right - left) * \
            (plot["x_hi"] - plot["x_lo"])
        self._draw_chart()
        canvas = self.chart_canvas

        def px(x):
            return left + (x - plot["x_lo"]) / (plot["x_hi"] - plot["x_lo"]) * (right - left)

        def py(y):
            return plot["bottom"] - (y - plot["y_lo"]) / \
                (plot["y_hi"] - plot["y_lo"]) * (plot["bottom"] - plot["top"])

        def interp(points, x):
            if x <= points[0][0]:
                return points[0][1]
            for (x1, y1), (x2, y2) in zip(points, points[1:]):
                if x1 <= x <= x2:
                    if x2 == x1:
                        return y2
                    return y1 + (y2 - y1) * (x - x1) / (x2 - x1)
            return points[-1][1]

        guide_x = px(x_data)
        canvas.create_line(guide_x, plot["top"], guide_x, plot["bottom"],
                           fill="#aeaeb2", dash=(3, 3))
        lines = []
        if chart.get("x_unit") == "years":
            lines.append(f"Year {x_data:.1f}")
        for series in chart["series"]:
            y = interp(series["points"], x_data)
            color = self._chart_color(series["color"])
            canvas.create_oval(guide_x - 4, py(y) - 4, guide_x + 4, py(y) + 4,
                               fill=color, outline="white", width=1.5)
            name = series.get("label") or "Value"
            lines.append(f"{name}:  {self._chart_value(chart, y)}")
        # tooltip box, flipped to the left of the guide when near the right edge
        box_w = max(len(line) for line in lines) * 7.4 + 18
        box_h = len(lines) * 17 + 12
        bx = guide_x + 12
        if bx + box_w > right:
            bx = guide_x - 12 - box_w
        by = plot["top"] + 6
        canvas.create_rectangle(bx, by, bx + box_w, by + box_h, fill="#1c1c1e",
                                outline="#48484a")
        for i, line in enumerate(lines):
            canvas.create_text(bx + 9, by + 8 + i * 17, text=line, fill=TEXT,
                               font=("Segoe UI", 9, "bold" if i == 0 else "normal"),
                               anchor="nw")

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
