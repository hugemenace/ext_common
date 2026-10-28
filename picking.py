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


import bmesh

from math import cos, sin, tau
from mathutils import Matrix, Vector
from collections.abc import Sequence
from mathutils.bvhtree import BVHTree
from typing import Any, NamedTuple, Optional, cast
from bmesh.types import BMEdge, BMesh, BMFace, BMVert
from bpy.types import Context, Object, Region, RegionView3D
from bpy_extras.view3d_utils import location_3d_to_region_2d, region_2d_to_origin_3d, region_2d_to_vector_3d

from .meshes import get_object_mesh
from .polling import ctx_is_edit_mesh_mode


SEARCH_RING_RADII = (0.4, 0.7, 1.0)

VERTEX_PIXEL_THRESHOLD = 32

SEARCH_RING_SAMPLES = 16

EDGE_PIXEL_THRESHOLD = 16


class PickMesh(NamedTuple):
    bm: BMesh
    bvh: BVHTree
    owns_bmesh: bool


# The stubs declare `FromBMesh` as returning `None`, but Blender returns the tree.
def bvh_tree(bm: BMesh) -> BVHTree:
    return cast(BVHTree, BVHTree.FromBMesh(bm))


def build_pick_mesh(context: Context, obj: Object) -> PickMesh:
    if ctx_is_edit_mesh_mode(context):
        bm = bmesh.from_edit_mesh(get_object_mesh(obj))
        owns_bmesh = False

        bm.verts.ensure_lookup_table()
        bm.edges.ensure_lookup_table()
        bm.faces.ensure_lookup_table()

        return PickMesh(bm, bvh_tree(bm), owns_bmesh)

    depsgraph = context.evaluated_depsgraph_get()
    evaluated_obj = obj.evaluated_get(depsgraph)
    evaluated_mesh = evaluated_obj.to_mesh()

    bm = bmesh.new()
    bm.from_mesh(evaluated_mesh)

    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    pick_mesh = PickMesh(bm, bvh_tree(bm), owns_bmesh=True)

    evaluated_obj.to_mesh_clear()

    return pick_mesh


def free_pick_mesh(pick_mesh: PickMesh) -> None:
    if pick_mesh.owns_bmesh:
        pick_mesh.bm.free()


def unwrap_grab_coord(region: Region, coord: tuple[float, float]) -> tuple[float, float]:
    return (
        _unwrap_grab_value(coord[0], region.width),
        _unwrap_grab_value(coord[1], region.height),
    )


def _unwrap_grab_value(value: float, size: int) -> float:
    span = size - 1

    if span <= 0:
        return value

    return value % span


def mouse_ray(region: Region, region_3d: RegionView3D, coord: tuple[float, float]) -> tuple[Vector, Vector]:
    origin = region_2d_to_origin_3d(region, region_3d, coord)
    direction = region_2d_to_vector_3d(region, region_3d, coord).normalized()

    return origin, direction


def _mouse_ray_local(
    matrix_inverted: Matrix,
    region: Region,
    region_3d: RegionView3D,
    coord: tuple[float, float],
) -> tuple[Vector, Vector]:
    origin, direction = mouse_ray(region, region_3d, coord)

    return matrix_inverted @ origin, (matrix_inverted.to_3x3() @ direction).normalized()


def pick_element(
    pick_mesh: PickMesh,
    obj: Object,
    region: Region,
    region_3d: RegionView3D,
    coord: tuple[float, float],
    scale: float,
) -> Optional[tuple[str, Any]]:
    matrix_inverted = obj.matrix_world.inverted()
    face = _raycast_face(pick_mesh, matrix_inverted, region, region_3d, coord)

    if face is not None:
        element = _nearest_element((face,), obj, region, region_3d, coord, scale)

        if element is not None:
            return element

        return ("FACE", face)

    faces = _surrounding_faces(pick_mesh, matrix_inverted, region, region_3d, coord, scale)

    return _nearest_element(faces, obj, region, region_3d, coord, scale)


