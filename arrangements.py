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


from math import atan2
from mathutils import Vector
from collections.abc import Sequence
from typing import NamedTuple, Optional


# Resolving compares every pair of edges, and an interactive tool may resolve on every change. If
# there are more edges than this, the input is returned unchanged to keep a large drawing responsive.
MAXIMUM_RESOLVED_EDGES = 512

# The points are expected to be on a grid of the given cell size, so two points either
# match exactly or are clearly apart. The tolerance only needs to cover float error from
# the crossing calculation. It is a fraction of the cell size, so it scales with the grid.
ARRANGEMENT_TOLERANCE_FRACTION = 1e-4

ARRANGEMENT_EPSILON = 1e-12

MINIMUM_FACE_POINTS = 3


class Arrangement(NamedTuple):
    points: tuple[Vector, ...]
    edges: tuple[tuple[int, int], ...]
    faces: tuple[tuple[int, ...], ...]


EMPTY_ARRANGEMENT = Arrangement((), (), ())


# Every point must lie in the plane of the two axes, so the points are flattened onto those axes and resolved in 2D.
def resolve_arrangement(
    points: Sequence[Vector],
    edges: Sequence[tuple[int, int]],
    axes: tuple[Vector, Vector],
    cell: float,
    fill: bool,
) -> Arrangement:
    if len(edges) > MAXIMUM_RESOLVED_EDGES:
        return Arrangement(tuple(points), tuple(edges), ())

    tolerance = cell * ARRANGEMENT_TOLERANCE_FRACTION
    resolved = list(points)
    flat = [_flatten_point(point, axes) for point in points]

    # Edges can only be split at existing points, so a point is added at every crossing before the edges are split.
    _add_crossing_points(resolved, flat, list(edges), tolerance)

    split = _split_edges(flat, edges, tolerance)

    if not fill:
        return Arrangement(tuple(resolved), tuple(split), ())

    faces, bridges = _fill_regions(flat, split, tolerance)

    return Arrangement(tuple(resolved), tuple(split + bridges), tuple(faces))


def _flatten_point(point: Vector, axes: tuple[Vector, Vector]) -> Vector:
    return Vector((point.dot(axes[0]), point.dot(axes[1])))


def _register_point(points: list[Vector], flat: list[Vector], position: Vector, coord: Vector, tolerance: float) -> int:
    for index, existing in enumerate(flat):
        if (existing - coord).length_squared <= tolerance ** 2:
            return index

    points.append(position)
    flat.append(coord)

    return len(flat) - 1


def _add_crossing_points(
    points: list[Vector],
    flat: list[Vector],
    edges: list[tuple[int, int]],
    tolerance: float,
) -> None:
    for index, edge in enumerate(edges):
        for other in edges[index + 1:]:
            if set(edge) & set(other):
                continue

            parameter = _segment_crossing(
                flat[edge[0]], flat[edge[1]], flat[other[0]], flat[other[1]], tolerance)

            if parameter is None:
                continue

            _register_point(
                points, flat,
                points[edge[0]].lerp(points[edge[1]], parameter),
                flat[edge[0]].lerp(flat[edge[1]], parameter), tolerance)


def _segment_crossing(
    first: Vector,
    second: Vector,
    other_first: Vector,
    other_second: Vector,
    tolerance: float,
) -> Optional[float]:
    span = second - first
    other_span = other_second - other_first
    denominator = span.x * other_span.y - span.y * other_span.x

    # Parallel edges do not cross at a single point. If they overlap, `_split_edges`
    # splits each one at the other's end points, so no crossing point is needed.
    if abs(denominator) <= ARRANGEMENT_EPSILON:
        return None

    offset = other_first - first
    along = (offset.x * other_span.y - offset.y * other_span.x) / denominator
    across = (offset.x * span.y - offset.y * span.x) / denominator

    if not _inside_span(along, span.length, tolerance):
        return None

    if not _inside_span(across, other_span.length, tolerance):
        return None

    return along


def _inside_span(parameter: float, length: float, tolerance: float) -> bool:
    if length <= tolerance:
        return False

    margin = tolerance / length

    return margin < parameter < 1.0 - margin


