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

from typing import TypedDict
from numpy.typing import NDArray
from collections.abc import Sequence

from .predict_shared import EditMeshAnalyzer, MODE_EDGE, MODE_FACE, MODE_VERT, EDGES, FACES, MESH, SELECTION, VERTICES


class MeshData(TypedDict):
    vert_co: NDArray[np.float32]
    vert_select: NDArray[np.uint8]
    edge_verts: NDArray[np.int32]
    edge_select: NDArray[np.uint8]
    edge_seam: NDArray[np.uint8]
    edge_sharp: NDArray[np.uint8]
    edge_crease: NDArray[np.float32]
    edge_bevel: NDArray[np.float32]
    face_select: NDArray[np.uint8]
    face_normals: NDArray[np.float32]
    face_loop_offsets: NDArray[np.int32]
    face_loop_edge_indices: NDArray[np.int32]
    face_loop_vert_indices: NDArray[np.int32]


class _Mesh:
    def __init__(self) -> None:
        self._verts: list[tuple[float, float, float]] = []
        self._edges: list[tuple[int, int]] = []
        self._face_verts: list[list[int]] = []
        self._face_edges: list[list[int]] = []
        self._face_normals: list[tuple[float, float, float]] = []

    def add_vert(self, x: float, y: float, z: float) -> int:
        index = len(self._verts)
        self._verts.append((float(x), float(y), float(z)))

        return index

    def add_edge(self, vert_0: int, vert_1: int) -> int:
        index = len(self._edges)
        self._edges.append((vert_0, vert_1))

        return index

    def add_face(
        self,
        vert_indices: Sequence[int],
        edge_indices: Sequence[int],
        normal: tuple[float, float, float] = (0.0, 0.0, 1.0),
    ) -> int:
        index = len(self._face_verts)
        self._face_verts.append(list(vert_indices))
        self._face_edges.append(list(edge_indices))
        self._face_normals.append(normal)

        return index

    def build(self) -> MeshData:
        vert_count = len(self._verts)
        edge_count = len(self._edges)
        face_count = len(self._face_verts)

        vert_co = (
            np.array(self._verts, dtype=np.float32).reshape(vert_count, 3)
            if vert_count else np.empty((0, 3), dtype=np.float32)
        )
        edge_verts = (
            np.array(self._edges, dtype=np.int32).reshape(edge_count, 2)
            if edge_count else np.empty((0, 2), dtype=np.int32)
        )

        face_normals = (
            np.array(self._face_normals, dtype=np.float32).reshape(face_count, 3)
            if face_count else np.empty((0, 3), dtype=np.float32)
        )

        offsets = [0]
        loop_vert_parts: list[NDArray[np.int32]] = []
        loop_edge_parts: list[NDArray[np.int32]] = []
        for face_vert_indices, face_edge_indices in zip(self._face_verts, self._face_edges, strict=True):
            loop_vert_parts.append(np.array(face_vert_indices, dtype=np.int32))
            loop_edge_parts.append(np.array(face_edge_indices, dtype=np.int32))
            offsets.append(offsets[-1] + len(face_vert_indices))

        return {
            "vert_co": vert_co,
            "vert_select": np.zeros(vert_count, dtype=np.uint8),
            "edge_verts": edge_verts,
            "edge_select": np.zeros(edge_count, dtype=np.uint8),
            "edge_seam": np.zeros(edge_count, dtype=np.uint8),
            "edge_sharp": np.zeros(edge_count, dtype=np.uint8),
            "edge_crease": np.zeros(edge_count, dtype=np.float32),
            "edge_bevel": np.zeros(edge_count, dtype=np.float32),
            "face_select": np.zeros(face_count, dtype=np.uint8),
            "face_normals": face_normals,
            "face_loop_offsets": np.array(offsets, dtype=np.int32),
            "face_loop_edge_indices": (
                np.concatenate(loop_edge_parts) if loop_edge_parts else np.array([], dtype=np.int32)
            ),
            "face_loop_vert_indices": (
                np.concatenate(loop_vert_parts) if loop_vert_parts else np.array([], dtype=np.int32)
            ),
        }


def _mesh(
    data: MeshData,
    active_vert: int = -1,
    active_edge: int = -1,
    active_face: int = -1,
    active_vert_in_vertex_group: int = 0,
    mode_flags: int = MODE_VERT,
) -> set[str]:
    analyzer = EditMeshAnalyzer()
    analyzer.set_verts(data["vert_co"], data["vert_select"])
    analyzer.set_edges(
        data["edge_verts"], data["edge_select"], data["edge_seam"], data["edge_sharp"], data[
            "edge_crease"
        ], data["edge_bevel"],
    )
    analyzer.set_faces(
        data["face_select"], data["face_normals"], data["face_loop_offsets"], data["face_loop_edge_indices"],
        data["face_loop_vert_indices"],
    )
    analyzer.set_active(active_vert, active_edge, active_face, active_vert_in_vertex_group)
    analyzer.set_mode(mode_flags)

    return set(analyzer.analyze())


# A unit square with its vertices counterclockwise from the origin. Edge `n` runs from vertex `n` to the next vertex.
def _make_quad() -> _Mesh:
    mesh = _Mesh()
    vert_0 = mesh.add_vert(0, 0, 0)
    vert_1 = mesh.add_vert(1, 0, 0)
    vert_2 = mesh.add_vert(1, 1, 0)
    vert_3 = mesh.add_vert(0, 1, 0)
    edge_0 = mesh.add_edge(vert_0, vert_1)
    edge_1 = mesh.add_edge(vert_1, vert_2)
    edge_2 = mesh.add_edge(vert_2, vert_3)
    edge_3 = mesh.add_edge(vert_3, vert_0)
    mesh.add_face([vert_0, vert_1, vert_2, vert_3], [edge_0, edge_1, edge_2, edge_3])

    return mesh


def _make_triangle() -> _Mesh:
    mesh = _Mesh()
    vert_0 = mesh.add_vert(0, 0, 0)
    vert_1 = mesh.add_vert(1, 0, 0)
    vert_2 = mesh.add_vert(0.5, 1, 0)
    edge_0 = mesh.add_edge(vert_0, vert_1)
    edge_1 = mesh.add_edge(vert_1, vert_2)
    edge_2 = mesh.add_edge(vert_2, vert_0)
    mesh.add_face([vert_0, vert_1, vert_2], [edge_0, edge_1, edge_2])

    return mesh


def _make_ngon(sides: int = 5) -> _Mesh:
    import math
    mesh = _Mesh()
    verts = [
        mesh.add_vert(math.cos(2*math.pi*index/sides), math.sin(2*math.pi*index/sides), 0) for index in range(sides)
    ]
    edges = [mesh.add_edge(verts[index], verts[(index+1) % sides]) for index in range(sides)]
    mesh.add_face(verts, edges)

    return mesh


# Two unit squares side by side. The edge between them is edge 3, from vertex 0 to vertex 1, and it is also returned.
def _make_two_quads() -> tuple[_Mesh, int]:
    mesh = _Mesh()
    vert_0 = mesh.add_vert(1, 0, 0)
    vert_1 = mesh.add_vert(1, 1, 0)
    vert_2 = mesh.add_vert(0, 0, 0)
    vert_3 = mesh.add_vert(0, 1, 0)
    vert_4 = mesh.add_vert(2, 0, 0)
    vert_5 = mesh.add_vert(2, 1, 0)
    edge_0 = mesh.add_edge(vert_2, vert_0)
    edge_1 = mesh.add_edge(vert_3, vert_2)
    edge_2 = mesh.add_edge(vert_1, vert_3)
    edge_3 = mesh.add_edge(vert_0, vert_1)
    edge_4 = mesh.add_edge(vert_0, vert_4)
    edge_5 = mesh.add_edge(vert_4, vert_5)
    edge_6 = mesh.add_edge(vert_5, vert_1)
    mesh.add_face([vert_2, vert_0, vert_1, vert_3], [edge_0, edge_3, edge_2, edge_1])
    mesh.add_face([vert_0, vert_4, vert_5, vert_1], [edge_4, edge_5, edge_6, edge_3])

    return mesh, edge_3


def _make_two_separate_triangles() -> _Mesh:
    mesh = _Mesh()
    vert_0 = mesh.add_vert(0, 0, 0); vert_1 = mesh.add_vert(1, 0, 0); vert_2 = mesh.add_vert(0.5, 1, 0)
    vert_3 = mesh.add_vert(5, 0, 0); vert_4 = mesh.add_vert(6, 0, 0); vert_5 = mesh.add_vert(5.5, 1, 0)
    edge_0 = mesh.add_edge(vert_0, vert_1); edge_1 = mesh.add_edge(vert_1, vert_2); edge_2 = mesh.add_edge(
        vert_2, vert_0,
    )
    edge_3 = mesh.add_edge(vert_3, vert_4); edge_4 = mesh.add_edge(vert_4, vert_5); edge_5 = mesh.add_edge(
        vert_5, vert_3,
    )
    mesh.add_face([vert_0, vert_1, vert_2], [edge_0, edge_1, edge_2])
    mesh.add_face([vert_3, vert_4, vert_5], [edge_3, edge_4, edge_5])

    return mesh


# A closed loop of three edges with no face.
def _make_triangle_hole() -> _Mesh:
    mesh = _Mesh()
    vert_0 = mesh.add_vert(0, 0, 0)
    vert_1 = mesh.add_vert(1, 0, 0)
    vert_2 = mesh.add_vert(0.5, 1, 0)
    mesh.add_edge(vert_0, vert_1)
    mesh.add_edge(vert_1, vert_2)
    mesh.add_edge(vert_2, vert_0)

    return mesh


# A closed loop of four edges with no face.
def _make_quad_hole() -> _Mesh:
    mesh = _Mesh()
    vert_0 = mesh.add_vert(0, 0, 0)
    vert_1 = mesh.add_vert(1, 0, 0)
    vert_2 = mesh.add_vert(1, 1, 0)
    vert_3 = mesh.add_vert(0, 1, 0)
    mesh.add_edge(vert_0, vert_1)
    mesh.add_edge(vert_1, vert_2)
    mesh.add_edge(vert_2, vert_3)
    mesh.add_edge(vert_3, vert_0)

    return mesh


# Two parallel chains, edges 0 and 1 and edges 2 and 3, joined at their ends by edges 4 and 5. There are no faces.
def _make_two_parallel_chains_wire() -> _Mesh:
    mesh = _Mesh()
    vert_0 = mesh.add_vert(0, 0, 0); vert_1 = mesh.add_vert(1, 0, 0); vert_2 = mesh.add_vert(2, 0, 0)
    vert_3 = mesh.add_vert(0, 1, 0); vert_4 = mesh.add_vert(1, 1, 0); vert_5 = mesh.add_vert(2, 1, 0)
    mesh.add_edge(vert_0, vert_1)
    mesh.add_edge(vert_1, vert_2)
    mesh.add_edge(vert_3, vert_4)
    mesh.add_edge(vert_4, vert_5)
    mesh.add_edge(vert_0, vert_3)
    mesh.add_edge(vert_2, vert_5)

    return mesh


# Two parallel chains, edges 0 and 1 and edges 4 and 5. Their ends are joined by two edges on
# each side, edges 2 and 3 on the left and edges 6 and 7 on the right. There are no faces.
def _make_two_parallel_chains_multi_hop_wire() -> _Mesh:
    mesh = _Mesh()
    vert_0 = mesh.add_vert(0, 0, 0); vert_1 = mesh.add_vert(1, 0, 0); vert_2 = mesh.add_vert(2, 0, 0)
    vert_3 = mesh.add_vert(0, 0.5, 0); vert_4 = mesh.add_vert(2, 0.5, 0)
    vert_5 = mesh.add_vert(0, 1, 0); vert_6 = mesh.add_vert(1, 1, 0); vert_7 = mesh.add_vert(2, 1, 0)
    mesh.add_edge(vert_0, vert_1)
    mesh.add_edge(vert_1, vert_2)
    mesh.add_edge(vert_0, vert_3)
    mesh.add_edge(vert_3, vert_5)
    mesh.add_edge(vert_5, vert_6)
    mesh.add_edge(vert_6, vert_7)
    mesh.add_edge(vert_2, vert_4)
    mesh.add_edge(vert_4, vert_7)

    return mesh


# Four quads round a square hole. The inner edges 0 to 3 and the outer
# edges 4 to 7 have one face each, and edges 8 to 11 between them have two.
def _make_square_frame() -> _Mesh:
    mesh = _Mesh()
    vert_0 = mesh.add_vert(0, 0, 0);  vert_1 = mesh.add_vert(1, 0, 0)
    vert_2 = mesh.add_vert(1, 1, 0);  vert_3 = mesh.add_vert(0, 1, 0)
    vert_4 = mesh.add_vert(-1, -1, 0); vert_5 = mesh.add_vert(2, -1, 0)
    vert_6 = mesh.add_vert(2, 2, 0);  vert_7 = mesh.add_vert(-1, 2, 0)
    edge_0 = mesh.add_edge(vert_0, vert_1);  edge_1 = mesh.add_edge(vert_1, vert_2)
    edge_2 = mesh.add_edge(vert_2, vert_3);  edge_3 = mesh.add_edge(vert_3, vert_0)
    edge_4 = mesh.add_edge(vert_4, vert_5);  edge_5 = mesh.add_edge(vert_5, vert_6)
    edge_6 = mesh.add_edge(vert_6, vert_7);  edge_7 = mesh.add_edge(vert_7, vert_4)
    edge_8 = mesh.add_edge(vert_0, vert_4);  edge_9 = mesh.add_edge(vert_1, vert_5)
    edge_10 = mesh.add_edge(vert_2, vert_6); edge_11 = mesh.add_edge(vert_3, vert_7)
    mesh.add_face([vert_0, vert_1, vert_5, vert_4], [edge_0, edge_9,  edge_4,  edge_8])
    mesh.add_face([vert_1, vert_2, vert_6, vert_5], [edge_1, edge_10, edge_5,  edge_9])
    mesh.add_face([vert_2, vert_3, vert_7, vert_6], [edge_2, edge_11, edge_6, edge_10])
    mesh.add_face([vert_3, vert_0, vert_4, vert_7], [edge_3, edge_8,  edge_7, edge_11])

    return mesh


