"""Conversion functions and unit tables for the Converter.

Single-unit conversions are data-driven: every unit has a factor to its
category's SI base unit, so converting is value * factor[from] / factor[to].
All factors use the exact international definitions where they exist
(1 inch = 0.0254 m, 1 pound = 0.45359237 kg, 1 stone = 14 lb, 1 mile = 1609.344 m).

Temperature is handled separately because it is offset, not just scaled.
The two composite imperial pairs (feet+inches, stone+pounds) also have
their own functions, as in the original 2022 version.
"""

# Category -> {unit: factor to the category's base unit}
UNITS = {
    "Length": {  # base: metre
        "millimetres": 0.001,
        "micrometres": 1e-6,
        "centimetres": 0.01,
        "metres": 1.0,
        "kilometres": 1000.0,
        "inches": 0.0254,
        "thou": 2.54e-5,
        "feet": 0.3048,
        "yards": 0.9144,
        "miles": 1609.344,
    },
    "Mass": {  # base: kilogram
        "grams": 0.001,
        "kilograms": 1.0,
        "tonnes": 1000.0,
        "ounces": 0.028349523125,
        "pounds": 0.45359237,
        "stone": 6.35029318,
    },
    "Pressure": {  # base: pascal
        "pascals": 1.0,
        "kilopascals": 1000.0,
        "megapascals": 1000000.0,
        "gigapascals": 1000000000.0,
        "bar": 100000.0,
        "psi": 6894.757293168,
        "atmospheres": 101325.0,
    },
    "Power": {  # base: watt
        "watts": 1.0,
        "kilowatts": 1000.0,
        "horsepower (hp)": 745.6998715822702,
        "metric horsepower (PS)": 735.49875,
    },
    "Torque": {  # base: newton metre
        "newton metres": 1.0,
        "pound-feet": 1.3558179483314004,
        "pound-inches": 0.1129848290276167,
    },
    "Speed": {  # base: metre per second
        "metres/second": 1.0,
        "kilometres/hour": 1.0 / 3.6,
        "miles/hour": 0.44704,
        "knots": 0.5144444444444445,
    },
    "Volume": {  # base: litre
        "millilitres": 0.001,
        "litres": 1.0,
        "cubic metres": 1000.0,
        "UK gallons": 4.54609,
        "US gallons": 3.785411784,
        "UK pints": 0.56826125,
    },
    "Energy": {  # base: joule
        "joules": 1.0,
        "kilojoules": 1000.0,
        "kilowatt-hours": 3600000.0,
        "calories": 4.184,
        "BTU": 1055.05585262,
    },
    "Force": {  # base: newton
        "newtons": 1.0,
        "kilonewtons": 1000.0,
        "pound-force": 4.4482216152605,
    },
    "Angle": {  # base: radian
        "degrees": 0.017453292519943295,
        "radians": 1.0,
        "revolutions": 6.283185307179586,
    },
    "Area": {  # base: square metre
        "square metres": 1.0,
        "square centimetres": 0.0001,
        "square kilometres": 1000000.0,
        "square feet": 0.09290304,
        "square inches": 0.00064516,
        "square yards": 0.83612736,
        "square miles": 2589988.110336,
        "acres": 4046.8564224,
        "hectares": 10000.0,
    },
    "Data Storage": {  # base: byte
        "bytes": 1.0,
        "bits": 0.125,
        "kilobytes": 1000.0,
        "megabytes": 1000000.0,
        "gigabytes": 1000000000.0,
        "terabytes": 1000000000000.0,
        "kibibytes": 1024.0,
        "mebibytes": 1048576.0,
        "gibibytes": 1073741824.0,
        "tebibytes": 1099511627776.0,
    },
    "Density": {  # base: kilogram per cubic metre
        "kilograms per cubic metre": 1.0,
        "grams per cubic centimetre": 1000.0,
        "grams per millilitre": 1000.0,
        "kilograms per litre": 1000.0,
        "pounds per cubic foot": 16.0184634,
        "pounds per US gallon": 119.826427,
    },
    "Flow Rate": {  # base: litre per second
        "litres per second": 1.0,
        "litres per minute": 0.016666666666666666,
        "cubic metres per hour": 0.2777777777777778,
        "US gallons per minute": 0.0630901964,
        "cubic feet per minute": 0.471947443,
    },
    "Frequency": {  # base: hertz
        "hertz": 1.0,
        "kilohertz": 1000.0,
        "megahertz": 1000000.0,
        "gigahertz": 1000000000.0,
        "revolutions per minute": 0.016666666666666666,
    },
    "Time": {  # base: seconds
        "nanoseconds": 1e-9,
        "microseconds": 1e-6,
        "milliseconds": 0.001,
        "seconds": 1.0,
        "minutes": 60.0,
        "hours": 3600.0,
        "days": 86400.0,
        "weeks": 604800.0,
        "years (365.25 d)": 31557600.0,
    },
    "Data Transfer Rate": {  # base: bits per second
        "bits per second": 1.0,
        "kilobits per second": 1000.0,
        "megabits per second": 1000000.0,
        "gigabits per second": 1000000000.0,
        "kilobytes per second": 8000.0,
        "megabytes per second": 8000000.0,
        "mebibytes per second": 8388608.0,
    },
}

