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

from ...common import predict_cache
from .probe_menu import COMMON_PROBE_MT_main
from .say_hello_operator import WM_OT_common_probe_say_hello
from ...common.predict_menus import FooterMenu, PredictMenuBase
from ...common.predict_tables import OperatorTable, make_operator_entry
from ...common.predict_engine import PredictorBase, PredictionMetadata, PredictionSettings


HELLO = WM_OT_common_probe_say_hello.bl_idname

RUNS: list[str] = []

SETTINGS = {"settings": PredictionSettings(automatic_limits=False)}

# If `failing` is set, the probe's predictor raises, to test how a menu draws a failed run.
FAILING = {"failing": False}


class ProbePredictor(PredictorBase):
    families = frozenset({"PROBE"})

    def run_predictions(self, context: bpy.types.Context, metadata: PredictionMetadata) -> None:
        RUNS.append(context.mode)
        if FAILING["failing"]:
            raise RuntimeError("The probe's predictor failed")

        selected = "PROBE::HAS_SELECTION" if metadata["selected_objects"] else "PROBE::NOTHING_SELECTED"
        self._store_tokens([selected])

        if metadata["bmesh_object"] is not None:
            self._store_tokens([f"PROBE::HAS_{len(metadata['bmesh_object'].verts)}_VERTICES"])


# This predictor's family is not matched by any entry, so it never runs.
class UnusedPredictor(PredictorBase):
    families = frozenset({"UNUSED"})

    def run_predictions(self, context: bpy.types.Context, metadata: PredictionMetadata) -> None:
        RUNS.append("unused")


PINNED = make_operator_entry(HELLO, "Pinned", "PINNED", 0)

TABLE: OperatorTable = {
    "OBJECT": {
        "HELLO": {
            "SELECTED": make_operator_entry(
                HELLO, "Hello Selected", "NONE", 50, prediction_text="Selected", match_tokens=["PROBE::HAS_SELECTION"],
            ),
            "NOTHING": make_operator_entry(
                HELLO, "Hello Nothing", "NONE", 50, match_tokens=["PROBE::NOTHING_SELECTED"],
            ),
            "SKIPPED": make_operator_entry(
                HELLO, "Hello Skipped", "NONE", 10, match_tokens=["GLOBAL::PREDICTIONS_SKIPPED"],
            ),
            "MENU": make_operator_entry(
                "wm.call_menu", "Main Menu", "MENU_PANEL", 90, params={"name": COMMON_PROBE_MT_main.bl_idname},
                match_tokens=["PROBE::HAS_SELECTION"],
            ),
        },
    },
    "EDIT_MESH": {
        "HELLO": {
            "CUBE": make_operator_entry(HELLO, "Hello Cube", "MESH_CUBE", 50, match_tokens=["PROBE::HAS_8_VERTICES"]),
        },
    },
}

PREDICTORS: list[PredictorBase] = [ProbePredictor(), UnusedPredictor()]


def draw_submenu(layout: bpy.types.UILayout, context: bpy.types.Context) -> None:
    layout.label(text="Drawn")


class COMMON_PROBE_MT_predict(PredictMenuBase):
    bl_idname = "COMMON_PROBE_MT_predict"
    bl_label = "Common Probe Predictions"

    groups = [TABLE]

    mode_config = {
        "OBJECT": {
            "predictors": PREDICTORS,
            "submenus": [
                {"idname": COMMON_PROBE_MT_main.bl_idname, "label": "Probe...", "items": [("operator", PINNED)]},
                {"idname": COMMON_PROBE_MT_main.bl_idname, "label": "Drawn...", "draw": draw_submenu},
            ],
            "pinned_items": [("operator", PINNED)],
        },
        "EDIT_MESH": {"predictors": PREDICTORS, "submenus": []},
    }

    footer_menus = [FooterMenu(COMMON_PROBE_MT_main.bl_idname, "Footer...", "TOOL_SETTINGS", lambda: True)]

    @classmethod
    def _settings(cls) -> PredictionSettings:
        return SETTINGS["settings"]


def register() -> None:
    bpy.utils.register_class(COMMON_PROBE_MT_predict)
    predict_cache.register()


def unregister() -> None:
    predict_cache.unregister()
    bpy.utils.unregister_class(COMMON_PROBE_MT_predict)