def _point_on_segment(point: Vector, first: Vector, second: Vector, tolerance: float) -> Optional[float]:
    span = second - first
    length = span.length

    if length <= tolerance:
        return None

    parameter = (point - first).dot(span) / (length * length)

    if not _inside_span(parameter, length, tolerance):
        return None

    if ((first + span * parameter) - point).length_squared > tolerance ** 2:
        return None

    return parameter


def _split_edges(flat: list[Vector], edges: Sequence[tuple[int, int]], tolerance: float) -> list[tuple[int, int]]:
    split: list[tuple[int, int]] = []
    seen: set[frozenset[int]] = set()

    for first, second in edges:
        for pair in _edge_segments(flat, first, second, tolerance):
            key = frozenset(pair)

            if len(key) < 2 or key in seen:
                continue

            seen.add(key)
            split.append(pair)

    return split


def _edge_segments(flat: list[Vector], first: int, second: int, tolerance: float) -> list[tuple[int, int]]:
    cuts = [(0.0, first), (1.0, second)]

    for index, point in enumerate(flat):
        if index in (first, second):
            continue

        parameter = _point_on_segment(point, flat[first], flat[second], tolerance)

        if parameter is not None:
            cuts.append((parameter, index))

    cuts.sort(key=lambda cut: cut[0])

    return [(cuts[index][1], cuts[index + 1][1]) for index in range(len(cuts) - 1)]


def _fill_regions(
    flat: list[Vector],
    edges: list[tuple[int, int]],
    tolerance: float,
) -> tuple[list[tuple[int, ...]], list[tuple[int, int]]]:
    core = _prune_dangling(edges)
    faces, boundaries = _classify_loops(flat, _trace_loops(flat, core), tolerance)
    holes = _assign_holes(flat, faces, boundaries, _vertex_components(core))
    filled: list[tuple[int, ...]] = []
    bridges: list[tuple[int, int]] = []
    known = list(edges)

    for index, loop in enumerate(faces):
        _split_region(flat, loop, holes[index], known, bridges, filled, tolerance)

    return filled, bridges


# An enclosed region is traced counter-clockwise and the outside boundary of a shape is traced
# clockwise, so the sign of the area tells them apart. Every face therefore has the same winding.
def _classify_loops(
    flat: list[Vector],
    loops: list[tuple[int, ...]],
    tolerance: float,
) -> tuple[list[tuple[int, ...]], list[tuple[int, ...]]]:
    faces: list[tuple[int, ...]] = []
    boundaries: list[tuple[int, ...]] = []

    for loop in loops:
        area = _signed_area(flat, loop)

        if len(loop) < MINIMUM_FACE_POINTS or abs(area) <= tolerance ** 2:
            continue

        if area > 0.0:
            faces.append(loop)
        else:
            boundaries.append(loop)

    return faces, boundaries


# An edge with a loose end cannot be part of a face's outline, and tracing would only walk along it and
# back. Those edges are removed before tracing, but they are still kept as plain edges in the result.
def _prune_dangling(edges: list[tuple[int, int]]) -> list[tuple[int, int]]:
    remaining = list(edges)

    while True:
        degrees: dict[int, int] = {}

        for first, second in remaining:
            degrees[first] = degrees.get(first, 0) + 1
            degrees[second] = degrees.get(second, 0) + 1

        kept = [edge for edge in remaining if degrees[edge[0]] > 1 and degrees[edge[1]] > 1]

        if len(kept) == len(remaining):
            return kept

        remaining = kept


# Each edge is walked in both directions, always turning as
# tightly as possible, which traces the outline of every region.
def _trace_loops(flat: list[Vector], edges: list[tuple[int, int]]) -> list[tuple[int, ...]]:
    neighbours = _sorted_adjacency(flat, edges)
    darts = {(first, second) for first, second in edges}
    darts |= {(second, first) for first, second in edges}
    loops: list[tuple[int, ...]] = []

    while darts:
        dart = next(iter(darts))
        loop: list[int] = []

        while dart in darts:
            darts.remove(dart)
            loop.append(dart[0])
            ring = neighbours[dart[1]]
            dart = (dart[1], ring[(ring.index(dart[0]) - 1) % len(ring)])

        loops.append(tuple(loop))

    return loops


