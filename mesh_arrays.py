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


import numpy as np

from mathutils import Matrix
from numpy.typing import NDArray
from collections.abc import Collection
from typing import Any, NamedTuple, cast
from bpy.types import Mesh, MeshUVLoopLayer


# UV selection moved in Blender 5.0. In 4.x, each UV map has its own `vertex_selection`. From 5.0, every UV map
# shares this one corner attribute, so a UV map that is not active reads the same selection as the active one.
UV_SELECTION_ATTRIBUTE = ".uv_select_vert"

# Each type maps to its RNA field and its number of components. Types with no meaning as
# a colour, such as quaternions and matrices, are not listed, so they cannot be read.
_ATTRIBUTE_FIELDS: dict[str, tuple[str, int]] = {
    "FLOAT": ("value", 1),
    "INT": ("value", 1),
    "INT8": ("value", 1),
    "BOOLEAN": ("value", 1),
    "FLOAT2": ("vector", 2),
    "FLOAT_VECTOR": ("vector", 3),
    "FLOAT_COLOR": ("color", 4),
    "BYTE_COLOR": ("color", 4),
}

_ATTRIBUTE_DOMAINS = ("POINT", "CORNER")
_RGBA = 4

# Each type maps to its RNA field, its number of components and the numpy type `foreach_get` fills.
# A string cannot be read into an array, so string attributes are not listed and are not copied.
_COPIED_FIELDS: dict[str, tuple[str, int, type[np.generic]]] = {
    "FLOAT": ("value", 1, np.float32),
    "INT": ("value", 1, np.int32),
    "INT8": ("value", 1, np.int32),
    "BOOLEAN": ("value", 1, np.bool_),
    "FLOAT2": ("vector", 2, np.float32),
    "INT16_2D": ("value", 2, np.int32),
    "INT32_2D": ("value", 2, np.int32),
    "FLOAT_VECTOR": ("vector", 3, np.float32),
    "FLOAT_COLOR": ("color", 4, np.float32),
    "BYTE_COLOR": ("color", 4, np.float32),
    "QUATERNION": ("value", 4, np.float32),
    "FLOAT4X4": ("value", 16, np.float32),
}

_SHARP_EDGE_ATTRIBUTE = "sharp_edge"

# Each corner's vertex. A mesh with no corners has no such attribute.
_CORNER_VERT_ATTRIBUTE = ".corner_vert"

# The attributes Blender keeps a mesh's topology in. A mesh with
# no edges or no corners has no such edge or corner attribute.
_POSITION_ATTRIBUTE = "position"
_EDGE_VERTS_ATTRIBUTE = ".edge_verts"
_CORNER_EDGE_ATTRIBUTE = ".corner_edge"


class TopologyArrays(NamedTuple):
    positions: NDArray[np.float32]
    edge_verts: NDArray[np.int32]
    corner_verts: NDArray[np.int32]
    corner_edges: NDArray[np.int32]


# Blender triangulates the mesh, so the triangles match the ones Blender draws. The
# arrays are each triangle's three corners, its three vertices, and its polygon.
#
# `foreach_get` on `loop_triangles` reads one triangle at a time through RNA, which takes seconds on a dense mesh,
# so only the corners are read from it, since nothing else holds them. The polygons come from a flat array, and the
# vertices from indexing the corner-to-vertex attribute with the corners, both a single copy and the same values.
def loop_triangles(mesh: Mesh) -> tuple[NDArray[np.int32], NDArray[np.int32], NDArray[np.int32]]:
    mesh.calc_loop_triangles()

    count = len(mesh.loop_triangles)
    corners = np.empty(count * 3, dtype=np.int32)
    polygons = np.empty(count, dtype=np.int32)
    corner_verts = np.empty(len(mesh.loops), dtype=np.int32)
    corner_vert = mesh.attributes.get(_CORNER_VERT_ATTRIBUTE)

    if count == 0 or corner_vert is None:
        return corners, np.empty(0, dtype=np.int32), polygons

    mesh.loop_triangles.foreach_get("loops", corners)
    mesh.loop_triangle_polygons.foreach_get("value", polygons)
    corner_vert.data.foreach_get("value", corner_verts)

    return corners, corner_verts[corners], polygons


# If an object is mirrored, its triangles wind the other way in world
# space. Swapping two corners of each triangle restores the winding.
def reversed_winding(triangles: NDArray[np.int32]) -> NDArray[np.int32]:
    return np.ascontiguousarray(triangles.reshape(-1, 3)[:, [0, 2, 1]].ravel(), dtype=np.int32)


def corner_uvs(uv_layer: MeshUVLoopLayer) -> NDArray[np.float32]:
    uvs = np.empty(len(uv_layer.uv) * 2, dtype=np.float32)
    uv_layer.uv.foreach_get("vector", uvs)

    return uvs


