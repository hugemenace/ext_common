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
from collections.abc import Iterator

from .. import predict_cache


FIRST: Any = object()
SECOND: Any = object()


@pytest.fixture(autouse=True)
def empty_cache() -> Iterator[None]:
    predict_cache.clear()

    yield

    predict_cache.clear()


def test_a_predictor_starts_stale_and_empty() -> None:
    assert predict_cache.is_stale("OBJECT", "predictor")
    assert predict_cache.get_tokens("OBJECT", "predictor") is None


def test_tokens_are_kept_for_each_mode_and_predictor() -> None:
    predict_cache.update("OBJECT", "first", ["A::ONE"], FIRST, 7)

    assert not predict_cache.is_stale("OBJECT", "first", FIRST, 7)
    assert predict_cache.get_tokens("OBJECT", "first") == ["A::ONE"]
    assert predict_cache.is_stale("OBJECT", "second", FIRST, 7)
    assert predict_cache.is_stale("EDIT_MESH", "first", FIRST, 7)


def test_tokens_are_stale_for_another_object_or_marker_but_not_for_no_object() -> None:
    predict_cache.update("OBJECT", "first", ["A::ONE"], FIRST, 7)

    assert predict_cache.is_stale("OBJECT", "first", SECOND, 7)
    assert predict_cache.is_stale("OBJECT", "first", FIRST, 8)
    assert not predict_cache.is_stale("OBJECT", "first", None, 7)


def test_marking_a_mode_stale_keeps_its_tokens_and_leaves_other_modes() -> None:
    predict_cache.update("OBJECT", "first", ["A::ONE"])
    predict_cache.update("OBJECT", "second", ["B::TWO"])
    predict_cache.update("POSE", "first", ["C::THREE"])
    predict_cache.mark_stale("OBJECT")

    assert predict_cache.is_stale("OBJECT", "first")
    assert predict_cache.is_stale("OBJECT", "second")
    assert not predict_cache.is_stale("POSE", "first")
    assert predict_cache.get_tokens("OBJECT", "first") == ["A::ONE"]

    predict_cache.mark_all_stale()

    assert predict_cache.is_stale("POSE", "first")


def test_clearing_drops_every_token() -> None:
    predict_cache.update("OBJECT", "first", ["A::ONE"])
    predict_cache.clear()

    assert predict_cache.get_tokens("OBJECT", "first") is None
