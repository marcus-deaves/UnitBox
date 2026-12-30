"""Regression tests for the converter's maths.

Run with:  py -m pytest tests/ -q
Every expected value here was checked by hand or against a published
table when the calculator was written.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import calculators as C  # noqa: E402
from conversion_functions import UNITS, convert, convert_temperature  # noqa: E402

FMT = lambda x: f"{x:g}"  # noqa: E731


def money_of(text):
    return float(text.replace("£", "").replace(",", ""))


# ------------------------------------------------------------- conversions

def test_mass_conversion():
    assert convert(75, "Mass", "kilograms", "pounds") == 75 / 0.45359237


def test_temperature():
    assert convert_temperature(100, "celsius", "fahrenheit") == 212
    assert convert_temperature(-40, "celsius", "fahrenheit") == -40


def test_new_categories_present():
    for category in ("Area", "Data Storage", "Density", "Flow Rate",
                     "Frequency"):
        assert category in UNITS
    assert convert(1, "Area", "acres", "square metres") == 4046.8564224
    assert convert(1, "Data Storage", "gibibytes", "bytes") == 1073741824


# ------------------------------------------------------------------- money

def test_take_home_30k():
    out = C.MONEY_CALCULATORS["UK Take-Home Pay"]["compute"](
        {"Gross salary (£)": 30000.0, "Pension (%)": None,
         "Student loan": "None"}, FMT)
    rows = out[2]
    assert money_of(rows[2]) == 3486.00       # income tax
    assert money_of(rows[3]) == 1394.40       # NI
    assert money_of(rows[6]) == 2093.30       # monthly take-home


def test_take_home_60k_pension_plan2():
    out = C.MONEY_CALCULATORS["UK Take-Home Pay"]["compute"](
        {"Gross salary (£)": 60000.0, "Pension (%)": 5.0,
         "Student loan": "Plan 2"}, FMT)
    rows = out[2]
    assert money_of(rows[2]) == 10232.00
    assert money_of(rows[3]) == 3150.60
    assert money_of(rows[4]) == 2567.70


def test_stamp_duty():
    std = C.MONEY_CALCULATORS["Stamp Duty"]["compute"](
        {"Property price (£)": 300000.0, "Buyer": "Standard"}, FMT)
    ftb = C.MONEY_CALCULATORS["Stamp Duty"]["compute"](
        {"Property price (£)": 400000.0, "Buyer": "First-time buyer"}, FMT)
    assert money_of(std[0]) == 5000
    assert money_of(ftb[0]) == 5000


def test_credit_card_guard():
    out = C.MONEY_CALCULATORS["Credit Card Payoff"]["compute"](
        {"Balance (£)": 1000.0, "APR (%)": 24.0,
         "Monthly payment (£)": 10.0}, FMT)
    assert out is None  # payment below the first month's interest


def test_zero_term_loan_is_safe():
    out = C.MONEY_CALCULATORS["Loan Payment"]["compute"](
        {"Loan amount (£)": 1000.0, "Annual rate (%)": 5.0,
         "Years": 0.05}, FMT)
    assert out is None


# ------------------------------------------------------------------- maths

def test_pythagoras_all_orientations():
    calc = C.MATHS_CALCULATORS["Pythagoras"]["compute"]
    assert calc({"Leg a": 3.0, "Leg b": 4.0, "Hypotenuse": None}, FMT)[0] == "5"
    assert calc({"Leg a": None, "Leg b": 4.0, "Hypotenuse": 5.0}, FMT)[0] == "3"
    assert calc({"Leg a": 3.0, "Leg b": None, "Hypotenuse": 5.0}, FMT)[0] == "4"
    assert calc({"Leg a": 3.0, "Leg b": 4.0, "Hypotenuse": 5.0}, FMT) is None


def test_quadratic_complex_roots():
    out = C.MATHS_CALCULATORS["Quadratic Solver"]["compute"](
        {"a": 1.0, "b": 2.0, "c": 5.0}, FMT)
    assert out[0] == "x = -1 ± 2i"


def test_combinations():
    out = C.MATHS_CALCULATORS["Combinations"]["compute"](
        {"n": 10.0, "r": 3.0}, FMT)
    assert out[0] == "120"
    assert out[2][1] == "720"


def test_fraction_sign():
    out = C.MATHS_CALCULATORS["Fraction"]["compute"](
        {"Numerator": -5.0, "Denominator": 2.0}, FMT)
    assert out[2][3] == "-2 1/2"  # trunc, not floor: not -3 1/2


# ------------------------------------------------------------------ sport

def test_plate_loader_exact():
    out = C.SPORT_CALCULATORS["Plate Loader"]["compute"](
        {"Target weight (kg)": 100.0, "Bar": "20 kg"}, FMT)
    assert out[0] == "25 + 15"
    assert out[2][1] == "100 kg"


def test_sleep_cycles():
    out = C.BODY_CALCULATORS["Sleep Cycles"]["compute"](
        {"Calculate": "I need to wake at", "Time (HH:MM)": "07:00"}, FMT)
    assert out[2][:3] == ["21:45", "23:15", "00:45"]


# --------------------------------------------------------------- workshop

def test_resistor_finder():
    out = C.WORKSHOP_CALCULATORS["Resistor Finder"]["compute"](
        {"Resistance (Ω)": 4700.0, "Tolerance": "±5% (gold)"}, FMT)
    assert out[2][:4] == ["Yellow", "Violet", "Red", "Gold"]


def test_awg_24():
    out = C.WORKSHOP_CALCULATORS["Wire Gauge (AWG)"]["compute"](
        {"AWG": 24.0}, FMT)
    assert out[2][0] == "0.511 mm"
    assert out[2][1] == "0.205 mm²"


def test_filament_constant_shared():
    grams = 240.53
    out = C.WORKSHOP_CALCULATORS["Filament Length & Spool"]["compute"](
        {"Weight (g)": grams, "Material": "PLA",
         "Spool total weight (g)": None, "Empty spool weight (g)": None},
        FMT)
    expected = grams / (1.24 * C.FILAMENT_G_PER_METRE)
    assert abs(float(out[0]) - expected) < 0.01


# ------------------------------------------------------------------ kitchen

def test_recipe_scaler_lines():
    out = C.KITCHEN_CALCULATORS["Recipe Scaler"]["compute"](
        {"Ingredients": "200 g flour\n1/2 tsp salt", "Multiply by": 3.0},
        FMT)
    assert out[2] == ["600 g", "1 1/2 tsp"]
    assert out[4] == ["flour", "salt"]


# ---------------------------------------------------------------------- dev

def test_colour_convert():
    out = C.DEV_CALCULATORS["Colour Converter"]["compute"](
        {"Colour": "#0a84ff"}, FMT)
    assert out[2][1] == "rgb(10, 132, 255)"
    assert out[2][2] == "hsl(210, 100%, 52%)"


def test_unix_timestamp():
    out = C.DEV_CALCULATORS["Unix Timestamp"]["compute"](
        {"Direction": "Timestamp → date & time", "Value": "1767225600"},
        FMT)
    assert out[2][0] == "2026-01-01 00:00:00 UTC"


# ------------------------------------------------------------ roadmap 4

def test_cidr():
    out = C.DEV_CALCULATORS["CIDR / Subnet"]["compute"](
        {"IP / CIDR": "192.168.1.10/24"}, FMT)
    assert out[2][0] == "192.168.1.0"
    assert out[2][4] == "254"


def test_cron_next_run_shape():
    out = C.DEV_CALCULATORS["Cron Explainer"]["compute"](
        {"Cron expression": "*/15 9-17 * * 1-5"}, FMT)
    assert "Mon–Fri" in out[3]
    assert out[2][5] != "— (not within a year)"


def test_rc_cutoff():
    out = C.WORKSHOP_CALCULATORS["RC Filter Cutoff"]["compute"](
        {"Resistance (Ω)": 10000.0, "Capacitance (µF)": 0.1}, FMT)
    assert abs(float(out[0].replace(",", "")) - 159.155) < 0.1


def test_capacitor_code():
    out = C.WORKSHOP_CALCULATORS["Capacitor Code"]["compute"](
        {"Code": "104"}, FMT)
    assert out[2][1] == "100 nF"


def test_esteps():
    out = C.WORKSHOP_CALCULATORS["E-Steps Calibration"]["compute"](
        {"Current E-steps": 93.0, "Requested (mm)": 100.0,
         "Measured (mm)": 96.0}, FMT)
    assert out[0] == "96.9"


def test_bakers_percentages():
    out = C.KITCHEN_CALCULATORS["Baker's Percentages"]["compute"](
        {"Flour (g)": 500.0, "Hydration (%)": 70.0, "Salt (%)": None,
         "Starter (%)": 20.0}, FMT)
    assert out[2] == ["350", "10", "100", "960"]


def test_mortgage_overpayment_saves():
    out = C.MONEY_CALCULATORS["Mortgage Overpayment"]["compute"](
        {"Price (£)": 250000.0, "Deposit (£)": 25000.0,
         "Annual rate (%)": 4.5, "Years": 25.0,
         "Overpayment (£/month)": 200.0}, FMT)
    assert money_of(out[0]) > 30000  # interest saved
    assert out[2][1] == "67 months"


def test_transfer_time():
    out = C.DEV_CALCULATORS["Transfer Time"]["compute"](
        {"File size": 4.7, "Size unit": "GB", "Connection speed": 100.0,
         "Speed unit": "Mbps"}, FMT)
    assert out[0] == "6m 16s"


def test_hash_sha256():
    out = C.DEV_CALCULATORS["Hash"]["compute"]({"Text": "hello"}, FMT)
    assert out[2][2].startswith("2cf24dba5fb0a30e")


def test_colour_contrast():
    chart = C.DEV_CALCULATORS["Colour Converter"]["chart"](
        {"Colour": "#0a84ff"})
    assert abs(chart["contrast_white"] - 3.65) < 0.05
    assert abs(chart["contrast_black"] - 5.76) < 0.05


# ------------------------------------------- audit regressions (Dec 2026)

def test_body_fat_uses_centimetre_constants():
    # US Navy / Hodgdon-Beckett reference cases, computed in cm
    male = C.BODY_CALCULATORS["Body Fat"]["compute"](
        {"Sex": "Male", "Height (cm)": 178.0, "Neck (cm)": 38.0,
         "Waist (cm)": 85.0, "Hip (cm) — women": None,
         "Weight (kg)": 80.0}, FMT)
    assert male[0] == "16.4"
    female = C.BODY_CALCULATORS["Body Fat"]["compute"](
        {"Sex": "Female", "Height (cm)": 165.0, "Neck (cm)": 33.0,
         "Waist (cm)": 75.0, "Hip (cm) — women": 98.0,
         "Weight (kg)": 65.0}, FMT)
    assert female[0] == "28.4"


def test_take_home_student_loan_thresholds_2025_26():
    # Plan 1 £26,065 and Plan 4 £32,745 for 2025/26 (were 2024/25 figures)
    for plan, threshold in (("Plan 1", 26065), ("Plan 4", 32745)):
        out = C.MONEY_CALCULATORS["UK Take-Home Pay"]["compute"](
            {"Gross salary (£)": 40000.0, "Pension (%)": 0.0,
             "Student loan": plan}, FMT)
        loan = money_of(out[2][4])
        assert abs(loan - (40000 - threshold) * 0.09) < 0.02


def test_compound_no_contributions_row_matches_headline():
    out = C.MONEY_CALCULATORS["Compound Interest"]["compute"](
        {"Starting amount (£)": 10000.0, "Monthly contribution (£)": 0.0,
         "Annual return (%)": 10.0, "Years": 10.0}, FMT)
    assert out[2][3] == out[2][0]  # no-contributions == final balance


def test_gas_mark_round_trip():
    for mark in ("1", "4", "6"):
        out = C.KITCHEN_CALCULATORS["Oven Temperature"]["compute"](
            {"Temperature": float(mark), "Given in": "Gas Mark"}, FMT)
        assert out[2][2] == f"Gas Mark {mark}"


def test_age_leap_day_birthday():
    import datetime as _d
    out = C.DATE_CALCULATORS["Age Calculator"]["compute"](
        {"Date of birth": _d.date(2000, 2, 29),
         "On date": _d.date(2024, 2, 29)}, FMT)
    assert out[2][:3] == ["24", "0", "0"]


def test_resistor_chart_none_tolerance():
    chart = C.WORKSHOP_CALCULATORS["Resistor Code"]["chart"](
        {"Band 1": "Brown", "Band 2": "Black",
         "Multiplier band": "Red", "Tolerance band": "None"})
    assert len(chart["bands"]) == 3  # no 4th band to draw, no KeyError


def test_cron_rejects_out_of_range_and_steps_from_value():
    assert C.DEV_CALCULATORS["Cron Explainer"]["compute"](
        {"Cron expression": "* * * 99 *"}, FMT) is None
    assert C.DEV_CALCULATORS["Cron Explainer"]["compute"](
        {"Cron expression": "* * * * 8"}, FMT) is None
    out = C.DEV_CALCULATORS["Cron Explainer"]["compute"](
        {"Cron expression": "5/15 * * * *"}, FMT)
    assert "5, 20, 35, 50" in out[3]


def test_absolute_zero_rejected_by_engine():
    import pytest
    with pytest.raises(ValueError):
        convert_temperature(-300, "celsius", "fahrenheit")
    with pytest.raises(ValueError):
        convert_temperature(-500, "kelvin", "celsius")


def test_zero_division_guards():
    # each of these used to raise ZeroDivisionError
    assert C.MONEY_CALCULATORS["VAT"]["compute"](
        {"Amount (£)": 100.0, "Rate (%)": -100.0,
         "Direction": "Remove VAT (gross → net)"}, FMT) is None
    assert C.WORKSHOP_CALCULATORS["E-Steps Calibration"]["compute"](
        {"Current E-steps": 93.0, "Requested (mm)": 0.0,
         "Measured (mm)": 95.0}, FMT) is None
    assert C.MONEY_CALCULATORS["Mortgage"]["compute"](
        {"Price (£)": 0.0, "Deposit (£)": -100.0,
         "Annual rate (%)": 5.0, "Years": 25.0}, FMT) is None
    assert C.MONEY_CALCULATORS["Break-Even"]["compute"](
        {"Fixed costs (£)": 1000.0, "Price per unit (£)": 0.0,
         "Variable cost per unit (£)": -5.0}, FMT) is None
    assert C.SPORT_CALCULATORS["Pace"]["compute"](
        {"Distance (km)": 5.0, "Time (minutes)": 5.0,
         "Time (seconds)": -300.0}, FMT) is None
