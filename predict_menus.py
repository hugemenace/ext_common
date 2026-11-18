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
import sys
import math

from bpy.types import Context, UILayout
from collections.abc import Callable, Sequence
from typing import Any, Literal, NamedTuple, TypedDict, NotRequired

from .host import Icon, log
from . import predict_engine
from .polling import get_mode
from .predict_engine import PredictorBase, PredictionSettings
from .predict_tables import (
    MENU_OPERATOR, Prediction, ModeOperators, OperatorEntry, OperatorTable, menu_predictions, inline_predictions,
    referenced_families,
)


MAX_COLUMN_SIZE = 5

Condition = Callable[[Context], bool]


class MenuLink(TypedDict):
    name: str
    text: str | None
    icon: Icon


MenuItem = (
    tuple[Literal["separator"], Condition | None]
    | tuple[Literal["menu"], MenuLink]
    | tuple[Literal["operator"], OperatorEntry | None | tuple[OperatorEntry | None, Condition]]
)


# When a submenu is drawn inline, its `draw` function draws it if it has one, or else its `items` are drawn.
class Submenu(TypedDict):
    idname: str
    label: str
    items: NotRequired[list[MenuItem]]
    draw: NotRequired[Callable[[UILayout, Context], None]]


class ModeConfig(TypedDict):
    predictors: list[PredictorBase]
    submenus: list[Submenu]
    pinned_items: NotRequired[list[MenuItem]]


# A menu at the foot of a predict menu, drawn while `shown` returns true.
class FooterMenu(NamedTuple):
    idname: str
    text: str
    icon: Icon
    shown: Callable[[], bool]


# A property that cannot be set is logged and left at its default, so one bad entry does not stop the menu drawing.
def set_operator_properties(operator: Any, entry: OperatorEntry) -> None:
    for parameter, value in entry.get("params", {}).items():
        try:
            if isinstance(value, dict):
                pointer = getattr(operator, parameter)
                nested: dict[str, Any] = value
                for nested_parameter, nested_value in nested.items():
                    setattr(pointer, nested_parameter, nested_value)
            else:
                setattr(operator, parameter, value)
        except (AttributeError, TypeError, ValueError) as error:
            log(f"Failed to set {entry['operator']} parameter '{parameter}': {error}")


def draw_prediction_operator(layout: UILayout, prediction: OperatorEntry) -> None:
    invoke = prediction.get("prediction_invoke", prediction.get("invoke", False))
    layout.operator_context = "INVOKE_DEFAULT" if invoke else "EXEC_DEFAULT"
    operator = layout.operator(
        prediction["operator"],
        text=prediction.get("prediction_text", prediction["text"]),
        icon=prediction.get("icon", "NONE"),
    )
    set_operator_properties(operator, prediction)


def mode_groups(groups: Sequence[OperatorTable], mode: str) -> list[ModeOperators]:
    return [group[mode] for group in groups if mode in group]


class SimpleMenuBase(bpy.types.Menu):
    def _draw_operator(
        self, context: Context, layout: UILayout, data: OperatorEntry | None | tuple[OperatorEntry | None, Condition],
    ) -> None:
        if isinstance(data, tuple):
            operator_data, condition = data
            if not condition(context):
                return
        else:
            operator_data = data

        if operator_data is None:
            return

        layout.operator_context = "INVOKE_DEFAULT" if operator_data["invoke"] else "EXEC_DEFAULT"
        operator = layout.operator(operator_data["operator"], text=operator_data["text"], icon=operator_data["icon"])
        set_operator_properties(operator, operator_data)

    def _draw_menu(self, layout: UILayout, data: MenuLink) -> None:
        layout.menu(data["name"], text=data["text"], icon=data["icon"])

    def _draw_items(self, items: Sequence[MenuItem], context: Context) -> None:
        layout = self.layout
        assert layout is not None

        for item in items:
            match item:
                case ("separator", condition):
                    if condition is not None and not condition(context):
                        continue
                    layout.separator()
                case ("menu", link):
                    self._draw_menu(layout, link)
                case ("operator", data):
                    self._draw_operator(context, layout, data)


