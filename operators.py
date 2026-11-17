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

import math
import time

from collections.abc import Callable
from typing import TYPE_CHECKING, Any, cast

if TYPE_CHECKING:
    from bpy.stub_internal.rna_enums import OperatorReturnItems
    from bpy.types import Context, Event, Header, Operator, Timer, UILayout, WindowManager, WorkSpace


# Blender's operator return values only exist as a literal type in the stubs, so at runtime this is a plain set.
if TYPE_CHECKING:
    OperatorResult = set[OperatorReturnItems]
else:
    OperatorResult = set[str]

# The timer sends the operator an event at this interval, so the interval sets how often the status bar updates.
PROGRESS_INTERVAL = 1.0 / 30.0

# The width of the status bar's progress bar, in Blender's interface units.
PROGRESS_BAR_UNITS = 8.0

# An estimate from the first few steps changes a lot from one update to the next. So the time remaining
# is only shown once this share of the work, and this much time, has passed since the estimate started.
ESTIMATE_MINIMUM_FRACTION = 0.05
ESTIMATE_MINIMUM_SECONDS = 2.0

SECONDS_PER_MINUTE = 60
SECONDS_PER_HOUR = 60 * SECONDS_PER_MINUTE

# The time remaining shows this until there is an estimate. It is as wide as a clock under an hour.
CLOCK_PLACEHOLDER = "--:--"


def format_clock(seconds: float) -> str:
    hours, rest = divmod(int(seconds), SECONDS_PER_HOUR)
    minutes, seconds_left = divmod(rest, SECONDS_PER_MINUTE)

    if hours:
        return f"{hours}:{minutes:02}:{seconds_left:02}"

    return f"{minutes:02}:{seconds_left:02}"


# What the status bar shows while an operator runs. It is kept apart from the operator, because Blender frees
# an operator when it finishes, and the status bar can be drawn again before its draw function is removed.
class ProgressStatus:
    def __init__(self, cancel_label: str, now: float) -> None:
        self.cancel_label = cancel_label
        self.started = now
        self.now = now
        self.fraction: float | None = None
        self.text = ""
        # The time and the fraction that the estimate is measured from. If it is `None`, no estimate is shown.
        self.estimate_from: tuple[float, float] | None = None

    # If `fraction` is `None`, the bar keeps its last value. If the fraction goes back,
    # a new stage of the work has started, so the estimate is measured again from there.
    def update(self, fraction: float | None, text: str, estimate: bool, now: float) -> None:
        if not estimate or fraction is None:
            self.estimate_from = None
        elif self.estimate_from is None or fraction < (self.fraction or 0.0):
            self.estimate_from = (now, fraction)

        # A fraction worked out from two clocks can be a little below zero, which would show as "-0%".
        if fraction is not None:
            self.fraction = min(max(fraction, 0.0), 1.0)

        self.text = text
        self.now = now

    def remaining(self) -> float | None:
        if self.estimate_from is None or self.fraction is None:
            return None

        started, started_fraction = self.estimate_from
        done = self.fraction - started_fraction
        spent = self.now - started

        if done < ESTIMATE_MINIMUM_FRACTION or spent < ESTIMATE_MINIMUM_SECONDS:
            return None

        return spent * (1.0 - self.fraction) / done

    def line(self) -> str:
        parts = [self.text, f"{format_clock(self.now - self.started)} elapsed"]

        # The time remaining is shown from the start of an estimated stage, with a placeholder
        # until there is an estimate, so the text does not get wider when the estimate appears.
        # The time is rounded up, so the last second reads as one second left and not none.
        if self.estimate_from is not None:
            remaining = self.remaining()
            clock = CLOCK_PLACEHOLDER if remaining is None else format_clock(math.ceil(remaining))
            parts.append(f"about {clock} left")

        return " · ".join(part for part in parts if part)

    # The key to stop the operator goes on the left, where Blender shows the keys of its own modal operators. The
    # progress and its text go in the middle, where Blender shows the progress of its own jobs, such as a render.
    def draw(self, layout: UILayout) -> None:
        layout.label(text=self.cancel_label, icon="EVENT_ESC")
        layout.separator_spacer()

        # The bar's space is kept while there is no fraction, so the text does not move when the bar appears.
        bar = layout.row()
        bar.ui_units_x = PROGRESS_BAR_UNITS

        if self.fraction is None:
            bar.label(text="")
        else:
            bar.progress(factor=self.fraction, type="BAR", text=f"{self.fraction:.0%}")

        layout.label(text=self.line())
        layout.separator_spacer()


