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


import bpy

from typing import Optional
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


def _scene_unit_settings() -> Optional[UnitSettings]:
    scene = bpy.context.scene

    return scene.unit_settings if scene is not None else None


def _scale_length() -> float:
    settings = _scene_unit_settings()

    return settings.scale_length if settings is not None else 1.0


def _active_length_unit() -> Optional[_LengthUnit]:
    settings = _scene_unit_settings()

    if settings is None or settings.system == "NONE":
        return None

    return _LENGTH_UNITS.get(settings.length_unit)


def _active_angle_in_degrees() -> bool:
    settings = _scene_unit_settings()

    return settings is None or settings.system_rotation == "DEGREES"


# With a large unit such as kilometres, a small value can round to zero at the unit's precision.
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
    scale = _scale_length()

    if unit is None:
        return _parse_raw(text) / scale

    _, meters_per_unit, _ = unit

    # Typed input is a bare number in the scene's length unit, so it is converted
    # to metres here. Any other text, such as a half-typed "33..", is invalid.
    if not _is_bare_number(text):
        raise ValueError(text)

    return float(text) * meters_per_unit / scale


def parse_angle(text: str) -> float:
    if _is_bare_number(text) and _active_angle_in_degrees():
        return radians(float(text))

    return float(text)


def _parse_raw(text: str) -> float:
    return float(text)


def _is_bare_number(text: str) -> bool:
    try:
        float(text)

        return True
    except ValueError:
        return False
