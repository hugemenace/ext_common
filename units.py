#
#     ▗ ▐▖  ▂▏  ▃▅ ▄▇▛▀▔
#    ▕█▁█▏▟▘▓▌▗▓▀▁ █▙▅▏
#    ▟█▜▓▕█▕█▘▓▘▝▒▏█▒▃▄▖ ▂           ▁  ▂▂▃▅▆▇▛
#    ▟▌▟▌▕█▓▀ ▜▅▆▛ ▀▀▔▔ ▟▓▏  ▅▅   ▄▇█▓▀▐██▛▀▀▔
#    ▔▏▓▘▕▃   ▁▂▂▄▄ ▃  ▗█▛  ▟█▓ ▕██▀▔  ▓█▂▃▖
#   ▗▆▖  ▓█▏▗▇█▒▛▀▔▐█▙ ▟▓▏ ▟█▜█▂▟█▏    ██▀▀▔
#   ███▏▟██▏▟█▒▂▂  ▓██▌█▛▗▆███▒▛▜█▄▂▂▃▃█▙▄▄▄▄▏
#  ▗██▒▓███▏██▓▛▘ ▕█████▌▐█▀▔▐█▙ ▀▜▓▛▀▔▀▀▀▀▔▔
#  ▟█▘██▛▓█▏█▙▂▂▃▃▕██░██▏▝▘  ▕██
#  █▌ ▝▘ ██▏▜▛▛▀▀▔ ▔▔ ▐█▏
#  ▝▏    ▜█▖
#        ▝█▏
#
# Extension Common: Shared runtime code for Huge Menace's Blender extensions
# Copyright (C) 2026 Tristan S. & Ian J. (Huge Menace)
# ~~~


import re
import bpy

from bpy.types import UnitSettings
from math import degrees, floor, log10, radians


_LengthUnit = tuple[str, float, int]

LENGTH = "LENGTH"
ANGLE = "ANGLE"

_SIGNIFICANT_DIGITS = 3
_MAX_PRECISION = 9

_UNITLESS_PRECISION = 2
_DEGREES_PRECISION = 1
_RADIANS_PRECISION = 4

_SECONDS_PER_MINUTE = 60
_SECONDS_PER_HOUR = 3600
_SECONDS_PER_DAY = 86400

# Each length unit has its own display precision. A small unit such
# as mm needs no decimals, while a large unit such as km shows two.
_LENGTH_UNITS: dict[str, _LengthUnit] = {
    "KILOMETERS": ("km", 1000.0, 2),
    "METERS": ("m", 1.0, 2),
    "CENTIMETERS": ("cm", 0.01, 1),
    "MILLIMETERS": ("mm", 0.001, 0),
    "MICROMETERS": ("µm", 0.000001, 0),
    "MILES": ("mi", 1609.344, 2),
    "FEET": ("'", 0.3048, 1),
    "INCHES": ('"', 0.0254, 1),
    "THOU": ("thou", 0.0000254, 0),
}

_METERS_PER_YARD = 0.9144

# Typed units are matched without regard to case, so each name here is lower case. A
# user can also type the British spelling of a metric unit, so those names are kept.
_TYPED_LENGTH_NAMES = {
    "KILOMETERS": ("km", "kilometer", "kilometers", "kilometre", "kilometres"),  # codespell:ignore
    "METERS": ("m", "meter", "meters", "metre", "metres"),  # codespell:ignore
    "CENTIMETERS": ("cm", "centimeter", "centimeters", "centimetre", "centimetres"),  # codespell:ignore
    "MILLIMETERS": ("mm", "millimeter", "millimeters", "millimetre", "millimetres"),  # codespell:ignore
    "MICROMETERS": (
        "µm", "um", "micrometer", "micrometers", "micrometre", "micrometres", "micron", "microns",  # codespell:ignore
    ),
    "MILES": ("mi", "mile", "miles"),
    "FEET": ("'", "ft", "foot", "feet"),
    "INCHES": ('"', "in", "inch", "inches"),
    "THOU": ("thou", "mil", "mils"),
}

_TYPED_LENGTH_FACTORS = {
    name: _LENGTH_UNITS[unit][1]
    for unit, names in _TYPED_LENGTH_NAMES.items()
    for name in names
} | {name: _METERS_PER_YARD for name in ("yd", "yard", "yards")}

_TYPED_ANGLE_FACTORS = {
    name: radians(1.0)
    for name in ("°", "d", "deg", "degree", "degrees")
} | {name: 1.0 for name in ("r", "rad", "radian", "radians")}

_TYPED_TERM = re.compile(r"(?P<number>\d+\.?\d*|\.\d+)(?P<unit>[^\d.]*)")


