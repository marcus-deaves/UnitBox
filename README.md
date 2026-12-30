# Weight Converter — Engineering Edition

A unit converter that started life in 2022 as metres/feet and kilograms/stone,
now covering the units an engineer actually reaches for:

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

All factors use the exact international definitions (1 inch = 0.0254 m,
1 pound = 0.45359237 kg, 1 stone = 14 lb, 1 mile = 1609.344 m).

## Files

- `conversion_functions.py` — the unit tables and conversion maths
- `converter.py` — console version: pick a category and units from the menus
- `converter_gui.pyw` — GUI version: Apple-style dark interface with a category
  sidebar, grouped panels, instant live results, a live table of the value in
  every unit of the category, adjustable precision, swap button, copy result,
  and the exact conversion factor shown under the result. The window resizes
  and maximises; the result and table grow to fill the space

## Running it

Console: `python converter.py`
GUI: double-click `converter_gui.pyw` — the `.pyw` extension runs it with
pythonw, so no console window opens alongside it. From a terminal:
`pyw converter_gui.pyw`

No dependencies — everything is Python standard library (Tkinter for the GUI).
