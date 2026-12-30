"""Weight Converter - GUI version.

A simple Tkinter window over the functions in conversion_functions.py:
pick a conversion from the menu, type the value, press Convert.
"""

import tkinter as tk
from tkinter import ttk

from conversion_functions import (
    feet_inches_to_metres,
    kilograms_to_stone_pounds,
    metres_to_feet_inches,
    stone_pounds_to_kilograms,
)


def _metres(values):
    feet, inches = metres_to_feet_inches(values[0])
    return f"{values[0]:g} metres equals {feet} feet and {inches:g} inches."


def _feet_inches(values):
    metres = feet_inches_to_metres(values[0], values[1])
    return f"{values[0]:g} feet and {values[1]:g} inches equals {metres:g} metres."


def _kilograms(values):
    stone, pounds = kilograms_to_stone_pounds(values[0])
    return f"{values[0]:g} kilograms equals {stone} stone and {pounds} pounds."


def _stone_pounds(values):
    kilograms = stone_pounds_to_kilograms(values[0], values[1])
    return f"{values[0]:g} stone and {values[1]:g} pounds equals {kilograms:g} kilograms."


# Menu label: (input field labels, function that formats the result)
CONVERSIONS = {
    "Metres to feet and inches": (["Metres"], _metres),
    "Feet and inches to metres": (["Feet", "Inches"], _feet_inches),
    "Kilograms to stone and pounds": (["Kilograms"], _kilograms),
    "Stone and pounds to kilograms": (["Stone", "Pounds"], _stone_pounds),
}


class ConverterApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Weight Converter")
        self.resizable(False, False)

        ttk.Label(self, text="Conversion:").grid(row=0, column=0, padx=8, pady=8, sticky="w")
        self.choice = ttk.Combobox(self, values=list(CONVERSIONS), state="readonly", width=32)
        self.choice.grid(row=0, column=1, padx=8, pady=8)
        self.choice.bind("<<ComboboxSelected>>", lambda _event: self.build_fields())
        self.choice.set(list(CONVERSIONS)[0])

        self.fields_frame = ttk.Frame(self)
        self.fields_frame.grid(row=1, column=0, columnspan=2)
        self.entries = []

        ttk.Button(self, text="Convert", command=self.convert).grid(
            row=2, column=0, columnspan=2, pady=8)

        self.result = ttk.Label(self, text="")
        self.result.grid(row=3, column=0, columnspan=2, padx=8, pady=8)

        self.build_fields()

    def build_fields(self):
        for widget in self.fields_frame.winfo_children():
            widget.destroy()
        self.entries = []
        labels, _handler = CONVERSIONS[self.choice.get()]
        for row, label in enumerate(labels):
            ttk.Label(self.fields_frame, text=label + ":").grid(
                row=row, column=0, padx=8, pady=4, sticky="w")
            entry = ttk.Entry(self.fields_frame, width=16)
            entry.grid(row=row, column=1, padx=8, pady=4)
            self.entries.append(entry)
        self.result.config(text="")

    def convert(self):
        _labels, handler = CONVERSIONS[self.choice.get()]
        values = []
        for entry in self.entries:
            try:
                value = float(entry.get())
            except ValueError:
                self.result.config(text="Please enter numbers only.")
                return
            if value < 0:
                self.result.config(text="Please enter zero or more.")
                return
            values.append(value)
        self.result.config(text=handler(values))


if __name__ == "__main__":
    ConverterApp().mainloop()
