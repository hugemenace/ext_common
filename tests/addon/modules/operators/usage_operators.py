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

from ...common import usage_stats
from ...common.operators import OperatorResult


class WM_OT_common_probe_count(bpy.types.Operator):
    bl_idname = "wm.common_probe_count"
    bl_label = "Count"

    def execute(self, context: bpy.types.Context) -> OperatorResult:
        return {"FINISHED"}


# The usage stats find operators that inherit from a base class of the extension's own, not only from `Operator`.
class CountBase(bpy.types.Operator):
    def execute(self, context: bpy.types.Context) -> OperatorResult:
        return {"FINISHED"}


class WM_OT_common_probe_count_derived(CountBase):
    bl_idname = "wm.common_probe_count_derived"
    bl_label = "Count Derived"


# This class is never registered, so the usage stats leave it unwrapped.
class WM_OT_common_probe_unregistered(bpy.types.Operator):
    bl_idname = "wm.common_probe_unregistered"
    bl_label = "Unregistered"

    def execute(self, context: bpy.types.Context) -> OperatorResult:
        return {"FINISHED"}


class WM_OT_common_probe_invoke(bpy.types.Operator):
    bl_idname = "wm.common_probe_invoke"
    bl_label = "Invoke"

    def invoke(self, context: bpy.types.Context, event: bpy.types.Event) -> OperatorResult:
        return self.execute(context)

    def execute(self, context: bpy.types.Context) -> OperatorResult:
        return {"FINISHED"}


class WM_OT_common_probe_cancel(bpy.types.Operator):
    bl_idname = "wm.common_probe_cancel"
    bl_label = "Cancel"

    def execute(self, context: bpy.types.Context) -> OperatorResult:
        return {"CANCELLED"}


class WM_OT_common_probe_call_menu(bpy.types.Operator):
    bl_idname = "wm.common_probe_call_menu"
    bl_label = "Call Menu"

    count_usage = False

    name: bpy.props.StringProperty(name="Name")

    def execute(self, context: bpy.types.Context) -> OperatorResult:
        usage_stats.count_menu(self.name)

        return {"FINISHED"}


CLASSES = (
    WM_OT_common_probe_count, WM_OT_common_probe_count_derived, WM_OT_common_probe_invoke, WM_OT_common_probe_cancel,
    WM_OT_common_probe_call_menu,
)


def register() -> None:
    for cls in CLASSES:
        bpy.utils.register_class(cls)


def unregister() -> None:
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