def _scene_unit_settings() -> UnitSettings | None:
    scene = bpy.context.scene

    return scene.unit_settings if scene is not None else None


def _scale_length() -> float:
    settings = _scene_unit_settings()

    return settings.scale_length if settings is not None else 1.0


def _active_length_unit() -> _LengthUnit | None:
    settings = _scene_unit_settings()

    if settings is None or settings.system == "NONE":
        return None

    return _LENGTH_UNITS.get(settings.length_unit)


def _active_angle_in_degrees() -> bool:
    settings = _scene_unit_settings()

    return settings is None or settings.system_rotation == "DEGREES"


# With a large unit such as kilometers, a small value can round to zero at the unit's precision.
# Only then are more decimals added, enough to show `_SIGNIFICANT_DIGITS` significant digits.
def _adaptive_precision(display_value: float, base_precision: int) -> int:
    magnitude = abs(display_value)

    # A value below half the smallest step at `_MAX_PRECISION` is float error, so it keeps the base
    # precision. This stops a value that is being scrolled from briefly showing extra digits near zero.
    if magnitude < 0.5 * 10 ** -_MAX_PRECISION:
        return base_precision

    if round(magnitude, base_precision) != 0:
        return base_precision

    leading = floor(log10(magnitude))
    needed = _SIGNIFICANT_DIGITS - 1 - leading

    return min(needed, _MAX_PRECISION)


def format_length(value: float) -> str:
    unit = _active_length_unit()

    if unit is None:
        return _format_adaptive(value)

    suffix, meters_per_unit, unit_precision = unit
    display = value * _scale_length() / meters_per_unit

    return f"{display:.{_adaptive_precision(display, unit_precision)}f}{suffix}"


def format_angle(value: float) -> str:
    if _active_angle_in_degrees():
        display = degrees(value)

        return f"{display:.{_adaptive_precision(display, _DEGREES_PRECISION)}f}°"

    return f"{value:.{_adaptive_precision(value, _RADIANS_PRECISION)}f} rad"


# If the unit system is None, or the length unit is Adaptive, Blender formats the length
# itself after `scale_length` is applied. With the None unit system, the number has no unit.
def _format_adaptive(value: float) -> str:
    settings = _scene_unit_settings()
    system = settings.system if settings is not None else "NONE"

    return bpy.utils.units.to_string(system, LENGTH, value * _scale_length(), precision=_UNITLESS_PRECISION).strip()


def format_time_ago(seconds: int) -> str:
    if seconds < _SECONDS_PER_MINUTE:
        return f"{seconds}s ago"

    if seconds < _SECONDS_PER_HOUR:
        return f"{seconds // _SECONDS_PER_MINUTE} min ago"

    if seconds < _SECONDS_PER_DAY:
        hours = seconds // _SECONDS_PER_HOUR

        return f"{hours} hr ago" if hours == 1 else f"{hours} hrs ago"

    days = seconds // _SECONDS_PER_DAY

    return f"{days} day ago" if days == 1 else f"{days} days ago"


def parse_length(text: str) -> float:
    unit = _active_length_unit()
    bare_factor = unit[1] if unit is not None else 1.0

    # One Blender unit is one meter, so a value typed with its own unit is read in meters even with no unit system.
    return _parse_with_units(text, _TYPED_LENGTH_FACTORS, bare_factor) / _scale_length()


def parse_angle(text: str) -> float:
    bare_factor = radians(1.0) if _active_angle_in_degrees() else 1.0

    return _parse_with_units(text, _TYPED_ANGLE_FACTORS, bare_factor)


def parse_number(text: str) -> float:
    return _parse_with_units(text, {}, 1.0)


# Text is one or more numbers, each followed by a unit, such as "1'6\"", which are added together. A lone
# number with no unit is multiplied by `bare_factor`. A leading "-" negates the whole value. Any other text
# is invalid, including a half-typed "33.." and the words `float` accepts, such as "inf", "nan" and "1e3".
def _parse_with_units(text: str, factors: dict[str, float], bare_factor: float) -> float:
    body = text.removeprefix("-")
    terms = list(_TYPED_TERM.finditer(body))

    # `finditer` skips any text that no term matches, so the terms only cover the whole body if every part matched.
    if not terms or "".join(term.group(0) for term in terms) != body:
        raise ValueError(text)

    if len(terms) == 1 and not terms[0].group("unit"):
        total = float(terms[0].group("number")) * bare_factor
    else:
        total = 0.0

        for term in terms:
            factor = factors.get(term.group("unit").lower())

            if factor is None:
                raise ValueError(text)

            total += float(term.group("number")) * factor

    return -total if body != text else total
