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

    def progress_begin(self, minimum: float, maximum: float) -> None:
        self.calls.append(("progress_begin", minimum, maximum))

    def progress_update(self, value: float) -> None:
        self.calls.append(("progress_update", value))

    def progress_end(self) -> None:
        self.calls.append(("progress_end",))

    def event_timer_add(self, time_step: float, window: Any = None) -> str:
        self.calls.append(("event_timer_add", time_step, window))

        return "timer"

    def event_timer_remove(self, timer: Any) -> None:
        self.calls.append(("event_timer_remove", timer))

    def modal_handler_add(self, operator: Any) -> bool:
        self.calls.append(("modal_handler_add", operator))

        return True

    def status_text_set(self, text: str | None) -> None:
        self.calls.append(("status_text_set", text))


def make_context() -> Any:
    recorder = Recorder()

    return SimpleNamespace(window_manager=recorder, workspace=recorder, window="window")


def test_operator_result_is_a_plain_set_at_runtime() -> None:
    assert operators.OperatorResult == set[str]


def test_begin_progress_opens_the_bar_then_adds_the_timer_and_the_modal_handler() -> None:
    context = make_context()
    operator = operators.ModalProgress()

    operator.begin_progress(context)

    assert context.window_manager.calls == [
        ("progress_begin", 0.0, 1.0),
        ("event_timer_add", operators.PROGRESS_INTERVAL, "window"),
        ("modal_handler_add", operator),
    ]


def test_update_progress_moves_the_bar_and_sets_the_status_text() -> None:
    context = make_context()
    operator = operators.ModalProgress()

    operator.update_progress(context, 0.25, "a quarter")
    operator.update_progress(context, None, "no fraction")

    assert context.window_manager.calls == [
        ("progress_update", 0.25),
        ("status_text_set", "a quarter"),
        ("status_text_set", "no fraction"),
    ]


def test_end_progress_removes_the_timer_and_closes_the_bar_only_once() -> None:
    context = make_context()
    operator = operators.ModalProgress()
    operator.begin_progress(context)
    context.window_manager.calls.clear()

    operator.end_progress(context)
    operator.end_progress(context)

    assert context.window_manager.calls == [
        ("event_timer_remove", "timer"),
        ("progress_end",),
        ("status_text_set", None),
        ("status_text_set", None),
    ]


def test_end_progress_before_begin_progress_only_clears_the_status_text() -> None:
    context = make_context()

    operators.ModalProgress().end_progress(context)

    assert context.window_manager.calls == [("status_text_set", None)]


def test_run_operator_calls_the_operator_by_idname_and_returns_its_result(monkeypatch: Any) -> None:
    calls: list[tuple[Any, ...]] = []

    def select_all(*args: Any, **properties: Any) -> set[str]:
        calls.append((args, properties))

        return {"FINISHED"}

    fake_bpy = SimpleNamespace(ops=SimpleNamespace(mesh=SimpleNamespace(select_all=select_all)))
    monkeypatch.setitem(sys.modules, "bpy", fake_bpy)

    assert operators.run_operator("mesh.select_all", "INVOKE_DEFAULT", action="SELECT") == {"FINISHED"}
    assert calls == [(("INVOKE_DEFAULT",), {"action": "SELECT"})]
