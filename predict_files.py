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


import os
import copy
import json

from typing import Any, NamedTuple, cast

from . import host
from .predict_tables import OperatorEntry, OperatorTable, OperatorChanges, make_operator_entry


VALID_PARAMETER_TYPES = {"str", "int", "float", "bool", "list", "set", "tuple"}
RESERVED_KEYS = ("__VERSION__", "__NAME__")

REQUIRED_FIELDS: dict[str, type] = {
    "operator": str,
    "text": str,
    "score": int,
}

OPTIONAL_FIELDS: dict[str, type] = {
    "icon": str,
    "params": dict,
    "prediction_text": str,
    "match_tokens": list,
    "invoke": bool,
    "prediction_invoke": bool,
    "pie_menu_option": bool,
}


# Idnames and token names that an earlier version of the extension wrote, mapped to the current ones.
class Renames(NamedTuple):
    operators: dict[str, str] = {}
    tokens: dict[str, str] = {}


def _renamed_match_tokens(match_tokens: list[Any], tokens: dict[str, str]) -> list[Any]:
    return [
        tokens.get(entry, entry) if isinstance(entry, str) else [tokens.get(token, token) for token in entry]
        for entry in match_tokens
    ]


# A listed file is a path, as earlier versions wrote it, or an object with the path and whether it is enabled.
def listed_files(preferences_path: str) -> list[str]:
    if not os.path.exists(preferences_path):
        return []

    try:
        with open(preferences_path, "r") as file:
            preferences = json.load(file) or {}
            raw = preferences.get("filepaths", [])
    except json.JSONDecodeError:
        host.log(f"Preferences file is malformed and cannot be decoded: {preferences_path}")

        return []

    filepaths: list[str] = []
    for entry in raw:
        if isinstance(entry, str):
            filepaths.append(entry)
        elif isinstance(entry, dict) and entry.get("enabled", True):
            filepath = entry.get("filepath", "")
            if filepath:
                filepaths.append(filepath)

    return filepaths


# JSON has no sets or tuples, so each parameter is written with the name of its type, and read back as that type.
def _serialized(value: Any) -> tuple[Any, str]:
    safe_value = list(value) if isinstance(value, (set, tuple)) else value

    return safe_value, type(value).__name__


def _deserialized(value: list[Any]) -> Any:
    serialized_value, value_type = value

    if value_type == "set":
        return set(serialized_value)

    if value_type == "tuple":
        return tuple(serialized_value)

    return serialized_value


def write(base_operators: OperatorTable, filepath: str, version: int = 1) -> None:
    config_dict: dict[str, Any] = {"__VERSION__": version}

    for mode, operator_sets in base_operators.items():
        config_dict[mode] = {}
        for operator_set, operators in operator_sets.items():
            config_dict[mode][operator_set] = {}
            for operator_id, operator_data in operators.items():
                if operator_data is None:
                    continue

                serializable_params: dict[str, Any] = {}
                for key, value in operator_data.get("params", {}).items():
                    if isinstance(value, dict):
                        nested: dict[str, Any] = value
                        serializable_params[key] = {name: _serialized(item) for name, item in nested.items()}
                    else:
                        serializable_params[key] = _serialized(value)
                config_dict[mode][operator_set][operator_id] = {**operator_data, "params": serializable_params}

    with open(filepath, "w") as file:
        json.dump(config_dict, file, indent=2)


# A new entry takes the same defaults as the built-in entries for each field the file leaves out.
def _new_entry(operator_data: dict[str, Any]) -> OperatorEntry:
    entry = make_operator_entry(operator_data["operator"], operator_data["text"], "NONE", operator_data["score"])
    entry.update(cast(OperatorChanges, operator_data))

    return entry


