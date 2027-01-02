"""Form-style calculators for the Converter's Body and Money modes.

Picked from Omni Calculator's health and finance catalogues - the ones
relevant to training, weight loss and personal finance - and implemented
from the standard published formulas (Mifflin-St Jeor, US Navy body fat,
Devine ideal weight, Epley one-rep max, standard loan amortisation...).

Each calculator spec:
    fields: list of {"label", "type": "number"|"choice", "options",
                     "default", "optional"}
    rows:   breakdown row names (fixed per calculator)
    compute(values, fmt) -> (headline, unit, row_texts, note) or None
        values maps field label -> float (number) or str (choice);
        an optional blank number arrives as None.
        fmt(x) formats a plain number at the app's current precision;
        money(x) formats pounds.
"""


def money(x):
    return f"£{x:,.2f}"


def num(label, default="", optional=False):
    return {"label": label, "type": "number", "default": default, "optional": optional}


def choice(label, options, default=None):
    return {"label": label, "type": "choice", "options": options,
            "default": default or options[0], "optional": False}


# ---------------------------------------------------------------- Body mode

def _bmi(v, fmt):
    weight, height_cm = v["Weight (kg)"], v["Height (cm)"]
    if weight <= 0 or height_cm <= 0:
        return None
    h = height_cm / 100
    bmi = weight / (h * h)
    if bmi < 18.5:
        category = "Underweight"
    elif bmi < 25:
        category = "Healthy weight"
    elif bmi < 30:
        category = "Overweight"
    else:
        category = "Obese"
    rows = [category, f"{18.5 * h * h:.1f} kg", f"{24.9 * h * h:.1f} kg",
            f"{weight - 24.9 * h * h:+.1f} kg"]
    return f"{bmi:.1f}", "", rows, "BMI = weight / height² · healthy range 18.5–24.9"


def _bmr_tdee(v, fmt):
    # BMR and TDEE were separate tools until the compaction merge:
    # TDEE's inputs were BMR's plus activity, and its first row was
    # the BMR — one tool now shows both sets of rows
    sex, weight, height, age = v["Sex"], v["Weight (kg)"], v["Height (cm)"], v["Age"]
    if min(weight, height, age) <= 0:
        return None
    if sex == "Male":
        mifflin = 10 * weight + 6.25 * height - 5 * age + 5
        harris = 13.397 * weight + 4.799 * height - 5.677 * age + 88.362
    else:
        mifflin = 10 * weight + 6.25 * height - 5 * age - 161
        harris = 9.247 * weight + 3.098 * height - 4.330 * age + 447.593
    tdee = mifflin * ACTIVITY[v["Activity level"]]
    rows = [f"{mifflin:,.0f} kcal", f"{harris:,.0f} kcal",
            f"{mifflin * 7:,.0f} kcal", f"{mifflin / 24:,.0f} kcal",
            f"{tdee:,.0f} kcal", f"{tdee - 500:,.0f} kcal",
            f"{tdee - 1000:,.0f} kcal", f"{tdee + 500:,.0f} kcal"]
    return f"{tdee:,.0f}", "kcal / day", rows, \
        "Maintenance is the Mifflin-St Jeor BMR scaled by activity; " \
        "a 500 kcal deficit ≈ 0.5 kg lost per week"


ACTIVITY = {
    "Sedentary (desk job)": 1.2,
    "Lightly active": 1.375,
    "Moderately active": 1.55,
    "Very active": 1.725,
    "Athlete": 1.9,
}


def _body_fat(v, fmt):
    import math
    sex, height = v["Sex"], v["Height (cm)"]
    neck, waist = v["Neck (cm)"], v["Waist (cm)"]
    hip = v["Hip (cm) — women"] or 0
    weight = v["Weight (kg)"] or 0
    if min(height, neck, waist) <= 0 or waist <= neck:
        return None
    # the Hodgdon–Beckett density constants below are the centimetre
    # form of the US Navy equations — the fields are already in cm, so
    # they go in as they are (an earlier version converted to inches
    # first, which understated the result by ~6–23 points)
    if sex == "Male":
        denom = 1.0324 - 0.19077 * math.log10(waist - neck) \
            + 0.15456 * math.log10(height)
    else:
        if hip <= 0 or waist + hip <= neck:
            return None
        denom = 1.29579 - 0.35004 * math.log10(waist + hip - neck) \
            + 0.22100 * math.log10(height)
    if denom <= 0:
        return None
    bf = 495 / denom - 450
    if bf <= 0:
        return None
    if sex == "Male":
        category = ("Essential fat" if bf < 6 else "Athletic" if bf < 14 else
                    "Fitness" if bf < 18 else "Average" if bf < 25 else "Obese")
    else:
        category = ("Essential fat" if bf < 14 else "Athletic" if bf < 21 else
                    "Fitness" if bf < 25 else "Average" if bf < 32 else "Obese")
    rows = [category]
    if weight > 0:
        rows += [f"{weight * bf / 100:.1f} kg", f"{weight * (1 - bf / 100):.1f} kg"]
    else:
        rows += ["—", "—"]
    rows.append("US Navy circumference method")
    return f"{bf:.1f}", "% body fat", rows, "US Navy method — tape measurements at the navel and neck"


def _ideal_weight(v, fmt):
    sex, height_cm = v["Sex"], v["Height (cm)"]
    if height_cm <= 0:
        return None
    inches_over = height_cm / 2.54 - 60
    if sex == "Male":
        devine = 50 + 2.3 * inches_over
        robinson = 52 + 1.9 * inches_over
    else:
        devine = 45.5 + 2.3 * inches_over
        robinson = 49 + 1.7 * inches_over
    h = height_cm / 100
    rows = [f"{devine:.1f} kg", f"{robinson:.1f} kg",
            f"{18.5 * h * h:.1f} kg", f"{24.9 * h * h:.1f} kg"]
    note = "Devine formula, with the healthy BMI range for comparison"
    if inches_over < 0:
        note += " · below 5 ft both formulas extrapolate, treat as a rough guide"
    return f"{devine:.1f}", "kg", rows, note


SPLITS = {
    "Balanced (30/40/30)": (0.30, 0.40, 0.30),
    "High protein (40/30/30)": (0.40, 0.30, 0.30),
    "Low carb (35/25/40)": (0.35, 0.25, 0.40),
}


def _macros(v, fmt):
    calories = v["Daily calories (kcal)"]
    if calories <= 0:
        return None
    p, c, f = SPLITS[v["Split"]]
    protein_g, carbs_g, fat_g = calories * p / 4, calories * c / 4, calories * f / 9
    rows = [f"{protein_g:.0f} g", f"{carbs_g:.0f} g", f"{fat_g:.0f} g",
            f"{protein_g / 3:.0f} g"]
    return f"{protein_g:.0f}", "g protein / day", rows, \
        "Protein & carbs 4 kcal/g, fat 9 kcal/g · per-meal row assumes 3 meals"


PROTEIN_LEVELS = {
    "Maintain (1.2 g/kg)": 1.2,
    "Active (1.6 g/kg)": 1.6,
    "Build muscle (2.0 g/kg)": 2.0,
    "Lose fat, keep muscle (2.2 g/kg)": 2.2,
}


def _protein(v, fmt):
    weight = v["Weight (kg)"]
    if weight <= 0:
        return None
    grams = weight * PROTEIN_LEVELS[v["Goal"]]
    rows = [f"{grams:.0f} g", f"{grams / 3:.0f} g", f"{grams * 7:.0f} g"]
    return f"{grams:.0f}", "g / day", rows, "Daily protein target by body weight and goal"


def _water(v, fmt):
    weight, exercise = v["Weight (kg)"], v["Exercise (minutes)"] or 0
    if weight <= 0 or exercise < 0:
        return None
    base = weight * 0.035
    extra = exercise / 30 * 0.35
    total = base + extra
    rows = [f"{base:.2f} L", f"{extra:.2f} L", f"{total:.2f} L",
            f"{total / 0.25:.0f} glasses"]
    return f"{total:.2f}", "litres / day", rows, "35 ml per kg body weight, plus exercise top-up"


def _one_rep_max(v, fmt):
    weight, reps = v["Weight lifted (kg)"], v["Reps"]
    if weight <= 0 or reps <= 0 or reps >= 37:
        return None
    epley = weight * (1 + reps / 30)
    brzycki = weight * 36 / (37 - reps)
    rows = [f"{epley:.1f} kg", f"{brzycki:.1f} kg", f"{epley * 0.9:.1f} kg",
            f"{epley * 0.8:.1f} kg", f"{epley * 0.7:.1f} kg"]
    return f"{epley:.1f}", "kg", rows, "Epley formula · percentage rows are training loads"


def _mmss(seconds):
    seconds = int(round(seconds))
    if seconds >= 3600:
        return f"{seconds // 3600}:{(seconds % 3600) // 60:02d}:" \
               f"{seconds % 60:02d}"
    return f"{seconds // 60}:{seconds % 60:02d}"


def _pace(v, fmt):
    distance = v["Distance (km)"]
    minutes, seconds = v["Time (minutes)"], v["Time (seconds)"] or 0
    if distance <= 0 or minutes < 0:
        return None
    total = minutes * 60 + seconds
    if total <= 0:
        return None
    pace_km = total / distance
    rows = [_mmss(pace_km) + " /km", _mmss(pace_km * 1.60934) + " /mile",
            f"{distance / (total / 3600):.2f} km/h",
            _mmss(pace_km * 5), _mmss(pace_km * 10),
            _mmss(pace_km * 21.0975), _mmss(pace_km * 42.195)]
    return _mmss(pace_km), "per km", rows, "Finish-time rows hold this pace over each distance"


def _weight_change(v, fmt):
    start, current = v["Start weight (kg)"], v["Current weight (kg)"]
    if start <= 0 or current <= 0:
        return None
    change = start - current
    pct = change / start * 100
    rows = [f"{change:+.1f} kg", f"{pct:+.1f}%",
            f"{current:.1f} kg", f"{start:.1f} kg"]
    return f"{pct:+.1f}", "%", rows, "Positive means weight lost"


BODY_CALCULATORS = {
    "BMI": {
        "fields": [num("Weight (kg)"), num("Height (cm)")],
        "rows": ["Category", "Healthy minimum", "Healthy maximum", "Over healthy max"],
        "compute": _bmi,
    },
    "BMR & TDEE": {
        "fields": [choice("Sex", ["Male", "Female"]), num("Weight (kg)"),
                   num("Height (cm)"), num("Age"),
                   choice("Activity level", list(ACTIVITY), "Moderately active")],
        "rows": ["Mifflin-St Jeor", "Harris-Benedict", "Per week", "Per hour",
                 "Maintenance", "Lose ~0.5 kg/week", "Lose ~1 kg/week",
                 "Gain ~0.5 kg/week"],
        "compute": _bmr_tdee,
    },
    "Body Fat": {
        "fields": [choice("Sex", ["Male", "Female"]), num("Height (cm)"),
                   num("Neck (cm)"), num("Waist (cm)"),
                   num("Hip (cm) — women", optional=True),
                   num("Weight (kg)", optional=True)],
        "rows": ["Category", "Fat mass", "Lean mass", "Method"],
        "compute": _body_fat,
    },
    "Ideal Weight": {
        "fields": [choice("Sex", ["Male", "Female"]), num("Height (cm)")],
        "rows": ["Devine", "Robinson", "BMI healthy min", "BMI healthy max"],
        "compute": _ideal_weight,
    },
    "Macros": {
        "fields": [num("Daily calories (kcal)"),
                   choice("Split", list(SPLITS))],
        "rows": ["Protein", "Carbs", "Fat", "Protein per meal (×3)"],
        "compute": _macros,
    },
    "Protein": {
        "fields": [num("Weight (kg)"), choice("Goal", list(PROTEIN_LEVELS),
                                              "Active (1.6 g/kg)")],
        "rows": ["Per day", "Per meal (×3)", "Per week"],
        "compute": _protein,
    },
    "Water Intake": {
        "fields": [num("Weight (kg)"), num("Exercise (minutes)", optional=True)],
        "rows": ["Base need", "Exercise top-up", "Total", "250 ml glasses"],
        "compute": _water,
    },
    "One-Rep Max": {
        "fields": [num("Weight lifted (kg)"), num("Reps")],
        "rows": ["Epley", "Brzycki", "90% load", "80% load", "70% load"],
        "compute": _one_rep_max,
    },
    "Pace": {
        "fields": [num("Distance (km)"), num("Time (minutes)"),
                   num("Time (seconds)", optional=True)],
        "rows": ["Pace per km", "Pace per mile", "Speed", "5K finish",
                 "10K finish", "Half marathon", "Marathon"],
        "compute": _pace,
    },
}


# --------------------------------------------------------------- Money mode

def _compound(v, fmt):
    principal = v["Starting amount (£)"]
    monthly = v["Monthly contribution (£)"] or 0
    rate, years = v["Annual return (%)"], v["Years"]
    inflation = v.get("Inflation (%)")
    if principal < 0 or years <= 0 or rate <= -100:
        return None
    if inflation is not None and inflation <= -100:
        return None
    if any(isinstance(x, float) and not _math.isfinite(x)
           for x in (principal, monthly, rate, years, inflation)):
        return None
    i, n = rate / 100 / 12, int(years * 12)
    if i == 0:
        balance = principal + monthly * n
    else:
        balance = principal * (1 + i) ** n + monthly * (((1 + i) ** n - 1) / i)
    contributed = principal + monthly * n
    no_contrib = principal if i == 0 else principal * (1 + i) ** n
    if inflation is None:
        real = "— (add an inflation rate)"
        note = "Monthly compounding, contributions at month end"
    else:
        real = money(balance / (1 + inflation / 100) ** years)
        note = ("Monthly compounding, contributions at month end · "
                "real balance is in today's money")
    # ISA pie slices: an optional "60, 25, 15" splits the monthly
    # contribution and the end balance across holdings, weights
    # normalised — every slice is assumed to earn the same return
    pie_raw = v.get("Pie weights (%)")
    monthly_split = end_split = "—"
    if isinstance(pie_raw, str) and pie_raw.strip():
        try:
            weights = [float(p) for p in
                       pie_raw.replace(";", ",").split(",") if p.strip()]
        except ValueError:
            weights = []
        if weights and all(_math.isfinite(w) and w > 0 for w in weights):
            total_w = sum(weights)
            end_split = " · ".join(
                f"{w / total_w * 100:g}%: {money(balance * w / total_w)}"
                for w in weights)
            monthly_split = " · ".join(
                f"{w / total_w * 100:g}%: {money(monthly * w / total_w)}"
                for w in weights) if monthly > 0 else \
                "— (no monthly contribution)"
    rows = [money(balance), money(contributed), money(balance - contributed),
            money(no_contrib), real, monthly_split, end_split]
    return money(balance), "", rows, note


def _savings_goal(v, fmt):
    target = v["Target (£)"]
    current = v["Already saved (£)"] or 0
    rate, years = v["Annual return (%)"], v["Years"]
    if not target or not years or rate is None or target <= 0 or years <= 0:
        return None
    i, n = rate / 100 / 12, int(years * 12)
    if n <= 0 or rate <= -100:
        return None
    grown = current * (1 + i) ** n
    if i == 0:
        monthly = (target - grown) / n
    else:
        monthly = (target - grown) * i / ((1 + i) ** n - 1)
    if monthly < 0:
        monthly = 0.0
    rows = [money(monthly), money(monthly * n), money(current + monthly * n),
            money(target - current - monthly * n)]
    return money(monthly), "per month", rows, "What to set aside monthly to hit the target"


def _salary(v, fmt):
    hours = v["Hours per week"]
    if not hours or hours <= 0:
        return None
    if v["Convert"] == "Annual salary → hourly":
        amount = v["Annual salary (£)"]
        if not amount or amount <= 0:
            return None
        hourly = amount / (hours * 52)
        rows = [money(amount / 12), money(amount / 52), money(hourly),
                money(amount)]
        return money(hourly), "per hour", rows, "52 weeks a year"
    amount = v["Hourly rate (£)"]
    if not amount or amount <= 0:
        return None
    annual = amount * hours * 52
    rows = [money(annual / 12), money(annual / 52), money(amount), money(annual)]
    return money(annual), "per year", rows, "52 weeks a year"


def _percentage(v, fmt):
    mode = v["Calculation"]
    a, b = v["First value"], v["Second value"]
    if mode == "What % of":
        if b == 0:
            return None
        result = a / b * 100
        rows = [f"{result:.2f}%", fmt(a), fmt(b), fmt(b - a)]
        return f"{result:.2f}", "%", rows, "First value as a percentage of the second"
    if mode == "Percentage change":
        if a == 0:
            return None
        change = (b - a) / abs(a) * 100
        rows = [f"{change:+.2f}%", fmt(b - a), fmt(a), fmt(b)]
        return f"{change:+.2f}", "%", rows, "Change from the first value to the second"
    result = a / 100 * b
    rows = [fmt(result), fmt(b - result), f"{a:g}%", fmt(b)]
    return fmt(result), "", rows, "Percentage of a value"


def _tip(v, fmt):
    bill, tip_pct, people = v["Bill (£)"], v["Tip (%)"], v["People"]
    if bill is None or tip_pct is None or people is None \
            or bill <= 0 or people <= 0 or tip_pct < 0:
        return None
    tip = bill * tip_pct / 100
    total = bill + tip
    rows = [money(tip), money(total), money(total / people), money(tip / people)]
    return money(total / people), "per person", rows, "Bill split including the tip"


def _discount_vat(v, fmt):
    price = v["Price (£)"]
    discount = v["Discount (%)"] or 0
    second = v.get("Second discount (%)") or 0
    rate = v.get("Rate (%)")
    if rate is None:
        rate = 20.0
    if price is None or price <= 0 or rate <= -100 \
            or not (0 <= discount <= 100) \
            or not (0 <= second <= 100):
        return None
    if not discount and not second:
        # no discounts: this is the plain VAT calculator (it was its
        # own tool until the compaction merge) — net / VAT / gross at
        # any rate, either direction, exactly as it behaved before
        if v.get("Direction") == "Remove VAT (gross → net)":
            net = price / (1 + rate / 100)
            tax = price - net
            rows = [money(net), money(tax), money(net + tax)]
            return money(net), "net", rows, \
                f"VAT at {rate:g}%.", ["Net", "VAT amount", "Gross"]
        net, tax = price, price * rate / 100
        rows = [money(net), money(tax), money(net + tax)]
        return money(net + tax), "gross", rows, \
            f"VAT at {rate:g}%.", ["Net", "VAT amount", "Gross"]
    after_first = price * (1 - discount / 100)
    final = after_first * (1 - second / 100)
    effective = (1 - final / price) * 100
    rows = [money(after_first), money(final), f"{effective:.1f}%",
            money(price - final), money(final * (1 + rate / 100)),
            money(final / (1 + rate / 100)),
            money(final - final / (1 + rate / 100))]
    names = ["After 1st discount", "After 2nd discount",
             "Combined discount", "You save", f"Incl. {rate:g}% VAT",
             "Excl. VAT", "VAT amount"]
    return money(final), "", rows, \
        "Discounts stack in sequence (a 20% promo then 15% staff is " \
        "32% off, not 35%); VAT rows at the chosen rate, on the " \
        "final price", names


def _loan(v, fmt):
    amount, rate, years = v["Loan amount (£)"], v["Annual rate (%)"], v["Years"]
    if not amount or not years or rate is None or amount <= 0 or years <= 0:
        return None
    i, n = rate / 100 / 12, int(years * 12)
    if n <= 0 or rate <= -100:
        return None
    if i == 0:
        monthly = amount / n
    else:
        monthly = amount * i / (1 - (1 + i) ** -n)
    rows = [money(monthly), money(monthly * n), money(monthly * n - amount),
            f"{n} months"]
    return money(monthly), "per month", rows, "Fixed-rate repayment loan / mortgage maths"


def _roi_cagr(v, fmt):
    # ROI and CAGR were separate tools until the compaction merge:
    # same three inputs (in, out, years), and each one's headline was
    # already a row in the other — one tool now shows the union
    invested, returned = v["Amount invested (£)"], v["Amount returned (£)"]
    years = v["Years held (optional)"] or 0
    if invested is None or returned is None or invested <= 0:
        return None
    roi = (returned - invested) / invested * 100
    if years > 0 and returned > 0:
        annualised = f"{((returned / invested) ** (1 / years) - 1) * 100:+.2f}%"
    else:
        annualised = "—"
    rows = [f"{roi:+.2f}%", money(returned - invested), annualised,
            f"{returned / invested:.2f}×", money(returned)]
    return f"{roi:+.2f}", "%", rows, \
        "Return on investment; the annualised row is the CAGR — the " \
        "single yearly rate that turns the start value into the end " \
        "value (it needs the years held)"


def _pay_rise(v, fmt):
    current, rise = v["Current salary (£)"], v["Rise (%)"]
    if current <= 0:
        return None
    new = current * (1 + rise / 100)
    rows = [money(new), money(new - current), money(new / 12),
            money((new - current) / 12)]
    return money(new), "per year", rows, "Gross salary before and after the rise"


MONEY_CALCULATORS = {
    "Compound Interest": {
        "fields": [num("Starting amount (£)"), num("Monthly contribution (£)", optional=True),
                   num("Annual return (%)"), num("Years"),
                   num("Inflation (%)", optional=True),
                   {"label": "Pie weights (%)", "type": "text",
                    "default": "", "optional": True}],
        "rows": ["Final balance", "You put in", "Interest earned", "No contributions",
                 "Real balance (today's £)", "Monthly split (pie)",
                 "Projected end split (pie)"],
        "compute": _compound,
    },
    "Savings Goal": {
        "fields": [num("Target (£)"), num("Already saved (£)", optional=True),
                   num("Annual return (%)"), num("Years")],
        "rows": ["Save monthly", "Your contributions", "Starting + contributions",
                 "Interest covers"],
        "compute": _savings_goal,
    },
    "Salary Converter": {
        "fields": [choice("Convert", ["Annual salary → hourly", "Hourly → annual salary"]),
                   num("Annual salary (£)", optional=True),
                   num("Hourly rate (£)", optional=True),
                   num("Hours per week", "37.5")],
        "rows": ["Monthly", "Weekly", "Hourly", "Annual"],
        "compute": _salary,
    },
    "Percentage": {
        "fields": [choice("Calculation", ["% of a value", "What % of", "Percentage change"]),
                   num("First value"), num("Second value")],
        "rows": ["Result", "Detail", "First value", "Second value"],
        "compute": _percentage,
    },
    "Tip & Split": {
        "fields": [num("Bill (£)"), num("Tip (%)", "10"), num("People", "2")],
        "rows": ["Tip", "Total with tip", "Per person", "Tip per person"],
        "compute": _tip,
    },
    "Discount & VAT": {
        "fields": [choice("Direction", ["Add VAT (net → gross)",
                                        "Remove VAT (gross → net)"],
                          "Add VAT (net → gross)"),
                   num("Price (£)"), num("Discount (%)", optional=True),
                   num("Second discount (%)", optional=True),
                   num("Rate (%)", "20")],
        "rows": ["After 1st discount", "After 2nd discount",
                 "Combined discount", "You save", "Incl. 20% VAT",
                 "Excl. VAT", "VAT amount"],
        "compute": _discount_vat,
    },
    "Loan Payment": {
        "fields": [num("Loan amount (£)"), num("Annual rate (%)"), num("Years")],
        "rows": ["Monthly payment", "Total repaid", "Total interest", "Term"],
        "compute": _loan,
    },
    "ROI & CAGR": {
        "fields": [num("Amount invested (£)"), num("Amount returned (£)"),
                   num("Years held (optional)", optional=True)],
        "rows": ["ROI", "Profit", "Annualised (CAGR)", "Multiple",
                 "Returned"],
        "compute": _roi_cagr,
    },
    "Pay Rise": {
        "fields": [num("Current salary (£)"), num("Rise (%)")],
        "rows": ["New salary", "Annual increase", "New monthly", "Monthly increase"],
        "compute": _pay_rise,
    },
}


# ------------------------------------------- summaries and charts (Omni-style)
# "about": one or two plain sentences shown under the panel.
# "chart": fn(values) -> a chart spec the GUI draws when maximised:
#   gauge: coloured category bar with a marker at the value
#   line:  one or more series, optional dashed horizontal target line
#   bars:  labelled bars compared side by side

def _gauge(lo, hi, segments, value):
    return {"type": "gauge", "min": lo, "max": hi, "segments": segments,
            "value": value}


def _bmi_chart(v):
    weight, height_cm = v["Weight (kg)"], v["Height (cm)"]
    if not weight or not height_cm or weight <= 0 or height_cm <= 0:
        return None
    bmi = weight / (height_cm / 100) ** 2
    return _gauge(13, 42, [(18.5, "#7d3cff", "Underweight"),
                           (25, "#2eb5a6", "Healthy"),
                           (30, "#ffcc00", "Overweight"),
                           (42, "#ff453a", "Obese")], bmi)


def _body_fat_chart(v):
    result = _body_fat(v, None)
    if result is None:
        return None
    bf = float(result[0])
    if v["Sex"] == "Male":
        segments = [(6, "#7d3cff", "Essential"), (14, "#2eb5a6", "Athletic"),
                    (18, "#64d2ff", "Fitness"), (25, "#ffcc00", "Average"),
                    (42, "#ff453a", "Obese")]
    else:
        segments = [(14, "#7d3cff", "Essential"), (21, "#2eb5a6", "Athletic"),
                    (25, "#64d2ff", "Fitness"), (32, "#ffcc00", "Average"),
                    (45, "#ff453a", "Obese")]
    return _gauge(segments[0][0] - 4, segments[-1][0], segments, bf)


def _ideal_weight_chart(v):
    height_cm = v["Height (cm)"]
    if not height_cm or height_cm <= 0:
        return None
    h = height_cm / 100
    devine = float(_ideal_weight(v, None)[0])
    lo, hi = 18.5 * h * h, 24.9 * h * h
    span_lo, span_hi = lo * 0.8, hi * 1.25
    return _gauge(span_lo, span_hi,
                  [(lo, "#636366", "Below healthy"), (hi, "#2eb5a6", "Healthy BMI range"),
                   (span_hi, "#636366", "Above healthy")], devine)


def _tdee_chart(v):
    sex, weight, height, age = v["Sex"], v["Weight (kg)"], v["Height (cm)"], v["Age"]
    if min(weight or 0, height or 0, age or 0) <= 0:
        return None
    bmr = 10 * weight + 6.25 * height - 5 * age + (5 if sex == "Male" else -161)
    tdee = bmr * ACTIVITY[v["Activity level"]]
    return {"type": "bars", "unit": " kcal",
            "items": [("BMR", bmr, "#636366"), ("Maintenance", tdee, "accent"),
                      ("Lose 0.5 kg/wk", tdee - 500, "#2eb5a6"),
                      ("Lose 1 kg/wk", tdee - 1000, "#ffcc00"),
                      ("Gain 0.5 kg/wk", tdee + 500, "#ff9f0a")]}


def _macros_chart(v):
    calories = v["Daily calories (kcal)"]
    if not calories or calories <= 0:
        return None
    p, c, f = SPLITS[v["Split"]]
    return {"type": "bars", "unit": " kcal",
            "items": [("Protein", calories * p, "#ff453a"),
                      ("Carbs", calories * c, "#ffcc00"),
                      ("Fat", calories * f, "#64d2ff")]}


def _one_rep_max_chart(v):
    weight, reps = v["Weight lifted (kg)"], v["Reps"]
    if not weight or not reps or weight <= 0 or reps <= 0 or reps >= 37:
        return None
    max1 = weight * (1 + reps / 30)
    return {"type": "bars", "unit": " kg",
            "items": [("100%", max1, "accent"), ("90%", max1 * 0.9, "#64d2ff"),
                      ("80%", max1 * 0.8, "#64d2ff"), ("70%", max1 * 0.7, "#64d2ff"),
                      ("60%", max1 * 0.6, "#64d2ff")]}


def _pace_chart(v):
    distance = v["Distance (km)"]
    minutes, seconds = v["Time (minutes)"], v["Time (seconds)"] or 0
    if not distance or distance <= 0 or (minutes or 0) < 0 or ((minutes or 0) == 0 and seconds == 0):
        return None
    pace = ((minutes or 0) * 60 + seconds) / distance
    return {"type": "bars", "unit": "",
            "items": [("5K", pace * 5, "accent"), ("10K", pace * 10, "#64d2ff"),
                      ("Half", pace * 21.0975, "#64d2ff"),
                      ("Marathon", pace * 42.195, "#64d2ff")],
            "format": "time"}


def _compound_chart(v):
    principal = v["Starting amount (£)"]
    monthly = v["Monthly contribution (£)"] or 0
    rate, years = v["Annual return (%)"], v["Years"]
    if principal is None or years is None or rate is None or years <= 0 or years > 100:
        return None
    # mirror _compound's guards, or the chart can draw (or divide by
    # zero at inflation == -100) for inputs the compute rejected
    inflation_peek = v.get("Inflation (%)")
    if principal < 0 or rate <= -100 or \
            (inflation_peek is not None and inflation_peek <= -100):
        return None
    i = rate / 100 / 12
    inflation = v.get("Inflation (%)")
    balance_pts, contrib_pts, real_pts = [], [], []
    total_months = int(years * 12)
    months = list(range(0, total_months + 1, 6))
    if months[-1] != total_months:
        months.append(total_months)  # never drop the final point
    for month in months:
        if i == 0:
            balance = principal + monthly * month
        else:
            balance = principal * (1 + i) ** month + monthly * (((1 + i) ** month - 1) / i)
        balance_pts.append((month / 12, balance))
        contrib_pts.append((month / 12, principal + monthly * month))
        if inflation:
            real_pts.append((month / 12,
                             balance / (1 + inflation / 100) ** (month / 12)))
    series = [{"points": balance_pts, "color": "accent", "label": "Balance"},
              {"points": contrib_pts, "color": "#636366", "label": "You put in"}]
    if real_pts:
        series.append({"points": real_pts, "color": "#64d2ff",
                       "label": "Real balance", "dashed": True})
    return {"type": "line", "y_format": "money", "x_unit": "years",
            "series": series}


def _savings_goal_chart(v):
    target = v["Target (£)"]
    current = v["Already saved (£)"] or 0
    rate, years = v["Annual return (%)"], v["Years"]
    if not target or years is None or rate is None or years <= 0 or years > 100:
        return None
    result = _savings_goal(v, None)
    if result is None:
        return None
    monthly = float(result[0].replace("£", "").replace(",", ""))
    i = rate / 100 / 12
    points = []
    total_months = int(years * 12)
    months = list(range(0, total_months + 1, 3))
    if months[-1] != total_months:
        months.append(total_months)  # never drop the final point
    for month in months:
        if i == 0:
            balance = current + monthly * month
        else:
            balance = current * (1 + i) ** month + monthly * (((1 + i) ** month - 1) / i)
        points.append((month / 12, balance))
    return {"type": "line", "y_format": "money", "x_unit": "years",
            "hline": (target, "Target"),
            "series": [{"points": points, "color": "accent", "label": "Savings"}]}


def _roi_chart(v):
    invested, returned = v["Amount invested (£)"], v["Amount returned (£)"]
    if not invested or returned is None or invested <= 0:
        return None
    return {"type": "bars", "unit": "", "format": "money",
            "items": [("Invested", invested, "#636366"),
                      ("Returned", returned, "accent")]}


