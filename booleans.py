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

from typing import cast
from bpy.types import BooleanModifier, Context, EnumProperty, Object


# Blender 5.0 renamed the boolean Fast solver to Float, so this checks
# the solver's enum items for the new name before using the old one.
def fast_boolean_solver() -> str:
    solver_items = cast(EnumProperty, bpy.types.BooleanModifier.bl_rna.properties["solver"]).enum_items

    if "FLOAT" in solver_items:
        return "FLOAT"

    return "FAST"


def boolean_solver_options() -> dict[str, str]:
    solver_items = cast(EnumProperty, bpy.types.BooleanModifier.bl_rna.properties["solver"]).enum_items
    fast = fast_boolean_solver()

    options = {solver_items[fast].name: fast}

    for item in solver_items:
        if item.identifier != fast:
            options[item.name] = item.identifier

    return options


def boolean_targets(context: Context, util: Object) -> list[tuple[Object, BooleanModifier]]:
    targets = []
    view_layer = context.view_layer
    assert view_layer is not None

    for obj in view_layer.objects:
        for mod in obj.modifiers:
            if isinstance(mod, BooleanModifier) and mod.object is util:
                targets.append((obj, mod))

    return targets


def remove_boolean_modifiers_for_util(context: Context, util: Object) -> None:
    for target, mod in boolean_targets(context, util):
        target.modifiers.remove(mod)


def duplicate_boolean_modifier(target: Object, source: BooleanModifier, util: Object) -> BooleanModifier:
    modifier = cast(BooleanModifier, target.modifiers.new(name="Boolean", type="BOOLEAN"))
    modifier.operation = source.operation
    modifier.object = util
    modifier.solver = source.solver
    modifier.material_mode = source.material_mode

    source_index = list(target.modifiers).index(source)
    target.modifiers.move(len(target.modifiers) - 1, source_index + 1)

    return modifier
