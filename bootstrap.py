#  ██████╗ ██████╗ ███╗   ███╗███╗   ███╗ ██████╗ ███╗   ██╗
# ██╔════╝██╔═══██╗████╗ ████║████╗ ████║██╔═══██╗████╗  ██║
# ██║     ██║   ██║██╔████╔██║██╔████╔██║██║   ██║██╔██╗ ██║
# ██║     ██║   ██║██║╚██╔╝██║██║╚██╔╝██║██║   ██║██║╚██╗██║
# ╚██████╗╚██████╔╝██║ ╚═╝ ██║██║ ╚═╝ ██║╚██████╔╝██║ ╚████║
#  ╚═════╝ ╚═════╝ ╚═╝     ╚═╝╚═╝     ╚═╝ ╚═════╝ ╚═╝  ╚═══╝
# Extension Common: Shared runtime code for Huge Menace's Blender extensions
# Copyright (C) 2026 Tristan S. & Ian J. (Huge Menace)
# ~~~


import os
import bpy
import json

from typing import Any
from pathlib import Path
from types import ModuleType
from bpy.types import Context, UIPopupMenu

from . import registration
from .host import Host, Metadata, log, extension_id


NATIVE_GROUP = "native"
PREFERENCES_GROUP = "preferences"
POSTLOAD_GROUP = "postload"

FILE_SUFFIX = "_version.json"
VERSION_KEY = "version"
HASH_KEY = "hash"
PROCESS_KEY = "process"

# The popup is opened from a timer so that Blender has finished enabling the add-on first.
POPUP_DELAY = 0.1

_registered: list[ModuleType] = []
_restart_pending = False
_reload_pending = False


def version_string(metadata: Metadata) -> str:
    version = ".".join(str(part) for part in metadata["version"])

    if metadata["rev"] is None:
        return version

    return f"{version}-rev{metadata['rev']}"


def versioned_title(host: Host, prefix: str) -> str:
    return f"{prefix} · {host.name} v{version_string(host.metadata)}"


def restart_pending() -> bool:
    return _restart_pending


# A setting that only takes effect when the add-on registers calls
# this to request a reload. The next `register` clears the request.
def request_reload() -> None:
    global _reload_pending

    _reload_pending = True


def reload_pending() -> bool:
    return _reload_pending


def register(host: Host, modules: ModuleType) -> None:
    global _restart_pending, _reload_pending

    _reload_pending = False
    groups = registration.discover_groups(modules.__path__, modules.__name__)
    _restart_pending = any(_name(group) == NATIVE_GROUP for group in groups) and _needs_restart(host.metadata)

    if _restart_pending:
        groups = _restart_groups(groups)
        _ask_for_restart(host)

    registration.register_groups(groups)
    _registered[:] = groups


def unregister() -> None:
    registration.unregister_groups(_registered)
    _registered.clear()


def _name(group: ModuleType) -> str:
    return group.__name__.rpartition(".")[2]


def _path() -> Path:
    return Path(bpy.utils.user_resource("CONFIG", create=True)) / f"{extension_id()}{FILE_SUFFIX}"


# A native module stays loaded until Blender quits, so a different version of the
# add-on cannot load its own native module until Blender restarts. The file records the
# version that last registered all of its groups, and the process it registered in.
def _needs_restart(metadata: Metadata) -> bool:
    path = _path()
    recorded = _read(path)
    current = {VERSION_KEY: version_string(metadata), HASH_KEY: metadata["hash"]}

    if recorded.get(PROCESS_KEY) == os.getpid() and any(recorded.get(key) != value for key, value in current.items()):
        return True

    _write(path, {**current, PROCESS_KEY: os.getpid()})

    return False


# Until Blender restarts, only the groups up to `preferences` are registered, plus `postload` so that the user's changes
# to the add-on's keymaps are not lost. The native group is left out, because loading it is what needs the restart.
def _restart_groups(groups: list[ModuleType]) -> list[ModuleType]:
    names = [_name(group) for group in groups]
    end = names.index(PREFERENCES_GROUP) + 1 if PREFERENCES_GROUP in names else 0

    return [
        group for index, group in enumerate(groups)
        if (index < end and names[index] != NATIVE_GROUP) or names[index] == POSTLOAD_GROUP
    ]


def _ask_for_restart(host: Host) -> None:
    log(f"Restart Blender to finish loading {version_string(host.metadata)}")

    # Background Blender has no window for a popup, and opening one there crashes Blender.
    if bpy.app.background:
        return

    def draw(menu: UIPopupMenu, context: Context) -> None:
        layout = menu.layout
        assert layout is not None
        layout.label(text="A new version was installed")
        layout.label(text="Restart Blender to finish loading it")
        layout.separator()
        layout.operator("wm.quit_blender", text="Quit Blender", icon="QUIT")

    def show() -> None:
        window_manager = bpy.context.window_manager

        if window_manager is not None:
            window_manager.popup_menu(draw, title=host.name, icon="ERROR")

    bpy.app.timers.register(show, first_interval=POPUP_DELAY)


def _read(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as error:
        log(f"Couldn't read {path}: {error}")

        return {}

    return data if isinstance(data, dict) else {}


def _write(path: Path, data: dict[str, Any]) -> None:
    try:
        path.write_text(json.dumps(data), encoding="utf-8")
    except OSError as error:
        log(f"Couldn't save {path}: {error}")