class TestAnalyzeEditMeshMode:
    def test_vertex_mode_flag(self) -> None:
        mesh = _make_quad().build()
        tokens = _mesh(mesh, mode_flags=MODE_VERT)
        assert MESH.IS_VERTEX_MODE in tokens
        assert MESH.IS_EDGE_MODE not in tokens
        assert MESH.IS_FACE_MODE not in tokens

    def test_edge_mode_flag(self) -> None:
        mesh = _make_quad().build()
        tokens = _mesh(mesh, mode_flags=MODE_EDGE)
        assert MESH.IS_EDGE_MODE in tokens
        assert MESH.IS_VERTEX_MODE not in tokens

    def test_face_mode_flag(self) -> None:
        mesh = _make_quad().build()
        tokens = _mesh(mesh, mode_flags=MODE_FACE)
        assert MESH.IS_FACE_MODE in tokens

    def test_combined_mode_flags(self) -> None:
        mesh = _make_quad().build()
        tokens = _mesh(mesh, mode_flags=MODE_VERT | MODE_EDGE)
        assert MESH.IS_VERTEX_MODE in tokens
        assert MESH.IS_EDGE_MODE in tokens


class TestAnalyzeEditMeshElementCounts:
    def test_empty_mesh_has_no_count_tokens(self) -> None:
        mesh = _Mesh()
        tokens = _mesh(mesh.build(), mode_flags=MODE_VERT)
        assert MESH.HAS_SINGLE_VERTEX not in tokens
        assert MESH.HAS_MULTIPLE_VERTICES not in tokens
        assert MESH.HAS_SINGLE_EDGE not in tokens
        assert MESH.HAS_MULTIPLE_EDGES not in tokens
        assert MESH.HAS_SINGLE_FACE not in tokens
        assert MESH.HAS_MULTIPLE_FACES not in tokens

    def test_single_vertex(self) -> None:
        mesh = _Mesh()
        mesh.add_vert(0, 0, 0)
        tokens = _mesh(mesh.build(), mode_flags=MODE_VERT)
        assert MESH.HAS_SINGLE_VERTEX in tokens
        assert MESH.HAS_MULTIPLE_VERTICES not in tokens

    def test_multi_vertices(self) -> None:
        mesh = _make_quad().build()
        tokens = _mesh(mesh, mode_flags=MODE_VERT)
        assert MESH.HAS_MULTIPLE_VERTICES in tokens
        assert MESH.HAS_SINGLE_VERTEX not in tokens

    def test_single_edge(self) -> None:
        mesh = _Mesh()
        vert_0 = mesh.add_vert(0, 0, 0)
        vert_1 = mesh.add_vert(1, 0, 0)
        mesh.add_edge(vert_0, vert_1)
        tokens = _mesh(mesh.build(), mode_flags=MODE_EDGE)
        assert MESH.HAS_SINGLE_EDGE in tokens
        assert MESH.HAS_MULTIPLE_EDGES not in tokens

    def test_multi_edges(self) -> None:
        mesh = _make_quad().build()
        tokens = _mesh(mesh, mode_flags=MODE_EDGE)
        assert MESH.HAS_MULTIPLE_EDGES in tokens
        assert MESH.HAS_SINGLE_EDGE not in tokens

    def test_single_face(self) -> None:
        mesh = _make_quad().build()
        tokens = _mesh(mesh, mode_flags=MODE_FACE)
        assert MESH.HAS_SINGLE_FACE in tokens
        assert MESH.HAS_MULTIPLE_FACES not in tokens

    def test_multi_faces(self) -> None:
        mesh, _ = _make_two_quads()
        tokens = _mesh(mesh.build(), mode_flags=MODE_FACE)
        assert MESH.HAS_MULTIPLE_FACES in tokens
        assert MESH.HAS_SINGLE_FACE not in tokens

    def test_count_tokens_independent_of_mode(self) -> None:
        mesh = _make_quad().build()
        for mode in (MODE_VERT, MODE_EDGE, MODE_FACE):
            tokens = _mesh(mesh, mode_flags=mode)
            assert MESH.HAS_MULTIPLE_VERTICES in tokens
            assert MESH.HAS_MULTIPLE_EDGES in tokens
            assert MESH.HAS_SINGLE_FACE in tokens


class TestAnalyzeEditMeshSelectionTokens:
    def test_no_vert_selection(self) -> None:
        mesh = _make_quad().build()
        tokens = _mesh(mesh, mode_flags=MODE_VERT)
        assert SELECTION.NONE in tokens
        assert MESH.HAS_SELECTED_VERTICES not in tokens

    def test_single_vert_selected(self) -> None:
        mesh = _make_quad()
        data = mesh.build()
        data["vert_select"][0] = 1
        tokens = _mesh(data, mode_flags=MODE_VERT)
        assert SELECTION.ANY in tokens
        assert SELECTION.SINGLE in tokens
        assert MESH.HAS_SELECTED_VERTICES in tokens

    def test_multiple_verts_selected(self) -> None:
        mesh = _make_quad()
        data = mesh.build()
        data["vert_select"][:] = 1
        tokens = _mesh(data, mode_flags=MODE_VERT)
        assert SELECTION.MULTIPLE in tokens
        assert MESH.HAS_SELECTED_VERTICES in tokens

    def test_has_selected_edges(self) -> None:
        mesh = _make_quad()
        data = mesh.build()
        data["edge_select"][0] = 1
        tokens = _mesh(data, mode_flags=MODE_EDGE)
        assert MESH.HAS_SELECTED_EDGES in tokens

    def test_has_selected_faces(self) -> None:
        mesh = _make_quad()
        data = mesh.build()
        data["face_select"][0] = 1
        tokens = _mesh(data, mode_flags=MODE_FACE)
        assert MESH.HAS_SELECTED_FACES in tokens

    def test_all_verts_selected(self) -> None:
        data = _make_quad().build()
        data["vert_select"][:] = 1
        tokens = _mesh(data, mode_flags=MODE_VERT)
        assert SELECTION.ALL in tokens
        assert SELECTION.SUBSET not in tokens

    def test_subset_verts_selected(self) -> None:
        data = _make_quad().build()
        data["vert_select"][0] = 1
        tokens = _mesh(data, mode_flags=MODE_VERT)
        assert SELECTION.SUBSET in tokens
        assert SELECTION.ALL not in tokens

    def test_all_edges_selected(self) -> None:
        data = _make_quad().build()
        data["edge_select"][:] = 1
        tokens = _mesh(data, mode_flags=MODE_EDGE)
        assert SELECTION.ALL in tokens
        assert SELECTION.SUBSET not in tokens

    def test_subset_edges_selected(self) -> None:
        data = _make_quad().build()
        data["edge_select"][0] = 1
        tokens = _mesh(data, mode_flags=MODE_EDGE)
        assert SELECTION.SUBSET in tokens
        assert SELECTION.ALL not in tokens

    def test_all_faces_selected(self) -> None:
        mesh, _ = _make_two_quads()
        data = mesh.build()
        data["face_select"][:] = 1
        tokens = _mesh(data, mode_flags=MODE_FACE)
        assert SELECTION.ALL in tokens
        assert SELECTION.SUBSET not in tokens

    def test_subset_faces_selected(self) -> None:
        mesh, _ = _make_two_quads()
        data = mesh.build()
        data["face_select"][0] = 1
        tokens = _mesh(data, mode_flags=MODE_FACE)
        assert SELECTION.SUBSET in tokens
        assert SELECTION.ALL not in tokens

    def test_no_selection_no_all_or_subset(self) -> None:
        data = _make_quad().build()
        tokens = _mesh(data, mode_flags=MODE_VERT)
        assert SELECTION.ALL not in tokens
        assert SELECTION.SUBSET not in tokens

    def test_multi_mode_all_requires_all_active_modes_full(self) -> None:
        # With more than one select mode, the selection is only all if it is all in every mode.
        data = _make_quad().build()
        data["vert_select"][:] = 1
        data["face_select"][:] = 1
        tokens = _mesh(data, mode_flags=MODE_VERT | MODE_FACE)
        assert SELECTION.ALL in tokens
        assert SELECTION.SUBSET not in tokens

    def test_multi_mode_subset_when_one_mode_partial(self) -> None:
        mesh, _ = _make_two_quads()
        data = mesh.build()
        data["vert_select"][:] = 1
        data["face_select"][0] = 1
        tokens = _mesh(data, mode_flags=MODE_VERT | MODE_FACE)
        assert SELECTION.SUBSET in tokens
        assert SELECTION.ALL not in tokens


class TestAnalyzeEditMeshVertexMode:
    def test_loose_vertex(self) -> None:
        mesh = _Mesh()
        mesh.add_vert(0, 0, 0)
        data = mesh.build()
        tokens = _mesh(data, mode_flags=MODE_VERT)
        assert MESH.HAS_LOOSE_VERTICES in tokens

    def test_no_loose_vertex_when_all_connected(self) -> None:
        data = _make_quad().build()
        tokens = _mesh(data, mode_flags=MODE_VERT)
        assert MESH.HAS_LOOSE_VERTICES not in tokens

    def test_connected_vertices(self) -> None:
        mesh = _make_quad()
        data = mesh.build()
        data["vert_select"][0] = 1
        data["vert_select"][1] = 1
        tokens = _mesh(data, mode_flags=MODE_VERT)
        assert VERTICES.SELECTION_HAS_CONNECTED_VERTICES in tokens

    def test_disconnected_vertices_no_connected_token(self) -> None:
        # Vertices 0 and 2 are opposite corners of the quad, with no edge between them.
        mesh = _make_quad()
        data = mesh.build()
        data["vert_select"][0] = 1
        data["vert_select"][2] = 1
        tokens = _mesh(data, mode_flags=MODE_VERT)
        assert VERTICES.SELECTION_HAS_CONNECTED_VERTICES not in tokens

    def test_active_vert_isolated_single_selected(self) -> None:
        mesh = _make_quad()
        data = mesh.build()
        data["vert_select"][0] = 1
        tokens = _mesh(data, active_vert=0, mode_flags=MODE_VERT)
        assert SELECTION.ISOLATED_TARGET in tokens

    def test_active_vert_not_isolated_when_neighbor_selected(self) -> None:
        mesh = _make_quad()
        data = mesh.build()
        data["vert_select"][0] = 1
        data["vert_select"][1] = 1
        tokens = _mesh(data, active_vert=0, mode_flags=MODE_VERT)
        assert SELECTION.ISOLATED_TARGET not in tokens

    def test_active_vert_in_vertex_group(self) -> None:
        data = _make_quad().build()
        data["vert_select"][0] = 1
        tokens = _mesh(data, active_vert=0, active_vert_in_vertex_group=1, mode_flags=MODE_VERT)
        assert VERTICES.TARGET_IN_VERTEX_GROUP in tokens

    def test_mirror_x(self) -> None:
        mesh = _Mesh()
        vert_0 = mesh.add_vert( 1, 0, 0)
        vert_1 = mesh.add_vert(-1, 0, 0)
        mesh.add_edge(vert_0, vert_1)
        data = mesh.build()
        data["vert_select"][vert_0] = 1
        tokens = _mesh(data, active_vert=vert_0, mode_flags=MODE_VERT)
        assert VERTICES.TARGET_HAS_MIRROR_X in tokens
        assert VERTICES.TARGET_HAS_MIRROR_Y not in tokens
        assert VERTICES.TARGET_HAS_MIRROR_Z not in tokens

    def test_mirror_y(self) -> None:
        mesh = _Mesh()
        vert_0 = mesh.add_vert(0,  1, 0)
        vert_1 = mesh.add_vert(0, -1, 0)
        mesh.add_edge(vert_0, vert_1)
        data = mesh.build()
        data["vert_select"][vert_0] = 1
        tokens = _mesh(data, active_vert=vert_0, mode_flags=MODE_VERT)
        assert VERTICES.TARGET_HAS_MIRROR_Y in tokens

    def test_mirror_z(self) -> None:
        mesh = _Mesh()
        vert_0 = mesh.add_vert(0, 0,  1)
        vert_1 = mesh.add_vert(0, 0, -1)
        mesh.add_edge(vert_0, vert_1)
        data = mesh.build()
        data["vert_select"][vert_0] = 1
        tokens = _mesh(data, active_vert=vert_0, mode_flags=MODE_VERT)
        assert VERTICES.TARGET_HAS_MIRROR_Z in tokens


class TestAnalyzeEditMeshVertexNaked:
    def test_standalone_vertex(self) -> None:
        mesh = _Mesh()
        vert_0 = mesh.add_vert(0, 0, 0)
        data = mesh.build()
        data["vert_select"][vert_0] = 1
        tokens = _mesh(data, active_vert=vert_0, mode_flags=MODE_VERT)
        assert VERTICES.TARGET_IS_STANDALONE_VERTEX in tokens
        assert VERTICES.TARGET_IS_NAKED_VERTEX in tokens
        assert VERTICES.TARGET_HAS_WIRE_EDGES not in tokens
        assert VERTICES.TARGET_IS_MANIFOLD_VERTEX not in tokens

    def test_wire_edge_vertex(self) -> None:
        mesh = _Mesh()
        vert_0 = mesh.add_vert(0, 0, 0)
        vert_1 = mesh.add_vert(1, 0, 0)
        mesh.add_edge(vert_0, vert_1)
        data = mesh.build()
        data["vert_select"][vert_0] = 1
        tokens = _mesh(data, active_vert=vert_0, mode_flags=MODE_VERT)
        assert VERTICES.TARGET_HAS_WIRE_EDGES in tokens
        assert VERTICES.TARGET_IS_NAKED_VERTEX in tokens
        assert VERTICES.TARGET_IS_STANDALONE_VERTEX not in tokens
        assert VERTICES.TARGET_IS_MANIFOLD_VERTEX not in tokens

    def test_mixed_wire_and_manifold_edges(self) -> None:
        # Vertex 0 of the quad also has a wire edge.
        mesh = _make_quad()
        vert_4 = mesh.add_vert(2, 0, 0)
        mesh.add_edge(0, vert_4)
        data = mesh.build()
        data["vert_select"][0] = 1
        tokens = _mesh(data, active_vert=0, mode_flags=MODE_VERT)
        assert VERTICES.TARGET_HAS_WIRE_EDGES in tokens
        assert VERTICES.TARGET_IS_NAKED_VERTEX in tokens
        assert VERTICES.TARGET_IS_STANDALONE_VERTEX not in tokens
        assert VERTICES.TARGET_IS_MANIFOLD_VERTEX not in tokens

    def test_manifold_vertex_not_naked(self) -> None:
        data = _make_quad().build()
        data["vert_select"][0] = 1
        tokens = _mesh(data, active_vert=0, mode_flags=MODE_VERT)
        assert VERTICES.TARGET_IS_STANDALONE_VERTEX not in tokens
        assert VERTICES.TARGET_HAS_WIRE_EDGES not in tokens
        assert VERTICES.TARGET_IS_NAKED_VERTEX not in tokens
        assert VERTICES.TARGET_IS_MANIFOLD_VERTEX in tokens