def _adjacency(edges: list[tuple[int, int]]) -> dict[int, list[int]]:
    neighbours: dict[int, list[int]] = {}

    for first, second in edges:
        neighbours.setdefault(first, []).append(second)
        neighbours.setdefault(second, []).append(first)

    return neighbours


def _sorted_adjacency(flat: list[Vector], edges: list[tuple[int, int]]) -> dict[int, list[int]]:
    neighbours = _adjacency(edges)

    for vertex, ring in neighbours.items():
        ring.sort(key=lambda other: atan2(flat[other].y - flat[vertex].y, flat[other].x - flat[vertex].x))

    return neighbours


def _vertex_components(edges: list[tuple[int, int]]) -> dict[int, int]:
    neighbours = _adjacency(edges)
    components: dict[int, int] = {}
    label = 0

    for start in neighbours:
        if start in components:
            continue

        pending = [start]
        components[start] = label

        while pending:
            for other in neighbours[pending.pop()]:
                if other not in components:
                    components[other] = label
                    pending.append(other)

        label += 1

    return components


def _signed_area(flat: list[Vector], loop: Sequence[int]) -> float:
    total = 0.0

    for first, second in loop_pairs(loop):
        total += flat[first].x * flat[second].y - flat[second].x * flat[first].y

    return total / 2.0


def _assign_holes(
    flat: list[Vector],
    faces: list[tuple[int, ...]],
    boundaries: list[tuple[int, ...]],
    components: dict[int, int],
) -> dict[int, list[tuple[int, ...]]]:
    holes: dict[int, list[tuple[int, ...]]] = {index: [] for index in range(len(faces))}

    for boundary in boundaries:
        host = _smallest_containing_face(flat, faces, boundary, components)

        if host is not None:
            holes[host].append(boundary)

    return holes


def _smallest_containing_face(
    flat: list[Vector],
    faces: list[tuple[int, ...]],
    boundary: tuple[int, ...],
    components: dict[int, int],
) -> Optional[int]:
    point = flat[boundary[0]]
    host = None
    smallest = 0.0

    for index, loop in enumerate(faces):
        # A boundary touches the faces of its own shape, so only the faces of other shapes can contain it as a hole.
        if components[loop[0]] == components[boundary[0]]:
            continue

        if not _point_in_loop(flat, loop, point):
            continue

        area = abs(_signed_area(flat, loop))

        if host is None or area < smallest:
            host = index
            smallest = area

    return host


def _point_in_loop(flat: list[Vector], loop: Sequence[int], point: Vector) -> bool:
    inside = False

    for first, second in loop_pairs(loop):
        start = flat[first]
        end = flat[second]

        if (start.y > point.y) == (end.y > point.y):
            continue

        if point.x < start.x + (point.y - start.y) / (end.y - start.y) * (end.x - start.x):
            inside = not inside

    return inside


# Blender removes a face that uses the same vertex twice, so a face with a hole cannot be joined to
# the hole by a single bridge edge. Two bridge edges split the face into two ordinary faces instead.
def _split_region(
    flat: list[Vector],
    outer: Sequence[int],
    holes: list[tuple[int, ...]],
    known: list[tuple[int, int]],
    bridges: list[tuple[int, int]],
    filled: list[tuple[int, ...]],
    tolerance: float,
) -> None:
    if not holes:
        filled.append(tuple(outer))

        return

    hole = max(holes, key=lambda loop: abs(_signed_area(flat, loop)))
    remaining = [loop for loop in holes if loop is not hole]
    pair = _bridge_pair(flat, outer, hole, known, tolerance)

    if pair is None:
        return

    for outer_index, hole_index in pair:
        known.append((outer[outer_index], hole[hole_index]))
        bridges.append((outer[outer_index], hole[hole_index]))

    for loop in _spliced_loops(outer, hole, pair[0], pair[1]):
        contained = [other for other in remaining if _point_in_loop(flat, loop, flat[other[0]])]

        _split_region(flat, loop, contained, known, bridges, filled, tolerance)


