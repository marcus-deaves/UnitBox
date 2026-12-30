# UnitBox — Engineering, Body, Money, Date, Sport, Kitchen, Maths, Workshop & Dev

A converter and calculator app that started life in 2022 as metres/feet and
kilograms/stone. A sidebar of colour-coded mode pills switches between
nine books:

**Engineering** — the unit converter:

- **Length** — mm, cm, m, km, inches, feet, yards, miles
- **Mass** — g, kg, tonnes, ounces, pounds, stone
- **Pressure** — Pa, kPa, bar, psi, atmospheres
- **Power** — W, kW, horsepower (hp), metric horsepower (PS)
- **Torque** — Nm, pound-feet, pound-inches
- **Speed** — m/s, km/h, mph, knots
- **Volume** — mL, litres, m³, UK/US gallons, UK pints
- **Energy** — J, kJ, kWh, calories, BTU
- **Force** — N, kN, pound-force
- **Angle** — degrees, radians, revolutions
- **Area** — m², cm², km², ft², in², yd², miles², acres, hectares
- **Data Storage** — bits, bytes, KB/MB/GB/TB and KiB/MiB/GiB/TiB
- **Density** — kg/m³, g/cm³, g/mL, kg/L, lb/ft³, lb per US gallon
- **Flow Rate** — L/s, L/min, m³/h, US gallons/min, cubic feet/min
- **Frequency** — Hz, kHz, MHz, GHz, rpm
- **Time** — nanoseconds to years
- **Data Transfer Rate** — bps to Gbps, KB/s, MB/s, MiB/s
- **Temperature** — °C, °F, kelvin (with an absolute-zero guard)
- **Classic pairs** — metres ↔ feet/inches, kilograms ↔ stone/pounds

**Body** — BMI, BMR, TDEE & calories, body fat (US Navy), ideal weight,
macros, protein, water intake, one-rep max, weight change, sleep cycles.

**Money** — live currency converter (rates from open.er-api.com, cached
for offline use, optional custom rate, major-currency table), compound
interest, savings goal, salary converter, percentage, tip & split,
discount & VAT, loan payment, mortgage, VAT add/remove, unit price (with
two-pack comparison), ROI, pay rise, CAGR, rule of 72, inflation, UK
take-home pay (2025/26 tax, NI, pension, student loan — with a
where-it-goes chart), stamp duty, break-even, credit card payoff (with
balance curve), mortgage overpayment, emergency fund, net worth.
Mortgage, loan and compound interest have a year-by-year Schedule
viewer, and any result can be snapshotted to compare against tweaks.

**Date** — days between dates, add/subtract days (calendar or business
days), age calculator, time zone converter. On Windows, install the
tzdata package (`py -m pip install tzdata`) for daylight-saving rules.

**Sport** — race predictor (Riegel), race splits, VO2 max, heart rate
zones, calories burned, Elo rating, NFL passer rating, fantasy points,
steps, pace, barbell plate loader.

**Kitchen** — grams to cups (per-ingredient densities), oven temperatures
(°C / °F / Gas Mark), recipe scaler (paste the whole ingredient list),
rice & pasta yields, baker's percentages, air fryer converter.

**Maths** — statistics for a list of numbers (mode, quartiles, both
standard deviations, histogram chart), ratio, fraction, quadratic solver
(with plotted parabola and complex roots), Pythagoras, base converter,
GCD & LCM, combinations.

**Workshop** — Ohm's law (any two of V/I/R/P), voltage divider, LED
resistor, resistors in series/parallel, electricity cost, filament cost
and filament length/spool for 3D prints, resistor colour codes (reader
and finder, with a drawn resistor), square footage, paint calculator,
concrete calculator, battery runtime, wire gauge (AWG), 3D print job
cost, fuel economy, E-steps calibration, RC filter cutoff, capacitor
code reader, 555 timer, tile & flooring estimator, board feet.

**Dev** — colour converter (hex / RGB / HSL, with live swatch and WCAG
contrast ratios), Unix timestamp converter, bitwise operations,
character info (codepoint, UTF-8 bytes, HTML entity), CIDR/subnet
calculator, Base64 & URL codec, cron expression explainer (with next
run times), file transfer time, UUID/password generator, text hashes.

