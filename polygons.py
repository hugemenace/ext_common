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


from itertools import count
from mathutils import Vector
from math import ceil, inf, sqrt
from heapq import heappop, heappush
from collections.abc import Sequence
from typing import NamedTuple, Optional, cast

from .planes import DEGENERATE_EPSILON, stable_tangent


# This module is a port of polylabel, published by Mapbox at https://github.com/mapbox/polylabel.
# It finds the point inside a polygon that is furthest from every edge. Its licence follows.
#
# ISC License
#
# Copyright (c) 2026 Mapbox
#
# Permission to use, copy, modify, and/or distribute this software for any purpose with or without fee is
# hereby granted, provided that the above copyright notice and this permission notice appear in all copies.
#
# THE SOFTWARE IS PROVIDED "AS IS" AND ISC DISCLAIMS ALL WARRANTIES WITH REGARD TO THIS SOFTWARE
# INCLUDING ALL IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS. IN NO EVENT SHALL ISC BE LIABLE
# FOR ANY SPECIAL, DIRECT, INDIRECT, OR CONSEQUENTIAL DAMAGES OR ANY DAMAGES WHATSOEVER RESULTING
# FROM LOSS OF USE, DATA OR PROFITS, WHETHER IN AN ACTION OF CONTRACT, NEGLIGENCE OR OTHER
# TORTIOUS ACTION, ARISING OUT OF OR IN CONNECTION WITH THE USE OR PERFORMANCE OF THIS SOFTWARE.


_CELL_DIAGONAL_FACTOR = sqrt(2)

# The search stops if no cell can improve on the best distance by more than this. It is a fraction of the
# polygon's size instead of a fixed distance, so a large polygon and a small one take the same effort.
_PRECISION_FRACTION = 0.002


class _Cell(NamedTuple):
    x: float
    y: float
    half_size: float
    distance: float
    potential: float


# A cell is a square of the search area, scored by its centre's distance from the outline. Its potential adds
# half the square's diagonal to that distance, which is the highest distance any point in the cell can have.
def _build_cell(x: float, y: float, half_size: float, polygon: Sequence[Vector]) -> _Cell:
    distance = _signed_distance_to_polygon(x, y, polygon)

    return _Cell(x, y, half_size, distance, distance + half_size * _CELL_DIAGONAL_FACTOR)


# This returns the point furthest inside the polygon, which is the centre of the largest circle
# that fits inside it. Unlike the average of the corners, this point is always inside the polygon.
def _polygon_visual_center(polygon: Sequence[Vector]) -> Optional[Vector]:
    if len(polygon) < 3:
        return None

    min_x = min(point.x for point in polygon)
    min_y = min(point.y for point in polygon)
    width = max(point.x for point in polygon) - min_x
    height = max(point.y for point in polygon) - min_y
    cell_size = min(width, height)

    if cell_size < DEGENERATE_EPSILON:
        return None

    precision = max(width, height) * _PRECISION_FRACTION
    best = _starting_cell(polygon, min_x + width / 2, min_y + height / 2)
    queue: list[tuple[float, int, _Cell]] = []
    insertion_order = count()

    for cell in _covering_cells(polygon, min_x, min_y, width, height, cell_size):
        heappush(queue, (-cell.potential, next(insertion_order), cell))

    # The queue returns the cell with the highest potential first. Splitting a cell gives four smaller cells with
    # lower potentials, so if the first cell in the queue cannot improve on the best distance, no later cell can.
    while queue:
        _, _, cell = heappop(queue)

        if cell.distance > best.distance:
            best = cell

        if cell.potential - best.distance <= precision:
            break

        half_size = cell.half_size / 2

        for x, y in _quadrant_centers(cell, half_size):
            child = _build_cell(x, y, half_size, polygon)
            heappush(queue, (-child.potential, next(insertion_order), child))

    return Vector((best.x, best.y))


