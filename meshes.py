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
import bmesh

from collections import deque
from mathutils import Matrix, Vector
from typing import Any, Optional, Protocol, TypeVar
from bpy.types import Depsgraph, Mesh, MeshUVLoopLayer, Object
from contextlib import AbstractContextManager, contextmanager, nullcontext
from collections.abc import Callable, Generator, Hashable, Iterable, Sequence
from bmesh.types import BMEdge, BMesh, BMFace, BMVert, BMVertSeq, BMEdgeSeq, BMFaceSeq

from .edges import MARK_LAYERS


# This matches the default distance of Blender's Merge by Distance.
MERGE_DISTANCE = 0.0001

Element = TypeVar("Element", BMVert, BMEdge, BMFace)
Element_co = TypeVar("Element_co", BMVert, BMEdge, BMFace, covariant=True)
Item = TypeVar("Item", bound=Hashable)


class ElementSequence(Protocol[Element_co]):
    def __len__(self) -> int: ...
    def __getitem__(self, key: int, /) -> Element_co: ...


def get_object_mesh(obj: Object) -> Mesh:
    assert isinstance(obj.data, Mesh)

    return obj.data


def edit_bmesh(obj: Object, update_normals: bool = True, ensure_lookup_tables: bool = True) -> BMesh:
    bm = bmesh.from_edit_mesh(get_object_mesh(obj))

    if update_normals:
        bm.normal_update()

    if ensure_lookup_tables:
        bm.verts.ensure_lookup_table()
        bm.edges.ensure_lookup_table()
        bm.faces.ensure_lookup_table()

    return bm


def active_vertex(bm: BMesh) -> BMVert | None:
    return _active_element(bm, BMVert, bm.verts)


def active_edge(bm: BMesh) -> BMEdge | None:
    return _active_element(bm, BMEdge, bm.edges)


def active_face(bm: BMesh) -> BMFace | None:
    return _active_element(bm, BMFace, bm.faces)


# The elements that a mesh select mode from `polling.get_mesh_select_mode` selects.
def select_mode_elements(bm: BMesh, select_mode: str) -> BMVertSeq | BMEdgeSeq | BMFaceSeq:
    if select_mode == "VERTEX":
        return bm.verts

    if select_mode == "EDGE":
        return bm.edges

    return bm.faces


# Each group starts at the first element that is not yet in a group, and takes in the elements that `linked` reaches
# from it, breadth first. Only the given elements are grouped, so `linked` can return others, which are left out.
def linked_groups(elements: Sequence[Item], linked: Callable[[Item], Iterable[Item]]) -> list[list[Item]]:
    members = set(elements)
    grouped: set[Item] = set()
    groups: list[list[Item]] = []

    for start in elements:
        if start in grouped:
            continue

        group: list[Item] = []
        queue = deque([start])
        grouped.add(start)

        while queue:
            element = queue.popleft()
            group.append(element)

            for other in linked(element):
                if other in members and other not in grouped:
                    grouped.add(other)
                    queue.append(other)

        groups.append(group)

    return groups


def evaluated_mesh(depsgraph: Depsgraph, obj: Object) -> Optional[Mesh]:
    data = obj.evaluated_get(depsgraph).data

    return data if isinstance(data, Mesh) else None


# `to_mesh` applies every modifier, and for a dense mesh that is most of the time taken. So `timer`,
# if given, wraps only that step. The mesh is temporary, and it is freed when the block ends.
@contextmanager
def temporary_mesh(
    obj: Object,
    depsgraph: Depsgraph,
    timer: AbstractContextManager[object] | None = None,
) -> Generator[Mesh]:
    evaluated = obj.evaluated_get(depsgraph)

    with timer if timer is not None else nullcontext():
        mesh = evaluated.to_mesh()

    try:
        yield mesh
    finally:
        evaluated.to_mesh_clear()


# The object's evaluated mesh is checked, so a Triangulate modifier counts as triangulated.
def untriangulated_names(objects: Sequence[Object], depsgraph: Depsgraph) -> list[str]:
    names: list[str] = []

    for obj in objects:
        with temporary_mesh(obj, depsgraph) as mesh:
            if len(mesh.loops) != len(mesh.polygons) * 3:
                names.append(obj.name)

    return names


# An empty name means the active UV map.
def resolve_uv_layer(mesh: Mesh, name: str) -> Optional[MeshUVLoopLayer]:
    if name:
        return mesh.uv_layers.get(name)

    return mesh.uv_layers.active


# The mesh is not in edit mode, so this builds a `bmesh` of its own instead of using the edit-mode one.
def has_overlapping_vertices(mesh: Mesh) -> bool:
    bm = bmesh.new()
    bm.from_mesh(mesh)

    doubles = bmesh.ops.find_doubles(bm, verts=list(bm.verts), dist=MERGE_DISTANCE)
    overlapping = bool(doubles["targetmap"])

    bm.free()

    return overlapping


def select_mode_flags() -> tuple[bool, ...]:
    tool_settings = bpy.context.tool_settings
    assert tool_settings is not None

    return tuple(tool_settings.mesh_select_mode)


def has_selected_elements(obj: Object, sequence: str) -> bool:
    bm = bmesh.from_edit_mesh(get_object_mesh(obj))

    return any(element.select for element in getattr(bm, sequence))


def selected_vertex_indices(obj: Object) -> list[int]:
    bm = bmesh.from_edit_mesh(get_object_mesh(obj))
    bm.verts.index_update()

    return [vert.index for vert in bm.verts if vert.select]


