# Weight Converter

Converts measurements between metric and imperial:
- metres <-> feet and inches
- kilograms <-> stone and pounds

## Files

- `conversion_functions.py` — the conversion maths, using the exact definitions (1 inch = 0.0254 m, 1 pound = 0.45359237 kg, 1 stone = 14 lb)
- `converter.py` — console version: run it and follow the prompts
- `converter_gui.py` — GUI version (Tkinter): pick a conversion from the menu, type the value, press Convert

## Running it

Console: `python converter.py`
GUI: `python converter_gui.py`

No dependencies — everything is Python standard library.