def merge(operators: OperatorTable, user_config: dict[str, Any], renames: Renames = Renames()) -> None:
    for mode, operator_sets in user_config.items():
        if mode in RESERVED_KEYS:
            continue
        if mode not in operators:
            operators[mode] = {}
        for operator_set, file_entries in operator_sets.items():
            if operator_set not in operators[mode]:
                operators[mode][operator_set] = {}
            for operator_id, operator_data in file_entries.items():
                if operator_data is None:
                    continue
                if operator_data.get("operator") in renames.operators:
                    operator_data["operator"] = renames.operators[operator_data["operator"]]
                if "match_tokens" in operator_data:
                    operator_data["match_tokens"] = _renamed_match_tokens(operator_data["match_tokens"], renames.tokens)
                entry = operators[mode][operator_set].get(operator_id)
                if entry is None:
                    operators[mode][operator_set][operator_id] = _new_entry(operator_data)
                else:
                    entry.update(operator_data)


# Each file listed in the preferences file changes or adds to a copy of the table, in the order listed. A file that
# is missing, malformed or fails verification is skipped, so one bad file never stops the others from loading.
def load(
    base_operators: OperatorTable,
    preferences_path: str,
    version: int,
    renames: Renames = Renames(),
) -> OperatorTable:
    operators = copy.deepcopy(base_operators)

    for filepath in listed_files(preferences_path):
        user_config: dict[str, Any] = {}
        if not os.path.exists(filepath):
            host.log(f"Predictions config file does not exist on disk: {filepath}")
            continue
        try:
            with open(filepath, "r") as file:
                user_config = json.load(file) or {}
        except json.JSONDecodeError:
            host.log(f"Predictions config file is malformed and cannot be decoded: {filepath}")
            continue

        verification_result = verify(operators, filepath=filepath, version=version)
        if verification_result is not None:
            host.log(
                f"Predictions config file failed verification and will be skipped: {filepath} - {verification_result}",
            )
            continue

        for mode, operator_sets in user_config.items():
            if mode in RESERVED_KEYS:
                continue
            for file_entries in operator_sets.values():
                for operator_data in file_entries.values():
                    # If an entry in the file has no `params`, the entry in the table keeps its current settings.
                    if operator_data is None or "params" not in operator_data:
                        continue
                    deserialized_params: dict[str, Any] = {}
                    for key, value in operator_data.get("params", {}).items():
                        if isinstance(value, dict):
                            nested: dict[str, Any] = value
                            deserialized_params[key] = {name: _deserialized(item) for name, item in nested.items()}
                        else:
                            deserialized_params[key] = _deserialized(value)
                    operator_data["params"] = deserialized_params

        merge(operators, user_config, renames)

    return operators


def _verify_parameter(where: str, parameter_value: Any, prefix: str) -> str | None:
    if not isinstance(parameter_value, list):
        return f"Predictions config file contains an invalid {prefix}param value type: [{where}] (requires ARRAY)"

    if len(parameter_value) != 2:
        return f"Predictions config file contains an invalid {prefix}param value length: [{where}] (requires length 2)"

    _, value_type = parameter_value
    if not isinstance(value_type, str):
        return f"Predictions config file contains an invalid {prefix}param type descriptor: [{where}] (requires STRING)"

    if value_type not in VALID_PARAMETER_TYPES:
        return f"Predictions config file contains an unknown {prefix}param type: [{where}] (type: {value_type})"

    return None


