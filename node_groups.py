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

from typing import Any, cast
from bpy.types import EnumProperty, Modifier, NodesModifier, NodeTree, NodeTreeInterfaceSocket, Property


# From Blender 5.2, a Geometry Nodes modifier stores its inputs as RNA properties
# instead of ID properties. Each accessor below checks this flag to use the right one.
SOCKETS_ARE_RNA = bpy.app.version >= (5, 2, 0)


# The 4.5 stubs do not include the `properties` member, which was added in Blender 5.2.
def _node_input_entry(modifier: Modifier, identifier: str) -> Any:
    inputs = cast(NodesModifier, modifier).properties.inputs  # pyright: ignore[reportAttributeAccessIssue]

    return getattr(inputs, identifier)


def _node_input_value_property(entry: Any) -> Property:
    return cast(Property, entry.bl_rna.properties["value"])


def _enum_item_value(value_property: Property, identifier: str) -> int:
    enum_items = cast(EnumProperty, value_property).enum_items

    return enum_items[identifier].value


def _enum_item_identifier(value_property: Property, value: int) -> str:
    enum_items = cast(EnumProperty, value_property).enum_items

    return next(item.identifier for item in enum_items if item.value == value)


def get_node_input(modifier: Modifier, identifier: str) -> Any:
    if not SOCKETS_ARE_RNA:
        return modifier[identifier]

    entry = _node_input_entry(modifier, identifier)
    value_property = _node_input_value_property(entry)

    if value_property.type == "ENUM":
        return _enum_item_value(value_property, entry.value)

    return entry.value


def set_node_input(modifier: Modifier, identifier: str, value: Any) -> None:
    if not SOCKETS_ARE_RNA:
        modifier[identifier] = value

        return

    entry = _node_input_entry(modifier, identifier)
    value_property = _node_input_value_property(entry)

    if value_property.type == "ENUM" and not isinstance(value, str):
        value = _enum_item_identifier(value_property, value)

    entry.value = value


def find_node_input(modifier: Modifier, identifier: str) -> Any:
    if not SOCKETS_ARE_RNA:
        return modifier.get(identifier)

    inputs = cast(NodesModifier, modifier).properties.inputs  # pyright: ignore[reportAttributeAccessIssue]
    entry = getattr(inputs, identifier, None)

    return getattr(entry, "value", None)


# Operators refer to a group's inputs by the names shown in the node group, but the
# modifier stores them by identifier. This maps each input's name to its identifier.
def socket_identifiers(node_group: NodeTree) -> dict[str, str]:
    identifiers = {}

    assert node_group.interface is not None
    for item in node_group.interface.items_tree:
        if isinstance(item, NodeTreeInterfaceSocket) and item.in_out == "INPUT":
            identifiers[item.name] = item.identifier

    return identifiers


def socket_identifier(modifier: NodesModifier, label: str) -> str:
    assert modifier.node_group is not None

    return socket_identifiers(modifier.node_group)[label]
