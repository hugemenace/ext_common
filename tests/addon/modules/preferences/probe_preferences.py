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

from bpy.types import Context, UILayout, AddonPreferences
from bpy.props import BoolProperty, EnumProperty, FloatProperty, FloatVectorProperty, IntProperty, StringProperty

from ... import HOST
from ...common import ui
from ..lib import keymap
from ...common.host import package
from ...common.usage_stats import UsageStatsPreferences
from ...common.preference_store import PreferenceStore, PreviousName


MODES = [("A", "A", ""), ("B", "B", ""), ("C", "C", "")]
FLAGS = [("X", "X", ""), ("Y", "Y", ""), ("Z", "Z", "")]

UPDATES: list[str] = []


def record_update(preferences: bpy.types.AddonPreferences, context: Context) -> None:
    UPDATES.append("label")


def draw_general(layout: UILayout, preferences: AddonPreferences) -> None:
    for name in ("enabled", "count", "factor", "label", "mode", "flags", "colour"):
        layout.prop(preferences, name)


TABS = (
    ui.Tab("GENERAL", "General", "PREFERENCES", "How the probe behaves", draw_general),
    ui.keymap_tab(HOST, keymap.MODES, keymap.BINDINGS),
    ui.about_tab(HOST),
)


class ProbePreferences(UsageStatsPreferences, bpy.types.AddonPreferences):
    bl_idname = package()

    tab: ui.tab_property(TABS)
    enabled: BoolProperty(name="Enabled (requires reload)", default=True, update=ui.require_reload)
    count: IntProperty(name="Count", default=3, soft_min=0, soft_max=10)
    factor: FloatProperty(name="Factor", default=0.5, soft_min=0.0, soft_max=1.0)
    label: StringProperty(name="Label", default="Hello", update=record_update)
    mode: EnumProperty(name="Mode", items=MODES, default="A")
    flags: EnumProperty(name="Flags", items=FLAGS, options={"ENUM_FLAG"}, default={"Y"})
    colour: FloatVectorProperty(name="Colour", subtype="COLOR", size=3, min=0.0, max=1.0, default=(0.1, 0.2, 0.3))
    restart_needed: BoolProperty(name="Restart Needed", options={"SKIP_SAVE"})

    def draw(self, context: Context) -> None:
        ui.draw_preferences(self, HOST, TABS)


PREVIOUS_NAMES = {
    "mode": PreviousName("earlier_mode", {"OLD_A": "A", "OLD_C": "C", "OLD_B": "B"}),
    "flags": PreviousName("earlier_flags"),
}

STORE = PreferenceStore(ProbePreferences, PREVIOUS_NAMES, previous_sections=("slots",))


def register() -> None:
    STORE.register()


def unregister() -> None:
    STORE.unregister()
