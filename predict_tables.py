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


import copy

from typing import Any, TypedDict, cast
from collections.abc import Iterable, Sequence

from .host import Icon
from .predict_tokens import family


TokenMatch = str | list[str] | tuple[str, ...]

VERSION_PARTS = 3
LATEST_PART = 999

MENU_OPERATOR = "wm.call_menu"


class OperatorEntry(TypedDict):
    operator: str
    text: str
    icon: Icon
    score: int
    params: dict[str, Any]
    prediction_text: str
    match_tokens: list[TokenMatch]
    invoke: bool
    prediction_invoke: bool
    pie_menu_option: bool


class OperatorChanges(TypedDict, total=False):
    operator: str
    text: str
    icon: Icon
    score: int
    params: dict[str, Any]
    prediction_text: str
    match_tokens: list[TokenMatch]
    invoke: bool
    prediction_invoke: bool
    pie_menu_option: bool


# Entries are grouped by operator set, then by variant. `None` removes an entry that a version does not have.
ModeOperators = dict[str, dict[str, OperatorEntry | None]]
OperatorTable = dict[str, ModeOperators]

ModePatch = dict[str, dict[str, OperatorChanges | OperatorEntry | None]]

PatchVersion = int | tuple[int, ...]
Patches = dict[PatchVersion, dict[str, ModePatch]]


class Prediction(OperatorEntry):
    group: int


def make_operator_entry(
    operator_name: str,
    text: str,
    icon: Icon,
    score: int,
    params: dict[str, Any] | None = None,
    prediction_text: str | None = None,
    match_tokens: list[TokenMatch] | None = None,
    invoke: bool = False,
    prediction_invoke: bool = False,
    pie_menu_option: bool = True,
) -> OperatorEntry:
    return {
        "operator": operator_name,
        "text": text,
        "icon": icon,
        "score": score,
        "params": params if params is not None else {},
        "prediction_text": prediction_text if prediction_text is not None else text,
        "match_tokens": match_tokens if match_tokens is not None else [],
        "invoke": invoke,
        "prediction_invoke": prediction_invoke,
        "pie_menu_option": pie_menu_option,
    }


# A table is written for `base_version`. A patch for an earlier version applies to every version before it, and one
# for a later version to every version after it, so each change is patched once, at the version nearest to the base.
def apply_patches(
    base_operators: OperatorTable,
    patches: Patches,
    base_version: tuple[int, ...],
    running_version: tuple[int, ...],
) -> OperatorTable:
    below: list[tuple[int, ...]] = []
    above: list[tuple[int, ...]] = []

    for key in patches:
        version = key if isinstance(key, tuple) else (key,)

        if version < base_version and running_version[:len(version)] <= version:
            below.append(version)
        elif version > base_version and running_version[:len(version)] >= version:
            above.append(version)

    # The patches are applied from the base version outwards, so the patch nearest to the running version is applied
    # last. A patch for a shorter version such as `(4,)` covers every release in it, so it sorts as the latest of them.
    below.sort(key=lambda version: version + (LATEST_PART,) * (VERSION_PARTS - len(version)), reverse=True)
    above.sort()

    for version in below + above:
        key = version if version in patches else version[0]

        for mode, operator_sets in patches[key].items():
            for operator_set, operators in operator_sets.items():
                for operator_id, changes in operators.items():
                    if mode not in base_operators:
                        continue
                    if operator_set not in base_operators[mode]:
                        continue
                    if operator_id not in base_operators[mode][operator_set]:
                        # A patch for a later version can add an operator that is
                        # new in that version, so the patch holds the whole entry.
                        if version > base_version and changes is not None:
                            base_operators[mode][operator_set][operator_id] = cast(OperatorEntry, changes)
                        continue
                    entry = base_operators[mode][operator_set][operator_id]
                    if entry is None:
                        continue

                    if changes is not None:
                        entry.update(changes)
                    else:
                        base_operators[mode][operator_set][operator_id] = None

    return base_operators


def entries(mode_operators: ModeOperators) -> Iterable[OperatorEntry]:
    for operator_set in mode_operators.values():
        for entry in operator_set.values():
            if entry is not None:
                yield entry


def matches(match: TokenMatch, token_set: set[str]) -> bool:
    if isinstance(match, str):
        return match in token_set

    return all(token_name in token_set for token_name in match)


# An entry that more than one group holds is only matched once.
def matching_entries(groups: Sequence[ModeOperators], tokens: Iterable[str]) -> list[OperatorEntry]:
    token_set = set(tokens)
    matched: list[OperatorEntry] = []
    seen: set[int] = set()

    for mode_operators in groups:
        for entry in entries(mode_operators):
            if id(entry) in seen:
                continue
            if any(matches(match, token_set) for match in entry["match_tokens"]):
                matched.append(entry)
                seen.add(id(entry))

    return matched


def referenced_families(groups: Sequence[ModeOperators]) -> set[str]:
    families: set[str] = set()

    for mode_operators in groups:
        for entry in entries(mode_operators):
            for match in entry["match_tokens"]:
                families.update(family(token_name) for token_name in ([match] if isinstance(match, str) else match))

    return families


def _sort_key(prediction: Prediction) -> tuple[int, str, str]:
    return -prediction["score"], prediction["operator"], prediction["prediction_text"]


def _grouped_sort_key(prediction: Prediction) -> tuple[int, int, str, str]:
    return prediction["group"], -prediction["score"], prediction["operator"], prediction["prediction_text"]


# Each prediction is a copy, so drawing it cannot change the table. Grouping sorts the operators before the menus.
def menu_predictions(groups: Sequence[ModeOperators], tokens: Iterable[str], grouped: bool) -> list[Prediction]:
    predictions: list[Prediction] = [
        {
            **copy.deepcopy(entry),
            "prediction_text": entry.get("prediction_text", entry["text"]),
            "group": 1 if entry["operator"] == MENU_OPERATOR else 0,
        }
        for entry in matching_entries(groups, tokens)
    ]

    return sorted(predictions, key=_grouped_sort_key if grouped else _sort_key)


# A list drawn inside a layout, such as a pie slot, cannot open a menu, so menus are left out.
def inline_predictions(
    groups: Sequence[ModeOperators],
    tokens: Iterable[str],
    limit: int | None = None,
) -> list[OperatorEntry]:
    predictions = [
        copy.deepcopy(entry) for entry in matching_entries(groups, tokens) if entry["operator"] != MENU_OPERATOR
    ]
    predictions.sort(key=lambda entry: (-entry["score"], entry.get("prediction_text", entry["text"])))

    return predictions if limit is None else predictions[:limit]