def _verify_entry(
    mode_config: dict[str, Any], where: str, operator_set: str, operator_id: str, data: Any,
) -> str | None:
    if data is None:
        return f"Predictions config file contains a null operator: [{where}]"

    if not isinstance(data, dict):
        return f"Predictions config file contains an invalid operator data type: [{where}] (requires OBJECT)"

    operator_data: dict[Any, Any] = data
    # A variant that the running version of Blender does not have is
    # `None` in the table, so the file has to give the whole entry.
    is_new_entry = mode_config.get(operator_set, {}).get(operator_id) is None

    if is_new_entry:
        for field in REQUIRED_FIELDS:
            if field not in operator_data:
                return (
                    f"Predictions config file is missing a required key for new entry: [{where}/{field.upper()}]"
                )

    # An unknown field is allowed, so that a file written by a later version still loads.
    for field, value in operator_data.items():
        expected_type = REQUIRED_FIELDS.get(field) or OPTIONAL_FIELDS.get(field)
        if expected_type is not None and not isinstance(value, expected_type):
            return (
                f"Predictions config file contains an invalid key type: [{where}/{str(field).upper()}] "
                f"(requires {expected_type.__name__.upper()})"
            )

    parameters: dict[Any, Any] = operator_data.get("params", {})
    for parameter_key, parameter_value in parameters.items():
        parameter_where = f"{where}/PARAMS/{parameter_key}"

        if not isinstance(parameter_key, str):
            return (
                f"Predictions config file contains an invalid param key type: [{parameter_where}] (requires STRING)"
            )

        if isinstance(parameter_value, dict):
            nested: dict[Any, Any] = parameter_value
            for nested_key, nested_value in nested.items():
                nested_where = f"{parameter_where}/{nested_key}"

                if not isinstance(nested_key, str):
                    return (
                        "Predictions config file contains an invalid sub-param key type: "
                        f"[{nested_where}] (requires STRING)"
                    )

                problem = _verify_parameter(nested_where, nested_value, "sub-")
                if problem is not None:
                    return problem
            continue

        if not isinstance(parameter_value, list):
            return (
                "Predictions config file contains an invalid param value type: "
                f"[{parameter_where}] (requires ARRAY or OBJECT)"
            )

        problem = _verify_parameter(parameter_where, parameter_value, "")
        if problem is not None:
            return problem

    match_tokens: list[Any] = operator_data.get("match_tokens", [])
    for index, token in enumerate(match_tokens):
        if isinstance(token, str):
            continue
        if isinstance(token, list):
            parts: list[Any] = token
            if not all(isinstance(part, str) for part in parts):
                return (
                    "Predictions config file contains invalid match_tokens nested array: "
                    f"[{where}/MATCH_TOKENS[{index}]] (requires all STRING elements)"
                )
        else:
            return (
                "Predictions config file contains invalid match_tokens element type: "
                f"[{where}/MATCH_TOKENS[{index}]] (requires STRING or ARRAY)"
            )

    return None


# The first problem found is returned, as a message that names where it is in the file.
def verify(base_operators: OperatorTable, filepath: str, version: int | None = None) -> str | None:
    user_config: Any = {}

    host.log(f"Verifying predictions config file: {filepath}")

    try:
        with open(filepath, "r") as file:
            user_config = json.load(file) or {}
    except json.JSONDecodeError:
        return "Predictions config file is malformed and cannot be decoded"
    except FileNotFoundError:
        return "Predictions config file not found"
    except (OSError, ValueError) as error:
        return f"Error reading predictions config file: {str(error)}"

    if not isinstance(user_config, dict):
        return "Predictions config file does not contain a root JSON object"

    config: dict[Any, Any] = user_config

    if "__VERSION__" not in config:
        return "Predictions config file is missing the required __VERSION__ key"

    if version is not None and config.get("__VERSION__") != version:
        return f"Predictions config file version mismatch: expected [{version}], got [{config.get('__VERSION__')}]"

    for mode, operator_sets in config.items():
        if mode in RESERVED_KEYS:
            continue

        if not isinstance(mode, str):
            return f"Predictions config file contains an invalid mode type: [{mode}] (requires STRING)"

        mode_config = base_operators.get(mode, None)
        if mode_config is None:
            return f"Predictions config file contains an invalid mode: [{mode}]"

        if not isinstance(operator_sets, dict):
            return f"Predictions config file contains invalid op_sets type for mode [{mode}] (requires OBJECT)"

        sets: dict[Any, Any] = operator_sets
        for operator_set, operators in sets.items():
            if not isinstance(operator_set, str):
                return (
                    "Predictions config file contains an invalid op_set type: "
                    f"[{mode}/{operator_set}] (requires STRING)"
                )

            if not isinstance(operators, dict):
                return (
                    f"Predictions config file contains invalid ops type for [{mode}/{operator_set}] (requires OBJECT)"
                )

            operator_entries: dict[Any, Any] = operators
            for operator_id, operator_data in operator_entries.items():
                if not isinstance(operator_id, str):
                    return (
                        "Predictions config file contains an invalid operator ID type: "
                        f"[{mode}/{operator_set}/{operator_id}] (requires STRING)"
                    )

                where = f"{mode}/{operator_set}/{operator_id}"
                problem = _verify_entry(mode_config, where, operator_set, operator_id, operator_data)
                if problem is not None:
                    return problem

    return None