class TestSelectionIsolatedVertPair:
    def test_two_unconnected_verts(self) -> None:
        # Vertices 0 and 2 are opposite corners of the quad, with no edge between them.
        mesh = _make_quad()
        data = mesh.build()
        data["vert_select"][0] = 1
        data["vert_select"][2] = 1
        tokens = _mesh(data, mode_flags=MODE_VERT)
        assert SELECTION.ISOLATED_VERTEX_PAIR in tokens

    def test_two_connected_verts(self) -> None:
        mesh = _make_quad()
        data = mesh.build()
        data["vert_select"][0] = 1
        data["vert_select"][1] = 1
        tokens = _mesh(data, mode_flags=MODE_VERT)
        assert SELECTION.ISOLATED_VERTEX_PAIR not in tokens

    def test_single_vert_selected(self) -> None:
        mesh = _make_quad()
        data = mesh.build()
        data["vert_select"][0] = 1
        tokens = _mesh(data, mode_flags=MODE_VERT)
        assert SELECTION.ISOLATED_VERTEX_PAIR not in tokens

    def test_three_verts_selected(self) -> None:
        mesh = _make_quad()
        data = mesh.build()
        data["vert_select"][0] = 1
        data["vert_select"][1] = 1
        data["vert_select"][2] = 1
        tokens = _mesh(data, mode_flags=MODE_VERT)
        assert SELECTION.ISOLATED_VERTEX_PAIR not in tokens


class TestSelectionIsolatedVertGroup:
    def test_three_unconnected_verts(self) -> None:
        mesh = _Mesh()
        mesh.add_vert(0, 0, 0)
        mesh.add_vert(1, 0, 0)
        mesh.add_vert(2, 0, 0)
        data = mesh.build()
        data["vert_select"][:] = 1
        tokens = _mesh(data, mode_flags=MODE_VERT)
        assert SELECTION.ISOLATED_VERTEX_GROUP in tokens

    def test_three_verts_two_connected(self) -> None:
        # Vertices 0 and 1 share an edge.
        mesh = _make_quad()
        data = mesh.build()
        data["vert_select"][0] = 1
        data["vert_select"][1] = 1
        data["vert_select"][2] = 1
        tokens = _mesh(data, mode_flags=MODE_VERT)
        assert SELECTION.ISOLATED_VERTEX_GROUP not in tokens

    def test_two_verts_does_not_emit_group(self) -> None:
        mesh = _make_quad()
        data = mesh.build()
        data["vert_select"][0] = 1
        data["vert_select"][2] = 1
        tokens = _mesh(data, mode_flags=MODE_VERT)
        assert SELECTION.ISOLATED_VERTEX_GROUP not in tokens
        assert SELECTION.ISOLATED_VERTEX_PAIR in tokens


class TestSelectionHasVertexOverlaps:
    def _make_overlapping(self) -> MeshData:
        mesh = _Mesh()
        mesh.add_vert(0.0, 0.0, 0.0)
        mesh.add_vert(0.00005, 0.0, 0.0)
        data = mesh.build()
        data["vert_select"][:] = 1

        return data

    def test_emits_in_vertex_mode(self) -> None:
        tokens = _mesh(self._make_overlapping(), mode_flags=MODE_VERT)
        assert SELECTION.HAS_VERTEX_OVERLAPS in tokens

    def test_emits_in_edge_mode(self) -> None:
        tokens = _mesh(self._make_overlapping(), mode_flags=MODE_EDGE)
        assert SELECTION.HAS_VERTEX_OVERLAPS in tokens

    def test_emits_in_face_mode(self) -> None:
        tokens = _mesh(self._make_overlapping(), mode_flags=MODE_FACE)
        assert SELECTION.HAS_VERTEX_OVERLAPS in tokens

    def test_two_selected_overlapping_verts(self) -> None:
        # The vertices are 0.05 mm apart, and they overlap if they are closer than 0.1 mm.
        tokens = _mesh(self._make_overlapping(), mode_flags=MODE_VERT)
        assert SELECTION.HAS_VERTEX_OVERLAPS in tokens

    def test_overlapping_verts_not_selected(self) -> None:
        mesh = _Mesh()
        mesh.add_vert(0.0, 0.0, 0.0)
        mesh.add_vert(0.00005, 0.0, 0.0)
        data = mesh.build()
        tokens = _mesh(data, mode_flags=MODE_VERT)
        assert SELECTION.HAS_VERTEX_OVERLAPS not in tokens

    def test_selected_verts_at_threshold_not_overlapping(self) -> None:
        mesh = _Mesh()
        mesh.add_vert(0.0, 0.0, 0.0)
        mesh.add_vert(0.0001, 0.0, 0.0)
        data = mesh.build()
        data["vert_select"][:] = 1
        tokens = _mesh(data, mode_flags=MODE_VERT)
        assert SELECTION.HAS_VERTEX_OVERLAPS not in tokens

    def test_selected_verts_far_apart(self) -> None:
        data = _make_quad().build()
        data["vert_select"][:] = 1
        tokens = _mesh(data, mode_flags=MODE_VERT)
        assert SELECTION.HAS_VERTEX_OVERLAPS not in tokens

    def test_single_selected_vert_no_overlap(self) -> None:
        mesh = _Mesh()
        mesh.add_vert(0.0, 0.0, 0.0)
        data = mesh.build()
        data["vert_select"][:] = 1
        tokens = _mesh(data, mode_flags=MODE_VERT)
        assert SELECTION.HAS_VERTEX_OVERLAPS not in tokens


class TestAnalyzeEditMeshEdgeMarks:
    def test_seam(self) -> None:
        mesh = _make_quad()
        data = mesh.build()
        data["edge_seam"][0] = 1
        tokens = _mesh(data, mode_flags=MODE_EDGE)
        assert MESH.HAS_EDGE_SEAMS in tokens

    def test_sharp(self) -> None:
        mesh = _make_quad()
        data = mesh.build()
        data["edge_sharp"][1] = 1
        tokens = _mesh(data, mode_flags=MODE_EDGE)
        assert MESH.HAS_EDGE_SHARPS in tokens

    def test_crease(self) -> None:
        mesh = _make_quad()
        data = mesh.build()
        data["edge_crease"][2] = 0.5
        tokens = _mesh(data, mode_flags=MODE_EDGE)
        assert MESH.HAS_EDGE_CREASES in tokens

    def test_bevel(self) -> None:
        mesh = _make_quad()
        data = mesh.build()
        data["edge_bevel"][0] = 0.3
        tokens = _mesh(data, mode_flags=MODE_EDGE)
        assert MESH.HAS_EDGE_BEVELS in tokens

    def test_marks_visible_in_all_modes(self) -> None:
        mesh = _make_quad()
        data = mesh.build()
        data["edge_seam"][0] = 1
        for mode in (MODE_VERT, MODE_EDGE, MODE_FACE):
            tokens = _mesh(data, mode_flags=mode)
            assert MESH.HAS_EDGE_SEAMS in tokens, f"Expected seam token in mode {mode}"

    def test_edge_marks_present_when_any_mark(self) -> None:
        mesh = _make_quad()
        data = mesh.build()
        data["edge_seam"][0] = 1
        tokens = _mesh(data, mode_flags=MODE_EDGE)
        assert MESH.HAS_EDGE_MARKS in tokens

    def test_edge_marks_absent_when_no_marks(self) -> None:
        data = _make_quad().build()
        tokens = _mesh(data, mode_flags=MODE_EDGE)
        assert MESH.HAS_EDGE_MARKS not in tokens


