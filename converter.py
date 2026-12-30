"""Weight Converter - console version.

Converts length (metres <-> feet and inches) and
weight (kilograms <-> stone and pounds).
Run converter_gui.py instead if you want the windowed version.
"""

from conversion_functions import (
    feet_inches_to_metres,
    kilograms_to_stone_pounds,
    metres_to_feet_inches,
    stone_pounds_to_kilograms,
)


def get_number(prompt):
    """Ask until the user enters a number of zero or more."""
    while True:
        try:
            value = float(input(prompt))
        except ValueError:
            print("Please enter a number.")
            continue
        if value < 0:
            print("Please enter zero or more.")
            continue
        return value


def convert_length():
    direction = input("Convert (1) metres to feet/inches or (2) feet/inches to metres? ")
    if direction == "1":
        metres = get_number("How many metres? ")
        feet, inches = metres_to_feet_inches(metres)
        print(f"{metres:g} metres equals {feet} feet and {inches:g} inches.")
    elif direction == "2":
        feet = get_number("How many feet? ")
        inches = get_number("How many inches? ")
        print(f"{feet:g} feet and {inches:g} inches equals "
              f"{feet_inches_to_metres(feet, inches):g} metres.")
    else:
        print("Please choose 1 or 2.")


def convert_weight():
    direction = input("Convert (1) kilograms to stone/pounds or (2) stone/pounds to kilograms? ")
    if direction == "1":
        kilograms = get_number("How many kilograms? ")
        stone, pounds = kilograms_to_stone_pounds(kilograms)
        print(f"{kilograms:g} kilograms equals {stone} stone and {pounds} pounds.")
    elif direction == "2":
        stone = get_number("How many stone? ")
        pounds = get_number("How many pounds? ")
        print(f"{stone:g} stone and {pounds:g} pounds equals "
              f"{stone_pounds_to_kilograms(stone, pounds):g} kilograms.")
    else:
        print("Please choose 1 or 2.")


def main():
    while True:
        choice = input("\nConvert (l)ength, (w)eight, or (q)uit? ").strip().lower()
        if choice in ("l", "length"):
            convert_length()
        elif choice in ("w", "weight"):
            convert_weight()
        elif choice in ("q", "quit"):
            break
        else:
            print("Please enter 'length', 'weight' or 'quit'.")


if __name__ == "__main__":
    main()
