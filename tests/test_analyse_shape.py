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


import math
import pytest
import numpy as np

from typing import NamedTuple
from collections.abc import Sequence

from .predict_shared import SHAPE, MeshShapeAnalyser


Vector = tuple[float, float, float]


class Mesh(NamedTuple):
    positions: Sequence[Vector]
    edges: Sequence[tuple[int, int]] = ()
    faces: Sequence[Sequence[int]] = ()


def _edge(first: int, second: int) -> tuple[int, int]:
    return min(first, second), max(first, second)


def _face_edges(face: Sequence[int]) -> list[tuple[int, int]]:
    return [_edge(face[corner], face[(corner + 1) % len(face)]) for corner in range(len(face))]


# Each face's edges are added, as Blender lists them, unless the mesh already names them.
def _with_face_edges(mesh: Mesh) -> list[tuple[int, int]]:
    edges = {_edge(*edge) for edge in mesh.edges}

    for face in mesh.faces:
        edges.update(_face_edges(face))

    return sorted(edges)


# Each corner's edge runs from its vertex to the next corner's, as Blender's `.corner_edge` attribute gives it.
def _corner_edges(mesh: Mesh, edges: list[tuple[int, int]]) -> list[int]:
    indices = {edge: index for index, edge in enumerate(edges)}

    return [indices[edge] for face in mesh.faces for edge in _face_edges(face)]


def _shape(*meshes: Mesh) -> set[str]:
    analyser = MeshShapeAnalyser()

    for mesh in meshes:
        edges = _with_face_edges(mesh)
        analyser.add_mesh(
            np.array([value for position in mesh.positions for value in position], dtype=np.float32),
            np.array([index for edge in edges for index in edge], dtype=np.int32),
            np.array([vertex for face in mesh.faces for vertex in face], dtype=np.int32),
            np.array(_corner_edges(mesh, edges), dtype=np.int32),
            len(mesh.faces),
        )

    return set(analyser.analyse())


def _rotated(positions: Sequence[Vector]) -> list[Vector]:
    cos, sin = math.cos(0.7), math.sin(0.7)
    turned = [(x * cos - y * sin, x * sin + y * cos, z) for x, y, z in positions]

    return [(x, y * cos - z * sin, y * sin + z * cos) for x, y, z in turned]


def _quad(positions: Sequence[Vector]) -> Mesh:
    return Mesh(positions, faces=[(0, 1, 2, 3)])


RECTANGLE = _quad([(0, 0, 0), (2, 0, 0), (2, 1, 0), (0, 1, 0)])
PARALLELOGRAM = _quad([(0, 0, 0), (2, 0, 0), (2.5, 1, 0), (0.5, 1, 0)])
STRIP = Mesh([(0, 0, 0), (1, 0, 0), (2, 0, 0), (0, 1, 0), (1, 1, 0), (2, 1, 0)], faces=[(0, 1, 4, 3), (1, 2, 5, 4)])
FOLDED_STRIP = Mesh([(x, y, 1.0 if x == 2 else 0.0) for x, y, _ in STRIP.positions], faces=STRIP.faces)
CUBE = Mesh(
    [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)],
    faces=[(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)],
)
PATH = Mesh([(0, 0, 0), (1, 0, 0), (1, 1, 0), (2, 1, 0)], edges=[(0, 1), (1, 2), (2, 3)])
TWISTED_PATH = Mesh([(0, 0, 0), (1, 0, 0), (1, 1, 0), (1, 1, 1)], edges=[(0, 1), (1, 2), (2, 3)])

EDGE_CHAINS = {SHAPE.EDGE_CHAINS}
PLANAR_EDGE_CHAINS = {SHAPE.EDGE_CHAINS, SHAPE.PLANAR_EDGE_CHAINS}
PLANAR_SURFACE = {SHAPE.PLANAR_SURFACE, SHAPE.OPEN_SURFACE}
RECTANGLE_TOKENS = {SHAPE.PLANAR_SURFACE, SHAPE.OPEN_SURFACE, SHAPE.RECTANGLE}
CLOSED_SURFACE = {SHAPE.NON_PLANAR_SURFACE}
OPEN_SURFACE = {SHAPE.NON_PLANAR_SURFACE, SHAPE.OPEN_SURFACE}


def test_nothing_added_has_no_shape() -> None:
    assert _shape() == set()


def test_loose_vertices_have_no_shape() -> None:
    assert _shape(Mesh([(0, 0, 0), (1, 2, 3)])) == set()