class TestAnalyzeEditMeshEdgeMode:
    def test_loose_edge(self) -> None:
        mesh = _Mesh()
        vert_0 = mesh.add_vert(0, 0, 0)
        vert_1 = mesh.add_vert(1, 0, 0)
        mesh.add_edge(vert_0, vert_1)
        data = mesh.build()
        tokens = _mesh(data, mode_flags=MODE_EDGE)
        assert MESH.HAS_LOOSE_EDGES in tokens

    def test_no_loose_edge_in_closed_mesh(self) -> None:
        data = _make_quad().build()
        tokens = _mesh(data, mode_flags=MODE_EDGE)
        assert MESH.HAS_LOOSE_EDGES not in tokens

    def test_naked_edge_reported_without_active_edge(self) -> None:
        data = _make_quad().build()
        tokens = _mesh(data, active_edge=-1, mode_flags=MODE_EDGE)
        assert MESH.HAS_NAKED_EDGES in tokens

    def test_naked_edge_not_reported_when_active_edge_present(self) -> None:
        # If there is an active edge, only the active edge is checked for being naked.
        data = _make_quad().build()
        tokens = _mesh(data, active_edge=0, mode_flags=MODE_EDGE)
        assert MESH.HAS_NAKED_EDGES not in tokens

    def test_connected_edges(self) -> None:
        mesh = _make_quad()
        data = mesh.build()
        data["edge_select"][0] = 1
        data["edge_select"][1] = 1
        tokens = _mesh(data, mode_flags=MODE_EDGE)
        assert EDGES.SELECTION_HAS_CONNECTED_EDGES in tokens

    def test_active_edge_naked_and_boundary(self) -> None:
        data = _make_quad().build()
        tokens = _mesh(data, active_edge=0, mode_flags=MODE_EDGE)
        assert EDGES.TARGET_IS_NAKED_EDGE in tokens
        assert EDGES.TARGET_IS_BOUNDARY_EDGE in tokens

    def test_active_edge_faceless(self) -> None:
        mesh = _Mesh()
        vert_0 = mesh.add_vert(0, 0, 0)
        vert_1 = mesh.add_vert(1, 0, 0)
        edge_0 = mesh.add_edge(vert_0, vert_1)
        data = mesh.build()
        tokens = _mesh(data, active_edge=edge_0, mode_flags=MODE_EDGE)
        assert EDGES.TARGET_IS_FACELESS_EDGE in tokens

    def test_active_edge_not_faceless_when_has_face(self) -> None:
        data = _make_quad().build()
        tokens = _mesh(data, active_edge=0, mode_flags=MODE_EDGE)
        assert EDGES.TARGET_IS_FACELESS_EDGE not in tokens

    def test_active_edge_manifold(self) -> None:
        mesh, shared_edge = _make_two_quads()
        data = mesh.build()
        tokens = _mesh(data, active_edge=shared_edge, mode_flags=MODE_EDGE)
        assert EDGES.TARGET_IS_MANIFOLD_EDGE in tokens
        assert EDGES.TARGET_IS_SHARED_EDGE in tokens
        assert EDGES.TARGET_IS_NON_MANIFOLD_EDGE not in tokens

    def test_active_edge_non_manifold(self) -> None:
        # Three triangles share the edge from vertex 0 to vertex 1.
        mesh = _Mesh()
        vert_0 = mesh.add_vert(0, 0, 0)
        vert_1 = mesh.add_vert(1, 0, 0)
        vert_2 = mesh.add_vert(0.5, 1, 0)
        vert_3 = mesh.add_vert(0.5, -1, 0)
        vert_4 = mesh.add_vert(0.5, 0, 1)
        edge_01 = mesh.add_edge(vert_0, vert_1)
        edge_02 = mesh.add_edge(vert_0, vert_2); edge_12 = mesh.add_edge(vert_1, vert_2)
        edge_03 = mesh.add_edge(vert_0, vert_3); edge_13 = mesh.add_edge(vert_1, vert_3)
        edge_04 = mesh.add_edge(vert_0, vert_4); edge_14 = mesh.add_edge(vert_1, vert_4)
        mesh.add_face([vert_0, vert_1, vert_2], [edge_01, edge_12, edge_02])
        mesh.add_face([vert_0, vert_1, vert_3], [edge_01, edge_13, edge_03])
        mesh.add_face([vert_0, vert_1, vert_4], [edge_01, edge_14, edge_04])
        data = mesh.build()
        tokens = _mesh(data, active_edge=edge_01, mode_flags=MODE_EDGE)
        assert EDGES.TARGET_IS_NON_MANIFOLD_EDGE in tokens
        assert EDGES.TARGET_IS_SHARED_EDGE in tokens
        assert EDGES.TARGET_IS_MANIFOLD_EDGE not in tokens

    def test_active_edge_naked_not_shared(self) -> None:
        data = _make_quad().build()
        tokens = _mesh(data, active_edge=0, mode_flags=MODE_EDGE)
        assert EDGES.TARGET_IS_SHARED_EDGE not in tokens
        assert EDGES.TARGET_IS_MANIFOLD_EDGE not in tokens
        assert EDGES.TARGET_IS_NON_MANIFOLD_EDGE not in tokens

    def test_active_edge_seam(self) -> None:
        mesh = _make_quad()
        data = mesh.build()
        data["edge_seam"][0] = 1
        tokens = _mesh(data, active_edge=0, mode_flags=MODE_EDGE)
        assert EDGES.TARGET_HAS_SEAM in tokens

    def test_active_edge_sharp(self) -> None:
        mesh = _make_quad()
        data = mesh.build()
        data["edge_sharp"][0] = 1
        tokens = _mesh(data, active_edge=0, mode_flags=MODE_EDGE)
        assert EDGES.TARGET_HAS_SHARP in tokens

    def test_active_edge_crease(self) -> None:
        mesh = _make_quad()
        data = mesh.build()
        data["edge_crease"][0] = 0.5
        tokens = _mesh(data, active_edge=0, mode_flags=MODE_EDGE)
        assert EDGES.TARGET_HAS_CREASE in tokens

    def test_active_edge_bevel(self) -> None:
        mesh = _make_quad()
        data = mesh.build()
        data["edge_bevel"][0] = 0.5
        tokens = _mesh(data, active_edge=0, mode_flags=MODE_EDGE)
        assert EDGES.TARGET_HAS_BEVEL in tokens

    def test_active_edge_faux_sharp(self) -> None:
        # The normals are 45° apart, and an edge looks sharp from 30°.
        mesh, shared_edge = _make_two_quads()
        data = mesh.build()
        import math
        a = math.radians(45)
        data["face_normals"][0] = [0, 0, 1]
        data["face_normals"][1] = [0, math.sin(a), math.cos(a)]
        tokens = _mesh(data, active_edge=shared_edge, mode_flags=MODE_EDGE)
        assert EDGES.TARGET_IS_FAUX_SHARP_EDGE in tokens
        assert EDGES.TARGET_IS_BOUNDARY_EDGE in tokens

    def test_active_edge_not_faux_sharp_when_flat(self) -> None:
        mesh, shared_edge = _make_two_quads()
        data = mesh.build()
        data["face_normals"][0] = [0, 0, 1]
        data["face_normals"][1] = [0, 0, 1]
        tokens = _mesh(data, active_edge=shared_edge, mode_flags=MODE_EDGE)
        assert EDGES.TARGET_IS_FAUX_SHARP_EDGE not in tokens

    def test_active_edge_in_ring(self) -> None:
        # Edge 2 is opposite edge 0 in the quad.
        data = _make_quad().build()
        tokens = _mesh(data, active_edge=0, mode_flags=MODE_EDGE)
        assert EDGES.TARGET_INSIDE_EDGE_RING in tokens

    def test_active_edge_in_quad_loop_manifold(self) -> None:
        # Edge 8 runs from vertex 1 to the middle vertex 4, where the loop continues along edge 9.
        mesh, _, inner = _make_2x2_grid()
        data = mesh.build()
        tokens = _mesh(data, active_edge=inner[2], mode_flags=MODE_EDGE)
        assert EDGES.TARGET_INSIDE_QUAD_EDGE_LOOP in tokens

    def test_active_edge_in_quad_loop_naked(self) -> None:
        # Edge 2 is on the border, and the loop continues from vertex 1 along the border to edge 6.
        mesh, _ = _make_two_quads()
        data = mesh.build()
        tokens = _mesh(data, active_edge=2, mode_flags=MODE_EDGE)
        assert EDGES.TARGET_INSIDE_QUAD_EDGE_LOOP in tokens

    def test_active_edge_not_in_quad_loop_low_valence(self) -> None:
        # Each vertex of a single quad has only two edges, so the loop cannot continue.
        data = _make_quad().build()
        tokens = _mesh(data, active_edge=0, mode_flags=MODE_EDGE)
        assert EDGES.TARGET_INSIDE_QUAD_EDGE_LOOP not in tokens

    def test_active_edge_isolated(self) -> None:
        data = _make_quad().build()
        data["edge_select"][0] = 1
        tokens = _mesh(data, active_edge=0, mode_flags=MODE_EDGE)
        assert SELECTION.ISOLATED_TARGET in tokens

    def test_active_edge_dangling(self) -> None:
        # The selected edge 1 touches the active edge 0 only at vertex 1.
        mesh = _make_quad()
        data = mesh.build()
        data["edge_select"][0] = 1
        data["edge_select"][1] = 1
        tokens = _mesh(data, active_edge=0, mode_flags=MODE_EDGE)
        assert EDGES.TARGET_IS_DANGLING_EDGE in tokens

    def test_edge_mirror_x(self) -> None:
        mesh = _Mesh()
        vert_0 = mesh.add_vert( 1,  0, 0)
        vert_1 = mesh.add_vert( 1,  1, 0)
        vert_2 = mesh.add_vert(-1,  0, 0)
        vert_3 = mesh.add_vert(-1,  1, 0)
        edge_0 = mesh.add_edge(vert_0, vert_1)
        mesh.add_edge(vert_2, vert_3)
        data = mesh.build()
        tokens = _mesh(data, active_edge=edge_0, mode_flags=MODE_EDGE)
        assert EDGES.TARGET_HAS_MIRROR_X in tokens

    def test_edge_mirror_y(self) -> None:
        mesh = _Mesh()
        vert_0 = mesh.add_vert(0,  1, 0)
        vert_1 = mesh.add_vert(0,  2, 0)
        vert_2 = mesh.add_vert(0, -1, 0)
        vert_3 = mesh.add_vert(0, -2, 0)
        edge_0 = mesh.add_edge(vert_0, vert_1)
        mesh.add_edge(vert_2, vert_3)
        data = mesh.build()
        tokens = _mesh(data, active_edge=edge_0, mode_flags=MODE_EDGE)
        assert EDGES.TARGET_HAS_MIRROR_Y in tokens
        assert EDGES.TARGET_HAS_MIRROR_X not in tokens
        assert EDGES.TARGET_HAS_MIRROR_Z not in tokens

    def test_edge_mirror_z(self) -> None:
        mesh = _Mesh()
        vert_0 = mesh.add_vert(0, 0,  1)
        vert_1 = mesh.add_vert(0, 1,  1)
        vert_2 = mesh.add_vert(0, 0, -1)
        vert_3 = mesh.add_vert(0, 1, -1)
        edge_0 = mesh.add_edge(vert_0, vert_1)
        mesh.add_edge(vert_2, vert_3)
        data = mesh.build()
        tokens = _mesh(data, active_edge=edge_0, mode_flags=MODE_EDGE)
        assert EDGES.TARGET_HAS_MIRROR_Z in tokens
        assert EDGES.TARGET_HAS_MIRROR_X not in tokens
        assert EDGES.TARGET_HAS_MIRROR_Y not in tokens

    def test_edge_loop_closed_ring(self) -> None:
        data = _make_quad().build()
        data["edge_select"][:] = 1
        tokens = _mesh(data, mode_flags=MODE_EDGE)
        assert EDGES.SELECTION_HAS_EDGE_LOOPS in tokens

    def test_edge_loop_is_single_loop(self) -> None:
        data = _make_quad().build()
        data["edge_select"][:] = 1
        tokens = _mesh(data, mode_flags=MODE_EDGE)
        assert EDGES.SELECTION_IS_EDGE_LOOP in tokens
        assert EDGES.SELECTION_IS_EDGE_LOOPS in tokens

    def test_edge_loop_two_loops_not_is_loop(self) -> None:
        data = _make_two_separate_triangles().build()
        data["edge_select"][:] = 1
        tokens = _mesh(data, mode_flags=MODE_EDGE)
        assert EDGES.SELECTION_HAS_EDGE_LOOPS in tokens
        assert EDGES.SELECTION_IS_EDGE_LOOPS in tokens
        assert EDGES.SELECTION_IS_EDGE_LOOP not in tokens

    def test_edge_loop_only_not_set_when_chain_present(self) -> None:
        mesh = _Mesh()
        vert_0 = mesh.add_vert(0, 0, 0); vert_1 = mesh.add_vert(1, 0, 0)
        vert_2 = mesh.add_vert(1, 1, 0); vert_3 = mesh.add_vert(0, 1, 0)
        edge_0 = mesh.add_edge(vert_0, vert_1); edge_1 = mesh.add_edge(vert_1, vert_2)
        edge_2 = mesh.add_edge(vert_2, vert_3); edge_3 = mesh.add_edge(vert_3, vert_0)
        mesh.add_face([vert_0, vert_1, vert_2, vert_3], [edge_0, edge_1, edge_2, edge_3])
        vert_4 = mesh.add_vert(5, 0, 0); vert_5 = mesh.add_vert(6, 0, 0)
        mesh.add_edge(vert_4, vert_5)
        data = mesh.build()
        data["edge_select"][:] = 1
        tokens = _mesh(data, mode_flags=MODE_EDGE)
        assert EDGES.SELECTION_HAS_EDGE_LOOPS in tokens
        assert EDGES.SELECTION_IS_EDGE_LOOPS not in tokens

    def test_edge_chain_single_chain(self) -> None:
        data = _make_quad().build()
        data["edge_select"][0] = 1
        data["edge_select"][1] = 1
        data["edge_select"][2] = 1
        tokens = _mesh(data, mode_flags=MODE_EDGE)
        assert EDGES.SELECTION_IS_EDGE_CHAIN in tokens
        assert EDGES.SELECTION_HAS_EDGE_CHAINS in tokens
        assert EDGES.SELECTION_IS_EDGE_CHAINS in tokens

    def test_edge_chain_two_chains_not_is_chain(self) -> None:
        mesh = _Mesh()
        vert_0 = mesh.add_vert(0, 0, 0); vert_1 = mesh.add_vert(1, 0, 0); vert_2 = mesh.add_vert(2, 0, 0)
        vert_3 = mesh.add_vert(5, 0, 0); vert_4 = mesh.add_vert(6, 0, 0); vert_5 = mesh.add_vert(7, 0, 0)
        mesh.add_edge(vert_0, vert_1); mesh.add_edge(vert_1, vert_2)
        mesh.add_edge(vert_3, vert_4); mesh.add_edge(vert_4, vert_5)
        data = mesh.build()
        data["edge_select"][:] = 1
        tokens = _mesh(data, mode_flags=MODE_EDGE)
        assert EDGES.SELECTION_HAS_EDGE_CHAINS in tokens
        assert EDGES.SELECTION_IS_EDGE_CHAINS in tokens
        assert EDGES.SELECTION_IS_EDGE_CHAIN not in tokens

    def test_edge_chain_not_set_for_loop(self) -> None:
        data = _make_quad().build()
        data["edge_select"][:] = 1
        tokens = _mesh(data, mode_flags=MODE_EDGE)
        assert EDGES.SELECTION_HAS_EDGE_CHAINS not in tokens
        assert EDGES.SELECTION_IS_EDGE_CHAIN not in tokens

    def test_edge_lengths_uniform(self) -> None:
        data = _make_quad().build()
        data["edge_select"][0] = 1
        data["edge_select"][2] = 1
        tokens = _mesh(data, mode_flags=MODE_EDGE)
        assert EDGES.SELECTION_HAS_UNIFORM_LENGTHS in tokens
        assert EDGES.SELECTION_HAS_VARIED_LENGTHS not in tokens

    def test_edge_lengths_varied(self) -> None:
        # Edge 0 is 1 long, and edge 1 is about 1.118 long.
        data = _make_triangle().build()
        data["edge_select"][0] = 1
        data["edge_select"][1] = 1
        tokens = _mesh(data, mode_flags=MODE_EDGE)
        assert EDGES.SELECTION_HAS_VARIED_LENGTHS in tokens
        assert EDGES.SELECTION_HAS_UNIFORM_LENGTHS not in tokens


class TestEdgeSelectionBridgeEnds:
    def _make_two_chains(self, length_a: int, length_b: int) -> MeshData:
        mesh = _Mesh()
        verts_a = [mesh.add_vert(float(index), 0.0, 0.0) for index in range(length_a + 1)]
        edges_a = [mesh.add_edge(verts_a[index], verts_a[index + 1]) for index in range(length_a)]
        verts_b = [mesh.add_vert(float(index), 5.0, 0.0) for index in range(length_b + 1)]
        edges_b = [mesh.add_edge(verts_b[index], verts_b[index + 1]) for index in range(length_b)]
        data = mesh.build()
        for edge in edges_a + edges_b:
            data["edge_select"][edge] = 1

        return data

    def _make_two_loops(self, length_a: int, length_b: int) -> MeshData:
        import math
        mesh = _Mesh()

        def add_loop(sides: int, offset_y: float) -> list[int]:
            verts = [
                mesh.add_vert(
                    math.cos(2 * math.pi * index / sides), math.sin(2 * math.pi * index / sides) + offset_y, 0.0,
                )
                for index in range(sides)
            ]

            return [mesh.add_edge(verts[index], verts[(index + 1) % sides]) for index in range(sides)]

        edges_a = add_loop(length_a, 0.0)
        edges_b = add_loop(length_b, 10.0)
        data = mesh.build()
        for edge in edges_a + edges_b:
            data["edge_select"][edge] = 1

        return data

    def test_two_equal_chains(self) -> None:
        data = self._make_two_chains(3, 3)
        tokens = _mesh(data, mode_flags=MODE_EDGE)
        assert EDGES.SELECTION_HAS_BRIDGE_ENDS in tokens

    def test_two_unequal_chains(self) -> None:
        data = self._make_two_chains(3, 4)
        tokens = _mesh(data, mode_flags=MODE_EDGE)
        assert EDGES.SELECTION_HAS_BRIDGE_ENDS in tokens

    def test_two_equal_loops(self) -> None:
        data = self._make_two_loops(4, 4)
        tokens = _mesh(data, mode_flags=MODE_EDGE)
        assert EDGES.SELECTION_HAS_BRIDGE_ENDS in tokens

    def test_two_unequal_loops(self) -> None:
        data = self._make_two_loops(4, 5)
        tokens = _mesh(data, mode_flags=MODE_EDGE)
        assert EDGES.SELECTION_HAS_BRIDGE_ENDS in tokens

    def test_one_chain_one_loop(self) -> None:
        import math
        mesh = _Mesh()
        vert_0 = mesh.add_vert(0, 0, 0); vert_1 = mesh.add_vert(1, 0, 0); vert_2 = mesh.add_vert(2, 0, 0)
        chain_edge_0 = mesh.add_edge(vert_0, vert_1); chain_edge_1 = mesh.add_edge(vert_1, vert_2)
        sides = 4
        verts = [
            mesh.add_vert(math.cos(2 * math.pi * index / sides), math.sin(2 * math.pi * index / sides) + 5.0, 0.0)
            for index in range(sides)
        ]
        loop_edges = [mesh.add_edge(verts[index], verts[(index + 1) % sides]) for index in range(sides)]
        data = mesh.build()
        for edge in [chain_edge_0, chain_edge_1] + loop_edges:
            data["edge_select"][edge] = 1
        tokens = _mesh(data, mode_flags=MODE_EDGE)
        assert EDGES.SELECTION_HAS_BRIDGE_ENDS not in tokens

    def test_single_chain(self) -> None:
        # The second chain has no edges.
        data = self._make_two_chains(3, 0)
        tokens = _mesh(data, mode_flags=MODE_EDGE)
        assert EDGES.SELECTION_HAS_BRIDGE_ENDS not in tokens

    def test_three_equal_chains(self) -> None:
        mesh = _Mesh()
        for offset in range(3):
            vert_0 = mesh.add_vert(0.0, float(offset) * 5, 0.0)
            vert_1 = mesh.add_vert(1.0, float(offset) * 5, 0.0)
            vert_2 = mesh.add_vert(2.0, float(offset) * 5, 0.0)
            mesh.add_edge(vert_0, vert_1)
            mesh.add_edge(vert_1, vert_2)
        data = mesh.build()
        data["edge_select"][:] = 1
        tokens = _mesh(data, mode_flags=MODE_EDGE)
        assert EDGES.SELECTION_HAS_BRIDGE_ENDS not in tokens