# `pin` is the name in every supported version. `pin_uv` does not exist in 4.x.
def corner_pins(mesh: Mesh, uv_layer: MeshUVLoopLayer) -> NDArray[np.bool_]:
    return _corner_flags(uv_layer.pin, len(mesh.loops))


def corner_selection(mesh: Mesh, uv_layer: MeshUVLoopLayer) -> NDArray[np.bool_]:
    return _corner_flags(_uv_selection(mesh, uv_layer), len(mesh.loops))


def world_positions(mesh: Mesh, matrix_world: Matrix) -> NDArray[np.float32]:
    positions = np.empty(len(mesh.vertices) * 3, dtype=np.float32)
    mesh.vertices.foreach_get("co", positions)

    matrix = np.array(matrix_world, dtype=np.float32)
    world = positions.reshape(-1, 3) @ matrix[:3, :3].T + matrix[:3, 3]

    return np.ascontiguousarray(world.ravel(), dtype=np.float32)


# If an object has non-uniform scale, normals transformed by its matrix are no longer
# perpendicular to its surface. So the normals are transformed by the inverse transpose instead.
def world_normals(mesh: Mesh, matrix_world: Matrix) -> NDArray[np.float32]:
    normals = np.empty(len(mesh.loops) * 3, dtype=np.float32)
    mesh.corner_normals.foreach_get("vector", normals)

    inverse = np.array(matrix_world.inverted_safe(), dtype=np.float32)

    return _normalised(normals.reshape(-1, 3) @ inverse[:3, :3])


# The tangents are Blender's own, so they match the MikkTSpace tangents that Blender bakes and renders
# with. The second array is each corner's bitangent sign. If the object is mirrored, the signs are flipped.
def world_tangents(
    mesh: Mesh,
    matrix_world: Matrix,
    uv_map_name: str,
) -> tuple[NDArray[np.float32], NDArray[np.float32]]:
    mesh.calc_tangents(uvmap=uv_map_name)

    tangents = np.empty(len(mesh.loops) * 3, dtype=np.float32)
    signs = np.empty(len(mesh.loops), dtype=np.float32)
    mesh.loops.foreach_get("tangent", tangents)
    mesh.loops.foreach_get("bitangent_sign", signs)
    mesh.free_tangents()

    if matrix_world.is_negative:
        signs = -signs

    matrix = np.array(matrix_world, dtype=np.float32)

    return _normalised(tangents.reshape(-1, 3) @ matrix[:3, :3].T), signs


def attribute_is_readable(mesh: Mesh, name: str) -> bool:
    attribute = mesh.attributes.get(name)

    return (
        attribute is not None
        and attribute.domain in _ATTRIBUTE_DOMAINS
        and attribute.data_type in _ATTRIBUTE_FIELDS
    )


# Every attribute is read as RGBA, so each type gives an array of the same shape. A value with one component
# fills red, green and blue, so a float attribute reads as grey. Any other missing component is 1. UV maps can
# be read too, since Blender stores them as `FLOAT2` corner attributes. The second value is `True` if the
# attribute is on corners rather than points. If the attribute cannot be read, the result is `None` and `False`.
def read_attribute_rgba(mesh: Mesh, name: str) -> tuple[NDArray[np.float32] | None, bool]:
    if not name or not attribute_is_readable(mesh, name):
        return None, False

    attribute: Any = mesh.attributes[name]
    field, components = _ATTRIBUTE_FIELDS[attribute.data_type]
    count = len(attribute.data)

    raw = np.empty(count * components, dtype=np.float32)
    attribute.data.foreach_get(field, raw)

    values = np.ones((count, _RGBA), dtype=np.float32)

    if components == 1:
        values[:, 0:3] = raw.reshape(-1, 1)
    else:
        values[:, 0:components] = raw.reshape(-1, components)

    return np.ascontiguousarray(values.ravel(), dtype=np.float32), attribute.domain == "CORNER"


# `foreach_get` on `mesh.edges` or `mesh.loops` reads one element at a time through RNA, which takes over 100
# ms on a dense mesh. So each array is read from the attribute Blender keeps it in, which is a single copy.
def topology_arrays(mesh: Mesh) -> TopologyArrays:
    return TopologyArrays(
        _attribute_values(mesh, _POSITION_ATTRIBUTE, "vector", 3, np.float32),
        _attribute_values(mesh, _EDGE_VERTS_ATTRIBUTE, "value", 2, np.int32),
        _attribute_values(mesh, _CORNER_VERT_ATTRIBUTE, "value", 1, np.int32),
        _attribute_values(mesh, _CORNER_EDGE_ATTRIBUTE, "value", 1, np.int32),
    )


