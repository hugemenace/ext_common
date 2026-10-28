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
import traceback

from bpy.types import Context, UIPopupMenu

from .host import Host


# The popup is opened from a timer so that the failing operator has returned first.
POPUP_DELAY = 0.25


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