# Blender only calls a modal operator's `modal` method when an event arrives,
# so a timer sends events to check on work that runs in the background.
class ModalProgress:
    # Blender resolves an operator's class annotations when it registers the operator, and these types are only
    # imported for type checking. So the attributes' types are declared in a block only the type checker reads.
    if TYPE_CHECKING:
        _progress_timer: Timer | None
        _progress_status: ProgressStatus | None
        _progress_draw: Callable[[Header, Context], None] | None

    _progress_timer = None
    _progress_status = None
    _progress_draw = None

    def begin_progress(self, context: Context, cancel_label: str = "Cancel") -> None:
        window_manager = _window_manager(context)
        self._progress_timer = window_manager.event_timer_add(PROGRESS_INTERVAL, window=context.window)
        window_manager.modal_handler_add(cast("Operator", self))
        self._open_status(cancel_label)
        _workspace(context).status_text_set(self._progress_draw)

    # If `fraction` is `None`, the progress bar keeps its last value and only the status text
    # changes. If `estimate` is set, the time remaining is estimated from how fast the fraction has
    # risen. Each call sets the draw function again, because that is what redraws the status bar.
    def update_progress(self, context: Context, fraction: float | None, status: str, estimate: bool = False) -> None:
        progress_status = self._open_status("Cancel")
        progress_status.update(fraction, status, estimate, time.monotonic())
        _workspace(context).status_text_set(self._progress_draw)

    # `end_progress` can be called more than once, and before
    # `begin_progress`, so an operator can call it on every exit path.
    def end_progress(self, context: Context) -> None:
        if self._progress_timer is not None:
            _window_manager(context).event_timer_remove(self._progress_timer)
            self._progress_timer = None

        self._progress_status = None
        self._progress_draw = None
        _workspace(context).status_text_set(None)

    # Blender calls the status bar's draw function with the header and the context.
    def _open_status(self, cancel_label: str) -> ProgressStatus:
        if self._progress_status is not None:
            return self._progress_status

        progress_status = ProgressStatus(cancel_label, time.monotonic())

        def draw(header: Header, context: Context) -> None:
            progress_status.draw(cast("UILayout", header.layout))

        self._progress_status = progress_status
        self._progress_draw = draw

        return progress_status


# A job that Blender runs in the background, such as `object.bake` run with `INVOKE_DEFAULT`, takes Esc
# to stop the job, so the modal operator that started the job never receives it. Blender puts a new modal
# handler in front of the others, so an operator invoked after the job starts receives each event first.
# This operator notes Esc and passes every event on, so the job still stops. An extension registers a
# subclass with its own `bl_idname` and `job_type`, and reads `escaped` once the job has finished.
class JobWatch:
    job_type = ""
    escaped = False

    # The watch is not something the user runs, so it is left out of the usage stats.
    count_usage = False

    def invoke(self, context: Context, event: Event) -> OperatorResult:
        type(self).escaped = False
        _window_manager(context).modal_handler_add(cast("Operator", self))

        return {"RUNNING_MODAL"}

    def modal(self, context: Context, event: Event) -> OperatorResult:
        if not self._job_running():
            return {"FINISHED", "PASS_THROUGH"}

        if event.type == "ESC" and event.value == "PRESS":
            type(self).escaped = True

        return {"PASS_THROUGH"}

    # `bpy` is imported here, so the rest of this module can be imported without Blender. The stubs type the
    # result as `None` and the job type as one literal, so the result is converted and the argument is cast.
    def _job_running(self) -> bool:
        import bpy

        return bool(bpy.app.is_job_running(cast(Any, self.job_type)))


def _window_manager(context: Context) -> WindowManager:
    assert context.window_manager is not None

    return context.window_manager


def _workspace(context: Context) -> WorkSpace:
    assert context.workspace is not None

    return context.workspace


# The stubs type every operator call as returning `None`, and they do not include extension
# operators. Running an operator by its idname gives its result a type, for either kind.
def run_operator(idname: str, *args: Any, **properties: Any) -> OperatorResult:
    # `bpy` cannot be imported outside Blender, where this module is also tested.
    import bpy

    category, name = idname.split(".")

    return getattr(getattr(bpy.ops, category), name)(*args, **properties)