# The first corner of each face. Each face's corners run to the next
# face's first corner, because Blender keeps the corners in face order.
def face_starts(mesh: Mesh) -> NDArray[np.int32]:
    starts = np.empty(len(mesh.polygons), dtype=np.int32)
    mesh.polygons.foreach_get("loop_start", starts)

    return starts


# The two vertices of each sharp edge, as a flat array of pairs. A mesh with no sharp edge has no attribute.
def sharp_edge_vertices(mesh: Mesh) -> NDArray[np.int32]:
    attribute = mesh.attributes.get(_SHARP_EDGE_ATTRIBUTE)

    if attribute is None or attribute.domain != "EDGE" or attribute.data_type != "BOOLEAN":
        return np.empty(0, dtype=np.int32)

    sharp = np.empty(len(mesh.edges), dtype=bool)
    vertices = np.empty(len(mesh.edges) * 2, dtype=np.int32)
    attribute.data.foreach_get("value", sharp)
    mesh.edges.foreach_get("vertices", vertices)

    return np.ascontiguousarray(vertices.reshape(-1, 2)[sharp].ravel())


# `from_pydata` needs a Python list of every element, and is about three times slower than `foreach_set`
# on a dense mesh, so the arrays are written with `foreach_set` instead. The mesh must be empty.
def write_triangles(mesh: Mesh, positions: NDArray[np.float32], triangles: NDArray[Any]) -> None:
    mesh.vertices.add(len(positions) // 3)
    mesh.vertices.foreach_set("co", np.ascontiguousarray(positions, dtype=np.float32))
    mesh.loops.add(len(triangles))
    mesh.loops.foreach_set("vertex_index", np.ascontiguousarray(triangles, dtype=np.int32))
    mesh.polygons.add(len(triangles) // 3)
    mesh.polygons.foreach_set("loop_start", np.arange(0, len(triangles), 3, dtype=np.int32))
    mesh.update(calc_edges=True)


# Each target element takes the values of the source element its sources array names. Edges are rebuilt from the
# faces, so they have no source, and edge attributes are not copied. An attribute the target already has, such
# as `position`, is left alone, and so are Blender's internal attributes, whose names start with a full stop.
def copy_attributes(
    source: Mesh,
    target: Mesh,
    point_sources: NDArray[Any],
    corner_sources: NDArray[Any],
    face_sources: NDArray[Any],
    skipped: Collection[str] = (),
) -> None:
    sources = {"POINT": point_sources, "CORNER": corner_sources, "FACE": face_sources}

    for attribute in source.attributes:
        indices = sources.get(attribute.domain)
        fields = _COPIED_FIELDS.get(attribute.data_type)

        if (
            indices is None
            or fields is None
            or attribute.name.startswith(".")
            or attribute.name in skipped
            or target.attributes.get(attribute.name) is not None
        ):
            continue

        field, components, dtype = fields
        data: Any = cast(Any, attribute).data
        values = np.empty(len(data) * components, dtype=dtype)
        data.foreach_get(field, values)

        copied = target.attributes.new(attribute.name, attribute.data_type, attribute.domain)
        cast(Any, copied).data.foreach_set(field, np.ascontiguousarray(values.reshape(-1, components)[indices].ravel()))


def _uv_selection(mesh: Mesh, uv_layer: MeshUVLoopLayer) -> Any:
    collection = getattr(uv_layer, "vertex_selection", None)

    if collection is not None:
        return collection

    attribute = mesh.attributes.get(UV_SELECTION_ATTRIBUTE)

    if attribute is None or attribute.domain != "CORNER":
        return None

    return attribute.data


# Blender creates the pin and selection layers the first time they are used. If nothing
# has ever been pinned or selected, there is no layer, and every corner reads as `False`.
def _corner_flags(collection: Any, corner_count: int) -> NDArray[np.bool_]:
    flags = np.zeros(corner_count, dtype=bool)

    if collection is not None and len(collection) == corner_count:
        collection.foreach_get("value", flags)

    return flags


# If corner vectors have different lengths, interpolating between them biases
# the result towards the longer ones. Each vector is normalised to avoid that.
def _normalised(vectors: NDArray[np.float32]) -> NDArray[np.float32]:
    lengths = np.linalg.norm(vectors, axis=1, keepdims=True)
    np.divide(vectors, lengths, out=vectors, where=lengths > 0.0)

    return np.ascontiguousarray(vectors.ravel(), dtype=np.float32)


# A mesh with none of an attribute's elements has no such attribute, so the attribute reads as an empty array.
def _attribute_values(
    mesh: Mesh, name: str, field: str, components: int, dtype: type[np.generic],
) -> NDArray[Any]:
    attribute: Any = mesh.attributes.get(name)

    if attribute is None:
        return np.empty(0, dtype=dtype)

    values = np.empty(len(attribute.data) * components, dtype=dtype)
    attribute.data.foreach_get(field, values)

    return values
