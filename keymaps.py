#  ██████╗ ██████╗ ███╗   ███╗███╗   ███╗ ██████╗ ███╗   ██╗
# ██╔════╝██╔═══██╗████╗ ████║████╗ ████║██╔═══██╗████╗  ██║
# ██║     ██║   ██║██╔████╔██║██╔████╔██║██║   ██║██╔██╗ ██║
# ██║     ██║   ██║██║╚██╔╝██║██║╚██╔╝██║██║   ██║██║╚██╗██║
# ╚██████╗╚██████╔╝██║ ╚═╝ ██║██║ ╚═╝ ██║╚██████╔╝██║ ╚████║
#  ╚═════╝ ╚═════╝ ╚═╝     ╚═╝╚═╝     ╚═╝ ╚═════╝ ╚═╝  ╚═══╝
# Extension Common: Shared runtime code for Huge Menace's Blender extensions
# Copyright (C) 2026 Tristan S. & Ian J. (Huge Menace)
# ~~~


import bpy

from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Any, NamedTuple, TypedDict
from bpy.types import KeyConfig, KeyMap, KeyMapItem, UILayout

from .host import log


# Blender's icons and events only exist as literal types in the stubs, so at runtime they're plain strings.
if TYPE_CHECKING:
    from bpy.stub_internal.rna_enums import IconItems, EventTypeItems, EventValueItems

    Icon = IconItems
    Key = EventTypeItems
    Value = EventValueItems
else:
    Icon = str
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


# A mode heads the bindings of one keymap in the preferences.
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
    modifiers: Modifiers = {}
    properties: Mapping[str, Any] = {}


# The exact items registered, so unregister removes those and never a binding the user or another add-on made on the
# same key.
_registered: list[tuple[KeyMap, KeyMapItem]] = []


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

        keymap_item = keymap.keymap_items.new(binding.idname, binding.key, binding.value, **binding.modifiers)

        for name, value in binding.properties.items():
            setattr(keymap_item.properties, name, value)

        _registered.append((keymap, keymap_item))


# Blender keeps the user's changes to a binding apart from the item registered here, and applies them again whenever
# the item comes back, so removing it loses nothing. Blender 4.5 is the exception: switching the add-on off and on, an
# update included, drops the changes to a binding of the add-on's own operator, though a restart keeps them.
def unregister() -> None:
    for keymap, keymap_item in reversed(_registered):
        keymap.keymap_items.remove(keymap_item)

    _registered.clear()


# The user's copy of a binding is the one Blender runs, and the only one whose changes it saves. A user is free to move
# a binding onto another key, so the operator and its properties identify it, and each binding in a keymap needs its
# own.
def user_keymap_item(binding: Binding) -> KeyMapItem | None:
    window_manager = bpy.context.window_manager
    keymap = _find(window_manager.keyconfigs.user if window_manager is not None else None, binding.keymap)

    if keymap is None:
        return None

    return next((item for item in keymap.keymap_items if _binds(item, binding)), None)


def draw(layout: UILayout, modes: Sequence[Mode], bindings: Sequence[Binding]) -> None:
    for mode in modes:
        shown = [binding for binding in bindings if binding.keymap == mode.keymap]

        if not shown:
            continue

        layout.label(text=mode.label, icon=mode.icon)
        rows = layout.box().column()

        for binding in shown:
            _draw_binding(rows, binding)

        layout.separator()


# Blender silently ignores a binding in a keymap whose space or region differs from its own keymap of that name, so
# both come from that keymap. The new keymap is the existing one when the add-on keyconfig already has it.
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
