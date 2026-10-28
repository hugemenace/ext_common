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

import bpy

from collections.abc import Iterable, Sequence
from bmesh.types import BMesh, BMFace, BMLoop, BMLoopUV, BMLayerItem


# From Blender 5.0, the UV selection is stored on the BMesh loops and faces. Before
# that, it is stored on the UV layer. The 4.5 stubs do not have the 5.0 attributes.
UV_SELECTION_ON_ELEMENTS = bpy.app.version >= (5, 0, 0)


# The stubs type the active UV layer as always present, but a mesh with no UV maps has none.
def active_uv_layer(bm: BMesh) -> BMLayerItem[BMLoopUV] | None:
    return bm.loops.layers.uv.active


# Without sync selection, the UV editor only shows the faces selected in the mesh.
def visible_uv_faces(bm: BMesh, sync: bool) -> list[BMFace]:
    return [face for face in bm.faces if not face.hide and (sync or face.select)]


def is_uv_vertex_selected(loop: BMLoop, uv_layer: BMLayerItem[BMLoopUV], sync: bool) -> bool:
    if sync:
        return loop.vert.select

    if UV_SELECTION_ON_ELEMENTS:
        return loop.uv_select_vert  # pyright: ignore[reportAttributeAccessIssue]

    return loop[uv_layer].select


def is_uv_edge_selected(loop: BMLoop, uv_layer: BMLayerItem[BMLoopUV], sync: bool) -> bool:
    if sync:
        return loop.edge.select

    if UV_SELECTION_ON_ELEMENTS:
        return loop.uv_select_edge  # pyright: ignore[reportAttributeAccessIssue]

    return loop[uv_layer].select_edge


def is_uv_face_selected(face: BMFace, uv_layer: BMLayerItem[BMLoopUV], sync: bool) -> bool:
    if sync:
        return face.select

    if UV_SELECTION_ON_ELEMENTS:
        return face.uv_select  # pyright: ignore[reportAttributeAccessIssue]

    return all(loop[uv_layer].select_edge for loop in face.loops)


def select_uv_faces(bm: BMesh, faces: Sequence[BMFace], uv_layer: BMLayerItem[BMLoopUV], sync: bool) -> None:
    if sync:
        _select_mesh_faces(bm, faces)

        # From Blender 5.0, the UV selection is ignored while it is out of sync with
        # the mesh selection, and the BMesh functions that set it refuse to run.
        if UV_SELECTION_ON_ELEMENTS and bm.uv_select_sync_valid:  # pyright: ignore[reportAttributeAccessIssue]
            bm.uv_select_foreach_set_from_mesh(True, faces=faces)  # pyright: ignore[reportAttributeAccessIssue]

        return

    # Without sync selection, the UV selection is rarely in sync with the mesh selection,
    # so the flags are written directly instead of through `uv_select_foreach_set`.
    for face in faces:
        if UV_SELECTION_ON_ELEMENTS:
            face.uv_select = True  # pyright: ignore[reportAttributeAccessIssue]

        for loop in face.loops:
            if UV_SELECTION_ON_ELEMENTS:
                loop.uv_select_vert = True  # pyright: ignore[reportAttributeAccessIssue]
                loop.uv_select_edge = True  # pyright: ignore[reportAttributeAccessIssue]
            else:
                loop[uv_layer].select = True
                loop[uv_layer].select_edge = True


def _select_mesh_faces(bm: BMesh, faces: Iterable[BMFace]) -> None:
    for face in faces:
        face.select_set(True)

    bm.select_flush_mode()
