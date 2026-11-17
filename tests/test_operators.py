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

from typing import Any
from types import SimpleNamespace

from .. import operators


# The progress methods only call these methods, so a recorder
# is used in place of Blender's window manager and workspace.
class Recorder:
    def __init__(self) -> None:
        self.calls: list[tuple[Any, ...]] = []

    def event_timer_add(self, time_step: float, window: Any = None) -> str:
        self.calls.append(("event_timer_add", time_step, window))

        return "timer"

    def event_timer_remove(self, timer: Any) -> None:
        self.calls.append(("event_timer_remove", timer))

    def modal_handler_add(self, operator: Any) -> bool:
        self.calls.append(("modal_handler_add", operator))

        return True

    def status_text_set(self, text: Any) -> None:
        self.calls.append(("status_text_set", text))


# Records what the status bar draws, in place of Blender's layout.
class Layout:
    def __init__(self, calls: list[tuple[Any, ...]]) -> None:
        self.calls = calls
        self.ui_units_x = 0.0

    def label(self, text: str = "", icon: str = "NONE") -> None:
        self.calls.append(("label", text, icon, self.ui_units_x))

    def separator_spacer(self) -> None:
        self.calls.append(("separator_spacer",))

    def row(self) -> "Layout":
        return Layout(self.calls)

    def progress(self, factor: float = 0.0, type: str = "BAR", text: str = "") -> None:
        self.calls.append(("progress", factor, type, text, self.ui_units_x))


def make_context() -> Any:
    recorder = Recorder()

    return SimpleNamespace(window_manager=recorder, workspace=recorder, window="window")


def drawn(draw: Any) -> list[tuple[Any, ...]]:
    calls: list[tuple[Any, ...]] = []
    draw(SimpleNamespace(layout=Layout(calls)), None)

    return calls


def test_operator_result_is_a_plain_set_at_runtime() -> None:
    assert operators.OperatorResult == set[str]


def test_begin_progress_adds_the_timer_and_the_modal_handler_then_draws_the_status_bar() -> None:
    context = make_context()
    operator = operators.ModalProgress()

    operator.begin_progress(context)
    calls = context.window_manager.calls

    assert calls[:2] == [
        ("event_timer_add", operators.PROGRESS_INTERVAL, "window"),
        ("modal_handler_add", operator),
    ]
    assert calls[2][0] == "status_text_set" and callable(calls[2][1])


# Setting the draw function is what redraws the status bar, so each update sets the same function again.
def test_update_progress_sets_the_status_bar_again_with_the_new_status() -> None:
    context = make_context()
    operator = operators.ModalProgress()
    operator.begin_progress(context, cancel_label="Stop")

    operator.update_progress(context, 0.25, "Packing")
    operator.update_progress(context, None, "Still packing")
    draws = [call[1] for call in context.window_manager.calls if call[0] == "status_text_set"]

    assert len(draws) == 3 and all(draw is draws[0] for draw in draws)
    assert drawn(draws[0]) == [
        ("label", "Stop", "EVENT_ESC", 0.0),
        ("separator_spacer",),
        ("progress", 0.25, "BAR", "25%", operators.PROGRESS_BAR_UNITS),
        ("label", "Still packing · 00:00 elapsed", "NONE", 0.0),
        ("separator_spacer",),
    ]


# The bar's space is kept with no fraction, so the text does not move when the bar appears.
def test_update_progress_before_begin_progress_still_draws_the_status() -> None:
    context = make_context()

    operators.ModalProgress().update_progress(context, None, "Working")
    draw = context.window_manager.calls[0][1]

    assert drawn(draw) == [
        ("label", "Cancel", "EVENT_ESC", 0.0),
        ("separator_spacer",),
        ("label", "", "NONE", operators.PROGRESS_BAR_UNITS),
        ("label", "Working · 00:00 elapsed", "NONE", 0.0),
        ("separator_spacer",),
    ]


def test_end_progress_removes_the_timer_only_once_and_clears_the_status_bar() -> None:
    context = make_context()
    operator = operators.ModalProgress()
    operator.begin_progress(context)
    context.window_manager.calls.clear()

    operator.end_progress(context)
    operator.end_progress(context)

    assert context.window_manager.calls == [
        ("event_timer_remove", "timer"),
        ("status_text_set", None),
        ("status_text_set", None),
    ]


def test_end_progress_before_begin_progress_only_clears_the_status_bar() -> None:
    context = make_context()

    operators.ModalProgress().end_progress(context)

    assert context.window_manager.calls == [("status_text_set", None)]


def test_a_fraction_outside_zero_to_one_is_clamped() -> None:
    status = operators.ProgressStatus("Cancel", now=0.0)
    status.update(-0.001, "Packing", estimate=False, now=0.0)
    below = status.fraction
    status.update(1.2, "Packing", estimate=False, now=0.0)

    assert below == 0.0
    assert status.fraction == 1.0


def test_the_clock_pads_its_minutes_and_shows_hours_only_when_there_are_any() -> None:
    assert operators.format_clock(0.0) == "00:00"
    assert operators.format_clock(75.9) == "01:15"
    assert operators.format_clock(3725.0) == "1:02:05"


