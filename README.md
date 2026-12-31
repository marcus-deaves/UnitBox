# UnitBox — Engineering, Body, Money, Date, Sport, Kitchen, Maths, Workshop & Dev

A converter and calculator app that started life in 2022 as metres/feet and
kilograms/stone. A sidebar of colour-coded mode pills switches between
nine books — 125 tools in all. Within each book the sidebar groups
the tools under light section headings (Workshop, for example:
Thermo & Fluids, 3D Printing, Mechanics, Electrical, DIY & Home), so
the lists stay scannable; pins, search and keyboard navigation are
unaffected. A Dec 2026 compaction trimmed four tools and folded six
overlapping pairs into single tools with a mode selector (BMR & TDEE,
Discount & VAT with VAT add/remove built in, ROI & CAGR, Filament &
Spool, Resistor Code reading bands both ways, and Weight Change as a
mode of Weight-Loss Trajectory). A follow-up tidy folded Mortgage
Overpayment into Mortgage (one optional overpayment field) and
rehoused three tools — Base Converter to Dev, One-Rep Max to Sport,
Percentage to Maths. Saved pins, history, presets, notes
and inputs under the old names are migrated automatically on load:

**Engineering** — the unit converter:

- **Length** — mm, cm, m, km, micrometres, inches, feet, yards, miles,
  thou (mil); the all-units table adds a workshop row giving the length
  as fractional inches (nearest 1/16" and 1/32")
- **Mass** — g, kg, tonnes, ounces, pounds, stone
- **Pressure** — Pa, kPa, MPa, GPa, bar, psi, atmospheres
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

**Body** — BMI, BMR & TDEE (both BMR formulas plus maintenance and
deficit/surplus targets in one), body fat (US Navy), ideal weight,
macros, protein, water intake, sleep cycles,
weight-loss trajectory (projected target date from a weekly rate,
back-solve your true TDEE from recent intake and weigh-ins, or a
simple start-vs-current change check).

**Money** — live currency converter (rates from open.er-api.com, cached
for offline use, optional custom rate, major-currency table), compound
interest (with an optional inflation rate and a real-terms balance,
plus optional portfolio pie weights splitting the monthly contribution
and the end balance), savings goal, salary converter,
tip & split, discount & VAT (a second discount stacks in sequence —
promos plus staff discount — and with no discount entered it is the
plain VAT add/remove tool, at any rate), loan payment, mortgage
(with an optional monthly overpayment showing the term cut and the
interest saved), unit price (with
two-pack comparison), ROI & CAGR, pay rise, rule of 72, inflation, UK
take-home pay (2025/26 tax — England/Wales/NI or Scottish bands — NI,
pension, student loan including Plan 5, and an optional bonus with its
marginal rate; with a where-it-goes chart), student loan projector
(year-by-year balance, total repaid and write-off for every plan),
stamp duty, break-even, credit card payoff (with
balance curve), emergency fund, net worth,
graduate offer comparator (two offers through the same 2025/26
engine — net pay, pension, commute, sign-on, 3-year gap), club
treasurer splitter (invoice split with rookie discounts, subsidy,
buffer and round-up fees), journey cost (fuel against the HMRC
45p/mile benchmark and the train), bill settler (paste who paid what,
get the fewest settling transfers).
Mortgage, loan and compound interest have a year-by-year Schedule
viewer, and any result can be snapshotted to compare against tweaks.

**Date** — days between dates, add/subtract days (calendar or business
days), age calculator, time zone converter. On Windows, install the
tzdata package (`py -m pip install tzdata`) for daylight-saving rules.

**Sport** — race predictor (Riegel), race splits (even or
negative-split pacing; per-km splits for 5K), VO2 max, heart rate
zones, calories burned, Elo rating, NFL passer rating, fantasy points
(kickers included), kicking & punting (launch speed, angle and apex
from distance and hang time), pace, barbell plate loader, one-rep max.

**Kitchen** — grams to cups (per-ingredient densities), oven temperatures
(°C / °F / Gas Mark), recipe scaler (paste the whole ingredient list;
scale by a multiplier or by round/rectangular pan size), roast timer
(per-cut timings, core temperatures, and the put-it-in time worked back
from when you want to serve), rice & pasta yields, baker's percentages,
air fryer converter (extra items timed to finish together), meal-prep
splitter (batch ingredients to per-portion calories, protein and cost).

**Maths** — statistics for a list of numbers (mode, quartiles, both
standard deviations, standard error, 95% confidence interval, IQR
outliers, histogram chart), ratio, fraction, percentage, quadratic solver
(with plotted parabola and complex roots), Pythagoras,
GCD & LCM, combinations, section properties (area, centroid, second
moment of area, section modulus and radius of gyration for rectangle,
hollow box, circle, tube and I-beam), linear regression (least-squares
fit, R², predictions and a scatter chart).

