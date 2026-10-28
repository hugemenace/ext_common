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

import bmesh

from typing import Any, Optional
from bpy.types import Object, VertexGroup
from bmesh.types import BMesh, BMLayerItem, BMDeformVert

from .meshes import get_object_mesh


# Blender does not allow `VertexGroup.add()` while an object is in edit mode, so weights are
# written through the `bmesh` deform layer. Creating and removing a group still uses RNA.
def _deform_layer(bm: BMesh) -> Any:
    return bm.verts.layers.deform.verify()


# The stubs type the active deform layer as always present, but a mesh with no vertex groups has none.
def active_deform_layer(bm: BMesh) -> BMLayerItem[BMDeformVert] | None:
    return bm.verts.layers.deform.active


def vertex_group_names(obj: Object) -> list[str]:
    return [group.name for group in obj.vertex_groups]


def find_vertex_group(obj: Object, name: str) -> Optional[VertexGroup]:
    return obj.vertex_groups.get(name)


def _vertex_group_index(obj: Object, name: str) -> int:
    return obj.vertex_groups[name].index


def create_vertex_group(obj: Object, base_name: str) -> str:
    return obj.vertex_groups.new(name=base_name).name


def remove_vertex_group(obj: Object, name: str) -> None:
    group = find_vertex_group(obj, name)

    if group is not None:
        obj.vertex_groups.remove(group)


def remove_all_vertex_groups(obj: Object) -> int:
    groups = list(obj.vertex_groups)

    for group in groups:
        obj.vertex_groups.remove(group)

    return len(groups)


def write_vertex_group_selected(obj: Object, name: str, weight: float) -> None:
    mesh = get_object_mesh(obj)
    bm = bmesh.from_edit_mesh(mesh)
    layer = _deform_layer(bm)
    index = _vertex_group_index(obj, name)

    for vert in bm.verts:
        if vert.select:
            vert[layer][index] = weight

    bmesh.update_edit_mesh(mesh)


def remove_selected_from_vertex_group(obj: Object, name: str) -> int:
    mesh = get_object_mesh(obj)
    bm = bmesh.from_edit_mesh(mesh)
    layer = _deform_layer(bm)
    index = _vertex_group_index(obj, name)
    removed = 0

    for vert in bm.verts:
        if vert.select and index in vert[layer]:
            del vert[layer][index]
            removed += 1

    bmesh.update_edit_mesh(mesh)

    return removed


def read_vertex_group_selected(obj: Object, name: str) -> list[float]:
    bm = bmesh.from_edit_mesh(get_object_mesh(obj))
    layer = _deform_layer(bm)
    index = _vertex_group_index(obj, name)

    return [vert[layer].get(index, 0.0) for vert in bm.verts if vert.select]


def snapshot_vertex_group(obj: Object, name: str) -> list[Optional[float]]:
    bm = bmesh.from_edit_mesh(get_object_mesh(obj))
    layer = _deform_layer(bm)
    index = _vertex_group_index(obj, name)

    return [vert[layer][index] if index in vert[layer] else None for vert in bm.verts]


def restore_vertex_group(obj: Object, name: str, weights: list[Optional[float]]) -> None:
    mesh = get_object_mesh(obj)
    bm = bmesh.from_edit_mesh(mesh)
    layer = _deform_layer(bm)
    index = _vertex_group_index(obj, name)

    for vert, weight in zip(bm.verts, weights):
        if weight is None:
            if index in vert[layer]:
                del vert[layer][index]
            continue

        vert[layer][index] = weight

    bmesh.update_edit_mesh(mesh)