def selected_edge_vertex_pairs(obj: Object) -> list[tuple[int, int]]:
    bm = bmesh.from_edit_mesh(get_object_mesh(obj))
    bm.verts.index_update()
    pairs = []

    for edge in bm.edges:
        if edge.select:
            first, second = sorted(vert.index for vert in edge.verts)
            pairs.append((first, second))

    return pairs


def selected_face_vertex_indices(obj: Object) -> list[tuple[int, ...]]:
    bm = bmesh.from_edit_mesh(get_object_mesh(obj))
    bm.verts.index_update()

    return [tuple(vert.index for vert in face.verts) for face in bm.faces if face.select]


def element_indices(elements: Sequence[Sequence[int]]) -> list[int]:
    return list(dict.fromkeys(index for element in elements for index in element))


def elements_share_vertices(elements: Sequence[Sequence[int]]) -> bool:
    return len(element_indices(elements)) != sum(len(element) for element in elements)


def vertex_coordinates(obj: Object, indices: Iterable[int]) -> dict[int, Vector]:
    bm = bmesh.from_edit_mesh(get_object_mesh(obj))
    bm.verts.ensure_lookup_table()

    return {index: bm.verts[index].co.copy() for index in indices}


def write_vertex_coordinates(obj: Object, coordinates: dict[int, Vector]) -> None:
    mesh = get_object_mesh(obj)
    bm = bmesh.from_edit_mesh(mesh)
    bm.verts.ensure_lookup_table()

    for index, coordinate in coordinates.items():
        bm.verts[index].co = coordinate

    # Moving vertices does not change the topology, so the update skips the destructive rebuild. A
    # modal operator writes on every event, and skipping the rebuild keeps a dense mesh responsive.
    bmesh.update_edit_mesh(mesh, destructive=False)


# Each shape key holds its own copy of every vertex position, so
# `shape_keys=True` offsets the keys as well, to keep them matching the mesh.
def offset_mesh_vertices(mesh: Mesh, offset: Vector) -> None:
    mesh.transform(Matrix.Translation((-offset)[:]), shape_keys=True)
    mesh.update()


def offset_edit_mesh_vertices(obj: Object, offset: Vector) -> None:
    mesh = get_object_mesh(obj)
    bm = bmesh.from_edit_mesh(mesh)

    for vert in bm.verts:
        vert.co -= offset

    bmesh.update_edit_mesh(mesh, destructive=False)


def clear_edge_marks(obj: Object) -> int:
    mesh = get_object_mesh(obj)
    bm = bmesh.from_edit_mesh(mesh)

    layers = bm.edges.layers.float
    marks = [layer for name in MARK_LAYERS.values() if (layer := layers.get(name)) is not None]
    cleared = 0

    for edge in bm.edges:
        if not edge.smooth or edge.seam or any(edge[mark] for mark in marks):
            cleared += 1

        edge.smooth = True
        edge.seam = False

        for mark in marks:
            edge[mark] = 0.0

    bmesh.update_edit_mesh(mesh)

    return cleared


def mark_selected_edges_sharp_and_seam(obj: Object) -> bool:
    mesh = get_object_mesh(obj)
    bm = bmesh.from_edit_mesh(mesh)
    selected = [edge for edge in bm.edges if edge.select]

    for edge in selected:
        # An edge is marked sharp by clearing its smooth flag.
        edge.smooth = False

    bmesh.update_edit_mesh(mesh)

    if selected:
        # Blender runs live unwrap from its own seam operator, so the
        # seam is marked with that operator instead of the edge's flag.
        bpy.ops.mesh.mark_seam(clear=False)

    return bool(selected)


# Each vertex is added once, however many of the elements use it,
# and the elements are rewritten to index into the new vertex list.
def lifted_geometry(
    elements: Sequence[tuple[str, Any]],
) -> tuple[list[Vector], list[tuple[int, int]], list[tuple[int, ...]]]:
    lifted: dict[BMVert, int] = {}
    edges: list[tuple[int, int]] = []
    faces: list[tuple[int, ...]] = []

    for kind, element in elements:
        indices = tuple(_lift_vertex(lifted, vert) for vert in _element_vertices(kind, element))

        if kind == "FACE":
            faces.append(indices)
        elif kind == "EDGE":
            edges.append((indices[0], indices[1]))

    return [vert.co.copy() for vert in lifted], edges, faces


# The active element is the most recent one of its type in the selection history. Box
# select and select all do not add to the history, so the selected element with the highest
# index is used instead. Reading the elements from the end needs their lookup table.
def _active_element(bm: BMesh, kind: type[Element], elements: ElementSequence[Element]) -> Element | None:
    # The stubs leave out iteration over the selection history, which Blender supports.
    history_elements = list(bm.select_history)  # pyright: ignore[reportArgumentType]
    history = (element for element in reversed(history_elements) if isinstance(element, kind))
    active = next(history, None)

    if active is not None:
        return active

    selected = (elements[index] for index in range(len(elements) - 1, -1, -1) if elements[index].select)

    return next(selected, None)


def _lift_vertex(lifted: dict[BMVert, int], vert: BMVert) -> int:
    if vert not in lifted:
        lifted[vert] = len(lifted)

    return lifted[vert]


def _element_vertices(kind: str, element: Any) -> Sequence[BMVert]:
    if kind == "VERT":
        return (element,)

    return element.verts