# Vertex `row * 3 + column` is at (`column`, `2 - row`), and the faces are numbered in
# the same order. The edges on the grid's border and those inside it are also returned.
def _make_2x2_grid() -> tuple[_Mesh, list[int], list[int]]:
    mesh = _Mesh()
    vert_0 = mesh.add_vert(0, 2, 0); vert_1 = mesh.add_vert(1, 2, 0); vert_2 = mesh.add_vert(2, 2, 0)
    vert_3 = mesh.add_vert(0, 1, 0); vert_4 = mesh.add_vert(1, 1, 0); vert_5 = mesh.add_vert(2, 1, 0)
    vert_6 = mesh.add_vert(0, 0, 0); vert_7 = mesh.add_vert(1, 0, 0); vert_8 = mesh.add_vert(2, 0, 0)
    edge_0  = mesh.add_edge(vert_0, vert_1); edge_1  = mesh.add_edge(vert_1, vert_2)
    edge_2  = mesh.add_edge(vert_3, vert_4); edge_3  = mesh.add_edge(vert_4, vert_5)
    edge_4  = mesh.add_edge(vert_6, vert_7); edge_5  = mesh.add_edge(vert_7, vert_8)
    edge_6  = mesh.add_edge(vert_0, vert_3); edge_7  = mesh.add_edge(vert_3, vert_6)
    edge_8  = mesh.add_edge(vert_1, vert_4); edge_9  = mesh.add_edge(vert_4, vert_7)
    edge_10 = mesh.add_edge(vert_2, vert_5); edge_11 = mesh.add_edge(vert_5, vert_8)
    mesh.add_face([vert_0, vert_1, vert_4, vert_3], [edge_0, edge_8, edge_2, edge_6])
    mesh.add_face([vert_1, vert_2, vert_5, vert_4], [edge_1, edge_10, edge_3, edge_8])
    mesh.add_face([vert_3, vert_4, vert_7, vert_6], [edge_2, edge_9, edge_4, edge_7])
    mesh.add_face([vert_4, vert_5, vert_8, vert_7], [edge_3, edge_11, edge_5, edge_9])
    outer = [edge_0, edge_1, edge_4, edge_5, edge_6, edge_7, edge_10, edge_11]
    inner = [edge_2, edge_3, edge_8, edge_9]

    return mesh, outer, inner


class TestEdgeSelectionQuadLoops:
    def test_open_interior_loop(self) -> None:
        # Edges 2 and 3 cross the middle vertex and end at the border.
        mesh, _, _ = _make_2x2_grid()
        data = mesh.build()
        data["edge_select"][[2, 3]] = 1
        tokens = _mesh(data, mode_flags=MODE_EDGE)
        assert EDGES.SELECTION_IS_QUAD_EDGE_LOOPS in tokens

    def test_open_naked_loop(self) -> None:
        # Edges 0 and 1 run along the top border and end at the corners.
        mesh, _, _ = _make_2x2_grid()
        data = mesh.build()
        data["edge_select"][[0, 1]] = 1
        tokens = _mesh(data, mode_flags=MODE_EDGE)
        assert EDGES.SELECTION_IS_QUAD_EDGE_LOOPS in tokens

    def test_closed_naked_loop(self) -> None:
        data = _make_square_frame().build()
        data["edge_select"][[0, 1, 2, 3]] = 1
        tokens = _mesh(data, mode_flags=MODE_EDGE)
        assert EDGES.SELECTION_IS_QUAD_EDGE_LOOPS in tokens

    def test_two_separate_loops(self) -> None:
        mesh, _, _ = _make_2x2_grid()
        data = mesh.build()
        data["edge_select"][[0, 1, 2, 3]] = 1
        tokens = _mesh(data, mode_flags=MODE_EDGE)
        assert EDGES.SELECTION_IS_QUAD_EDGE_LOOPS in tokens

    def test_partial_loop(self) -> None:
        # The loop continues from edge 6 into edge 7, which is not selected.
        mesh, _, _ = _make_2x2_grid()
        data = mesh.build()
        data["edge_select"][6] = 1
        tokens = _mesh(data, mode_flags=MODE_EDGE)
        assert EDGES.SELECTION_IS_QUAD_EDGE_LOOPS not in tokens

    def test_crossing_loops(self) -> None:
        # Two loops cross at the middle vertex, so the selection is one component that is not a single loop.
        mesh, _, _ = _make_2x2_grid()
        data = mesh.build()
        data["edge_select"][[2, 3, 8, 9]] = 1
        tokens = _mesh(data, mode_flags=MODE_EDGE)
        assert EDGES.SELECTION_IS_QUAD_EDGE_LOOPS not in tokens

    def test_loop_with_extra_component(self) -> None:
        mesh, _, _ = _make_2x2_grid()
        data = mesh.build()
        data["edge_select"][[2, 3, 6]] = 1
        tokens = _mesh(data, mode_flags=MODE_EDGE)
        assert EDGES.SELECTION_IS_QUAD_EDGE_LOOPS not in tokens

    def test_single_quad_ring(self) -> None:
        # The loop cannot continue past a vertex with two edges, so each edge is a loop of its own.
        data = _make_quad().build()
        data["edge_select"][:] = 1
        tokens = _mesh(data, mode_flags=MODE_EDGE)
        assert EDGES.SELECTION_IS_QUAD_EDGE_LOOPS not in tokens

    def test_wire_chain(self) -> None:
        mesh = _Mesh()
        vert_0 = mesh.add_vert(0, 0, 0); vert_1 = mesh.add_vert(1, 0, 0); vert_2 = mesh.add_vert(2, 0, 0)
        mesh.add_edge(vert_0, vert_1); mesh.add_edge(vert_1, vert_2)
        data = mesh.build()
        data["edge_select"][:] = 1
        tokens = _mesh(data, mode_flags=MODE_EDGE)
        assert EDGES.SELECTION_IS_QUAD_EDGE_LOOPS not in tokens


class TestEdgeSelectionLoopBoundaries:
    def test_2x2_grid_all_edges(self) -> None:
        mesh, _, _ = _make_2x2_grid()
        data = mesh.build()
        data["edge_select"][:] = 1
        tokens = _mesh(data, mode_flags=MODE_EDGE)
        assert EDGES.SELECTION_HAS_EDGE_LOOP_BOUNDARIES in tokens
        assert EDGES.SELECTION_IS_EDGE_LOOP_BOUNDARIES in tokens

    def test_single_quad_all_edges(self) -> None:
        data = _make_quad().build()
        data["edge_select"][:] = 1
        tokens = _mesh(data, mode_flags=MODE_EDGE)
        assert EDGES.SELECTION_HAS_EDGE_LOOP_BOUNDARIES in tokens
        assert EDGES.SELECTION_IS_EDGE_LOOP_BOUNDARIES in tokens

    def test_two_separate_valid_patches(self) -> None:
        mesh = _Mesh()
        for offset in [0.0, 5.0]:
            vert_0 = mesh.add_vert(offset,     0, 0); vert_1 = mesh.add_vert(offset + 1, 0, 0)
            vert_2 = mesh.add_vert(offset + 1, 1, 0); vert_3 = mesh.add_vert(offset,     1, 0)
            edge_0 = mesh.add_edge(vert_0, vert_1); edge_1 = mesh.add_edge(vert_1, vert_2)
            edge_2 = mesh.add_edge(vert_2, vert_3); edge_3 = mesh.add_edge(vert_3, vert_0)
            mesh.add_face([vert_0, vert_1, vert_2, vert_3], [edge_0, edge_1, edge_2, edge_3])
        data = mesh.build()
        data["edge_select"][:] = 1
        tokens = _mesh(data, mode_flags=MODE_EDGE)
        assert EDGES.SELECTION_HAS_EDGE_LOOP_BOUNDARIES in tokens
        assert EDGES.SELECTION_IS_EDGE_LOOP_BOUNDARIES in tokens

    def test_outer_loop_only_absent(self) -> None:
        # No face has all its edges selected.
        mesh, outer, _ = _make_2x2_grid()
        data = mesh.build()
        for edge in outer:
            data["edge_select"][edge] = 1
        tokens = _mesh(data, mode_flags=MODE_EDGE)
        assert EDGES.SELECTION_HAS_EDGE_LOOP_BOUNDARIES not in tokens
        assert EDGES.SELECTION_IS_EDGE_LOOP_BOUNDARIES not in tokens

    def test_missing_inner_edge_absent(self) -> None:
        # Two faces do not have all their edges selected.
        mesh, _, inner = _make_2x2_grid()
        data = mesh.build()
        data["edge_select"][:] = 1
        data["edge_select"][inner[0]] = 0
        tokens = _mesh(data, mode_flags=MODE_EDGE)
        assert EDGES.SELECTION_HAS_EDGE_LOOP_BOUNDARIES not in tokens
        assert EDGES.SELECTION_IS_EDGE_LOOP_BOUNDARIES not in tokens

    def test_wire_edge_in_selection_absent(self) -> None:
        # The wire edge joins the grid at vertex 0, and it belongs to no face.
        mesh, _, _ = _make_2x2_grid()
        extra_vert = mesh.add_vert(10, 0, 0)
        mesh.add_edge(0, extra_vert)
        data = mesh.build()
        data["edge_select"][:] = 1
        tokens = _mesh(data, mode_flags=MODE_EDGE)
        assert EDGES.SELECTION_HAS_EDGE_LOOP_BOUNDARIES not in tokens
        assert EDGES.SELECTION_IS_EDGE_LOOP_BOUNDARIES not in tokens

    def test_is_loop_boundaries_absent_with_invalid_component(self) -> None:
        # The second component is the outline of a quad with no face.
        mesh = _Mesh()
        vert_0 = mesh.add_vert(0, 0, 0); vert_1 = mesh.add_vert(1, 0, 0)
        vert_2 = mesh.add_vert(1, 1, 0); vert_3 = mesh.add_vert(0, 1, 0)
        edge_0 = mesh.add_edge(vert_0, vert_1); edge_1 = mesh.add_edge(vert_1, vert_2)
        edge_2 = mesh.add_edge(vert_2, vert_3); edge_3 = mesh.add_edge(vert_3, vert_0)
        mesh.add_face([vert_0, vert_1, vert_2, vert_3], [edge_0, edge_1, edge_2, edge_3])
        vert_4 = mesh.add_vert(5, 0, 0); vert_5 = mesh.add_vert(6, 0, 0)
        vert_6 = mesh.add_vert(6, 1, 0); vert_7 = mesh.add_vert(5, 1, 0)
        mesh.add_edge(vert_4, vert_5); mesh.add_edge(vert_5, vert_6)
        mesh.add_edge(vert_6, vert_7); mesh.add_edge(vert_7, vert_4)
        data = mesh.build()
        data["edge_select"][:] = 1
        tokens = _mesh(data, mode_flags=MODE_EDGE)
        assert EDGES.SELECTION_HAS_EDGE_LOOP_BOUNDARIES in tokens
        assert EDGES.SELECTION_IS_EDGE_LOOP_BOUNDARIES not in tokens


class TestSelectionHasDissolvable:
    def test_edge_dissolvable_flat(self) -> None:
        mesh, shared_edge = _make_two_quads()
        data = mesh.build()
        data["face_normals"][0] = [0, 0, 1]
        data["face_normals"][1] = [0, 0, 1]
        data["edge_select"][shared_edge] = 1
        tokens = _mesh(data, mode_flags=MODE_EDGE)
        assert EDGES.SELECTION_HAS_DISSOLVABLE in tokens

    def test_edge_not_dissolvable_angled(self) -> None:
        # The faces meet at 45°, and an edge is only dissolvable up to 5°.
        import math
        mesh, shared_edge = _make_two_quads()
        data = mesh.build()
        a = math.radians(45)
        data["face_normals"][0] = [0, 0, 1]
        data["face_normals"][1] = [0, math.sin(a), math.cos(a)]
        data["edge_select"][shared_edge] = 1
        tokens = _mesh(data, mode_flags=MODE_EDGE)
        assert EDGES.SELECTION_HAS_DISSOLVABLE not in tokens

    def test_edge_not_dissolvable_boundary(self) -> None:
        data = _make_quad().build()
        data["edge_select"][0] = 1
        tokens = _mesh(data, mode_flags=MODE_EDGE)
        assert EDGES.SELECTION_HAS_DISSOLVABLE not in tokens

    def test_vertex_dissolvable_collinear(self) -> None:
        mesh = _Mesh()
        vert_0 = mesh.add_vert(0, 0, 0)
        vert_1 = mesh.add_vert(1, 0, 0)
        vert_2 = mesh.add_vert(2, 0, 0)
        mesh.add_edge(vert_0, vert_1)
        mesh.add_edge(vert_1, vert_2)
        data = mesh.build()
        data["vert_select"][vert_1] = 1
        tokens = _mesh(data, mode_flags=MODE_VERT)
        assert VERTICES.SELECTION_HAS_DISSOLVABLE in tokens

    def test_vertex_not_dissolvable_corner(self) -> None:
        data = _make_quad().build()
        data["vert_select"][0] = 1
        tokens = _mesh(data, mode_flags=MODE_VERT)
        assert VERTICES.SELECTION_HAS_DISSOLVABLE not in tokens

    def test_vertex_not_dissolvable_junction(self) -> None:
        # The middle vertex has four edges.
        mesh, _outer, _inner = _make_2x2_grid()
        data = mesh.build()
        data["vert_select"][4] = 1
        tokens = _mesh(data, mode_flags=MODE_VERT)
        assert VERTICES.SELECTION_HAS_DISSOLVABLE not in tokens

    def test_mesh_dissolvable_via_edge(self) -> None:
        mesh, shared_edge = _make_two_quads()
        data = mesh.build()
        data["face_normals"][0] = [0, 0, 1]
        data["face_normals"][1] = [0, 0, 1]
        data["edge_select"][shared_edge] = 1
        tokens = _mesh(data, mode_flags=MODE_EDGE)
        assert MESH.SELECTION_HAS_DISSOLVABLE in tokens

    def test_mesh_dissolvable_via_vertex(self) -> None:
        mesh = _Mesh()
        vert_0 = mesh.add_vert(0, 0, 0)
        vert_1 = mesh.add_vert(1, 0, 0)
        vert_2 = mesh.add_vert(2, 0, 0)
        mesh.add_edge(vert_0, vert_1)
        mesh.add_edge(vert_1, vert_2)
        data = mesh.build()
        data["vert_select"][vert_1] = 1
        tokens = _mesh(data, mode_flags=MODE_VERT)
        assert MESH.SELECTION_HAS_DISSOLVABLE in tokens


