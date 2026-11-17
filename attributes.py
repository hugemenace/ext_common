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
import bmesh

from bmesh.types import BMesh
from typing import Any, NamedTuple
from bpy.types import Attribute, Mesh, Object

from .host import Icon
from .meshes import get_object_mesh, select_mode_flags


# `bmesh`, picking and the RNA attribute API each use a different name for the same domain.
# This keeps all of them together, along with the label, plural and icon that a menu shows.
class Domain(NamedTuple):
    sequence: str
    kind: str
    rna: str
    label: str
    plural: str
    icon: Icon


DOMAINS = (
    Domain("verts", "VERT", "POINT", "Vertex", "Vertices", "VERTEXSEL"),
    Domain("edges", "EDGE", "EDGE", "Edge", "Edges", "EDGESEL"),
    Domain("faces", "FACE", "FACE", "Face", "Faces", "FACESEL"),
)

LAYER_TYPES = {
    "FLOAT": "float",
    "INT": "int",
    "BOOLEAN": "bool",
}

ZERO_VALUES = {
    "FLOAT": 0.0,
    "INT": 0,
    "BOOLEAN": False,
}

DELETABLE_LAYER_TYPES = {
    **LAYER_TYPES,
    "STRING": "string",
    "BYTE_COLOR": "color",
    "FLOAT_COLOR": "float_color",
    "FLOAT_VECTOR": "float_vector",
}

# Blender stores several of its own mesh features, such as creases and seams, as ordinary
# named attributes, and does not mark any of them as internal or required. These attributes
# are never edited or deleted here, to avoid removing the user's creases or seams.
_RESERVED_ATTRIBUTES = frozenset({
    "uv_seam",
    "sharp_face",
    "sharp_edge",
    "crease_edge",
    "crease_vert",
    "material_index",
    "bevel_weight_edge",
    "bevel_weight_vert",
})

_SUFFIX_PATTERN = re.compile(r"^(?P<root>.*)\.\d+$")


def domain_for_rna(rna: str) -> Domain | None:
    return next((domain for domain in DOMAINS if domain.rna == rna), None)


# More than one mesh select mode can be active at once, so this returns the first
# active domain, based on the order that Blender defines: vertex, edge, face.
def active_domain() -> Domain:
    for active, domain in zip(select_mode_flags(), DOMAINS, strict=True):
        if active:
            return domain

    return DOMAINS[0]


def is_select_mode(sequence: str) -> bool:
    for active, domain in zip(select_mode_flags(), DOMAINS, strict=True):
        if domain.sequence == sequence:
            return active

    return False


def _layer_for(bm: BMesh, sequence: str, name: str, data_type: str) -> Any:
    return getattr(getattr(bm, sequence).layers, LAYER_TYPES[data_type])[name]


# Blender warns if an attribute and a vertex group share a name, so the name includes
# the domain and the word "Attribute" to keep it different from any vertex group's name.
def attribute_base_name(domain: Domain, prefix: str) -> str:
    return f"{prefix}_{domain.label}Attribute"


# If an attribute name is already taken, Blender adds a `.001` style suffix to the new
# name, but the `bmesh` layer API does not. This adds the suffix the same way Blender does.
def _unique_attribute_name(mesh: Mesh, base: str) -> str:
    existing = {attribute.name for attribute in mesh.attributes}

    if base not in existing:
        return base

    match = _SUFFIX_PATTERN.match(base)
    root = match.group("root") if match else base
    index = 1

    while f"{root}.{index:03d}" in existing:
        index += 1

    return f"{root}.{index:03d}"


def prefixed_float_attributes(obj: Object, rna: str, prefix: str) -> list[str]:
    return [
        attribute.name
        for attribute in get_object_mesh(obj).attributes
        if attribute.name.startswith(prefix)
        and attribute.domain == rna
        and attribute.data_type == "FLOAT"
    ]


def mesh_attributes(obj: Object) -> list[Attribute]:
    return [
        attribute
        for attribute in get_object_mesh(obj).attributes
        if not attribute.is_internal
        and not attribute.is_required
        and attribute.name not in _RESERVED_ATTRIBUTES
    ]


def domain_attributes(obj: Object, rna: str) -> list[Attribute]:
    return [attribute for attribute in mesh_attributes(obj) if attribute.domain == rna]


def create_attribute(obj: Object, sequence: str, base_name: str, data_type: str) -> str:
    mesh = get_object_mesh(obj)
    name = _unique_attribute_name(mesh, base_name)

    bm = bmesh.from_edit_mesh(mesh)
    layers = getattr(getattr(bm, sequence).layers, LAYER_TYPES[data_type])
    layers.new(name)
    bmesh.update_edit_mesh(mesh)

    return name


def write_attribute(obj: Object, sequence: str, name: str, data_type: str, value: Any, default: Any) -> None:
    mesh = get_object_mesh(obj)
    bm = bmesh.from_edit_mesh(mesh)
    layer = _layer_for(bm, sequence, name, data_type)

    for element in getattr(bm, sequence):
        element[layer] = value if element.select else default

    bmesh.update_edit_mesh(mesh)


def write_attribute_selected(obj: Object, sequence: str, name: str, data_type: str, value: Any) -> None:
    mesh = get_object_mesh(obj)
    bm = bmesh.from_edit_mesh(mesh)
    layer = _layer_for(bm, sequence, name, data_type)

    for element in getattr(bm, sequence):
        if element.select:
            element[layer] = value

    bmesh.update_edit_mesh(mesh)


def reset_attribute_selected(obj: Object, sequence: str, name: str, data_type: str) -> None:
    write_attribute_selected(obj, sequence, name, data_type, ZERO_VALUES[data_type])


def read_attribute_selected(obj: Object, sequence: str, name: str, data_type: str) -> list[Any]:
    bm = bmesh.from_edit_mesh(get_object_mesh(obj))
    layer = _layer_for(bm, sequence, name, data_type)

    return [element[layer] for element in getattr(bm, sequence) if element.select]


def snapshot_attribute(obj: Object, sequence: str, name: str, data_type: str) -> list[Any]:
    bm = bmesh.from_edit_mesh(get_object_mesh(obj))
    layer = _layer_for(bm, sequence, name, data_type)

    return [element[layer] for element in getattr(bm, sequence)]


def restore_attribute(obj: Object, sequence: str, name: str, data_type: str, values: list[Any]) -> None:
    mesh = get_object_mesh(obj)
    bm = bmesh.from_edit_mesh(mesh)
    layer = _layer_for(bm, sequence, name, data_type)

    for element, value in zip(getattr(bm, sequence), values, strict=False):
        element[layer] = value

    bmesh.update_edit_mesh(mesh)


def remove_attribute(obj: Object, sequence: str, name: str, data_type: str) -> None:
    mesh = get_object_mesh(obj)
    bm = bmesh.from_edit_mesh(mesh)
    layers = getattr(getattr(bm, sequence).layers, DELETABLE_LAYER_TYPES[data_type])
    layers.remove(layers[name])
    bmesh.update_edit_mesh(mesh)
