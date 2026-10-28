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
from typing import TYPE_CHECKING, Generic, TypeVar

if TYPE_CHECKING:
    from bpy.types import Depsgraph, Scene


Value = TypeVar("Value")


# Keeps a value built from one object's geometry, such as a native search structure, between runs of an
# operator. If the object's geometry changes, the value is dropped. An operator that edits the geometry
# itself locks the cache first, so the depsgraph update that its own edit causes only unlocks the cache.
class ObjectCache(Generic[Value]):
    def __init__(self) -> None:
        self._object_name: str | None = None
        self._key: Hashable = None
        self._value: Value | None = None
        self._locked = False

        def handler(scene: Scene, depsgraph: Depsgraph) -> None:
            self.on_depsgraph_update(depsgraph)

        self._handler = handler

    # The key tells apart values built from the same object in different ways, such as for each select mode.
    def get(self, object_name: str, key: Hashable = None) -> Value | None:
        if self._object_name != object_name or self._key != key:
            return None

        return self._value

    def store(self, object_name: str, value: Value, key: Hashable = None) -> Value:
        self._object_name = object_name
        self._key = key
        self._value = value

        return value

    def clear(self) -> None:
        self._object_name = None
        self._key = None
        self._value = None

    def lock(self) -> None:
        self._locked = True

    def on_depsgraph_update(self, depsgraph: Depsgraph) -> None:
        if self._locked:
            self._locked = False

            return

        if self._object_name is None:
            return

        for update in depsgraph.updates:
            if update.is_updated_geometry and update.id is not None and update.id.name == self._object_name:
                self.clear()

                return

    def register(self) -> None:
        # `bpy` cannot be imported outside Blender, where this module is also tested.
        import bpy

        # Blender removes handlers that are not persistent when a file is loaded.
        bpy.app.handlers.depsgraph_update_post.append(bpy.app.handlers.persistent(self._handler))

    def unregister(self) -> None:
        import bpy

        if self._handler in bpy.app.handlers.depsgraph_update_post:
            bpy.app.handlers.depsgraph_update_post.remove(self._handler)
