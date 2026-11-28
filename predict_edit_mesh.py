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
import numpy as np

from bmesh.types import BMesh
from typing import TYPE_CHECKING, cast
from bpy.types import Context, IntAttribute, FloatVectorAttribute

from . import meshes
from .vertex_groups import active_deform_layer
from .polling import ctx_is_edit_mesh_edge_mode, ctx_is_edit_mesh_face_mode, ctx_is_edit_mesh_vertex_mode

if TYPE_CHECKING:
    from .predict_analyzers import EditMeshAnalyzer


# The analyzer comes from the extension's native module, because `common` has none of its own.
def analyze_edit_mesh(analyzer: "EditMeshAnalyzer", context: Context, bm: BMesh) -> list[str]:
    mesh = bpy.data.meshes.new("_predict_tmp")
    bm.to_mesh(mesh)

    try:
        vert_count = len(mesh.vertices)
        edge_count = len(mesh.edges)
        face_count = len(mesh.polygons)
        loop_count = len(mesh.loops)

        vert_co = np.empty(vert_count * 3, dtype=np.float32)
        cast(FloatVectorAttribute, mesh.attributes["position"]).data.foreach_get("vector", vert_co)
        vert_co = vert_co.reshape((vert_count, 3)) if vert_count else np.empty((0, 3), dtype=np.float32)

        vert_select = np.empty(vert_count, dtype=np.bool_)
        selected_vert_attribute = mesh.attributes.get(".select_vert")
        if selected_vert_attribute is not None:
            selected_vert_attribute.data.foreach_get("value", vert_select)
        else:
            mesh.vertices.foreach_get("select", vert_select)
        vert_select = vert_select.view(np.uint8)

        edge_verts_attribute = mesh.attributes.get(".edge_verts")
        if edge_verts_attribute is not None:
            edge_verts = np.empty(edge_count * 2, dtype=np.int32)
            edge_verts_attribute.data.foreach_get("value", edge_verts)
        else:
            edge_verts = np.empty(edge_count * 2, dtype=np.int32)
            mesh.edges.foreach_get("vertices", edge_verts)
        edge_verts = edge_verts.reshape((edge_count, 2)) if edge_count else np.empty((0, 2), dtype=np.int32)

        edge_select = np.empty(edge_count, dtype=np.bool_)
        selected_edge_attribute = mesh.attributes.get(".select_edge")
        if selected_edge_attribute is not None:
            selected_edge_attribute.data.foreach_get("value", edge_select)
        else:
            mesh.edges.foreach_get("select", edge_select)
        edge_select = edge_select.view(np.uint8)

        edge_seam = np.fromiter((edge.seam for edge in bm.edges), dtype=np.uint8, count=edge_count)

        sharp_attribute = mesh.attributes.get("sharp_edge")
        if sharp_attribute is not None and len(sharp_attribute.data) == edge_count:
            edge_sharp = np.empty(edge_count, dtype=np.bool_)
            sharp_attribute.data.foreach_get("value", edge_sharp)
            edge_sharp = edge_sharp.view(np.uint8)
        elif edge_count:
            edge_sharp = np.empty(edge_count, dtype=np.bool_)
            mesh.edges.foreach_get("use_edge_sharp", edge_sharp)
            edge_sharp = edge_sharp.view(np.uint8)
        else:
            edge_sharp = np.zeros(edge_count, dtype=np.uint8)

        crease_attribute = mesh.attributes.get("crease_edge")
        if crease_attribute is not None and len(crease_attribute.data) == edge_count:
            edge_crease = np.empty(edge_count, dtype=np.float32)
            crease_attribute.data.foreach_get("value", edge_crease)
        else:
            edge_crease = np.zeros(edge_count, dtype=np.float32)

        bevel_attribute = mesh.attributes.get("bevel_weight_edge")
        if bevel_attribute is not None and len(bevel_attribute.data) == edge_count:
            edge_bevel = np.empty(edge_count, dtype=np.float32)
            bevel_attribute.data.foreach_get("value", edge_bevel)
        else:
            edge_bevel = np.zeros(edge_count, dtype=np.float32)

        face_select = np.empty(face_count, dtype=np.bool_)
        selected_face_attribute = mesh.attributes.get(".select_poly")
        if selected_face_attribute is not None:
            selected_face_attribute.data.foreach_get("value", face_select)
        else:
            mesh.polygons.foreach_get("select", face_select)
        face_select = face_select.view(np.uint8)

        face_normals = np.empty(face_count * 3, dtype=np.float32)
        mesh.polygons.foreach_get("normal", face_normals)
        face_normals = face_normals.reshape((face_count, 3)) if face_count else np.empty((0, 3), dtype=np.float32)

        face_loop_offsets = np.empty(face_count + 1, dtype=np.int32)
        mesh.polygons.foreach_get("loop_start", face_loop_offsets[:face_count])
        face_loop_offsets[face_count] = loop_count

        face_loop_vert_indices = np.empty(loop_count, dtype=np.int32)
        cast(IntAttribute, mesh.attributes[".corner_vert"]).data.foreach_get("value", face_loop_vert_indices)

        face_loop_edge_indices = np.empty(loop_count, dtype=np.int32)
        cast(IntAttribute, mesh.attributes[".corner_edge"]).data.foreach_get("value", face_loop_edge_indices)
    finally:
        bpy.data.meshes.remove(mesh)

    active_vert = meshes.active_vertex(bm)
    active_edge = meshes.active_edge(bm)
    active_face = meshes.active_face(bm)
    active_vert_index = active_vert.index if active_vert is not None else -1
    active_edge_index = active_edge.index if active_edge is not None else -1
    active_face_index = active_face.index if active_face is not None else -1

    active_vert_in_vertex_group = 0
    if active_vert is not None:
        deform_layer = active_deform_layer(bm)
        if deform_layer is not None and active_vert[deform_layer]:
            active_vert_in_vertex_group = 1

    mode_flags = (
        (analyzer.MODE_VERTEX if ctx_is_edit_mesh_vertex_mode(context) else 0)
        | (analyzer.MODE_EDGE if ctx_is_edit_mesh_edge_mode(context) else 0)
        | (analyzer.MODE_FACE if ctx_is_edit_mesh_face_mode(context) else 0)
    )
    analyzer.set_verts(vert_co, vert_select)
    analyzer.set_edges(edge_verts, edge_select, edge_seam, edge_sharp, edge_crease, edge_bevel)
    analyzer.set_faces(face_select, face_normals, face_loop_offsets, face_loop_edge_indices, face_loop_vert_indices)
    analyzer.set_active(active_vert_index, active_edge_index, active_face_index, active_vert_in_vertex_group)
    analyzer.set_mode(mode_flags)

    return analyzer.analyze()