# The extension sets `groups` to its operator tables and `mode_config` to each mode's predictors
# and submenus, and overrides `_settings` to build the settings from its preferences.
class PredictMenuBase(SimpleMenuBase):
    groups: list[OperatorTable] = []

    mode_config: dict[str, ModeConfig] = {}

    footer_menus: list[FooterMenu] = []

    @classmethod
    def poll(cls, context: Context) -> bool:
        return get_mode(context) in cls.mode_config

    @classmethod
    def _settings(cls) -> PredictionSettings:
        return PredictionSettings()

    def draw(self, context: Context) -> None:
        assert self.layout is not None
        config = self.mode_config.get(get_mode(context))

        if config is None:
            self.layout.label(text="Unsupported mode...", icon="GHOST_DISABLED")

            return

        self._draw_mode(context, config)

    def _draw_mode(self, context: Context, config: ModeConfig) -> None:
        assert self.layout is not None
        settings = self._settings()
        groups = mode_groups(self.groups, get_mode(context))

        # A separator is only drawn below something, so the menu never starts with one.
        drawn = False
        pinned_items = config.get("pinned_items", [])

        if settings.show_pinned_items and pinned_items:
            self._draw_items(pinned_items, context)
            drawn = True

        skipped = False
        if settings.enabled:
            prediction_run = predict_engine.run(context, config["predictors"], settings, referenced_families(groups))
            skipped = prediction_run.skipped

            if skipped and settings.show_skipped_notice:
                self._separator(drawn)
                self.layout.label(text="Predictions Skipped", icon="INFO")
                drawn = True

            if prediction_run.failed:
                self._separator(drawn)
                self.layout.label(text="Predictions Failed")

                # Only Windows has a console window that Blender can toggle. On other
                # systems, the console is the terminal that Blender was started from.
                if sys.platform == "win32":
                    self.layout.operator("wm.console_toggle", text="Open System Console", icon="CONSOLE")
                drawn = True

            predictions = menu_predictions(groups, prediction_run.tokens or [], settings.group_menus)
            if predictions:
                self._separator(drawn)
                self._draw_predictions(predictions, settings, drawn)
                drawn = True

        submenus = config.get("submenus", [])
        if submenus:
            self._separator(drawn)
            drawn = True

        expand = (skipped and settings.expand_submenus_when_skipped) or not settings.collapse_submenus
        for submenu in submenus:
            if not expand:
                self.layout.menu(submenu["idname"], text=submenu["label"], icon="MENU_PANEL")
            elif "draw" in submenu:
                submenu["draw"](self.layout, context)
            else:
                self._draw_items(submenu.get("items", []), context)

        footer = [menu for menu in self.footer_menus if menu.shown()]
        if footer:
            self._separator(drawn)

        for menu in footer:
            self.layout.menu(menu.idname, text=menu.text, icon=menu.icon)

    def _separator(self, drawn: bool) -> None:
        assert self.layout is not None

        if drawn:
            self.layout.separator()

    # A prediction that fails to draw is left out, so the rest of the menu still draws.
    def _draw_predictions(self, predictions: list[Prediction], settings: PredictionSettings, drawn: bool) -> None:
        assert self.layout is not None

        # Entries can come from a user's custom prediction file, so an entry that
        # fails to draw is left out, and the rest of the menu is still drawn.
        last_group = None
        for prediction in predictions:
            try:
                if settings.group_menus and last_group != prediction["group"]:
                    self._separator(drawn or last_group is not None)
                    last_group = prediction["group"]

                if prediction["operator"] == MENU_OPERATOR:
                    menu_idname = prediction.get("params", {}).get("name", None)

                    if not menu_idname:
                        continue

                    self._draw_menu(self.layout, {
                        "name": menu_idname,
                        "text": prediction.get("prediction_text", prediction["text"]),
                        "icon": prediction.get("icon", "NONE"),
                    })
                else:
                    self._draw_prediction(self.layout, prediction)
            except Exception:  # noqa: BLE001
                continue

    def _draw_prediction(self, layout: UILayout, prediction: OperatorEntry) -> None:
        draw_prediction_operator(layout, prediction)


# The predictions are drawn in a box, in columns of at most
# `MAX_COLUMN_SIZE`, for a layout inside another menu, such as a pie slot.
def draw_predictions_into(
    layout: UILayout,
    context: Context,
    predictors: Sequence[PredictorBase],
    groups: Sequence[ModeOperators],
    settings: PredictionSettings,
    limit: int | None = None,
) -> None:
    if not settings.enabled:
        layout.box().label(text="Predictions Off", icon="INFO")

        return

    prediction_run = predict_engine.run(context, predictors, settings, referenced_families(groups))

    if prediction_run.skipped:
        if settings.show_skipped_notice:
            layout.box().label(text="Predictions Skipped", icon="INFO")

        return

    if prediction_run.failed:
        layout.box().label(text="Predictions Failed", icon="ERROR")

        return

    if not prediction_run.tokens:
        return

    predictions = inline_predictions(groups, prediction_run.tokens, limit)

    if not predictions:
        layout.box().label(text="No Predictions", icon="INFO")

        return

    column_count = math.ceil(len(predictions) / MAX_COLUMN_SIZE)
    column_size = math.ceil(len(predictions) / column_count)
    columns = [predictions[index:index + column_size] for index in range(0, len(predictions), column_size)]

    box = layout.box()
    row = box.row()
    for column_predictions in columns:
        col = row.column()
        for prediction in column_predictions:
            draw_prediction_operator(col, prediction)
