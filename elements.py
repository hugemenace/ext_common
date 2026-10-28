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

from mathutils import Vector
from bpy.types import Object
from bmesh.types import BMFace
from typing import Any, Optional

from .meshes import get_object_mesh
from .attributes import active_domain
from .polygons import polygon_center_on_plane
from .planes import Plane, normal_matrix, plane_from_edge, plane_from_face, plane_from_vertex


def element_center(obj: Object, kind: str, element: Any) -> Vector:
    matrix = obj.matrix_world

    if kind == "FACE":
        return _face_center(obj, element)

    if kind == "EDGE":
        first, second = (matrix @ vert.co for vert in element.verts)

        return (first + second) / 2

    return matrix @ element.co


# The median of a concave face's corners can lie outside the face, so this uses the point deepest inside
# the face instead. The median is used as the plane's origin, and as the centre if that search fails.
def _face_center(obj: Object, face: BMFace) -> Vector:
    matrix = obj.matrix_world
    median = matrix @ face.calc_center_median()
    coords = [matrix @ vert.co for vert in face.verts]
    normal = (normal_matrix(obj) @ face.normal).normalized()
    center = polygon_center_on_plane(coords, median, normal)

    if center is None:
        return median

    return center


# The selection is read in the active select mode's domain, so a
# selected face gives one centre instead of one for each of its corners.
def selected_element_centers(obj: Object) -> list[Vector]:
    domain = active_domain()
    bm = bmesh.from_edit_mesh(get_object_mesh(obj))

    return [
        element_center(obj, domain.kind, element)
        for element in getattr(bm, domain.sequence)
        if element.select and not element.hide
    ]


def element_plane(obj: Object, kind: str, element: Any) -> Optional[Plane]:
    if kind == "FACE":
        return plane_from_face(obj, element)

    if kind == "EDGE":
        return plane_from_edge(obj, element)

    return plane_from_vertex(obj, element)


def element_radius(obj: Object, kind: str, element: Any) -> float:
    matrix = obj.matrix_world

    if kind == "FACE":
        center = element_center(obj, kind, element)

        return max((matrix @ vert.co - center).length for vert in element.verts)

    if kind == "EDGE":
        first, second = (matrix @ vert.co for vert in element.verts)

        return (second - first).length / 2

    return 0.0
