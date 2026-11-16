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


from typing import Any

from .. import predict_tables
from ..predict_tables import OperatorTable, ModeOperators, make_operator_entry


def entry(operator: str, score: int = 50, match_tokens: Any = None, **fields: Any) -> Any:
    return make_operator_entry(operator, operator.title(), "NONE", score, match_tokens=match_tokens or [], **fields)


def test_an_entry_fills_in_its_defaults() -> None:
    made = make_operator_entry("object.select_all", "All", "NONE", 10)

    assert made == {
        "operator": "object.select_all",
        "text": "All",
        "icon": "NONE",
        "score": 10,
        "params": {},
        "prediction_text": "All",
        "match_tokens": [],
        "invoke": False,
        "prediction_invoke": False,
        "pie_menu_option": True,
    }


# The table is written for 5.0. `4` covers every 4.x release, so it sorts as the latest
# of them, nearest to 5.0. It is applied first, and `(4, 6)` is applied after it.
def test_patches_apply_outwards_from_the_base_version() -> None:
    def table() -> OperatorTable:
        return {"OBJECT": {"SET": {"A": entry("a"), "B": entry("b"), "C": entry("c")}}}

    patches: Any = {
        4: {"OBJECT": {"SET": {"A": {"text": "Four"}}}},
        (4, 6): {"OBJECT": {"SET": {"A": {"text": "Four Six"}, "B": None}}},
        (5, 1): {"OBJECT": {"SET": {"C": {"score": 99}, "D": entry("d")}}},
        (5, 4): {"OBJECT": {"SET": {"C": {"score": 1}}}},
    }

    older = predict_tables.apply_patches(table(), patches, (5, 0), (4, 5, 0))["OBJECT"]["SET"]
    newer = predict_tables.apply_patches(table(), patches, (5, 0), (5, 3, 0))["OBJECT"]["SET"]

    assert older["A"] is not None and older["A"]["text"] == "Four Six"
    assert older["B"] is None
    assert "D" not in older
    assert newer["A"] is not None and newer["A"]["text"] == "A"
    assert newer["C"] is not None and newer["C"]["score"] == 99
    assert newer["D"] is not None and newer["D"]["operator"] == "d"


def test_an_entry_matches_a_token_or_every_token_of_a_group() -> None:
    single = entry("single", match_tokens=["A::ONE"])
    grouped = entry("grouped", match_tokens=[("A::ONE", "B::TWO")])
    group: ModeOperators = {"SET": {"SINGLE": single, "GROUPED": grouped, "REMOVED": None}}

    assert predict_tables.matching_entries([group], ["A::ONE"]) == [single]
    assert predict_tables.matching_entries([group], ["A::ONE", "B::TWO"]) == [single, grouped]
    assert predict_tables.matching_entries([group, group], ["A::ONE"]) == [single]


def test_the_referenced_families_come_from_every_match() -> None:
    group: ModeOperators = {"SET": {"X": entry("x", match_tokens=["A::ONE", ("B::TWO", "C::THREE")])}}

    assert predict_tables.referenced_families([group, {"SET": {"Y": entry("y")}}]) == {"A", "B", "C"}


def test_menu_predictions_are_copies_sorted_by_score_with_menus_grouped_last() -> None:
    low = entry("low", 10, ["T::ON"])
    high = entry("high", 90, ["T::ON"])
    menu = entry("wm.call_menu", 100, ["T::ON"], params={"name": "MENU"})
    group: ModeOperators = {"SET": {"LOW": low, "HIGH": high, "MENU": menu}}

    grouped = predict_tables.menu_predictions([group], ["T::ON"], grouped=True)
    ungrouped = predict_tables.menu_predictions([group], ["T::ON"], grouped=False)
    grouped[0]["params"]["changed"] = True

    assert [prediction["operator"] for prediction in grouped] == ["high", "low", "wm.call_menu"]
    assert [prediction["group"] for prediction in grouped] == [0, 0, 1]
    assert [prediction["operator"] for prediction in ungrouped] == ["wm.call_menu", "high", "low"]
    assert high["params"] == {}


def test_inline_predictions_leave_out_menus_and_keep_the_highest_scores() -> None:
    group: ModeOperators = {
        "SET": {
            "A": entry("a", 10, ["T::ON"]),
            "B": entry("b", 30, ["T::ON"]),
            "C": entry("c", 20, ["T::ON"]),
            "MENU": entry("wm.call_menu", 100, ["T::ON"]),
        },
    }

    assert [prediction["operator"] for prediction in predict_tables.inline_predictions([group], ["T::ON"])] == [
        "b", "c", "a",
    ]
    assert [prediction["operator"] for prediction in predict_tables.inline_predictions([group], ["T::ON"], 2)] == [
        "b", "c",
    ]