def _raycast_face(
    pick_mesh: PickMesh,
    matrix_inverted: Matrix,
    region: Region,
    region_3d: RegionView3D,
    coord: tuple[float, float],
) -> Optional[BMFace]:
    origin, direction = _mouse_ray_local(matrix_inverted, region, region_3d, coord)
    _, _, index, _ = pick_mesh.bvh.ray_cast(origin, direction)

    if index is None:
        return None

    face = pick_mesh.bm.faces[index]
    if face.hide:
        return None

    return face


# If the cursor is just off the object, the ray misses but the geometry is still
# close. This casts rays in rings around the cursor to collect the nearby faces.
# Each ray returns the frontmost face it hits, so occluded faces are not collected.
def _surrounding_faces(
    pick_mesh: PickMesh,
    matrix_inverted: Matrix,
    region: Region,
    region_3d: RegionView3D,
    coord: tuple[float, float],
    scale: float,
) -> list[BMFace]:
    faces = []

    for sample in _ring_coords(coord, VERTEX_PIXEL_THRESHOLD * scale):
        face = _raycast_face(pick_mesh, matrix_inverted, region, region_3d, sample)

        if face is not None and face not in faces:
            faces.append(face)

    return faces


def _ring_coords(coord: tuple[float, float], radius: float) -> list[tuple[float, float]]:
    samples = []

    for factor in SEARCH_RING_RADII:
        for index in range(SEARCH_RING_SAMPLES):
            angle = tau * index / SEARCH_RING_SAMPLES
            samples.append((coord[0] + cos(angle) * radius * factor, coord[1] + sin(angle) * radius * factor))

    return samples


def _nearest_element(
    faces: Sequence[BMFace],
    obj: Object,
    region: Region,
    region_3d: RegionView3D,
    coord: tuple[float, float],
    scale: float,
) -> Optional[tuple[str, Any]]:
    if not faces:
        return None

    mouse = Vector(coord)
    projections = {}

    for face in faces:
        projections.update(_projected_verts(region, region_3d, obj, face))

    vert = _nearest_vert(projections, mouse, VERTEX_PIXEL_THRESHOLD * scale)
    if vert is not None:
        return ("VERT", vert)

    edge = _nearest_edge(projections, mouse, faces, EDGE_PIXEL_THRESHOLD * scale)
    if edge is not None:
        return ("EDGE", edge)

    return None


def _projected_verts(region: Region, region_3d: RegionView3D, obj: Object, face: BMFace) -> dict[BMVert, Vector]:
    projections = {}

    for vert in face.verts:
        projected = location_3d_to_region_2d(region, region_3d, obj.matrix_world @ vert.co)

        if projected is not None:
            projections[vert] = projected

    return projections


def _nearest_vert(projections: dict[BMVert, Vector], mouse: Vector, threshold: float) -> Optional[BMVert]:
    best = None
    best_distance = threshold

    for vert, projected in projections.items():
        distance = (projected - mouse).length

        if distance <= best_distance:
            best = vert
            best_distance = distance

    return best


def _nearest_edge(
    projections: dict[BMVert, Vector],
    mouse: Vector,
    faces: Sequence[BMFace],
    threshold: float,
) -> Optional[BMEdge]:
    best = None
    best_distance = threshold

    for face in faces:
        for edge in face.edges:
            first, second = edge.verts

            if first not in projections or second not in projections:
                continue

            distance = _point_segment_distance(mouse, projections[first], projections[second])

            if distance <= best_distance:
                best = edge
                best_distance = distance

    return best


def _point_segment_distance(point: Vector, start: Vector, end: Vector) -> float:
    span = end - start

    if span.length_squared == 0:
        return (point - start).length

    factor = max(0.0, min(1.0, (point - start).dot(span) / span.length_squared))

    return (point - (start + span * factor)).length
