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


import ast
import inspect

from typing import Any
from pathlib import Path

from .predict_shared import TEST_MODULE
from ..tooling.lib.native import load_binary


STUBS = Path(__file__).resolve().parents[1] / "predict_analysers.py"

native = load_binary(TEST_MODULE)


def _stub_block() -> list[ast.stmt]:
    tree = ast.parse(STUBS.read_text(encoding="utf-8"))

    for statement in tree.body:
        if isinstance(statement, ast.If) and isinstance(statement.test, ast.Name):
            if statement.test.id == "TYPE_CHECKING":
                return statement.body

    raise AssertionError("`predict_analysers.py` has no `if TYPE_CHECKING:` block")


def _declared_names(body: list[ast.stmt]) -> set[str]:
    names: set[str] = set()

    for statement in body:
        if isinstance(statement, (ast.FunctionDef, ast.ClassDef)):
            names.add(statement.name)
        elif isinstance(statement, ast.AnnAssign) and isinstance(statement.target, ast.Name):
            names.add(statement.target.id)

    return {name for name in names if not name.startswith("_")}


def _stub_classes() -> dict[str, ast.ClassDef]:
    return {statement.name: statement for statement in _stub_block() if isinstance(statement, ast.ClassDef)}


def _stub_functions(body: list[ast.stmt]) -> dict[str, ast.FunctionDef]:
    return {statement.name: statement for statement in body if isinstance(statement, ast.FunctionDef)}


def _stubbed_parameters(function: ast.FunctionDef, method: bool) -> list[str]:
    arguments = function.args.posonlyargs + function.args.args + function.args.kwonlyargs
    names = [argument.arg for argument in arguments]

    return names[1:] if method and names[:1] == ["self"] else names


def _parameters(function: Any) -> list[str]:
    return [name for name in inspect.signature(function).parameters if name != "self"]


# The test module only registers the analysers, so its exports are exactly what `register` adds to a native module.
def test_the_stubs_declare_every_export_and_nothing_else() -> None:
    exported = {name for name in dir(native) if not name.startswith("_")}

    assert _declared_names(_stub_block()) == exported


def test_the_stubs_declare_every_member_of_each_class() -> None:
    for name, stub in _stub_classes().items():
        members = {member for member in dir(getattr(native, name)) if not member.startswith("_")}

        assert _declared_names(stub.body) == members, name


def test_the_stubs_give_each_function_its_parameters_in_order() -> None:
    for name, stub in _stub_functions(_stub_block()).items():
        assert _stubbed_parameters(stub, method=False) == _parameters(getattr(native, name)), name


# If a stub has no `__init__`, the class must take no constructor parameters.
def test_the_stubs_give_each_constructor_its_parameters_in_order() -> None:
    for name, stub in _stub_classes().items():
        constructor = _stub_functions(stub.body).get("__init__")
        stubbed = _stubbed_parameters(constructor, method=True) if constructor else []

        assert stubbed == _parameters(getattr(native, name)), name


def test_the_stubs_give_each_method_its_parameters_in_order() -> None:
    for class_name, stub in _stub_classes().items():
        for name, method in _stub_functions(stub.body).items():
            if name == "__init__":
                continue

            function = getattr(getattr(native, class_name), name)

            assert _stubbed_parameters(method, method=True) == _parameters(function), f"{class_name}.{name}"
