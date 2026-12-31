"""Data tables for UnitBox (Qt edition).

Everything in this module is copied verbatim from the CustomTkinter
GUI (converter_gui.pyw in the Tk tree): mode lists, sidebar groups,
accent palettes, currency tables and per-category blurbs. Keeping the
tables in one shared shape is what makes the two editions agree on
tool names — and tool names are state keys.
"""

from calculators import (
    BODY_CALCULATORS,
    DATE_CALCULATORS,
    DEV_CALCULATORS,
    KITCHEN_CALCULATORS,
    MATHS_CALCULATORS,
    MONEY_CALCULATORS,
    SPORT_CALCULATORS,
    WORKSHOP_CALCULATORS,
)
from conversion_functions import TEMPERATURE_UNITS, UNITS

PAIR_CATEGORY = "Feet & inches, stone & pounds"
PAIRS = {
    "Metres to feet and inches": (None, "pair_m_to_ftin"),
    "Feet and inches to metres": (None, "pair_ftin_to_m"),
    "Kilograms to stone and pounds": (None, "pair_kg_to_stlb"),
    "Stone and pounds to kilograms": (None, "pair_stlb_to_kg"),
}

BG = "#161618"
SIDEBAR = "#1d1d20"
PANEL = "#26262b"
CONTROL = "#34343a"
TEXT = "#f5f5f7"
SECONDARY = "#bdbdc5"
FAINT = "#8e8e97"
HOVER = "#43434c"
GRID = "#3d3d45"

# Layered surfaces, darkest to lightest: window BG, sidebar, card
# (PANEL), controls on cards; INPUT sits *below* the card (an inset
# well) and ALT is the zebra tint for breakdown rows.
PALETTES = {
    "dark": {"BG": "#161618", "SIDEBAR": "#1d1d20", "PANEL": "#26262b",
             "CONTROL": "#34343a", "INPUT": "#1e1e22",
             "TEXT": "#f5f5f7",
             "SECONDARY": "#bdbdc5", "FAINT": "#8e8e97",
             "HOVER": "#43434c", "GRID": "#3d3d45",
             "BORDER": "#3a3a42", "ALT": "#2d2d33"},
    "light": {"BG": "#eaeaef", "SIDEBAR": "#f5f5f9", "PANEL": "#ffffff",
              "CONTROL": "#e4e4eb", "INPUT": "#f3f3f7",
              "TEXT": "#1c1c21",
              "SECONDARY": "#54545e", "FAINT": "#83838d",
              "HOVER": "#d5d5df", "GRID": "#e3e3ea",
              "BORDER": "#d7d7e0", "ALT": "#f5f5f9"},
}

BORDER = "#3a3a42"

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


