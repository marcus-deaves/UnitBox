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
    # the finder lives on inside Resistor Code as "Value → bands"
    out = C.WORKSHOP_CALCULATORS["Resistor Code"]["compute"](
        {"Direction": "Value → bands", "Resistance (Ω)": 4700.0,
         "Tolerance": "±5% (gold)"}, FMT)
    assert out[2][:4] == ["Yellow", "Violet", "Red", "Gold"]
    assert out[4][:4] == ["Band 1", "Band 2", "Multiplier band",
                          "Tolerance band"]


def test_awg_24():
    out = C.WORKSHOP_CALCULATORS["Wire Gauge (AWG)"]["compute"](
        {"AWG": 24.0}, FMT)
    assert out[2][0] == "0.511 mm"
    assert out[2][1] == "0.205 mm²"


def test_filament_constant_shared():
    grams = 240.53
    out = C.WORKSHOP_CALCULATORS["Filament & Spool"]["compute"](
        {"Filament used (g)": grams, "Material": "PLA",
         "Spool price (£)": None, "Spool weight (g)": None,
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
        {"Current E-steps / rotation_distance": 93.0, "Requested (mm)": 100.0,
         "Measured (mm)": 96.0}, FMT)
    assert out[0] == "96.9"


def test_bakers_percentages():
    out = C.KITCHEN_CALCULATORS["Baker's Percentages"]["compute"](
        {"Flour (g)": 500.0, "Hydration (%)": 70.0, "Salt (%)": None,
         "Starter (%)": 20.0}, FMT)
    assert out[2] == ["350", "10", "100", "960"]


def test_mortgage_overpayment_saves():
    # Mortgage Overpayment folded into Mortgage (audit #5): the
    # overpayment rows carry the old tool's outputs verbatim
    out = C.MONEY_CALCULATORS["Mortgage"]["compute"](
        {"Price (£)": 250000.0, "Deposit (£)": 25000.0,
         "Annual rate (%)": 4.5, "Years": 25.0,
         "Overpayment (£/month)": 200.0}, FMT)
    rows = dict(zip(C.MONEY_CALCULATORS["Mortgage"]["rows"], out[2]))
    assert money_of(rows["Interest saved"]) > 30000
    assert rows["Time saved"] == "67 months"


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
    assert C.MONEY_CALCULATORS["Discount & VAT"]["compute"](
        {"Price (£)": 100.0, "Discount (%)": None,
         "Second discount (%)": None, "Rate (%)": -100.0,
         "Direction": "Remove VAT (gross → net)"}, FMT) is None
    assert C.WORKSHOP_CALCULATORS["E-Steps Calibration"]["compute"](
        {"Current E-steps / rotation_distance": 93.0, "Requested (mm)": 0.0,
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


# ------------------------------------------------- 2027 feature build

def test_new_units_mpa_um_thou():
    from conversion_functions import convert as _conv
    assert _conv(1, "Pressure", "megapascals", "pascals") == 1e6
    assert _conv(250, "Pressure", "megapascals", "bar") == 2500
    assert _conv(1, "Length", "thou", "inches") == 0.001
    assert _conv(1000, "Length", "micrometres", "millimetres") == 1


def test_thread_tap_drill_m6():
    out = C.WORKSHOP_CALCULATORS["Thread & Tap Drill"]["compute"](
        {"Size": "M6", "Pitch": "Coarse", "Fit": "Medium"}, FMT)
    assert out[0] == "5"                    # tap drill d - P
    assert out[2][0] == "1 mm"              # coarse pitch
    assert out[2][1] == "4.92 mm"           # nut minor D1 = 6 - 1.0825
    assert out[2][2] == "6.6 mm"            # ISO 273 medium clearance


def test_bolt_torque_m8_88():
    # the textbook case: M8 class 8.8, dry, 75% of proof -> ~25 N·m
    out = C.WORKSHOP_CALCULATORS["Bolt Torque & Preload"]["compute"](
        {"Nominal diameter": "M8", "Property class": "8.8",
         "Condition": "Dry steel (K = 0.20)", "Custom K": None,
         "Target proof load (%)": 75.0}, FMT)
    assert abs(float(out[0]) - 25.5) < 0.6
    assert abs(float(out[2][3]) - 36.6) < 0.1   # stress area As


def test_beam_simply_supported_point_load():
    # F=1000 N, L=2 m, E=200 GPa, I=1e6 mm^4: FL^3/48EI = 0.8333 mm
    out = C.WORKSHOP_CALCULATORS["Beam Bending"]["compute"](
        {"Support": "Simply supported", "Load type": "Point load",
         "Load (N or N/m)": 1000.0, "Span L (m)": 2.0,
         "Young's modulus E (GPa)": 200.0,
         "Second moment I (mm⁴)": 1000000.0}, FMT)
    assert abs(float(out[0]) - 0.8333) < 0.001
    assert out[2][0] == "500 N·m"           # FL/4
    assert out[2][3] == "L/2400"


def test_section_properties_rectangle():
    # 50 x 100 mm: Ix = b h^3 / 12 = 4.1667e6 mm^4, Zx = 83333 mm^3
    out = C.MATHS_CALCULATORS["Section Properties"]["compute"](
        {"Shape": "Rectangle", "Width b (mm)": 50.0,
         "Height h (mm)": 100.0, "Thickness t (mm)": None}, FMT)
    assert abs(float(out[0]) - 4166667) < 1000   # 4 sig figs shown
    assert abs(float(out[2][2]) - 83333) < 10
    assert abs(float(out[2][3]) - 28.87) < 0.01


def test_linear_regression_known_line():
    out = C.MATHS_CALCULATORS["Linear Regression"]["compute"](
        {"Data pairs (x, y)": "1, 2\n2, 4\n3, 5\n4, 8",
         "Predict at x": 5.0}, FMT)
    assert out[2][0] == "1.9"               # slope
    assert out[2][1] == "0"                 # intercept
    assert out[2][5] == "9.5"               # prediction at x = 5


def test_student_loan_plan5_written_off():
    # no growth, no interest: (30000-25000) x 9% = £450/yr x 40 years
    out = C.MONEY_CALCULATORS["Student Loan Projector"]["compute"](
        {"Balance (£)": 40000.0, "Starting salary (£)": 30000.0,
         "Salary growth (%/yr)": 0.0, "Plan": "Plan 5",
         "Interest rate (%)": 0.0}, FMT)
    assert money_of(out[0]) == 18000
    assert out[2][0] == "Written off"
    assert out[2][1] == "40"
    assert money_of(out[2][2]) == 22000
    assert money_of(out[2][3]) == 37.50


def test_take_home_plan5_and_scotland_and_bonus():
    plan5 = C.MONEY_CALCULATORS["UK Take-Home Pay"]["compute"](
        {"Gross salary (£)": 30000.0, "Pension (%)": None,
         "Student loan": "Plan 5"}, FMT)
    assert money_of(plan5[2][4]) == (30000 - 25000) * 0.09
    # Scotland at £30k: taxable 17430 -> 2827x19% + 12094x20% +
    # 2509x21% = 537.13 + 2418.80 + 526.89 = £3,482.82
    scot = C.MONEY_CALCULATORS["UK Take-Home Pay"]["compute"](
        {"Gross salary (£)": 30000.0, "Pension (%)": None,
         "Student loan": "None", "Region": "Scotland"}, FMT)
    assert abs(money_of(scot[2][2]) - 3482.82) < 0.02
    # a £5k bonus on £30k is all in the 20% band + 8% NI: keeps 72%
    bonus = C.MONEY_CALCULATORS["UK Take-Home Pay"]["compute"](
        {"Gross salary (£)": 30000.0, "Pension (%)": None,
         "Student loan": "None", "Bonus / extra pay (£)": 5000.0}, FMT)
    assert money_of(bonus[2][8]) == 3600
    assert bonus[2][9] == "28.0%"


def test_compound_inflation_real_balance():
    out = C.MONEY_CALCULATORS["Compound Interest"]["compute"](
        {"Starting amount (£)": 10000.0, "Monthly contribution (£)": 0.0,
         "Annual return (%)": 10.0, "Years": 10.0,
         "Inflation (%)": 10.0}, FMT)
    nominal = money_of(out[2][0])
    # monthly compounding beats 10% inflation slightly (10.47%
    # effective), so the real balance is nominal / 1.1^10
    assert abs(money_of(out[2][4]) - nominal / 1.1 ** 10) < 1
    assert money_of(out[2][4]) > 10000
    assert nominal > 25000


def test_statistics_sem_ci_outliers():
    out = C.MATHS_CALCULATORS["Statistics"]["compute"](
        {"Numbers": "10, 11, 12, 13, 14, 15, 100"}, FMT)
    rows = out[2]
    assert rows[15] == "100"                # the 1.5xIQR outlier
    assert rows[13] != "—"                  # SEM present
    assert "to" in rows[14]                 # CI present


def test_recipe_scaler_pan_mode():
    out = C.KITCHEN_CALCULATORS["Recipe Scaler"]["compute"](
        {"Ingredients": "200 g flour", "Scale by": "Round pan (cm)",
         "Multiply by": None, "From pan size": "20",
         "To pan size": "25"}, FMT)
    # area ratio (25/20)^2 = 1.5625 -> 312.5 g, kept as a fraction
    assert out[2] == ["312 1/2 g"]


def test_roast_timer_chicken():
    out = C.KITCHEN_CALCULATORS["Roast Timer"]["compute"](
        {"Cut": "Whole chicken", "Weight (kg)": 1.5,
         "Doneness": "Medium", "Serve at (HH:MM)": "19:00"}, FMT)
    assert out[0] == "1h 28m"               # 45 x 1.5 + 20 = 87.5 -> 88
    assert out[2][3] == "17:17"             # 19:00 - 88 min - 15 rest


def test_volumetric_flow():
    out = C.WORKSHOP_CALCULATORS["Volumetric Flow"]["compute"](
        {"Nozzle (mm)": 0.4, "Layer height (mm)": 0.2,
         "Line width (mm)": None, "Print speed (mm/s)": 50.0,
         "Hotend max flow (mm³/s)": None}, FMT)
    assert out[0] == "4.4"                  # 50 x 0.2 x 0.44


def test_stress_safety_factor():
    out = C.WORKSHOP_CALCULATORS["Stress & Safety Factor"]["compute"](
        {"Load F (N)": 1000.0, "Area A (mm²)": 10.0,
         "Length L₀ (mm)": 100.0, "Material": "Mild steel (S275)",
         "Custom yield (MPa)": None, "Custom E (GPa)": None}, FMT)
    assert out[0] == "100"                  # 100 MPa
    assert out[2][0] == "2.75"              # 275 / 100
    assert out[2][2] == "0.05 mm"           # strain 0.0005 x 100 mm


def test_gear_ratio():
    out = C.WORKSHOP_CALCULATORS["Gear Ratio"]["compute"](
        {"Driver teeth (Z1)": 20.0, "Driven teeth (Z2)": 60.0,
         "Module (mm)": 2.0, "Input speed (rpm)": 1000.0,
         "Input torque (N·m)": 5.0, "Efficiency (%)": 95.0}, FMT)
    assert out[0] == "3"
    assert out[2][5] == "80 mm"             # centre distance


def test_print_job_cost_failure_rate():
    assert "TPU" in C.FILAMENTS and "CF-PETG" in C.FILAMENTS
    base = {"Filament used (g)": 100.0, "Spool price (£)": 20.0,
            "Spool weight (g)": 1000.0, "Print time (hours)": 5.0,
            "Printer power (W)": None, "Electricity (p/kWh)": None}
    plain = C.WORKSHOP_CALCULATORS["Print Job Cost"]["compute"](
        dict(base), FMT)
    assert money_of(plain[0]) == 2.00       # 100 g of a £20 spool
    failing = C.WORKSHOP_CALCULATORS["Print Job Cost"]["compute"](
        dict(base, **{"Failure rate (%)": 50.0,
                      "Printer depreciation (£/hr)": None}), FMT)
    assert money_of(failing[0]) == 4.00     # half the prints fail


def test_scratchpad():
    lines = C.scratchpad_results(
        "d = 12 mm in m\narea = pi * (d/2)^2\nans * 2\n# note\nnope +")
    assert lines[0] == "0.012 metres"
    assert lines[1].startswith("0.000113")
    assert lines[3] == ""
    assert lines[4].startswith("⚠")


def test_custom_tools(tmp_path):
    import json
    path = tmp_path / "custom_tools.json"
    path.write_text(json.dumps({"tools": [{
        "title": "Double It", "mode": "Maths",
        "fields": [{"label": "Value (mm)"}],
        "headline": "value_mm * 2", "unit": "mm",
        "rows": [{"name": "Triple", "formula": "value_mm * 3"}],
        "about": "A test tool."}]}), encoding="utf-8")
    books = C.load_custom_tools(path)
    spec = books["Maths"]["Double It"]
    out = spec["compute"]({"Value (mm)": 21.0}, FMT)
    assert out[0] == "42" and out[2] == ["63"]
    assert C.load_custom_tools(tmp_path / "missing.json") == {}


def test_cli_calc(capsys):
    import converter
    assert converter.calc_command(["BMI", "85", "175"]) == 0
    out = capsys.readouterr().out
    assert "27.8" in out
    assert converter.calc_command(["--list"]) == 0
    listing = capsys.readouterr().out
    assert "Beam Bending" in listing
    assert "Student Loan Projector" in listing


# --- round 2 tools and extensions ---------------------------------------

import calculators as _calc


def _r2(book, name, values):
    return book[name]["compute"](values, FMT)


def test_r2_brayton_defaults():
    headline, _unit, rows, _note = _r2(
        _calc.WORKSHOP_CALCULATORS, "Brayton Cycle", {
            "Inlet temperature T1 (K)": 288.0,
            "Inlet pressure P1 (bar)": 1.0,
            "Pressure ratio": 10.0,
            "Turbine inlet T3 (K)": 1400.0,
            "Compressor efficiency (%)": 85.0,
            "Turbine efficiency (%)": 88.0,
            "Gamma": 1.4, "cp (kJ/kg·K)": 1.005,
            "Mass flow (kg/s)": 100.0})
    assert headline == "35.0"
    assert rows[0] == "556.0 K"      # T2s
    assert rows[8] == "27.99 MW"     # net power at 100 kg/s


def test_r2_compressible_mach_and_inverse():
    headline, _unit, rows, _note = _r2(
        _calc.WORKSHOP_CALCULATORS, "Compressible Flow", {
            "Given": "Mach number M", "Value": 2.0, "Gamma": 1.4,
            "Stagnation temperature T0 (K)": 300.0,
            "Stagnation pressure P0 (bar)": None,
            "Gas constant R (J/kg·K)": 287.0})
    assert headline == "0.1278"          # P/P0 at M = 2, gamma 1.4
    assert rows[8] == "0.5774"           # normal-shock M2
    assert rows[9] == "0.7209"           # P02/P01
    headline2, _u, _r, _n = _r2(
        _calc.WORKSHOP_CALCULATORS, "Compressible Flow", {
            "Given": "Pressure ratio P/P0", "Value": 0.1278,
            "Gamma": 1.4, "Stagnation temperature T0 (K)": None,
            "Stagnation pressure P0 (bar)": None,
            "Gas constant R (J/kg·K)": 287.0})
    assert headline2 == "2.0000"         # inverse recovers M = 2


def test_r2_heat_exchanger_counter_flow():
    headline, _unit, rows, _note = _r2(
        _calc.WORKSHOP_CALCULATORS, "Heat Exchanger (LMTD & NTU)", {
            "Flow arrangement": "Counter-flow",
            "Hot in (°C)": 600.0, "Hot out (°C)": 200.0,
            "Cold in (°C)": 100.0, "Cold out (°C)": 300.0,
            "Heat duty Q (kW)": 1000.0, "Overall U (W/m²·K)": 50.0,
            "Area A (m²)": None})
    assert headline == "182.0"           # LMTD
    assert rows[3] == "109.9 m²"         # area from Q = U A LMTD
    assert rows[4] == "80.0%"            # effectiveness


def test_r2_flue_gas_fgr_balance():
    base = {"Fuel CH₄ flow (kg/s)": 1.0, "Excess air (%)": 15.0,
            "Air O₂ (%)": 21.0}
    headline, _unit, rows, _note = _r2(
        _calc.WORKSHOP_CALCULATORS, "Flue Gas & FGR",
        dict(base, **{"FGR ratio (%)": 0.0}))
    assert headline == "10.05"           # dry CO2, no recycle
    assert rows[0] == "17.13"            # stoichiometric AFR for CH4
    assert rows[9] == "21.0%"            # oxidiser O2 undiluted
    headline2, _u, rows2, _n = _r2(
        _calc.WORKSHOP_CALCULATORS, "Flue Gas & FGR",
        dict(base, **{"FGR ratio (%)": 20.0}))
    assert headline2 == "10.34"          # recycle enriches dry CO2
    assert rows2[9] == "17.0%"           # oxidiser O2 diluted by FGR


def test_r2_input_shaper_pa():
    headline, _unit, rows, _note = _r2(
        _calc.WORKSHOP_CALCULATORS, "Input Shaper & PA", {
            "X resonance (Hz)": 38.0, "Y resonance (Hz)": 42.0,
            "Shaper": "MZV", "PA start": 0.0, "PA factor": 0.005,
            "Measured height (mm)": 9.0})
    assert headline == "3,450"           # MZV at 38 Hz, rounded to 50
    assert rows[3] == "0.0450"           # 0 + 9 x 0.005


def test_r2_meal_prep_splitter():
    headline, _unit, rows, _note = _r2(
        _calc.KITCHEN_CALCULATORS, "Meal-Prep Splitter", {
            "Ingredients":
                "Chicken, 1000, 165, 31, 6.50\n"
                "Rice, 500, 360, 7, 1.20\n"
                "Cheddar, 200, 416, 25, 1.80",
            "Portions": 10.0, "Target protein (g)": 40.0})
    assert headline == "428 kcal · 40 g protein"
    assert rows[3] == "£0.95"            # cost per portion
    assert rows[6] == "-0.5 g per portion"   # 39.5 g actual vs 40 target


def test_r2_club_treasurer():
    headline, _unit, rows, _note = _r2(
        _calc.MONEY_CALCULATORS, "Club Treasurer Splitter", {
            "Total invoice (£)": 600.0, "Club subsidy (£)": None,
            "Full-rate players": 20.0, "Rookie players": None,
            "Rookie discount (%)": 50.0, "Dropout buffer (%)": 5.0,
            "Round up to": "£1.00"})
    assert headline == "£32.00"          # 630 / 20 = 31.50 -> £32
    assert rows[2] == "£630.00"          # collection target
    assert rows[5] == "19"               # break-even full payers


def test_r2_offer_comparator_plan5():
    headline, _unit, rows, _note = _r2(
        _calc.MONEY_CALCULATORS, "Graduate Offer Comparator", {
            "A salary (£)": 35000.0, "A employer pension (%)": 5.0,
            "A employee pension (%)": 5.0, "A bonus (£/yr)": None,
            "A sign-on (£)": None, "A commute/rent (£/mo)": None,
            "B salary (£)": 38000.0, "B employer pension (%)": 5.0,
            "B employee pension (%)": 5.0, "B bonus (£/yr)": None,
            "B sign-on (£)": None, "B commute/rent (£/mo)": None,
            "Student loan": "Plan 5", "Hours per week": None})
    assert headline.startswith("Offer B")
    assert rows[0] == "£2,226.42"        # A net per month
    assert rows[1] == "£2,376.05"        # B net per month


def test_r2_journey_cost():
    headline, _unit, rows, _note = _r2(
        _calc.MONEY_CALCULATORS, "Journey Cost", {
            "One-way distance (miles)": 38.0, "Trip": "Return",
            "Fuel economy (mpg)": 45.0, "Fuel price (p/L)": 140.0,
            "People splitting": 1.0, "Train ticket (£)": 30.0})
    assert headline == "£10.75"          # 76 miles, 7.7 L at 140p
    assert rows[2] == "£34.20"           # HMRC 45p/mile on 76 miles
    assert rows[3] == "−£19.25 (car cheaper)"


def test_r2_bill_settler():
    headline, _unit, rows, _note, names = _r2(
        _calc.MONEY_CALCULATORS, "Bill Settler", {
            "Payments": "Alex: 42.50\nBen: 0\nSam: 18",
            "Round transfers to": "£0.01"})
    assert headline == "£20.17"          # equal share
    assert names[3] == "Ben → Alex"
    assert rows[3] == "£20.17"
    assert rows[4] == "£2.17"            # Sam's top-up


def test_r2_weight_loss_trajectory():
    from datetime import date, timedelta
    headline, _unit, rows, _note = _r2(
        _calc.BODY_CALCULATORS, "Weight-Loss Trajectory", {
            "Mode": "Project from rate",
            "Current weight (kg)": 92.0, "Target weight (kg)": 80.0,
            "Weekly loss rate (kg)": 0.5,
            "Recent intake (kcal/day)": None,
            "Weight lost (kg)": None, "Over (weeks)": None})
    assert headline == (date.today() + timedelta(days=168)).strftime(
        "%d %b %Y")
    assert rows[1] == "24.0 weeks"
    assert rows[2] == "550 kcal/day"
    headline2, _u, _r, _n = _r2(
        _calc.BODY_CALCULATORS, "Weight-Loss Trajectory", {
            "Mode": "Adaptive TDEE check",
            "Current weight (kg)": 92.0, "Target weight (kg)": 80.0,
            "Weekly loss rate (kg)": None,
            "Recent intake (kcal/day)": 2200.0,
            "Weight lost (kg)": 2.0, "Over (weeks)": 4.0})
    assert headline2 == "2,750"          # 2200 + 2x7700 / 28


def test_r2_kicking_punting():
    headline, _unit, rows, _note = _r2(
        _calc.SPORT_CALCULATORS, "Kicking & Punting", {
            "Kick type": "Punt", "Distance (yards)": 45.0,
            "Hang time (s)": 4.2, "Wind (mph)": None})
    assert headline == "51.0"            # launch speed, mph
    assert rows[0] == "64.6°"            # launch angle
    assert rows[1].startswith("71 ft")   # apex


def test_r2_esteps_klipper_rotation_distance():
    headline, _unit, rows, _note, names = _r2(
        _calc.WORKSHOP_CALCULATORS, "E-Steps Calibration", {
            "Firmware": "Klipper (rotation_distance)",
            "Current E-steps / rotation_distance": 32.0,
            "Requested (mm)": 100.0, "Measured (mm)": 96.0,
            "Expected wall (mm)": None, "Measured wall (mm)": None})
    assert headline == "30.720"          # 32 x 96 / 100 (inverse of Marlin)
    assert names[0] == "New rotation distance"
    assert rows[4] == "—"                # no wall data, flow row blank


def test_r2_discount_vat_stacked():
    headline, _unit, rows, _note, _names = _r2(
        _calc.MONEY_CALCULATORS, "Discount & VAT", {
            "Price (£)": 100.0, "Discount (%)": 20.0,
            "Second discount (%)": 15.0, "Rate (%)": 20.0,
            "Direction": "Add VAT (net → gross)"})
    assert headline == "£68.00"          # sequential, not additive
    assert rows[2] == "32.0%"            # combined discount


def test_r2_fantasy_kicker_scoring():
    headline, _unit, rows, _note = _r2(
        _calc.SPORT_CALCULATORS, "Fantasy Points", {
            "Scoring": "Standard",
            "Passing yards": 0.0, "Passing TDs": 0.0,
            "Interceptions thrown": 0.0,
            "Rushing yards": 0.0, "Rushing TDs": 0.0,
            "Receptions": 0.0,
            "Receiving yards": 0.0, "Receiving TDs": 0.0,
            "Fumbles lost": 0.0,
            "FG 0–39": 2.0, "FG 40–49": 0.0, "FG 50+": 1.0,
            "PAT made": 3.0, "Kicks missed": 1.0})
    assert headline == "13.0"            # 2x3 + 5 + 3x1 - 1
    assert rows[3] == "13.0"             # Kicking row


def test_r2_air_fryer_multi_item():
    headline, _unit, rows, _note = _r2(
        _calc.KITCHEN_CALCULATORS, "Air Fryer Converter", {
            "Oven temperature (°C)": 200.0, "Oven time (minutes)": 40.0,
            "Item 2 oven time (min)": 25.0,
            "Item 3 oven time (min)": None})
    assert "32 min" in headline          # main item, x0.8
    assert rows[3] == "20 min · start at +12 min"


def test_r2_compound_pie_split():
    headline, _unit, rows, _note = _r2(
        _calc.MONEY_CALCULATORS, "Compound Interest", {
            "Starting amount (£)": 1000.0,
            "Monthly contribution (£)": 100.0,
            "Annual return (%)": 5.0, "Years": 10.0,
            "Inflation (%)": None, "Pie weights (%)": "60, 25, 15"})
    assert "£60.00" in rows[5]           # monthly split follows weights
    assert "15%" in rows[6]              # projected end split


def test_r2_race_splits_negative():
    headline, _unit, rows, _note, names = _r2(
        _calc.SPORT_CALCULATORS, "Race Splits", {
            "Distance": "5K", "Target time": "25:00",
            "Custom distance (km)": None, "Negative split (%)": 2.0})
    assert names[0] == "1st-half pace /km"
    assert rows[0] == "5:03"             # slower first half
    assert rows[-1] == "25:00"           # still lands on target


def test_r2_scratchpad_constants():
    lines = _calc.scratchpad_results(
        "staff_disc = 15\n100 * (1 - staff_disc / 100)",
        {"staff_disc": 15.0})
    assert lines == ["15", "85"]


# --------------------------------------- compaction (trim/merge/group)

PERSON = {"Sex": "Male", "Weight (kg)": 80.0, "Height (cm)": 180.0,
          "Age": 30.0}


def test_compaction_bmr_tdee_merged():
    out = C.BODY_CALCULATORS["BMR & TDEE"]["compute"](
        {**PERSON, "Activity level": "Moderately active"}, FMT)
    # old BMR tool's rows, unchanged (Mifflin 1,780 by hand)
    assert out[2][:4] == ["1,780 kcal", "1,854 kcal", "12,460 kcal",
                          "74 kcal"]
    # old TDEE tool's rows, unchanged, headline = maintenance
    assert out[2][4:] == ["2,759 kcal", "2,259 kcal", "1,759 kcal",
                          "3,259 kcal"]
    assert out[0] == "2,759"
    assert "BMR" not in C.BODY_CALCULATORS
    assert "TDEE & Calories" not in C.BODY_CALCULATORS


def test_compaction_weight_change_in_trajectory():
    out = C.BODY_CALCULATORS["Weight-Loss Trajectory"]["compute"](
        {"Mode": "Change between two weights", "Start weight (kg)": 92.0,
         "Current weight (kg)": 88.0, "Goal weight (kg)": None,
         "Start date": "", "Rate (kg/week)": 0.5,
         "Measured current (kg)": None, "Check date": ""}, FMT)
    assert out[0] == "+4.3"              # % lost, as the old tool showed
    assert out[2] == ["+4.0 kg", "+4.3%", "88.0 kg", "92.0 kg"]
    assert "Weight Change" not in C.BODY_CALCULATORS


def test_compaction_vat_in_discount():
    spec = C.MONEY_CALCULATORS["Discount & VAT"]["compute"]
    add = spec({"Price (£)": 100.0, "Discount (%)": None,
                "Second discount (%)": None, "Rate (%)": 20.0,
                "Direction": "Add VAT (net → gross)"}, FMT)
    assert add[0] == "£120.00"
    assert add[2] == ["£100.00", "£20.00", "£120.00"]
    remove = spec({"Price (£)": 120.0, "Discount (%)": None,
                   "Second discount (%)": None, "Rate (%)": 20.0,
                   "Direction": "Remove VAT (gross → net)"}, FMT)
    assert remove[2] == ["£100.00", "£20.00", "£120.00"]
    assert "VAT" not in C.MONEY_CALCULATORS


def test_compaction_roi_cagr_merged():
    out = C.MONEY_CALCULATORS["ROI & CAGR"]["compute"](
        {"Amount invested (£)": 1000.0, "Amount returned (£)": 1500.0,
         "Years held (optional)": 3.0}, FMT)
    assert out[0] == "+50.00"
    assert out[2] == ["+50.00%", "£500.00", "+14.47%", "1.50×",
                      "£1,500.00"]
    assert "ROI" not in C.MONEY_CALCULATORS
    assert "CAGR" not in C.MONEY_CALCULATORS


def test_compaction_filament_merged():
    spec = C.WORKSHOP_CALCULATORS["Filament & Spool"]["compute"]
    priced = spec({"Filament used (g)": 100.0, "Material": "PLA",
                   "Spool price (£)": 20.0, "Spool weight (g)": 1000.0,
                   "Spool total weight (g)": None,
                   "Empty spool weight (g)": None}, FMT)
    assert priced[0] == "£2.00" and priced[2][1] == "£2.00"
    spool = spec({"Filament used (g)": 240.53, "Material": "PLA",
                  "Spool price (£)": None, "Spool weight (g)": None,
                  "Spool total weight (g)": 800.0,
                  "Empty spool weight (g)": 200.0}, FMT)
    assert spool[2][4] == "600" and spool[2][5] == "201.17"
    assert spool[2][6] == "24"
    assert "Filament Cost" not in C.WORKSHOP_CALCULATORS
    assert "Filament Length & Spool" not in C.WORKSHOP_CALCULATORS


def test_compaction_resistor_merged():
    spec = C.WORKSHOP_CALCULATORS["Resistor Code"]
    bands = spec["compute"](
        {"Direction": "Bands → value", "Band 1": "Red", "Band 2": "Red",
         "Multiplier band": "Brown", "Tolerance band": "Gold"},
        FMT)
    assert bands[0] == "220 Ω"
    assert "Resistor Finder" not in C.WORKSHOP_CALCULATORS
    # chart dispatch must not need a Direction key (legacy callers)
    chart = spec["chart"]({"Band 1": "Red", "Band 2": "Red",
                           "Multiplier band": "Brown",
                           "Tolerance band": "None"})
    assert chart["type"] == "resistor" and len(chart["bands"]) == 3


def test_compaction_trims_gone():
    assert "Steps" not in C.SPORT_CALCULATORS
    assert "Board Feet" not in C.WORKSHOP_CALCULATORS
    assert "Square Footage" not in C.WORKSHOP_CALCULATORS
    assert "Generator" not in C.DEV_CALCULATORS


def _gui_module():
    import importlib.machinery
    import importlib.util
    import os
    path = os.path.join(os.path.dirname(__file__), "..",
                        "converter_gui.pyw")
    loader = importlib.machinery.SourceFileLoader("unitbox_gui", path)
    spec = importlib.util.spec_from_loader("unitbox_gui", loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


def test_migration_remaps_keys_everywhere():
    gui = _gui_module()
    data = {
        "pins": ["Body:BMR", "Workshop:Resistor Finder", "Sport:Steps",
                 "Body:BMR & TDEE"],
        "pin_groups": {"Body:TDEE & Calories": "Health",
                       "Dev:Generator": "Misc"},
        "notes": {"Money:CAGR": "portfolio", "Money:ROI": "trades"},
        "inputs": {
            "Money:VAT": {"Amount (£)": "100", "Rate (%)": "20",
                          "Direction": "Add VAT (net → gross)"},
            "Money:CAGR": {"Start value (£)": "1000",
                           "End value (£)": "1500", "Years": "3"},
            "Workshop:Filament Length & Spool": {"Weight (g)": "250",
                                                 "Material": "PETG"},
            "Body:Weight Change": {"Start (kg)": "92",
                                   "Current (kg)": "88"},
            "Sport:Steps": {"Steps": "10000"},
        },
        "history": [
            {"mode": "Workshop", "item": "Resistor Finder",
             "result": "4.7 kΩ"},
            {"mode": "Sport", "item": "Steps", "result": "7.8 km"},
            {"mode": "Body", "item": "BMI", "result": "24.7"},
        ],
        "presets": {
            "vat check": {"mode": "Money", "item": "VAT",
                          "inputs": {"Amount (£)": "50"}},
            "steps pin": {"mode": "Sport", "item": "Steps",
                          "inputs": {}},
        },
        "last_mode": "Workshop", "last_item": "Board Feet",
    }
    out = gui.migrate_state_keys(data)
    assert out["pins"] == ["Body:BMR & TDEE", "Workshop:Resistor Code"]
    assert out["pin_groups"] == {"Body:BMR & TDEE": "Health"}
    # notes concatenate rather than overwrite
    assert "portfolio" in out["notes"]["Money:ROI & CAGR"]
    assert "trades" in out["notes"]["Money:ROI & CAGR"]
    vat = out["inputs"]["Money:Discount & VAT"]
    assert vat["Price (£)"] == "100" and "Amount (£)" not in vat
    cagr = out["inputs"]["Money:ROI & CAGR"]
    assert cagr == {"Amount invested (£)": "1000",
                    "Amount returned (£)": "1500",
                    "Years held (optional)": "3"}
    fil = out["inputs"]["Workshop:Filament & Spool"]
    assert fil["Filament used (g)"] == "250"
    traj = out["inputs"]["Body:Weight-Loss Trajectory"]
    assert traj["Mode"] == "Change between two weights"
    assert "Sport:Steps" not in out["inputs"]
    assert [h["item"] for h in out["history"]] == ["Resistor Code",
                                                   "BMI"]
    preset = out["presets"]["vat check"]
    assert preset["item"] == "Discount & VAT"
    assert preset["inputs"] == {"Price (£)": "50"}
    assert "steps pin" not in out["presets"]
    assert "last_item" not in out  # pointed at a trimmed tool


def test_migration_keeps_current_state_untouched():
    gui = _gui_module()
    data = {"pins": ["Body:BMI"],
            "inputs": {"Body:BMI": {"Weight (kg)": "80"}},
            "history": [{"mode": "Body", "item": "BMI",
                         "result": "24.7"}],
            "last_mode": "Body", "last_item": "BMI"}
    assert gui.migrate_state_keys(data) == data


# --- audit #5 regression tests (code/layout/UI pass) -------------------------

def test_roast_timer_put_in_wraps_past_midnight():
    # serve 01:00, cook 88 min + 15 rest: in at 23:17 the night
    # before — the pre-fix code mixed minutes with a seconds modulus
    # and printed "23:59:17"
    out = C.KITCHEN_CALCULATORS["Roast Timer"]["compute"](
        {"Cut": "Whole chicken", "Weight (kg)": 1.5,
         "Doneness": "Medium", "Serve at (HH:MM)": "01:00"}, FMT)
    assert out[2][3] == "23:17"


def test_discount_vat_remove_headline_is_the_net():
    out = C.MONEY_CALCULATORS["Discount & VAT"]["compute"](
        {"Price (£)": 120.0, "Discount (%)": None,
         "Second discount (%)": None, "Rate (%)": 20.0,
         "Direction": "Remove VAT (gross → net)"}, FMT)
    assert out[0] == "£100.00" and out[1] == "net"
    assert out[2] == ["£100.00", "£20.00", "£120.00"]


def test_pace_finish_time_uses_hours():
    out = C.SPORT_CALCULATORS["Pace"]["compute"](
        {"Distance (km)": 10.0, "Time (minutes)": 60.0,
         "Time (seconds)": 0.0}, FMT)
    # 6:00/km held over a marathon is 4:13:10 — the pre-fix _mmss
    # printed total minutes instead ("253:10")
    idx = C.SPORT_CALCULATORS["Pace"]["rows"].index("Marathon")
    assert out[2][idx] == "4:13:10"


def test_compound_chart_mirrors_compute_guards():
    chart = C.MONEY_CALCULATORS["Compound Interest"]["chart"]
    base = {"Starting amount (£)": 1000.0, "Monthly contribution (£)": 0.0,
            "Annual return (%)": 5.0, "Years": 5.0,
            "Pie weights (%)": None}
    bad = dict(base, **{"Inflation (%)": -100.0})
    assert chart(bad) is None          # used to ZeroDivisionError
    assert chart(dict(base, **{"Inflation (%)": 3.0})) is not None


def test_mortgage_overpay_unpayable_returns_none():
    # 150-year term at 0.1% with an overpayment entered: the
    # 1200-month simulation cap means no honest payoff figures —
    # the merged tool reports no result rather than a truncated
    # term (with no overpayment the same inputs are a plain
    # analytic mortgage and do produce a result)
    out = C.MONEY_CALCULATORS["Mortgage"]["compute"](
        {"Price (£)": 200000.0, "Deposit (£)": 20000.0,
         "Annual rate (%)": 0.1, "Years": 150.0,
         "Overpayment (£/month)": 200.0}, FMT)
    assert out is None
    plain = C.MONEY_CALCULATORS["Mortgage"]["compute"](
        {"Price (£)": 200000.0, "Deposit (£)": 20000.0,
         "Annual rate (%)": 0.1, "Years": 150.0,
         "Overpayment (£/month)": None}, FMT)
    assert plain is not None


def test_negative_dimension_guards():
    paint = C.WORKSHOP_CALCULATORS["Paint Calculator"]["compute"]
    assert paint({"Room length (m)": -4.0, "Room width (m)": 3.0,
                  "Ceiling height (m)": 2.4, "Coats": 2,
                  "Coverage (m² per litre)": None}, FMT) is None
    concrete = C.WORKSHOP_CALCULATORS["Concrete Calculator"]["compute"]
    assert concrete({"Length (m)": -2.0, "Width (m)": 3.0,
                     "Depth (cm)": 10.0}, FMT) is None
    battery = C.WORKSHOP_CALCULATORS["Battery Runtime"]["compute"]
    assert battery({"Capacity (mAh)": 5000.0, "Load (mA)": 1000.0,
                    "Efficiency (%)": -50.0, "Voltage (V)": -3.7},
                   FMT) is None
    elo = C.SPORT_CALCULATORS["Elo Rating"]["compute"]
    assert elo({"Your rating": 1500.0, "Opponent rating": 1e7,
                "Result": "Win", "K factor": "20"}, FMT) is None


def test_lmtd_area_input_is_used():
    spec = C.WORKSHOP_CALCULATORS["Heat Exchanger (LMTD & NTU)"]
    base = {"Flow arrangement": "Counter-flow", "Hot in (°C)": 600.0,
            "Hot out (°C)": 200.0, "Cold in (°C)": 100.0,
            "Cold out (°C)": 300.0, "Heat duty Q (kW)": None,
            "Overall U (W/m²·K)": 500.0, "Area A (m²)": 100.0}
    out = spec["compute"](base, FMT)
    idx = spec["rows"].index("Required UA")
    assert out[2][idx] == "50.00 kW/K"     # U x A, was "— (add Q)"
    idx = spec["rows"].index("Required area")
    assert out[2][idx] == "100.0 m²"


def test_scratchpad_variable_degree_and_kilonewton_conversions():
    lines = C.scratchpad_results("d = 12\nd mm in m")
    assert lines[1] == "0.012 metres"
    lines = C.scratchpad_results("100 °c in °f")
    assert lines[0] == "212 fahrenheit"
    lines = C.scratchpad_results("100 kn in n")
    assert lines[0] == "100,000 newtons"
    lines = C.scratchpad_results("20 knots in mph")
    assert lines[0].startswith("23.0156")


def test_migration_history_snapshots_are_remapped():
    gui = _gui_module()
    data = {"history": [
        {"mode": "Money", "item": "VAT", "result": "£60.00",
         "inputs": {"Amount (£)": "50", "Rate (%)": "20"}},
        {"mode": "Workshop", "item": "Resistor Finder",
         "result": "4.7 kΩ",
         "inputs": {"Value": "4700", "Tolerance": "±5%"}},
        {"mode": "Workshop", "item": "E-Steps Calibration",
         "result": "96.9",
         "inputs": {"Current E-steps": "93"}}]}
    out = gui.migrate_state_keys(data)
    vat, finder, esteps = out["history"]
    assert vat["item"] == "Discount & VAT"
    assert vat["inputs"] == {"Price (£)": "50", "Rate (%)": "20"}
    assert finder["item"] == "Resistor Code"
    assert finder["inputs"]["Direction"] == "Value → bands"
    # a surviving tool's history snapshot gets its field rename too
    assert esteps["inputs"] == {
        "Current E-steps / rotation_distance": "93"}


def test_migration_finder_marker_cannot_hijack_resistor_code():
    gui = _gui_module()
    data = {"inputs": {
        "Workshop:Resistor Code": {"Band 1": "Yellow",
                                   "Band 2": "Violet"},
        "Workshop:Resistor Finder": {"Value": "4700"}}}
    out = gui.migrate_state_keys(data)
    code = out["inputs"]["Workshop:Resistor Code"]
    assert "Direction" not in code
    assert code["Band 1"] == "Yellow"


def test_migration_esteps_snapshot_rename():
    gui = _gui_module()
    data = {"inputs": {"Workshop:E-Steps Calibration":
                       {"Current E-steps": "93",
                        "Requested (mm)": "100"}}}
    out = gui.migrate_state_keys(data)
    snap = out["inputs"]["Workshop:E-Steps Calibration"]
    assert snap == {"Current E-steps / rotation_distance": "93",
                    "Requested (mm)": "100"}


def test_cli_calc_uses_declared_defaults():
    import converter
    # every numeric field of the heat exchanger has a default, so a
    # bare call must compute (rc 0), not report "no result" (rc 2)
    assert converter.calc_command(
        ["Heat Exchanger (LMTD & NTU)"]) == 0


def test_cli_calc_base64_positional_is_not_a_field(capsys):
    import converter
    # "SGVsbG8=" contains "=" but names no field: it is the value,
    # not an assignment (the pre-fix CLI rejected it with
    # "No field called 'SGVsbG8'")
    assert converter.calc_command(
        ["Base64 / URL Codec", "Base64 decode", "SGVsbG8="]) == 0
    assert "Hello" in capsys.readouterr().out


# --- audit #5 consolidation (mortgage merge + rehousing) ---------------------

def test_merged_mortgage_plain_matches_pre_merge():
    # frozen pre-merge _mortgage output for these inputs — the
    # merged tool with no overpayment must reproduce it exactly,
    # with the five overpayment rows shown as "—"
    out = C.MONEY_CALCULATORS["Mortgage"]["compute"](
        {"Price (£)": 250000.0, "Deposit (£)": 25000.0,
         "Annual rate (%)": 4.5, "Years": 25.0,
         "Overpayment (£/month)": None}, FMT)
    assert out[0] == "£1,250.62" and out[1] == "per month"
    assert out[2][:5] == ["£225,000.00", "£1,250.62", "£375,186.92",
                          "£150,186.92", "10.0%"]
    assert out[2][5:] == ["—"] * 5
    assert out[3] == "Repayment mortgage, fixed rate for the " \
        "whole term."
    # an explicit zero overpayment is the plain mortgage too
    zero = C.MONEY_CALCULATORS["Mortgage"]["compute"](
        {"Price (£)": 250000.0, "Deposit (£)": 25000.0,
         "Annual rate (%)": 4.5, "Years": 25.0,
         "Overpayment (£/month)": 0.0}, FMT)
    assert zero == out


def test_merged_mortgage_overpay_matches_pre_merge():
    # frozen pre-merge _mortgage_overpay outputs for these inputs —
    # headline was the interest saved; in the merged tool the same
    # figures live in the overpayment rows, verbatim
    spec = C.MONEY_CALCULATORS["Mortgage"]
    out = spec["compute"](
        {"Price (£)": 250000.0, "Deposit (£)": 25000.0,
         "Annual rate (%)": 4.5, "Years": 25.0,
         "Overpayment (£/month)": 200.0}, FMT)
    rows = dict(zip(spec["rows"], out[2]))
    assert rows["New term (with overpay)"] == "19y 5m"
    assert rows["Time saved"] == "67 months"
    assert rows["Interest with overpay"] == "£112,729.32"
    assert rows["Interest saved"] == "£37,457.60"
    assert rows["Monthly outlay (with overpay)"] == "£1,450.62"
    assert out[3] == "Overpaying £200.00 a month clears it " \
        "5.6 years early"
    # the plain-mortgage half is untouched by the overpayment
    assert out[2][:5] == ["£225,000.00", "£1,250.62", "£375,186.92",
                          "£150,186.92", "10.0%"]
    # zero-rate edge: interest rows are £0.00 but the term still cuts
    out0 = spec["compute"](
        {"Price (£)": 300000.0, "Deposit (£)": 60000.0,
         "Annual rate (%)": 0.0, "Years": 20.0,
         "Overpayment (£/month)": 100.0}, FMT)
    rows0 = dict(zip(spec["rows"], out0[2]))
    assert rows0["New term (with overpay)"] == "18y 3m"
    assert rows0["Time saved"] == "21 months"
    assert rows0["Interest saved"] == "£0.00"
    assert rows0["Monthly outlay (with overpay)"] == "£1,100.00"


def test_consolidation_moves_and_count():
    assert "Mortgage Overpayment" not in C.MONEY_CALCULATORS
    assert "One-Rep Max" in C.SPORT_CALCULATORS
    assert "One-Rep Max" not in C.BODY_CALCULATORS
    assert "Base Converter" in C.DEV_CALCULATORS
    assert "Base Converter" not in C.MATHS_CALCULATORS
    assert "Percentage" in C.MATHS_CALCULATORS
    assert "Percentage" not in C.MONEY_CALCULATORS
    books = (C.BODY_CALCULATORS, C.MONEY_CALCULATORS,
             C.DATE_CALCULATORS, C.SPORT_CALCULATORS,
             C.KITCHEN_CALCULATORS, C.MATHS_CALCULATORS,
             C.WORKSHOP_CALCULATORS, C.DEV_CALCULATORS)
    # 106 calculators + 19 Engineering categories + the pair
    # converter = 125 items (was 126 before the mortgage merge)
    assert sum(len(b) for b in books) == 105


def test_selectors_sit_first():
    # direction/mode selectors lead their forms (audit #5 tidy) —
    # field order only; every label is unchanged, so saved inputs,
    # snapshots and quick-bar numeric positions are unaffected
    dv = C.MONEY_CALCULATORS["Discount & VAT"]["fields"]
    assert dv[0]["label"] == "Direction"
    assert [f["label"] for f in dv[1:]] == [
        "Price (£)", "Discount (%)", "Second discount (%)",
        "Rate (%)"]
    wt = C.BODY_CALCULATORS["Weight-Loss Trajectory"]["fields"]
    assert wt[0]["label"] == "Mode"
    rc = C.WORKSHOP_CALCULATORS["Resistor Code"]["fields"]
    assert rc[0]["label"] == "Direction"
    es = C.WORKSHOP_CALCULATORS["E-Steps Calibration"]["fields"]
    assert es[0]["label"] == "Firmware"


def test_migration_audit5_merge_and_moves():
    gui = _gui_module()
    data = {
        "pins": ["Money:Mortgage Overpayment", "Maths:Base Converter",
                 "Body:One-Rep Max", "Money:Percentage",
                 "Money:Mortgage"],
        "pin_groups": {"Money:Mortgage Overpayment": "Home"},
        "notes": {"Money:Mortgage Overpayment": "check ERCs"},
        "inputs": {
            "Money:Mortgage": {"Price (£)": "300000"},
            "Money:Mortgage Overpayment": {
                "Price (£)": "250000", "Deposit (£)": "25000",
                "Overpayment (£/month)": "200"},
            "Maths:Base Converter": {"Value": "FF",
                                     "From base": "Hexadecimal (16)"},
            "Body:One-Rep Max": {"Weight lifted (kg)": "100",
                                 "Reps": "5"},
            "Money:Percentage": {"Calculation": "What % of",
                                 "First value": "50",
                                 "Second value": "200"},
        },
        "history": [
            {"mode": "Money", "item": "Mortgage Overpayment",
             "result": "£37,457.60",
             "inputs": {"Overpayment (£/month)": "200"}},
            {"mode": "Body", "item": "One-Rep Max",
             "result": "116.7 kg"},
        ],
        "presets": {
            "house": {"mode": "Money", "item": "Mortgage Overpayment",
                      "inputs": {"Price (£)": "250000"}},
            "hex": {"mode": "Maths", "item": "Base Converter",
                    "inputs": {"Value": "FF"}},
        },
        "last_mode": "Maths", "last_item": "Base Converter",
    }
    out = gui.migrate_state_keys(data)
    assert out["pins"] == ["Money:Mortgage", "Dev:Base Converter",
                           "Sport:One-Rep Max", "Maths:Percentage"]
    assert out["pin_groups"] == {"Money:Mortgage": "Home"}
    assert out["notes"] == {"Money:Mortgage": "check ERCs"}
    # the surviving Mortgage snapshot wins its own fields; the
    # merged-in Overpayment snapshot fills the gaps, including the
    # Overpayment field itself
    assert out["inputs"]["Money:Mortgage"] == {
        "Price (£)": "300000", "Deposit (£)": "25000",
        "Overpayment (£/month)": "200"}
    assert out["inputs"]["Dev:Base Converter"] == {
        "Value": "FF", "From base": "Hexadecimal (16)"}
    assert out["inputs"]["Sport:One-Rep Max"] == {
        "Weight lifted (kg)": "100", "Reps": "5"}
    assert out["inputs"]["Maths:Percentage"]["First value"] == "50"
    hist = {(h["mode"], h["item"]) for h in out["history"]}
    assert hist == {("Money", "Mortgage"), ("Sport", "One-Rep Max")}
    over_hist = [h for h in out["history"]
                 if h["item"] == "Mortgage"][0]
    assert over_hist["inputs"] == {"Overpayment (£/month)": "200"}
    assert out["presets"]["house"]["item"] == "Mortgage"
    assert out["presets"]["hex"]["mode"] == "Dev"
    assert (out["last_mode"], out["last_item"]) == \
        ("Dev", "Base Converter")
