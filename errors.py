#  ██████╗ ██████╗ ███╗   ███╗███╗   ███╗ ██████╗ ███╗   ██╗
# ██╔════╝██╔═══██╗████╗ ████║████╗ ████║██╔═══██╗████╗  ██║
# ██║     ██║   ██║██╔████╔██║██╔████╔██║██║   ██║██╔██╗ ██║
# ██║     ██║   ██║██║╚██╔╝██║██║╚██╔╝██║██║   ██║██║╚██╗██║
# ╚██████╗╚██████╔╝██║ ╚═╝ ██║██║ ╚═╝ ██║╚██████╔╝██║ ╚████║
#  ╚═════╝ ╚═════╝ ╚═╝     ╚═╝╚═╝     ╚═╝ ╚═════╝ ╚═╝  ╚═══╝
# Extension Common: Shared runtime code for Huge Menace's Blender extensions
# Copyright (C) 2026 Tristan S. & Ian J. (Huge Menace)
# ~~~


import sys
import bpy
import traceback

from bpy.types import Context, UIPopupMenu

from .host import Host


# The popup opens from a timer, once the failing operator has returned.
POPUP_DELAY = 0.25


def report_error(context: Context, host: Host, error: BaseException) -> None:
    traceback.print_exception(error)

    # There's no window for a popup in the background, and opening one there crashes Blender.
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

        # Only Windows has a console window for Blender to toggle. Elsewhere it's the terminal Blender started from.
        if sys.platform == "win32":
            layout.operator("wm.console_toggle", text="Open System Console", icon="CONSOLE")

        support = layout.operator("wm.url_open", text="Visit Support Page", icon="URL")
        support.url = host.support_url

    def show() -> None:
        window_manager.popup_menu(draw, title=f"{host.name}: Error", icon="ERROR")

    bpy.app.timers.register(show, first_interval=POPUP_DELAY)
