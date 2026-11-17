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

from bpy.types import Menu, Context

from . import usage_stats
from .operators import OperatorResult


class CallMenuBase(bpy.types.Operator):
    bl_options = {"INTERNAL"}

    # This operator only opens a menu, so the menu is counted instead of the operator, to show which menu was used.
    count_usage = False

    name: bpy.props.StringProperty(name="Name")

    # If a keymap item leaves a property unset, Blender uses the value from the operator's last run. A menu binding
    # leaves `pie` unset, so `pie` is not remembered, to stop the menu opening as a pie after a pie binding has run.
    pie: bpy.props.BoolProperty(name="Pie Menu", options={"SKIP_SAVE"})

    # A keymap item can keep the name of a menu that is no longer registered, and `wm.call_menu` raises for
    # a name that is not a menu. So the name is checked first, and the operator cancels with a message.
    def execute(self, context: Context) -> OperatorResult:
        menu = getattr(bpy.types, self.name, None) if self.name else None

        if not isinstance(menu, type) or not issubclass(menu, Menu):
            self.report({"ERROR"}, f"There is no menu named '{self.name}'")

            return {"CANCELLED"}

        if self.pie:
            bpy.ops.wm.call_menu_pie(name=self.name)
        else:
            bpy.ops.wm.call_menu(name=self.name)

        usage_stats.count_menu(self.name)

        return {"FINISHED"}
