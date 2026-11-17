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
import platform
import importlib.util

from typing import Any
from pathlib import Path
from types import ModuleType

from . import host


# The keys are `sys.platform` and the lower-case `platform.machine()`. The values are
# Blender's platform names, which the binaries, `ext.toml`, CI and the manifests also use.
PLATFORMS = {
    ("linux", "x86_64"): "linux-x64",
    ("darwin", "arm64"): "macos-arm64",
    ("darwin", "x86_64"): "macos-x64",
    ("win32", "amd64"): "windows-x64",
    ("win32", "arm64"): "windows-arm64",
}

MODULE_NAME = "_native"


def current_platform() -> str:
    key = (sys.platform, platform.machine().lower())

    if key not in PLATFORMS:
        raise ImportError(f"{sys.platform} on {platform.machine()} isn't a platform Blender extensions support")

    return PLATFORMS[key]


def binary_path(directory: Path) -> Path:
    extension = ".pyd" if sys.platform == "win32" else ".so"

    return directory / f"{MODULE_NAME}-{current_platform()}{extension}"


def load(directory: Path, package_name: str) -> ModuleType:
    path = binary_path(directory)

    if not path.is_file():
        raise ImportError(f"Native module not found: {path}")

    # The spec must use the name that the module was compiled with, so that Python can find its init function.
    spec = importlib.util.spec_from_file_location(MODULE_NAME, path)

    if spec is None or spec.loader is None:
        raise ImportError(f"Native module couldn't be loaded: {path}")

    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    # Blender's extension policy forbids adding top-level modules,
    # so the module is registered under the package that loaded it.
    sys.modules.pop(MODULE_NAME, None)
    sys.modules[f"{package_name}.{MODULE_NAME}"] = module

    return module


def exports(module: ModuleType) -> dict[str, Any]:
    names: list[str] = getattr(module, "__all__", [name for name in vars(module) if not name.startswith("_")])

    return {name: getattr(module, name) for name in names}


# The extension's native package passes its `globals()`, so the binary's exports become attributes
# of that package. The typed stubs under `TYPE_CHECKING` in the package describe those exports.
def load_into(namespace: dict[str, Any]) -> bool:
    try:
        module = load(Path(namespace["__file__"]).parent, namespace["__name__"])
    except ImportError as error:
        host.log(str(error))

        return False

    namespace.update(exports(module))

    return True
