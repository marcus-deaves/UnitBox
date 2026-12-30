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


def _bmr(v, fmt):
    sex, weight, height, age = v["Sex"], v["Weight (kg)"], v["Height (cm)"], v["Age"]
    if min(weight, height, age) <= 0:
        return None
    if sex == "Male":
        mifflin = 10 * weight + 6.25 * height - 5 * age + 5
        harris = 13.397 * weight + 4.799 * height - 5.677 * age + 88.362
    else:
        mifflin = 10 * weight + 6.25 * height - 5 * age - 161
        harris = 9.247 * weight + 3.098 * height - 4.330 * age + 447.593
    rows = [f"{mifflin:,.0f} kcal", f"{harris:,.0f} kcal",
            f"{mifflin * 7:,.0f} kcal", f"{mifflin / 24:,.0f} kcal"]
    return f"{mifflin:,.0f}", "kcal / day", rows, "Mifflin-St Jeor equation"


ACTIVITY = {
    "Sedentary (desk job)": 1.2,
    "Lightly active": 1.375,
    "Moderately active": 1.55,
    "Very active": 1.725,
    "Athlete": 1.9,
}


def _tdee(v, fmt):
    sex, weight, height, age = v["Sex"], v["Weight (kg)"], v["Height (cm)"], v["Age"]
    if min(weight, height, age) <= 0:
        return None
    bmr = 10 * weight + 6.25 * height - 5 * age + (5 if sex == "Male" else -161)
    tdee = bmr * ACTIVITY[v["Activity level"]]
    rows = [f"{bmr:,.0f} kcal", f"{tdee:,.0f} kcal", f"{tdee - 500:,.0f} kcal",
            f"{tdee - 1000:,.0f} kcal", f"{tdee + 500:,.0f} kcal"]
    return f"{tdee:,.0f}", "kcal / day", rows, \
        "Maintenance calories. A 500 kcal deficit ≈ 0.5 kg lost per week."


def _body_fat(v, fmt):
    import math
    sex, height = v["Sex"], v["Height (cm)"]
    neck, waist = v["Neck (cm)"], v["Waist (cm)"]
    hip = v["Hip (cm) — women"] or 0
    weight = v["Weight (kg)"] or 0
    if min(height, neck, waist) <= 0 or waist <= neck:
        return None
    h_in, n_in, w_in, hip_in = height / 2.54, neck / 2.54, waist / 2.54, hip / 2.54
    if sex == "Male":
        denom = 1.0324 - 0.19077 * math.log10(w_in - n_in) + 0.15456 * math.log10(h_in)
    else:
        if hip <= 0 or waist + hip <= neck:
            return None
        denom = 1.29579 - 0.35004 * math.log10(w_in + hip_in - n_in) \
            + 0.22100 * math.log10(h_in)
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
    return f"{devine:.1f}", "kg", rows, "Devine formula, with the healthy BMI range for comparison"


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
    if weight <= 0:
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
    return f"{seconds // 60}:{seconds % 60:02d}"


def _pace(v, fmt):
    distance = v["Distance (km)"]
    minutes, seconds = v["Time (minutes)"], v["Time (seconds)"] or 0
    if distance <= 0 or minutes < 0 or (minutes == 0 and seconds == 0):
        return None
    total = minutes * 60 + seconds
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
        "rows": ["Category", "Healthy minimum", "Healthy maximum", "To healthy max"],
        "compute": _bmi,
    },
    "BMR": {
        "fields": [choice("Sex", ["Male", "Female"]), num("Weight (kg)"),
                   num("Height (cm)"), num("Age")],
        "rows": ["Mifflin-St Jeor", "Harris-Benedict", "Per week", "Per hour"],
        "compute": _bmr,
    },
    "TDEE & Calories": {
        "fields": [choice("Sex", ["Male", "Female"]), num("Weight (kg)"),
                   num("Height (cm)"), num("Age"),
                   choice("Activity level", list(ACTIVITY), "Moderately active")],
        "rows": ["BMR", "Maintenance", "Lose ~0.5 kg/week", "Lose ~1 kg/week",
                 "Gain ~0.5 kg/week"],
        "compute": _tdee,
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
    "Weight Change": {
        "fields": [num("Start weight (kg)"), num("Current weight (kg)")],
        "rows": ["Change", "Change %", "Current", "Start"],
        "compute": _weight_change,
    },
}


# --------------------------------------------------------------- Money mode

def _compound(v, fmt):
    principal = v["Starting amount (£)"]
    monthly = v["Monthly contribution (£)"] or 0
    rate, years = v["Annual return (%)"], v["Years"]
    if principal < 0 or years <= 0 or rate <= -100:
        return None
    i, n = rate / 100 / 12, int(years * 12)
    if i == 0:
        balance = principal + monthly * n
    else:
        balance = principal * (1 + i) ** n + monthly * (((1 + i) ** n - 1) / i)
    contributed = principal + monthly * n
    rows = [money(balance), money(contributed), money(balance - contributed),
            money(principal * (1 + rate / 100) ** years)]
    return money(balance), "", rows, "Monthly compounding, contributions at month end"