# The estimate is measured from the rate since it started: a fifth of the work in 4 seconds leaves 16 seconds.
def test_the_time_remaining_follows_the_rate_since_the_estimate_started() -> None:
    status = operators.ProgressStatus("Cancel", now=100.0)
    status.update(0.0, "Baking", estimate=True, now=101.0)
    status.update(0.2, "Baking", estimate=True, now=105.0)

    assert status.remaining() == 16.0
    assert status.line() == "Baking · 00:05 elapsed · about 00:16 left"


def test_the_time_remaining_waits_for_enough_work_and_time() -> None:
    status = operators.ProgressStatus("Cancel", now=0.0)
    status.update(0.0, "Baking", estimate=True, now=0.0)
    status.update(0.01, "Baking", estimate=True, now=10.0)
    too_little_work = status.remaining()
    status.update(0.5, "Baking", estimate=True, now=1.0)

    assert too_little_work is None
    assert status.remaining() is None


# The placeholder is as wide as the time remaining, so the text keeps its width when the estimate appears.
def test_the_time_remaining_shows_a_placeholder_until_there_is_an_estimate() -> None:
    status = operators.ProgressStatus("Cancel", now=0.0)
    status.update(0.0, "Baking", estimate=True, now=0.0)

    assert status.line() == "Baking · 00:00 elapsed · about --:-- left"
    assert len(operators.CLOCK_PLACEHOLDER) == len(operators.format_clock(0.0))


def test_the_time_remaining_is_rounded_up_to_the_next_second() -> None:
    status = operators.ProgressStatus("Cancel", now=0.0)
    status.update(0.0, "Writing", estimate=True, now=0.0)
    status.update(0.99, "Writing", estimate=True, now=9.9)

    assert status.line() == "Writing · 00:09 elapsed · about 00:01 left"


# If the fraction goes back, a new stage started, so its estimate leaves out the time the earlier stage took.
def test_a_new_stage_starts_the_estimate_again() -> None:
    status = operators.ProgressStatus("Cancel", now=0.0)
    status.update(0.0, "Tracing", estimate=True, now=0.0)
    status.update(0.9, "Tracing", estimate=True, now=90.0)
    status.update(0.1, "Writing", estimate=True, now=100.0)
    status.update(0.5, "Writing", estimate=True, now=104.0)

    assert status.remaining() == 5.0


def test_an_update_without_an_estimate_shows_no_time_remaining() -> None:
    status = operators.ProgressStatus("Cancel", now=0.0)
    status.update(0.0, "Packing", estimate=True, now=0.0)
    status.update(0.5, "Packing", estimate=False, now=10.0)

    assert status.remaining() is None
    assert status.line() == "Packing · 00:10 elapsed"


# A stand-in for a subclass that an extension registers, with the job's state set by the test.
class Watch(operators.JobWatch):
    job_type = "OBJECT_BAKE"
    running = True

    def _job_running(self) -> bool:
        return self.running


def event(type: str, value: str = "PRESS") -> Any:
    return SimpleNamespace(type=type, value=value)


def test_a_job_watch_adds_its_handler_and_forgets_an_earlier_escape() -> None:
    context = make_context()
    watch = Watch()
    Watch.escaped = True

    assert watch.invoke(context, event("TIMER")) == {"RUNNING_MODAL"}
    assert context.window_manager.calls == [("modal_handler_add", watch)]
    assert Watch.escaped is False


# Every event is passed on, so the job still receives Esc and stops.
def test_a_job_watch_notes_esc_and_passes_every_event_on() -> None:
    context = make_context()
    watch = Watch()
    watch.invoke(context, event("TIMER"))

    results = [watch.modal(context, event(kind, value)) for kind, value in [("A", "PRESS"), ("ESC", "RELEASE")]]
    released = Watch.escaped
    pressed = watch.modal(context, event("ESC"))

    assert results == [{"PASS_THROUGH"}, {"PASS_THROUGH"}]
    assert released is False
    assert pressed == {"PASS_THROUGH"}
    assert Watch.escaped is True


def test_a_job_watch_finishes_once_the_job_has_stopped() -> None:
    context = make_context()
    watch = Watch()
    watch.invoke(context, event("TIMER"))
    watch.running = False

    assert watch.modal(context, event("ESC")) == {"FINISHED", "PASS_THROUGH"}
    assert Watch.escaped is False


def test_a_job_watch_is_left_out_of_the_usage_stats() -> None:
    assert operators.JobWatch.count_usage is False


def test_run_operator_calls_the_operator_by_idname_and_returns_its_result(monkeypatch: Any) -> None:
    calls: list[tuple[Any, ...]] = []

    def select_all(*args: Any, **properties: Any) -> set[str]:
        calls.append((args, properties))

        return {"FINISHED"}

    fake_bpy = SimpleNamespace(ops=SimpleNamespace(mesh=SimpleNamespace(select_all=select_all)))
    monkeypatch.setitem(sys.modules, "bpy", fake_bpy)

    assert operators.run_operator("mesh.select_all", "INVOKE_DEFAULT", action="SELECT") == {"FINISHED"}
    assert calls == [(("INVOKE_DEFAULT",), {"action": "SELECT"})]