class TestMeshSelectionCircularizable:
    def test_square_uniform_absent(self) -> None:
        data = _make_quad().build()
        data["edge_select"][:] = 1
        tokens = _mesh(data, mode_flags=MODE_EDGE)
        assert MESH.SELECTION_IS_CIRCULARIZABLE not in tokens

    def test_equilateral_triangle_absent(self) -> None:
        import math
        mesh = _Mesh()
        vert_0 = mesh.add_vert(0, 0, 0)
        vert_1 = mesh.add_vert(1, 0, 0)
        vert_2 = mesh.add_vert(0.5, math.sqrt(3) / 2, 0)
        edge_0 = mesh.add_edge(vert_0, vert_1); edge_1 = mesh.add_edge(vert_1, vert_2); edge_2 = mesh.add_edge(
            vert_2, vert_0,
        )
        mesh.add_face([vert_0, vert_1, vert_2], [edge_0, edge_1, edge_2])
        data = mesh.build()
        data["edge_select"][:] = 1
        tokens = _mesh(data, mode_flags=MODE_EDGE)
        assert MESH.SELECTION_IS_CIRCULARIZABLE not in tokens

    def test_trapezoid_present(self) -> None:
        # The corners are 90°, 45°, 135° and 90°.
        mesh = _Mesh()
        vert_0 = mesh.add_vert(0, 0, 0); vert_1 = mesh.add_vert(3, 0, 0)
        vert_2 = mesh.add_vert(2, 1, 0); vert_3 = mesh.add_vert(0, 1, 0)
        edge_0 = mesh.add_edge(vert_0, vert_1); edge_1 = mesh.add_edge(vert_1, vert_2)
        edge_2 = mesh.add_edge(vert_2, vert_3); edge_3 = mesh.add_edge(vert_3, vert_0)
        mesh.add_face([vert_0, vert_1, vert_2, vert_3], [edge_0, edge_1, edge_2, edge_3])
        data = mesh.build()
        data["edge_select"][:] = 1
        tokens = _mesh(data, mode_flags=MODE_EDGE)
        assert MESH.SELECTION_IS_CIRCULARIZABLE in tokens

    def test_isosceles_triangle_present(self) -> None:
        # The base corners are about 63°, and the top corner is about 53°.
        data = _make_triangle().build()
        data["edge_select"][:] = 1
        tokens = _mesh(data, mode_flags=MODE_EDGE)
        assert MESH.SELECTION_IS_CIRCULARIZABLE in tokens

    def test_2x2_patch_present(self) -> None:
        # The boundary has four 90° corners and four straight vertices between them.
        mesh, _outer, _inner = _make_2x2_grid()
        data = mesh.build()
        data["edge_select"][:] = 1
        tokens = _mesh(data, mode_flags=MODE_EDGE)
        assert MESH.SELECTION_IS_CIRCULARIZABLE in tokens

    def test_l_shape_absent(self) -> None:
        # Three quads in an L, so the boundary has a reflex corner inside the L.
        mesh = _Mesh()
        vert_00 = mesh.add_vert(0, 0, 0); vert_10 = mesh.add_vert(1, 0, 0)
        vert_11 = mesh.add_vert(1, 1, 0); vert_01 = mesh.add_vert(0, 1, 0)
        quad1_bottom = mesh.add_edge(vert_00, vert_10); quad1_right = mesh.add_edge(vert_10, vert_11)
        quad1_top = mesh.add_edge(vert_11, vert_01); quad1_left = mesh.add_edge(vert_01, vert_00)
        mesh.add_face([vert_00, vert_10, vert_11, vert_01], [quad1_bottom, quad1_right, quad1_top, quad1_left])
        vert_20 = mesh.add_vert(2, 0, 0); vert_21 = mesh.add_vert(2, 1, 0)
        quad2_bottom = mesh.add_edge(vert_10, vert_20); quad2_right = mesh.add_edge(vert_20, vert_21)
        quad2_top = mesh.add_edge(vert_21, vert_11)
        mesh.add_face([vert_10, vert_20, vert_21, vert_11], [quad2_bottom, quad2_right, quad2_top, quad1_right])
        vert_22 = mesh.add_vert(2, 2, 0); vert_12 = mesh.add_vert(1, 2, 0)
        quad3_right = mesh.add_edge(vert_21, vert_22); quad3_top = mesh.add_edge(vert_22, vert_12)
        quad3_left = mesh.add_edge(vert_12, vert_11)
        mesh.add_face([vert_21, vert_22, vert_12, vert_11], [quad3_right, quad3_top, quad3_left, quad2_top])
        data = mesh.build()
        data["edge_select"][:] = 1
        tokens = _mesh(data, mode_flags=MODE_EDGE)
        assert MESH.SELECTION_IS_CIRCULARIZABLE not in tokens

    def test_open_chain_absent(self) -> None:
        data = _make_quad().build()
        data["edge_select"][0] = 1
        data["edge_select"][1] = 1
        data["edge_select"][2] = 1
        tokens = _mesh(data, mode_flags=MODE_EDGE)
        assert MESH.SELECTION_IS_CIRCULARIZABLE not in tokens

    def test_nothing_selected_absent(self) -> None:
        data = _make_quad().build()
        tokens = _mesh(data, mode_flags=MODE_EDGE)
        assert MESH.SELECTION_IS_CIRCULARIZABLE not in tokens

    def test_emitted_in_vertex_mode(self) -> None:
        mesh = _Mesh()
        vert_0 = mesh.add_vert(0, 0, 0); vert_1 = mesh.add_vert(3, 0, 0)
        vert_2 = mesh.add_vert(2, 1, 0); vert_3 = mesh.add_vert(0, 1, 0)
        edge_0 = mesh.add_edge(vert_0, vert_1); edge_1 = mesh.add_edge(vert_1, vert_2)
        edge_2 = mesh.add_edge(vert_2, vert_3); edge_3 = mesh.add_edge(vert_3, vert_0)
        mesh.add_face([vert_0, vert_1, vert_2, vert_3], [edge_0, edge_1, edge_2, edge_3])
        data = mesh.build()
        data["edge_select"][:] = 1
        tokens = _mesh(data, mode_flags=MODE_VERT)
        assert MESH.SELECTION_IS_CIRCULARIZABLE in tokens

    def test_emitted_in_face_mode(self) -> None:
        mesh = _Mesh()
        vert_0 = mesh.add_vert(0, 0, 0); vert_1 = mesh.add_vert(3, 0, 0)
        vert_2 = mesh.add_vert(2, 1, 0); vert_3 = mesh.add_vert(0, 1, 0)
        edge_0 = mesh.add_edge(vert_0, vert_1); edge_1 = mesh.add_edge(vert_1, vert_2)
        edge_2 = mesh.add_edge(vert_2, vert_3); edge_3 = mesh.add_edge(vert_3, vert_0)
        mesh.add_face([vert_0, vert_1, vert_2, vert_3], [edge_0, edge_1, edge_2, edge_3])
        data = mesh.build()
        data["edge_select"][:] = 1
        tokens = _mesh(data, mode_flags=MODE_FACE)
        assert MESH.SELECTION_IS_CIRCULARIZABLE in tokens