class TestEdgeChains:
    def test_a_single_edge_is_planar(self) -> None:
        assert _shape(Mesh([(0, 0, 0), (1, 1, 1)], edges=[(0, 1)])) == PLANAR_EDGE_CHAINS

    def test_a_path_on_one_plane_is_planar(self) -> None:
        assert _shape(PATH) == PLANAR_EDGE_CHAINS
        assert _shape(Mesh(_rotated(PATH.positions), PATH.edges)) == PLANAR_EDGE_CHAINS

    def test_a_closed_loop_is_a_chain(self) -> None:
        assert _shape(Mesh(RECTANGLE.positions, edges=[(0, 1), (1, 2), (2, 3), (3, 0)])) == PLANAR_EDGE_CHAINS

    def test_a_path_off_one_plane_is_not_planar(self) -> None:
        assert _shape(TWISTED_PATH) == EDGE_CHAINS

    def test_separate_chains_in_one_mesh_are_chains(self) -> None:
        positions = [(0, 0, 0), (1, 0, 0), (0, 1, 0), (1, 1, 0)]

        assert _shape(Mesh(positions, edges=[(0, 1), (2, 3)])) == PLANAR_EDGE_CHAINS

    def test_a_vertex_joining_three_edges_is_not_a_chain(self) -> None:
        positions = [(0, 0, 0), (1, 0, 0), (0, 1, 0), (-1, 0, 0)]

        assert _shape(Mesh(positions, edges=[(0, 1), (0, 2), (0, 3)])) == set()


class TestSurfaces:
    def test_a_rectangle_and_a_square_are_rectangles(self) -> None:
        assert _shape(RECTANGLE) == RECTANGLE_TOKENS
        assert _shape(_quad([(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)])) == RECTANGLE_TOKENS

    def test_a_rectangle_at_any_angle_is_a_rectangle(self) -> None:
        assert _shape(_quad(_rotated(RECTANGLE.positions))) == RECTANGLE_TOKENS

    def test_a_parallelogram_is_planar_but_not_a_rectangle(self) -> None:
        assert _shape(PARALLELOGRAM) == PLANAR_SURFACE

    def test_a_rectangle_of_several_faces_is_not_a_rectangle(self) -> None:
        assert _shape(STRIP) == PLANAR_SURFACE

    def test_a_triangle_is_planar(self) -> None:
        assert _shape(Mesh([(0, 0, 0), (1, 0, 0), (0, 1, 0)], faces=[(0, 1, 2)])) == PLANAR_SURFACE

    def test_a_cube_is_closed_and_not_planar(self) -> None:
        assert _shape(CUBE) == CLOSED_SURFACE

    def test_a_folded_strip_is_open_and_not_planar(self) -> None:
        assert _shape(FOLDED_STRIP) == OPEN_SURFACE

    def test_a_cube_without_its_top_is_open(self) -> None:
        assert _shape(
            Mesh(CUBE.positions, faces=[face for index, face in enumerate(CUBE.faces) if index != 1]),
        ) == OPEN_SURFACE

    # The tolerance is 0.01% of the mesh's size, which is 2 for the rectangle.
    def test_a_vertex_off_the_plane_by_less_than_the_tolerance_is_planar(self) -> None:
        lifted = [*RECTANGLE.positions[:3], (0, 1, 0.0001)]

        assert _shape(_quad(lifted)) == RECTANGLE_TOKENS

    def test_a_vertex_off_the_plane_by_more_than_the_tolerance_is_not_planar(self) -> None:
        lifted = [*RECTANGLE.positions[:3], (0, 1, 0.001)]

        assert _shape(_quad(lifted)) == OPEN_SURFACE

    def test_a_large_plane_far_from_the_origin_is_planar(self) -> None:
        moved = [(x * 1000 + 5000, y * 1000 - 5000, 3000) for x, y, _ in RECTANGLE.positions]

        assert _shape(_quad(moved)) == RECTANGLE_TOKENS

    def test_a_loose_edge_is_not_a_surface(self) -> None:
        mesh = Mesh([*RECTANGLE.positions, (3, 0, 0)], edges=[(1, 4)], faces=RECTANGLE.faces)

        assert _shape(mesh) == set()

    def test_an_edge_bordering_three_faces_is_not_a_surface(self) -> None:
        positions = [(0, 0, 0), (1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1)]
        fins = [(0, 1, 2), (0, 1, 3), (0, 1, 4)]

        assert _shape(Mesh(positions, faces=fins)) == set()


