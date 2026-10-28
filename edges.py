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


from typing import Literal
from collections import Counter, deque
from bmesh.types import BMesh, BMVert, BMEdge
from collections.abc import Iterable, Sequence


EdgeMark = Literal["CREASE", "BEVEL", "SEAM", "SHARP"]

EDGE_MARKS: tuple[EdgeMark, ...] = ("CREASE", "BEVEL", "SEAM", "SHARP")

# Crease and bevel weight are float layers that Blender only
# adds when they are first used, so either layer may be missing.
MARK_LAYERS: dict[EdgeMark, str] = {"CREASE": "crease_edge", "BEVEL": "bevel_weight_edge"}

# A face with no area has a zero-length normal, so the angle across its edges is undefined.
DEGENERATE_NORMAL_LENGTH = 0.0001


def edge_face_angle(edge: BMEdge, absolute: bool = False) -> float | None:
    if len(edge.link_faces) != 2:
        return None

    if any(face.normal.length < DEGENERATE_NORMAL_LENGTH for face in edge.link_faces):
        return None

    angle = edge.calc_face_angle_signed()

    return abs(angle) if absolute else angle


# The stubs type `other_vert` as optional, because it returns `None` for a vertex that is not on the edge.
def other_vert(edge: BMEdge, vert: BMVert) -> BMVert:
    other = edge.other_vert(vert)
    assert other is not None

    return other


# Seams and sharp edges read as `1.0` when marked and `0.0` when not.
def edge_mark_value(bm: BMesh, edge: BMEdge, mark: EdgeMark) -> float:
    if mark == "SEAM":
        return float(edge.seam)

    if mark == "SHARP":
        return float(not edge.smooth)

    layer = bm.edges.layers.float.get(MARK_LAYERS[mark])

    return 0.0 if layer is None else edge[layer]


def edge_marks(bm: BMesh, edge: BMEdge) -> set[EdgeMark]:
    return {mark for mark in EDGE_MARKS if edge_mark_value(bm, edge, mark) > 0.0}


# Each group grows from one of the given edges through the selected edges that share a vertex with it.
def selected_edge_groups(edges: Iterable[BMEdge]) -> list[list[BMEdge]]:
    visited: set[BMEdge] = set()
    groups: list[list[BMEdge]] = []

    for start in edges:
        if start in visited:
            continue

        group: list[BMEdge] = []
        stack = [start]

        while stack:
            edge = stack.pop()

            if edge in visited:
                continue

            visited.add(edge)
            group.append(edge)

            for vert in edge.verts:
                stack.extend(other for other in vert.link_edges if other.select and other not in visited)

        groups.append(group)

    return groups


# The end of a group is an edge that touches only one other edge of the group. A
# group that forms a closed loop has no end, so its first edge is used instead.
def group_end_edges(groups: Iterable[Sequence[BMEdge]]) -> set[BMEdge]:
    ends: set[BMEdge] = set()

    for group in groups:
        if not group:
            continue

        members = set(group)
        end = next((edge for edge in group if _touching(edge, members) == 1), group[0])
        ends.add(end)

    return ends


# An edge with an end that no other edge of the set reaches cannot be part of a closed
# loop. Removing it can leave another such edge, so they are removed until none are left.
def closed_loop_edges(edges: Iterable[BMEdge]) -> set[BMEdge]:
    remaining = set(edges)
    degree = Counter(vert for edge in remaining for vert in edge.verts)
    queue = deque(edge for edge in remaining if any(degree[vert] == 1 for vert in edge.verts))

    while queue:
        edge = queue.popleft()

        if edge not in remaining:
            continue

        remaining.remove(edge)

        for vert in edge.verts:
            degree[vert] -= 1

            if degree[vert] == 1:
                queue.extend(other for other in vert.link_edges if other in remaining)

    return remaining


def _touching(edge: BMEdge, members: set[BMEdge]) -> int:
    return sum(1 for vert in edge.verts for other in vert.link_edges if other is not edge and other in members)
