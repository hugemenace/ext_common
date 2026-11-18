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
import importlib.util

from types import ModuleType
from collections.abc import Iterable, Sequence

from . import host


DEBUG_FILE = "DEBUG"
DEFAULT_ORDER = 0
IMPORTED_MARK = "_imported_by_root"

# A `from . import` can list its names in brackets over several lines, so its names are read up to the closing bracket.
SIBLING_IMPORT = re.compile(
    r"^[ \t]*from[ \t]+\.(?P<module>\w*)[ \t]+import[ \t]+(?P<names>\([^)]*\)|.*)", re.MULTILINE,
)
COMMENT = re.compile(r"#.*")

_group_registerables: dict[str, tuple[ModuleType, ...]] = {}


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

    return _file_sibling_imports(module.__file__, sibling_names)


def sort_by_sibling_imports(modules: Sequence[ModuleType]) -> list[ModuleType]:
    leaves = {module.__name__.rpartition(".")[2]: module for module in modules}
    files: dict[str, str] = {}

    for name, module in leaves.items():
        assert module.__file__ is not None
        files[name] = module.__file__

    return [leaves[name] for name in _sibling_order(files)]


def reload_registerables(registerables: Sequence[ModuleType]) -> None:
    for registerable in registerables:
        importlib.reload(registerable)
        _log_registerable("Reloaded", registerable)


# Blender's Reload Scripts reloads only an extension's root module, so the root calls this for the modules in
# `common`. Modules that have not been imported yet are left out, since the next import loads them from disk.
# The root also calls this when it is first imported, when every loaded module has only just been imported.
# So the first call marks the package and reloads nothing, and only a call on a marked package reloads.
def reload_package(package_name: str) -> None:
    package = sys.modules[package_name]

    if not getattr(package, IMPORTED_MARK, False):
        setattr(package, IMPORTED_MARK, True)

        return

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


# A group's modules are loaded only after the groups before it have registered, so a module that imports
# a value by name, such as `NATIVE_AVAILABLE`, gets the value those groups set during registration.
def register_groups(groups: Sequence[ModuleType]) -> None:
    if is_debug():
        host.log("Group load order:")

        for group in groups:
            host.log(f"- ({group_order(group)}) {group.__name__}")

    loaded = set(sys.modules)
    registered: list[ModuleType] = []

    # The extension cannot work with only some of its groups loaded, so registration stops if any one fails.
    # Every group registered before it is then unregistered, and the error is raised again for Blender to report.
    for group in groups:
        try:
            importlib.reload(group)
            _register_group(group, loaded)
        except Exception:
            host.log(f"Failed to register {group.__name__}, unwinding")
            unregister_groups(registered)

            raise

        registered.append(group)


# If a group fails to unregister, the error is logged and the remaining groups are still unregistered.
def unregister_groups(groups: Sequence[ModuleType]) -> None:
    for group in reversed(groups):
        try:
            _unregister_group(group)
        except Exception:  # noqa: BLE001
            host.log(f"Failed to unregister {group.__name__}")
            traceback.print_exc()


# A group that defines `register`, such as `native`, registers itself. For any other group, the
# modules in its folder are loaded and registered here, and kept so that they can be unregistered.
def _register_group(group: ModuleType, loaded: set[str]) -> None:
    if _registers_itself(group):
        _call_hook(group, "reload")
        _call_hook(group, "register")

        return

    if is_debug():
        host.log(f"Register {group.__name__}")

    registerables = _load_registerables(group, loaded)
    register_registerables(registerables)
    _group_registerables[group.__name__] = registerables


def _unregister_group(group: ModuleType) -> None:
    if _registers_itself(group):
        _call_hook(group, "unregister")

        return

    if is_debug():
        host.log(f"Unregister {group.__name__}")

    unregister_registerables(_group_registerables.pop(group.__name__, ()))


def _registers_itself(group: ModuleType) -> bool:
    return hasattr(group, "register")


# A module that was loaded before this registration began is reloaded, so that the changes on disk are picked up
# after Reload Scripts or when the extension is enabled again. Any other module is imported, which runs it once.
def _load_registerables(group: ModuleType, loaded: set[str]) -> tuple[ModuleType, ...]:
    names = [module_info.name for module_info in pkgutil.iter_modules(group.__path__) if not module_info.ispkg]
    files = {name: _module_file(f"{group.__name__}.{name}") for name in names}
    registerables: list[ModuleType] = []

    for name in _sibling_order(files):
        module_name = f"{group.__name__}.{name}"

        if module_name in loaded and module_name in sys.modules:
            registerable = importlib.reload(sys.modules[module_name])
            _log_registerable("Reloaded", registerable)
        else:
            registerable = importlib.import_module(module_name)

        registerables.append(registerable)

    return tuple(registerables)


def _module_file(module_name: str) -> str:
    spec = importlib.util.find_spec(module_name)
    assert spec is not None and spec.origin is not None

    return spec.origin


def _file_sibling_imports(path: str, sibling_names: Iterable[str]) -> set[str]:
    with open(path, encoding="utf-8") as source:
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
def _sibling_order(files: dict[str, str]) -> list[str]:
    dependencies = {name: _file_sibling_imports(path, files) for name, path in files.items()}
    ordered: list[str] = []
    remaining = sorted(files)

    # If modules import each other in a cycle, none of them has all its siblings
    # placed, so the first remaining module in alphabetical order is placed next.
    while remaining:
        name = next((candidate for candidate in remaining if dependencies[candidate] <= set(ordered)), remaining[0])
        remaining.remove(name)
        ordered.append(name)

    return ordered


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