class TestSeveralMeshes:
    def test_meshes_of_one_shape_have_it(self) -> None:
        assert _shape(STRIP, PARALLELOGRAM) == PLANAR_SURFACE
        assert _shape(CUBE, CUBE) == CLOSED_SURFACE
        assert _shape(FOLDED_STRIP, RECTANGLE) == {SHAPE.OPEN_SURFACE}
        assert _shape(PATH, TWISTED_PATH) == EDGE_CHAINS

    def test_a_shape_only_some_meshes_have_is_left_out(self) -> None:
        assert _shape(RECTANGLE, PARALLELOGRAM) == PLANAR_SURFACE
        assert _shape(RECTANGLE, CUBE) == set()
        assert _shape(FOLDED_STRIP, CUBE) == {SHAPE.NON_PLANAR_SURFACE}
        assert _shape(PATH, RECTANGLE) == set()


class TestInvalidMeshes:
    def test_an_index_out_of_range_raises(self) -> None:
        with pytest.raises(ValueError, match="out of range"):
            _shape(Mesh([(0, 0, 0)], edges=[(0, 1)]))

    def test_an_uneven_array_raises(self) -> None:
        analyser = MeshShapeAnalyser()
        empty = np.array([], dtype=np.int32)

        with pytest.raises(ValueError, match="lengths"):
            analyser.add_mesh(np.zeros(4, dtype=np.float32), empty, empty, empty, 0)

    def test_a_face_count_without_corners_raises(self) -> None:
        analyser = MeshShapeAnalyser()
        empty = np.array([], dtype=np.int32)

        with pytest.raises(ValueError, match="lengths"):
            analyser.add_mesh(np.zeros(9, dtype=np.float32), empty, empty, empty, 1)


# Two vertices overlap if they are closer than 0.1 mm. The vertices are sorted into cubes of that size, so each
# pair that crosses from one cube into a neighbouring one, along a face, an edge or a corner, is tested too.
class TestOverlappingVertices:
    @staticmethod
    def _overlapping(*pairs: tuple[Vector, Vector]) -> bool:
        meshes = [Mesh([first, second, (first[0] + 1, first[1], first[2])], edges=[(0, 2)]) for first, second in pairs]

        return SHAPE.HAS_OVERLAPPING_VERTICES in _shape(*meshes)

    def test_vertices_in_one_place_overlap(self) -> None:
        assert self._overlapping(((0.3, 0.2, 0.1), (0.3, 0.2, 0.1)))

    def test_vertices_less_than_the_distance_apart_overlap(self) -> None:
        assert self._overlapping(((0.3, 0.2, 0.1), (0.30005, 0.2, 0.1)))

    def test_vertices_more_than_the_distance_apart_do_not_overlap(self) -> None:
        assert not self._overlapping(((0.3, 0.2, 0.1), (0.3002, 0.2, 0.1)))

    def test_vertices_in_neighbouring_cubes_overlap(self) -> None:
        assert self._overlapping(((0.000099, 0, 0), (0.000101, 0, 0)))
        assert self._overlapping(((0, 0.000099, 0.000099), (0, 0.000101, 0.000101)))
        assert self._overlapping(((0.000099, 0.000099, 0.000099), (0.000101, 0.000101, 0.000101)))
        assert self._overlapping(((0.000101, 0.000099, 0.000101), (0.000099, 0.000101, 0.000099)))

    def test_vertices_either_side_of_the_origin_overlap(self) -> None:
        assert self._overlapping(((-0.00001, -0.00001, -0.00001), (0.00001, 0.00001, 0.00001)))

    def test_vertices_far_from_the_origin_overlap(self) -> None:
        assert self._overlapping(((100, -100, 100), (100.00005, -100, 100)))

    def test_a_mesh_without_overlapping_vertices_does_not_overlap(self) -> None:
        assert SHAPE.HAS_OVERLAPPING_VERTICES not in _shape(CUBE)

    def test_any_mesh_with_overlapping_vertices_is_enough(self) -> None:
        overlapping = Mesh([(0, 0, 0), (0, 0, 0), (1, 0, 0)], edges=[(0, 2)])

        assert SHAPE.HAS_OVERLAPPING_VERTICES in _shape(CUBE, overlapping)
        assert SHAPE.HAS_OVERLAPPING_VERTICES in _shape(overlapping, CUBE)
