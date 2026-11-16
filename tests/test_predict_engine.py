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


import pytest

from typing import Any
from types import SimpleNamespace
from collections.abc import Iterator

from ..predict_tokens import GLOBAL
from .. import predict_cache, predict_engine
from ..predict_engine import PredictorBase, PredictionSettings


BASE = [GLOBAL.ALWAYS, GLOBAL.IS_OBJECT_MODE]
EXECUTED = [GLOBAL.PREDICTIONS_AVAILABLE, GLOBAL.PREDICTIONS_EXECUTED]
SKIPPED = [*BASE, GLOBAL.PREDICTIONS_AVAILABLE, GLOBAL.PREDICTIONS_SKIPPED]
MANUAL = PredictionSettings(automatic_limits=False)


class Predictor(PredictorBase):
    def __init__(self, tokens: list[str], families: frozenset[str] | None = None, available: bool = True) -> None:
        super().__init__()
        self.produces = tokens
        self.families = families
        self.is_available = available
        self.runs = 0

    def available(self) -> bool:
        return self.is_available

    def run_predictions(self, context: Any, metadata: Any) -> None:
        self.runs += 1
        self._store_tokens(self.produces)


class FailingPredictor(PredictorBase):
    def run_predictions(self, context: Any, metadata: Any) -> None:
        raise RuntimeError("The predictor failed")


class Clock:
    def __init__(self) -> None:
        self.now = 0.0

    def perf_counter(self) -> float:
        self.now += 1.0

        return self.now


CONTEXT: Any = SimpleNamespace(mode="OBJECT", space_data=None, object=None)


def metadata(context: Any, mode: str) -> Any:
    return {"bmesh_object": None}


def count(context: Any, mode: str) -> int:
    return 100


@pytest.fixture(autouse=True)
def scene(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setattr(predict_engine, "_metadata", metadata)
    monkeypatch.setattr(predict_engine, "element_count", count)
    predict_engine.reset()

    yield

    predict_engine.reset()


def test_only_the_predictors_a_menu_needs_run() -> None:
    objects = Predictor(["objects::one"], frozenset({"OBJECTS"}))
    stack = Predictor(["stack::two"], frozenset({"STACK"}))
    everything = Predictor(["scene::three"])
    prediction_run = predict_engine.run(CONTEXT, [objects, stack, everything], MANUAL, {"STACK"})

    assert prediction_run == (["STACK::TWO", "SCENE::THREE", *BASE, *EXECUTED], False, False)
    assert (objects.runs, stack.runs, everything.runs) == (0, 1, 1)
    assert predict_engine.run(CONTEXT, [objects], MANUAL).tokens == ["OBJECTS::ONE", *BASE, *EXECUTED]


def test_a_predictor_only_runs_again_once_its_tokens_are_stale() -> None:
    predictor = Predictor(["objects::one"])
    predict_engine.run(CONTEXT, [predictor], MANUAL)
    predict_engine.run(CONTEXT, [predictor], MANUAL)

    assert predictor.runs == 1

    predict_cache.mark_stale("OBJECT")
    predict_engine.run(CONTEXT, [predictor], MANUAL)

    assert predictor.runs == 2


def test_a_predictor_that_is_not_available_never_runs() -> None:
    missing = Predictor(["objects::one"], available=False)
    present = Predictor(["stack::two"])

    assert predict_engine.run(CONTEXT, [missing], MANUAL).tokens == [*BASE, GLOBAL.PREDICTIONS_UNAVAILABLE]
    assert predict_engine.run(CONTEXT, [missing, present], MANUAL).tokens == [
        "STACK::TWO", *BASE, *EXECUTED, GLOBAL.PREDICTIONS_UNAVAILABLE,
    ]
    assert missing.runs == 0


# A scene is only skipped for being heavy if a predictor could have run.
def test_predictions_are_skipped_above_the_modes_limit() -> None:
    predictor = Predictor(["objects::one"])
    heavy = PredictionSettings(automatic_limits=False, limits={"OBJECT": 99})
    unavailable = Predictor(["objects::one"], available=False)

    assert predict_engine.run(CONTEXT, [predictor], heavy) == (SKIPPED, True, False)
    assert predict_engine.run(CONTEXT, [unavailable], heavy).skipped is False
    assert predict_engine.run(CONTEXT, [predictor], PredictionSettings(automatic_limits=False, limits={"OBJECT": 100}))
    assert predictor.runs == 1


def test_a_run_over_the_time_limit_sets_an_automatic_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(predict_engine, "time", Clock())
    predictor = Predictor(["objects::one"])
    automatic = PredictionSettings(max_time=500)

    assert predict_engine.run(CONTEXT, [predictor], automatic) == (SKIPPED, True, False)
    assert predict_engine.AUTOMATIC_LIMITS == {"OBJECT": 75}
    assert predict_engine.run(CONTEXT, [predictor], automatic).skipped
    assert predictor.runs == 1

    predict_engine.reset()

    assert predict_engine.AUTOMATIC_LIMITS == {}
    assert predict_engine.run(CONTEXT, [predictor], PredictionSettings(max_time=5000)).skipped is False


def test_a_failing_predictor_gives_no_tokens(capsys: pytest.CaptureFixture[str]) -> None:
    assert predict_engine.run(CONTEXT, [FailingPredictor()], MANUAL) == (None, False, True)
    assert "The predictor failed" in capsys.readouterr().err


# With more than one select mode on, only the first in Blender's order, vertex, edge, face, has its token.
def test_the_mode_tokens_include_the_select_mode() -> None:
    tool_settings = SimpleNamespace(mesh_select_mode=(False, True, True))
    context: Any = SimpleNamespace(mode="EDIT_MESH", space_data=None, tool_settings=tool_settings)

    assert predict_engine.mode_tokens(context, "EDIT_MESH") == [
        GLOBAL.ALWAYS, GLOBAL.IS_EDIT_MESH_MODE, GLOBAL.IS_EDIT_MESH_EDGE_MODE,
    ]