TEMPERATURE_UNITS = ["celsius", "fahrenheit", "kelvin"]


def convert(value, category, from_unit, to_unit):
    """Convert a value between two units of the same category."""
    factors = UNITS[category]
    return value * factors[from_unit] / factors[to_unit]


def convert_temperature(value, from_unit, to_unit):
    """Convert between celsius, fahrenheit and kelvin (via celsius).

    Raises ValueError below absolute zero, so every front-end (GUI,
    quick bar, console) rejects impossible temperatures the same way.
    """
    if from_unit == "fahrenheit":
        celsius = (value - 32.0) * 5.0 / 9.0
    elif from_unit == "kelvin":
        celsius = value - 273.15
    else:
        celsius = value
    if celsius < -273.15 - 1e-9:
        raise ValueError("below absolute zero (-273.15 °C)")

    if to_unit == "fahrenheit":
        return celsius * 9.0 / 5.0 + 32.0
    if to_unit == "kelvin":
        return celsius + 273.15
    return celsius


# --- Composite imperial pairs (from the original 2022 version) ---

METRES_PER_INCH = 0.0254
KILOGRAMS_PER_POUND = 0.45359237
INCHES_PER_FOOT = 12
POUNDS_PER_STONE = 14


def metres_to_feet_inches(metres):
    """Convert metres to (feet, inches), inches rounded to 1 decimal place.
    Negative lengths keep their sign on both parts (-1 m is -3 ft -3.4 in,
    not the floor-division mix -4 ft +8.6 in)."""
    sign = -1 if metres < 0 else 1
    total_inches = abs(metres) / METRES_PER_INCH
    feet = int(total_inches // INCHES_PER_FOOT)
    inches = round(total_inches - feet * INCHES_PER_FOOT, 1)
    if inches == 12.0:  # rounding carried over into the next foot
        feet += 1
        inches = 0.0
    return sign * feet, sign * inches


def feet_inches_to_metres(feet, inches):
    """Convert feet and inches to metres (full precision; display rounds)."""
    return (feet * INCHES_PER_FOOT + inches) * METRES_PER_INCH


def kilograms_to_stone_pounds(kilograms):
    """Convert kilograms to (stone, pounds), pounds rounded to a whole
    number. Negative weights keep their sign on both parts."""
    sign = -1 if kilograms < 0 else 1
    total_pounds = abs(kilograms) / KILOGRAMS_PER_POUND
    stone = int(total_pounds // POUNDS_PER_STONE)
    pounds = round(total_pounds - stone * POUNDS_PER_STONE)
    if pounds == POUNDS_PER_STONE:  # rounding carried over into the next stone
        stone += 1
        pounds = 0
    return sign * stone, sign * pounds


def stone_pounds_to_kilograms(stone, pounds):
    """Convert stone and pounds to kilograms (full precision; display rounds)."""
    return (stone * POUNDS_PER_STONE + pounds) * KILOGRAMS_PER_POUND


_ALIASES_CACHE = None


def unit_aliases():
    """Map of every recognised unit name/abbreviation to
    (category, unit) — shared by the GUI quick bar and the console
    one-shot mode so the two never drift apart. Cached."""
    global _ALIASES_CACHE
    if _ALIASES_CACHE is not None:
        return _ALIASES_CACHE
    aliases = {}
    for category, units in UNITS.items():
        for unit in units:
            lowered = unit.lower()
            candidates = {lowered}
            if lowered.endswith("s"):
                candidates.add(lowered[:-1])
            if "(" in unit:
                candidates.add(
                    unit[unit.find("(") + 1:unit.find(")")].lower())
            for alias in candidates:
                aliases[alias] = (category, unit)
    for alias, unit in [("c", "celsius"), ("f", "fahrenheit"),
                        ("k", "kelvin"), ("celsius", "celsius"),
                        ("fahrenheit", "fahrenheit"), ("kelvin", "kelvin"),
                        ("°c", "celsius"), ("°f", "fahrenheit")]:
        aliases[alias] = ("Temperature", unit)
    aliases.update({
        "lbs": ("Mass", "pounds"), "lb": ("Mass", "pounds"),
        "kg": ("Mass", "kilograms"), "g": ("Mass", "grams"),
        "st": ("Mass", "stone"), "stones": ("Mass", "stone"),
        "oz": ("Mass", "ounces"),
        "m": ("Length", "metres"), "meters": ("Length", "metres"),
        "meter": ("Length", "metres"), "cm": ("Length", "centimetres"),
        "mm": ("Length", "millimetres"), "km": ("Length", "kilometres"),
        "um": ("Length", "micrometres"), "µm": ("Length", "micrometres"),
        "microns": ("Length", "micrometres"),
        "thou": ("Length", "thou"), "mil": ("Length", "thou"),
        "mpa": ("Pressure", "megapascals"),
        "gpa": ("Pressure", "gigapascals"),
        "kpa": ("Pressure", "kilopascals"),
        "pa": ("Pressure", "pascals"),
        "in": ("Length", "inches"), "ft": ("Length", "feet"),
        "foot": ("Length", "feet"), "mi": ("Length", "miles"),
        "yd": ("Length", "yards"),
        "l": ("Volume", "litres"), "liters": ("Volume", "litres"),
        "liter": ("Volume", "litres"), "ml": ("Volume", "millilitres"),
        "mph": ("Speed", "miles/hour"), "kmh": ("Speed", "kilometres/hour"),
        "knots": ("Speed", "knots"), "kn": ("Speed", "knots"),
        "hp": ("Power", "horsepower (hp)"), "kw": ("Power", "kilowatts"),
        "w": ("Power", "watts"), "nm": ("Torque", "newton metres"),
        "j": ("Energy", "joules"), "kj": ("Energy", "kilojoules"),
        "kwh": ("Energy", "kilowatt-hours"),
        "n": ("Force", "newtons"), "kn2": ("Force", "kilonewtons"),
        "lbf": ("Force", "pound-force"),
        "deg": ("Angle", "degrees"), "rad": ("Angle", "radians"),
        "s": ("Time", "seconds"), "ms": ("Time", "milliseconds"),
        "us": ("Time", "microseconds"), "ns": ("Time", "nanoseconds"),
        "min": ("Time", "minutes"), "hr": ("Time", "hours"),
        "yr": ("Time", "years (365.25 d)"),
        "year": ("Time", "years (365.25 d)"),
        "years": ("Time", "years (365.25 d)"),
        "bps": ("Data Transfer Rate", "bits per second"),
        "kbps": ("Data Transfer Rate", "kilobits per second"),
        "mbps": ("Data Transfer Rate", "megabits per second"),
        "gbps": ("Data Transfer Rate", "gigabits per second"),
        "kb/s": ("Data Transfer Rate", "kilobytes per second"),
        "mb/s": ("Data Transfer Rate", "megabytes per second"),
        "mib/s": ("Data Transfer Rate", "mebibytes per second"),
    })
    _ALIASES_CACHE = aliases
    return aliases