def _covering_cells(
    polygon: Sequence[Vector],
    min_x: float,
    min_y: float,
    width: float,
    height: float,
    cell_size: float,
) -> list[_Cell]:
    half_size = cell_size / 2
    columns = max(1, ceil(width / cell_size))
    rows = max(1, ceil(height / cell_size))

    return [
        _build_cell(min_x + column * cell_size + half_size, min_y + row * cell_size + half_size, half_size, polygon)
        for column in range(columns)
        for row in range(rows)
    ]


def _quadrant_centers(cell: _Cell, half_size: float) -> tuple[tuple[float, float], ...]:
    return (
        (cell.x - half_size, cell.y - half_size),
        (cell.x + half_size, cell.y - half_size),
        (cell.x - half_size, cell.y + half_size),
        (cell.x + half_size, cell.y + half_size),
    )


# The search compares every cell against the best one so far, so it starts from
# whichever of the centroid and the centre of the bounds is further inside.
def _starting_cell(polygon: Sequence[Vector], bounds_x: float, bounds_y: float) -> _Cell:
    centroid = _centroid_cell(polygon)
    bounds = _build_cell(bounds_x, bounds_y, 0.0, polygon)

    return max(centroid, bounds, key=lambda cell: cell.distance)


# The centroid is each sum divided by six times the area. The cross products add
# up to twice the area, so adding each one three times gives six times the area.
def _centroid_cell(polygon: Sequence[Vector]) -> _Cell:
    area = 0.0
    x = 0.0
    y = 0.0
    previous = polygon[-1]

    for point in polygon:
        cross = point.x * previous.y - previous.x * point.y
        x += (point.x + previous.x) * cross
        y += (point.y + previous.y) * cross
        area += cross * 3
        previous = point

    if area != 0.0:
        centroid = _build_cell(x / area, y / area, 0.0, polygon)

        if centroid.distance >= 0.0:
            return centroid

    # A hooked shape can put the centroid outside the polygon, so the first corner
    # is used instead, because a point on the outline is better than one outside it.
    return _build_cell(polygon[0].x, polygon[0].y, 0.0, polygon)


# The distance is positive inside the outline and negative outside
# it. One pass over the edges finds both the distance and the sign.
def _signed_distance_to_polygon(x: float, y: float, polygon: Sequence[Vector]) -> float:
    inside = False
    nearest_squared = inf
    previous = polygon[-1]

    for point in polygon:
        spans_ray = (point.y > y) != (previous.y > y)

        if spans_ray and x < (previous.x - point.x) * (y - point.y) / (previous.y - point.y) + point.x:
            inside = not inside

        nearest_squared = min(nearest_squared, _segment_distance_squared(x, y, point, previous))
        previous = point

    return sqrt(nearest_squared) if inside else -sqrt(nearest_squared)


def _segment_distance_squared(x: float, y: float, start: Vector, end: Vector) -> float:
    span_x = end.x - start.x
    span_y = end.y - start.y
    nearest_x = start.x
    nearest_y = start.y

    if span_x != 0.0 or span_y != 0.0:
        factor = ((x - start.x) * span_x + (y - start.y) * span_y) / (span_x * span_x + span_y * span_y)

        if factor > 1.0:
            nearest_x = end.x
            nearest_y = end.y
        elif factor > 0.0:
            nearest_x += span_x * factor
            nearest_y += span_y * factor

    return (x - nearest_x) ** 2 + (y - nearest_y) ** 2


# The search works in 2D, so each corner is flattened onto two axes in
# the plane, and the result is converted back to 3D with the same axes.
def polygon_center_on_plane(coords: Sequence[Vector], origin: Vector, normal: Vector) -> Optional[Vector]:
    if len(coords) < 3:
        return None

    tangent = stable_tangent(normal)
    bitangent = cast(Vector, normal.cross(tangent)).normalized()
    flattened = [Vector(((point - origin).dot(tangent), (point - origin).dot(bitangent))) for point in coords]
    center = _polygon_visual_center(flattened)

    if center is None:
        return None

    return origin + tangent * center.x + bitangent * center.y