class TestAnalyzeEditMeshFaceMode:
    def test_face_type_scan_no_active(self) -> None:
        triangle_data  = _make_triangle().build()
        quad_data = _make_quad().build()
        ngon_data = _make_ngon(5).build()

        assert MESH.HAS_TRIANGLES  in _mesh(triangle_data,  mode_flags=MODE_FACE)
        assert MESH.HAS_QUADS in _mesh(quad_data, mode_flags=MODE_FACE)
        assert MESH.HAS_NGONS in _mesh(ngon_data, mode_flags=MODE_FACE)

    def test_active_face_type_triangle(self) -> None:
        data = _make_triangle().build()
        data["face_select"][0] = 1
        tokens = _mesh(data, active_face=0, mode_flags=MODE_FACE)
        assert FACES.TARGET_IS_TRIANGLE in tokens

    def test_active_face_type_quad(self) -> None:
        data = _make_quad().build()
        data["face_select"][0] = 1
        tokens = _mesh(data, active_face=0, mode_flags=MODE_FACE)
        assert FACES.TARGET_IS_QUAD in tokens

    def test_active_face_type_ngon(self) -> None:
        data = _make_ngon(5).build()
        data["face_select"][0] = 1
        tokens = _mesh(data, active_face=0, mode_flags=MODE_FACE)
        assert FACES.TARGET_IS_NGON in tokens

    def test_selection_has_triangles(self) -> None:
        data = _make_triangle().build()
        data["face_select"][0] = 1
        assert FACES.SELECTION_HAS_TRIANGLES in _mesh(data, mode_flags=MODE_FACE)

    def test_selection_has_quads(self) -> None:
        data = _make_quad().build()
        data["face_select"][0] = 1
        assert FACES.SELECTION_HAS_QUADS in _mesh(data, mode_flags=MODE_FACE)

    def test_selection_has_ngons(self) -> None:
        data = _make_ngon(5).build()
        data["face_select"][0] = 1
        assert FACES.SELECTION_HAS_NGONS in _mesh(data, mode_flags=MODE_FACE)

    def test_selection_is_triangles_all_triangles(self) -> None:
        mesh = _Mesh()
        vert_0 = mesh.add_vert(0, 0, 0); vert_1 = mesh.add_vert(1, 0, 0); vert_2 = mesh.add_vert(0, 1, 0)
        vert_3 = mesh.add_vert(2, 0, 0); vert_4 = mesh.add_vert(1, 1, 0)
        edge_0 = mesh.add_edge(vert_0, vert_1); edge_1 = mesh.add_edge(vert_1, vert_2); edge_2 = mesh.add_edge(
            vert_2, vert_0,
        )
        edge_3 = mesh.add_edge(vert_1, vert_3); edge_4 = mesh.add_edge(vert_3, vert_4); edge_5 = mesh.add_edge(
            vert_4, vert_1,
        )
        mesh.add_face([vert_0, vert_1, vert_2], [edge_0, edge_1, edge_2])
        mesh.add_face([vert_1, vert_3, vert_4], [edge_3, edge_4, edge_5])
        data = mesh.build()
        data["face_select"][0] = 1
        data["face_select"][1] = 1
        tokens = _mesh(data, mode_flags=MODE_FACE)
        assert FACES.SELECTION_IS_TRIANGLES in tokens
        assert FACES.SELECTION_IS_QUADS not in tokens
        assert FACES.SELECTION_IS_NGONS not in tokens

    def test_selection_is_quads_all_quads(self) -> None:
        mesh, _ = _make_two_quads()
        data = mesh.build()
        data["face_select"][0] = 1
        data["face_select"][1] = 1
        tokens = _mesh(data, mode_flags=MODE_FACE)
        assert FACES.SELECTION_IS_QUADS in tokens
        assert FACES.SELECTION_IS_TRIANGLES not in tokens
        assert FACES.SELECTION_IS_NGONS not in tokens

    def test_selection_is_ngons_all_ngons(self) -> None:
        mesh = _Mesh()
        vert_0 = mesh.add_vert(0, 0, 0); vert_1 = mesh.add_vert(1, 0, 0); vert_2 = mesh.add_vert(2, 0, 0)
        vert_3 = mesh.add_vert(2, 1, 0); vert_4 = mesh.add_vert(0, 1, 0)
        vert_5 = mesh.add_vert(10, 0, 0); vert_6 = mesh.add_vert(11, 0, 0); vert_7 = mesh.add_vert(12, 0, 0)
        vert_8 = mesh.add_vert(12, 1, 0); vert_9 = mesh.add_vert(10, 1, 0)
        edge_0 = mesh.add_edge(vert_0, vert_1); edge_1 = mesh.add_edge(vert_1, vert_2); edge_2 = mesh.add_edge(
            vert_2, vert_3,
        )
        edge_3 = mesh.add_edge(vert_3, vert_4); edge_4 = mesh.add_edge(vert_4, vert_0)
        edge_5 = mesh.add_edge(vert_5, vert_6); edge_6 = mesh.add_edge(vert_6, vert_7); edge_7 = mesh.add_edge(
            vert_7, vert_8,
        )
        edge_8 = mesh.add_edge(vert_8, vert_9); edge_9 = mesh.add_edge(vert_9, vert_5)
        mesh.add_face([vert_0, vert_1, vert_2, vert_3, vert_4], [edge_0, edge_1, edge_2, edge_3, edge_4])
        mesh.add_face([vert_5, vert_6, vert_7, vert_8, vert_9], [edge_5, edge_6, edge_7, edge_8, edge_9])
        data = mesh.build()
        data["face_select"][0] = 1
        data["face_select"][1] = 1
        tokens = _mesh(data, mode_flags=MODE_FACE)
        assert FACES.SELECTION_IS_NGONS in tokens
        assert FACES.SELECTION_IS_TRIANGLES not in tokens
        assert FACES.SELECTION_IS_QUADS not in tokens

    def test_selection_is_triangles_not_emitted_mixed(self) -> None:
        mesh = _Mesh()
        vert_0 = mesh.add_vert(0, 0, 0); vert_1 = mesh.add_vert(1, 0, 0); vert_2 = mesh.add_vert(0, 1, 0)
        vert_3 = mesh.add_vert(2, 0, 0); vert_4 = mesh.add_vert(2, 1, 0)
        edge_0 = mesh.add_edge(vert_0, vert_1); edge_1 = mesh.add_edge(vert_1, vert_2); edge_2 = mesh.add_edge(
            vert_2, vert_0,
        )
        edge_3 = mesh.add_edge(vert_1, vert_3); edge_4 = mesh.add_edge(vert_3, vert_4); edge_5 = mesh.add_edge(
            vert_4, vert_2,
        ); edge_6 = mesh.add_edge(vert_2, vert_1)
        mesh.add_face([vert_0, vert_1, vert_2], [edge_0, edge_1, edge_2])
        mesh.add_face([vert_1, vert_3, vert_4, vert_2], [edge_3, edge_4, edge_5, edge_6])
        data = mesh.build()
        data["face_select"][0] = 1
        data["face_select"][1] = 1
        tokens = _mesh(data, mode_flags=MODE_FACE)
        assert FACES.SELECTION_IS_TRIANGLES not in tokens
        assert FACES.SELECTION_IS_QUADS not in tokens
        assert FACES.SELECTION_IS_NGONS not in tokens

    def test_selection_is_all_not_emitted_when_unselected(self) -> None:
        data = _make_quad().build()
        tokens = _mesh(data, mode_flags=MODE_FACE)
        assert FACES.SELECTION_IS_TRIANGLES not in tokens
        assert FACES.SELECTION_IS_QUADS not in tokens
        assert FACES.SELECTION_IS_NGONS not in tokens

    def test_selection_has_face_types_absent_when_unselected(self) -> None:
        data = _make_triangle().build()
        tokens = _mesh(data, mode_flags=MODE_FACE)
        assert FACES.SELECTION_HAS_TRIANGLES not in tokens

    def test_active_face_isolated(self) -> None:
        data = _make_quad().build()
        data["face_select"][0] = 1
        tokens = _mesh(data, active_face=0, mode_flags=MODE_FACE)
        assert SELECTION.ISOLATED_TARGET in tokens

    def test_face_islands_two_disconnected_triangles(self) -> None:
        data = _make_two_separate_triangles().build()
        tokens = _mesh(data, active_face=0, mode_flags=MODE_FACE)
        assert FACES.SELECTION_HAS_FACE_ISLANDS in tokens

    def test_no_face_islands_single_face(self) -> None:
        data = _make_quad().build()
        tokens = _mesh(data, active_face=0, mode_flags=MODE_FACE)
        assert FACES.SELECTION_HAS_FACE_ISLANDS not in tokens

    def test_connected_faces(self) -> None:
        mesh, _ = _make_two_quads()
        data = mesh.build()
        data["face_select"][0] = 1
        data["face_select"][1] = 1
        tokens = _mesh(data, mode_flags=MODE_FACE)
        assert FACES.SELECTION_HAS_CONNECTED_FACES in tokens

    def test_selection_is_patches_two_adjacent_quads(self) -> None:
        mesh, _ = _make_two_quads()
        data = mesh.build()
        data["face_select"][0] = 1
        data["face_select"][1] = 1
        tokens = _mesh(data, mode_flags=MODE_FACE)
        assert FACES.SELECTION_IS_PATCHES in tokens

    def test_selection_is_patches_two_separate_pairs(self) -> None:
        # Two separate pairs of quads.
        mesh = _Mesh()
        vert_0 = mesh.add_vert(0, 0, 0); vert_1 = mesh.add_vert(1, 0, 0); vert_2 = mesh.add_vert(2, 0, 0)
        vert_3 = mesh.add_vert(0, 1, 0); vert_4 = mesh.add_vert(1, 1, 0); vert_5 = mesh.add_vert(2, 1, 0)
        edge_0 = mesh.add_edge(vert_0, vert_1); edge_1 = mesh.add_edge(vert_1, vert_2)
        edge_2 = mesh.add_edge(vert_3, vert_4); edge_3 = mesh.add_edge(vert_4, vert_5)
        edge_4 = mesh.add_edge(vert_0, vert_3); edge_5 = mesh.add_edge(vert_1, vert_4); edge_6 = mesh.add_edge(
            vert_2, vert_5,
        )
        mesh.add_face([vert_0, vert_1, vert_4, vert_3], [edge_0, edge_5, edge_2, edge_4])
        mesh.add_face([vert_1, vert_2, vert_5, vert_4], [edge_1, edge_6, edge_3, edge_5])
        vert_6 = mesh.add_vert(10, 0, 0); vert_7 = mesh.add_vert(11, 0, 0); vert_8 = mesh.add_vert(12, 0, 0)
        vert_9 = mesh.add_vert(10, 1, 0); vert_10 = mesh.add_vert(11, 1, 0); vert_11 = mesh.add_vert(12, 1, 0)
        edge_7 = mesh.add_edge(vert_6, vert_7); edge_8 = mesh.add_edge(vert_7, vert_8)
        edge_9 = mesh.add_edge(vert_9, vert_10); edge_10 = mesh.add_edge(vert_10, vert_11)
        edge_11 = mesh.add_edge(vert_6, vert_9); edge_12 = mesh.add_edge(vert_7, vert_10); edge_13 = mesh.add_edge(
            vert_8, vert_11,
        )
        mesh.add_face([vert_6, vert_7, vert_10, vert_9], [edge_7, edge_12, edge_9, edge_11])
        mesh.add_face([vert_7, vert_8, vert_11, vert_10], [edge_8, edge_13, edge_10, edge_12])
        data = mesh.build()
        data["face_select"][:] = 1
        tokens = _mesh(data, mode_flags=MODE_FACE)
        assert FACES.SELECTION_IS_PATCHES in tokens

    def test_selection_is_patches_not_emitted_single_face(self) -> None:
        data = _make_quad().build()
        data["face_select"][0] = 1
        tokens = _mesh(data, mode_flags=MODE_FACE)
        assert FACES.SELECTION_IS_PATCHES not in tokens

    def test_selection_is_patches_not_emitted_disconnected(self) -> None:
        data = _make_two_separate_triangles().build()
        data["face_select"][0] = 1
        data["face_select"][1] = 1
        tokens = _mesh(data, mode_flags=MODE_FACE)
        assert FACES.SELECTION_IS_PATCHES not in tokens

    def test_selection_is_patches_not_emitted_mixed(self) -> None:
        # A pair of quads, and a quad on its own.
        mesh = _Mesh()
        vert_0 = mesh.add_vert(0, 0, 0); vert_1 = mesh.add_vert(1, 0, 0); vert_2 = mesh.add_vert(2, 0, 0)
        vert_3 = mesh.add_vert(0, 1, 0); vert_4 = mesh.add_vert(1, 1, 0); vert_5 = mesh.add_vert(2, 1, 0)
        edge_0 = mesh.add_edge(vert_0, vert_1); edge_1 = mesh.add_edge(vert_1, vert_2)
        edge_2 = mesh.add_edge(vert_3, vert_4); edge_3 = mesh.add_edge(vert_4, vert_5)
        edge_4 = mesh.add_edge(vert_0, vert_3); edge_5 = mesh.add_edge(vert_1, vert_4); edge_6 = mesh.add_edge(
            vert_2, vert_5,
        )
        mesh.add_face([vert_0, vert_1, vert_4, vert_3], [edge_0, edge_5, edge_2, edge_4])
        mesh.add_face([vert_1, vert_2, vert_5, vert_4], [edge_1, edge_6, edge_3, edge_5])
        vert_6 = mesh.add_vert(10, 0, 0); vert_7 = mesh.add_vert(11, 0, 0)
        vert_8 = mesh.add_vert(10, 1, 0); vert_9 = mesh.add_vert(11, 1, 0)
        edge_7 = mesh.add_edge(vert_6, vert_7); edge_8 = mesh.add_edge(vert_8, vert_9)
        edge_9 = mesh.add_edge(vert_6, vert_8); edge_10 = mesh.add_edge(vert_7, vert_9)
        mesh.add_face([vert_6, vert_7, vert_9, vert_8], [edge_7, edge_10, edge_8, edge_9])
        data = mesh.build()
        data["face_select"][0] = 1
        data["face_select"][1] = 1
        data["face_select"][2] = 1
        tokens = _mesh(data, mode_flags=MODE_FACE)
        assert FACES.SELECTION_IS_PATCHES not in tokens

    def test_face_mirror_x(self) -> None:
        mesh = _Mesh()
        vert_0 = mesh.add_vert( 1, 0, 0); vert_1 = mesh.add_vert( 1, 1, 0)
        vert_2 = mesh.add_vert( 2, 1, 0); vert_3 = mesh.add_vert( 2, 0, 0)
        vert_4 = mesh.add_vert(-1, 0, 0); vert_5 = mesh.add_vert(-1, 1, 0)
        vert_6 = mesh.add_vert(-2, 1, 0); vert_7 = mesh.add_vert(-2, 0, 0)
        edge_0 = mesh.add_edge(vert_0, vert_1); edge_1 = mesh.add_edge(vert_1, vert_2)
        edge_2 = mesh.add_edge(vert_2, vert_3); edge_3 = mesh.add_edge(vert_3, vert_0)
        edge_4 = mesh.add_edge(vert_4, vert_5); edge_5 = mesh.add_edge(vert_5, vert_6)
        edge_6 = mesh.add_edge(vert_6, vert_7); edge_7 = mesh.add_edge(vert_7, vert_4)
        mesh.add_face([vert_0, vert_1, vert_2, vert_3], [edge_0, edge_1, edge_2, edge_3])
        mesh.add_face([vert_4, vert_5, vert_6, vert_7], [edge_4, edge_5, edge_6, edge_7])
        data = mesh.build()
        data["face_select"][0] = 1
        tokens = _mesh(data, active_face=0, mode_flags=MODE_FACE)
        assert FACES.TARGET_HAS_MIRROR_X in tokens

    def test_face_mirror_y(self) -> None:
        mesh = _Mesh()
        vert_0 = mesh.add_vert(0,  1, 0); vert_1 = mesh.add_vert(1,  1, 0)
        vert_2 = mesh.add_vert(1,  2, 0); vert_3 = mesh.add_vert(0,  2, 0)
        vert_4 = mesh.add_vert(0, -1, 0); vert_5 = mesh.add_vert(1, -1, 0)
        vert_6 = mesh.add_vert(1, -2, 0); vert_7 = mesh.add_vert(0, -2, 0)
        edge_0 = mesh.add_edge(vert_0, vert_1); edge_1 = mesh.add_edge(vert_1, vert_2)
        edge_2 = mesh.add_edge(vert_2, vert_3); edge_3 = mesh.add_edge(vert_3, vert_0)
        edge_4 = mesh.add_edge(vert_4, vert_5); edge_5 = mesh.add_edge(vert_5, vert_6)
        edge_6 = mesh.add_edge(vert_6, vert_7); edge_7 = mesh.add_edge(vert_7, vert_4)
        mesh.add_face([vert_0, vert_1, vert_2, vert_3], [edge_0, edge_1, edge_2, edge_3])
        mesh.add_face([vert_4, vert_5, vert_6, vert_7], [edge_4, edge_5, edge_6, edge_7])
        data = mesh.build()
        data["face_select"][0] = 1
        tokens = _mesh(data, active_face=0, mode_flags=MODE_FACE)
        assert FACES.TARGET_HAS_MIRROR_Y in tokens

    def test_face_mirror_z(self) -> None:
        mesh = _Mesh()
        vert_0 = mesh.add_vert(0, 0,  1); vert_1 = mesh.add_vert(1, 0,  1)
        vert_2 = mesh.add_vert(1, 1,  1); vert_3 = mesh.add_vert(0, 1,  1)
        vert_4 = mesh.add_vert(0, 0, -1); vert_5 = mesh.add_vert(1, 0, -1)
        vert_6 = mesh.add_vert(1, 1, -1); vert_7 = mesh.add_vert(0, 1, -1)
        edge_0 = mesh.add_edge(vert_0, vert_1); edge_1 = mesh.add_edge(vert_1, vert_2)
        edge_2 = mesh.add_edge(vert_2, vert_3); edge_3 = mesh.add_edge(vert_3, vert_0)
        edge_4 = mesh.add_edge(vert_4, vert_5); edge_5 = mesh.add_edge(vert_5, vert_6)
        edge_6 = mesh.add_edge(vert_6, vert_7); edge_7 = mesh.add_edge(vert_7, vert_4)
        mesh.add_face([vert_0, vert_1, vert_2, vert_3], [edge_0, edge_1, edge_2, edge_3])
        mesh.add_face([vert_4, vert_5, vert_6, vert_7], [edge_4, edge_5, edge_6, edge_7])
        data = mesh.build()
        data["face_select"][0] = 1
        tokens = _mesh(data, active_face=0, mode_flags=MODE_FACE)
        assert FACES.TARGET_HAS_MIRROR_Z in tokens

    def test_loose_face(self) -> None:
        # A face is loose if each of its edges belongs only to that face.
        data = _make_quad().build()
        tokens = _mesh(data, mode_flags=MODE_FACE)
        assert MESH.HAS_LOOSE_FACES in tokens

    def test_interior_face(self) -> None:
        # A face is interior if one of its edges belongs to more than two faces. Here three triangles share edge 0.
        mesh = _Mesh()
        vert_0 = mesh.add_vert(0,  0,  0)
        vert_1 = mesh.add_vert(1,  0,  0)
        vert_2 = mesh.add_vert(0,  1,  0)
        vert_3 = mesh.add_vert(0,  0,  1)
        edge_0  = mesh.add_edge(vert_0, vert_1)
        edge_1  = mesh.add_edge(vert_1, vert_2); edge_2  = mesh.add_edge(vert_2, vert_0)
        edge_3  = mesh.add_edge(vert_1, vert_3); edge_4  = mesh.add_edge(vert_3, vert_0)
        vert_4  = mesh.add_vert(-1, 0, 0)
        edge_5  = mesh.add_edge(vert_1, vert_4); edge_6  = mesh.add_edge(vert_4, vert_0)
        mesh.add_face([vert_0, vert_1, vert_2], [edge_0, edge_1, edge_2])
        mesh.add_face([vert_0, vert_1, vert_3], [edge_0, edge_3, edge_4])
        mesh.add_face([vert_0, vert_1, vert_4], [edge_0, edge_5, edge_6])
        data = mesh.build()
        tokens = _mesh(data, mode_flags=MODE_FACE)
        assert MESH.HAS_INTERIOR_FACES in tokens


