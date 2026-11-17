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


import bpy

from types import MappingProxyType
from collections.abc import Callable, Mapping, Sequence
from typing import TYPE_CHECKING, Any, NamedTuple, TypedDict
from bpy.types import KeyConfig, KeyMap, KeyMapItem, UILayout

from .host import Icon, log


# Blender's event types and values only exist as literal types in the stubs, so at runtime each one is a plain string.
if TYPE_CHECKING:
    from bpy.stub_internal.rna_enums import EventTypeItems, EventValueItems

    Key = EventTypeItems
    Value = EventValueItems
else:
    Key = str
    Value = str

UNBOUND_LABEL = "Unbound"
LABEL_SPLIT = 0.4


class Modifiers(TypedDict, total=False):
    any: bool
    shift: bool
    ctrl: bool
    alt: bool
    oskey: bool


# In the preferences, each mode is a heading above the bindings of one keymap.
class Mode(NamedTuple):
    keymap: str
    label: str
    icon: Icon


class Binding(NamedTuple):
    label: str
    idname: str
    keymap: str
    key: Key
    value: Value = "PRESS"
    modifiers: Modifiers | None = None
    properties: Mapping[str, Any] = MappingProxyType({})
    # A binding that a preference switches on and off has a check here.
    # `refresh` runs the check again after the preference changes.
    active: Callable[[], bool] | None = None


# The registered items are kept so that `unregister` removes only those, and
# never a binding that the user or another extension made on the same key.
_registered: list[tuple[Binding, KeyMap, KeyMapItem]] = []


def register(bindings: Sequence[Binding]) -> None:
    window_manager = bpy.context.window_manager
    key_config = window_manager.keyconfigs.addon if window_manager is not None else None

    if key_config is None:
        return

    for binding in bindings:
        keymap = _keymap(key_config, binding.keymap)

        if keymap is None:
            log(f"Blender has no {binding.keymap} keymap for {binding.label}")
            continue

        keymap_item = keymap.keymap_items.new(binding.idname, binding.key, binding.value, **(binding.modifiers or {}))

        for name, value in binding.properties.items():
            setattr(keymap_item.properties, name, value)

        keymap_item.active = _is_active(binding)
        _registered.append((binding, keymap, keymap_item))


# Blender stores the user's changes to a binding separately from the registered item, and
# applies them again when the item is registered again, so removing the item does not lose
# them. In Blender 4.5, disabling and enabling the extension, including for an update,
# loses the changes to bindings of the extension's own operators. A restart keeps them.
def unregister() -> None:
    for _binding, keymap, keymap_item in reversed(_registered):
        keymap.keymap_items.remove(keymap_item)

    _registered.clear()


# Blender passes a change to the `active` of an item in the add-on keyconfig on to the user keyconfig's copy of it.
def refresh() -> None:
    for binding, _keymap, keymap_item in _registered:
        keymap_item.active = _is_active(binding)


# Blender runs the user keyconfig's copy of a binding, and only saves changes made to that copy. The
# user can move a binding to another key, so the copy is found by its operator and properties instead.
# Bindings in one keymap that share both are told apart by the order they were registered in.
def user_keymap_item(binding: Binding) -> KeyMapItem | None:
    window_manager = bpy.context.window_manager
    keymap = _find(window_manager.keyconfigs.user if window_manager is not None else None, binding.keymap)

    if keymap is None:
        return None

    copies = [item for item in keymap.keymap_items if _binds(item, binding)]
    shared = [registered for registered, _keymap, _keymap_item in _registered if _same_target(registered, binding)]

    if binding not in shared:
        return copies[0] if copies else None

    # Blender puts the extension's items at the start of the user keymap, ahead of Blender's
    # own items and the user's, and in the reverse of the order they were registered in.
    ours = copies[: len(shared)][::-1]
    position = shared.index(binding)

    return ours[position] if position < len(ours) else None


def draw(layout: UILayout, modes: Sequence[Mode], bindings: Sequence[Binding]) -> None:
    for mode in modes:
        shown = [binding for binding in bindings if binding.keymap == mode.keymap and _is_active(binding)]

        if not shown:
            continue

        layout.label(text=mode.label, icon=mode.icon)
        rows = layout.box().column()

        for binding in shown:
            _draw_binding(rows, binding)

        layout.separator()


# Blender ignores a binding in a keymap whose space or region differs from Blender's
# own keymap of the same name, so the space and region are copied from that keymap. If
# the add-on keyconfig already has the keymap, `keymaps.new` returns the existing one.
def _keymap(key_config: KeyConfig, name: str) -> KeyMap | None:
    window_manager = bpy.context.window_manager
    reference = _find(window_manager.keyconfigs.default if window_manager is not None else None, name)

    if reference is None:
        return None

    return key_config.keymaps.new(name=name, space_type=reference.space_type, region_type=reference.region_type)


def _find(key_config: KeyConfig | None, name: str) -> KeyMap | None:
    if key_config is None or name not in key_config.keymaps:
        return None

    return key_config.keymaps[name]


def _is_active(binding: Binding) -> bool:
    return binding.active is None or binding.active()


def _same_target(first: Binding, second: Binding) -> bool:
    return _target(first) == _target(second)


def _target(binding: Binding) -> tuple[str, str, dict[str, Any]]:
    return binding.keymap, binding.idname, dict(binding.properties)


def _binds(keymap_item: KeyMapItem, binding: Binding) -> bool:
    if keymap_item.idname != binding.idname:
        return False

    return all(getattr(keymap_item.properties, name, None) == value for name, value in binding.properties.items())


def _draw_binding(layout: UILayout, binding: Binding) -> None:
    keymap_item = user_keymap_item(binding)
    row = layout.row(align=True)

    if keymap_item is None:
        row.active = False
        row.label(text=binding.label)
        row.label(text=UNBOUND_LABEL)

        return

    row.prop(keymap_item, "active", text="")

    body = row.split(factor=LABEL_SPLIT)
    body.active = keymap_item.active
    body.label(text=binding.label)
    body.prop(keymap_item, "type", text="", full_event=True)
