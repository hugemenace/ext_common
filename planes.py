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


from bpy.types import Object
from typing import NamedTuple, Optional, cast
from bmesh.types import BMEdge, BMFace, BMVert
from mathutils import Matrix, Quaternion, Vector


DEGENERATE_EPSILON = 1e-9

_WORLD_AXES = (Vector((1.0, 0.0, 0.0)), Vector((0.0, 1.0, 0.0)), Vector((0.0, 0.0, 1.0)))


class Plane(NamedTuple):
    origin: Vector
    normal: Vector
    tangent: Vector


def normal_matrix(obj: Object) -> Matrix:
    return obj.matrix_world.inverted_safe().transposed().to_3x3()


def stable_tangent(normal: Vector) -> Vector:
    axis = min(_WORLD_AXES, key=lambda candidate: abs(normal.dot(candidate)))
    tangent = axis - normal * axis.dot(normal)

    return tangent.normalized()


# The `cross` stub also covers 2D vectors, so its return type includes the scalar 2D result. Every
# vector in this module is 3D, where `cross` always returns a vector, so the casts are safe.
def plane_bitangent(plane: Plane) -> Vector:
    return cast(Vector, plane.normal.cross(plane.tangent)).normalized()


# A matrix's Z axis is used as the plane's normal and its X axis as the tangent.
# Reading the 3D cursor's matrix this way avoids handling its rotation mode.
def plane_from_matrix(matrix: Matrix) -> Plane:
    basis = matrix.to_3x3().transposed()
    normal = basis[2].normalized()

    if normal.length_squared < DEGENERATE_EPSILON:
        return Plane(matrix.translation.copy(), Vector((0.0, 0.0, 1.0)), Vector((1.0, 0.0, 0.0)))

    axis = basis[0]
    tangent = axis - normal * axis.dot(normal)

    if tangent.length_squared < DEGENERATE_EPSILON:
        tangent = stable_tangent(normal)

    return Plane(matrix.translation.copy(), normal, tangent.normalized())


# A view rotation's Z axis points back toward the viewer, so a plane with that normal faces the screen.
# The view's X axis is used as the tangent, so the tangent runs horizontally across the screen.
def plane_facing_view(origin: Vector, view_rotation: Quaternion) -> Plane:
    normal = (view_rotation @ Vector((0.0, 0.0, 1.0))).normalized()
    tangent = (view_rotation @ Vector((1.0, 0.0, 0.0))).normalized()

    return Plane(origin.copy(), normal, tangent)


def project_onto_plane(plane: Plane, point: Vector) -> Vector:
    return point - plane.normal * (point - plane.origin).dot(plane.normal)


def ray_plane_intersection(plane: Plane, origin: Vector, direction: Vector) -> Optional[Vector]:
    alignment = direction.dot(plane.normal)

    if abs(alignment) < DEGENERATE_EPSILON:
        return None

    distance = (plane.origin - origin).dot(plane.normal) / alignment

    if distance < 0.0:
        return None

    return origin + direction * distance


def plane_from_face(obj: Object, face: BMFace) -> Optional[Plane]:
    origin = obj.matrix_world @ face.calc_center_median()
    normal = (normal_matrix(obj) @ face.normal).normalized()

    if normal.length_squared < DEGENERATE_EPSILON:
        return None

    return Plane(origin, normal, stable_tangent(normal))


def plane_from_edge(obj: Object, edge: BMEdge) -> Optional[Plane]:
    first, second = (obj.matrix_world @ vert.co for vert in edge.verts)
    span = second - first

    if span.length_squared < DEGENERATE_EPSILON:
        return None

    tangent = span.normalized()

    return Plane((first + second) / 2, _edge_normal(obj, edge, tangent), tangent)


def _edge_normal(obj: Object, edge: BMEdge, tangent: Vector) -> Vector:
    matrix = normal_matrix(obj)
    summed = Vector()

    for face in edge.link_faces:
        summed += (matrix @ face.normal).normalized()

    # A face normal is only perpendicular to the face's edges if the face is planar, so the averaged normal can
    # tilt along the edge. Removing the part of the normal along the edge keeps the whole edge in the plane.
    normal = summed - tangent * summed.dot(tangent)

    if normal.length_squared < DEGENERATE_EPSILON:
        return stable_tangent(tangent)

    return normal.normalized()


def plane_from_vertex(obj: Object, vert: BMVert) -> Plane:
    origin = obj.matrix_world @ vert.co
    normal = (normal_matrix(obj) @ vert.normal).normalized()

    if normal.length_squared < DEGENERATE_EPSILON:
        normal = Vector((0.0, 0.0, 1.0))

    return Plane(origin, normal, stable_tangent(normal))


def plane_from_three_vertices(obj: Object, verts: list[BMVert], view_direction: Vector) -> Optional[Plane]:
    first, second, third = (obj.matrix_world @ vert.co for vert in verts)

    return plane_from_three_points(first, second, third, view_direction)


def plane_from_three_points(first: Vector, second: Vector, third: Vector, view_direction: Vector) -> Optional[Plane]:
    normal = cast(Vector, (second - first).cross(third - first))

    if normal.length_squared < DEGENERATE_EPSILON:
        return None

    normal.normalize()

    if normal.dot(view_direction) < 0:
        normal.negate()

    return Plane((first + second + third) / 3, normal, stable_tangent(normal))


def rotate_plane(plane: Plane, axis: Vector, angle: float) -> Plane:
    rotation = Quaternion(axis, angle)

    return Plane(plane.origin, (rotation @ plane.normal).normalized(), (rotation @ plane.tangent).normalized())


def offset_plane(plane: Plane, distance: float) -> Plane:
    return Plane(plane.origin + plane.normal * distance, plane.normal, plane.tangent)


def plane_rotation(plane: Plane) -> Quaternion:
    up = _view_up(plane.normal)
    right = cast(Vector, up.cross(plane.normal))
    normal = plane.normal
    basis = Matrix(((right)[:], (up)[:], (normal)[:])).transposed()

    return basis.to_quaternion().normalized()


# This is the direction in the plane closest to world Z, which keeps a plane's rotation upright.
# If the normal is vertical, world Y is used instead, which matches Blender's top view.
def _view_up(normal: Vector) -> Vector:
    for axis in (Vector((0.0, 0.0, 1.0)), Vector((0.0, 1.0, 0.0))):
        up = axis - normal * normal.dot(axis)

        if up.length_squared >= DEGENERATE_EPSILON:
            return up.normalized()

    return Vector((0.0, 1.0, 0.0))
