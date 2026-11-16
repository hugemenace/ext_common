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

from .predict_shared import INTERSECTION, MeshIntersectionAnalyser


Vector = tuple[float, float, float]

MEETS = {INTERSECTION.WITH_ACTIVE}

# The faces of a box: the bottom, top, front, right, back and left, with the vertices ordered by `_box`.
BOX_FACES = [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (1, 3, 7, 5), (3, 2, 6, 7), (2, 0, 4, 6)]

IDENTITY = [1.0, 0, 0, 0, 0, 1.0, 0, 0, 0, 0, 1.0, 0, 0, 0, 0, 1.0]


class Mesh(NamedTuple):
    positions: Sequence[Vector]
    faces: Sequence[Sequence[int]]
    matrix: Sequence[float] = IDENTITY


def _box(low: Vector, high: Vector) -> Mesh:
    positions = [(x, y, z) for z in (low[2], high[2]) for y in (low[1], high[1]) for x in (low[0], high[0])]

    return Mesh(positions, BOX_FACES)


def _cube(centre: Vector, size: float = 2.0) -> Mesh:
    half = size / 2

    return _box(
        (centre[0] - half, centre[1] - half, centre[2] - half), (centre[0] + half, centre[1] + half, centre[2] + half),
    )


def _quad(corners: Sequence[Vector]) -> Mesh:
    return Mesh(corners, [tuple(range(len(corners)))])


def _turned(mesh: Mesh, offset: Vector = (0, 0, 0)) -> Mesh:
    cos, sin = math.cos(math.pi / 4), math.sin(math.pi / 4)
    positions = [
        (x * cos - y * sin + offset[0], x * sin + y * cos + offset[1], z + offset[2]) for x, y, z in mesh.positions
    ]

    return Mesh(positions, mesh.faces)


def _arrays(mesh: Mesh) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    sizes = [len(face) for face in mesh.faces]

    return (
        np.array([value for position in mesh.positions for value in position], dtype=np.float32),
        np.array([vertex for face in mesh.faces for vertex in face], dtype=np.int32),
        np.array(np.cumsum([0, *sizes])[:-1], dtype=np.int32),
        np.array(mesh.matrix, dtype=np.float64),
    )


def _moved(mesh: Mesh, offset: Vector) -> Mesh:
    matrix = list(IDENTITY)
    matrix[3], matrix[7], matrix[11] = offset

    return Mesh(mesh.positions, mesh.faces, matrix)


# An L-shaped outline, extruded upwards, whose top and bottom are concave faces with six corners.
def _l_prism() -> Mesh:
    outline = [(0, 0), (3, 0), (3, 1), (1, 1), (1, 3), (0, 3)]
    positions = [(x, y, z) for z in (0.0, 1.0) for x, y in outline]
    count = len(outline)
    sides = [(index, (index + 1) % count, (index + 1) % count + count, index + count) for index in range(count)]

    return Mesh(positions, [tuple(reversed(range(count))), tuple(range(count, count * 2)), *sides])


def _intersection(active: Mesh, *others: Mesh) -> set[str]:
    analyser = MeshIntersectionAnalyser()
    analyser.set_active(*_arrays(active))

    for mesh in others:
        analyser.add_mesh(*_arrays(mesh))

    return set(analyser.analyse())


CUBE = _cube((0, 0, 0))
BAR = _box((-2, -0.1, -0.1), (2, 0.1, 0.1))


