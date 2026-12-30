"""Conversion functions for the Weight Converter.

All conversions use the exact international definitions:
1 inch = 0.0254 metres, 1 pound = 0.45359237 kilograms, 1 stone = 14 pounds.
"""

METRES_PER_INCH = 0.0254
KILOGRAMS_PER_POUND = 0.45359237
INCHES_PER_FOOT = 12
POUNDS_PER_STONE = 14


def metres_to_feet_inches(metres):
    """Convert metres to (feet, inches), inches rounded to 1 decimal place."""
    total_inches = metres / METRES_PER_INCH
    feet = int(total_inches // INCHES_PER_FOOT)
    inches = round(total_inches - feet * INCHES_PER_FOOT, 1)
    if inches == 12.0:  # rounding carried over into the next foot
        feet += 1
        inches = 0.0
    return feet, inches


def feet_inches_to_metres(feet, inches):
    """Convert feet and inches to metres, rounded to 2 decimal places."""
    return round((feet * INCHES_PER_FOOT + inches) * METRES_PER_INCH, 2)


def kilograms_to_stone_pounds(kilograms):
    """Convert kilograms to (stone, pounds), pounds rounded to a whole number."""
    total_pounds = kilograms / KILOGRAMS_PER_POUND
    stone = int(total_pounds // POUNDS_PER_STONE)
    pounds = round(total_pounds - stone * POUNDS_PER_STONE)
    if pounds == POUNDS_PER_STONE:  # rounding carried over into the next stone
        stone += 1
        pounds = 0
    return stone, pounds


def stone_pounds_to_kilograms(stone, pounds):
    """Convert stone and pounds to kilograms, rounded to 2 decimal places."""
    return round((stone * POUNDS_PER_STONE + pounds) * KILOGRAMS_PER_POUND, 2)
