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


from __future__ import annotations

from collections.abc import Hashable
from typing import TYPE_CHECKING, Any, TypedDict

if TYPE_CHECKING:
    from bpy.types import Scene, Object, Depsgraph


# The types of the data-blocks whose changes can change each mode's tokens. They are named rather
# than imported, because `bpy` cannot be imported outside Blender, where this module is also tested.
RELEVANT_TYPES = {
    "OBJECT": ("Object", "Scene"),
    "EDIT_MESH": ("Mesh",),
    "EDIT_CURVE": ("Curve",),
    "EDIT_ARMATURE": ("Armature",),
    "EDIT_LATTICE": ("Lattice",),
    "POSE": ("Armature",),
}


class CacheEntry(TypedDict):
    tokens: list[str]
    stale: bool
    object: Object | None
    marker: int | None


# Each predictor's tokens are kept for each mode, so a menu that needs only some predictors runs only those.
_cache: dict[tuple[str, Hashable], CacheEntry] = {}


# If no object is given, the entry's object is not compared, so a mode with no context object keeps its tokens.
def is_stale(mode: str, key: Hashable, obj: Object | None = None, marker: int | None = None) -> bool:
    entry = _cache.get((mode, key))

    if entry is None or entry["stale"]:
        return True
    if obj is not None and entry["object"] is not obj:
        return True

    return entry["marker"] != marker


def get_tokens(mode: str, key: Hashable) -> list[str] | None:
    entry = _cache.get((mode, key))

    return entry["tokens"] if entry is not None else None


def update(mode: str, key: Hashable, tokens: list[str], obj: Object | None = None, marker: int | None = None) -> None:
    _cache[(mode, key)] = {"tokens": tokens, "stale": False, "object": obj, "marker": marker}


# A stale entry keeps its tokens until the next update.
def mark_stale(mode: str) -> None:
    for (entry_mode, _key), entry in _cache.items():
        if entry_mode == mode:
            entry["stale"] = True
            entry["object"] = None
            entry["marker"] = None


def mark_all_stale() -> None:
    for entry in _cache.values():
        entry["stale"] = True
        entry["object"] = None
        entry["marker"] = None


def clear() -> None:
    _cache.clear()


def _on_depsgraph_update(scene: Scene, depsgraph: Depsgraph) -> None:
    # `bpy` cannot be imported outside Blender, where this module is also tested.
    import bpy

    mode = getattr(bpy.context, "mode", None)

    if mode not in RELEVANT_TYPES:
        return

    relevant_types = tuple(getattr(bpy.types, name) for name in RELEVANT_TYPES[mode])

    for depsgraph_update in depsgraph.updates:
        if isinstance(depsgraph_update.id, relevant_types):
            mark_stale(mode)
            # The UV Editor is also in edit mesh mode, and the handler's context cannot
            # tell which editor is in use, so the UV predictions are marked stale too.
            if mode == "EDIT_MESH":
                mark_stale("EDIT_UV")

            return


_handler: Any = None


def register() -> None:
    global _handler
    import bpy

    mark_all_stale()

    # Blender removes handlers that are not persistent when a file is loaded.
    if _handler is None:
        _handler = bpy.app.handlers.persistent(_on_depsgraph_update)
        bpy.app.handlers.depsgraph_update_post.append(_handler)


def unregister() -> None:
    global _handler
    import bpy

    if _handler is not None and _handler in bpy.app.handlers.depsgraph_update_post:
        bpy.app.handlers.depsgraph_update_post.remove(_handler)

    _handler = None
    clear()