**Workshop** — Ohm's law (any two of V/I/R/P), voltage divider, LED
resistor, resistors in series/parallel, electricity cost, filament &
spool for 3D prints (print cost and length plus spool contents in
one, across seven filament materials), resistor colour codes
(bands→value and value→bands in one tool,
with a drawn resistor), paint calculator,
concrete calculator, battery runtime, wire gauge (AWG), 3D print job
cost (now with failure-rate and printer depreciation costs), fuel economy, E-steps calibration (Marlin E-steps
or Klipper rotation_distance, plus a wall-thickness flow check),
RC filter cutoff, capacitor
code reader, 555 timer, tile & flooring estimator, ISO
metric thread & tap drill (tap drill, minor/pitch diameters, tensile
stress area, ISO 273 clearance holes, heat-set insert and self-tap
pilot holes), bolt torque & preload (proof loads for classes 4.6–12.9
and A2-70), gear ratio, volumetric flow (extrusion rate and the speed a
hotend can feed), stress & safety factor (against yield, for common
materials) and beam bending & deflection (simply supported and
cantilever beams, point or uniform loads, with a deflection curve),
Brayton cycle (cold-air-standard gas turbine: efficiency, component
temperatures, back-work ratio, power), compressible flow (isentropic
ratios and normal shock from Mach or P/P0), heat exchanger (LMTD and
ε-NTU side by side), flue gas & FGR (methane combustion with a solved
recycle balance — dry CO₂/O₂ and the diluted oxidiser O₂), input
shaper & PA (Klipper max-accel estimates and pressure-advance tower
maths).

**Dev** — colour converter (hex / RGB / HSL, with live swatch and WCAG
contrast ratios), Unix timestamp converter, bitwise operations,
base converter, character info (codepoint, UTF-8 bytes, HTML entity), CIDR/subnet
calculator, Base64 & URL codec, cron expression explainer (with next
run times), file transfer time, text hashes.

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
copies a plain answer. A My Constants name answers with its value, and
names work inside arithmetic too. It also takes a tool name plus positional
numbers — "bmi 85 175", "ohm 12 0.5", "esteps 93 100 97.5" — and
answers inline; Enter opens the tool with those values filled in.
Arrow keys move through the results.

**Batch mode** — the Batch… button on any calculator (or an Engineering
category) runs it over a pasted list of values for one field, with the
other inputs as they stand, and shows a results table you can copy or
export as CSV.

**Scratchpad** — Ctrl+W opens a multi-line scratchpad: one calculation
per line, variables (`d = 12 mm`), `ans` for the last answer, and unit
conversions ("12 mm in m") alongside plain arithmetic. My Constants
are seeded as variables. The text is kept in the state file.

**My Constants & contexts** — Settings → My Constants names your own
numbers (petg_nozzle = 240, staff_disc = 15…) — use the name in any
field expression, the quick bar or the scratchpad. The ⌂ pill in the
sidebar switches between home contexts (Liverpool / Sheffield) whose
values override the base constants; switching never rewrites fields
you have already typed. Pasting a value with a unit into a field
converts it automatically — "12.5 bar" into a (kPa) field becomes 1250.

**Notes & custom tools** — every calculator has a "My note" field under
its form (your E-steps value, a project's numbers), saved per tool in
the state file. You can also define your own calculators in
`custom_tools.json` next to the state file — title, mode, fields and
formulas — and they load at startup with pins, history and presets like
any built-in tool.

**History** — Ctrl+H or the History button. Every result is logged with
its inputs; clicking an entry restores it. The app also reopens in the
mode, calculator and inputs you last used. State lives in
`converter_state.json` next to the app.

**Pins** — the Pin button pins the current calculator to the top of the
sidebar. Right-click a pin to file it into a group (up to four — Uni,
Club, Home…) and filter the list with the segmented control. Key inputs (interest rates, years, body weight…) have what-if
sliders under them, and most calculators show their formula with your
numbers substituted in, under the result.

**Copy All & Chain** — Copy All puts the inputs, result and full
breakdown on the clipboard as text. Chain sends the current result
straight into a field of another calculator (BMI's weight into Macros,
a salary into Take-Home Pay…).

**Settings (⚙ in the sidebar, or Ctrl+,)** — My Profile stores your
weight, height, age and sex and prefills the Body calculators. My
Constants and home contexts live there too (see above). Theme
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
  `python converter.py 75 kilograms pounds`, and every calculator from
  the terminal: `python converter.py calc --list`,
  `python converter.py calc "BMI" 85 175` or with named fields,
  `python converter.py calc "UK Take-Home Pay" "Gross salary (£)=30000"`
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