class TestFillTokens:
    def test_fillable_triangle_hole(self) -> None:
        data = _make_triangle_hole().build()
        data["edge_select"] = np.ones(3, dtype=np.uint8)
        tokens = _mesh(data, mode_flags=MODE_EDGE)
        assert MESH.SELECTION_IS_FILLABLE in tokens
        assert MESH.SELECTION_IS_GRID_FILLABLE in tokens

    def test_fillable_quad_hole(self) -> None:
        data = _make_quad_hole().build()
        data["edge_select"] = np.ones(4, dtype=np.uint8)
        tokens = _mesh(data, mode_flags=MODE_EDGE)
        assert MESH.SELECTION_IS_FILLABLE in tokens
        assert MESH.SELECTION_IS_GRID_FILLABLE in tokens

    def test_fillable_not_emitted_when_face_exists(self) -> None:
        # The loop already has a face inside it.
        data = _make_quad().build()
        data["edge_select"] = np.ones(4, dtype=np.uint8)
        tokens = _mesh(data, mode_flags=MODE_EDGE)
        assert MESH.SELECTION_IS_FILLABLE not in tokens
        assert MESH.SELECTION_IS_GRID_FILLABLE not in tokens

    def test_fillable_not_emitted_for_open_chain(self) -> None:
        data = _make_quad_hole().build()
        data["edge_select"] = np.array([1, 1, 1, 0], dtype=np.uint8)
        tokens = _mesh(data, mode_flags=MODE_EDGE)
        assert MESH.SELECTION_IS_FILLABLE not in tokens

    def test_fillable_not_emitted_outside_edge_mode(self) -> None:
        data = _make_quad_hole().build()
        data["edge_select"] = np.ones(4, dtype=np.uint8)
        tokens = _mesh(data, mode_flags=MODE_FACE)
        assert MESH.SELECTION_IS_FILLABLE not in tokens

    def test_fillable_naked_loop_valid_hole(self) -> None:
        # The inner edges of the frame are a hole, with the faces outside the loop.
        data = _make_square_frame().build()
        data["edge_select"] = np.array([1, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0], dtype=np.uint8)
        tokens = _mesh(data, mode_flags=MODE_EDGE)
        assert MESH.SELECTION_IS_FILLABLE in tokens
        assert MESH.SELECTION_IS_GRID_FILLABLE in tokens

    def test_grid_fillable_two_chains_wire_connectors(self) -> None:
        data = _make_two_parallel_chains_wire().build()
        # The two chains are selected, and the edges joining them are not.
        data["edge_select"] = np.array([1, 1, 1, 1, 0, 0], dtype=np.uint8)
        tokens = _mesh(data, mode_flags=MODE_EDGE)
        assert MESH.SELECTION_IS_GRID_FILLABLE in tokens
        assert MESH.SELECTION_IS_FILLABLE not in tokens

    def test_grid_fillable_two_chains_not_emitted_without_connectors(self) -> None:
        # Nothing joins the ends of the two chains.
        mesh = _Mesh()
        vert_0 = mesh.add_vert(0, 0, 0); vert_1 = mesh.add_vert(1, 0, 0); vert_2 = mesh.add_vert(2, 0, 0)
        vert_3 = mesh.add_vert(0, 1, 0); vert_4 = mesh.add_vert(1, 1, 0); vert_5 = mesh.add_vert(2, 1, 0)
        mesh.add_edge(vert_0, vert_1); mesh.add_edge(vert_1, vert_2)
        mesh.add_edge(vert_3, vert_4); mesh.add_edge(vert_4, vert_5)
        data = mesh.build()
        data["edge_select"] = np.ones(4, dtype=np.uint8)
        tokens = _mesh(data, mode_flags=MODE_EDGE)
        assert MESH.SELECTION_IS_GRID_FILLABLE not in tokens

    def test_grid_fillable_two_chains_multi_hop_wire_connectors(self) -> None:
        data = _make_two_parallel_chains_multi_hop_wire().build()
        # The two chains are selected, and the edges joining them are not.
        data["edge_select"] = np.array([1, 1, 0, 0, 1, 1, 0, 0], dtype=np.uint8)
        tokens = _mesh(data, mode_flags=MODE_EDGE)
        assert MESH.SELECTION_IS_GRID_FILLABLE in tokens
        assert MESH.SELECTION_IS_FILLABLE not in tokens

    def test_grid_fillable_two_chains_connector_must_be_wire_or_naked(self) -> None:
        mesh = _Mesh()
        vert_0 = mesh.add_vert(0, 0, 0); vert_1 = mesh.add_vert(1, 0, 0)
        vert_2 = mesh.add_vert(0, 1, 0); vert_3 = mesh.add_vert(1, 1, 0)
        vert_4 = mesh.add_vert(-1, 0.5, 0); vert_5 = mesh.add_vert(-0.5, 0.5, 1)
        # The chains are the wire edges 0 and 1, and the wire edge 2 joins their right ends. Their left ends
        # are only joined through a closed tetrahedron, so every path between them has an edge with two faces.
        mesh.add_edge(vert_0, vert_1)
        mesh.add_edge(vert_2, vert_3)
        mesh.add_edge(vert_1, vert_3)
        edge_3 = mesh.add_edge(vert_0, vert_2); edge_4 = mesh.add_edge(vert_0, vert_4)
        edge_5 = mesh.add_edge(vert_0, vert_5); edge_6 = mesh.add_edge(vert_2, vert_4)
        edge_7 = mesh.add_edge(vert_2, vert_5); edge_8 = mesh.add_edge(vert_4, vert_5)
        mesh.add_face([vert_0, vert_2, vert_4], [edge_3, edge_6, edge_4])
        mesh.add_face([vert_0, vert_5, vert_2], [edge_5, edge_7, edge_3])
        mesh.add_face([vert_0, vert_4, vert_5], [edge_4, edge_8, edge_5])
        mesh.add_face([vert_2, vert_5, vert_4], [edge_7, edge_8, edge_6])
        data = mesh.build()
        data["edge_select"] = np.array([1, 1, 0, 0, 0, 0, 0, 0, 0], dtype=np.uint8)
        tokens = _mesh(data, mode_flags=MODE_EDGE)
        assert MESH.SELECTION_IS_GRID_FILLABLE not in tokens

    def test_grid_fillable_face_patch_single_quad(self) -> None:
        data = _make_quad().build()
        data["face_select"] = np.array([1], dtype=np.uint8)
        tokens = _mesh(data, mode_flags=MODE_FACE)
        assert MESH.SELECTION_IS_GRID_FILLABLE in tokens

    def test_grid_fillable_face_patch_single_triangle(self) -> None:
        data = _make_triangle().build()
        data["face_select"] = np.array([1], dtype=np.uint8)
        tokens = _mesh(data, mode_flags=MODE_FACE)
        assert MESH.SELECTION_IS_GRID_FILLABLE in tokens

    def test_grid_fillable_face_patch_2x2_grid(self) -> None:
        mesh, _, _ = _make_2x2_grid()
        data = mesh.build()
        data["face_select"] = np.ones(4, dtype=np.uint8)
        tokens = _mesh(data, mode_flags=MODE_FACE)
        assert MESH.SELECTION_IS_GRID_FILLABLE in tokens

    def test_grid_fillable_face_patch_not_emitted_disconnected(self) -> None:
        data = _make_two_separate_triangles().build()
        data["face_select"] = np.ones(2, dtype=np.uint8)
        tokens = _mesh(data, mode_flags=MODE_FACE)
        assert MESH.SELECTION_IS_GRID_FILLABLE not in tokens

    def test_grid_fillable_face_patch_not_emitted_outside_face_mode(self) -> None:
        data = _make_quad().build()
        data["face_select"] = np.array([1], dtype=np.uint8)
        tokens = _mesh(data, mode_flags=MODE_EDGE)
        assert MESH.SELECTION_IS_GRID_FILLABLE not in tokens

    def test_fillable_not_emitted_for_filled_grid_boundary(self) -> None:
        # The edges on the grid's border are selected, and the area inside them already has faces.
        mesh, outer, _ = _make_2x2_grid()
        data = mesh.build()
        data["edge_select"][outer] = 1
        tokens = _mesh(data, mode_flags=MODE_EDGE)
        assert MESH.SELECTION_IS_FILLABLE not in tokens
        assert MESH.SELECTION_IS_GRID_FILLABLE not in tokens

    def test_grid_fillable_enclosed_grid_in_edge_mode(self) -> None:
        mesh, _, _ = _make_2x2_grid()
        data = mesh.build()
        data["edge_select"][:] = 1
        tokens = _mesh(data, mode_flags=MODE_EDGE)
        assert MESH.SELECTION_IS_GRID_FILLABLE in tokens
        assert MESH.SELECTION_IS_FILLABLE not in tokens


# Two unit squares that touch at one corner, vertex 2, so they share a vertex but no edge.
def _make_corner_quads() -> _Mesh:
    mesh = _Mesh()
    corners = [(0, 0), (1, 0), (1, 1), (0, 1), (2, 1), (2, 2), (1, 2)]
    verts = [mesh.add_vert(x, y, 0) for x, y in corners]
    for face in ((0, 1, 2, 3), (2, 4, 5, 6)):
        face_verts = [verts[index] for index in face]
        edges = [mesh.add_edge(vert, face_verts[(step + 1) % 4]) for step, vert in enumerate(face_verts)]
        mesh.add_face(face_verts, edges)

    return mesh


# Each token matches what a tool that sets lengths needs: exactly two vertices in different positions,
# edges that each have a length and share no vertex, or quads that each have an area and share no vertex.
class TestAnalyzeEditMeshSeparateSelections:
    def test_two_vertices_on_an_edge_are_a_non_coincident_pair(self) -> None:
        data = _make_quad().build()
        data["vert_select"][[0, 1]] = 1
        assert VERTICES.SELECTION_IS_NON_COINCIDENT_PAIR in _mesh(data, mode_flags=MODE_VERT)

    def test_two_unconnected_vertices_are_a_non_coincident_pair(self) -> None:
        data = _make_quad().build()
        data["vert_select"][[0, 2]] = 1
        assert VERTICES.SELECTION_IS_NON_COINCIDENT_PAIR in _mesh(data, mode_flags=MODE_VERT)

    def test_one_or_three_vertices_are_not_a_pair(self) -> None:
        for selected in ([0], [0, 1, 2]):
            data = _make_quad().build()
            data["vert_select"][selected] = 1
            assert VERTICES.SELECTION_IS_NON_COINCIDENT_PAIR not in _mesh(data, mode_flags=MODE_VERT)

    def test_two_coincident_vertices_are_not_a_pair(self) -> None:
        mesh = _Mesh()
        mesh.add_vert(0, 0, 0)
        mesh.add_vert(0, 0, 0)
        data = mesh.build()
        data["vert_select"][:] = 1
        assert VERTICES.SELECTION_IS_NON_COINCIDENT_PAIR not in _mesh(data, mode_flags=MODE_VERT)

    def test_pair_is_only_given_in_vertex_mode(self) -> None:
        data = _make_quad().build()
        data["vert_select"][[0, 1]] = 1
        assert VERTICES.SELECTION_IS_NON_COINCIDENT_PAIR not in _mesh(data, mode_flags=MODE_EDGE)

    def test_one_edge_is_separate(self) -> None:
        data = _make_quad().build()
        data["edge_select"][0] = 1
        assert EDGES.SELECTION_IS_SEPARATE in _mesh(data, mode_flags=MODE_EDGE)

    def test_opposite_edges_are_separate(self) -> None:
        data = _make_quad().build()
        data["edge_select"][[0, 2]] = 1
        assert EDGES.SELECTION_IS_SEPARATE in _mesh(data, mode_flags=MODE_EDGE)

    def test_edges_that_share_a_vertex_are_not_separate(self) -> None:
        data = _make_quad().build()
        data["edge_select"][[0, 1]] = 1
        assert EDGES.SELECTION_IS_SEPARATE not in _mesh(data, mode_flags=MODE_EDGE)

    def test_an_edge_with_no_length_is_not_separate(self) -> None:
        mesh = _Mesh()
        mesh.add_edge(mesh.add_vert(0, 0, 0), mesh.add_vert(0, 0, 0))
        data = mesh.build()
        data["edge_select"][:] = 1
        assert EDGES.SELECTION_IS_SEPARATE not in _mesh(data, mode_flags=MODE_EDGE)

    def test_no_selected_edges_are_not_separate(self) -> None:
        data = _make_quad().build()
        assert EDGES.SELECTION_IS_SEPARATE not in _mesh(data, mode_flags=MODE_EDGE)

    def test_one_quad_is_separate(self) -> None:
        data = _make_quad().build()
        data["face_select"][0] = 1
        assert FACES.SELECTION_IS_SEPARATE_QUADS in _mesh(data, mode_flags=MODE_FACE)

    def test_quads_that_share_an_edge_are_not_separate(self) -> None:
        mesh, _ = _make_two_quads()
        data = mesh.build()
        data["face_select"][:] = 1
        assert FACES.SELECTION_IS_SEPARATE_QUADS not in _mesh(data, mode_flags=MODE_FACE)

    def test_quads_that_share_a_corner_are_not_separate(self) -> None:
        data = _make_corner_quads().build()
        data["face_select"][:] = 1
        tokens = _mesh(data, mode_flags=MODE_FACE)
        assert FACES.SELECTION_HAS_CONNECTED_FACES not in tokens
        assert FACES.SELECTION_IS_SEPARATE_QUADS not in tokens

    def test_one_of_two_corner_quads_is_separate(self) -> None:
        data = _make_corner_quads().build()
        data["face_select"][1] = 1
        assert FACES.SELECTION_IS_SEPARATE_QUADS in _mesh(data, mode_flags=MODE_FACE)

    def test_triangles_and_ngons_are_not_separate_quads(self) -> None:
        for mesh in (_make_triangle(), _make_ngon()):
            data = mesh.build()
            data["face_select"][:] = 1
            assert FACES.SELECTION_IS_SEPARATE_QUADS not in _mesh(data, mode_flags=MODE_FACE)

    def test_a_quad_with_no_area_is_not_separate(self) -> None:
        mesh = _Mesh()
        verts = [mesh.add_vert(x, 0, 0) for x in (0, 1, 2, 3)]
        edges = [mesh.add_edge(vert, verts[(step + 1) % 4]) for step, vert in enumerate(verts)]
        mesh.add_face(verts, edges)
        data = mesh.build()
        data["face_select"][:] = 1
        assert FACES.SELECTION_IS_SEPARATE_QUADS not in _mesh(data, mode_flags=MODE_FACE)


class TestAnalyzeEditMeshUnmarkedEdges:
    def test_unmarked_edge_lacks_sharp_or_seam(self) -> None:
        data = _make_quad().build()
        data["edge_select"][0] = 1
        assert EDGES.SELECTION_LACKS_SHARP_OR_SEAM in _mesh(data, mode_flags=MODE_EDGE)

    def test_edge_with_only_one_mark_lacks_sharp_or_seam(self) -> None:
        for mark in ("edge_seam", "edge_sharp"):
            data = _make_quad().build()
            data["edge_select"][0] = 1
            data[mark][0] = 1
            assert EDGES.SELECTION_LACKS_SHARP_OR_SEAM in _mesh(data, mode_flags=MODE_EDGE)

    def test_edges_with_both_marks_do_not_lack_them(self) -> None:
        data = _make_quad().build()
        data["edge_select"][[0, 1]] = 1
        data["edge_seam"][[0, 1]] = 1
        data["edge_sharp"][[0, 1]] = 1
        assert EDGES.SELECTION_LACKS_SHARP_OR_SEAM not in _mesh(data, mode_flags=MODE_EDGE)

    def test_unselected_unmarked_edges_are_ignored(self) -> None:
        data = _make_quad().build()
        assert EDGES.SELECTION_LACKS_SHARP_OR_SEAM not in _mesh(data, mode_flags=MODE_EDGE)
