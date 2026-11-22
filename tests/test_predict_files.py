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


import json
import pytest

from typing import Any
from pathlib import Path

from .. import host, predict_files
from ..predict_files import Renames
from ..predict_tables import OperatorTable, make_operator_entry


@pytest.fixture(autouse=True)
def extension(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(host, "package", lambda: "bl_ext.user_default.probe")


def table() -> OperatorTable:
    return {
        "OBJECT": {
            "SET": {
                "A": make_operator_entry(
                    "object.a", "A", "NONE", 10, params={"axis": {"X"}, "pair": (1, 2), "nested": {"flags": {"Y"}}},
                    match_tokens=["T::ONE", ("T::ONE", "T::TWO")],
                ),
                "REMOVED": None,
            },
        },
    }


def listing(tmp_path: Path, *entries: Any) -> str:
    preferences = tmp_path / "probe_preferences.json"
    preferences.write_text(json.dumps({"filepaths": list(entries)}))

    return str(preferences)


def write_config(tmp_path: Path, name: str, config: dict[str, Any]) -> str:
    path = tmp_path / name
    path.write_text(json.dumps(config))

    return str(path)


def test_a_written_file_loads_back_with_its_sets_and_tuples(tmp_path: Path) -> None:
    written = str(tmp_path / "custom.json")
    predict_files.write(table(), written, version=2)
    loaded = predict_files.load(table(), listing(tmp_path, written), version=2)
    params = loaded["OBJECT"]["SET"]["A"]

    assert params is not None
    assert params["params"] == {"axis": {"X"}, "pair": (1, 2), "nested": {"flags": {"Y"}}}
    assert params["match_tokens"] == ["T::ONE", ["T::ONE", "T::TWO"]]


def test_only_enabled_files_are_listed(tmp_path: Path) -> None:
    preferences = listing(
        tmp_path, "old.json", {"filepath": "on.json"}, {"filepath": "off.json", "enabled": False}, {"filepath": ""},
    )
    malformed = tmp_path / "malformed.json"
    malformed.write_text("{")

    assert predict_files.listed_files(preferences) == ["old.json", "on.json"]
    assert predict_files.listed_files(str(malformed)) == []
    assert predict_files.listed_files(str(tmp_path / "missing.json")) == []


# The second file fails verification, so only the first changes the table.
def test_listed_files_change_or_add_to_a_copy_of_the_table(tmp_path: Path) -> None:
    changed = write_config(tmp_path, "changed.json", {
        "__VERSION__": 1,
        "OBJECT": {"SET": {"A": {"score": 90}, "B": {"operator": "object.b", "text": "B", "score": 5}}},
    })
    rejected = write_config(tmp_path, "rejected.json", {"__VERSION__": 1, "OBJECT": {"SET": {"A": {"score": "high"}}}})
    base = table()
    loaded = predict_files.load(base, listing(tmp_path, changed, rejected), version=1)

    assert loaded["OBJECT"]["SET"]["A"] is not None and loaded["OBJECT"]["SET"]["A"]["score"] == 90
    assert loaded["OBJECT"]["SET"]["B"] == make_operator_entry("object.b", "B", "NONE", 5)
    assert base["OBJECT"]["SET"]["A"] is not None and base["OBJECT"]["SET"]["A"]["score"] == 10


def test_an_entry_keeps_the_fields_a_file_leaves_out(tmp_path: Path) -> None:
    changed = write_config(tmp_path, "changed.json", {"__VERSION__": 1, "OBJECT": {"SET": {"A": {"score": 90}}}})
    loaded = predict_files.load(table(), listing(tmp_path, changed), version=1)
    expected = table()["OBJECT"]["SET"]["A"]

    assert expected is not None
    assert loaded["OBJECT"]["SET"]["A"] == {**expected, "score": 90}


def test_a_new_entry_takes_the_defaults_for_the_fields_a_file_leaves_out(tmp_path: Path) -> None:
    added = write_config(tmp_path, "added.json", {
        "__VERSION__": 1,
        "OBJECT": {"NEW": {"B": {
            "operator": "object.b", "text": "B", "score": 5, "params": {"axis": [["X"], "set"]}, "added_later": 1,
        }}},
    })
    loaded = predict_files.load(table(), listing(tmp_path, added), version=1)

    assert loaded["OBJECT"]["NEW"]["B"] == {
        **make_operator_entry("object.b", "B", "NONE", 5, params={"axis": {"X"}}), "added_later": 1,
    }


def test_merging_maps_earlier_names_to_the_current_ones() -> None:
    operators = table()
    renames = Renames(operators={"object.old": "object.new"}, tokens={"T::OLD": "T::NEW"})
    predict_files.merge(operators, {
        "__VERSION__": 1,
        "OBJECT": {"SET": {"A": {"operator": "object.old", "match_tokens": ["T::OLD", ["T::OLD", "T::ONE"]]}}},
    }, renames)

    assert operators["OBJECT"]["SET"]["A"] is not None
    assert operators["OBJECT"]["SET"]["A"]["operator"] == "object.new"
    assert operators["OBJECT"]["SET"]["A"]["match_tokens"] == ["T::NEW", ["T::NEW", "T::ONE"]]


@pytest.mark.parametrize(("config", "message"), [
    ({}, "Predictions config file is missing the required __VERSION__ key"),
    ({"__VERSION__": 2}, "Predictions config file version mismatch: expected [1], got [2]"),
    ({"__VERSION__": 1, "POSE": {}}, "Predictions config file contains an invalid mode: [POSE]"),
    (
        {"__VERSION__": 1, "OBJECT": {"SET": {"NEW": {"text": "New", "score": 1}}}},
        "Predictions config file is missing a required key for new entry: [OBJECT/SET/NEW/OPERATOR]",
    ),
    (
        {"__VERSION__": 1, "OBJECT": {"SET": {"A": {"params": {"axis": ["X", "dict"]}}}}},
        "Predictions config file contains an unknown param type: [OBJECT/SET/A/PARAMS/axis] (type: dict)",
    ),
    (
        {"__VERSION__": 1, "OBJECT": {"SET": {"A": {"params": {"nested": {"flags": ["Y"]}}}}}},
        "Predictions config file contains an invalid sub-param value length: "
        "[OBJECT/SET/A/PARAMS/nested/flags] (requires length 2)",
    ),
    (
        {"__VERSION__": 1, "OBJECT": {"SET": {"A": {"match_tokens": [["T::ONE", 1]]}}}},
        "Predictions config file contains invalid match_tokens nested array: "
        "[OBJECT/SET/A/MATCH_TOKENS[0]] (requires all STRING elements)",
    ),
    (
        {"__VERSION__": 1, "OBJECT": {"SET": {"REMOVED": {"score": 1}}}},
        "Predictions config file is missing a required key for new entry: [OBJECT/SET/REMOVED/OPERATOR]",
    ),
    ({"__VERSION__": 1, "OBJECT": {"SET": {"A": {"added_later": True}}}}, None),
])
def test_verification_names_the_first_problem(tmp_path: Path, config: dict[str, Any], message: str | None) -> None:
    assert predict_files.verify(table(), write_config(tmp_path, "config.json", config), version=1) == message
