"""Unit Converter - console version (engineering edition).

Converts between units across ten categories (length, mass, pressure,
power, torque, speed, volume, energy, force, angle) plus temperature and
the classic imperial pairs (feet/inches, stone/pounds).
Run converter_gui.pyw instead if you want the windowed version.
"""

from conversion_functions import (
    TEMPERATURE_UNITS,
    UNITS,
    convert,
    convert_temperature,
    feet_inches_to_metres,
    kilograms_to_stone_pounds,
    metres_to_feet_inches,
    stone_pounds_to_kilograms,
)


def get_number(prompt, allow_negative=False):
    """Ask until the user enters a valid number."""
    while True:
        try:
            value = float(input(prompt))
        except ValueError:
            print("Please enter a number.")
            continue
        if value < 0 and not allow_negative:
            print("Please enter zero or more.")
            continue
        return value


def pick(prompt, options):
    """Ask the user to pick from a list by number. Returns the choice or None."""
    for i, option in enumerate(options, 1):
        print(f"  {i}. {option}")
    choice = input(prompt).strip()
    if choice.isdigit() and 1 <= int(choice) <= len(options):
        return options[int(choice) - 1]
    print("Invalid choice.")
    return None


def convert_category(category):
    units = TEMPERATURE_UNITS if category == "Temperature" else list(UNITS[category])
    print(f"Convert from:")
    from_unit = pick("From unit number: ", units)
    if from_unit is None:
        return
    print("Convert to:")
    to_unit = pick("To unit number: ", units)
    if to_unit is None:
        return
    value = get_number(f"How many {from_unit}? ", allow_negative=(category == "Temperature"))
    if category == "Temperature":
        result = convert_temperature(value, from_unit, to_unit)
    else:
        result = convert(value, category, from_unit, to_unit)
    print(f"{value:g} {from_unit} equals {result:.4g} {to_unit}.")


def convert_pairs():
    options = ["Metres to feet and inches", "Feet and inches to metres",
               "Kilograms to stone and pounds", "Stone and pounds to kilograms"]
    choice = pick("Conversion number: ", options)
    if choice == options[0]:
        metres = get_number("How many metres? ")
        feet, inches = metres_to_feet_inches(metres)
        print(f"{metres:g} metres equals {feet} feet and {inches:g} inches.")
    elif choice == options[1]:
        feet = get_number("How many feet? ")
        inches = get_number("How many inches? ")
        print(f"{feet:g} feet and {inches:g} inches equals "
              f"{feet_inches_to_metres(feet, inches):g} metres.")
    elif choice == options[2]:
        kilograms = get_number("How many kilograms? ")
        stone, pounds = kilograms_to_stone_pounds(kilograms)
        print(f"{kilograms:g} kilograms equals {stone} stone and {pounds} pounds.")
    elif choice == options[3]:
        stone = get_number("How many stone? ")
        pounds = get_number("How many pounds? ")
        print(f"{stone:g} stone and {pounds:g} pounds equals "
              f"{stone_pounds_to_kilograms(stone, pounds):g} kilograms.")


def main():
    categories = list(UNITS) + ["Temperature", "Feet/inches & stone/pounds"]
    while True:
        print("\nCategories:")
        for i, category in enumerate(categories, 1):
            print(f"  {i}. {category}")
        print("  q. Quit")
        choice = input("Category number: ").strip().lower()
        if choice in ("q", "quit"):
            break
        if choice.isdigit() and 1 <= int(choice) <= len(categories):
            category = categories[int(choice) - 1]
            if category == "Feet/inches & stone/pounds":
                convert_pairs()
            else:
                convert_category(category)
        else:
            print("Invalid choice.")


if __name__ == "__main__":
    main()
