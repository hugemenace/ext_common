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

from typing import Any
from types import SimpleNamespace

from ..caches import ObjectCache


def depsgraph(*updates: tuple[str | None, bool]) -> Any:
    return SimpleNamespace(updates=[
        SimpleNamespace(id=None if name is None else SimpleNamespace(name=name), is_updated_geometry=geometry)
        for name, geometry in updates
    ])


def test_a_value_is_returned_only_for_its_object_and_key() -> None:
    cache: ObjectCache[str] = ObjectCache()

    assert cache.get("Cube") is None
    assert cache.store("Cube", "faces", key="FACE") == "faces"
    assert cache.get("Cube", key="FACE") == "faces"
    assert cache.get("Cube", key="EDGE") is None
    assert cache.get("Plane", key="FACE") is None

    cache.clear()

    assert cache.get("Cube", key="FACE") is None


def test_a_geometry_change_to_the_object_drops_the_value() -> None:
    cache: ObjectCache[str] = ObjectCache()
    cache.store("Cube", "value")

    cache.on_depsgraph_update(depsgraph(("Cube", False), ("Plane", True), (None, True)))

    assert cache.get("Cube") == "value"

    cache.on_depsgraph_update(depsgraph(("Cube", True)))

    assert cache.get("Cube") is None


def test_a_lock_keeps_the_value_through_the_next_update_only() -> None:
    cache: ObjectCache[str] = ObjectCache()
    cache.store("Cube", "value")
    cache.lock()

    cache.on_depsgraph_update(depsgraph(("Cube", True)))

    assert cache.get("Cube") == "value"

    cache.on_depsgraph_update(depsgraph(("Cube", True)))

    assert cache.get("Cube") is None


def test_the_handler_is_added_as_persistent_and_removed(monkeypatch: Any) -> None:
    handlers: list[Any] = []

    def persistent(function: Any) -> Any:
        function.persistent = True

        return function

    fake_bpy = SimpleNamespace(app=SimpleNamespace(handlers=SimpleNamespace(
        depsgraph_update_post=handlers, persistent=persistent,
    )))
    monkeypatch.setitem(sys.modules, "bpy", fake_bpy)
    cache: ObjectCache[str] = ObjectCache()
    cache.store("Cube", "value")

    cache.register()
    handlers[0](None, depsgraph(("Cube", True)))

    assert handlers[0].persistent
    assert cache.get("Cube") is None

    cache.unregister()
    cache.unregister()

    assert handlers == []