class TestTwoMeshes:
    def test_overlapping_cubes_meet(self) -> None:
        assert _intersection(CUBE, _cube((1, 1, 1))) == MEETS

    def test_separate_cubes_do_not_meet(self) -> None:
        assert _intersection(CUBE, _cube((3, 0, 0))) == set()

    def test_stacked_cubes_meet_where_they_touch(self) -> None:
        assert _intersection(CUBE, _cube((0, 0, 2))) == MEETS

    def test_cubes_a_small_gap_apart_do_not_meet(self) -> None:
        assert _intersection(CUBE, _cube((0, 0, 2.01))) == set()

    def test_a_cube_inside_another_meets_it(self) -> None:
        small = _cube((0.2, 0.1, 0), 0.5)

        assert _intersection(CUBE, small) == MEETS
        assert _intersection(small, CUBE) == MEETS

    # The bars run side by side, a unit apart, so their bounds overlap although the bars do not touch.
    def test_bars_whose_bounds_overlap_do_not_meet(self) -> None:
        apart = (math.sqrt(0.5), -math.sqrt(0.5), 0)

        assert _intersection(_turned(BAR), _turned(BAR, apart)) == set()

    def test_crossing_bars_meet(self) -> None:
        assert _intersection(BAR, _turned(BAR)) == MEETS

    def test_a_plane_through_a_cube_meets_it(self) -> None:
        plane = _quad([(-2, -2, 0.5), (2, -2, 0.5), (2, 2, 0.5), (-2, 2, 0.5)])

        assert _intersection(CUBE, plane) == MEETS
        assert _intersection(plane, CUBE) == MEETS

    def test_overlapping_squares_on_one_plane_meet(self) -> None:
        first = _quad([(0, 0, 0), (2, 0, 0), (2, 2, 0), (0, 2, 0)])
        second = _quad([(1, 1, 0), (3, 1, 0), (3, 3, 0), (1, 3, 0)])

        assert _intersection(first, second) == MEETS

    # A ray from the cube crosses the plane once, but an open plane has no inside, so the cube is not inside it.
    def test_a_cube_beside_an_open_plane_does_not_meet_it(self) -> None:
        tilted = _quad([(-3, -3, -3), (3, -3, -3), (3, 3, 3), (-3, 3, 3)])

        assert _intersection(tilted, _cube((-2.5, -1, -0.5), 0.2)) == set()

    def test_a_cube_moved_by_its_matrix_is_tested_where_it_is(self) -> None:
        assert _intersection(CUBE, _moved(CUBE, (5, 0, 0))) == set()
        assert _intersection(CUBE, _moved(CUBE, (1, 0, 0))) == MEETS

    # The cube crosses the plane of the prism's bottom face in its notch. A fan of triangles from
    # the first corner would cover the notch, so the cube there would wrongly meet the prism.
    def test_a_cube_in_the_notch_of_a_concave_face_does_not_meet_it(self) -> None:
        assert _intersection(_l_prism(), _cube((2, 2, 0), 0.5)) == set()
        assert _intersection(_l_prism(), _cube((2.5, 0.5, 0.5), 0.5)) == MEETS

    def test_a_cube_in_the_notch_of_a_concave_quad_does_not_meet_it(self) -> None:
        arrow = _quad([(0, 0, 0), (2, 1, 0), (0, 2, 0), (0.5, 1, 0)])

        assert _intersection(arrow, _cube((0.25, 1, 0), 0.2)) == set()
        assert _intersection(arrow, _cube((1, 1, 0), 0.2)) == MEETS

    def test_a_mesh_without_faces_meets_nothing(self) -> None:
        assert _intersection(CUBE, Mesh([(0, 0, 0), (1, 1, 1)], [])) == set()


class TestSeveralMeshes:
    def test_every_mesh_meeting_the_active_mesh_meets(self) -> None:
        assert _intersection(CUBE, _cube((1, 0, 0)), _cube((0, 1, 0))) == MEETS

    def test_one_mesh_missing_the_active_mesh_is_enough_to_not_meet(self) -> None:
        assert _intersection(CUBE, _cube((1, 0, 0)), _cube((5, 0, 0))) == set()

    # Each other mesh must meet the active mesh, not just another selected mesh.
    def test_a_mesh_meeting_only_another_selected_mesh_does_not_meet(self) -> None:
        assert _intersection(CUBE, _cube((1.5, 0, 0)), _cube((3, 0, 0))) == set()

    def test_the_active_mesh_alone_does_not_meet(self) -> None:
        assert _intersection(CUBE) == set()


class TestInvalidMeshes:
    def test_a_mesh_added_before_the_active_mesh_raises(self) -> None:
        with pytest.raises(ValueError, match="active mesh must be set"):
            MeshIntersectionAnalyser().add_mesh(*_arrays(CUBE))

    def test_an_index_out_of_range_raises(self) -> None:
        with pytest.raises(ValueError, match="out of range"):
            _intersection(CUBE, Mesh([(0, 0, 0)], [(0, 1, 2)]))

    def test_a_face_with_two_corners_raises(self) -> None:
        with pytest.raises(ValueError, match="fewer than three corners"):
            _intersection(CUBE, Mesh([(0, 0, 0), (1, 0, 0)], [(0, 1)]))
