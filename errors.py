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


import sys
import bpy
import inspect
import functools
import traceback

from collections.abc import Callable
from typing import Any, TypeVar, cast
from bpy.types import Context, UIPopupMenu

from .host import Host
from .operators import OperatorResult


# The popup is opened from a timer so that the failing operator has returned first.
POPUP_DELAY = 0.25

# `execute` takes the operator and the context. `invoke` and `modal` also take the event.
EXECUTE_ARGUMENTS = 2

Method = TypeVar("Method", bound=Callable[..., OperatorResult])
CleanUp = Callable[[Any, Context], None]


def report_error(context: Context, host: Host, error: BaseException) -> None:
    traceback.print_exception(error)

    # Background Blender has no window for a popup, and opening one there crashes Blender.
    if bpy.app.background:
        return

    window_manager = context.window_manager
    assert window_manager is not None

    def draw(menu: UIPopupMenu, context: Context) -> None:
        layout = menu.layout
        assert layout is not None
        layout.label(text="An unexpected error occurred")
        layout.label(text="Check the system console for details")
        layout.separator()

        # Only Windows has a console window that Blender can toggle. On other
        # systems, the console is the terminal that Blender was started from.
        if sys.platform == "win32":
            layout.operator("wm.console_toggle", text="Open System Console", icon="CONSOLE")

        support = layout.operator("wm.url_open", text="Visit Support Page", icon="URL")
        support.url = host.support_url

    def show() -> None:
        window_manager.popup_menu(draw, title=f"{host.name}: Error", icon="ERROR")

    bpy.app.timers.register(show, first_interval=POPUP_DELAY)


# If the operator method raises, `clean_up` runs, the error is reported through `report_error`, and
# the operator is cancelled. Blender checks how many arguments `execute`, `invoke` and `modal` take
# when it registers an operator, so the wrapper takes the same arguments as the method, not `*args`.
def reports_errors(host: Host, clean_up: CleanUp | None = None) -> Callable[[Method], Method]:
    def decorate(method: Method) -> Method:
        def run(operator: Any, context: Context, *arguments: Any) -> OperatorResult:
            try:
                return method(operator, context, *arguments)
            except Exception as error:  # noqa: BLE001
                if clean_up is not None:
                    _clean_up(clean_up, operator, context)

                report_error(context, host, error)

                return {"CANCELLED"}

        def execute(operator: Any, context: Context) -> OperatorResult:
            return run(operator, context)

        def with_event(operator: Any, context: Context, event: Any) -> OperatorResult:
            return run(operator, context, event)

        takes_event = len(inspect.signature(method).parameters) > EXECUTE_ARGUMENTS
        wrapper: Callable[..., OperatorResult] = with_event if takes_event else execute

        return cast(Method, functools.update_wrapper(wrapper, method))

    return decorate


# The clean-up can be the code that failed, so an error in it is printed and the first error is still reported.
def _clean_up(clean_up: CleanUp, operator: Any, context: Context) -> None:
    try:
        clean_up(operator, context)
    except Exception:  # noqa: BLE001
        traceback.print_exc()
