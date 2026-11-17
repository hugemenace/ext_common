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

from collections.abc import Callable
from typing import Any, TypeVar, NamedTuple
from bpy.types import Context, AddonPreferences
from bpy.props import BoolProperty, EnumProperty, FloatProperty, IntProperty

from .host import package


Preferences = TypeVar("Preferences", bound=AddonPreferences)

Update = Callable[[Any, Context], None] | None

# Blender stores an integer property as a 32-bit signed integer, so this is the largest value one can hold.
INT_MAX = 2**31 - 1


class Toggle(NamedTuple):
    attribute: str
    label: str
    description: str
    default: bool


# The slider stops at `soft_maximum`, but a typed value can go up to `maximum`.
class Limit(NamedTuple):
    attribute: str
    label: str
    description: str
    default: int
    minimum: int
    soft_maximum: int
    maximum: int = INT_MAX


class Amount(NamedTuple):
    attribute: str
    label: str
    description: str
    default: float
    minimum: float
    maximum: float


class Choice(NamedTuple):
    attribute: str
    label: str
    description: str
    items: tuple[tuple[str, str, str], ...]
    default: str


# Blender stores an extension's preferences under its package name,
# which is also the `bl_idname` that its preferences class must use.
def get_preferences(kind: type[Preferences]) -> Preferences:
    blender = bpy.context.preferences
    name = package()

    if blender is not None and name in blender.addons:
        preferences = blender.addons[name].preferences

        if isinstance(preferences, kind):
            return preferences

    raise RuntimeError(f"{name} has no {kind.__name__} registered")


def toggle_property(setting: Toggle, update: Update = None) -> Any:
    return BoolProperty(name=setting.label, description=setting.description, default=setting.default, update=update)


def limit_property(setting: Limit, update: Update = None) -> Any:
    return IntProperty(
        name=setting.label,
        description=setting.description,
        default=setting.default,
        min=setting.minimum,
        max=setting.maximum,
        soft_max=setting.soft_maximum,
        update=update,
    )


def amount_property(setting: Amount, update: Update = None) -> Any:
    return FloatProperty(
        name=setting.label,
        description=setting.description,
        default=setting.default,
        min=setting.minimum,
        max=setting.maximum,
        update=update,
    )


def choice_property(setting: Choice, update: Update = None) -> Any:
    return EnumProperty(
        name=setting.label, description=setting.description, items=setting.items, default=setting.default,
        update=update,
    )