The calculator selections were picked from Omni Calculator's health, finance,
sports, food and maths catalogues (the ones relevant to training, weight
loss, personal finance, cooking and the workbench) and implemented from the
standard published formulas.

Each mode has its own colour theme — blue for Engineering, green for Body,
orange for Money, red for Date, purple for Sport, pink for Kitchen, teal
for Maths, indigo for Workshop and sky blue for Dev. Every item carries a
short summary of what it does, and many calculators have a chart: a
category gauge for BMI and body fat, a growth curve for compound interest
and savings goals, comparison bars for TDEE, macros, one-rep max training
loads and more. The table under the result — every unit, or a calculator's
breakdown — and the charts appear automatically on large windows, and
the Details setting (Ctrl+D) can force them on or off at any size.

**Quick bar** — Ctrl+K searches every calculator (titles, descriptions
and modes), or answers directly: type "75 kg in lb", "-10 c in f",
"1200 gbp to usd", "20% of 85" or "2^10" and the answer appears at the
top; Enter jumps to the full calculator with the values filled in, or
copies a plain answer. Arrow keys move through the results.

**History** — Ctrl+H or the History button. Every result is logged with
its inputs; clicking an entry restores it. The app also reopens in the
mode, calculator and inputs you last used. State lives in
`converter_state.json` next to the app.

**Pins** — the Pin button pins the current calculator to the top of the
sidebar. Key inputs (interest rates, years, body weight…) have what-if
sliders under them, and most calculators show their formula with your
numbers substituted in, under the result.

**Copy All & Chain** — Copy All puts the inputs, result and full
breakdown on the clipboard as text. Chain sends the current result
straight into a field of another calculator (BMI's weight into Macros,
a salary into Take-Home Pay…).

**Settings (⚙ in the sidebar, or Ctrl+,)** — My Profile stores your
weight, height, age and sex and prefills the Body calculators. Theme
switches dark/light/system, Units picks metric- or imperial-first
defaults for Engineering, Start in chooses the mode the app opens in,
plus UI zoom, always-on-top (Ctrl+T) and backup export/import. Modes
switch with the colour pill grid in the sidebar; the workspace scrolls,
so tall forms never clip. Wide windows (1400px+) lay calculator forms
out in two columns. Named Presets save a tool's exact inputs for
one-click recall. Window size, position and decimal places are
remembered between launches, and the state file is written atomically.

**Details & formats** — the breakdown table and charts appear
automatically on large windows; the Details control (Ctrl+D) forces
them on or off at any size. The Format control cycles the readout
between fixed decimals, scientific notation and SI engineering prefixes
(1.235 M, 450 µ). Breakdown rows are click-to-copy, invalid inputs get
a red border, charts save as 300-dpi PNGs, and history exports to CSV.
Shortcuts: F1 lists them all.

All unit factors use the exact international definitions (1 inch = 0.0254 m,
1 pound = 0.45359237 kg, 1 stone = 14 lb, 1 mile = 1609.344 m).

## Files

- `conversion_functions.py` — the unit tables and conversion maths
- `calculators.py` — the calculators for Body, Money, Date & Time, Sport,
  Kitchen, Maths, Workshop and Dev, and their formulas
- `converter.py` — console version of the unit converter; also one-shot:
  `python converter.py 75 kilograms pounds`
- `converter_gui.pyw` — GUI version: Apple-style interface (dark or
  light), sidebar mode pills (Engineering / Body / Money / Date / Sport /
  Kitchen / Maths / Workshop / Dev), grouped panels, instant live results,
  adjustable precision, swap button, copy result, and the conversion factor or
  formula shown under the result
- `tests/` — pytest regression tests for the calculator maths:
  `py -m pytest tests/ -q`

## Running it

Console: `python converter.py` (interactive) or with arguments for a
one-shot conversion.
GUI: double-click `converter_gui.pyw` — the `.pyw` extension runs it with
pythonw, so no console window opens alongside it. From a terminal:
`pyw converter_gui.pyw`

The interface is built with CustomTkinter and the charts with matplotlib:

py -m pip install customtkinter matplotlib

Without CustomTkinter the app opens a small window showing that command;
without matplotlib everything works except the charts. Charts are rendered
offscreen and shown as images, with a hover readout on the line charts.
All conversion and calculator maths is plain standard-library Python.
