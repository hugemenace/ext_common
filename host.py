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

from pathlib import Path
from dataclasses import dataclass
from typing import TYPE_CHECKING, NamedTuple, TypedDict


# Blender's icons only exist as a literal type in the stubs, so at runtime an icon is a plain string.
if TYPE_CHECKING:
    from bpy.stub_internal.rna_enums import IconItems

    Icon = IconItems
else:
    Icon = str

# Extensions load as `bl_ext.<repository>.<id>`, so the add-on's package is the first three
# parts of any module path inside it, however deeply this copy is nested in the add-on.
EXTENSION_ROOT = "bl_ext"
EXTENSION_PACKAGE_DEPTH = 3


class Metadata(TypedDict):
    version: tuple[int, int, int]
    hash: str | None
    rev: int | None
    formal_release: bool


class Link(NamedTuple):
    label: str
    icon: Icon
    url: str


@dataclass(frozen=True)
class Host:
    name: str
    metadata: Metadata
    support_url: str
    links: tuple[Link, ...] = ()


def package_of(module_name: str) -> str:
    parts = module_name.split(".")

    if parts[0] != EXTENSION_ROOT or len(parts) < EXTENSION_PACKAGE_DEPTH:
        raise RuntimeError(f"{module_name} isn't inside an extension")

    return ".".join(parts[:EXTENSION_PACKAGE_DEPTH])


def package() -> str:
    return package_of(__name__)


def extension_id() -> str:
    return package().rpartition(".")[2]


def root() -> Path:
    module = sys.modules[package()]
    assert module.__file__ is not None

    return Path(module.__file__).parent


def log(message: str) -> None:
    print(f"[{extension_id()}] {message}")
