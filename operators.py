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


from __future__ import annotations

from typing import TYPE_CHECKING, Any, cast

if TYPE_CHECKING:
    from bpy.types import Context, Operator, Timer, WindowManager, WorkSpace
    from bpy.stub_internal.rna_enums import OperatorReturnItems


# Blender's operator return values only exist as a literal type in the stubs, so at runtime this is a plain set.
if TYPE_CHECKING:
    OperatorResult = set[OperatorReturnItems]
else:
    OperatorResult = set[str]

# The timer sends the operator an event at this interval, so the
# interval sets how often the progress bar and the status text update.
PROGRESS_INTERVAL = 1.0 / 30.0


# Blender only calls a modal operator's `modal` method when an event arrives,
# so a timer sends events to check on work that runs in the background.
class ModalProgress:
    # Blender resolves an operator's class annotations when it registers the operator, and `Timer` is only imported
    # for type checking. So the type of `_progress_timer` is declared in a block only the type checker reads.
    if TYPE_CHECKING:
        _progress_timer: Timer | None

    _progress_timer = None
    _progress_open: bool = False

    def begin_progress(self, context: Context) -> None:
        window_manager = _window_manager(context)
        window_manager.progress_begin(0.0, 1.0)
        self._progress_open = True
        self._progress_timer = window_manager.event_timer_add(PROGRESS_INTERVAL, window=context.window)
        window_manager.modal_handler_add(cast("Operator", self))

    # If `fraction` is `None`, the progress bar keeps its last value and only the status text changes.
    def update_progress(self, context: Context, fraction: float | None, status: str) -> None:
        if fraction is not None:
            _window_manager(context).progress_update(fraction)

        _workspace(context).status_text_set(status)

    # `end_progress` can be called more than once, and before
    # `begin_progress`, so an operator can call it on every exit path.
    def end_progress(self, context: Context) -> None:
        window_manager = _window_manager(context)

        if self._progress_timer is not None:
            window_manager.event_timer_remove(self._progress_timer)
            self._progress_timer = None

        if self._progress_open:
            window_manager.progress_end()
            self._progress_open = False

        _workspace(context).status_text_set(None)


def _window_manager(context: Context) -> WindowManager:
    assert context.window_manager is not None

    return context.window_manager


def _workspace(context: Context) -> WorkSpace:
    assert context.workspace is not None

    return context.workspace


# The stubs type every operator call as returning `None`, and they do not include add-on
# operators. Running an operator by its idname gives its result a type, for either kind.
def run_operator(idname: str, *args: Any, **properties: Any) -> OperatorResult:
    # `bpy` cannot be imported outside Blender, where this module is also tested.
    import bpy

    category, name = idname.split(".")

    return getattr(getattr(bpy.ops, category), name)(*args, **properties)
