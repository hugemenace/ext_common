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


import re

from pathlib import Path

from .. import predict_tokens
from ..predict_tokens import GLOBAL, TokenBase


ROOT = Path(__file__).resolve().parents[1]
RUST_SOURCE = ROOT / "crate" / "src"
RUST_TOKENS = RUST_SOURCE / "predict" / "tokens.rs"

TOKEN_LITERAL = re.compile(r'"([A-Z_]+::[A-Z0-9_]+)"')

FAMILIES = [
    value
    for value in vars(predict_tokens).values()
    if isinstance(value, type) and issubclass(value, TokenBase) and value is not TokenBase
]
DEFINED = [token_name for token_family in FAMILIES for token_name in token_family.get_tokens()]


def rust_literals() -> set[str]:
    return {
        literal for path in RUST_SOURCE.rglob("*.rs") for literal in TOKEN_LITERAL.findall(path.read_text("utf-8"))
    }


def test_each_token_is_named_after_its_family_and_attribute() -> None:
    for token_family in FAMILIES:
        for name, value in vars(token_family).items():
            if isinstance(value, str) and not name.startswith("_"):
                assert value == f"{token_family.__name__}::{name}"


def test_each_token_is_defined_once() -> None:
    assert len(DEFINED) == len(set(DEFINED))


def test_every_token_the_analyzers_produce_is_defined() -> None:
    assert rust_literals() <= set(DEFINED)


# The engine adds the `GLOBAL` tokens itself, and the analyzers produce every other token.
def test_every_defined_token_is_produced() -> None:
    assert set(DEFINED) - set(GLOBAL.get_tokens()) <= rust_literals()


def test_each_rust_token_is_named_after_its_family_and_name() -> None:
    constants = re.findall(r'pub const (\w+): &str = "(\w+)::(\w+)";', RUST_TOKENS.read_text("utf-8"))

    assert constants
    for constant, token_family, name in constants:
        assert constant == f"{token_family}_{name}"