def _pay_rise_chart(v):
    current, rise = v["Current salary (£)"], v["Rise (%)"]
    if not current or rise is None or current <= 0:
        return None
    return {"type": "bars", "unit": "", "format": "money",
            "items": [("Now", current, "#636366"),
                      ("After rise", current * (1 + rise / 100), "accent")]}


def _roi_cagr_chart(v):
    # with years held, the old CAGR growth curve; without, the old
    # ROI invested-vs-returned bars — both charts survive the merge
    invested, returned = v["Amount invested (£)"], v["Amount returned (£)"]
    years = v.get("Years held (optional)") or 0
    if invested and returned and invested > 0 and returned > 0 \
            and 0 < years <= 100:
        rate = (returned / invested) ** (1 / years) - 1
        points = [(y, invested * (1 + rate) ** y) for y in
                  [i * years / 20 for i in range(21)]]
        return {"type": "line", "y_format": "money",
                "series": [{"points": points, "color": "accent",
                            "label": "Value"}]}
    return _roi_chart(v)


# wired here, after the chart functions exist (the spec dicts above are
# built before these functions are defined)
MONEY_CALCULATORS["ROI & CAGR"]["chart"] = _roi_cagr_chart
MONEY_CALCULATORS["Pay Rise"]["chart"] = _pay_rise_chart


BODY_ABOUT = {
    "BMI": "Body mass index — your weight relative to your height. A rough "
           "screening number: it overstates fatness in muscular builds, which "
           "is why the body fat calculator exists too.",
    "BMR & TDEE": "Basal metabolic rate — the calories you'd burn in a day "
                  "at complete rest — and total daily energy expenditure, "
                  "that BMR scaled by activity. Eat at maintenance to hold "
                  "weight; the rows show the usual deficit and surplus "
                  "targets.",
    "Body Fat": "Estimates body fat percentage from tape measurements using "
                "the US Navy circumference method — no scales or calipers "
                "needed. Measure the waist at the navel, neck under the jaw.",
    "Ideal Weight": "The classic Devine formula's healthy weight for your "
                    "height, with the BMI healthy range alongside for a "
                    "second opinion.",
    "Macros": "Splits a daily calorie target into protein, carbs and fat "
              "grams for a chosen ratio.",
    "Protein": "How much protein to eat per day for your goal. The single "
               "most useful number when losing weight — it protects muscle "
               "while the fat comes off.",
    "Water Intake": "A daily water target from body weight, topped up for "
                    "exercise. Roughly 35 ml per kilo, plus about a third of "
                    "a litre per half hour of training.",
    "One-Rep Max": "Estimates the most you could lift once, from a set you "
                   "actually did. The percentage rows are the training loads "
                   "programmes are written in.",
    "Pace": "Running pace from a distance and time, with the finish times "
            "that pace would give you over the standard race distances.",
}

MONEY_ABOUT = {
    "Compound Interest": "What a lump sum plus monthly contributions grows "
                         "into. The gap between the two lines on the chart is "
                         "the interest doing the work.",
    "Savings Goal": "Works backwards from a target: given what you already "
                    "have and the return you expect, the monthly amount that "
                    "gets you there in time.",
    "Salary Converter": "Annual salary into hourly pay and back — the quick "
                        "way to compare a £35k graduate scheme against an "
                        "hourly rate.",
    "Percentage": "Three everyday percentage jobs: a percentage of a value, "
                  "one value as a percentage of another, and percentage change.",
    "Tip & Split": "Adds a tip to a bill and splits the total fairly between "
                   "everyone at the table.",
    "Discount & VAT": "Price after a percentage discount, plus the VAT "
                      "picture at any rate — what it costs with VAT added "
                      "and the VAT hiding inside a VAT-inclusive price. "
                      "Leave the discounts blank and it's the plain VAT "
                      "calculator: net, VAT and gross, either direction.",
    "Loan Payment": "The fixed monthly payment on a loan or mortgage, and "
                    "what the borrowing really costs once interest is counted.",
    "ROI & CAGR": "Return on investment — profit as a percentage of what "
                  "you put in. Add the years held and it also gives the "
                  "annualised (CAGR) rate: the single yearly rate that "
                  "turns the start value into the end value, and the "
                  "honest way to describe a portfolio's performance.",
    "Pay Rise": "What a percentage pay rise is actually worth — new salary, "
                "and the monthly difference that lands in your account "
                "(before tax).",
}

for _name, _text in BODY_ABOUT.items():
    BODY_CALCULATORS[_name]["about"] = _text
for _name, _text in MONEY_ABOUT.items():
    MONEY_CALCULATORS[_name]["about"] = _text

BODY_CALCULATORS["BMI"]["chart"] = _bmi_chart
BODY_CALCULATORS["BMR & TDEE"]["chart"] = _tdee_chart
BODY_CALCULATORS["Body Fat"]["chart"] = _body_fat_chart
BODY_CALCULATORS["Ideal Weight"]["chart"] = _ideal_weight_chart
BODY_CALCULATORS["Macros"]["chart"] = _macros_chart
BODY_CALCULATORS["One-Rep Max"]["chart"] = _one_rep_max_chart
BODY_CALCULATORS["Pace"]["chart"] = _pace_chart
MONEY_CALCULATORS["Compound Interest"]["chart"] = _compound_chart
MONEY_CALCULATORS["Savings Goal"]["chart"] = _savings_goal_chart


# ------------------------------------------------------------ more Omni picks
# Sport, Kitchen, Maths and Workshop modes, plus two Money additions.
# Pace moves from Body to Sport, where it belongs.

def text(label, default="", optional=False):
    return {"label": label, "type": "text", "default": default, "optional": optional}


# --- Sport ---

def _race_predictor(v, fmt):
    distance = v["Known distance (km)"]
    minutes, seconds = v["Known time (minutes)"], v["Known time (seconds)"] or 0
    if not distance or distance <= 0 or (minutes or 0) <= 0 and seconds <= 0:
        return None
    known = (minutes or 0) * 60 + seconds
    if known <= 0:
        return None

    def predict(d):
        return known * (d / distance) ** 1.06

    def hms(s):
        s = int(round(s))
        return f"{s // 3600}:{(s % 3600) // 60:02d}:{s % 60:02d}" if s >= 3600 \
            else f"{s // 60}:{s % 60:02d}"

    rows = [hms(predict(5)), hms(predict(10)), hms(predict(21.0975)),
            hms(predict(42.195))]
    custom = v["Custom distance (km)"] or 0
    rows.append(hms(predict(custom)) if custom > 0 else "—")
    return hms(predict(10)), "over 10K", rows, \
        "Riegel formula — predictions assume equal training and conditions"


def _vo2_max(v, fmt):
    import math
    distance = v["Distance (km)"]
    minutes, seconds = v["Time (minutes)"], v["Time (seconds)"] or 0
    if not distance or distance <= 0:
        return None
    total_min = (minutes or 0) + seconds / 60
    if total_min <= 0:
        return None
    velocity = distance * 1000 / total_min  # metres per minute
    vo2 = -4.6 + 0.182258 * velocity + 0.000104 * velocity ** 2
    pct = 0.8 + 0.1894393 * math.exp(-0.012778 * total_min) \
        + 0.2989558 * math.exp(-0.1932605 * total_min)
    vo2max = vo2 / pct
    band = ("Excellent" if vo2max >= 52 else "Good" if vo2max >= 42 else
            "Fair" if vo2max >= 35 else "Low")
    rows = [f"{vo2max:.1f}", band, f"{velocity / 1000 * 60:.1f} km/h",
            f"{total_min / distance:.2f} min/km"]
    return f"{vo2max:.1f}", "ml/kg/min", rows, "Daniels & Gilbert formula, from a race effort"


def _hr_zones(v, fmt):
    age, resting = v["Age"], v["Resting heart rate"]
    if not age or age <= 0 or resting is None:
        return None
    max_hr = 220 - age
    tanaka = 208 - 0.7 * age
    hrr = max_hr - resting
    if hrr <= 0:
        return None

    def zone(lo, hi):
        return f"{resting + hrr * lo:.0f}–{resting + hrr * hi:.0f} bpm"

    rows = [f"{max_hr:.0f} bpm", f"{tanaka:.0f} bpm", zone(0.5, 0.6),
            zone(0.6, 0.7), zone(0.7, 0.8), zone(0.8, 0.9), zone(0.9, 1.0)]
    return f"{max_hr:.0f}", "bpm max", rows, "Karvonen method — zones from heart rate reserve"


ACTIVITIES = {
    "Running": 9.8, "American football": 8.0, "Football (soccer)": 7.0,
    "Weight lifting": 5.0, "Cycling": 7.5, "Swimming": 8.3,
    "Rowing": 7.0, "Walking": 3.5, "Rugby": 10.0,
}


def _calories_burned(v, fmt):
    weight, minutes = v["Weight (kg)"], v["Minutes"]
    if not weight or not minutes or weight <= 0 or minutes <= 0:
        return None
    met = ACTIVITIES[v["Activity"]]
    kcal = met * weight * minutes / 60
    rows = [f"{kcal:,.0f} kcal", f"{met * weight:,.0f} kcal",
            f"{kcal / minutes:.1f} kcal", f"{kcal / 7.7:.0f} g"]
    return f"{kcal:,.0f}", "kcal", rows, "MET values from the Compendium of Physical Activities"


def _calories_burned_chart(v):
    weight, minutes = v["Weight (kg)"], v["Minutes"]
    if not weight or not minutes or weight <= 0 or minutes <= 0:
        return None
    items = [(name, met * weight * minutes / 60,
              "accent" if name == v["Activity"] else "#636366")
             for name, met in ACTIVITIES.items()]
    return {"type": "bars", "unit": " kcal", "items": items}


def _elo(v, fmt):
    mine, theirs = v["Your rating"], v["Opponent rating"]
    if mine is None or theirs is None:
        return None
    try:
        expected = 1 / (1 + 10 ** ((theirs - mine) / 400))
    except OverflowError:
        return None
    score = {"Win": 1.0, "Draw": 0.5, "Loss": 0.0}[v["Result"]]
    k = float(v["K factor"])
    new = mine + k * (score - expected)
    rows = [f"{expected:.2f}", f"{new - mine:+.0f}", f"{new:.0f}",
            f"{(1 - expected):.2f}"]
    return f"{new:.0f}", "", rows, "Elo expected score and rating change"


def _passer_rating(v, fmt):
    att, comp = v["Attempts"], v["Completions"]
    yards, tds, ints = v["Yards"], v["Touchdowns"], v["Interceptions"]
    if not att or att <= 0 or comp is None or yards is None or tds is None or ints is None:
        return None
    if min(comp, yards, tds, ints) < 0 or comp > att:
        return None

    def clamp(x):
        return min(max(x, 0), 2.375)

    a = clamp((comp / att - 0.3) * 5)
    b = clamp((yards / att - 3) * 0.25)
    c = clamp(tds / att * 20)
    d = clamp(2.375 - (ints / att * 25))
    rating = (a + b + c + d) / 6 * 100
    rows = [f"{rating:.1f}", f"{comp / att * 100:.1f}%", f"{yards / att:.1f}",
            "Perfect game" if rating > 158.29 else "—"]
    return f"{rating:.1f}", "", rows, "NFL passer rating — 158.3 is a perfect game"


SPORT_CALCULATORS = {
    "Race Predictor": {
        "fields": [num("Known distance (km)"), num("Known time (minutes)"),
                   num("Known time (seconds)", optional=True),
                   num("Custom distance (km)", optional=True)],
        "rows": ["5K", "10K", "Half marathon", "Marathon", "Custom"],
        "compute": _race_predictor,
        "about": "Predicts your time at other distances from one real race "
                 "result, using the Riegel formula — the standard endurance "
                 "scaling used by race calculators.",
    },
    "VO2 Max": {
        "fields": [num("Distance (km)"), num("Time (minutes)"),
                   num("Time (seconds)", optional=True)],
        "rows": ["VO2 max", "Band", "Speed", "Pace"],
        "compute": _vo2_max,
        "about": "Estimates aerobic capacity from a race performance with the "
                 "Daniels & Gilbert formula — no lab test or heart rate data "
                 "needed.",
    },
    "Heart Rate Zones": {
        "fields": [num("Age"), num("Resting heart rate")],
        "rows": ["Max HR (220 − age)", "Max HR (Tanaka)", "Zone 1 · recovery",
                 "Zone 2 · endurance", "Zone 3 · tempo", "Zone 4 · threshold",
                 "Zone 5 · max"],
        "compute": _hr_zones,
        "about": "Training zones from your heart rate reserve (Karvonen "
                 "method) — resting heart rate makes the zones personal "
                 "rather than age-only guesses.",
    },
    "Calories Burned": {
        "fields": [choice("Activity", list(ACTIVITIES), "American football"),
                   num("Weight (kg)"), num("Minutes")],
        "rows": ["Total", "Per hour", "Per minute", "Fat equivalent"],
        "compute": _calories_burned,
        "chart": _calories_burned_chart,
        "about": "Energy used in an activity from its MET value — the chart "
                 "compares the same session across every activity.",
    },
    "Elo Rating": {
        "fields": [num("Your rating"), num("Opponent rating"),
                   choice("Result", ["Win", "Draw", "Loss"]),
                   choice("K factor", ["10", "20", "40"], "20")],
        "rows": ["Expected score", "Change", "New rating", "Opponent expected"],
        "compute": _elo,
        "about": "Chess ratings maths: your expected score against an "
                 "opponent and what a win, draw or loss does to your rating.",
    },
    "Passer Rating": {
        "fields": [num("Attempts"), num("Completions"), num("Yards"),
                   num("Touchdowns"), num("Interceptions")],
        "rows": ["Rating", "Completion %", "Yards per attempt", "Perfect?"],
        "compute": _passer_rating,
        "about": "The NFL's quarterback rating from the box score — four "
                 "clamped components averaged into the famous 158.3 scale.",
    },
}
SPORT_CALCULATORS["Pace"] = BODY_CALCULATORS.pop("Pace")
SPORT_CALCULATORS["Pace"]["about"] = (
    "Running pace from a distance and time, with the finish times that pace "
    "would give you over the standard race distances.")
# One-Rep Max is a gym tool, not a body-metrics one — it lives in
# Sport next to Plate Loader (audit #5 tidy; state keys remap on load)
SPORT_CALCULATORS["One-Rep Max"] = BODY_CALCULATORS.pop("One-Rep Max")


# --- Kitchen ---

INGREDIENTS = {  # grams per US cup, Omni's grams-to-cups table
    "Water": 236.59, "Flour": 141.60, "Milk": 243.08, "Sugar": 199.42,
    "Salt": 287.20, "Rice (raw)": 200.60, "Oats": 96.76, "Butter": 227.0,
    "Honey": 340.0, "Olive oil": 216.0,
    "Brown sugar (packed)": 220.0, "Icing sugar": 120.0,
    "Cocoa powder": 100.0, "Double cream": 240.0, "Yoghurt": 245.0,
    "Instant yeast": 150.0,
}


def _grams_cups(v, fmt):
    per_cup = INGREDIENTS[v["Ingredient"]]
    amount = v["Amount"]
    if amount is None or amount <= 0:
        return None
    if v["Direction"] == "Grams → cups":
        grams, cups = amount, amount / per_cup
        headline, unit = f"{cups:.2f}", "cups"
    else:
        cups, grams = amount, amount * per_cup
        headline, unit = f"{grams:.0f}", "grams"
    rows = [f"{cups:.2f}", f"{cups * 16:.1f}", f"{cups * 48:.0f}",
            f"{grams:.0f} g", f"{per_cup:.0f} g"]
    return headline, unit, rows, "US cup (236.59 ml); ingredient densities from Omni's table"


# the standard published gas-mark table (°C) — both directions use it,
# so a gas mark always converts to itself (the old code used one formula
# forward and a different one back, landing half a mark out)
GAS_MARK_TABLE = [(0.5, 120), (1, 140), (2, 150), (3, 170), (4, 180),
                  (5, 190), (6, 200), (7, 220), (8, 230), (9, 240)]


def _gas_to_celsius(mark):
    if mark <= GAS_MARK_TABLE[0][0]:
        return GAS_MARK_TABLE[0][1] - (GAS_MARK_TABLE[0][0] - mark) * 20
    for (m0, c0), (m1, c1) in zip(GAS_MARK_TABLE, GAS_MARK_TABLE[1:]):
        if mark <= m1:
            return c0 + (mark - m0) * (c1 - c0) / (m1 - m0)
    last_mark, last_c = GAS_MARK_TABLE[-1]
    return last_c + (mark - last_mark) * 20


def _celsius_to_gas(celsius):
    best_mark, best_gap = None, None
    for mark, temp in GAS_MARK_TABLE:
        gap = abs(temp - celsius)
        if best_gap is None or gap < best_gap:
            best_mark, best_gap = mark, gap
    return best_mark


def _oven_temp(v, fmt):
    value = v["Temperature"]
    if value is None:
        return None
    source = v["Given in"]
    if source == "Celsius (°C)":
        celsius = value
    elif source == "Fahrenheit (°F)":
        celsius = (value - 32) * 5 / 9
    else:
        if not 0.5 <= value <= 10:
            return None
        celsius = _gas_to_celsius(value)
    fahrenheit = celsius * 9 / 5 + 32
    gas = _celsius_to_gas(celsius)
    gas_text = f"Gas Mark {gas:g}" if gas is not None else "—"
    rows = [f"{celsius:.0f} °C", f"{fahrenheit:.0f} °F", gas_text,
            f"{celsius - 20:.0f} °C"]
    return f"{celsius:.0f}", "°C", rows, "Fan ovens run about 20 °C below conventional settings"


def _recipe_scaler(v, fmt):
    import re as _re
    from fractions import Fraction
    raw = v["Ingredients"]
    scale_by = v.get("Scale by") or "Multiplier"
    factor_raw = v.get("Multiply by")
    if scale_by == "Multiplier":
        if not raw or not factor_raw or factor_raw <= 0:
            return None
        factor_value = factor_raw
    else:
        # pan scaling: the factor is the ratio of pan areas — squared
        # for round pans, length × width for rectangular ones
        def pan_area(text_value):
            if not text_value:
                return None
            parts = [p for p in _re.split(r"[xX×]", text_value)
                     if p.strip()]
            try:
                dims = [float(p) for p in parts]
            except ValueError:
                return None
            if scale_by.startswith("Round"):
                if len(dims) != 1 or dims[0] <= 0:
                    return None
                return dims[0] ** 2
            if len(dims) != 2 or min(dims) <= 0:
                return None
            return dims[0] * dims[1]

        from_area = pan_area(v.get("From pan size"))
        to_area = pan_area(v.get("To pan size"))
        if not raw or not from_area or not to_area:
            return None
        factor_value = to_area / from_area
    factor = Fraction(factor_value).limit_denominator(1000)
    qty_re = _re.compile(
        r"^\s*(\d+\s+\d+/\d+|\d+/\d+|\d+(?:\.\d+)?)\s*(.*)$")

    def parse_qty(text):
        if " " in text and "/" in text:
            whole, frac = text.split(None, 1)
            return Fraction(whole) + Fraction(frac)
        return Fraction(text)

    def fmt_qty(qty):
        if qty.denominator > 16:
            return f"{float(qty):.2f}".rstrip("0").rstrip(".")
        if qty.denominator == 1:
            return str(qty.numerator)
        whole, rem = divmod(qty.numerator, qty.denominator)
        if whole and rem:
            return f"{whole} {rem}/{qty.denominator}"
        return f"{qty.numerator}/{qty.denominator}"

    names, rows = [], []
    lines = [line for line in raw.splitlines() if line.strip()]
    for line in lines[:12]:
        match = qty_re.match(line)
        if not match:
            names.append("Note")
            rows.append(line.strip())
            continue
        try:
            qty = parse_qty(match.group(1)) * factor
        except (ValueError, ZeroDivisionError):
            names.append("Note")
            rows.append(line.strip())
            continue
        rest = match.group(2).strip()
        parts = rest.split(None, 1)
        if len(parts) == 2 and len(parts[0]) <= 4 and parts[0].isalpha():
            unit, name = parts
            rows.append(f"{fmt_qty(qty)} {unit}")
            names.append(name)
        else:
            rows.append(fmt_qty(qty))
            names.append(rest or "Ingredient")
    if not rows:
        return None
    note = f"Every quantity × {float(factor):g} — units and wording kept as written"
    if scale_by != "Multiplier":
        note = (f"Pan areas scale the recipe × {float(factor):g} — "
                "units and wording kept as written")
    if len(lines) > 12:
        note += " · first 12 lines only"
    return f"×{float(factor):g}", "scale", rows, note, names


def _rice_pasta(v, fmt):
    dry = v["Dry weight (g)"]
    if not dry or dry <= 0:
        return None
    if v["Food"] == "Rice":
        cooked = dry * 2.9
        rows = [f"{cooked:.0f} g", f"{dry * 1.5:.0f} g water", f"{dry / 75:.1f}",
                "Rinse first; rest 10 min off the heat"]
    else:
        cooked = dry * 2.3
        rows = [f"{cooked:.0f} g", "Plenty — well-salted, rolling boil",
                f"{dry / 100:.1f}", "About 10–12 min for dried pasta"]
    return f"{cooked:.0f}", "g cooked", rows, "Typical absorption — brands vary a little"


KITCHEN_CALCULATORS = {
    "Grams to Cups": {
        "fields": [choice("Ingredient", list(INGREDIENTS)),
                   choice("Direction", ["Grams → cups", "Cups → grams"]),
                   num("Amount")],
        "rows": ["Cups", "Tablespoons", "Teaspoons", "Grams", "Grams per cup"],
        "compute": _grams_cups,
        "about": "Weight to volume for common ingredients — a cup of flour "
                 "weighs far less than a cup of sugar, so this goes by each "
                 "ingredient's density (Omni's table).",
    },
    "Oven Temperature": {
        "fields": [choice("Given in", ["Celsius (°C)", "Fahrenheit (°F)", "Gas Mark"]),
                   num("Temperature")],
        "rows": ["Celsius", "Fahrenheit", "Gas Mark", "Fan oven"],
        "compute": _oven_temp,
        "about": "Converts between Celsius, Fahrenheit and Gas Mark — the "
                 "three dialects recipes are written in.",
    },
    "Recipe Scaler": {
        "fields": [{"label": "Ingredients", "type": "area", "default": "",
                    "optional": False},
                   choice("Scale by", ["Multiplier", "Round pan (cm)",
                                       "Rect pan (cm)"], "Multiplier"),
                   num("Multiply by", "2", optional=True),
                   text("From pan size", optional=True),
                   text("To pan size", optional=True)],
        "rows": [],
        "compute": _recipe_scaler,
        "about": "Paste the whole ingredient list — one per line, amount "
                 "first (200 g flour, 1/2 tsp salt) — pick a factor, and "
                 "every quantity scales together. Fractions stay "
                 "fractions. Or scale by pan instead: give the recipe's "
                 "pan and yours (a diameter in cm, or LxW for a rect "
                 "pan) and the area ratio does the scaling.",
    },
    "Rice & Pasta": {
        "fields": [choice("Food", ["Rice", "Pasta"]), num("Dry weight (g)")],
        "rows": ["Cooked weight", "Water", "Servings", "Note"],
        "compute": _rice_pasta,
        "about": "What a dry weight becomes once cooked — rice nearly "
                 "triples, pasta a bit more than doubles.",
    },
}


# --- Maths ---

def _parse_numbers(raw):
    import math as _math
    import re as _re
    if not raw:
        return None
    try:
        nums = [float(x) for x in _re.split(r"[\s,;]+", raw.strip()) if x]
    except ValueError:
        return None
    if not nums or not all(_math.isfinite(x) for x in nums):
        return None  # "nan"/"inf" parse as floats but poison every result
    return nums


# two-sided 97.5% Student's t values by degrees of freedom (standard
# published table); beyond 30 the normal 1.96 is close enough
_T_975 = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447,
          7: 2.365, 8: 2.306, 9: 2.262, 10: 2.228, 11: 2.201, 12: 2.179,
          13: 2.160, 14: 2.145, 15: 2.131, 16: 2.120, 17: 2.110,
          18: 2.101, 19: 2.093, 20: 2.086, 21: 2.080, 22: 2.074,
          23: 2.069, 24: 2.064, 25: 2.060, 26: 2.056, 27: 2.052,
          28: 2.048, 29: 2.045, 30: 2.042}