# The first bridge is the shortest clear one, and the second is the clear one furthest from it.
# Bridges that are far apart split the face into two similar parts, to avoid a thin sliver.
def _bridge_pair(
    flat: list[Vector],
    outer: Sequence[int],
    hole: Sequence[int],
    known: list[tuple[int, int]],
    tolerance: float,
) -> Optional[tuple[tuple[int, int], tuple[int, int]]]:
    candidates = [
        (outer_index, hole_index)
        for outer_index in range(len(outer))
        for hole_index in range(len(hole))
        if _bridge_is_clear(flat, outer, hole, outer[outer_index], hole[hole_index], known, tolerance)
    ]

    if not candidates:
        return None

    first = min(candidates, key=lambda pair: _bridge_span(flat, outer, hole, pair).length_squared)
    origin = _bridge_midpoint(flat, outer, hole, first)
    apart = [
        pair for pair in candidates
        if pair[0] != first[0] and pair[1] != first[1]
        and not _bridges_cross(flat, outer, hole, first, pair, tolerance)
    ]

    if not apart:
        return None

    second = max(apart, key=lambda pair: (_bridge_midpoint(flat, outer, hole, pair) - origin).length_squared)

    return first, second


def _bridge_span(flat: list[Vector], outer: Sequence[int], hole: Sequence[int], pair: tuple[int, int]) -> Vector:
    return flat[hole[pair[1]]] - flat[outer[pair[0]]]


def _bridge_midpoint(flat: list[Vector], outer: Sequence[int], hole: Sequence[int], pair: tuple[int, int]) -> Vector:
    return (flat[outer[pair[0]]] + flat[hole[pair[1]]]) * 0.5


def _bridges_cross(
    flat: list[Vector],
    outer: Sequence[int],
    hole: Sequence[int],
    first: tuple[int, int],
    second: tuple[int, int],
    tolerance: float,
) -> bool:
    crossing = _segment_crossing(
        flat[outer[first[0]]], flat[hole[first[1]]],
        flat[outer[second[0]]], flat[hole[second[1]]], tolerance)

    return crossing is not None


# A bridge must not cross an edge or pass through a vertex. The crossing test skips the
# edges that share one of its ends, so a bridge could still leave the face at one of its
# ends. Checking that its midpoint lies inside the face and outside the hole rules that out.
def _bridge_is_clear(
    flat: list[Vector],
    outer: Sequence[int],
    hole: Sequence[int],
    start: int,
    end: int,
    known: list[tuple[int, int]],
    tolerance: float,
) -> bool:
    for first, second in known:
        if first in (start, end) or second in (start, end):
            continue

        if _segment_crossing(flat[start], flat[end], flat[first], flat[second], tolerance) is not None:
            return False

    for index, point in enumerate(flat):
        if index not in (start, end) and _point_on_segment(point, flat[start], flat[end], tolerance) is not None:
            return False

    midpoint = (flat[start] + flat[end]) * 0.5

    return _point_in_loop(flat, outer, midpoint) and not _point_in_loop(flat, hole, midpoint)


def _spliced_loops(
    outer: Sequence[int],
    hole: Sequence[int],
    first: tuple[int, int],
    second: tuple[int, int],
) -> tuple[tuple[int, ...], tuple[int, ...]]:
    return (
        tuple(_loop_arc(outer, first[0], second[0]) + _loop_arc(hole, second[1], first[1])),
        tuple(_loop_arc(outer, second[0], first[0]) + _loop_arc(hole, first[1], second[1])),
    )


def _loop_arc(loop: Sequence[int], start: int, end: int) -> list[int]:
    steps = (end - start) % len(loop)

    return [loop[(start + step) % len(loop)] for step in range(steps + 1)]


def loop_pairs(loop: Sequence[int]) -> list[tuple[int, int]]:
    return [(loop[index], loop[(index + 1) % len(loop)]) for index in range(len(loop))]