def _savings_goal(v, fmt):
    target = v["Target (£)"]
    current = v["Already saved (£)"] or 0
    rate, years = v["Annual return (%)"], v["Years"]
    if target <= 0 or years <= 0:
        return None
    i, n = rate / 100 / 12, int(years * 12)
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
    if hours <= 0:
        return None
    if v["Convert"] == "Annual salary → hourly":
        amount = v["Annual salary (£)"]
        if amount <= 0:
            return None
        hourly = amount / (hours * 52)
        rows = [money(amount / 12), money(amount / 52), money(hourly),
                money(amount)]
        return money(hourly), "per hour", rows, "52 weeks a year"
    amount = v["Hourly rate (£)"]
    if amount <= 0:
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
    if bill <= 0 or people <= 0:
        return None
    tip = bill * tip_pct / 100
    total = bill + tip
    rows = [money(tip), money(total), money(total / people), money(tip / people)]
    return money(total / people), "per person", rows, "Bill split including the tip"


def _discount_vat(v, fmt):
    price, discount = v["Price (£)"], v["Discount (%)"] or 0
    if price <= 0:
        return None
    final = price * (1 - discount / 100)
    rows = [money(final), money(price - final), money(final * 1.2),
            money(final / 1.2), money(final - final / 1.2)]
    return money(final), "", rows, "VAT rows at the UK 20% rate, on the discounted price"


def _loan(v, fmt):
    amount, rate, years = v["Loan amount (£)"], v["Annual rate (%)"], v["Years"]
    if amount <= 0 or years <= 0:
        return None
    i, n = rate / 100 / 12, int(years * 12)
    if i == 0:
        monthly = amount / n
    else:
        monthly = amount * i / (1 - (1 + i) ** -n)
    rows = [money(monthly), money(monthly * n), money(monthly * n - amount),
            f"{n} months"]
    return money(monthly), "per month", rows, "Fixed-rate repayment loan / mortgage maths"


def _roi(v, fmt):
    invested, returned = v["Amount invested (£)"], v["Amount returned (£)"]
    years = v["Years held (optional)"] or 0
    if invested <= 0:
        return None
    roi = (returned - invested) / invested * 100
    rows = [f"{roi:+.2f}%", money(returned - invested)]
    if years > 0 and returned > 0:
        rows.append(f"{((returned / invested) ** (1 / years) - 1) * 100:+.2f}%")
    else:
        rows.append("—")
    rows.append(money(returned))
    return f"{roi:+.2f}", "%", rows, "Return on investment; annualised row needs years held"


def _pay_rise(v, fmt):
    current, rise = v["Current salary (£)"], v["Rise (%)"]
    if current <= 0:
        return None
    new = current * (1 + rise / 100)
    rows = [money(new), money(new - current), money(new / 12),
            money((new - current) / 12)]
    return money(new), "per year", rows, "Gross salary before and after the rise"


def _cagr(v, fmt):
    start, end, years = v["Start value (£)"], v["End value (£)"], v["Years"]
    if start <= 0 or end <= 0 or years <= 0:
        return None
    cagr = ((end / start) ** (1 / years) - 1) * 100
    rows = [f"{cagr:+.2f}%", f"{(end / start - 1) * 100:+.2f}%",
            f"{end / start:.2f}×", money(end - start)]
    return f"{cagr:+.2f}", "% per year", rows, \
        "Compound annual growth rate — e.g. a Trading 212 portfolio"


MONEY_CALCULATORS = {
    "Compound Interest": {
        "fields": [num("Starting amount (£)"), num("Monthly contribution (£)", optional=True),
                   num("Annual return (%)"), num("Years")],
        "rows": ["Final balance", "You put in", "Interest earned", "No contributions"],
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
        "fields": [num("Price (£)"), num("Discount (%)", optional=True)],
        "rows": ["After discount", "You save", "Incl. 20% VAT", "Excl. VAT",
                 "VAT amount"],
        "compute": _discount_vat,
    },
    "Loan Payment": {
        "fields": [num("Loan amount (£)"), num("Annual rate (%)"), num("Years")],
        "rows": ["Monthly payment", "Total repaid", "Total interest", "Term"],
        "compute": _loan,
    },
    "ROI": {
        "fields": [num("Amount invested (£)"), num("Amount returned (£)"),
                   num("Years held (optional)", optional=True)],
        "rows": ["ROI", "Profit", "Annualised (CAGR)", "Returned"],
        "compute": _roi,
    },
    "Pay Rise": {
        "fields": [num("Current salary (£)"), num("Rise (%)")],
        "rows": ["New salary", "Annual increase", "New monthly", "Monthly increase"],
        "compute": _pay_rise,
    },
    "CAGR": {
        "fields": [num("Start value (£)"), num("End value (£)"), num("Years")],
        "rows": ["CAGR", "Total growth", "Multiple", "Gain"],
        "compute": _cagr,
    },
}
