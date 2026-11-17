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
import sys
import pkgutil
import importlib
import traceback

from types import ModuleType
from collections.abc import Iterable, Sequence

from . import host


DEBUG_FILE = "DEBUG"
DEFAULT_ORDER = 0

# A `from . import` can list its names in brackets over several lines, so its names are read up to the closing bracket.
SIBLING_IMPORT = re.compile(
    r"^[ \t]*from[ \t]+\.(?P<module>\w*)[ \t]+import[ \t]+(?P<names>\([^)]*\)|.*)", re.MULTILINE,
)
COMMENT = re.compile(r"#.*")


def is_debug() -> bool:
    return (host.root() / DEBUG_FILE).is_file()


def discover_groups(package_path: Iterable[str], package_name: str) -> list[ModuleType]:
    groups = [
        importlib.import_module(f".{module_info.name}", package_name)
        for module_info in pkgutil.iter_modules(package_path)
        if module_info.ispkg
    ]

    return sorted(groups, key=lambda group: (group_order(group), group.__name__))


def group_order(group: ModuleType) -> int:
    return getattr(group, "ORDER", DEFAULT_ORDER)


def discover_registerables(package_path: Iterable[str], package_name: str) -> list[ModuleType]:
    registerables = [
        importlib.import_module(f".{module_info.name}", package_name)
        for module_info in pkgutil.iter_modules(package_path)
        if not module_info.ispkg
    ]

    return sort_by_sibling_imports(registerables)


# A matching line inside a string is counted as an import too, which can only add a constraint to the order.
def sibling_imports(module: ModuleType, sibling_names: Iterable[str]) -> set[str]:
    assert module.__file__ is not None

    with open(module.__file__, encoding="utf-8") as source:
        text = source.read()

    imports: set[str] = set()

    for match in SIBLING_IMPORT.finditer(text):
        if match.group("module"):
            imports.add(match.group("module"))
            continue

        for alias in COMMENT.sub("", match.group("names")).strip("()").split(","):
            imports.update(alias.split()[:1])

    return imports & set(sibling_names)


# Each module is placed after the siblings it imports from, so that a
# reload never leaves a module with a stale reference to a sibling.
def sort_by_sibling_imports(modules: Sequence[ModuleType]) -> list[ModuleType]:
    leaves = {module.__name__.rpartition(".")[2]: module for module in modules}
    dependencies = {name: sibling_imports(module, leaves) for name, module in leaves.items()}
    ordered: list[str] = []
    remaining = sorted(leaves)

    # If modules import each other in a cycle, none of them has all its siblings
    # placed, so the first remaining module in alphabetical order is placed next.
    while remaining:
        name = next((candidate for candidate in remaining if dependencies[candidate] <= set(ordered)), remaining[0])
        remaining.remove(name)
        ordered.append(name)

    return [leaves[name] for name in ordered]


def reload_registerables(registerables: Sequence[ModuleType]) -> None:
    for registerable in registerables:
        importlib.reload(registerable)
        _log_registerable("Reloaded", registerable)


# Blender's Reload Scripts reloads only an add-on's root module, so the root calls this for the modules in
# `common`. Modules that have not been imported yet are left out, since the next import loads them from disk.
def reload_package(package_name: str) -> None:
    loaded = [module for name, module in list(sys.modules.items()) if name.rpartition(".")[0] == package_name]

    for module in sort_by_sibling_imports(loaded):
        importlib.reload(module)


# The group cannot work with only some of its modules registered, so if one fails,
# the modules registered before it are unregistered and the error is raised again.
def register_registerables(registerables: Sequence[ModuleType]) -> None:
    registered: list[ModuleType] = []

    for registerable in registerables:
        if not hasattr(registerable, "register"):
            continue

        try:
            registerable.register()
        except Exception:
            unregister_registerables(registered)

            raise

        registered.append(registerable)
        _log_registerable("Registered", registerable)


def unregister_registerables(registerables: Sequence[ModuleType]) -> None:
    for registerable in reversed(registerables):
        if not hasattr(registerable, "unregister"):
            continue

        registerable.unregister()
        _log_registerable("Unregistered", registerable)


# Each group is reloaded only after the groups before it have registered, so a module that imports
# a value by name, such as `NATIVE_AVAILABLE`, gets the value those groups set during registration.
def register_groups(groups: Sequence[ModuleType]) -> None:
    if is_debug():
        host.log("Group load order:")

        for group in groups:
            host.log(f"- ({group_order(group)}) {group.__name__}")

    registered: list[ModuleType] = []

    # The add-on cannot work with only some of its groups loaded, so registration stops if any one fails.
    # Every registered group so far is then unregistered, and the error is raised again for Blender to report.
    for group in groups:
        try:
            importlib.reload(group)
            _call_hook(group, "reload")
            _call_hook(group, "register")
        except Exception:
            host.log(f"Failed to register {group.__name__}, unwinding")
            unregister_groups(registered)

            raise

        registered.append(group)


# If a group fails to unregister, the error is logged and the remaining groups are still unregistered.
def unregister_groups(groups: Sequence[ModuleType]) -> None:
    for group in reversed(groups):
        try:
            _call_hook(group, "unregister")
        except Exception:
            host.log(f"Failed to unregister {group.__name__}")
            traceback.print_exc()


def _call_hook(group: ModuleType, hook_name: str) -> None:
    hook = getattr(group, hook_name, None)

    if hook is None:
        return

    if is_debug():
        host.log(f"{hook_name.capitalize()} {group.__name__}")

    hook()


def _log_registerable(action: str, registerable: ModuleType) -> None:
    if not is_debug():
        return

    description = registerable.__name__

    # `vars()` also includes imported classes, such as a shared base
    # class, so only the classes defined in the module are listed.
    for value in vars(registerable).values():
        if not isinstance(value, type) or value.__module__ != registerable.__name__:
            continue

        idname = getattr(value, "bl_idname", None)

        if idname:
            description += f" [{idname}]"

    host.log(f"- {action} {description}")