def _statistics(v, fmt):
    import math
    import statistics as _st
    nums = _parse_numbers(v["Numbers"])
    if not nums:
        return None
    n = len(nums)
    mean = sum(nums) / n
    ordered = sorted(nums)
    median = ordered[n // 2] if n % 2 else (ordered[n // 2 - 1] + ordered[n // 2]) / 2
    modes = _st.multimode(nums)
    # every value unique means there is no mode (statistics.mode would
    # misleadingly report the first value)
    mode_text = "—" if len(modes) == n and n > 1 else fmt(modes[0])
    var = sum((x - mean) ** 2 for x in nums) / n
    sample_sd = _st.stdev(nums) if n >= 2 else 0.0
    if n >= 4:
        q1, _med, q3 = _st.quantiles(nums, n=4, method="exclusive")
        q1_text, q3_text, iqr_text = fmt(q1), fmt(q3), fmt(q3 - q1)
    else:
        q1 = q3 = None
        q1_text = q3_text = iqr_text = "—"
    if n >= 2:
        sem = sample_sd / math.sqrt(n)
        sem_text = fmt(sem)
        t_crit = _T_975.get(n - 1, 1.96)
        ci_text = f"{fmt(mean - t_crit * sem)} to {fmt(mean + t_crit * sem)}"
    else:
        sem_text = ci_text = "—"
    if q1 is not None:
        iqr = q3 - q1
        low, high = q1 - 1.5 * iqr, q3 + 1.5 * iqr
        outliers = [x for x in nums if x < low or x > high]
        outlier_text = ", ".join(fmt(x) for x in outliers) if outliers \
            else "None"
    else:
        outlier_text = "—"
    rows = [fmt(mean), fmt(median), mode_text, fmt(min(nums)),
            fmt(max(nums)), fmt(max(nums) - min(nums)), fmt(sample_sd),
            fmt(math.sqrt(var)), q1_text, q3_text, iqr_text,
            str(n), fmt(sum(nums)), sem_text, ci_text, outlier_text]
    return fmt(mean), "mean", rows, \
        "Sample std dev divides by n−1 (a sample); population by n (the full set)"


def _statistics_chart(v):
    nums = _parse_numbers(v["Numbers"])
    if not nums:
        return None
    if len(nums) > 14:
        # too many bars to read: bin into an 8-bin histogram
        lo, hi = min(nums), max(nums)
        if hi == lo:
            return None
        width = (hi - lo) / 8
        counts = [0] * 8
        for x in nums:
            counts[min(7, int((x - lo) / width))] += 1
        return {"type": "bars", "unit": "",
                "items": [(f"{lo + i * width:g}–{lo + (i + 1) * width:g}",
                           count, "accent")
                          for i, count in enumerate(counts)]}
    return {"type": "bars", "unit": "",
            "items": [(f"#{i + 1}", x, "accent") for i, x in enumerate(nums)]}


def _ratio(v, fmt):
    a, b = v["First value (A)"], v["Second value (B)"]
    if not a or not b or a <= 0 or b <= 0:
        return None
    import math
    g = math.gcd(int(a), int(b)) if float(a).is_integer() and float(b).is_integer() else 1
    simple = f"{a / g:.4g} : {b / g:.4g}"
    total = v["Scale to a total of"] or 0
    rows = [simple, f"{a / (a + b) * 100:.1f}%", f"{b / (a + b) * 100:.1f}%"]
    if total > 0:
        rows.append(f"{total * a / (a + b):.4g} : {total * b / (a + b):.4g}")
    else:
        rows.append("—")
    return simple, "", rows, "Simplified ratio and each side's share"


def _fraction(v, fmt):
    import math
    top, bottom = v["Numerator"], v["Denominator"]
    if top is None or not bottom:
        return None
    g = math.gcd(int(top), int(bottom)) if float(top).is_integer() and float(bottom).is_integer() else 1
    t, b = top / g, bottom / g
    if b < 0:  # keep the sign on the numerator, never "5/-2"
        t, b = -t, -b
    # trunc, not floor: -5/2 is -2 1/2, not -3 1/2
    whole = math.trunc(t / b) if abs(t) >= abs(b) and b != 0 else 0
    rem = t - whole * b
    if whole and rem == 0:
        mixed = f"{whole:.4g}"
    elif whole:
        mixed = f"{whole} {abs(rem):.4g}/{b:.4g}"
    else:
        mixed = f"{t:.4g}/{b:.4g}"
    rows = [f"{t:.4g}/{b:.4g}", f"{top / bottom:.6g}", f"{top / bottom * 100:.4g}%",
            mixed]
    return f"{t:.4g}/{b:.4g}", "", rows, "Simplified with the greatest common divisor"


def _quadratic(v, fmt):
    import math
    a, b, c = v["a"], v["b"], v["c"]
    if a is None or b is None or c is None or a == 0:
        return None
    disc = b * b - 4 * a * c
    vertex_x = -b / (2 * a)
    vertex_y = a * vertex_x ** 2 + b * vertex_x + c
    if disc < 0:
        real = -b / (2 * a)
        imag = math.sqrt(-disc) / abs(2 * a)
        roots = f"x = {real:.4g} ± {imag:.4g}i"
        headline = roots
    elif disc == 0:
        roots = f"x = {-b / (2 * a):.4g}"
        headline = roots
    else:
        r1 = (-b + math.sqrt(disc)) / (2 * a)
        r2 = (-b - math.sqrt(disc)) / (2 * a)
        roots = f"x = {r1:.4g}  or  x = {r2:.4g}"
        headline = roots
    rows = [fmt(disc), roots, f"({vertex_x:.4g}, {vertex_y:.4g})",
            f"{-b / a:.4g}", f"{c / a:.4g}"]
    return headline, "", rows, "ax² + bx + c = 0 · sum of roots −b/a, product c/a"


def _pythagoras(v, fmt):
    import math
    a, b, c = v["Leg a"], v["Leg b"], v["Hypotenuse"]
    given = [x is not None and x > 0 for x in (a, b, c)]
    if sum(given) != 2:
        return None
    if not given[2]:
        c = math.hypot(a, b)
        solved = c
    elif not given[0]:
        if c <= b:
            return None
        a = math.sqrt(c * c - b * b)
        solved = a
    else:
        if c <= a:
            return None
        b = math.sqrt(c * c - a * a)
        solved = b
    rows = [f"{a:.4g}", f"{b:.4g}", f"{c:.4g}", f"{a * b / 2:.4g}",
            f"{a + b + c:.4g}", f"{math.degrees(math.asin(a / c)):.1f}°"]
    return f"{solved:.4g}", "", rows, "a² + b² = c² · angle row is opposite side a"


MATHS_CALCULATORS = {
    "Statistics": {
        "fields": [text("Numbers")],
        "rows": ["Mean", "Median", "Mode", "Minimum", "Maximum", "Range",
                 "Std dev (sample)", "Std dev (population)", "Q1", "Q3",
                 "IQR", "Count", "Sum", "Std error (SEM)",
                 "95% confidence interval", "Outliers (1.5×IQR)"],
        "compute": _statistics,
        "chart": _statistics_chart,
        "about": "Mean, median, mode, quartiles and both standard "
                 "deviations for a list of numbers — paste them separated "
                 "by commas, spaces or new lines (a column copied from a "
                 "spreadsheet works). It also gives the standard error, "
                 "a 95% confidence interval for the mean (t-based for "
                 "small samples) and any outliers beyond 1.5×IQR. Over "
                 "14 values the chart bins them into a histogram.",
    },
    "Ratio": {
        "fields": [num("First value (A)"), num("Second value (B)"),
                   num("Scale to a total of", optional=True)],
        "rows": ["Simplified", "A share", "B share", "Scaled"],
        "compute": _ratio,
        "about": "Simplifies a ratio and shows each side's percentage share; "
                 "give it a total and it splits that total in the ratio.",
    },
    "Fraction": {
        "fields": [num("Numerator"), num("Denominator")],
        "rows": ["Simplified", "Decimal", "Percentage", "Mixed number"],
        "compute": _fraction,
        "about": "Simplifies a fraction and gives its decimal, percentage "
                 "and mixed-number forms.",
    },
    "Quadratic Solver": {
        "fields": [num("a"), num("b"), num("c")],
        "rows": ["Discriminant", "Roots", "Vertex", "Sum of roots",
                 "Product of roots"],
        "compute": _quadratic,
        "about": "Solves ax² + bx + c = 0 — roots, discriminant and the "
                 "vertex of the parabola.",
    },
    "Pythagoras": {
        "fields": [num("Leg a", optional=True), num("Leg b", optional=True),
                   num("Hypotenuse", optional=True)],
        "rows": ["a", "b", "c (hypotenuse)", "Area", "Perimeter", "Angle at A"],
        "compute": _pythagoras,
        "about": "Right-angled triangles: fill in any two sides and leave "
                 "the one you want blank, just like Ohm's Law.",
    },
}


# --- Workshop ---

def _ohms_law(v, fmt):
    known = {k: v[k] for k in ("Voltage (V)", "Current (A)", "Resistance (Ω)",
                              "Power (W)") if v[k]}
    if len(known) < 2:
        return None
    V, I, R, P = (v["Voltage (V)"], v["Current (A)"], v["Resistance (Ω)"],
                  v["Power (W)"])
    try:
        if V and I:
            R, P = V / I, V * I
        elif V and R:
            I, P = V / R, V * V / R
        elif V and P:
            I, R = P / V, V * V / P
        elif I and R:
            V, P = I * R, I * I * R
        elif I and P:
            V, R = P / I, P / (I * I)
        elif R and P:
            import math
            V, I = math.sqrt(P * R), math.sqrt(P / R)
    except (ZeroDivisionError, ValueError):
        return None
    rows = [f"{V:.4g} V", f"{I:.4g} A", f"{R:.4g} Ω", f"{P:.4g} W"]
    return f"{V:.4g}", "volts", rows, "V = IR and P = VI — give any two, get the rest"


# Filament densities in g/cm3 (typical published values: PLA 1.24,
# PETG 1.27, ABS 1.05, TPU 1.21, ASA 1.07, PA6 nylon 1.14,
# carbon-fibre PETG about 1.30)
FILAMENTS = {"PETG": 1.27, "PLA": 1.24, "ABS": 1.05, "ASA": 1.07,
             "TPU": 1.21, "Nylon (PA)": 1.14, "CF-PETG": 1.30}
# grams per metre of 1.75 mm filament per unit of density (g/cm3):
# cross-section pi * 0.0875^2 cm2, times 100 cm, shared by both filament
# calculators so they can never drift apart
FILAMENT_G_PER_METRE = 3.14159265 * 0.0875 ** 2 * 100


def _filament_and_spool(v, fmt):
    # Filament Cost and Filament Length & Spool were separate tools
    # until the compaction merge: both turned a weight of filament
    # into metres via the same density constant, one priced it and
    # the other tracked the spool — one tool now does both, with "—"
    # for whichever half has no inputs (the spool tool's own style)
    used = v["Filament used (g)"]
    if used is None or used <= 0:
        return None
    density = FILAMENTS[v["Material"]]
    grams_per_metre = FILAMENT_G_PER_METRE * density
    metres = used / grams_per_metre
    price = v.get("Spool price (£)")
    spool = v.get("Spool weight (g)") or 1000
    if price is not None and (price <= 0 or spool <= 0):
        return None
    total = v.get("Spool total weight (g)")
    rows = [f"{metres:.1f} m"]
    if price is not None:
        per_gram = price / spool
        rows += [money(used * per_gram), f"{spool / used:.1f}",
                 money(per_gram * grams_per_metre)]
        headline, unit = money(used * per_gram), "per print"
    else:
        rows += ["—", "—", "—"]
        headline, unit = fmt(metres), "metres"
    note = "1.75 mm filament; length from the material's density"
    if total is None:
        rows += ["—", "—", "—"]
        if price is None:
            note = "Add the spool's total weight to see what's " \
                   "left on it."
    else:
        empty = v.get("Empty spool weight (g)") or 200
        left = max(total - empty, 0)
        rows += [fmt(left), fmt(left / grams_per_metre),
                 f"{left // 25:.0f}"]
        note = "Spool weight includes the empty spool itself."
    return headline, unit, rows, note


RESISTOR_DIGITS = {"Black": 0, "Brown": 1, "Red": 2, "Orange": 3, "Yellow": 4,
                   "Green": 5, "Blue": 6, "Violet": 7, "Grey": 8, "White": 9}
RESISTOR_MULT = {**{k: 10 ** d for k, d in RESISTOR_DIGITS.items()},
                 "Gold": 0.1, "Silver": 0.01}
RESISTOR_TOL = {"Brown": "±1%", "Red": "±2%", "Green": "±0.5%", "Blue": "±0.25%",
                "Violet": "±0.1%", "Gold": "±5%", "Silver": "±10%", "None": "±20%"}


def _resistor(v, fmt):
    d1 = RESISTOR_DIGITS[v["Band 1"]]
    d2 = RESISTOR_DIGITS[v["Band 2"]]
    mult = RESISTOR_MULT[v["Multiplier band"]]
    ohms = (d1 * 10 + d2) * mult
    if ohms >= 1_000_000:
        shown = f"{ohms / 1_000_000:.4g} MΩ"
    elif ohms >= 1000:
        shown = f"{ohms / 1000:.4g} kΩ"
    else:
        shown = f"{ohms:.4g} Ω"
    rows = [shown, RESISTOR_TOL[v["Tolerance band"]], f"{ohms:.4g} Ω",
            f"{d1}{d2} × {mult:g}"]
    return shown, "", rows, "Standard 4-band colour code"


WORKSHOP_CALCULATORS = {
    "Ohm's Law": {
        "fields": [num("Voltage (V)", optional=True), num("Current (A)", optional=True),
                   num("Resistance (Ω)", optional=True), num("Power (W)", optional=True)],
        "rows": ["Voltage", "Current", "Resistance", "Power"],
        "compute": _ohms_law,
        "about": "Give any two of voltage, current, resistance and power — "
                 "get the other two. The bench calculator for LEDs, heaters "
                 "and the printer's wiring.",
    },
    "Filament & Spool": {
        "fields": [choice("Material", list(FILAMENTS), "PETG"),
                   num("Filament used (g)"),
                   num("Spool price (£)", optional=True),
                   num("Spool weight (g)", "1000", optional=True),
                   num("Spool total weight (g)", optional=True),
                   num("Empty spool weight (g)", optional=True)],
        "rows": ["Length used", "Cost of print", "Prints per spool",
                 "Cost per metre", "Filament on spool (g)",
                 "Length on spool (m)", "25 g prints from spool"],
        "compute": _filament_and_spool,
        "about": "What a print actually costs in filament, how many "
                 "metres of the spool it ate, and what's left on a "
                 "part-used spool. Price and spool fields are "
                 "optional — fill in whichever half you need.",
    },
    "Resistor Code": {
        "fields": [choice("Direction", ["Bands → value", "Value → bands"]),
                   choice("Band 1", list(RESISTOR_DIGITS), "Brown"),
                   choice("Band 2", list(RESISTOR_DIGITS), "Black"),
                   choice("Multiplier band", list(RESISTOR_MULT), "Red"),
                   choice("Tolerance band", list(RESISTOR_TOL), "Gold"),
                   num("Resistance (Ω)", optional=True),
                   choice("Tolerance", ["±5% (gold)", "±1% (brown)"],
                          "±5% (gold)")],
        "rows": ["Resistance", "Tolerance", "Ohms", "How it's built"],
        "compute": _resistor,  # replaced by _resistor_code below,
        # once the finder it wraps has been defined
        "about": "Reads a 4-band resistor's colour code into ohms — "
                 "quicker than squinting at the bands under bench "
                 "light. Flip the direction and it works the other "
                 "way: give it a resistance and it tells you which "
                 "colour bands to look for in the parts drawer.",
    },
}


# --- Money additions ---

def _rule_of_72(v, fmt):
    import math
    rate = v["Annual return (%)"]
    if not rate or rate <= 0:
        return None
    approx = 72 / rate
    exact = math.log(2) / math.log(1 + rate / 100)
    rows = [f"{approx:.1f} years", f"{exact:.1f} years", f"{approx * 2:.1f} years",
            f"{72 / 10:.1f}%"]
    return f"{approx:.1f}", "years to double", rows, \
        "The rule of 72 — divide 72 by the yearly rate"


def _inflation(v, fmt):
    amount, rate, years = v["Amount (£)"], v["Inflation (%)"], v["Years"]
    if not amount or rate is None or not years or years <= 0 or rate <= -100:
        return None
    future_cost = amount * (1 + rate / 100) ** years
    cash_value = amount / (1 + rate / 100) ** years
    rows = [money(future_cost), money(cash_value),
            f"{(1 - cash_value / amount) * 100:.1f}%", money(amount)]
    return money(future_cost), "", rows, \
        "What today's basket costs then — and what idle cash shrinks to"


MONEY_CALCULATORS["Rule of 72"] = {
    "fields": [num("Annual return (%)")],
    "rows": ["Rule of 72", "Exact", "To quadruple", "Double in 10 years needs"],
    "compute": _rule_of_72,
    "about": "How long money takes to double at a given yearly return — "
             "the investor's back-of-envelope rule.",
}
MONEY_CALCULATORS["Inflation"] = {
    "fields": [num("Amount (£)"), num("Inflation (%)"), num("Years")],
    "rows": ["Costs in the future", "Cash left under mattress", "Buying power lost",
             "Amount today"],
    "compute": _inflation,
    "about": "What inflation does over time: what today's basket will cost, "
             "and what the same cash buys if it sits doing nothing.",
}


# ---------------------------------------------------------------------------
# Date & Time mode
# ---------------------------------------------------------------------------

import datetime as _dt
import math as _math

try:
    from zoneinfo import ZoneInfo as _ZoneInfo

    # importing zoneinfo always succeeds on Python 3.9+; the database
    # itself is what's missing on Windows without the tzdata package,
    # so probe a real lookup before trusting it
    _ZoneInfo("Europe/London")

    def _zone(name):
        return _ZoneInfo(name)

    ZONEINFO_OK = True
except Exception:  # Windows without the tzdata package: fixed standard offsets
    ZONEINFO_OK = False

    def _zone(name):
        return _dt.timezone(_dt.timedelta(hours=FIXED_ZONE_OFFSETS[name]))


FIXED_ZONE_OFFSETS = {
    "Europe/London": 0, "Europe/Paris": 1, "Europe/Moscow": 3,
    "Asia/Dubai": 4, "Asia/Karachi": 5, "Asia/Dhaka": 6, "Asia/Bangkok": 7,
    "Asia/Singapore": 8, "Asia/Shanghai": 8, "Asia/Tokyo": 9,
    "Australia/Sydney": 10, "Pacific/Auckland": 12, "UTC": 0,
    "America/New_York": -5, "America/Toronto": -5, "America/Chicago": -6,
    "America/Denver": -7, "America/Los_Angeles": -8, "America/Sao_Paulo": -3,
}
ZONES = list(FIXED_ZONE_OFFSETS)


def date_field(label, default="today", optional=False):
    return {"label": label, "type": "date", "default": default,
            "optional": optional}


def _days_between(v, fmt):
    start, end = v["From"], v["To"]
    if start is None or end is None:
        return None
    if end < start:
        start, end = end, start
    total = (end - start).days
    # count Mon-Fri days in [start, end)
    weeks, rem = divmod(total, 7)
    weekdays = weeks * 5
    for i in range(rem):
        if (start + _dt.timedelta(days=weeks * 7 + i)).weekday() < 5:
            weekdays += 1
    return (f"{total:,}", "days",
            [f"{total:,}", f"{total // 7} weeks, {total % 7} days",
             f"{weekdays:,}", f"{total - weekdays:,}"],
            "Counted from the start date up to, not including, the end date.")


def _add_days(v, fmt):
    start, days = v["Start date"], v["Days"]
    if start is None or days is None:
        return None
    days = int(days)
    try:
        if v["Counting"] == "Calendar days":
            result = start + _dt.timedelta(days=days)
            counted = abs(days)
        else:
            step = 1 if days >= 0 else -1
            remaining, current = abs(days), start
            # whole weeks first (5 business days per 7 calendar days),
            # then step the remainder day by day — a naive loop takes
            # minutes of UI time on very large counts
            weeks, remaining = divmod(remaining, 5)
            if weeks:
                current += _dt.timedelta(days=step * weeks * 7)
            while remaining:
                current += _dt.timedelta(days=step)
                if current.weekday() < 5:
                    remaining -= 1
            result, counted = current, abs(days)
    except OverflowError:
        return None  # past the year-9999 edge of the date type
    return (result.strftime("%a %d %b %Y"), "",
            [result.strftime("%a %d %b %Y"), result.strftime("%A"),
             f"{counted}"],
            "Business days skip Saturdays and Sundays.")


def _age(v, fmt):
    dob, on = v["Date of birth"], v["On date"]
    if dob is None or on is None or on < dob:
        return None
    years = on.year - dob.year - ((on.month, on.day) < (dob.month, dob.day))
    if dob.month == 2 and dob.day == 29:
        # a Feb 29 birthday anchors on Feb 29 in leap years and Feb 28
        # otherwise — but the monthly steps keep the original 29th as
        # the anchor day (clamped per month below)
        import calendar as _cal0
        anchor = _dt.date(dob.year + years, 2,
                          29 if _cal0.isleap(dob.year + years) else 28)
    else:
        anchor = _dt.date(dob.year + years, dob.month, dob.day)
    months = 0
    cursor = anchor
    anchor_day = dob.day
    while True:
        year = cursor.year + (cursor.month // 12)
        month = cursor.month % 12 + 1
        try:
            # clamp to the target month's real length (29/30/31), anchored
            # on the original day every step — clamping to 28 and keeping
            # the clamped day skews the remaining-days count
            import calendar as _cal
            nxt = _dt.date(year, month,
                           min(anchor_day, _cal.monthrange(year, month)[1]))
        except ValueError:
            break
        if nxt <= on:
            months += 1
            cursor = nxt
        else:
            break
    days = (on - cursor).days
    total_days = (on - dob).days
    try:
        next_bday = _dt.date(on.year, dob.month, dob.day)
    except ValueError:
        next_bday = _dt.date(on.year, 2, 28)
    if next_bday <= on:
        try:
            next_bday = _dt.date(on.year + 1, dob.month, dob.day)
        except ValueError:
            next_bday = _dt.date(on.year + 1, 2, 28)
    return (f"{years}", "years old",
            [f"{years}", f"{months}", f"{days}", f"{total_days:,}",
             next_bday.strftime("%a %d %b %Y")],
            f"Born on a {dob.strftime('%A')}.")


def _time_zones(v, fmt):
    raw_time, day = v["Time (HH:MM)"], v["Date"]
    if not raw_time or day is None:
        return None
    try:
        hour, minute = (int(p) for p in raw_time.strip().split(":"))
        moment = _dt.datetime(day.year, day.month, day.day, hour, minute)
    except (ValueError, AttributeError):
        return None
    source = moment.replace(tzinfo=_zone(v["From zone"]))
    target = source.astimezone(_zone(v["To zone"]))
    shift = (target.date() - moment.date()).days
    shift_text = "same day" if shift == 0 else \
        ("next day" if shift == 1 else "previous day" if shift == -1
         else f"{shift:+d} days")
    note = "" if ZONEINFO_OK else \
        "Standard-time offsets — install tzdata for daylight-saving rules."
    return (target.strftime("%H:%M"), v["To zone"].split("/")[-1].replace("_", " "),
            [target.strftime("%H:%M"), shift_text,
             f"UTC{source.strftime('%z')[:3]}:{source.strftime('%z')[3:]}",
             f"UTC{target.strftime('%z')[:3]}:{target.strftime('%z')[3:]}"],
            note)


DATE_CALCULATORS = {
    "Days Between": {
        "fields": [date_field("From"), date_field("To")],
        "rows": ["Total days", "Weeks and days", "Weekdays (Mon–Fri)",
                 "Weekend days"],
        "compute": _days_between,
        "about": "How many days between two dates, split into weeks, "
                 "weekdays and weekend days.",
    },
    "Add or Subtract Days": {
        "fields": [date_field("Start date"), num("Days"),
                   choice("Counting", ["Calendar days",
                                       "Business days (skip weekends)"],
                          "Calendar days")],
        "rows": ["Result", "Weekday", "Days counted"],
        "compute": _add_days,
        "about": "The date a number of days before or after a start date — "
                 "deadlines, notice periods, countdowns.",
    },
    "Age Calculator": {
        "fields": [date_field("Date of birth", default="2005-01-01"),
                   date_field("On date")],
        "rows": ["Years", "Months", "Days", "Total days", "Next birthday"],
        "compute": _age,
        "about": "Exact age in years, months and days, plus total days "
                 "alive and the next birthday.",
    },
    "Time Zones": {
        "fields": [text("Time (HH:MM)", "12:00"), date_field("Date"),
                   choice("From zone", ZONES, "Europe/London"),
                   choice("To zone", ZONES, "America/New_York")],
        "rows": ["Converted time", "Day shift", "From offset", "To offset"],
        "compute": _time_zones,
        "about": "What a time in one place is in another — calls, flights "
                 "and kick-offs abroad.",
    },
}


# ---------------------------------------------------------------------------
# Extra Money calculators
# ---------------------------------------------------------------------------

def _payoff_simulation(balance, i, payment, extra):
    """Month-by-month payoff: (months, total interest), or None if
    the balance is still standing after 100 years of simulation —
    report no result rather than a silently truncated term (the
    credit card tool does the same at its cap)."""
    bal, total_interest, month = balance, 0.0, 0
    while bal > 0 and month < 1200:
        interest = bal * i
        total_interest += interest
        bal -= payment + extra - interest
        month += 1
    return (month, total_interest) if bal <= 0 else None


def _mortgage(v, fmt):
    price, deposit = v["Price (£)"], v["Deposit (£)"]
    rate, years = v["Annual rate (%)"], v["Years"]
    if None in (price, deposit, rate, years) or years <= 0 \
            or price <= deposit or price <= 0 or deposit < 0:
        return None
    loan = price - deposit
    i = rate / 100 / 12
    n = int(years * 12)
    if n <= 0 or rate <= -100:
        return None
    monthly = loan / n if i == 0 else loan * i / (1 - (1 + i) ** -n)
    total = monthly * n
    rows = [money(loan), money(monthly), money(total),
            money(total - loan), f"{deposit / price * 100:.1f}%"]
    note = "Repayment mortgage, fixed rate for the whole term."
    overpay = v.get("Overpayment (£/month)")
    if overpay:
        if overpay < 0:
            return None
        # the overpayment rows are the old Mortgage Overpayment
        # tool's, from the same simulation it ran — the base run
        # anchors "time saved" exactly as it did there
        base = _payoff_simulation(loan, i, monthly, 0)
        new = _payoff_simulation(loan, i, monthly, overpay)
        if base is None or new is None:
            return None
        base_months, base_interest = base
        new_months, new_interest = new
        rows += [f"{new_months // 12}y {new_months % 12}m",
                 f"{base_months - new_months} months",
                 money(new_interest),
                 money(base_interest - new_interest),
                 money(monthly + overpay)]
        note = f"Overpaying {money(overpay)} a month clears it " \
            f"{(base_months - new_months) / 12:.1f} years early"
    else:
        rows += ["—"] * 5
    return (money(monthly), "per month", rows, note)


def _pack_rates(price, size, unit):
    """(per 100 base units, per 1000, kind) for one pack, or None.
    kind keeps weights, volumes and item counts from being compared
    against each other."""
    if price is None or size is None or size <= 0 or price < 0:
        return None
    if unit == "items":
        per = price / size
        return per * 100, per * 1000, "items"
    base = size * (1000 if unit in ("kilograms (kg)", "litres (L)") else 1)
    kind = "weight" if "gram" in unit or "kilo" in unit else "volume"
    return price / base * 100, price / base * 1000, kind


def _unit_price(v, fmt):
    a = _pack_rates(v["Price (£)"], v["Size"], v["Size unit"])
    if a is None:
        return None
    b = _pack_rates(v["Pack B price (£)"], v["Pack B size"],
                    v["Pack B unit"])
    per_word = {"weight": "g", "volume": "ml", "items": "items"}[a[2]]
    rows = [f"£{a[0]:,.2f}", f"£{a[1]:,.2f}", "—", "—", "—", "—"]
    note = "The supermarket shelf-edge comparison — add Pack B to compare two packs."
    if b is not None and b[2] == a[2]:
        rows[2], rows[3] = f"£{b[0]:,.2f}", f"£{b[1]:,.2f}"
        cheaper = "Pack A" if a[1] <= b[1] else "Pack B"
        rows[4] = cheaper
        rows[5] = f"{abs(a[1] - b[1]) / max(a[1], b[1]) * 100:.1f}% " \
            "cheaper per 1,000" if max(a[1], b[1]) > 0 else "—"
        note = f"{cheaper} wins — the per-1,000 rate is the fair comparison."
    elif b is not None:
        note = "Pack B uses a different kind of unit (weight vs volume vs items) — can't compare."
    return (f"£{a[0]:,.2f}", f"per 100 {per_word}", rows, note)


MONEY_CALCULATORS["Mortgage"] = {
    "fields": [num("Price (£)"), num("Deposit (£)"), num("Annual rate (%)"),
               num("Years"), num("Overpayment (£/month)", optional=True)],
    "rows": ["Loan amount", "Monthly payment", "Total repaid",
             "Total interest", "Deposit %",
             "New term (with overpay)", "Time saved",
             "Interest with overpay", "Interest saved",
             "Monthly outlay (with overpay)"],
    "compute": _mortgage,
    "about": "Monthly repayment on a mortgage after the deposit, with the "
             "total interest over the term. Add a monthly overpayment "
             "and it also shows what the overpayment does: the term "
             "cut, and the interest you never pay.",
}
MONEY_CALCULATORS["Unit Price"] = {
    "fields": [num("Price (£)"), num("Size"),
               choice("Size unit", ["grams (g)", "kilograms (kg)",
                                    "millilitres (ml)", "litres (L)", "items"],
                      "grams (g)"),
               num("Pack B price (£)", optional=True),
               num("Pack B size", optional=True),
               choice("Pack B unit", ["grams (g)", "kilograms (kg)",
                                      "millilitres (ml)", "litres (L)",
                                      "items"], "grams (g)")],
    "rows": ["A · per 100", "A · per 1,000", "B · per 100", "B · per 1,000",
             "Cheaper pack", "Saving"],
    "compute": _unit_price,
    "about": "Price per 100 g, per kilo or per item — the fair way to "
             "compare pack sizes. Fill in Pack B as well and it calls the "
             "winner and the saving.",
}


# ---------------------------------------------------------------------------
# Extra Workshop calculators
# ---------------------------------------------------------------------------

def _paint(v, fmt):
    length, width, height = v["Room length (m)"], v["Room width (m)"], \
        v["Ceiling height (m)"]
    if None in (length, width, height) or \
            min(length, width, height) <= 0:
        return None
    coats = int(v["Coats"])
    coverage = v["Coverage (m² per litre)"]
    if coverage is None:
        coverage = 10
    if coverage <= 0:
        return None
    walls = 2 * (length + width) * height * 0.9  # less 10% doors/windows
    litres = walls * coats / coverage
    import math as _math
    return (fmt(litres), "litres",
            [fmt(walls), fmt(litres), f"{_math.ceil(litres / 2.5)}",
             f"{_math.ceil(litres / 5)}"],
            "Walls only, less 10% for doors and windows.")


def _concrete(v, fmt):
    length, width, depth = v["Length (m)"], v["Width (m)"], v["Depth (cm)"]
    if None in (length, width, depth) or \
            min(length, width, depth) <= 0:
        return None
    import math as _math
    volume = length * width * depth / 100
    return (fmt(volume), "m³",
            [fmt(volume), f"{_math.ceil(volume / 0.011)}",
             f"{volume * 2400:,.0f}"],
            "One 20 kg premix bag makes about 0.011 m³.")


def _voltage_divider(v, fmt):
    vin, r1, r2 = v["Input voltage (V)"], v["R1 (Ω)"], v["R2 (Ω)"]
    if None in (vin, r1, r2) or (r1 + r2) == 0 or r1 < 0 or r2 < 0:
        return None
    vout = vin * r2 / (r1 + r2)
    current = vin / (r1 + r2)
    return (fmt(vout), "volts out",
            [fmt(vout), fmt(current * 1000), fmt(vout * current * 1000)],
            "Vout = Vin × R2 ÷ (R1 + R2).")


E12 = [10, 12, 15, 18, 22, 27, 33, 39, 47, 56, 68, 82]
LED_VF = {"Red": 2.0, "Orange": 2.1, "Yellow": 2.1, "Green": 3.0,
          "Blue": 3.2, "White": 3.2}


def _led_resistor(v, fmt):
    supply, current_ma = v["Supply (V)"], v["Current (mA)"]
    if supply is None or current_ma is None or current_ma <= 0:
        return None
    vf = LED_VF[v["LED colour"]]
    if supply <= vf:
        return None
    resistance = (supply - vf) / (current_ma / 1000)
    nearest = None
    for power in range(-1, 7):
        for base in E12:
            candidate = base * 10 ** power
            if candidate >= resistance:
                nearest = candidate
                break
        if nearest:
            break
    actual = (supply - vf) / nearest * 1000 if nearest else 0
    return (fmt(resistance), "ohms",
            [fmt(resistance), f"{nearest:g} Ω" if nearest else "—",
             fmt((supply - vf) * current_ma / 1000 * 1000), fmt(actual)],
            "Nearest E12 at or above the calculated value, so the LED "
            "never gets more than its rated current.")


def _resistors(v, fmt):
    raw = v["Resistances (Ω)"]
    if not raw:
        return None
    try:
        values = [float(p) for p in raw.replace(";", ",").split(",")
                  if p.strip()]
    except ValueError:
        return None
    if not values or any(not _math.isfinite(x) or x <= 0 for x in values):
        return None
    if v["Arrangement"] == "Series":
        result = sum(values)
    else:
        result = 1 / sum(1 / x for x in values)
    return (fmt(result), "ohms equivalent",
            [fmt(result), f"{len(values)}", fmt(min(values)), fmt(max(values))],
            "Series adds up; parallel is always less than the smallest.")


def _kwh_cost(v, fmt):
    watts, hours = v["Power (W)"], v["Hours per day"]
    if watts is None or hours is None or watts < 0 or hours < 0:
        return None
    days = 30 if v["Days"] is None else v["Days"]
    price = 24.5 if v["Price per kWh (p)"] is None \
        else v["Price per kWh (p)"]
    if days <= 0 or price < 0:
        return None
    kwh = watts / 1000 * hours * days
    cost = kwh * price / 100
    return (f"£{cost:,.2f}", f"over {days:g} days",
            [fmt(kwh), f"£{cost:,.2f}", f"£{cost / days:,.2f}"],
            "What an appliance or the printer actually costs to run.")


WORKSHOP_CALCULATORS["Paint Calculator"] = {
    "fields": [num("Room length (m)"), num("Room width (m)"),
               num("Ceiling height (m)"),
               choice("Coats", ["1", "2", "3"], "2"),
               num("Coverage (m² per litre)", optional=True)],
    "rows": ["Wall area (m²)", "Paint needed (L)", "2.5 L tins", "5 L tins"],
    "compute": _paint,
    "about": "How much paint a room's walls need, and how many tins "
             "that is. Typical coverage 10 m² per litre.",
}
WORKSHOP_CALCULATORS["Concrete Calculator"] = {
    "fields": [num("Length (m)"), num("Width (m)"), num("Depth (cm)")],
    "rows": ["Volume (m³)", "20 kg bags", "Concrete weight (kg)"],
    "compute": _concrete,
    "about": "Volume of a slab or base, and how many premix bags "
             "that takes.",
}
WORKSHOP_CALCULATORS["Voltage Divider"] = {
    "fields": [num("Input voltage (V)"), num("R1 (Ω)"), num("R2 (Ω)")],
    "rows": ["Output (V)", "Current (mA)", "Power in R2 (mW)"],
    "compute": _voltage_divider,
    "about": "Two resistors in series split a voltage — sensor inputs, "
             "level shifting, biasing.",
}
WORKSHOP_CALCULATORS["LED Resistor"] = {
    "fields": [num("Supply (V)"), choice("LED colour", list(LED_VF), "Red"),
               num("Current (mA)", "20")],
    "rows": ["Resistor (Ω)", "Nearest E12", "Resistor power (mW)",
             "Actual current (mA)"],
    "compute": _led_resistor,
    "about": "The series resistor an LED needs, rounded up to the "
             "nearest standard E12 value.",
}
WORKSHOP_CALCULATORS["Resistors in Series / Parallel"] = {
    "fields": [text("Resistances (Ω)"),
               choice("Arrangement", ["Parallel", "Series"], "Parallel")],
    "rows": ["Equivalent (Ω)", "Count", "Smallest (Ω)", "Largest (Ω)"],
    "compute": _resistors,
    "about": "Combined resistance of a comma-separated list, in series "
             "or parallel.",
}
WORKSHOP_CALCULATORS["Electricity Cost"] = {
    "fields": [num("Power (W)"), num("Hours per day"),
               num("Days", optional=True),
               num("Price per kWh (p)", optional=True)],
    "rows": ["Energy (kWh)", "Total cost", "Cost per day"],
    "compute": _kwh_cost,
    "about": "Running cost of anything electrical — the printer, a "
             "heater, a PC. UK price cap is around 24.5p per kWh.",
}
# ---------------------------------------------------------------------------
# Extra Sport calculators
# ---------------------------------------------------------------------------

def _parse_time_text(raw):
    if raw is None:
        return None
    raw = str(raw).strip()
    if not raw:
        return None
    try:
        if ":" in raw:
            parts = [float(p) for p in raw.split(":")]
            if len(parts) == 2:
                return parts[0] * 60 + parts[1]
            if len(parts) == 3:
                return parts[0] * 3600 + parts[1] * 60 + parts[2]
            return None
        return float(raw) * 60
    except ValueError:
        return None


def _fmt_clock(seconds):
    seconds = int(round(seconds))
    if seconds >= 3600:
        return f"{seconds // 3600}:{(seconds % 3600) // 60:02d}:{seconds % 60:02d}"
    return f"{seconds // 60}:{seconds % 60:02d}"


def _race_splits(v, fmt):
    seconds = _parse_time_text(v["Target time"])
    if seconds is None or seconds <= 0:
        return None
    distances = {"5K": 5.0, "10K": 10.0, "Half marathon": 21.0975,
                 "Marathon": 42.195}
    distance = v["Custom distance (km)"] or distances[v["Distance"]]
    if distance <= 0:
        return None
    neg = v.get("Negative split (%)") or 0
    if neg < 0 or neg >= 100:
        return None
    pace_km = seconds / distance
    if not neg:
        rows = [_fmt_clock(pace_km), _fmt_clock(pace_km * 1.609344)]
        for mark in (5, 10, 15, 20, 25, 30, 35, 40):
            rows.append(_fmt_clock(pace_km * mark)
                        if mark < distance else "—")
        rows.append(_fmt_clock(seconds / 2))
        rows.append(_fmt_clock(seconds))
        return (_fmt_clock(seconds), f"for {distance:g} km", rows,
                "Even splits — the steady way to run it.")
    # two-pace model: first-half pace p1, second-half p2 = p1(1 − s),
    # solved so the halves still sum to the target time
    p1 = 2 * seconds / (distance * (2 - neg / 100))
    p2 = p1 * (1 - neg / 100)
    half = distance / 2

    def cum(km):
        return p1 * km if km <= half else p1 * half + p2 * (km - half)

    note = (f"Negative split: the second half runs {neg:g}% faster "
            "than the first — start controlled, wind it up. Assumes a "
            "flat course.")
    if distance == 5.0:
        names = ["1st-half pace /km", "2nd-half pace /km", "1 km",
                 "2 km", "3 km", "4 km", "5 km", "Halfway", "Finish"]
        rows = [_fmt_clock(p1), _fmt_clock(p2)] + \
            [_fmt_clock(cum(k)) for k in (1, 2, 3, 4, 5)] + \
            [_fmt_clock(cum(half)), _fmt_clock(seconds)]
        return (_fmt_clock(seconds), "for 5 km", rows, note, names)
    rows = [f"{_fmt_clock(p1)} / {_fmt_clock(p2)}",
            _fmt_clock(pace_km * 1.609344)]
    for mark in (5, 10, 15, 20, 25, 30, 35, 40):
        rows.append(_fmt_clock(cum(mark)) if mark < distance else "—")
    rows.append(_fmt_clock(cum(half)))
    rows.append(_fmt_clock(seconds))
    return (_fmt_clock(seconds), f"for {distance:g} km", rows, note)


def _fantasy_points(v, fmt):
    def val(label):
        return v[label] or 0

    scoring = v["Scoring"]
    reception_pts = {"Standard": 0, "Half PPR": 0.5, "PPR": 1.0}[scoring]
    passing = val("Passing yards") * 0.04 + val("Passing TDs") * 4 \
        - val("Interceptions thrown") * 2
    rushing = val("Rushing yards") * 0.1 + val("Rushing TDs") * 6
    receiving = val("Receiving yards") * 0.1 + val("Receiving TDs") * 6 \
        + val("Receptions") * reception_pts
    # standard kicker scoring: 3 / 4 / 5 by field-goal distance,
    # 1 per PAT, −1 per missed kick of either kind
    kicking = val("FG 0–39") * 3 + val("FG 40–49") * 4 \
        + val("FG 50+") * 5 + val("PAT made") - val("Kicks missed")
    turnovers = -val("Fumbles lost") * 2
    total = passing + rushing + receiving + kicking + turnovers
    return (f"{total:.1f}", "fantasy points",
            [f"{passing:.1f}", f"{rushing:.1f}", f"{receiving:.1f}",
             f"{kicking:.1f}", f"{turnovers:.1f}", f"{total:.1f}"],
            f"{scoring} scoring: 25 pass yds = 1 pt, INTs and fumbles "
            "−2; kickers 3/4/5 per FG by distance, PAT 1, misses −1.")


SPORT_CALCULATORS["Race Splits"] = {
    "fields": [choice("Distance", ["5K", "10K", "Half marathon", "Marathon"],
                      "10K"),
               text("Target time", "52:12"),
               num("Custom distance (km)", optional=True),
               num("Negative split (%)", optional=True)],
    "rows": ["Pace per km", "Pace per mile", "5 km", "10 km", "15 km",
             "20 km", "25 km", "30 km", "35 km", "40 km", "Halfway",
             "Finish"],
    "compute": _race_splits,
    "about": "Split times for a target finish — what the clock "
             "should say at each marker. Add a negative-split % to "
             "plan a faster second half (5K gets per-km splits).",
}
SPORT_CALCULATORS["Fantasy Points"] = {
    "fields": [choice("Scoring", ["Standard", "Half PPR", "PPR"], "PPR"),
               num("Passing yards", optional=True),
               num("Passing TDs", optional=True),
               num("Interceptions thrown", optional=True),
               num("Rushing yards", optional=True),
               num("Rushing TDs", optional=True),
               num("Receptions", optional=True),
               num("Receiving yards", optional=True),
               num("Receiving TDs", optional=True),
               num("Fumbles lost", optional=True),
               num("FG 0–39", optional=True),
               num("FG 40–49", optional=True),
               num("FG 50+", optional=True),
               num("PAT made", optional=True),
               num("Kicks missed", optional=True)],
    "rows": ["Passing", "Rushing", "Receiving", "Kicking", "Turnovers",
             "Total"],
    "compute": _fantasy_points,
    "about": "NFL fantasy points for a stat line, in Standard, Half "
             "PPR or full PPR scoring — kickers included.",
}


# ---------------------------------------------------------------------------
# Formula lines (shown with the user's own numbers substituted in)
# ---------------------------------------------------------------------------

FORMULAS = {
    "BMI": "BMI = {Weight (kg)} ÷ ({Height (cm)} ÷ 100)²",
    "BMR & TDEE": "TDEE = Mifflin-St Jeor BMR × the {Activity level} activity factor",
    "Body Fat": "US Navy log formula from neck, waist and height",
    "Ideal Weight": "Devine: base weight + 2.3 kg per inch over 5 ft",
    "Macros": "{Daily calories (kcal)} kcal split as {Split}",
    "Protein": "{Weight (kg)} kg × the {Goal} protein rate",
    "Water Intake": "35 ml × {Weight (kg)} kg, + 0.35 L per 30 min of exercise",
    "One-Rep Max": "Epley: {Weight lifted (kg)} × (1 + {Reps} ÷ 30)",
    "Compound Interest": "Balance = £{Starting amount (£)} grown monthly at {Annual return (%)}% over {Years} years",
    "Savings Goal": "Monthly payment to reach £{Target (£)} in {Years} years at {Annual return (%)}%",
    "Salary Converter": "Annual = hourly × {Hours per week} h/week × 52 weeks",
    "Percentage": "{Calculation}: {First value} and {Second value}",
    "Tip & Split": "£{Bill (£)} + {Tip (%)}%, split {People} ways",
    "Discount & VAT": "Discounts stack multiplicatively; VAT at "
                      "{Rate (%)}% — add: net × (1 + rate), "
                      "remove: gross ÷ (1 + rate)",
    "Loan Payment": "£{Loan amount (£)} over {Years} years at {Annual rate (%)}% (annuity formula)",
    "ROI & CAGR": "ROI = profit ÷ invested; CAGR = (returned ÷ "
                  "invested)^(1 ÷ years) − 1, when years are given",
    "Pay Rise": "{Current salary (£)} × {Rise (%)}% rise",
    "Rule of 72": "Years to double ≈ 72 ÷ {Annual return (%)}",
    "Inflation": "£{Amount (£)} × (1 + {Inflation (%)}%)^{Years}",
    "Mortgage": "Loan £{Price (£)} − £{Deposit (£)}, {Years} years at {Annual rate (%)}%",
    "Unit Price": "£{Price (£)} ÷ {Size} {Size unit}",
    "Race Predictor": "Riegel: T2 = T1 × (D2 ÷ D1)^1.06",
    "VO2 Max": "Daniels & Gilbert from {Distance (km)} km in {Time (minutes)} min",
    "Heart Rate Zones": "Karvonen: max HR = 220 − {Age}; zones from resting {Resting heart rate}",
    "Calories Burned": "{Activity} METs × {Weight (kg)} kg × {Minutes} minutes",
    "Elo Rating": "Expected = 1 ÷ (1 + 10^(({Opponent rating} − {Your rating}) ÷ 400)), K = {K factor}",
    "Passer Rating": "NFL formula: {Completions}/{Attempts}, {Yards} yds, {Touchdowns} TD, {Interceptions} INT",
    "Pace": "{Distance (km)} km — pace per km and per mile",
    "Race Splits": "Cumulative splits for {Distance} in {Target time} "
                   "— even, unless a negative-split % is set",
    "Fantasy Points": "{Scoring} scoring",
    "Grams to Cups": "{Ingredient} — grams per US cup from its density",
    "Oven Temperature": "°F = °C × 9/5 + 32 · Gas Mark from the "
                        "standard table",
    "Recipe Scaler": "Every quantity × the scale factor — the "
                     "multiplier, or the pan-area ratio in pan mode",
    "Rice & Pasta": "{Food}: rice cooks to ×2.9, pasta to ×2.3 of dry weight",
    "Statistics": "Mean, median and spread of the numbers given",
    "Quadratic Solver": "x = (−{b} ± √({b}² − 4·{a}·{c})) ÷ 2·{a}",
    "Ohm's Law": "V = I × R · P = V × I",
    "Filament & Spool": "{Filament used (g)} g of {Material}; length = weight ÷ (density × 2.4053 g per metre)",
    "Voltage Divider": "Vout = {Input voltage (V)} × {R2 (Ω)} ÷ ({R1 (Ω)} + {R2 (Ω)})",
    "LED Resistor": "R = ({Supply (V)} − LED drop) ÷ ({Current (mA)} mA)",
    "Electricity Cost": "{Power (W)} W × {Hours per day} h/day at {Price per kWh (p)}p per kWh",
    "Paint Calculator": "Walls = 2 × ({Room length (m)} + {Room width (m)}) × {Ceiling height (m)}, less 10%",
    "Concrete Calculator": "{Length (m)} × {Width (m)} × {Depth (cm)} cm deep",
    "Days Between": "{From} → {To}",
    "Add or Subtract Days": "{Start date} ± {Days} {Counting}",
    "Age Calculator": "{Date of birth} → {On date}",
    "Time Zones": "{Time (HH:MM)} {From zone} → {To zone}",
}

# Fields that get a what-if slider under their entry: (calculator, field)
SLIDERS = {
    # (calculator, field) -> (min, max, step): steps keep dragged values
    # clean (whole years, quarter-point rates) instead of 200-step mush
    ("Compound Interest", "Annual return (%)"): (0, 20, 0.25),
    ("Compound Interest", "Years"): (1, 40, 1),
    ("Savings Goal", "Annual return (%)"): (0, 20, 0.25),
    ("Savings Goal", "Years"): (1, 40, 1),
    ("Loan Payment", "Annual rate (%)"): (0, 20, 0.25),
    ("Loan Payment", "Years"): (1, 40, 1),
    ("Mortgage", "Annual rate (%)"): (0, 15, 0.25),
    ("Mortgage", "Years"): (5, 40, 1),
    ("BMI", "Weight (kg)"): (30, 200, 0.5),
    ("BMI", "Height (cm)"): (120, 220, 1),
    ("Macros", "Daily calories (kcal)"): (1000, 5000, 10),
    ("Protein", "Weight (kg)"): (30, 200, 0.5),
    ("Water Intake", "Weight (kg)"): (30, 200, 0.5),
    ("Inflation", "Inflation (%)"): (0, 20, 0.25),
    ("Inflation", "Years"): (1, 50, 1),
    ("Rule of 72", "Annual return (%)"): (1, 30, 0.25),
    ("Pay Rise", "Rise (%)"): (0, 30, 0.5),
    ("Discount & VAT", "Discount (%)"): (0, 90, 1),
    ("Tip & Split", "Tip (%)"): (0, 40, 1),
    ("Discount & VAT", "Rate (%)"): (0, 30, 0.5),
    ("ROI & CAGR", "Years held (optional)"): (1, 40, 1),
}


# ------------------------------------------------------- roadmap additions
# From the second audit's roadmap: UK-focused money tools, more charts,
# and the most useful missing calculators in each mode.

# UK student loan plans, 2025/26: threshold (£/yr), repayment rate and
# years from the first April repayment until the balance is written off.
# Shared by UK Take-Home Pay and the Student Loan Projector so the two
# can never disagree. (Plan 1's real write-off also depends on when the
# loan was taken out — 25 years is the post-2006 England/Wales rule,
# simplified here; Plan 2/4/Postgraduate are 30 years, Plan 5 is 40.)
STUDENT_LOANS = {
    "Plan 1": {"threshold": 26065, "rate": 0.09, "write_off": 25},
    "Plan 2": {"threshold": 28470, "rate": 0.09, "write_off": 30},
    "Plan 4": {"threshold": 32745, "rate": 0.09, "write_off": 30},
    "Plan 5": {"threshold": 25000, "rate": 0.09, "write_off": 40},
    "Postgraduate": {"threshold": 21000, "rate": 0.06, "write_off": 30},
}

# Scottish income tax 2025/26, as (upper limit of taxable income, rate)
# — taxable income is pay above the personal allowance. Source: the
# Scottish Rates Resolution S6M-16531 and gov.scot "Scottish Income Tax:
# rates and bands" (starter 19% to £2,827 of taxable income, basic 20%
# to £14,921, intermediate 21% to £31,092, higher 42% to £62,430,
# advanced 45% to £125,140, top 48% above). National Insurance is
# UK-wide, so Scotland only changes the income tax slice.
SCOTLAND_BANDS_2025_26 = [(2827, 0.19), (14921, 0.20), (31092, 0.21),
                          (62430, 0.42), (125140, 0.45),
                          (float("inf"), 0.48)]


def _income_tax_2025_26(pay, region):
    """Income tax on `pay` (after pension, before NI/loan) for 2025/26."""
    allowance = 12570.0
    if pay > 100000:
        allowance = max(0.0, 12570.0 - (pay - 100000) / 2)
    taxable = max(0.0, pay - allowance)
    if region == "Scotland":
        tax, prev = 0.0, 0.0
        for limit, rate in SCOTLAND_BANDS_2025_26:
            if taxable > prev:
                tax += (min(taxable, limit) - prev) * rate
            prev = limit
        return tax
    tax = min(taxable, 37700) * 0.20
    limit_40 = 125140 - allowance
    if taxable > 37700:
        tax += (min(taxable, limit_40) - 37700) * 0.40
    if taxable > limit_40:
        tax += (taxable - limit_40) * 0.45
    return tax


def _ni_2025_26(pay):
    ni = 0.0
    if pay > 12570:
        ni += (min(pay, 50270) - 12570) * 0.08
    if pay > 50270:
        ni += (pay - 50270) * 0.02
    return ni


def _take_home(v, fmt):
    salary = v["Gross salary (£)"]
    pension_pct = v["Pension (%)"] or 0
    plan = v["Student loan"]
    region = v.get("Region") or "England, Wales & NI"
    bonus = v.get("Bonus / extra pay (£)") or 0
    if not salary or salary <= 0 or pension_pct < 0 or pension_pct > 100:
        return None
    if bonus < 0:
        return None
    pension = salary * pension_pct / 100
    pay = salary - pension  # salary-sacrifice style: before tax and NI

    def deductions(amount):
        tax = _income_tax_2025_26(amount, region)
        ni = _ni_2025_26(amount)
        loan = 0.0
        if plan in STUDENT_LOANS:
            spec = STUDENT_LOANS[plan]
            loan = max(0.0, amount - spec["threshold"]) * spec["rate"]
        return tax, ni, loan

    tax, ni, loan = deductions(pay)
    net = pay - tax - ni - loan
    rows = [money(salary), money(pension), money(tax), money(ni),
            money(loan), money(net), money(net / 12),
            f"{net / salary * 100:.1f}%"]
    if bonus:
        # the bonus is extra pay on top: pension stays as set on the
        # base salary, everything else is re-run at salary + bonus and
        # the difference is what the bonus really pays
        tax2, ni2, loan2 = deductions(pay + bonus)
        net2 = pay + bonus - tax2 - ni2 - loan2
        kept = net2 - net
        rows += [money(kept), f"{(bonus - kept) / bonus * 100:.1f}%"]
    else:
        rows += ["— (no bonus given)", "—"]
    if region == "Scotland":
        note = ("Scotland rates for 2025/26 (NI is UK-wide) · "
                "pension as salary sacrifice")
    else:
        note = ("England, Wales & NI rates for 2025/26 · "
                "pension as salary sacrifice")
    return money(net / 12), "per month", rows, note


def _stamp_duty(v, fmt):
    price = v["Property price (£)"]
    if not price or price <= 0:
        return None

    def tax_on(bands):
        tax, prev = 0.0, 0.0
        for limit, rate in bands:
            if price > prev:
                tax += (min(price, limit) - prev) * rate
            prev = limit
        return tax

    standard = [(125000, 0.0), (250000, 0.02), (925000, 0.05),
                (1500000, 0.10), (float("inf"), 0.12)]
    tax = tax_on(standard)
    relief = "standard rates"
    if v["Buyer"] == "First-time buyer" and price <= 500000:
        tax = tax_on([(300000, 0.0), (500000, 0.05), (float("inf"), 0.05)])
        relief = "first-time buyer relief"
    rows = [money(tax), f"{tax / price * 100:.2f}%", money(price)]
    return money(tax), "due", rows, \
        f"England & Northern Ireland residential SDLT, {relief} (April 2025 bands)"


def _break_even(v, fmt):
    import math
    fixed = v["Fixed costs (£)"]
    price = v["Price per unit (£)"]
    variable = v["Variable cost per unit (£)"]
    if None in (fixed, price, variable) or price <= variable \
            or price <= 0 or fixed < 0:
        return None
    contribution = price - variable
    units = math.ceil(fixed / contribution)
    rows = [f"{units:,}", money(units * price), money(contribution),
            f"{contribution / price * 100:.1f}%"]
    return f"{units:,}", "units", rows, \
        "Sell this many before the first penny of profit"


def _credit_card(v, fmt):
    balance = v["Balance (£)"]
    apr = v["APR (%)"]
    payment = v["Monthly payment (£)"]
    if not balance or apr is None or not payment or balance <= 0 \
            or payment <= 0 or apr < 0:
        return None
    i = apr / 100 / 12
    if payment <= balance * i:
        return None  # payment doesn't cover the first month's interest
    months, total_interest, total_paid, bal = 0, 0.0, 0.0, balance
    while bal > 0 and months < 1200:
        interest = bal * i
        due = min(payment, bal + interest)
        total_interest += interest
        total_paid += due
        bal = bal + interest - due
        months += 1
    if months >= 1200:
        return None
    rows = [f"{months}", money(total_interest), money(total_paid),
            f"{months // 12} years {months % 12} months"]
    return f"{months}", "months", rows, \
        "Fixed payment each month — paying more early saves the most interest"


def _plate_loader(v, fmt):
    target = v["Target weight (kg)"]
    bar = float(v["Bar"].split()[0])
    if not target or target <= bar:
        return None
    # work in quarter-kilos so the greedy split is exact
    per_side_q = round((target - bar) / 2 / 0.25)
    plates_q = [100, 80, 60, 40, 20, 10, 5, 2, 1]  # 25 kg down to 0.25 kg
    used, remaining = [], per_side_q
    for plate in plates_q:
        count, remaining = divmod(remaining, plate)
        if count:
            used.append((plate / 4, count))
    loaded_q = round(bar / 0.25) + 2 * (per_side_q - remaining)
    loaded = loaded_q / 4
    plates_text = " + ".join(f"{p:g}" + (f" ×{c}" if c > 1 else "")
                             for p, c in used) or "bar only"
    rows = [plates_text, f"{loaded:g} kg", f"{loaded - target:+g} kg",
            f"{sum(c for _p, c in used)} per side"]
    return plates_text, "per side", rows, \
        "Standard plates, heaviest first — the same plate twice means a pair"


def _sleep_cycle(v, fmt):
    import re as _re
    import datetime as _d
    match = _re.fullmatch(r"(\d{1,2}):(\d{2})", (v["Time (HH:MM)"] or "").strip())
    if not match:
        return None
    hour, minute = int(match.group(1)), int(match.group(2))
    if hour > 23 or minute > 59:
        return None
    base = _d.datetime(2000, 1, 2, hour, minute)
    rows = []
    for cycles in (6, 5, 4):
        delta = _d.timedelta(minutes=cycles * 90 + 15)
        moment = base - delta if v["Calculate"] == "I need to wake at" \
            else base + delta
        rows.append(moment.strftime("%H:%M"))
    rows.append("15 min allowed to fall asleep")
    label = "in bed by" if v["Calculate"] == "I need to wake at" else "wake at"
    return rows[0], label, rows, \
        "Sleep runs in ~90-minute cycles — waking at a cycle boundary feels easier"


def _base_convert(v, fmt):
    raw = (v["Value"] or "").strip().replace(" ", "")
    base = {"Binary (2)": 2, "Octal (8)": 8, "Decimal (10)": 10,
            "Hexadecimal (16)": 16}[v["From base"]]
    lowered = raw.lower()
    # only strip the prefix that belongs to the selected base — "0b1"
    # is a perfectly good hexadecimal number (177), not binary with a
    # stray prefix
    own_prefix = {2: "0b", 8: "0o", 16: "0x"}.get(base)
    if own_prefix and lowered.startswith(own_prefix):
        raw = raw[2:]
    if not raw:
        return None
    try:
        number = int(raw, base)
    except ValueError:
        return None
    rows = [format(number, "b"), format(number, "o"), str(number),
            format(number, "X")]
    return str(number), "decimal", rows, "The same value in the four bases"


def _gcd_lcm(v, fmt):
    import math
    a, b = v["a"], v["b"]
    if a is None or b is None:
        return None
    a, b = int(a), int(b)
    g = math.gcd(a, b)
    lcm = abs(a * b) // g if g else 0
    rows = [str(g), str(lcm), str(abs(a * b)), "Yes" if g == 1 else "No"]
    return str(g), "GCD", rows, "For two numbers, GCD × LCM = a × b"


def _combinations(v, fmt):
    import math
    import sys
    n, r = v["n"], v["r"]
    if n is None or r is None or n < 0 or r < 0 or r > n or n > 10000:
        return None
    n, r = int(n), int(r)
    # 10000! has ~35,660 digits — past Python 3.11's default 4,300-digit
    # int-to-string limit, so raise it just for this formatting
    old_limit = sys.get_int_max_str_digits()
    try:
        if old_limit < 40000:
            sys.set_int_max_str_digits(40000)
        rows = [f"{math.comb(n, r):,}", f"{math.perm(n, r):,}",
                f"{math.factorial(r):,}", f"{math.factorial(n):,}"]
        headline = f"{math.comb(n, r):,}"
    finally:
        if old_limit < 40000:
            sys.set_int_max_str_digits(old_limit)
    return headline, "combinations", rows, \
        "nCr ignores order (lottery, committees); nPr counts it (podiums, codes)"


def _battery_runtime(v, fmt):
    capacity = v["Capacity (mAh)"]
    load = v["Load (mA)"]
    efficiency = v["Efficiency (%)"]
    efficiency = 85.0 if efficiency is None else efficiency
    volts = v["Voltage (V)"]
    if not capacity or not load or capacity <= 0 or load <= 0:
        return None
    if efficiency <= 0 or efficiency > 100 or \
            (volts is not None and volts < 0):
        return None
    hours = capacity * efficiency / 100 / load
    rows = [f"{hours:,.2f} h", f"{hours / 24:,.2f}",
            f"{capacity * volts / 1000:,.2f} Wh" if volts else "—",
            f"{efficiency:g}%"]
    return f"{hours:,.1f}", "hours", rows, \
        "Nameplate capacity is optimistic — 85% efficiency assumed if blank"


def _awg(v, fmt):
    import math
    awg = v["AWG"]
    if awg is None or awg < 0 or awg > 40:
        return None
    diameter = 0.127 * 92 ** ((36 - awg) / 39)
    area = math.pi * diameter ** 2 / 4
    rows = [f"{diameter:.3f} mm", f"{area:.3f} mm²",
            f"{17.24 / area:,.2f} Ω/km", f"{area * 8.89:,.1f} g/m"]
    return f"{area:.2f}", "mm²", rows, \
        "Solid copper — diameter from the AWG geometric series"


def _print_job_cost(v, fmt):
    used = v["Filament used (g)"]
    price = v["Spool price (£)"]
    spool = v["Spool weight (g)"] or 1000
    hours = v["Print time (hours)"]
    watts = v["Printer power (W)"] or 0
    rate = v["Electricity (p/kWh)"]
    rate = 24.5 if rate is None else rate
    failure = v.get("Failure rate (%)") or 0
    depreciation_rate = v.get("Printer depreciation (£/hr)") or 0
    if not used or not price or not hours or used <= 0 or spool <= 0 \
            or hours <= 0:
        return None
    if failure < 0 or failure >= 100 or depreciation_rate < 0:
        return None
    filament = price * used / spool
    electricity = watts / 1000 * hours * rate / 100
    depreciation = depreciation_rate * hours
    subtotal = filament + electricity + depreciation
    # the honest figure: failed prints cost the same as good ones, so
    # the cost of one successful print carries its share of failures
    per_good = subtotal / (1 - failure / 100)
    rows = [money(filament), money(electricity), money(depreciation),
            money(per_good)]
    return money(per_good), "per successful print", rows, \
        "Filament, electricity and depreciation, spread over the prints that succeed"


def _fuel_economy(v, fmt):
    value = v["Value"]
    if not value or value <= 0:
        return None
    given = v["Given in"]
    if given == "UK mpg":
        per_100 = 282.4807 / value
    elif given == "US mpg":
        per_100 = 235.2146 / value
    elif given == "L/100 km":
        per_100 = value
    else:
        per_100 = 100 / value
    rows = [f"{282.4807 / per_100:.1f}", f"{235.2146 / per_100:.1f}",
            f"{per_100:.2f}", f"{100 / per_100:.2f}"]
    return f"{per_100:.1f}", "L/100 km", rows, \
        "UK gallon 4.546 litres, US gallon 3.785 — the two mpgs are not the same"


def _balance_chart(amount, rate, years, monthly):
    """Remaining-balance line for a repayment loan or mortgage."""
    if amount is None or rate is None or years is None or years <= 0 \
            or years > 100 or monthly is None:
        return None
    i = rate / 100 / 12
    n = int(years * 12)
    points = [(0.0, float(amount))]
    balance = float(amount)
    for month in range(1, n + 1):
        balance = balance * (1 + i) - monthly
        if month % 12 == 0 or month == n:
            points.append((month / 12, max(balance, 0.0)))
    return {"type": "line", "y_format": "money", "x_unit": "years",
            "series": [{"points": points, "color": "accent",
                        "label": "Balance left"}]}


def _loan_balance_chart(v):
    result = _loan(v, None)
    if result is None:
        return None
    monthly = float(result[0].replace("£", "").replace(",", ""))
    return _balance_chart(v["Loan amount (£)"], v["Annual rate (%)"],
                          v["Years"], monthly)


def _mortgage_balance_chart(v):
    result = _mortgage(v, None)
    if result is None:
        return None
    monthly = float(result[0].replace("£", "").replace(",", "")) \
        + (v.get("Overpayment (£/month)") or 0)
    return _balance_chart(v["Price (£)"] - v["Deposit (£)"],
                          v["Annual rate (%)"], v["Years"], monthly)


def _inflation_chart(v):
    amount = v["Amount (£)"]
    rate, years = v["Inflation (%)"], v["Years"]
    if not amount or rate is None or not years or years <= 0 or years > 100 \
            or rate <= -100:
        return None
    steps = [t for t in range(0, int(years) + 1)]
    cost = [(t, amount * (1 + rate / 100) ** t) for t in steps]
    value = [(t, amount / (1 + rate / 100) ** t) for t in steps]
    return {"type": "line", "y_format": "money", "x_unit": "years",
            "series": [{"points": cost, "color": "accent",
                        "label": "Basket costs"},
                       {"points": value, "color": "#ff453a",
                        "label": "Cash is worth"}]}


def _quadratic_chart(v):
    import math
    a, b, c = v["a"], v["b"], v["c"]
    if a is None or b is None or c is None or a == 0:
        return None
    vertex_x = -b / (2 * a)
    span = 6.0
    disc = b * b - 4 * a * c
    if disc >= 0:
        root = math.sqrt(disc)
        span = max(span, abs((-b + root) / (2 * a) - vertex_x) * 1.6,
                   abs((-b - root) / (2 * a) - vertex_x) * 1.6)
    points = [(vertex_x - span + 2 * span * i / 40,
               a * (vertex_x - span + 2 * span * i / 40) ** 2
               + b * (vertex_x - span + 2 * span * i / 40) + c)
              for i in range(41)]
    return {"type": "line", "hline": (0, "x-axis"),
            "series": [{"points": points, "color": "accent", "label": "y"}]}


MONEY_CALCULATORS["UK Take-Home Pay"] = {
    "fields": [num("Gross salary (£)"), num("Pension (%)", optional=True),
               choice("Student loan", ["None", "Plan 1", "Plan 2", "Plan 4",
                                       "Plan 5", "Postgraduate"], "None"),
               choice("Region", ["England, Wales & NI", "Scotland"],
                      "England, Wales & NI"),
               num("Bonus / extra pay (£)", optional=True)],
    "rows": ["Gross salary", "Pension", "Income tax", "National Insurance",
             "Student loan", "Take-home (year)", "Take-home (month)",
             "You keep", "Of the bonus you keep", "Bonus marginal rate"],
    "compute": _take_home,
    "about": "What a salary actually pays after income tax, National "
             "Insurance, an optional pension and student loan — 2025/26 "
             "rates for England, Wales & NI or Scotland, pension treated "
             "as salary sacrifice. Add a bonus to see what a bonus "
             "really pays after its marginal tax, NI and loan slice. "
             "The number to compare graduate schemes with.",
}
MONEY_CALCULATORS["Stamp Duty"] = {
    "fields": [num("Property price (£)"),
               choice("Buyer", ["Standard", "First-time buyer"], "Standard")],
    "rows": ["SDLT due", "Effective rate", "Price"],
    "compute": _stamp_duty,
    "about": "Stamp Duty Land Tax on a residential purchase in England "
             "or Northern Ireland, at the April 2025 bands, with first-time "
             "buyer relief when it applies.",
}
MONEY_CALCULATORS["Break-Even"] = {
    "fields": [num("Fixed costs (£)"), num("Price per unit (£)"),
               num("Variable cost per unit (£)")],
    "rows": ["Break-even units", "Break-even revenue",
             "Contribution per unit", "Contribution margin"],
    "compute": _break_even,
    "about": "How many units a side project or product has to sell before "
             "it covers its fixed costs — priced from the contribution "
             "each sale makes.",
}
MONEY_CALCULATORS["Credit Card Payoff"] = {
    "fields": [num("Balance (£)"), num("APR (%)"),
               num("Monthly payment (£)")],
    "rows": ["Months to clear", "Total interest", "Total paid", "Time"],
    "compute": _credit_card,
    "about": "How long a card balance takes to clear on a fixed monthly "
             "payment, and what the interest adds up to. Blank means the "
             "payment doesn't cover the first month's interest.",
}
SPORT_CALCULATORS["Plate Loader"] = {
    "fields": [num("Target weight (kg)"),
               choice("Bar", ["20 kg", "15 kg", "10 kg"], "20 kg")],
    "rows": ["Plates per side", "Loaded weight", "Difference", "Plate count"],
    "compute": _plate_loader,
    "about": "The plates to load on each side of the bar for a target "
             "weight — standard plates from 25 kg down to 0.25 kg, heaviest "
             "first, so there's no gym maths between sets.",
}
BODY_CALCULATORS["Sleep Cycles"] = {
    "fields": [choice("Calculate", ["I need to wake at",
                                    "I'm going to sleep at"]),
               text("Time (HH:MM)")],
    "rows": ["6 cycles (9 h)", "5 cycles (7½ h)", "4 cycles (6 h)",
             "Falling asleep"],
    "compute": _sleep_cycle,
    "about": "Bedtimes (or wake times) that land on the end of a 90-minute "
             "sleep cycle, with 15 minutes allowed to fall asleep — waking "
             "mid-cycle is what makes mornings feel rough.",
}
# Percentage is arithmetic, not money — rehoused from Money
# (audit #5 tidy; state keys remap on load)
MATHS_CALCULATORS["Percentage"] = MONEY_CALCULATORS.pop("Percentage")
MATHS_CALCULATORS["Base Converter"] = {
    "fields": [text("Value"),
               choice("From base", ["Decimal (10)", "Binary (2)",
                                    "Octal (8)", "Hexadecimal (16)"])],
    "rows": ["Binary", "Octal", "Decimal", "Hexadecimal"],
    "compute": _base_convert,
    "about": "One value in binary, octal, decimal and hexadecimal — for "
             "computing work where the base keeps changing.",
}
MATHS_CALCULATORS["GCD & LCM"] = {
    "fields": [num("a"), num("b")],
    "rows": ["GCD", "LCM", "a × b", "Coprime"],
    "compute": _gcd_lcm,
    "about": "Greatest common divisor and least common multiple of two "
             "whole numbers, and whether they're coprime.",
}
MATHS_CALCULATORS["Combinations"] = {
    "fields": [num("n"), num("r")],
    "rows": ["nCr (combinations)", "nPr (permutations)", "r!", "n!"],
    "compute": _combinations,
    "about": "Ways to choose r from n — combinations when order doesn't "
             "matter, permutations when it does.",
}
WORKSHOP_CALCULATORS["Battery Runtime"] = {
    "fields": [num("Capacity (mAh)"), num("Load (mA)"),
               num("Efficiency (%)", optional=True),
               num("Voltage (V)", optional=True)],
    "rows": ["Runtime", "In days", "Energy", "Efficiency used"],
    "compute": _battery_runtime,
    "about": "How long a battery or power bank lasts under a steady load, "
             "with an efficiency haircut — nameplate capacity is measured "
             "in conditions your project won't see.",
}
WORKSHOP_CALCULATORS["Wire Gauge (AWG)"] = {
    "fields": [num("AWG")],
    "rows": ["Diameter", "Cross-section", "Resistance (copper)",
             "Copper weight"],
    "compute": _awg,
    "about": "American Wire Gauge to millimetres: diameter, cross-section "
             "and the resistance of solid copper wire per kilometre.",
}
WORKSHOP_CALCULATORS["Print Job Cost"] = {
    "fields": [num("Filament used (g)"), num("Spool price (£)"),
               num("Spool weight (g)", "1000"), num("Print time (hours)"),
               num("Printer power (W)", optional=True),
               num("Electricity (p/kWh)", optional=True),
               num("Failure rate (%)", optional=True),
               num("Printer depreciation (£/hr)", optional=True)],
    "rows": ["Filament cost", "Electricity cost", "Depreciation",
             "Cost per successful print"],
    "compute": _print_job_cost,
    "about": "The honest cost of one 3D print: filament at spool price "
             "plus the electricity, at your rate (24.5p/kWh if blank). "
             "Add a failure rate and a depreciation rate (printer price "
             "÷ its expected life in hours) and the headline becomes "
             "what one successful print really costs.",
}
WORKSHOP_CALCULATORS["Fuel Economy"] = {
    "fields": [choice("Given in", ["UK mpg", "US mpg", "L/100 km",
                                   "km/L"]),
               num("Value")],
    "rows": ["UK mpg", "US mpg", "L/100 km", "km/L"],
    "compute": _fuel_economy,
    "about": "Fuel economy in all four dialects at once — UK and US mpg "
             "differ because the gallons do, which catches out a lot of "
             "imported car figures.",
}

MONEY_CALCULATORS["Loan Payment"]["chart"] = _loan_balance_chart
MONEY_CALCULATORS["Mortgage"]["chart"] = _mortgage_balance_chart
MONEY_CALCULATORS["Inflation"]["chart"] = _inflation_chart
MATHS_CALCULATORS["Quadratic Solver"]["chart"] = _quadratic_chart

FORMULAS.update({
    "UK Take-Home Pay": "Tax and NI on {Gross salary (£)} after the personal allowance",
    "Stamp Duty": "Banded SDLT on {Property price (£)} — each slice taxed at its own rate",
    "Break-Even": "Units = {Fixed costs (£)} ÷ ({Price per unit (£)} − {Variable cost per unit (£)})",
    "Credit Card Payoff": "Balance {Balance (£)} at {APR (%)}% APR, paying {Monthly payment (£)} a month",
})


# ------------------------------------------------------- everything build
# Resistor finder with a drawn resistor, HR zone chart, and the Dev mode.

RESISTOR_HEX = {"Black": "#26262a", "Brown": "#8b4513", "Red": "#e03131",
                "Orange": "#f76707", "Yellow": "#ffd43b", "Green": "#2f9e44",
                "Blue": "#1971c2", "Violet": "#7048e8", "Grey": "#868e96",
                "White": "#f1f3f5", "Gold": "#d4a017", "Silver": "#c0c0c0"}
_DIGIT_COLOURS = {digit: name for name, digit in RESISTOR_DIGITS.items()}
_MULT_COLOURS = {2: "Red", 1: "Brown", 0: "Black", -1: "Gold",
                 -2: "Silver", 3: "Orange", 4: "Yellow", 5: "Green",
                 6: "Blue", 7: "Violet", 8: "Grey", 9: "White"}


def _resistor_bands(ohms):
    """(band colour names, rounded value) for a resistance, or None."""
    import math
    if not ohms or ohms <= 0:
        return None
    exponent = math.floor(math.log10(ohms)) - 1
    digits = int(round(ohms / 10 ** exponent))
    if digits >= 100:
        digits //= 10
        exponent += 1
    if exponent not in _MULT_COLOURS or digits < 10:
        return None
    d1, d2 = divmod(digits, 10)
    return [_DIGIT_COLOURS[d1], _DIGIT_COLOURS[d2],
            _MULT_COLOURS[exponent]], digits * 10 ** exponent


def _resistor_finder(v, fmt):
    ohms = v["Resistance (Ω)"]
    found = _resistor_bands(ohms)
    if found is None:
        return None
    bands, actual = found
    tolerance = "Gold" if "gold" in v["Tolerance"] else "Brown"
    shown = _resistor({"Band 1": bands[0], "Band 2": bands[1],
                       "Multiplier band": bands[2],
                       "Tolerance band": tolerance}, fmt)
    rows = [bands[0], bands[1], bands[2], tolerance, shown[0]]
    return shown[0], "", rows, \
        "Nearest 4-band marking — the value shown is what the bands read"


def _resistor_code(v, fmt):
    # Resistor Code and Resistor Finder were separate tools until
    # the compaction merge — the same 4-band code read in the two
    # directions. One tool now, with a direction switch; each
    # direction keeps its own rows (the finder's are returned as
    # dynamic row names)
    if v.get("Direction") == "Value → bands":
        out = _resistor_finder(v, fmt)
        if out is None:
            return None
        return out[0], out[1], out[2], out[3], \
            ["Band 1", "Band 2", "Multiplier band", "Tolerance band",
             "Bands read"]
    return _resistor(v, fmt)


def _resistor_code_chart(v):
    if v.get("Direction") == "Value → bands":
        return _resistor_finder_chart(v)
    return _resistor_chart(v)


def _resistor_chart(v):
    bands = [v["Band 1"], v["Band 2"], v["Multiplier band"],
             v["Tolerance band"]]
    # a "None" tolerance (±20%) means the resistor simply has no 4th
    # band — draw three bands rather than looking up a colour for it
    bands = [name for name in bands if name != "None"]
    return {"type": "resistor",
            "bands": [RESISTOR_HEX[name] for name in bands],
            "labels": bands}


def _resistor_finder_chart(v):
    found = _resistor_bands(v["Resistance (Ω)"])
    if found is None:
        return None
    bands, _actual = found
    tolerance = "Gold" if "gold" in v["Tolerance"] else "Brown"
    names = bands + [tolerance]
    return {"type": "resistor",
            "bands": [RESISTOR_HEX[name] for name in names],
            "labels": names}


def _hr_zones_chart(v):
    age, resting = v["Age"], v["Resting heart rate"]
    if not age or resting is None or age <= 0:
        return None
    max_hr = 220 - age
    hrr = max_hr - resting
    if hrr <= 0:
        return None
    colours = ["#64d2ff", "#2eb5a6", "#ffcc00", "#ff9f0a", "#ff453a"]
    items = [(f"Zone {i + 1}", resting + hrr * hi, colours[i])
             for i, hi in enumerate((0.6, 0.7, 0.8, 0.9, 1.0))]
    return {"type": "bars", "unit": " bpm", "items": items}


WORKSHOP_CALCULATORS["Resistor Code"]["compute"] = _resistor_code
WORKSHOP_CALCULATORS["Resistor Code"]["chart"] = _resistor_code_chart
SPORT_CALCULATORS["Heart Rate Zones"]["chart"] = _hr_zones_chart


# ---------------------------------------------------------------- Dev mode

def _colour_convert(v, fmt):
    import colorsys
    import re as _re
    raw = (v["Colour"] or "").strip()
    rgb_match = _re.fullmatch(
        r"rgb\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})\s*\)", raw, _re.I)
    if rgb_match:
        r, g, b = (int(rgb_match.group(i)) for i in (1, 2, 3))
    else:
        hexpart = raw.lstrip("#")
        if len(hexpart) == 3:
            hexpart = "".join(ch * 2 for ch in hexpart)
        if not _re.fullmatch(r"[0-9a-fA-F]{6}", hexpart or ""):
            return None
        r, g, b = (int(hexpart[i:i + 2], 16) for i in (0, 2, 4))
    if max(r, g, b) > 255:
        return None
    h, l, s = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
    luminance = (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255
    rows = [f"#{r:02X}{g:02X}{b:02X}", f"rgb({r}, {g}, {b})",
            f"hsl({h * 360:.0f}, {s * 100:.0f}%, {l * 100:.0f}%)",
            f"{luminance:.2f}"]
    return f"#{r:02X}{g:02X}{b:02X}", "", rows, \
        "Hex, RGB and HSL — luminance is the perceived brightness (0–1)"


def _unix_time(v, fmt):
    import datetime as _d
    raw = (v["Value"] or "").strip()
    if not raw:
        return None
    if v["Direction"] == "Timestamp → date & time":
        try:
            stamp = float(raw)
            moment = _d.datetime.fromtimestamp(stamp, _d.timezone.utc)
        except (ValueError, OverflowError, OSError):
            return None
        now = _d.datetime.now(_d.timezone.utc)
        delta = moment - now
        days = delta.days + delta.seconds / 86400
        relative = f"{abs(days):,.0f} days " + \
            ("from now" if days >= 0 else "ago")
        rows = [moment.strftime("%Y-%m-%d %H:%M:%S UTC"),
                moment.isoformat().replace("+00:00", "Z"),
                moment.strftime("%A"), relative]
        return moment.strftime("%Y-%m-%d %H:%M"), "UTC", rows, \
            "Unix timestamps count seconds since 1 Jan 1970, UTC"
    try:
        moment = _d.datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=_d.timezone.utc)
    stamp = int(moment.timestamp())
    rows = [str(stamp), f"{stamp * 1000:,}", moment.strftime("%A"),
            moment.strftime("%Y-%m-%d %H:%M:%S %Z")]
    return str(stamp), "seconds", rows, \
        "Dates without a time zone are read as UTC"


def _bitwise(v, fmt):
    a, b = v["A"], v["B"]
    if a is None or b is None:
        return None
    a, b = int(a), int(b)
    rows = [str(a & b), str(a | b), str(a ^ b), str(~a & 0xFFFF),
            str(a << 1), str(a >> 1), format(a & 0xFFFFFFFF, "032b"),
            format(b & 0xFFFFFFFF, "032b")]
    return str(a & b), "A AND B", rows, \
        "NOT is masked to 16 bits; binary rows show 32 bits"


def _char_info(v, fmt):
    raw = v["Text"] or ""
    if not raw:
        return None
    char = raw[0]
    code = ord(char)
    rows = [f"U+{code:04X}", str(code),
            " ".join(f"{byte:02X}" for byte in char.encode("utf-8")),
            format(code, "b"), f"&#{code};"]
    note = "First character of the text" if len(raw) > 1 else \
        "Unicode codepoint, UTF-8 bytes and HTML entity"
    return char, "", rows, note


DEV_CALCULATORS = {
    "Colour Converter": {
        "fields": [text("Colour")],
        "rows": ["Hex", "RGB", "HSL", "Luminance"],
        "compute": _colour_convert,
        "about": "Convert a colour between hex (#RRGGBB or #RGB), "
                 "rgb(r, g, b) and HSL — the formats web and design "
                 "tools keep switching between.",
    },
    "Unix Timestamp": {
        "fields": [choice("Direction", ["Timestamp → date & time",
                                        "Date & time → timestamp"]),
                   text("Value")],
        "rows": ["Result", "Detail", "Day", "Relative / zone"],
        "compute": _unix_time,
        "about": "Epoch seconds to a human date and back. The bane of "
                 "every log file and API response, in both directions.",
    },
    "Bitwise": {
        "fields": [num("A"), num("B")],
        "rows": ["A AND B", "A OR B", "A XOR B", "NOT A (16-bit)",
                 "A << 1", "A >> 1", "A in binary", "B in binary"],
        "compute": _bitwise,
        "about": "Bit operations on two whole numbers — flags, masks "
                 "and register fiddling, without opening a REPL.",
    },
    "Character Info": {
        "fields": [text("Text")],
        "rows": ["Codepoint", "Decimal", "UTF-8 bytes", "Binary",
                 "HTML entity"],
        "compute": _char_info,
        "about": "What a character actually is underneath: its Unicode "
                 "codepoint, UTF-8 bytes and HTML entity.",
    },
}


# ---------------------------------------------------------- roadmap 4 build

def _colour_chart(v):
    import re as _re
    raw = (v["Colour"] or "").strip()
    rgb_match = _re.fullmatch(
        r"rgb\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})\s*\)", raw, _re.I)
    if rgb_match:
        r, g, b = (int(rgb_match.group(i)) for i in (1, 2, 3))
    else:
        hexpart = raw.lstrip("#")
        if len(hexpart) == 3:
            hexpart = "".join(ch * 2 for ch in hexpart)
        if not _re.fullmatch(r"[0-9a-fA-F]{6}", hexpart or ""):
            return None
        r, g, b = (int(hexpart[i:i + 2], 16) for i in (0, 2, 4))
    if max(r, g, b) > 255:
        return None

    def linear(channel):
        c = channel / 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    lum = 0.2126 * linear(r) + 0.7152 * linear(g) + 0.0722 * linear(b)
    return {"type": "swatch", "hex": f"#{r:02X}{g:02X}{b:02X}",
            "rgb": (r, g, b),
            "contrast_white": 1.05 / (lum + 0.05),
            "contrast_black": (lum + 0.05) / 0.05}


def _take_home_chart(v):
    out = _take_home(v, lambda x: f"{x:g}")
    if out is None:
        return None

    def money(text):
        return float(text.replace("£", "").replace(",", ""))

    rows = out[2]
    segments = [("Take-home", money(rows[5]), "#30d158"),
                ("Income tax", money(rows[2]), "#ff453a"),
                ("National Insurance", money(rows[3]), "#ff9f0a"),
                ("Pension", money(rows[1]), "#5e5ce6"),
                ("Student loan", money(rows[4]), "#8e8e93")]
    segments = [s for s in segments if s[1] > 0]
    if not segments:
        return None
    return {"type": "stack", "segments": segments, "unit": "£"}


def _credit_card_chart(v):
    balance, apr, payment = v["Balance (£)"], v["APR (%)"], \
        v["Monthly payment (£)"]
    if None in (balance, apr, payment) or balance <= 0 or payment <= 0 \
            or apr < 0:
        return None
    i = apr / 100 / 12
    if payment <= balance * i:
        return None
    points = [(0.0, float(balance))]
    month = 0
    while balance > 0 and month < 1200:
        balance = balance * (1 + i) - payment
        month += 1
        if month % 12 == 0 or balance <= 0:
            points.append((month / 12, max(balance, 0.0)))
    return {"type": "line", "y_format": "money", "x_unit": "years",
            "series": [{"points": points, "color": "accent",
                        "label": "Balance left"}]}


# Base Converter is a computing tool — rehoused from Maths
# (audit #5 tidy; state keys remap on load)
DEV_CALCULATORS["Base Converter"] = MATHS_CALCULATORS.pop("Base Converter")
DEV_CALCULATORS["Colour Converter"]["chart"] = _colour_chart
MONEY_CALCULATORS["UK Take-Home Pay"]["chart"] = _take_home_chart
MONEY_CALCULATORS["Credit Card Payoff"]["chart"] = _credit_card_chart


# ------------------------------------------------------- roadmap 4 additions

# --- Dev ---

def _cidr(v, fmt):
    import ipaddress
    raw = (v["IP / CIDR"] or "").strip()
    try:
        network = ipaddress.ip_network(raw, strict=False)
        address = ipaddress.ip_address(raw.split("/")[0])
    except ValueError:
        return None
    hosts = network.num_addresses
    if network.version == 6:
        # IPv6 has no broadcast address and no network/broadcast
        # reservation — every address in the range is usable
        broadcast = "— (IPv6 has none)"
        usable = f"{network.network_address} – " \
            f"{network.network_address + hosts - 1}"
        count = f"{hosts:,}"
    elif network.prefixlen <= 30 and hosts > 2:
        broadcast = str(network.broadcast_address)
        usable = f"{network.network_address + 1} – {network.broadcast_address - 1}"
        count = f"{hosts - 2:,}"
    else:
        broadcast = str(network.broadcast_address)
        usable = "—"
        count = f"{hosts:,}"
    rows = [str(network.network_address), broadcast,
            str(network.netmask), f"/{network.prefixlen}", count, usable,
            str(address)]
    return str(network.network_address), "network", rows, \
        "Subnet maths via the standard ipaddress library"


def _encode_decode(v, fmt):
    import base64
    import urllib.parse
    raw = v["Text"] or ""
    if not raw:
        return None
    mode = v["Operation"]
    try:
        if mode == "Base64 encode":
            out = base64.b64encode(raw.encode()).decode()
        elif mode == "Base64 decode":
            out = base64.b64decode(raw.strip(), validate=True).decode()
        elif mode == "URL encode":
            out = urllib.parse.quote(raw, safe="")
        else:
            out = urllib.parse.unquote(raw)
    except Exception:
        return None
    rows = [out, f"{len(raw)} chars in", f"{len(out)} chars out"]
    return out[:44] + ("…" if len(out) > 44 else ""), "", rows, \
        "Full output is in the breakdown — Copy All grabs it whole"


def _cron_explain(v, fmt):
    import datetime as _d
    raw = (v["Cron expression"] or "").strip()
    parts = raw.split()
    if len(parts) != 5:
        return None

    def parse_field(field, lo, hi):
        values = set()
        for chunk in field.split(","):
            step = 1
            had_step = "/" in chunk
            if had_step:
                chunk, step_text = chunk.split("/", 1)
                step = int(step_text)
                if step <= 0:
                    raise ValueError("step must be positive")
            if chunk == "*":
                start, end = lo, hi
            elif "-" in chunk:
                start, end = (int(x) for x in chunk.split("-", 1))
            elif had_step:
                start, end = int(chunk), hi  # "5/15" steps from 5 to the max
            else:
                start = end = int(chunk)
            if start < lo or end > hi or start > end:
                raise ValueError("field value out of range")
            values.update(range(start, end + 1, step))
        return values

    try:
        minutes = parse_field(parts[0], 0, 59)
        hours = parse_field(parts[1], 0, 23)
        dom = parse_field(parts[2], 1, 31)
        months = parse_field(parts[3], 1, 12)
        dow = parse_field(parts[4], 0, 7)
    except (ValueError, IndexError):
        return None
    dow = {0 if d == 7 else d for d in dow}  # cron: 0 and 7 are Sunday
    dom_restricted = parts[2] != "*"
    dow_restricted = parts[4] != "*"

    def describe(field, every, parsed, names=None):
        if field == "*":
            return every
        values = sorted(parsed)

        def label(value):
            return names[value] if names else str(value)

        if len(values) >= 3 and \
                values == list(range(values[0], values[-1] + 1)):
            return f"{label(values[0])}–{label(values[-1])}"
        return ", ".join(label(value) for value in values)

    month_names = ["", "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul",
                   "Aug", "Sep", "Oct", "Nov", "Dec"]
    day_names = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]
    meaning = (f"Minute {describe(parts[0], 'every minute', minutes)} · "
               f"hour {describe(parts[1], 'every hour', hours)} · "
               f"day-of-month {describe(parts[2], 'every day', dom)} · "
               f"month {describe(parts[3], 'every month', months, month_names)} · "
               f"weekday {describe(parts[4], 'every day', dow, day_names)}")
    # next runs: step day by day (checking month / day-of-month /
    # day-of-week once per day) and only scan the minutes of matching
    # days — stepping minute by minute for up to a year made impossible
    # expressions (31 Feb) churn through ~600k iterations per keystroke.
    # Standard cron rule: when BOTH day-of-month and day-of-week are
    # restricted, a day matches if EITHER does.
    def day_matches(day):
        if day.month not in months:
            return False
        cron_dow = (day.weekday() + 1) % 7
        if dom_restricted and dow_restricted:
            return day.day in dom or cron_dow in dow
        return day.day in dom and cron_dow in dow

    runs = []
    now = _d.datetime.now().replace(second=0, microsecond=0)
    first = now + _d.timedelta(minutes=1)
    day = first.date()
    times = sorted((h, m) for h in hours for m in minutes)
    for _ in range(370):
        if len(runs) >= 3:
            break
        if day_matches(day):
            for hour, minute in times:
                moment = _d.datetime(day.year, day.month, day.day,
                                     hour, minute)
                if moment >= first:
                    runs.append(moment.strftime("%a %d %b %Y %H:%M"))
                    if len(runs) >= 3:
                        break
        day += _d.timedelta(days=1)
    while len(runs) < 3:
        runs.append("— (not within a year)")
    rows = [parts[0], parts[1], parts[2], parts[3], parts[4],
            runs[0], runs[1], runs[2]]
    return runs[0], "next run", rows, meaning


def _transfer_time(v, fmt):
    size, speed = v["File size"], v["Connection speed"]
    if not size or not speed or size <= 0 or speed <= 0:
        return None
    size_bits = size * {"MB": 8e6, "GB": 8e9, "TB": 8e12,
                        "MiB": 8 * 1048576, "GiB": 8 * 1073741824,
                        "TiB": 8 * 1099511627776}[v["Size unit"]]
    speed_bps = speed * {"Mbps": 1e6, "Gbps": 1e9, "Kbps": 1e3,
                         "MB/s": 8e6}[v["Speed unit"]]
    seconds = size_bits / speed_bps
    hours, rem = divmod(int(seconds + 0.5), 3600)
    mins, secs = divmod(rem, 60)
    human = f"{hours}h {mins}m" if hours else \
        f"{mins}m {secs}s" if mins else f"{secs}s"
    rows = [human, f"{seconds:,.0f}", f"{size_bits / 8e6:,.1f}",
            f"{speed_bps / 1e6:,.2f}"]
    return human, "", rows, \
        "At the full rated speed — real transfers run 5–15% slower"


def _hash_text(v, fmt):
    import hashlib
    raw = v["Text"] or ""
    if not raw:
        return None
    data = raw.encode()
    rows = [hashlib.md5(data).hexdigest(), hashlib.sha1(data).hexdigest(),
            hashlib.sha256(data).hexdigest()]
    return rows[2][:24] + "…", "SHA-256", rows, \
        "UTF-8 encoded before hashing, like most tools do"


DEV_CALCULATORS["CIDR / Subnet"] = {
    "fields": [text("IP / CIDR")],
    "rows": ["Network address", "Broadcast", "Subnet mask", "Prefix",
             "Usable hosts", "Usable range", "Your address"],
    "compute": _cidr,
    "about": "Subnet maths for an IPv4 or IPv6 address with a "
             "prefix — 192.168.1.10/24 — network, broadcast, mask "
             "and host range.",
}
DEV_CALCULATORS["Base64 / URL Codec"] = {
    "fields": [choice("Operation", ["Base64 encode", "Base64 decode",
                                    "URL encode", "URL decode"]),
               {"label": "Text", "type": "area", "default": "",
                "optional": False}],
    "rows": ["Output", "Length in", "Length out"],
    "compute": _encode_decode,
    "about": "Encode or decode Base64 and URL percent-encoding — the "
             "two formats that show up in every API, token and link.",
}
DEV_CALCULATORS["Cron Explainer"] = {
    "fields": [text("Cron expression")],
    "rows": ["Minute field", "Hour field", "Day-of-month field",
             "Month field", "Weekday field", "Next run", "Then",
             "And then"],
    "compute": _cron_explain,
    "about": "Turns */15 9-17 * * 1-5 into plain English, with the "
             "next three times it will actually fire.",
}
DEV_CALCULATORS["Transfer Time"] = {
    "fields": [num("File size"),
               choice("Size unit", ["MB", "GB", "TB", "MiB", "GiB", "TiB"],
                      "GB"),
               num("Connection speed"),
               choice("Speed unit", ["Mbps", "Gbps", "Kbps", "MB/s"],
                      "Mbps")],
    "rows": ["Transfer time", "Seconds", "File size (MB)",
             "Speed (Mbps)"],
    "compute": _transfer_time,
    "about": "How long a file really takes at a given connection "
             "speed — bits vs bytes handled properly.",
}
DEV_CALCULATORS["Hash"] = {
    "fields": [text("Text")],
    "rows": ["MD5", "SHA-1", "SHA-256"],
    "compute": _hash_text,
    "about": "MD5, SHA-1 and SHA-256 digests of any text — for "
             "checksums, cache keys and spotting duplicates.",
}

# --- Workshop ---

def _esteps(v, fmt):
    current, requested, measured = v["Current E-steps / rotation_distance"], \
        v["Requested (mm)"], v["Measured (mm)"]
    if None in (current, requested, measured) or measured <= 0 \
            or requested <= 0 or current <= 0:
        return None
    error = (measured - requested) / requested * 100
    direction = "Over-extruding" if error > 0 else \
        "Under-extruding" if error < 0 else "Spot on"
    # optional wall-thickness flow check rides along in both modes
    wall_e, wall_m = v.get("Expected wall (mm)"), \
        v.get("Measured wall (mm)")
    flow = f"{wall_e / wall_m * 100:.1f}%" \
        if wall_e and wall_m and wall_e > 0 and wall_m > 0 else "—"
    if (v.get("Firmware") or "Marlin (E-steps)").startswith("Klipper"):
        # Klipper's rotation_distance runs the other way up: a longer
        # measured extrusion means the distance per step must GROW
        new_rd = current * measured / requested
        rows = [f"{new_rd:.3f}", f"{error:+.1f}%", direction,
                f"{current:g}", flow]
        names = ["New rotation distance", "Error", "Direction", "Was",
                 "New flow multiplier"]
        return f"{new_rd:.3f}", "rotation_distance", rows, \
            "Klipper: new rotation_distance = current × measured ÷ " \
            "requested — the inverse of the Marlin ratio", names
    new_steps = current * requested / measured
    rows = [f"{new_steps:.1f}", f"{error:+.1f}%", direction,
            f"{current:g}", flow]
    names = ["New E-steps", "Error", "Direction", "Was",
             "New flow multiplier"]
    return f"{new_steps:.1f}", "steps/mm", rows, \
        "New steps = current × requested ÷ measured — re-run the test " \
        "after changing it", names


def _rc_cutoff(v, fmt):
    import math
    resistance, capacitance = v["Resistance (Ω)"], v["Capacitance (µF)"]
    if not resistance or not capacitance or resistance <= 0 \
            or capacitance <= 0:
        return None
    fc = 1 / (2 * math.pi * resistance * capacitance * 1e-6)
    rows = [f"{fc:,.4g} Hz", f"{capacitance * 1000:,.4g} nF",
            f"{1 / fc * 1000:.4g} ms"]
    return f"{fc:,.4g}", "Hz", rows, "f = 1 / (2πRC) — the −3 dB point"


def _capacitor_code(v, fmt):
    raw = (v["Code"] or "").strip()
    if len(raw) != 3 or not raw.isdigit():
        return None
    # EIA code: the third digit is a multiplier — but 8 and 9 are
    # special (x0.01 and x0.1), not 10^8 and 10^9
    digit = int(raw[2])
    multiplier = {8: 0.01, 9: 0.1}.get(digit, 10 ** digit)
    pf = int(raw[:2]) * multiplier
    pf_text = f"{int(pf):,} pF" if pf == int(pf) else f"{pf:g} pF"
    rows = [pf_text, f"{pf / 1000:g} nF", f"{pf / 1e6:g} µF"]
    return f"{pf / 1000:g}", "nF", rows, \
        "First two digits are the value, the third is the multiplier " \
        "(zeros), in picofarads"


def _timer_555(v, fmt):
    r1, r2 = v["R1 (kΩ)"], v["R2 (kΩ)"]
    capacitance = v["Capacitance (µF)"]
    if None in (r1, capacitance) or capacitance <= 0:
        return None
    if v["Mode"] == "Astable (oscillator)":
        if not r2 or r1 <= 0 or r2 <= 0:
            return None
        freq = 1.44 / ((r1 + 2 * r2) * capacitance) * 1000
        duty = (r1 + r2) / (r1 + 2 * r2) * 100
        rows = [f"{freq:,.4g} Hz", f"{1000 / freq:.4g} ms",
                f"{duty:.1f}%", f"{(r1 + r2) * capacitance / 1000:.4g} s"]
        return f"{freq:,.4g}", "Hz", rows, \
            "f = 1.44 / ((R1 + 2·R2) · C) with R in kΩ, C in µF"
    if r1 <= 0:
        return None
    pulse = 1.1 * r1 * capacitance / 1000
    rows = [f"{pulse:.4g} s", f"{pulse * 1000:.4g} ms", "—",
            f"{r1 * capacitance / 1000:.4g} s"]
    return f"{pulse:.4g}", "s pulse", rows, \
        "t = 1.1 · R · C — one shot per trigger"


def _tile_estimator(v, fmt):
    import math
    room_l, room_w = v["Room length (m)"], v["Room width (m)"]
    tile_l, tile_w = v["Tile length (cm)"], v["Tile width (cm)"]
    wastage = v["Wastage (%)"]
    if None in (room_l, room_w, tile_l, tile_w) or \
            min(room_l, room_w, tile_l, tile_w) <= 0:
        return None
    if wastage is None:
        wastage = 10  # blank means the usual 10% — an explicit 0 is real
    if wastage < 0:
        return None
    area = room_l * room_w
    tile_area = tile_l * tile_w / 10000
    exact = area / tile_area
    with_waste = math.ceil(exact * (1 + wastage / 100))
    rows = [f"{area:.2f} m²", f"{exact:.0f}", str(with_waste),
            f"{math.ceil(with_waste / 10)}", f"{wastage:g}%"]
    return str(with_waste), "tiles", rows, \
        "Boxes of 10 — buy the wastage, cuts and breakages eat tiles"


WORKSHOP_CALCULATORS["E-Steps Calibration"] = {
    "fields": [choice("Firmware", ["Marlin (E-steps)",
                                   "Klipper (rotation_distance)"]),
               num("Current E-steps / rotation_distance"),
               num("Requested (mm)"),
               num("Measured (mm)"),
               num("Expected wall (mm)", optional=True),
               num("Measured wall (mm)", optional=True)],
    "rows": ["New E-steps", "Error", "Direction", "Was",
             "New flow multiplier"],
    "compute": _esteps,
    "about": "Mark 120 mm, extrude 100, measure what's left — this "
             "turns the measurement into your new E-steps value, or "
             "your Klipper rotation_distance (the ratio inverts). Add "
             "wall measurements for a flow-multiplier check too.",
}
WORKSHOP_CALCULATORS["RC Filter Cutoff"] = {
    "fields": [num("Resistance (Ω)"), num("Capacitance (µF)")],
    "rows": ["Cutoff frequency", "Capacitance", "Period at cutoff"],
    "compute": _rc_cutoff,
    "about": "The −3 dB cutoff of a first-order RC low/high-pass "
             "filter — audio crossovers, debouncing, smoothing.",
}
WORKSHOP_CALCULATORS["Capacitor Code"] = {
    "fields": [text("Code")],
    "rows": ["Picofarads", "Nanofarads", "Microfarads"],
    "compute": _capacitor_code,
    "about": "Reads the 3-digit code printed on ceramic capacitors: "
             "104 → 100 nF, 222 → 2.2 nF.",
}
WORKSHOP_CALCULATORS["555 Timer"] = {
    "fields": [choice("Mode", ["Astable (oscillator)",
                                "Monostable (one-shot)"]),
               num("R1 (kΩ)"), num("R2 (kΩ)", optional=True),
               num("Capacitance (µF)")],
    "rows": ["Frequency / pulse", "Period / ms", "Duty cycle",
             "RC time"],
    "compute": _timer_555,
    "about": "The classic 555: astable frequency and duty cycle, or "
             "monostable pulse width, from R and C.",
}
WORKSHOP_CALCULATORS["Tile & Flooring Estimator"] = {
    "fields": [num("Room length (m)"), num("Room width (m)"),
               num("Tile length (cm)"), num("Tile width (cm)"),
               num("Wastage (%)", optional=True)],
    "rows": ["Room area", "Tiles (exact)", "Tiles to buy",
             "Boxes of 10", "Wastage allowed"],
    "compute": _tile_estimator,
    "about": "Tiles for a rectangular room, with cutting wastage on "
             "top (10% if you leave it blank).",
}
# --- Kitchen ---

def _bakers_percent(v, fmt):
    flour, hydration = v["Flour (g)"], v["Hydration (%)"]
    salt_pct = v["Salt (%)"]
    starter_pct = v["Starter (%)"]
    if flour is None or hydration is None or flour <= 0 \
            or hydration <= 0:
        return None
    salt_pct = 2 if salt_pct is None else salt_pct
    starter_pct = 0 if starter_pct is None else starter_pct
    if salt_pct < 0 or starter_pct < 0:
        return None
    water = flour * hydration / 100
    salt = flour * salt_pct / 100
    starter = flour * starter_pct / 100
    total = flour + water + salt + starter
    rows = [f"{water:g}", f"{salt:g}", f"{starter:g}", f"{total:g}"]
    return f"{total:g}", "g dough", rows, \
        "Everything is a percentage of the flour weight — that's the " \
        "whole baker's-percentage system"


def _air_fryer(v, fmt):
    temp, minutes = v["Oven temperature (°C)"], v["Oven time (minutes)"]
    if not temp or not minutes or temp <= 0 or minutes <= 0:
        return None
    af_temp = max(120, temp - 20)
    af_time = minutes * 0.8
    # extra items convert the same way; each starts late enough that
    # everything lands at the same minute
    extras = [v.get("Item 2 oven time (min)"), v.get("Item 3 oven time (min)")]
    converted = [m * 0.8 for m in extras if m and m > 0]
    longest = max([af_time] + converted)

    def item_row(mins):
        if not mins or mins <= 0:
            return "—"
        own = mins * 0.8
        offset = longest - own
        if offset < 0.5:
            return f"{own:.0f} min · starts with item 1"
        return f"{own:.0f} min · start at +{offset:.0f} min"

    rows = [f"{af_temp:.0f} °C", f"{af_time:.0f} min",
            f"{(temp * 9 / 5 + 32):.0f} °F",
            item_row(extras[0]), item_row(extras[1])]
    note = "The usual rule: 20 °C cooler and about 20% less time than " \
           "a fan oven — check early the first time"
    if converted:
        note += ". A crowded basket slows the air down — add 2–4 " \
                "minutes if everything is in together"
    return f"{af_temp:.0f} °C · {af_time:.0f} min", "", rows, note


KITCHEN_CALCULATORS["Baker's Percentages"] = {
    "fields": [num("Flour (g)"), num("Hydration (%)"),
               num("Salt (%)", optional=True),
               num("Starter (%)", optional=True)],
    "rows": ["Water", "Salt", "Starter", "Total dough"],
    "compute": _bakers_percent,
    "about": "Bread maths the way bakers write it: every ingredient "
             "as a percentage of the flour. Salt defaults to 2%.",
}
KITCHEN_CALCULATORS["Air Fryer Converter"] = {
    "fields": [num("Oven temperature (°C)"), num("Oven time (minutes)"),
               num("Item 2 oven time (min)", optional=True),
               num("Item 3 oven time (min)", optional=True)],
    "rows": ["Air fryer temperature", "Air fryer time",
             "Oven temp in °F", "Item 2", "Item 3"],
    "compute": _air_fryer,
    "about": "Oven instructions translated for an air fryer — the "
             "usual rule is 20 °C cooler and about 20% less time than "
             "a fan oven, because the fan is closer. "
             "Add items 2 and 3 and their start times stagger so "
             "everything finishes together.",
}

# --- Money ---

def _emergency_fund(v, fmt):
    monthly = v["Monthly essentials (£)"]
    saved = v["Already saved (£)"]
    if monthly is None or monthly <= 0:
        return None
    saved = saved or 0
    rows = [money(monthly * 3), money(monthly * 6), money(monthly * 12),
            money(max(monthly * 6 - saved, 0))]
    return money(monthly * 6), "6-month fund", rows, \
        "Six months of essentials is the usual target — three is a " \
        "solid start"


def _net_worth(v, fmt):
    fields = ["Cash & savings (£)", "Investments (£)", "Property (£)",
              "Other assets (£)", "Debts (£)", "Monthly income (£)",
              "Monthly saving (£)"]
    if any(v[f] is None for f in ("Cash & savings (£)", "Investments (£)",
                                  "Property (£)", "Debts (£)")):
        return None
    assets = sum(v[f] or 0 for f in fields[:4])
    debts = v["Debts (£)"] or 0
    worth = assets - debts
    rate = None
    if v["Monthly income (£)"] and v["Monthly saving (£)"] is not None:
        rate = v["Monthly saving (£)"] / v["Monthly income (£)"] * 100
    rows = [money(assets), money(debts), money(worth),
            f"{rate:.1f}%" if rate is not None else "—"]
    return money(worth), "net worth", rows, \
        "Assets minus debts — the savings rate is what moves it"


MONEY_CALCULATORS["Emergency Fund"] = {
    "fields": [num("Monthly essentials (£)"),
               num("Already saved (£)", optional=True)],
    "rows": ["3 months", "6 months", "12 months", "Still to save (6m)"],
    "compute": _emergency_fund,
    "about": "How big a safety net is, in months of the bills you'd "
             "still have to pay with no income.",
}
MONEY_CALCULATORS["Net Worth"] = {
    "fields": [num("Cash & savings (£)"), num("Investments (£)"),
               num("Property (£)"), num("Other assets (£)", optional=True),
               num("Debts (£)"),
               num("Monthly income (£)", optional=True),
               num("Monthly saving (£)", optional=True)],
    "rows": ["Total assets", "Total debts", "Net worth", "Savings rate"],
    "compute": _net_worth,
    "about": "The whole balance sheet on one screen: what you own, "
             "what you owe, and the rate you're moving at.",
}


# ------------------------------------------------------- 2027 feature build
# Ten new tools (Workshop engineering set, Section Properties, Linear
# Regression, Student Loan Projector, Roast Timer), plus the scratchpad
# evaluator and the custom-tools loader used by the GUI platform
# features.

# --- ISO metric threads -------------------------------------------------
# ISO 261 coarse and first-choice fine pitches. Everything else is
# computed from the ISO 68-1 basic profile: pitch dia d2 = d − 0.649519P,
# nut minor D1 = d − 1.082532P, bolt minor d3 = d − 1.226869P, tensile
# stress area As = pi/4 × ((d2 + d3)/2)^2 (the ISO 898-1 formula, which
# reproduces its tabulated As to the given precision: M6 20.1, M8 36.6,
# M10 58.0, M12 84.3 mm²). Tap drills are the standard cutting-tap drills
# (d − P rounded to the usual drill size: M8 6.8, M12 10.2).
THREADS = {
    "M1.6": (1.6, 0.35, 0.20), "M2": (2.0, 0.40, 0.25),
    "M2.5": (2.5, 0.45, 0.35), "M3": (3.0, 0.50, 0.35),
    "M3.5": (3.5, 0.60, 0.35), "M4": (4.0, 0.70, 0.50),
    "M5": (5.0, 0.80, 0.50), "M6": (6.0, 1.00, 0.75),
    "M8": (8.0, 1.25, 1.00), "M10": (10.0, 1.50, 1.25),
    "M12": (12.0, 1.75, 1.25), "M14": (14.0, 2.00, 1.50),
    "M16": (16.0, 2.00, 1.50), "M18": (18.0, 2.50, 2.00),
    "M20": (20.0, 2.50, 1.50), "M24": (24.0, 3.00, 2.00),
    "M30": (30.0, 3.50, 2.00), "M36": (36.0, 4.00, 3.00),
}
# ISO 273 clearance holes (close / medium / free) per size
THREAD_CLEARANCE = {
    "M1.6": (1.7, 1.8, 2.0), "M2": (2.2, 2.4, 2.7),
    "M2.5": (2.7, 2.9, 3.2), "M3": (3.2, 3.4, 3.6),
    "M3.5": (3.7, 3.9, 4.2), "M4": (4.3, 4.5, 4.8),
    "M5": (5.3, 5.5, 5.8), "M6": (6.4, 6.6, 7.0),
    "M8": (8.4, 9.0, 10.0), "M10": (10.5, 11.0, 12.0),
    "M12": (13.0, 13.5, 14.5), "M14": (15.0, 15.5, 16.5),
    "M16": (17.0, 17.5, 18.5), "M18": (19.0, 20.0, 21.0),
    "M20": (21.0, 22.0, 24.0), "M24": (25.0, 26.0, 28.0),
    "M30": (31.0, 32.0, 35.0), "M36": (37.0, 39.0, 42.0),
}
# Hole diameters for common heat-set inserts (Ruthex-style knurled
# brass inserts, as designed into printed parts); sizes not listed are
# uncommon as inserts
INSERT_HOLES = {"M2": 3.2, "M2.5": 3.6, "M3": 4.0, "M4": 5.6,
                "M5": 6.3, "M6": 7.9, "M8": 9.6}


def _thread_dims(diameter, pitch):
    """(pitch dia, nut minor, bolt minor, stress area) for d × P."""
    import math
    d2 = diameter - 0.649519 * pitch
    d1 = diameter - 1.082532 * pitch
    d3 = diameter - 1.226869 * pitch
    stress_area = math.pi / 4 * ((d2 + d3) / 2) ** 2
    return d2, d1, d3, stress_area


def _thread_tap(v, fmt):
    size = v["Size"]
    diameter, coarse, fine = THREADS[size]
    pitch = coarse if v["Pitch"] == "Coarse" else fine
    _d2, minor, _d3, _as = _thread_dims(diameter, pitch)
    # standard cutting-tap drill: d − P rounded to the stocked size
    tap = round((diameter - pitch) * 10) / 10
    fits = {"Close": 0, "Medium": 1, "Free": 2}
    clearance = THREAD_CLEARANCE[size][fits[v["Fit"]]]
    insert = INSERT_HOLES.get(size)
    rows = [f"{pitch:g} mm", f"{minor:.2f} mm", f"{clearance:g} mm",
            f"{tap:g} mm",
            f"{insert:g} mm" if insert else "— (uncommon)"]
    return f"{tap:g}", "mm tap drill", rows, \
        "Tap drill = diameter − pitch · printed self-tap pilots use the tap drill size"


def _bolt_torque(v, fmt):
    # ISO 898-1 proof load stresses (MPa): the stress a bolt can carry
    # repeatedly without permanent stretch. A2-70 is from ISO 3506.
    proof_stress = {"4.6": 225.0, "8.8": 580.0, "10.9": 830.0,
                    "12.9": 970.0, "A2-70": 450.0}
    diameter, coarse, _fine = THREADS[v["Nominal diameter"]]
    _d2, _d1, _d3, stress_area = _thread_dims(diameter, coarse)
    condition = v["Condition"]
    k_factors = {"Dry steel (K = 0.20)": 0.20, "Light oil (K = 0.15)": 0.15,
                 "Anti-seize (K = 0.12)": 0.12}
    if condition == "Custom":
        k = v.get("Custom K")
        if k is None or k <= 0:
            return None
    else:
        k = k_factors[condition]
    pct = v["Target proof load (%)"]
    if pct is None or pct <= 0 or pct > 100:
        return None
    proof_load = proof_stress[v["Property class"]] * stress_area  # N
    preload = proof_load * pct / 100
    torque = k * (diameter / 1000) * preload  # nut factor: T = K·d·F
    rows = [f"{torque * 0.737562:.4g}", f"{preload / 1000:.4g}",
            f"{proof_load / 1000:.4g}", f"{stress_area:.4g}"]
    return f"{torque:.4g}", "N·m", rows, \
        "T = K·d·F — the K factor scatters ±25% in practice, so torque is an indirect measure of clamp load"


def _gear_ratio(v, fmt):
    z1, z2 = v["Driver teeth (Z1)"], v["Driven teeth (Z2)"]
    if not z1 or not z2 or z1 <= 0 or z2 <= 0:
        return None
    module = v.get("Module (mm)")
    rpm_in = v.get("Input speed (rpm)")
    torque_in = v.get("Input torque (N·m)")
    eff = v.get("Efficiency (%)")
    eff = 95.0 if eff is None else eff
    if eff <= 0 or eff > 100:
        return None
    ratio = z2 / z1
    rows = [f"{z2:g} : {z1:g}"]
    rows.append(f"{rpm_in * z1 / z2:.4g} rpm" if rpm_in else "—")
    rows.append(f"{torque_in * ratio * eff / 100:.4g} N·m"
                if torque_in else "—")
    if module:
        rows += [f"{module * z1:.4g} mm", f"{module * z2:.4g} mm",
                 f"{module * (z1 + z2) / 2:.4g} mm"]
    else:
        rows += ["—", "—", "—"]
    return f"{ratio:.4g}", ": 1", rows, \
        "Output torque assumes the mesh efficiency; pitch diameters need the module"


def _volumetric_flow(v, fmt):
    import math
    nozzle = v["Nozzle (mm)"]
    height = v["Layer height (mm)"]
    speed = v["Print speed (mm/s)"]
    if not nozzle or not height or not speed or min(nozzle, height, speed) <= 0:
        return None
    width = v.get("Line width (mm)") or nozzle * 1.1
    max_flow = v.get("Hotend max flow (mm³/s)") or 15.0
    if width <= 0 or max_flow <= 0:
        return None
    section = height * width
    flow = speed * section
    feed = flow / (math.pi * 0.875 ** 2)  # 1.75 mm filament cross-section
    rows = [f"{max_flow / section:.4g}", f"{feed:.4g}",
            f"{flow / max_flow * 100:.4g}", f"{section:.4g}"]
    return f"{flow:.4g}", "mm³/s", rows, \
        "Flow = speed × layer height × line width — real limits vary with temperature and filament"


def _volumetric_flow_chart(v):
    result = _volumetric_flow(v, None)
    if result is None:
        return None
    pct = float(result[2][2])
    hi = max(150.0, pct * 1.15)
    return _gauge(0, hi, [(50, "#2eb5a6", "Comfortable"),
                          (80, "#ffcc00", "Near limit"),
                          (100, "#ff9f0a", "At limit"),
                          (hi, "#ff453a", "Over limit")], pct)


# yield strength (MPa) and Young's modulus (MPa); printed plastics are
# typical published tensile values for FDM parts — layer direction and
# infill move them a lot
STRESS_MATERIALS = {
    "Mild steel (S275)": (275.0, 200000.0),
    "Aluminium 6061-T6": (276.0, 68900.0),
    "Titanium Ti-6Al-4V": (880.0, 113800.0),
    "PLA (printed)": (50.0, 3500.0),
    "PETG (printed)": (45.0, 2100.0),
}


def _stress_strain(v, fmt):
    force, area = v["Load F (N)"], v["Area A (mm²)"]
    if not force or not area or force <= 0 or area <= 0:
        return None
    if v["Material"] == "Custom":
        yield_mpa = v.get("Custom yield (MPa)")
        e_gpa = v.get("Custom E (GPa)")
        if not yield_mpa or not e_gpa or yield_mpa <= 0 or e_gpa <= 0:
            return None
        modulus = e_gpa * 1000
    else:
        yield_mpa, modulus = STRESS_MATERIALS[v["Material"]]
    stress = force / area
    safety = yield_mpa / stress
    strain = stress / modulus
    length = v.get("Length L₀ (mm)")
    elongation = f"{strain * length:.4g} mm" if length else "—"
    if safety < 1:
        status = "Yielding — over stress"
    elif safety < 1.5:
        status = "Low margin"
    elif safety < 3:
        status = "OK"
    else:
        status = "Comfortably safe"
    rows = [f"{safety:.4g}", f"{strain:.4g}", elongation, status]
    return f"{stress:.4g}", "MPa", rows, \
        "Static uniaxial tension only — buckling, fatigue and stress concentrations not included"


def _stress_chart(v):
    result = _stress_strain(v, None)
    if result is None:
        return None
    safety = float(result[2][0])
    return _gauge(0, 5, [(1, "#ff453a", "Yielding"),
                         (1.5, "#ff9f0a", "Low margin"),
                         (3, "#ffcc00", "OK"),
                         (5, "#2eb5a6", "Comfortable")],
                  min(safety, 5.0))


def _beam_calc(v):
    """Shared beam maths: returns a dict of results or None."""
    support, load_kind = v["Support"], v["Load type"]
    load = v["Load (N or N/m)"]
    span = v["Span L (m)"]
    e_gpa = v["Young's modulus E (GPa)"]
    inertia = v["Second moment I (mm⁴)"]
    if not load or not span or not e_gpa or not inertia:
        return None
    if load <= 0 or span <= 0 or e_gpa <= 0 or inertia <= 0:
        return None
    ei = e_gpa * 1e9 * inertia * 1e-12  # Pa × m⁴
    L = span
    if support == "Simply supported" and load_kind == "Point load":
        # point load at mid-span
        defl = load * L ** 3 / (48 * ei)
        moment, shear = load * L / 4, load / 2
        reactions = f"{load / 2:.4g} N each end"

        def curve(x):
            return load * x * (3 * L * L - 4 * x * x) / (48 * ei) \
                if x <= L / 2 else load * (L - x) * \
                (3 * L * L - 4 * (L - x) ** 2) / (48 * ei)
    elif support == "Simply supported":
        defl = 5 * load * L ** 4 / (384 * ei)
        moment, shear = load * L * L / 8, load * L / 2
        reactions = f"{load * L / 2:.4g} N each end"

        def curve(x):
            return load * x * (L ** 3 - 2 * L * x * x + x ** 3) / (24 * ei)
    elif load_kind == "Point load":
        # cantilever, point load at the free end
        defl = load * L ** 3 / (3 * ei)
        moment, shear = load * L, load
        reactions = f"{load:.4g} N at the wall"

        def curve(x):
            return load * x * x * (3 * L - x) / (6 * ei)
    else:
        defl = load * L ** 4 / (8 * ei)
        moment, shear = load * L * L / 2, load * L
        reactions = f"{load * L:.4g} N at the wall"

        def curve(x):
            return load * x * x * (x * x - 4 * L * x + 6 * L * L) / (24 * ei)
    points = [(L * i / 40, -curve(L * i / 40) * 1000) for i in range(41)]
    return {"deflection_mm": defl * 1000, "moment": moment,
            "shear": shear, "reactions": reactions, "points": points,
            "span": L}


def _beam_bending(v, fmt):
    beam = _beam_calc(v)
    if beam is None:
        return None
    defl = beam["deflection_mm"]
    ratio = beam["span"] * 1000 / defl if defl > 0 else float("inf")
    rows = [f"{beam['moment']:.4g} N·m", f"{beam['shear']:.4g} N",
            beam["reactions"], f"L/{ratio:.0f}"]
    return f"{defl:.4g}", "mm max deflection", rows, \
        "Euler–Bernoulli: linear-elastic, small deflections, prismatic beam; shear deformation ignored"


def _beam_chart(v):
    beam = _beam_calc(v)
    if beam is None:
        return None
    return {"type": "line", "x_unit": "m",
            "series": [{"points": beam["points"], "color": "accent",
                        "label": "Deflection (mm)"}]}


WORKSHOP_CALCULATORS["Thread & Tap Drill"] = {
    "fields": [choice("Size", list(THREADS), "M6"),
               choice("Pitch", ["Coarse", "Fine"], "Coarse"),
               choice("Fit", ["Close", "Medium", "Free"], "Medium")],
    "rows": ["Pitch", "Minor dia (nut)", "Clearance hole",
             "Self-tap pilot (3D print)", "Heat-set insert hole"],
    "compute": _thread_tap,
    "about": "ISO metric thread data without the PDF chart: tap drill, "
             "minor diameter and ISO 273 clearance holes, plus the "
             "pilot sizes for self-tapping into a printed boss and for "
             "heat-set inserts. Printed tolerances vary with "
             "calibration and shrinkage — test one hole before a run.",
}
WORKSHOP_CALCULATORS["Bolt Torque & Preload"] = {
    "fields": [choice("Nominal diameter", ["M3", "M4", "M5", "M6", "M8",
                                           "M10", "M12", "M16", "M20"],
                      "M8"),
               choice("Property class", ["4.6", "8.8", "10.9", "12.9",
                                         "A2-70"], "8.8"),
               choice("Condition", ["Dry steel (K = 0.20)",
                                    "Light oil (K = 0.15)",
                                    "Anti-seize (K = 0.12)", "Custom"],
                      "Dry steel (K = 0.20)"),
               num("Custom K", optional=True),
               num("Target proof load (%)", "75")],
    "rows": ["Torque (lb-ft)", "Target preload", "Proof load",
             "Stress area As"],
    "compute": _bolt_torque,
    "about": "Tightening torque from the nut-factor method, T = K·d·F, "
             "aiming at a percentage of the bolt's ISO 898-1 proof "
             "load. Preload is what actually clamps the joint — "
             "torque is only a proxy for it.",
}
WORKSHOP_CALCULATORS["Gear Ratio"] = {
    "fields": [num("Driver teeth (Z1)"), num("Driven teeth (Z2)"),
               num("Module (mm)", optional=True),
               num("Input speed (rpm)", optional=True),
               num("Input torque (N·m)", optional=True),
               num("Efficiency (%)", "95", optional=True)],
    "rows": ["Teeth ratio", "Output speed", "Output torque",
             "Pitch dia d1", "Pitch dia d2", "Centre distance"],
    "compute": _gear_ratio,
    "about": "Spur gear pair maths: ratio, output speed and torque "
             "(with mesh efficiency), and — with the module — pitch "
             "diameters and centre distance. For printed gearboxes "
             "and drivetrain sizing.",
}
WORKSHOP_CALCULATORS["Volumetric Flow"] = {
    "fields": [num("Nozzle (mm)", "0.4"), num("Layer height (mm)"),
               num("Line width (mm)", optional=True),
               num("Print speed (mm/s)"),
               num("Hotend max flow (mm³/s)", optional=True)],
    "rows": ["Max safe speed (mm/s)", "Filament feed (mm/s)",
             "% of hotend limit", "Extrusion cross-section (mm²)"],
    "compute": _volumetric_flow,
    "chart": _volumetric_flow_chart,
    "about": "The volumetric extrusion rate a slicer profile demands, "
             "against what the hotend can melt (about 15 mm³/s for a "
             "standard hotend, if you leave it blank). Past 100% the "
             "extruder slips and the print under-extrudes — this is "
             "the speed limit that actually matters.",
}
WORKSHOP_CALCULATORS["Stress & Safety Factor"] = {
    "fields": [num("Load F (N)"), num("Area A (mm²)"),
               num("Length L₀ (mm)", optional=True),
               choice("Material", list(STRESS_MATERIALS) + ["Custom"],
                      "Mild steel (S275)"),
               num("Custom yield (MPa)", optional=True),
               num("Custom E (GPa)", optional=True)],
    "rows": ["Safety factor", "Strain", "Elongation", "Status"],
    "compute": _stress_strain,
    "chart": _stress_chart,
    "about": "Uniaxial stress, strain and factor of safety against "
             "yield for common metals and printed plastics. The "
             "first-pass check before a part carries a real load.",
}
WORKSHOP_CALCULATORS["Beam Bending"] = {
    "fields": [choice("Support", ["Simply supported", "Cantilever"]),
               choice("Load type", ["Point load", "Uniform (UDL)"]),
               num("Load (N or N/m)"), num("Span L (m)"),
               num("Young's modulus E (GPa)", "200"),
               num("Second moment I (mm⁴)")],
    "rows": ["Max bending moment", "Max shear", "Reactions",
             "Span / deflection"],
    "compute": _beam_bending,
    "chart": _beam_chart,
    "about": "Euler–Bernoulli deflection for the four textbook cases "
             "(point load at mid-span or the cantilever tip, or a "
             "uniform load). Get I from Section Properties in Maths "
             "and chain it straight in.",
}


# --- Section Properties (Maths) ------------------------------------------

def _section_properties(v, fmt):
    import math
    shape = v["Shape"]
    b = v["Width b (mm)"]
    h = v.get("Height h (mm)")
    t = v.get("Thickness t (mm)")
    if not b or b <= 0:
        return None
    if shape == "Solid circle":
        area = math.pi * b * b / 4
        ix = iy = math.pi * b ** 4 / 64
        h = b
    elif shape == "Tube / pipe":
        if not t or t <= 0 or 2 * t >= b:
            return None
        inner = b - 2 * t
        area = math.pi * (b * b - inner * inner) / 4
        ix = iy = math.pi * (b ** 4 - inner ** 4) / 64
        h = b
    elif shape == "Rectangle":
        if not h or h <= 0:
            return None
        area = b * h
        ix = b * h ** 3 / 12
        iy = h * b ** 3 / 12
    elif shape == "Hollow box":
        if not h or not t or h <= 0 or t <= 0 or 2 * t >= min(b, h):
            return None
        area = b * h - (b - 2 * t) * (h - 2 * t)
        ix = (b * h ** 3 - (b - 2 * t) * (h - 2 * t) ** 3) / 12
        iy = (h * b ** 3 - (h - 2 * t) * (b - 2 * t) ** 3) / 12
    else:  # I-beam: one thickness for flanges and web (a simplification)
        if not h or not t or h <= 0 or t <= 0 or 2 * t >= h or t >= b:
            return None
        area = b * h - (b - t) * (h - 2 * t)
        ix = (b * h ** 3 - (b - t) * (h - 2 * t) ** 3) / 12
        iy = (2 * t * b ** 3 + (h - 2 * t) * t ** 3) / 12
    zx = ix / (h / 2)
    rx = math.sqrt(ix / area)
    rows = [f"{iy:.4g}", f"{area:.4g}", f"{zx:.4g}", f"{rx:.4g}"]
    return f"{ix:.4g}", "mm⁴", rows, \
        "Centroidal axes · the I-beam assumes one thickness for flange and web"


def _parse_pairs(raw):
    """Parse 'x, y' lines (comma, space or semicolon separated)."""
    import re as _re
    if not raw:
        return None
    pairs = []
    for line in raw.replace(";", "\n").splitlines():
        parts = [p for p in _re.split(r"[,\s]+", line.strip()) if p]
        if not parts:
            continue
        if len(parts) != 2:
            return None
        try:
            pairs.append((float(parts[0]), float(parts[1])))
        except ValueError:
            return None
    return pairs or None


def _regression_fit(v):
    import statistics as _st
    pairs = _parse_pairs(v.get("Data pairs (x, y)"))
    if not pairs or len(pairs) < 2:
        return None
    xs = [p[0] for p in pairs]
    ys = [p[1] for p in pairs]
    try:
        slope, intercept = _st.linear_regression(xs, ys)
        r = _st.correlation(xs, ys)
    except Exception:
        return None  # all x the same: no line to fit
    return {"pairs": pairs, "slope": slope, "intercept": intercept,
            "r": r}


def _linear_regression(v, fmt):
    fit = _regression_fit(v)
    if fit is None:
        return None
    slope, intercept, r = fit["slope"], fit["intercept"], fit["r"]
    predict_x = v.get("Predict at x")
    predicted = f"{slope * predict_x + intercept:.4g}" \
        if predict_x is not None else "—"
    sign = "+" if intercept >= 0 else "−"
    headline = f"y = {slope:.4g}x {sign} {abs(intercept):.4g}"
    rows = [f"{slope:.4g}", f"{intercept:.4g}", f"{r * r:.4g}",
            f"{r:.4g}", str(len(fit["pairs"])), predicted]
    return headline, "", rows, \
        "Least-squares fit · R² is the share of the y variance the line explains"


def _regression_chart(v):
    fit = _regression_fit(v)
    if fit is None:
        return None
    xs = [p[0] for p in fit["pairs"]]
    lo, hi = min(xs), max(xs)
    span = (hi - lo) or 1
    line = [(lo - span * 0.05,
             fit["slope"] * (lo - span * 0.05) + fit["intercept"]),
            (hi + span * 0.05,
             fit["slope"] * (hi + span * 0.05) + fit["intercept"])]
    points = sorted(fit["pairs"])
    return {"type": "line",
            "series": [{"points": points, "color": "#636366",
                        "label": "Data", "style": "scatter"},
                       {"points": line, "color": "accent",
                        "label": "Best fit"}]}


MATHS_CALCULATORS["Section Properties"] = {
    "fields": [choice("Shape", ["Rectangle", "Hollow box", "Solid circle",
                                "Tube / pipe", "I-beam"], "Rectangle"),
               num("Width b (mm)"), num("Height h (mm)", optional=True),
               num("Thickness t (mm)", optional=True)],
    "rows": ["Second moment Iy (mm⁴)", "Area (mm²)",
             "Section modulus Zx (mm³)", "Radius of gyration rx (mm)"],
    "compute": _section_properties,
    "about": "Area, second moment of area, section modulus and radius "
             "of gyration for standard cross-sections. The Ix it "
             "produces chains straight into Beam Bending in Workshop.",
}
MATHS_CALCULATORS["Linear Regression"] = {
    "fields": [{"label": "Data pairs (x, y)", "type": "area",
                "default": "", "optional": False},
               num("Predict at x", optional=True)],
    "rows": ["Slope", "Intercept", "R²", "Pearson r", "Points",
             "Predicted y"],
    "compute": _linear_regression,
    "chart": _regression_chart,
    "about": "Least-squares line of best fit for pasted lab data — one "
             "'x, y' pair per line. Gives the equation, R² and an "
             "optional prediction, with the data and the line plotted.",
}


# --- Student Loan Projector (Money) ---------------------------------------

def _student_loan_sim(v):
    balance0 = v["Balance (£)"]
    salary0 = v["Starting salary (£)"]
    growth = v.get("Salary growth (%/yr)") or 0
    interest = v.get("Interest rate (%)")
    interest = 4.3 if interest is None else interest
    plan = STUDENT_LOANS[v["Plan"]]
    if not balance0 or not salary0 or balance0 <= 0 or salary0 <= 0:
        return None
    if growth < -50 or interest < 0:
        return None
    balance, salary, total, years = balance0, salary0, 0.0, 0
    first_monthly = max(0.0, salary0 - plan["threshold"]) * plan["rate"] / 12
    series_balance = [(0, balance0)]
    series_paid = [(0, 0.0)]
    while years < plan["write_off"] and balance > 0:
        balance *= 1 + interest / 100
        repayment = min(balance,
                        max(0.0, salary - plan["threshold"]) * plan["rate"])
        balance -= repayment
        total += repayment
        years += 1
        salary *= 1 + growth / 100
        series_balance.append((years, balance))
        series_paid.append((years, total))
    return {"total": total, "years": years, "balance": balance,
            "cleared": balance <= 0, "first_monthly": first_monthly,
            "series_balance": series_balance, "series_paid": series_paid,
            "plan": v["Plan"]}


def _student_loan(v, fmt):
    sim = _student_loan_sim(v)
    if sim is None:
        return None
    outcome = "Cleared" if sim["cleared"] else "Written off"
    written_off = money(sim["balance"]) if not sim["cleared"] else "£0.00"
    rows = [outcome, str(sim["years"]), written_off,
            money(sim["first_monthly"])]
    return money(sim["total"]), "repaid in total", rows, \
        "Thresholds and interest held constant — real thresholds move with earnings and rates with RPI"


def _student_loan_chart(v):
    sim = _student_loan_sim(v)
    if sim is None:
        return None
    return {"type": "line", "y_format": "money", "x_unit": "years",
            "series": [{"points": sim["series_balance"], "color": "accent",
                        "label": "Balance"},
                       {"points": sim["series_paid"], "color": "#636366",
                        "label": "Repaid so far"}]}


MONEY_CALCULATORS["Student Loan Projector"] = {
    "fields": [num("Balance (£)"), num("Starting salary (£)"),
               num("Salary growth (%/yr)", "3", optional=True),
               choice("Plan", ["Plan 1", "Plan 2", "Plan 4", "Plan 5",
                               "Postgraduate"], "Plan 5"),
               num("Interest rate (%)", "4.3", optional=True)],
    "rows": ["Outcome", "Years repaying", "Written off",
             "First-year monthly payment"],
    "compute": _student_loan,
    "chart": _student_loan_chart,
    "about": "Year-by-year projection of a UK student loan at 2025/26 "
             "thresholds: what you'd repay in total, whether it "
             "clears, and what gets written off at the end of the "
             "term (Plan 5: 40 years — most Plan 5 borrowers never "
             "clear it, which is why it behaves like a graduate tax).",
}


# --- Roast timer (Kitchen) -------------------------------------------------
# Standard UK roasting guidance (the charts printed by butchers and
# the FSA-style advice): minutes per kilo plus a base time at 180 °C.
# Core temperatures are the usual serving targets — poultry is always
# cooked through to 74 °C; beef and lamb vary with doneness.
ROASTS = {
    "Whole chicken": {"per_kg": 45, "base": 20, "oven": 180, "fan": 160,
                      "core": 74, "rest": 15},
    "Turkey": {"per_kg": 45, "base": 20, "oven": 180, "fan": 160,
               "core": 74, "rest": 30},
    "Pork shoulder": {"per_kg": 70, "base": 35, "oven": 180, "fan": 160,
                      "core": 75, "rest": 15},
    "Beef sirloin / rib": {
        "per_kg": {"Rare": 40, "Medium-rare": 50, "Medium": 60,
                   "Well-done": 70},
        "base": {"Rare": 20, "Medium-rare": 20, "Medium": 25,
                 "Well-done": 30},
        "oven": 180, "fan": 160,
        "core": {"Rare": 50, "Medium-rare": 55, "Medium": 60,
                 "Well-done": 70},
        "rest": 20},
    "Lamb leg": {
        "per_kg": {"Rare": 40, "Medium-rare": 45, "Medium": 50,
                   "Well-done": 60},
        "base": {"Rare": 20, "Medium-rare": 20, "Medium": 25,
                 "Well-done": 30},
        "oven": 180, "fan": 160,
        "core": {"Rare": 55, "Medium-rare": 58, "Medium": 60,
                 "Well-done": 70},
        "rest": 15},
}


def _roast_time(v, fmt):
    cut = ROASTS[v["Cut"]]
    weight = v["Weight (kg)"]
    if not weight or weight <= 0:
        return None
    doneness = v["Doneness"]
    per_kg = cut["per_kg"][doneness] if isinstance(cut["per_kg"], dict) \
        else cut["per_kg"]
    base = cut["base"][doneness] if isinstance(cut["base"], dict) \
        else cut["base"]
    core = cut["core"][doneness] if isinstance(cut["core"], dict) \
        else cut["core"]
    minutes = int(round(per_kg * weight + base))
    serve = v.get("Serve at (HH:MM)")
    put_in = "—"
    if serve:
        parsed = _parse_time_text(serve)
        if parsed is not None:
            # _parse_time_text reads HH:MM as minutes but HH:MM:SS as
            # seconds — normalise to minutes of the day before doing
            # clock arithmetic (mod 1440, not 86400)
            if str(serve).strip().count(":") == 2:
                parsed = parsed / 60
            start = int(round((parsed - minutes - cut["rest"])
                              % (24 * 60)))
            put_in = f"{start // 60}:{start % 60:02d}"
    rows = [f"{cut['oven']} °C / {cut['fan']} °C fan", f"{core} °C",
            f"{cut['rest']} min", put_in]
    headline = f"{minutes // 60}h {minutes % 60:02d}m" if minutes >= 60 \
        else f"{minutes} min"
    return headline, "in the oven", rows, \
        "Standard roasting-chart times — ovens and joint shapes vary, so confirm with a probe thermometer"


KITCHEN_CALCULATORS["Roast Timer"] = {
    "fields": [choice("Cut", list(ROASTS), "Whole chicken"),
               num("Weight (kg)"),
               choice("Doneness", ["Rare", "Medium-rare", "Medium",
                                   "Well-done"], "Medium"),
               text("Serve at (HH:MM)", optional=True)],
    "rows": ["Oven temp", "Core temp", "Rest", "Put in oven at"],
    "compute": _roast_time,
    "about": "Roasting time, temperature and resting time by cut and "
             "weight from the standard charts. Give a serving time "
             "and it works backwards to when the joint goes in. "
             "Doneness only applies to beef and lamb — poultry is "
             "always cooked through.",
}


# --- scratchpad (platform) --------------------------------------------------
# A line-by-line evaluator for the GUI's scratchpad window: each line is
# an arithmetic expression, a unit conversion ("12 mm in m") or an
# assignment ("d = 12 mm in m"). Variables persist line to line, and
# `ans` is the previous line's value.

def _scratch_eval_arith(text):
    """Bounded arithmetic over + - * / % ** with numbers only."""
    import ast as _ast

    def walk(node):
        if isinstance(node, _ast.Expression):
            return walk(node.body)
        if isinstance(node, _ast.Constant) and \
                isinstance(node.value, (int, float)):
            return node.value
        if isinstance(node, _ast.UnaryOp) and \
                isinstance(node.op, (_ast.USub, _ast.UAdd)):
            value = walk(node.operand)
            return -value if isinstance(node.op, _ast.USub) else value
        if isinstance(node, _ast.BinOp):
            left, right = walk(node.left), walk(node.right)
            if isinstance(node.op, _ast.Add):
                return left + right
            if isinstance(node.op, _ast.Sub):
                return left - right
            if isinstance(node.op, _ast.Mult):
                return left * right
            if isinstance(node.op, _ast.Div):
                return left / right
            if isinstance(node.op, _ast.Mod):
                return left % right
            if isinstance(node.op, _ast.Pow):
                if abs(right) > 64 or abs(left) > 1e6:
                    raise ValueError("power too large")
                return left ** right
        raise ValueError("unsupported expression")

    return walk(_ast.parse(text, mode="eval"))


def scratchpad_results(text, constants=None):
    """Evaluate scratchpad text; returns one result string per line
    ('' for blank/comment lines, '⚠ …' for lines that don't parse).
    `constants` is an optional {name: float} map (the GUI's My
    Constants) seeded into the variable environment."""
    import math as _math
    import re as _re
    from conversion_functions import convert, convert_temperature, \
        unit_aliases
    aliases = unit_aliases()
    env = {"pi": _math.pi, "e": _math.e}
    if constants:
        for name, value in constants.items():
            # pi and e keep their mathematical meaning; anything that
            # isn't a clean identifier or a number is skipped
            if name in env or not _re.fullmatch(r"[A-Za-z_]\w*", name):
                continue
            try:
                env[name] = float(value)
            except (TypeError, ValueError):
                continue
    results = []
    conv_re = _re.compile(
        r"^\(?\s*(-?[\d.]+)\s*\)?\s*([a-zA-Z°µ/ ]+?)\s+"
        r"(?:in|to|->)\s+([a-zA-Z°µ/ ]+)$")

    def try_convert(text):
        """(value, display) for a "<number> <unit> in <unit>" line,
        None when the line isn't shaped like a conversion at all."""
        match = conv_re.match(text)
        if not match:
            return None
        value = float(match.group(1))
        src_raw = match.group(2).strip().lower()
        tgt_raw = match.group(3).strip().lower()
        source = aliases.get(src_raw)
        target = aliases.get(tgt_raw)
        # "kn" is knots — unless the other side is a force (the same
        # rule converter.py's one-shot mode applies)
        if src_raw == "kn" and target and target[0] == "Force":
            source = ("Force", "kilonewtons")
        if tgt_raw == "kn" and source and source[0] == "Force":
            target = ("Force", "kilonewtons")
        if source and target and source[0] == target[0]:
            if source[0] == "Temperature":
                result = convert_temperature(value, source[1],
                                             target[1])
            else:
                result = convert(value, source[0], source[1],
                                 target[1])
            return result, f"{result:,.6g} {target[1]}"
        raise ValueError("units don't match")

    def evaluate(expr):
        # substitute variables, longest names first so "d2" beats "d"
        def substituted(source):
            out = source
            for name in sorted(env, key=len, reverse=True):
                out = _re.sub(rf"\b{_re.escape(name)}\b",
                              f"({env[name]!r})", out)
            return out

        expr = expr.strip()
        hit = try_convert(expr)
        if hit is not None:
            return hit
        subbed_expr = substituted(expr)
        if subbed_expr != expr:
            # a conversion can start from a variable too:
            # "d = 12" then "d mm in m"
            hit = try_convert(subbed_expr)
            if hit is not None:
                return hit
        subbed = subbed_expr.replace("^", "**")
        if not _re.fullmatch(r"[\d\s.+\-*/%()eE]+", subbed):
            raise ValueError("can't parse")
        value = _scratch_eval_arith(subbed)
        return value, f"{value:,.6g}"

    for raw_line in (text or "").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            results.append("")
            continue
        try:
            assign = _re.fullmatch(r"([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.+)",
                                   line)
            if assign:
                name, expr = assign.group(1), assign.group(2)
                value, display = evaluate(expr)
                env[name] = value
                env["ans"] = value
                results.append(display)
            else:
                value, display = evaluate(line)
                env["ans"] = value
                results.append(display)
        except Exception:
            results.append("⚠ can't evaluate")
    return results


# --- custom user tools (platform) -------------------------------------------
# custom_tools.json, kept next to converter_state.json, defines extra
# calculators without touching Python:
#   {"tools": [{"title": "Pipe Flow", "mode": "Workshop",
#               "fields": [{"label": "Diameter (mm)"}],
#               "headline": "d * 2", "unit": "mm",
#               "rows": [{"name": "Double", "formula": "d * 2"}],
#               "about": "…"}]}
# Field variables are the labels lowercased with non-alphanumerics
# turned into "_" ("Diameter (mm)" -> diameter_mm). Formulas are
# evaluated with the same bounded AST walker as the scratchpad, plus
# the common math functions. A malformed file or tool is skipped,
# never fatal.

def _formula_eval(expression, variables):
    import ast as _ast
    import math as _math
    functions = {"sqrt": _math.sqrt, "log": _math.log,
                 "log10": _math.log10, "exp": _math.exp,
                 "sin": _math.sin, "cos": _math.cos, "tan": _math.tan,
                 "asin": _math.asin, "acos": _math.acos,
                 "atan": _math.atan, "abs": abs, "min": min, "max": max,
                 "pi": _math.pi, "e": _math.e}

    def walk(node):
        if isinstance(node, _ast.Expression):
            return walk(node.body)
        if isinstance(node, _ast.Constant) and \
                isinstance(node.value, (int, float)):
            return node.value
        if isinstance(node, _ast.Name):
            if node.id in variables:
                return variables[node.id]
            if node.id in functions:
                return functions[node.id]
            raise ValueError(f"unknown name {node.id}")
        if isinstance(node, _ast.Call):
            func = walk(node.func)
            if not callable(func):
                raise ValueError("not callable")
            return func(*[walk(arg) for arg in node.args])
        if isinstance(node, _ast.UnaryOp) and \
                isinstance(node.op, (_ast.USub, _ast.UAdd)):
            value = walk(node.operand)
            return -value if isinstance(node.op, _ast.USub) else value
        if isinstance(node, _ast.BinOp):
            left, right = walk(node.left), walk(node.right)
            if isinstance(node.op, _ast.Add):
                return left + right
            if isinstance(node.op, _ast.Sub):
                return left - right
            if isinstance(node.op, _ast.Mult):
                return left * right
            if isinstance(node.op, _ast.Div):
                return left / right
            if isinstance(node.op, _ast.Mod):
                return left % right
            if isinstance(node.op, _ast.Pow):
                if abs(right) > 64 or abs(left) > 1e6:
                    raise ValueError("power too large")
                return left ** right
        raise ValueError("unsupported expression")

    return walk(_ast.parse(expression, mode="eval"))


def _field_variable(label):
    import re as _re
    return _re.sub(r"[^a-z0-9]+", "_", label.lower()).strip("_")


def load_custom_tools(path):
    """Read custom_tools.json at `path`; returns {mode: {title: spec}}.
    Anything malformed is skipped silently — a broken user file must
    never stop the app opening."""
    import json as _json
    try:
        data = _json.loads(path.read_text(encoding="utf-8"))
        entries = data["tools"]
    except Exception:
        return {}
    books = {}
    for entry in entries:
        try:
            title = str(entry["title"])
            mode = str(entry["mode"])
            fields, variables = [], {}
            for field in entry["fields"]:
                label = str(field["label"])
                var = _field_variable(label)
                if var in variables:
                    raise ValueError("duplicate variable")
                variables[var] = label
                if field.get("type") == "choice":
                    fields.append(choice(label, [str(o) for o in
                                                 field["options"]],
                                         str(field.get("default") or
                                             field["options"][0])))
                else:
                    fields.append(num(label,
                                      str(field.get("default", "")),
                                      bool(field.get("optional"))))
            headline_formula = str(entry["headline"])
            unit = str(entry.get("unit", ""))
            row_defs = [(str(r["name"]), str(r["formula"]))
                        for r in entry.get("rows", [])]

            def make_compute(headline_formula=headline_formula,
                             row_defs=row_defs, variables=variables,
                             unit=unit):
                def compute(v, fmt):
                    values = {}
                    for var, label in variables.items():
                        raw = v.get(label)
                        if isinstance(raw, (int, float)):
                            values[var] = raw
                        elif raw in (None, ""):
                            return None
                        else:
                            try:
                                values[var] = float(raw)
                            except (TypeError, ValueError):
                                return None
                    try:
                        headline = _formula_eval(headline_formula, values)
                        rows = [fmt(_formula_eval(formula, values))
                                for _name, formula in row_defs]
                    except Exception:
                        return None
                    return fmt(headline), unit, rows, \
                        "Custom tool from custom_tools.json"
                return compute

            spec = {"fields": fields,
                    "rows": [name for name, _f in row_defs],
                    "compute": make_compute(),
                    "about": str(entry.get(
                        "about",
                        "A custom tool defined in custom_tools.json."))}
            books.setdefault(mode, {})[title] = spec
        except Exception:
            continue
    return books


# ===========================================================================
# Round 2 additions (tailored feature set) — appended as one block so the
# merge into the main tree is a single hunk per book. New compute functions
# are prefixed _r2_ where the plain name might collide with round 1 work.
# ===========================================================================

# --- Workshop: thermofluids (gas turbine / CCGT dissertation support) ------

def _r2_brayton(v, fmt):
    t1, p1 = v["Inlet temperature T1 (K)"], v["Inlet pressure P1 (bar)"]
    rp, t3 = v["Pressure ratio"], v["Turbine inlet T3 (K)"]
    ec = v["Compressor efficiency (%)"]
    et = v["Turbine efficiency (%)"]
    gamma, cp = v["Gamma"], v["cp (kJ/kg·K)"]
    mdot = v["Mass flow (kg/s)"]
    if None in (t1, p1, rp, t3, ec, et, gamma, cp):
        return None
    if t1 <= 0 or p1 <= 0 or rp <= 1 or t3 <= t1 or gamma <= 1 or cp <= 0:
        return None
    if not (0 < ec <= 100) or not (0 < et <= 100):
        return None
    ec, et = ec / 100, et / 100
    x = (gamma - 1) / gamma
    t2s = t1 * rp ** x
    t2 = t1 + (t2s - t1) / ec
    if t3 <= t2:
        return None  # no room for heat addition
    t4s = t3 * rp ** (-x)
    t4 = t3 - et * (t3 - t4s)
    wc, wt = cp * (t2 - t1), cp * (t3 - t4)
    wnet = wt - wc
    if wnet <= 0:
        return None  # the compressor eats everything the turbine makes
    qin = cp * (t3 - t2)
    eta = wnet / qin * 100
    qout = cp * (t4 - t1)  # exhaust heat above ambient — the HRSG's share
    power = f"{mdot * wnet / 1000:,.2f} MW" if mdot and mdot > 0 \
        else "— (add mass flow)"
    rows = [f"{t2s:,.1f} K", f"{t2:,.1f} K", f"{t4s:,.1f} K",
            f"{t4:,.1f} K", f"{wc:,.1f} kJ/kg", f"{wt:,.1f} kJ/kg",
            f"{wnet:,.1f} kJ/kg", f"{wc / wt:.3f}", power,
            f"{qout:,.1f} kJ/kg"]
    return f"{eta:.1f}", "%", rows, \
        "Cold-air-standard Brayton cycle (constant cp, γ) — expect " \
        "Aspen's variable-property answer to sit ~2–4 points lower; " \
        "pressure drops and blade cooling are ignored"


def _r2_brayton_chart(v):
    t1, t3 = v["Inlet temperature T1 (K)"], v["Turbine inlet T3 (K)"]
    ec, et = v["Compressor efficiency (%)"], v["Turbine efficiency (%)"]
    gamma, cp = v["Gamma"], v["cp (kJ/kg·K)"]
    if None in (t1, t3, ec, et, gamma, cp) or t1 <= 0 or t3 <= t1 \
            or gamma <= 1 or cp <= 0 or not (0 < ec <= 100) \
            or not (0 < et <= 100):
        return None
    ec, et = ec / 100, et / 100
    x = (gamma - 1) / gamma
    eta_pts, work_pts = [], []
    for step in range(41):
        rp = 1.5 + step * (28.5 / 40)
        t2 = t1 + (t1 * rp ** x - t1) / ec
        if t3 <= t2:
            continue
        t4 = t3 - et * (t3 - t3 * rp ** (-x))
        wnet = cp * ((t3 - t4) - (t2 - t1))
        if wnet <= 0:
            continue
        eta_pts.append((rp, wnet / (cp * (t3 - t2)) * 100))
        work_pts.append((rp, wnet))
    if len(eta_pts) < 2:
        return None
    return {"type": "line", "x_unit": "pressure ratio",
            "series": [
                {"points": eta_pts, "color": "accent",
                 "label": "Thermal efficiency (%)"},
                {"points": work_pts, "color": "#ff9f0a",
                 "label": "Net work (kJ/kg)"}]}


WORKSHOP_CALCULATORS["Brayton Cycle"] = {
    "fields": [num("Inlet temperature T1 (K)", "288"),
               num("Inlet pressure P1 (bar)", "1.0"),
               num("Pressure ratio", "10"),
               num("Turbine inlet T3 (K)", "1400"),
               num("Compressor efficiency (%)", "85"),
               num("Turbine efficiency (%)", "88"),
               num("Gamma", "1.4"),
               num("cp (kJ/kg·K)", "1.005"),
               num("Mass flow (kg/s)", optional=True)],
    "rows": ["T2s — compressor exit (isentropic)", "T2 — compressor exit",
             "T4s — turbine exit (isentropic)", "T4 — turbine exit",
             "Compressor work", "Turbine work", "Net work",
             "Back-work ratio", "Power output", "Exhaust heat (above T1)"],
    "compute": _r2_brayton,
    "chart": _r2_brayton_chart,
    "about": "Air-standard Brayton cycle with real compressor/turbine "
             "efficiencies — the gas-turbine maths behind a CCGT, for "
             "sanity-checking Aspen runs and past papers.",
}


def _r2_compressible(v, fmt):
    import math
    gamma = v["Gamma"]
    value = v["Value"]
    if gamma is None or gamma <= 1 or value is None:
        return None
    if v["Given"] == "Mach number M":
        mach = value
        if mach <= 0:
            return None
        given_mach = True
    else:
        ratio = value
        if ratio <= 0 or ratio > 1:
            return None
        mach = math.sqrt(2 / (gamma - 1) *
                         (ratio ** (-(gamma - 1) / gamma) - 1))
        given_mach = False
    t_ratio = 1 / (1 + (gamma - 1) / 2 * mach ** 2)
    p_ratio = t_ratio ** (gamma / (gamma - 1))
    rho_ratio = t_ratio ** (1 / (gamma - 1))
    a_ratio = (1 / mach) * ((2 / (gamma + 1)) *
                            (1 + (gamma - 1) / 2 * mach ** 2)) ** \
        ((gamma + 1) / (2 * (gamma - 1)))
    crit = (2 / (gamma + 1)) ** (gamma / (gamma - 1))
    choked = mach >= 1 or p_ratio <= crit + 1e-12
    t0, p0 = v["Stagnation temperature T0 (K)"], \
        v["Stagnation pressure P0 (bar)"]
    r_gas = v["Gas constant R (J/kg·K)"] or 287
    static_t = t0 * t_ratio if t0 else None
    rows = [f"{t_ratio:.4f}", f"{p_ratio:.4f}", f"{rho_ratio:.4f}",
            f"{a_ratio:.4f}",
            "Yes — at or past the critical ratio" if choked else "No",
            f"{static_t:,.1f} K" if static_t else "— (add T0)",
            f"{p0 * p_ratio:,.3f} bar" if p0 else "— (add P0)",
            f"{mach * math.sqrt(gamma * r_gas * static_t):,.0f} m/s"
            if static_t else "— (add T0)"]
    if mach > 1:
        # normal shock: build P02/P01 from its static ratios and the
        # downstream Mach so every factor is a textbook relation
        m2_sq = ((gamma - 1) * mach ** 2 + 2) / \
            (2 * gamma * mach ** 2 - (gamma - 1))
        p2_p1 = 1 + 2 * gamma / (gamma + 1) * (mach ** 2 - 1)
        p02_p01 = p2_p1 * \
            ((1 + (gamma - 1) / 2 * m2_sq) /
             (1 + (gamma - 1) / 2 * mach ** 2)) ** (gamma / (gamma - 1))
        rows += [f"{math.sqrt(m2_sq):.4f}", f"{p02_p01:.4f}"]
    else:
        rows += ["— (subsonic)", "— (subsonic)"]
    if given_mach:
        headline, unit = f"{p_ratio:.4f}", "P/P0"
    else:
        headline, unit = f"{mach:.4f}", "Mach"
    return headline, unit, rows, \
        "1D steady isentropic flow of a calorically perfect gas; the " \
        "shock rows are the normal-shock (Rankine–Hugoniot) relations"


def _r2_compressible_chart(v):
    import math
    gamma = v["Gamma"]
    if gamma is None or gamma <= 1:
        return None
    p_pts, a_pts = [], []
    for step in range(57):
        mach = 0.2 + step * (2.8 / 56)
        t_ratio = 1 / (1 + (gamma - 1) / 2 * mach ** 2)
        p_pts.append((mach, t_ratio ** (gamma / (gamma - 1))))
        a_pts.append((mach, (1 / mach) * ((2 / (gamma + 1)) *
                     (1 + (gamma - 1) / 2 * mach ** 2)) **
                     ((gamma + 1) / (2 * (gamma - 1)))))
    return {"type": "line", "x_unit": "Mach",
            "series": [
                {"points": p_pts, "color": "accent", "label": "P/P0"},
                {"points": a_pts, "color": "#ff9f0a", "label": "A/A*"}]}


WORKSHOP_CALCULATORS["Compressible Flow"] = {
    "fields": [choice("Given", ["Mach number M", "Pressure ratio P/P0"]),
               num("Value", "0.5"),
               num("Gamma", "1.4"),
               num("Stagnation temperature T0 (K)", optional=True),
               num("Stagnation pressure P0 (bar)", optional=True),
               num("Gas constant R (J/kg·K)", "287")],
    "rows": ["T/T0", "P/P0", "ρ/ρ0", "A/A*", "Choked?",
             "Static temperature", "Static pressure", "Velocity",
             "Post-shock Mach M2", "Post-shock P02/P01"],
    "compute": _r2_compressible,
    "chart": _r2_compressible_chart,
    "about": "Isentropic flow ratios and normal-shock relations — the "
             "compressible-flow tables, without the book. Use γ = 1.33 "
             "for hot turbine gas.",
}


def _r2_lmtd(v, fmt):
    import math
    th_in, th_out = v["Hot in (°C)"], v["Hot out (°C)"]
    tc_in, tc_out = v["Cold in (°C)"], v["Cold out (°C)"]
    if None in (th_in, th_out, tc_in, tc_out):
        return None
    if v["Flow arrangement"] == "Counter-flow":
        dt1, dt2 = th_in - tc_out, th_out - tc_in
    else:
        dt1, dt2 = th_in - tc_in, th_out - tc_out
    if dt1 <= 0 or dt2 <= 0:
        return None  # temperature cross — physically impossible as drawn
    if abs(dt1 - dt2) < 1e-9:
        lmtd = dt1
    else:
        lmtd = (dt1 - dt2) / math.log(dt1 / dt2)
    duty, u_val, area = v["Heat duty Q (kW)"], \
        v["Overall U (W/m²·K)"], v["Area A (m²)"]
    ua = duty / lmtd if duty and duty > 0 else None
    area_req = ua * 1000 / u_val if ua and u_val and u_val > 0 else None
    if ua is None and u_val and area and u_val > 0 and area > 0:
        # no duty given, but U and the actual area are: the UA the
        # exchanger provides, and its area is the "required" area
        ua = u_val * area / 1000
        area_req = area
    # effectiveness from the temperature changes alone: the energy
    # balance pins the capacity-rate ratio (the stream with the bigger
    # temperature swing is Cmin), and ε follows from its swing
    dth, dtc = th_in - th_out, tc_out - tc_in
    eps = cr = ntu = None
    if dth > 0 and dtc > 0 and th_in > tc_in:
        if dth >= dtc:
            cr, eps = dtc / dth, dth / (th_in - tc_in)
        else:
            cr, eps = dth / dtc, dtc / (th_in - tc_in)
        if eps < 1:
            if v["Flow arrangement"] == "Counter-flow":
                if abs(cr - 1) < 1e-9:
                    ntu = eps / (1 - eps)
                elif 1 - cr * eps > 0:
                    ntu = math.log((1 - eps) / (1 - cr * eps)) / (cr - 1)
            else:
                if 1 - eps * (1 + cr) > 0:
                    ntu = -math.log(1 - eps * (1 + cr)) / (1 + cr)
    if area_req and area and duty:
        area_text = f"{area_req:,.1f} m² required, {area:,.1f} m² given"
    elif area_req:
        area_text = f"{area_req:,.1f} m²"
    else:
        area_text = "— (add Q and U)"
    rows = [f"{dt1:,.1f} °C", f"{dt2:,.1f} °C",
            f"{ua:,.2f} kW/K" if ua else "— (add Q)",
            area_text,
            f"{eps * 100:.1f}%" if eps is not None else "—",
            f"{cr:.3f}" if cr is not None else "—",
            f"{ntu:.2f}" if ntu else "—"]
    return f"{lmtd:,.1f}", "°C LMTD", rows, \
        "Constant U and cp, no phase change — for an HRSG, split it " \
        "into economiser / evaporator / superheater sections and run " \
        "each one separately"


def _r2_lmtd_chart(v):
    th_in, th_out = v["Hot in (°C)"], v["Hot out (°C)"]
    tc_in, tc_out = v["Cold in (°C)"], v["Cold out (°C)"]
    if None in (th_in, th_out, tc_in, tc_out):
        return None
    if v["Flow arrangement"] == "Counter-flow":
        cold = [(0.0, tc_out), (1.0, tc_in)]
    else:
        cold = [(0.0, tc_in), (1.0, tc_out)]
    return {"type": "line", "x_unit": "along the exchanger",
            "series": [
                {"points": [(0.0, th_in), (1.0, th_out)],
                 "color": "#ff453a", "label": "Hot stream"},
                {"points": cold, "color": "accent",
                 "label": "Cold stream"}]}


WORKSHOP_CALCULATORS["Heat Exchanger (LMTD & NTU)"] = {
    "fields": [choice("Flow arrangement", ["Counter-flow", "Parallel-flow"]),
               num("Hot in (°C)", "600"), num("Hot out (°C)", "200"),
               num("Cold in (°C)", "100"), num("Cold out (°C)", "300"),
               num("Heat duty Q (kW)", optional=True),
               num("Overall U (W/m²·K)", optional=True),
               num("Area A (m²)", optional=True)],
    "rows": ["ΔT at end 1", "ΔT at end 2", "Required UA", "Required area",
             "Effectiveness ε", "Capacity ratio Cr", "NTU (from ε)"],
    "compute": _r2_lmtd,
    "chart": _r2_lmtd_chart,
    "about": "Log-mean temperature difference plus the ε-NTU picture "
             "for a two-stream exchanger — HRSG pinch checks by hand.",
}


def _r2_fgr(v, fmt):
    fuel = v["Fuel CH₄ flow (kg/s)"]
    excess = v["Excess air (%)"]
    fgr = v["FGR ratio (%)"]
    o2_pct = v["Air O₂ (%)"]
    if None in (fuel, excess, fgr, o2_pct):
        return None
    phi = o2_pct / 100
    e, f = excess / 100, fgr / 100
    if fuel <= 0 or e < 0 or not (0 <= f <= 0.6) or not (0 < phi < 0.5):
        return None
    # molar balance per mole of CH4, solved in closed form. S is the
    # total O2 supplied to the burner (fresh + recycled) fixed by the
    # excess-air figure; each product picks up its own recycled share,
    # n_i = base_i / (1 - f), which is exactly the recycle fixed point
    s_o2 = 2 * (1 + e)
    denom = 1 - f
    n_co2, n_h2o = 1 / denom, 2 / denom
    n_o2 = (s_o2 - 2) / denom
    # fresh air from the O2 balance: phi*A = S - f*n_o2
    fresh = (s_o2 - f * n_o2) / phi
    if fresh <= 0:
        return None
    n_n2 = (1 - phi) * fresh / denom
    total_wet = n_co2 + n_h2o + n_o2 + n_n2
    total_dry = total_wet - n_h2o
    mw_air = phi * 32.00 + (1 - phi) * 28.014
    mw_ch4 = 16.043
    stoich_afr = (2 / phi) * mw_air / mw_ch4
    actual_afr = fresh * mw_air / mw_ch4
    mol_rate = fuel * 1000 / mw_ch4  # mol of fuel per second
    flue_kg_s = mol_rate * (n_co2 * 44.009 + n_h2o * 18.015 +
                            n_o2 * 32.00 + n_n2 * 28.014) / 1000
    oxidiser_o2 = s_o2 / (fresh + f * total_wet) * 100

    def pct(part, total):
        return f"{part / total * 100:.2f}%"

    rows = [f"{stoich_afr:.2f}", f"{actual_afr:.2f}",
            pct(n_co2, total_wet), pct(n_h2o, total_wet),
            pct(n_o2, total_wet), pct(n_n2, total_wet),
            pct(n_co2, total_dry), pct(n_o2, total_dry),
            pct(n_n2, total_dry), f"{oxidiser_o2:.1f}%",
            f"{flue_kg_s:,.2f} kg/s", f"{fuel * 50.0:,.1f} MW"]
    return f"{n_co2 / total_dry * 100:.2f}", "% dry CO₂", rows, \
        "Pure CH₄, complete combustion; excess air is counted on the " \
        "total O₂ supplied (fresh + recycled). Real grid gas carries " \
        "some C₂H₆ and N₂, so treat this as a mass-balance check, " \
        "not equilibrium chemistry"


def _r2_fgr_chart(v):
    out = _r2_fgr(v, lambda x: f"{x:g}")
    if out is None:
        return None
    rows = out[2]
    try:
        co2 = float(rows[6].rstrip("%"))
        o2 = float(rows[7].rstrip("%"))
        n2 = float(rows[8].rstrip("%"))
    except (ValueError, IndexError):
        return None
    return {"type": "stack", "unit": "",
            "segments": [("CO₂", co2, "#ff9f0a"), ("O₂", o2, "#64d2ff"),
                         ("N₂", n2, "#8e8e93")]}


WORKSHOP_CALCULATORS["Flue Gas & FGR"] = {
    "fields": [num("Fuel CH₄ flow (kg/s)", "1.0"),
               num("Excess air (%)", "15"),
               num("FGR ratio (%)", "0"),
               num("Air O₂ (%)", "21")],
    "rows": ["Stoich AFR (mass)", "Actual AFR (fresh air)",
             "Wet CO₂", "Wet H₂O", "Wet O₂", "Wet N₂",
             "Dry CO₂", "Dry O₂", "Dry N₂", "Oxidiser O₂",
             "Flue gas flow", "Thermal input (LHV)"],
    "compute": _r2_fgr,
    "chart": _r2_fgr_chart,
    "about": "Methane combustion with flue-gas recirculation — wet "
             "and dry flue composition with the recycle balance solved, "
             "for cross-checking selective-FGR Aspen streams.",
}


# Klipper input-shaper accel estimates: max_accel ≈ k · f² with the
# shaper's smoothing at ζ ≈ 0.1 — an approximation of what
# calibrate_shaper.py recommends, not a substitute for its output
_R2_SHAPER_K = {"MZV": 2.4, "ZV": 1.6, "EI": 1.2, "2HUMP_EI": 0.8}


def _r2_klipper_shaper(v, fmt):
    fx, fy = v["X resonance (Hz)"], v["Y resonance (Hz)"]
    shaper = v["Shaper"]
    if not fx or not fy or fx <= 0 or fy <= 0:
        return None
    k = _R2_SHAPER_K[shaper]

    def accel(freq):
        return round(k * freq ** 2 / 50) * 50

    ax_accel, ay_accel = accel(fx), accel(fy)
    limiting = "X" if ax_accel <= ay_accel else "Y"
    start = v["PA start"] or 0
    factor = v["PA factor"]
    height = v["Measured height (mm)"]
    if height is not None and factor is not None and factor >= 0:
        pa = f"{start + height * factor:.4f}"
    else:
        pa = "— (add tower height)"
    lower = shaper.lower()
    rows = [f"{ax_accel:,} mm/s²", f"{ay_accel:,} mm/s²",
            f"{limiting} axis",
            pa,
            f"shaper_type_x: {lower} · shaper_freq_x: {fx:g} Hz",
            f"shaper_type_y: {lower} · shaper_freq_y: {fy:g} Hz"]
    return f"{min(ax_accel, ay_accel):,}", "mm/s² max accel (est.)", rows, \
        "Accel figures are estimates from Klipper's shaper smoothing " \
        "model (ζ ≈ 0.1) — the recommendation calibrate_shaper.py " \
        "prints from your own resonance CSV wins. PA = start + " \
        "height × factor, from the tuning tower"


WORKSHOP_CALCULATORS["Input Shaper & PA"] = {
    "fields": [num("X resonance (Hz)", "38"), num("Y resonance (Hz)", "42"),
               choice("Shaper", ["MZV", "ZV", "EI", "2HUMP_EI"]),
               num("PA start", "0"), num("PA factor", "0.005"),
               num("Measured height (mm)", optional=True)],
    "rows": ["X max accel (est.)", "Y max accel (est.)", "Limiting axis",
             "pressure_advance", "Config — X axis", "Config — Y axis"],
    "compute": _r2_klipper_shaper,
    "about": "ADXL345 resonance frequencies and a pressure-advance "
             "tower measurement turned into printer.cfg values for "
             "Klipper input shaping.",
}


# --- Kitchen: batch meal prep ----------------------------------------------

def _r2_parse_ingredients(raw):
    """'Name, grams, kcal/100g, protein/100g, cost £' per line. The
    name may itself contain commas — the four numbers are split off
    from the right."""
    items = []
    for line in (raw or "").splitlines():
        line = line.strip()
        if not line:
            continue
        parts = line.rsplit(",", 4)
        if len(parts) != 5:
            return None
        try:
            grams, kcal, protein, cost = (float(p) for p in parts[1:])
        except ValueError:
            return None
        if grams < 0 or kcal < 0 or protein < 0 or cost < 0:
            return None
        items.append((parts[0].strip(), grams, kcal, protein, cost))
    return items or None


def _r2_meal_prep(v, fmt):
    items = _r2_parse_ingredients(v["Ingredients"])
    portions = v["Portions"]
    if items is None or not portions or portions <= 0:
        return None
    total_kcal = sum(g / 100 * k for _n, g, k, _p, _c in items)
    total_protein = sum(g / 100 * p for _n, g, _k, p, _c in items)
    total_cost = sum(c for _n, _g, _k, _p, c in items)
    if total_kcal <= 0:
        return None
    kcal_pp, protein_pp = total_kcal / portions, total_protein / portions
    target = v["Target protein (g)"]
    rows = [f"{total_kcal:,.0f} kcal", f"{total_protein:,.0f} g",
            money(total_cost), money(total_cost / portions),
            f"{total_protein / total_cost:,.0f} g" if total_cost else "—",
            f"{total_kcal / total_protein:,.1f}" if total_protein else "—",
            f"{protein_pp - target:+.1f} g per portion"
            if target else "— (add a target)"]
    return f"{kcal_pp:,.0f} kcal · {protein_pp:,.0f} g protein", \
        "per portion", rows, \
        "Raw weights, packet-label figures — UK labels legally carry " \
        "±15–20% tolerance, and portions are assumed equal"


def _r2_meal_prep_chart(v):
    items = _r2_parse_ingredients(v["Ingredients"])
    if not items:
        return None
    bars = [(name[:16], g / 100 * p, "accent")
            for name, g, _k, p, _c in items if g / 100 * p > 0]
    if not bars:
        return None
    return {"type": "bars", "unit": " g protein", "items": bars}


KITCHEN_CALCULATORS["Meal-Prep Splitter"] = {
    "fields": [{"label": "Ingredients", "type": "area",
                "default": "Chicken breast, 1000, 165, 31, 6.50\n"
                           "Rice (dry), 500, 360, 7, 1.20\n"
                           "Cheddar, 200, 416, 25, 1.80",
                "optional": False},
               num("Portions", "10"),
               num("Target protein (g)", optional=True)],
    "rows": ["Batch calories", "Batch protein", "Batch cost",
             "Cost per portion", "Protein per £", "kcal per g protein",
             "Gap to protein target"],
    "compute": _r2_meal_prep,
    "chart": _r2_meal_prep_chart,
    "about": "A bulk cook turned into per-portion calories, protein "
             "and cost. One line per ingredient: name, grams, "
             "kcal/100g, protein/100g, and what that amount cost.",
}


# --- Money: club, offers, journeys, bills -----------------------------------

def _r2_club_treasurer(v, fmt):
    import math
    invoice = v["Total invoice (£)"]
    subsidy = v["Club subsidy (£)"] or 0
    full_n = v["Full-rate players"]
    rookie_n = v["Rookie players"] or 0
    discount = v["Rookie discount (%)"] or 0
    buffer = v["Dropout buffer (%)"] or 0
    if invoice is None or full_n is None or invoice <= 0 or full_n <= 0 \
            or rookie_n < 0 or not (0 <= discount < 100) or buffer < 0:
        return None
    step = float(v["Round up to"][1:])
    net = invoice - subsidy
    if net <= 0:
        return money(0), "per full-rate player", \
            ["£0.00", money(net), money(net), money(0),
             money(subsidy - invoice), "0"], \
            "The subsidy covers the whole invoice — nothing to collect"
    n_eff = full_n + rookie_n * (1 - discount / 100)
    raw = net * (1 + buffer / 100) / n_eff
    fee_full = math.ceil(raw / step) * step
    fee_rookie = math.ceil(raw * (1 - discount / 100) / step) * step
    collected = fee_full * full_n + fee_rookie * rookie_n
    break_even = math.ceil(net / fee_full) if fee_full else 0
    rows = [money(fee_rookie), money(net),
            money(net * (1 + buffer / 100)), money(collected),
            money(collected - net), f"{break_even}"]
    return money(fee_full), "per full-rate player", rows, \
        "Fees always round UP to the step, so the pot can't come up " \
        "short on pennies; break-even is the fewest full-rate payers " \
        "who must actually pay to cover the net cost"


def _r2_offer_net(salary, employee_pct, bonus, plan):
    """Annual take-home cash (after employee pension, tax, NI and
    student loan) on the same salary-sacrifice basis as UK Take-Home
    Pay, reusing its 2025/26 engines."""
    pension = salary * employee_pct / 100
    pay = salary - pension + bonus
    tax = _income_tax_2025_26(pay, "England, Wales & NI")
    ni = _ni_2025_26(pay)
    loan = 0.0
    if plan in STUDENT_LOANS:
        spec = STUDENT_LOANS[plan]
        loan = max(0.0, pay - spec["threshold"]) * spec["rate"]
    return pay - tax - ni - loan


def _r2_offer_compare(v, fmt):
    plan = v["Student loan"]
    hours = v["Hours per week"] or 37.5
    if hours <= 0:
        return None

    def side(prefix):
        salary = v[f"{prefix} salary (£)"]
        if salary is None or salary <= 0:
            return None
        er = v[f"{prefix} employer pension (%)"] or 0
        ee = v[f"{prefix} employee pension (%)"] or 0
        bonus = v[f"{prefix} bonus (£/yr)"] or 0
        signon = v[f"{prefix} sign-on (£)"] or 0
        commute = v[f"{prefix} commute/rent (£/mo)"] or 0
        if min(er, ee, bonus, signon, commute) < 0 or ee > 100 or er > 100:
            return None
        net_mo = _r2_offer_net(salary, ee, bonus, plan) / 12
        comp_mo = net_mo + salary * er / 100 / 12
        return {"net": net_mo, "comp": comp_mo,
                "after": comp_mo - commute, "signon": signon,
                "annual_comp": net_mo * 12 + salary * er / 100}

    a, b = side("A"), side("B")
    if a is None or b is None:
        return None
    delta = b["after"] - a["after"]
    three_year = delta * 36 + (b["signon"] - a["signon"])
    hourly = (b["annual_comp"] - a["annual_comp"]) / (hours * 52)
    if abs(delta) < 0.50:
        headline, unit = "Dead heat", ""
    else:
        winner = "Offer B" if delta > 0 else "Offer A"
        headline, unit = f"{winner} +{money(abs(delta))}", "per month"
    rows = [money(a["net"]), money(b["net"]), money(a["comp"]),
            money(b["comp"]), money(a["after"]), money(b["after"]),
            money(three_year), f"{hourly:+.2f} £/hr"]
    return headline, unit, rows, \
        "2025/26 England rates via the Take-Home Pay engine; pension " \
        "is salary-sacrifice on base salary, bonuses treated as " \
        "guaranteed, sign-on counted once in the 3-year line only"


def _r2_offer_chart(v):
    plan = v["Student loan"]

    def comp(prefix):
        salary = v[f"{prefix} salary (£)"]
        if salary is None or salary <= 0:
            return None
        ee = v[f"{prefix} employee pension (%)"] or 0
        er = v[f"{prefix} employer pension (%)"] or 0
        bonus = v[f"{prefix} bonus (£/yr)"] or 0
        # mirror _r2_offer_compare's bounds, or the bars draw for
        # offers the compute rejected as impossible
        if min(er, ee, bonus) < 0 or ee > 100 or er > 100:
            return None
        net = _r2_offer_net(salary, ee, bonus, plan) / 12
        return net, net + salary * er / 100 / 12

    a, b = comp("A"), comp("B")
    if a is None or b is None:
        return None
    return {"type": "bars", "unit": " £/mo",
            "items": [("A take-home", a[0], "#ff9f0a"),
                      ("B take-home", b[0], "#30d158"),
                      ("A total comp", a[1], "#cc7a00"),
                      ("B total comp", b[1], "#1f9d43")]}


MONEY_CALCULATORS["Graduate Offer Comparator"] = {
    "fields": [num("A salary (£)", "35000"),
               num("A employer pension (%)", "5"),
               num("A employee pension (%)", "5"),
               num("A bonus (£/yr)", optional=True),
               num("A sign-on (£)", optional=True),
               num("A commute/rent (£/mo)", optional=True),
               num("B salary (£)", "38000"),
               num("B employer pension (%)", "5"),
               num("B employee pension (%)", "5"),
               num("B bonus (£/yr)", optional=True),
               num("B sign-on (£)", optional=True),
               num("B commute/rent (£/mo)", optional=True),
               choice("Student loan",
                      ["Plan 5", "Plan 2", "Plan 1", "Plan 4",
                       "Postgraduate", "None"], "Plan 5"),
               num("Hours per week", "37.5")],
    "rows": ["A take-home / month", "B take-home / month",
             "A total comp / month", "B total comp / month",
             "A after commute / month", "B after commute / month",
             "3-year difference (B − A)", "Effective hourly difference"],
    "compute": _r2_offer_compare,
    "chart": _r2_offer_chart,
    "about": "Two job offers compared on what actually lands: "
             "take-home after tax, NI and student loan, employer "
             "pension on top, commute or rent difference taken off.",
}

MONEY_CALCULATORS["Club Treasurer Splitter"] = {
    "fields": [num("Total invoice (£)"), num("Club subsidy (£)", optional=True),
               num("Full-rate players", "20"),
               num("Rookie players", optional=True),
               num("Rookie discount (%)", "0"),
               num("Dropout buffer (%)", "5"),
               choice("Round up to", ["£0.50", "£1.00", "£5.00"], "£1.00")],
    "rows": ["Rookie fee", "Net cost", "Target (with buffer)",
             "Total collected", "Surplus to club pot",
             "Break-even full-rate payers"],
    "compute": _r2_club_treasurer,
    "about": "Split a coach hire, kit order or referee bill across "
             "the squad — subsidy, rookie discount and a dropout "
             "buffer in, a per-player fee that always rounds up out.",
}


def _r2_journey_cost(v, fmt):
    dist = v["One-way distance (miles)"]
    mpg = v["Fuel economy (mpg)"]
    price = v["Fuel price (p/L)"]
    people = v["People splitting"] or 1
    if None in (dist, mpg, price) or dist <= 0 or mpg <= 0 \
            or price <= 0 or people <= 0:
        return None
    miles = dist * (2 if v["Trip"] == "Return" else 1)
    litres = miles / mpg * 4.54609  # UK gallon in litres
    cost = litres * price / 100
    per_person = cost / people
    train = v["Train ticket (£)"]
    if train:
        diff = per_person - train
        vs_train = f"{'+' if diff >= 0 else '−'}{money(abs(diff))} " \
                   f"({'car dearer' if diff >= 0 else 'car cheaper'})"
    else:
        vs_train = "— (add a ticket price)"
    rows = [f"{litres:,.1f} L", money(per_person), money(miles * 0.45),
            vs_train, f"{cost / miles * 100:.1f}p"]
    return money(cost), "total fuel", rows, \
        "Fuel only — the HMRC 45p/mile row is the honest full-cost " \
        "benchmark once tyres, servicing and depreciation count"


MONEY_CALCULATORS["Journey Cost"] = {
    "fields": [num("One-way distance (miles)", "76"),
               num("Fuel economy (mpg)", "45"),
               num("Fuel price (p/L)", "140"),
               num("People splitting", "1"),
               choice("Trip", ["Return", "One-way"]),
               num("Train ticket (£)", optional=True)],
    "rows": ["Fuel used", "Cost per person", "HMRC 45p/mile benchmark",
             "vs train (per person)", "Cost per mile"],
    "compute": _r2_journey_cost,
    "about": "What a drive actually costs in fuel, split per person, "
             "with the train fare and the HMRC full-cost rate alongside "
             "— Liverpool to Sheffield defaults included.",
}


def _r2_bill_settler(v, fmt):
    raw = v["Payments"] or ""
    step = float(v["Round transfers to"][1:])
    paid = {}
    for line in raw.splitlines():
        line = line.strip()
        if not line:
            continue
        if ":" in line:
            name, _sep, amount = line.rpartition(":")
        elif "," in line:
            name, _sep, amount = line.rpartition(",")
        else:
            return None
        try:
            value = float(amount.strip().replace("£", ""))
        except ValueError:
            return None
        if value < 0 or not name.strip():
            return None
        paid[name.strip()] = paid.get(name.strip(), 0.0) + value
    if len(paid) < 2:
        return None
    total = sum(paid.values())
    share = total / len(paid)
    # work in whole step units so rounded transfers settle exactly
    units = {name: int(round((amount - share) / step))
             for name, amount in paid.items()}
    drift = sum(units.values())
    if drift and units:
        biggest = max(units, key=lambda n: abs(units[n]))
        units[biggest] -= drift
    debtors = sorted(([n, -u] for n, u in units.items() if u < 0),
                     key=lambda x: -x[1])
    creditors = sorted(([n, u] for n, u in units.items() if u > 0),
                       key=lambda x: -x[1])
    transfers = []
    di = ci = 0
    while di < len(debtors) and ci < len(creditors):
        amount = min(debtors[di][1], creditors[ci][1])
        if amount > 0:
            transfers.append((debtors[di][0], creditors[ci][0],
                              amount * step))
        debtors[di][1] -= amount
        creditors[ci][1] -= amount
        if debtors[di][1] == 0:
            di += 1
        if creditors[ci][1] == 0:
            ci += 1
    names = ["Total spent", "Fair share", "Transfers needed"] + \
        [f"{debtor} → {creditor}" for debtor, creditor, _a in transfers]
    rows = [money(total), money(share), f"{len(transfers)}"] + \
        [money(amount) for _d, _c, amount in transfers]
    return money(share), "each", rows, \
        "Equal split across everyone listed (put 'Name: 0' for anyone " \
        "who hasn't paid yet); transfers are the greedy fewest, " \
        "rounded to the chosen step", names


MONEY_CALCULATORS["Bill Settler"] = {
    "fields": [{"label": "Payments", "type": "area",
                "default": "Alex: 42.50\nBen: 0\nSam: 18.00",
                "optional": False},
               choice("Round transfers to", ["£0.01", "£0.50", "£1.00"])],
    "rows": ["Total spent", "Fair share", "Transfers needed"],
    "compute": _r2_bill_settler,
    "about": "Who paid what, in — the fewest bank transfers that "
             "settle everyone up, out. One 'Name: amount' per line.",
}


# --- Body: weight-loss trajectory -------------------------------------------

def _r2_weight_trajectory(v, fmt):
    from datetime import date, timedelta
    if v["Mode"] == "Change between two weights":
        # the old standalone Weight Change tool, folded in as a mode:
        # same inputs, same rows, same numbers
        start = v.get("Start weight (kg)")
        current = v["Current weight (kg)"]
        if start is None or current is None or start <= 0 \
                or current <= 0:
            return None
        out = _weight_change({"Start weight (kg)": start,
                              "Current weight (kg)": current}, fmt)
        if out is None:
            return None
        return out[0], out[1], out[2], out[3], \
            ["Change", "Change %", "Current", "Start"]
    current = v["Current weight (kg)"]
    target = v["Target weight (kg)"]
    if current is None or target is None or target <= 0:
        return None
    # the projection needs weight still to lose; the adaptive check
    # only needs the recorded loss, so reaching the target already
    # must not reject it
    if v["Mode"] != "Adaptive TDEE check" and current <= target:
        return None
    to_lose = max(current - target, 0)
    if v["Mode"] == "Adaptive TDEE check":
        intake = v["Recent intake (kcal/day)"]
        lost = v["Weight lost (kg)"]
        weeks_n = v["Over (weeks)"]
        if None in (intake, lost, weeks_n) or lost <= 0 or weeks_n <= 0:
            return None
        rate = lost / weeks_n
        tdee = intake + lost * 7700 / (7 * weeks_n)
        headline, unit = f"{tdee:,.0f}", "kcal/day true TDEE"
    else:
        rate = v["Weekly loss rate (kg)"] or 0.5
        if rate <= 0:
            return None
        tdee = None
        weeks_total = to_lose / rate
        when = date.today() + timedelta(days=weeks_total * 7)
        headline, unit = when.strftime("%d %b %Y"), "projected target date"
    weeks_total = to_lose / rate
    deficit = rate * 7700 / 7

    def checkpoint(weeks):
        weight = max(target, current - rate * weeks)
        return f"{weight:,.1f} kg"

    rows = [f"{to_lose:,.1f} kg", f"{weeks_total:,.1f} weeks",
            f"{deficit:,.0f} kcal/day", checkpoint(4), checkpoint(8),
            checkpoint(12),
            f"{tdee:,.0f} kcal/day" if tdee else
            "— (use Adaptive TDEE check)"]
    return headline, unit, rows, \
        "Built on the 7,700 kcal/kg rule of thumb — an approximation: " \
        "glycogen and water shifts can swamp fat change over less " \
        "than 3–4 weeks, so judge the trend, not single weigh-ins"


def _r2_weight_trajectory_chart(v):
    if v["Mode"] == "Change between two weights":
        return None
    current = v["Current weight (kg)"]
    target = v["Target weight (kg)"]
    if current is None or target is None or current <= target:
        return None
    if v["Mode"] == "Adaptive TDEE check":
        lost, weeks_n = v["Weight lost (kg)"], v["Over (weeks)"]
        if not lost or not weeks_n or weeks_n <= 0:
            return None
        rate = lost / weeks_n
    else:
        rate = v["Weekly loss rate (kg)"] or 0.5
    if rate <= 0:
        return None
    weeks_total = (current - target) / rate
    points = []
    steps = max(2, min(52, int(weeks_total) + 1))
    for i in range(steps + 1):
        week = weeks_total * i / steps
        points.append((week, max(target, current - rate * week)))
    return {"type": "line", "x_unit": "weeks",
            "hline": (target, "target"),
            "series": [{"points": points, "color": "accent",
                        "label": "Projected weight (kg)"}]}


BODY_CALCULATORS["Weight-Loss Trajectory"] = {
    "fields": [choice("Mode", ["Project from rate", "Adaptive TDEE check",
                               "Change between two weights"]),
               num("Current weight (kg)", "92"),
               num("Target weight (kg)", "80"),
               num("Weekly loss rate (kg)", "0.5"),
               num("Recent intake (kcal/day)", optional=True),
               num("Weight lost (kg)", optional=True),
               num("Over (weeks)", optional=True),
               num("Start weight (kg)", optional=True)],
    "rows": ["Weight to lose", "Weeks to target", "Daily deficit needed",
             "Weight in 4 weeks", "Weight in 8 weeks", "Weight in 12 weeks",
             "Implied true TDEE"],
    "compute": _r2_weight_trajectory,
    "chart": _r2_weight_trajectory_chart,
    "about": "Project the road from today's weight to target at a "
             "weekly rate — or work backwards from what you actually "
             "ate and lost to find your real-world TDEE. The third mode "
             "just compares two weights: start vs current, as kilos "
             "and percent.",
}


# --- Sport: kicking & punting ------------------------------------------------

def _r2_kick_ballistics(v, fmt):
    import math
    dist = v["Distance (yards)"]
    hang = v["Hang time (s)"]
    if not dist or not hang or dist <= 0 or hang <= 0:
        return None
    g = 9.81
    dist_m = dist * 0.9144
    vy = g * hang / 2
    vx = dist_m / hang
    speed = math.hypot(vx, vy)
    angle = math.degrees(math.atan2(vy, vx))
    apex_m = vy ** 2 / (2 * g)
    wind = v["Wind (mph)"] or 0
    # first-order drift: the ball adopts the wind gradually, so the
    # average carry effect is roughly half wind speed × hang time
    drift_yd = 0.5 * wind * 0.44704 * hang / 0.9144
    rows = [f"{angle:.1f}°",
            f"{apex_m * 3.28084:.0f} ft ({apex_m:.1f} m)",
            f"{vx * 2.23694:.1f} mph",
            f"{dist + drift_yd:,.0f} yds",
            f"{dist_m:,.1f} m"]
    notes = {
        "Punt": "For reference, ~4.0 s is a solid college punt hang "
                "time and NFL punters average a touch more. ",
        "Field Goal": "Field-goal trajectory is flatter and quicker "
                      "than a punt's — treat the apex as an estimate. ",
        "Kickoff": "Kickoffs trade hang for distance; ~4.0 s with "
                   "60+ yards is a strong college kickoff. ",
    }
    return f"{speed * 2.23694:.1f}", "mph launch speed", rows, \
        notes[v["Kick type"]] + \
        "Vacuum projectile maths: drag and spiral lift mean the true " \
        "launch speed was likely ~10–15% higher than this"


def _r2_kick_chart(v):
    import math
    dist = v["Distance (yards)"]
    hang = v["Hang time (s)"]
    if not dist or not hang or dist <= 0 or hang <= 0:
        return None
    g = 9.81
    dist_m = dist * 0.9144
    vy, vx = g * hang / 2, dist_m / hang
    points = []
    for i in range(41):
        x_m = dist_m * i / 40
        y_m = vy * (x_m / vx) - 0.5 * g * (x_m / vx) ** 2
        points.append((x_m / 0.9144, max(0.0, y_m * 3.28084)))
    return {"type": "line", "x_unit": "yards",
            "series": [{"points": points, "color": "accent",
                        "label": "Height (ft)"}]}


SPORT_CALCULATORS["Kicking & Punting"] = {
    "fields": [num("Distance (yards)", "45"), num("Hang time (s)", "4.2"),
               num("Wind (mph)", optional=True),
               choice("Kick type", ["Punt", "Field Goal", "Kickoff"])],
    "rows": ["Launch angle", "Apex height", "Horizontal speed",
             "Wind-adjusted range", "Distance (metres)"],
    "compute": _r2_kick_ballistics,
    "chart": _r2_kick_chart,
    "about": "Distance and hang time turned into launch speed, apex "
             "and a wind-adjusted range — special-teams feedback from "
             "two numbers you can measure on any field.",
}


# formula lines for the round 2 tools (labels substituted by the GUI)
FORMULAS.update({
    "Brayton Cycle": "T2s = T1 × rp^((γ−1)/γ), η from actual T2/T4 "
                     "at rp = {Pressure ratio}",
    "Compressible Flow": "T0/T = 1 + (γ−1)/2 × M², γ = {Gamma}",
    "Heat Exchanger (LMTD & NTU)": "LMTD = (ΔT1 − ΔT2) ÷ ln(ΔT1/ΔT2)",
    "Flue Gas & FGR": "CH₄ + 2(1+e)(O₂ + r·N₂) with {FGR ratio (%)}% "
                      "of the flue gas recycled · r = (100 − "
                      "{Air O₂ (%)}) ÷ {Air O₂ (%)}",
    "Journey Cost": "Litres = miles ÷ {Fuel economy (mpg)} mpg × 4.54609",
    "Club Treasurer Splitter": "Fee = (invoice − subsidy) × "
                               "(1 + buffer) ÷ effective players, "
                               "rounded up",
    "Input Shaper & PA": "PA = {PA start} + height × {PA factor}",
})
