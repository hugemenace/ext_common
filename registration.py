#  ██████╗ ██████╗ ███╗   ███╗███╗   ███╗ ██████╗ ███╗   ██╗
# ██╔════╝██╔═══██╗████╗ ████║████╗ ████║██╔═══██╗████╗  ██║
# ██║     ██║   ██║██╔████╔██║██╔████╔██║██║   ██║██╔██╗ ██║
# ██║     ██║   ██║██║╚██╔╝██║██║╚██╔╝██║██║   ██║██║╚██╗██║
# ╚██████╗╚██████╔╝██║ ╚═╝ ██║██║ ╚═╝ ██║╚██████╔╝██║ ╚████║
#  ╚═════╝ ╚═════╝ ╚═╝     ╚═╝╚═╝     ╚═╝ ╚═════╝ ╚═╝  ╚═══╝
# Extension Common: Shared runtime code for Huge Menace's Blender extensions
# Copyright (C) 2026 Tristan S. & Ian J. (Huge Menace)
# ~~~


import ast
import pkgutil
import importlib
import traceback

from types import ModuleType
from collections.abc import Iterable, Sequence

from . import host


DEBUG_FILE = "DEBUG"
DEFAULT_ORDER = 0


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


# Every loose module in a group is discovered rather than listed by hand, so no list can fall out of date. Each one
# comes back after the siblings it imports from, so a reload never leaves it holding a stale binding.
def discover_registerables(package_path: Iterable[str], package_name: str) -> list[ModuleType]:
    registerables = [
        importlib.import_module(f".{module_info.name}", package_name)
        for module_info in pkgutil.iter_modules(package_path)
        if not module_info.ispkg
    ]

    return sort_by_sibling_imports(registerables)


def sibling_imports(module: ModuleType, sibling_names: Iterable[str]) -> set[str]:
    assert module.__file__ is not None

    with open(module.__file__, encoding="utf-8") as source:
        tree = ast.parse(source.read())

    siblings = set(sibling_names)
    imports: set[str] = set()

    for node in ast.walk(tree):
        if not isinstance(node, ast.ImportFrom) or node.level != 1:
            continue

        if node.module in siblings:
            imports.add(node.module)
        elif node.module is None:
            imports.update(alias.name for alias in node.names if alias.name in siblings)

    return imports


def sort_by_sibling_imports(modules: Sequence[ModuleType]) -> list[ModuleType]:
    leaves = {module.__name__.rpartition(".")[2]: module for module in modules}
    dependencies = {name: sibling_imports(module, leaves) for name, module in leaves.items()}
    ordered: list[str] = []
    remaining = sorted(leaves)

    # An import cycle has no module whose siblings are all placed, so it falls back to alphabetical order.
    while remaining:
        name = next((candidate for candidate in remaining if dependencies[candidate] <= set(ordered)), remaining[0])
        remaining.remove(name)
        ordered.append(name)

    return [leaves[name] for name in ordered]


def reload_registerables(registerables: Sequence[ModuleType]) -> None:
    for registerable in registerables:
        importlib.reload(registerable)
        _log_registerable("Reloaded", registerable)


def register_registerables(registerables: Sequence[ModuleType]) -> None:
    for registerable in registerables:
        if not hasattr(registerable, "register"):
            continue

        registerable.register()
        _log_registerable("Registered", registerable)


def unregister_registerables(registerables: Sequence[ModuleType]) -> None:
    for registerable in reversed(registerables):
        if not hasattr(registerable, "unregister"):
            continue

        registerable.unregister()
        _log_registerable("Unregistered", registerable)


# Each group is reloaded only once the groups before it have registered, so a module that imports a value by name,
# such as NATIVE_AVAILABLE, sees what those groups set rather than what they held at import.
def register_groups(groups: Sequence[ModuleType]) -> None:
    if is_debug():
        _log("Group load order:")

        for group in groups:
            _log(f"- ({group_order(group)}) {group.__name__}")

    registered: list[ModuleType] = []

    # The add-on only works as a whole, so a group that fails stops registration. Everything registered before it is
    # unwound, and the error is raised again for Blender to report.
    for group in groups:
        try:
            importlib.reload(group)
            _call_hook(group, "reload")
            _call_hook(group, "register")
        except Exception:
            _log(f"Failed to register {group.__name__}, unwinding")
            unregister_groups(registered)

            raise

        registered.append(group)


# Teardown never stops part way: a group that fails is logged and skipped, so every other group still comes down.
def unregister_groups(groups: Sequence[ModuleType]) -> None:
    for group in reversed(groups):
        try:
            _call_hook(group, "unregister")
        except Exception:
            _log(f"Failed to unregister {group.__name__}")
            traceback.print_exc()


def _call_hook(group: ModuleType, hook_name: str) -> None:
    hook = getattr(group, hook_name, None)

    if hook is None:
        return

    if is_debug():
        _log(f"{hook_name.capitalize()} {group.__name__}")

    hook()


def _log_registerable(action: str, registerable: ModuleType) -> None:
    if not is_debug():
        return

    description = registerable.__name__

    # Imported classes, such as a shared base, show up in vars() too, so only classes defined here are listed.
    for value in vars(registerable).values():
        if not isinstance(value, type) or value.__module__ != registerable.__name__:
            continue

        idname = getattr(value, "bl_idname", None)

        if idname:
            description += f" [{idname}]"

    _log(f"- {action} {description}")


def _log(message: str) -> None:
    print(f"[{host.extension_id()}] {message}")
