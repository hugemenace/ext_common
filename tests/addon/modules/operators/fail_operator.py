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

from typing import Any

from ... import HOST
from ...common.errors import reports_errors
from ...common.operators import OperatorResult


CLEANED_UP: list[str] = []


def _record_clean_up(operator: Any, context: bpy.types.Context) -> None:
    CLEANED_UP.append(operator.bl_idname)


class WM_OT_common_probe_fail(bpy.types.Operator):
    bl_idname = "wm.common_probe_fail"
    bl_label = "Fail"

    @reports_errors(HOST)
    def invoke(self, context: bpy.types.Context, event: bpy.types.Event) -> OperatorResult:
        return self.execute(context)

    @reports_errors(HOST, clean_up=_record_clean_up)
    def execute(self, context: bpy.types.Context) -> OperatorResult:
        raise RuntimeError("the probe failed on purpose")


def register() -> None:
    bpy.utils.register_class(WM_OT_common_probe_fail)


def unregister() -> None:
    bpy.utils.unregister_class(WM_OT_common_probe_fail)
