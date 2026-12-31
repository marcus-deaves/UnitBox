"""UnitBox - console version.

Converts between units across every category in the unit engine
(18 including temperature) plus the classic imperial pairs
(feet/inches, stone/pounds).
Run converter_gui.pyw instead if you want the windowed version.
"""

from conversion_functions import (
    TEMPERATURE_UNITS,
    UNITS,
    convert,
    convert_temperature,
    unit_aliases,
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
        try:
            result = convert_temperature(value, from_unit, to_unit)
        except ValueError:
            print("That is below absolute zero (-273.15 °C).")
            return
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


def one_shot(argv):
    """One-shot conversion: converter.py 75 kilograms pounds

    Unit names match case-insensitively and may be abbreviated to any
    unique prefix. Temperature works the same way (celsius, fahrenheit,
    kelvin). Returns a process exit code.
    """
    if len(argv) != 3:
        print("Usage: converter.py <value> <from-unit> <to-unit>")
        print("   or: converter.py            (interactive menus)")
        return 2
    try:
        value = float(argv[0])
    except ValueError:
        print(f"Not a number: {argv[0]}")
        return 2

    def resolve(name, options):
        name = name.lower()
        if name in options:
            return name
        matches = [option for option in options
                   if option.lower().startswith(name)]
        return matches[0] if len(matches) == 1 else None

    # abbreviations come from the shared alias table (the same one the
    # GUI quick bar uses), so the two front-ends never drift apart
    aliases = unit_aliases()
    source_hit = aliases.get(argv[1].lower())
    target_hit = aliases.get(argv[2].lower())
    # "kn" is knots — unless the other side is a force (same rule as
    # the GUI quick bar)
    if argv[1].lower() == "kn" and target_hit and \
            target_hit[0] == "Force":
        source_hit = ("Force", "kilonewtons")
    if argv[2].lower() == "kn" and source_hit and \
            source_hit[0] == "Force":
        target_hit = ("Force", "kilonewtons")
    if source_hit and target_hit and source_hit[0] == target_hit[0]:
        category = source_hit[0]
        if category == "Temperature":
            try:
                result = convert_temperature(value, source_hit[1],
                                             target_hit[1])
            except ValueError:
                print("That is below absolute zero (-273.15 °C).")
                return 2
            print(f"{value:g} {source_hit[1]} = {result:g} {target_hit[1]}")
            return 0
        result = convert(value, category, source_hit[1], target_hit[1])
        print(f"{value:g} {source_hit[1]} = {result:g} {target_hit[1]}"
              f"  ({category})")
        return 0
    source_name = source_hit[1] if source_hit else argv[1].lower()
    target_name = target_hit[1] if target_hit else argv[2].lower()
    # temperature first when both sides resolve there — otherwise "f"
    # would match feet and "c" a dozen metric units
    temp_source = resolve(source_name, TEMPERATURE_UNITS)
    temp_target = resolve(target_name, TEMPERATURE_UNITS)
    if temp_source and temp_target:
        try:
            result = convert_temperature(value, temp_source, temp_target)
        except ValueError:
            print("That is below absolute zero (-273.15 °C).")
            return 2
        print(f"{value:g} {temp_source} = {result:g} {temp_target}")
        return 0
    for category, units in UNITS.items():
        source = resolve(source_name, list(units))
        target = resolve(target_name, list(units))
        if source and target:
            result = convert(value, category, source, target)
            print(f"{value:g} {source} = {result:g} {target}  ({category})")
            return 0
    print(f"Could not match '{argv[1]}' and '{argv[2]}' to units in one "
          "category. Run with no arguments to browse the categories.")
    return 2


def _all_calculators():
    """Every calculator book from calculators.py, as {name: (mode, spec)}."""
    import calculators
    books = {}
    for mode, book in (("Body", calculators.BODY_CALCULATORS),
                       ("Money", calculators.MONEY_CALCULATORS),
                       ("Date", calculators.DATE_CALCULATORS),
                       ("Sport", calculators.SPORT_CALCULATORS),
                       ("Kitchen", calculators.KITCHEN_CALCULATORS),
                       ("Maths", calculators.MATHS_CALCULATORS),
                       ("Workshop", calculators.WORKSHOP_CALCULATORS),
                       ("Dev", calculators.DEV_CALCULATORS)):
        for name, spec in book.items():
            books[name] = (mode, spec)
    return books


def calc_command(argv):
    """Run a calculator from the terminal:
        converter.py calc --list
        converter.py calc "BMI" 85 175
        converter.py calc "UK Take-Home Pay" "Gross salary (£)=30000"
    Positional arguments fill fields in order; key=value arguments
    match field labels (case-insensitively). Shares calculators.py
    with the GUI, so the answers can never drift apart."""
    books = _all_calculators()
    if not argv or argv[0] in ("--list", "-l", "list"):
        for name in sorted(books):
            print(f"{name}  ·  {books[name][0]}")
        return 0
    name = argv[0]
    if name not in books:
        matches = [n for n in books if n.lower().startswith(name.lower())]
        if len(matches) == 1:
            name = matches[0]
        else:
            print(f"No calculator called '{argv[0]}'. "
                  "Try: converter.py calc --list")
            return 2
    _mode, spec = books[name]
    fields = spec["fields"]
    values = {}
    for field in fields:
        if field["type"] == "choice":
            values[field["label"]] = field["default"]
        elif field["type"] == "date":
            from datetime import date
            try:
                values[field["label"]] = date.fromisoformat(
                    str(field.get("default", "")))
            except ValueError:
                values[field["label"]] = date.today()
        elif field["type"] in ("text", "area"):
            values[field["label"]] = field.get("default", "")
        else:
            # number fields start from their declared default, like
            # the GUI does — a bare `calc "Heat Exchanger…"` must
            # compute on the defaults, not on blanks
            try:
                values[field["label"]] = float(field.get("default", ""))
            except (TypeError, ValueError):
                values[field["label"]] = None
    positional = []
    for arg in argv[1:]:
        # key=value only when the key really is one of this tool's
        # field labels — a positional value that merely contains "="
        # (Base64 padding, say) is data, not an assignment
        match = None
        if "=" in arg:
            key = arg.split("=", 1)[0].strip().lower()
            match = next((f for f in fields
                          if f["label"].lower() == key), None)
        if match is not None:
            positional.append((match, arg.split("=", 1)[1]))
        else:
            positional.append((None, arg))
    queue = [f for f in fields]
    for field, raw in positional:
        if field is None:
            if not queue:
                print("Too many arguments.")
                return 2
            field = queue.pop(0)
        elif field in queue:
            queue.remove(field)
        if field["type"] == "number":
            try:
                values[field["label"]] = float(raw)
            except ValueError:
                print(f"'{raw}' is not a number for {field['label']}.")
                return 2
        elif field["type"] == "choice":
            options = field["options"]
            hit = next((o for o in options
                        if o.lower() == raw.lower()), None) or \
                next((o for o in options
                      if o.lower().startswith(raw.lower())), None)
            if hit is None:
                print(f"'{raw}' is not one of: {', '.join(options)}")
                return 2
            values[field["label"]] = hit
        elif field["type"] == "date":
            from datetime import date
            try:
                values[field["label"]] = date.fromisoformat(raw)
            except ValueError:
                print(f"'{raw}' is not a YYYY-MM-DD date.")
                return 2
        else:
            values[field["label"]] = raw
    try:
        out = spec["compute"](values, lambda x: f"{x:g}")
    except Exception as exc:  # noqa: BLE001
        print(f"{name} failed on those inputs: {exc}")
        return 2
    if out is None:
        print(f"{name}: no result for those inputs "
              "(check for blanks or impossible combinations).")
        return 2
    headline, unit, rows = out[0], out[1], out[2]
    names = out[4] if len(out) == 5 else spec["rows"]
    print(f"{headline} {unit}".strip())
    for row_name, row_value in zip(names, rows):
        print(f"  {row_name}: {row_value}")
    if len(out) >= 4 and out[3]:
        print(f"  ({out[3]})")
    return 0


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "calc":
        raise SystemExit(calc_command(sys.argv[2:]))
    if len(sys.argv) > 1:
        raise SystemExit(one_shot(sys.argv[1:]))
    main()
