# Weight Converter — Engineering, Body & Money

A converter and calculator app that started life in 2022 as metres/feet and
kilograms/stone. A mode menu under the title switches between three books:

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
- **Temperature** — °C, °F, kelvin
- **Classic pairs** — metres ↔ feet/inches, kilograms ↔ stone/pounds

**Body** — BMI, BMR, TDEE & calories, body fat (US Navy), ideal weight,
macros, protein, water intake, one-rep max, weight change.

**Money** — compound interest, savings goal, salary converter, percentage,
tip & split, discount & VAT, loan payment, ROI, pay rise, CAGR, rule of 72,
inflation.

**Sport** — race predictor (Riegel), VO2 max, heart rate zones, calories
burned, Elo rating, NFL passer rating, steps, pace.

**Kitchen** — grams to cups (per-ingredient densities), oven temperatures
(°C / °F / Gas Mark), recipe scaler, rice & pasta yields.

**Maths** — statistics for a list of numbers, ratio, fraction, quadratic
solver, Pythagoras.

**Workshop** — Ohm's law (any two of V/I/R/P), filament cost for 3D prints,
resistor colour codes.

The calculator selections were picked from Omni Calculator's health, finance,
sports, food and maths catalogues (the ones relevant to training, weight
loss, personal finance, cooking and the workbench) and implemented from the
standard published formulas.

Each mode has its own colour theme — blue for Engineering, green for Body,
orange for Money, purple for Sport, pink for Kitchen, teal for Maths and
indigo for Workshop. Every item carries a short summary of what it does, and
most calculators have a chart: a category gauge for BMI and body fat, a
growth curve for compound interest and savings goals, comparison bars for
TDEE, macros, one-rep max training loads and more. The table under the
result — every unit, or a calculator's breakdown — and the charts only
appear when the window is maximised.

All unit factors use the exact international definitions (1 inch = 0.0254 m,
1 pound = 0.45359237 kg, 1 stone = 14 lb, 1 mile = 1609.344 m).

## Files

- `conversion_functions.py` — the unit tables and conversion maths
- `calculators.py` — the Body and Money calculators and their formulas
- `converter.py` — console version of the unit converter
- `converter_gui.pyw` — GUI version: Apple-style dark interface, mode menu
  (Engineering / Body / Money), sidebar, grouped panels, instant live results,
  adjustable precision, swap button, copy result, and the conversion factor or
  formula shown under the result

## Running it

Console: `python converter.py`
GUI: double-click `converter_gui.pyw` — the `.pyw` extension runs it with
pythonw, so no console window opens alongside it. From a terminal:
`pyw converter_gui.pyw`

The interface is built with CustomTkinter and the charts with matplotlib:

py -m pip install customtkinter matplotlib

Without CustomTkinter the app opens a small window showing that command;
without matplotlib everything works except the charts. Charts are rendered
offscreen and shown as images, with a hover readout on the line charts.
All conversion and calculator maths is plain standard-library Python.
