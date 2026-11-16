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
import numpy as np

from typing import Any
from numpy.typing import NDArray
from collections.abc import Sequence, Set

from .predict_shared import EditCurveAnalyser, CURVES, SELECTION


def _curve(
    spline_types: list[str] | None = None,
    bezier_control_points: list[int] | None = None,
    bezier_left_handles: list[int] | None = None,
    bezier_right_handles: list[int] | None = None,
    nurbs_points: list[int] | None = None,
    radii: list[float] | None = None,
    weights: list[float] | None = None,
    tilts: list[float] | None = None,
    handle_codes: list[int] | None = None,
) -> set[str]:
    def _array(values: Sequence[float] | None, dtype: type[np.generic]) -> NDArray[Any]:
        if values is None:
            return np.array([], dtype=dtype)

        return np.ascontiguousarray(values, dtype=dtype)

    analyser = EditCurveAnalyser()
    analyser.set_spline_types(spline_types or [])
    analyser.set_bezier(
        _array(bezier_control_points, np.uint8),
        _array(bezier_left_handles, np.uint8),
        _array(bezier_right_handles, np.uint8),
        _array(handle_codes,   np.int32),
    )
    analyser.set_nurb_poly(_array(nurbs_points, np.uint8))
    analyser.set_point_properties(
        _array(radii,    np.float32),
        _array(weights,  np.float32),
        _array(tilts,    np.float32),
    )

    return set(analyser.analyse())


class TestAnalyseEditCurve:
    def test_empty_curve(self) -> None:
        tokens = _curve()
        assert tokens == {SELECTION.NONE}

    def test_bezier_spline_type_token(self) -> None:
        tokens = _curve(
            spline_types=["BEZIER"],
            bezier_control_points=[0], bezier_left_handles=[0], bezier_right_handles=[0],
            radii=[1.0], weights=[1.0], tilts=[0.0],
            handle_codes=[0],
        )
        assert CURVES.HAS_BEZIER_SPLINE in tokens
        assert CURVES.HAS_NURBS_SPLINE not in tokens
        assert CURVES.HAS_POLY_SPLINE not in tokens

    def test_nurbs_spline_type_token(self) -> None:
        tokens = _curve(
            spline_types=["NURBS"],
            nurbs_points=[0],
            radii=[1.0], weights=[1.0], tilts=[0.0],
        )
        assert CURVES.HAS_NURBS_SPLINE in tokens

    def test_poly_spline_type_token(self) -> None:
        tokens = _curve(
            spline_types=["POLY"],
            nurbs_points=[0],
            radii=[1.0], weights=[1.0], tilts=[0.0],
        )
        assert CURVES.HAS_POLY_SPLINE in tokens

    def test_mixed_spline_types(self) -> None:
        tokens = _curve(
            spline_types=["BEZIER", "NURBS"],
            bezier_control_points=[0], bezier_left_handles=[0], bezier_right_handles=[0],
            nurbs_points=[0],
            radii=[1.0, 1.0], weights=[1.0, 1.0], tilts=[0.0, 0.0],
            handle_codes=[0],
        )
        assert CURVES.HAS_BEZIER_SPLINE in tokens
        assert CURVES.HAS_NURBS_SPLINE in tokens
        assert CURVES.HAS_VARIED_SPLINE_TYPES in tokens

    def test_no_selection(self) -> None:
        tokens = _curve(
            spline_types=["BEZIER"],
            bezier_control_points=[0, 0], bezier_left_handles=[0, 0], bezier_right_handles=[0, 0],
            radii=[1.0, 1.0], weights=[1.0, 1.0], tilts=[0.0, 0.0],
            handle_codes=[0, 0],
        )
        assert SELECTION.NONE in tokens

    def test_control_point_selected(self) -> None:
        tokens = _curve(
            spline_types=["BEZIER"],
            bezier_control_points=[1], bezier_left_handles=[0], bezier_right_handles=[0],
            radii=[1.0], weights=[1.0], tilts=[0.0],
            handle_codes=[0],
        )
        assert CURVES.HAS_CONTROL_POINTS_SELECTED in tokens
        assert CURVES.HAS_HANDLES_SELECTED not in tokens

    def test_handle_selected(self) -> None:
        tokens = _curve(
            spline_types=["BEZIER"],
            bezier_control_points=[0], bezier_left_handles=[1], bezier_right_handles=[0],
            radii=[1.0], weights=[1.0], tilts=[0.0],
            handle_codes=[0],
        )
        assert CURVES.HAS_HANDLES_SELECTED in tokens
        assert CURVES.HAS_CONTROL_POINTS_SELECTED not in tokens

    def test_nurbs_points_selected(self) -> None:
        tokens = _curve(
            spline_types=["NURBS"],
            nurbs_points=[1, 0],
            radii=[1.0, 1.0], weights=[1.0, 1.0], tilts=[0.0, 0.0],
        )
        assert CURVES.HAS_POINTS_SELECTED in tokens

    def test_varied_radii(self) -> None:
        tokens = _curve(
            spline_types=["BEZIER"],
            bezier_control_points=[0, 0], bezier_left_handles=[0, 0], bezier_right_handles=[0, 0],
            radii=[1.0, 2.0], weights=[1.0, 1.0], tilts=[0.0, 0.0],
            handle_codes=[0, 0],
        )
        assert CURVES.HAS_VARIED_RADII in tokens

    def test_varied_weights(self) -> None:
        tokens = _curve(
            spline_types=["BEZIER"],
            bezier_control_points=[0, 0], bezier_left_handles=[0, 0], bezier_right_handles=[0, 0],
            radii=[1.0, 1.0], weights=[1.0, 0.5], tilts=[0.0, 0.0],
            handle_codes=[0, 0],
        )
        assert CURVES.HAS_VARIED_WEIGHTS in tokens

    def test_varied_tilts(self) -> None:
        tokens = _curve(
            spline_types=["BEZIER"],
            bezier_control_points=[0, 0], bezier_left_handles=[0, 0], bezier_right_handles=[0, 0],
            radii=[1.0, 1.0], weights=[1.0, 1.0], tilts=[0.0, 0.5],
            handle_codes=[0, 0],
        )
        assert CURVES.HAS_VARIED_TILTS in tokens

    def test_uniform_properties_no_variation_tokens(self) -> None:
        tokens = _curve(
            spline_types=["BEZIER"],
            bezier_control_points=[0, 0], bezier_left_handles=[0, 0], bezier_right_handles=[0, 0],
            radii=[1.0, 1.0], weights=[1.0, 1.0], tilts=[0.0, 0.0],
            handle_codes=[0, 0],
        )
        assert CURVES.HAS_VARIED_RADII   not in tokens
        assert CURVES.HAS_VARIED_WEIGHTS not in tokens
        assert CURVES.HAS_VARIED_TILTS   not in tokens
        assert CURVES.HAS_VARIED_HANDLE_TYPES not in tokens

    def test_varied_handle_types(self) -> None:
        # Handle code 0 is a point with two free handles, and code 1 a
        # point with a free left handle and an automatic right handle.
        tokens = _curve(
            spline_types=["BEZIER"],
            bezier_control_points=[0, 0], bezier_left_handles=[0, 0], bezier_right_handles=[0, 0],
            radii=[1.0, 1.0], weights=[1.0, 1.0], tilts=[0.0, 0.0],
            handle_codes=[0, 1],
        )
        assert CURVES.HAS_VARIED_HANDLE_TYPES in tokens

    def test_all_bezier_selected(self) -> None:
        # A Bezier point counts as two parts, its control point and
        # its handles. The handles count as selected if either one is.
        tokens = _curve(
            spline_types=["BEZIER"],
            bezier_control_points=[1], bezier_left_handles=[1], bezier_right_handles=[0],
            radii=[1.0], weights=[1.0], tilts=[0.0],
            handle_codes=[0],
        )
        assert SELECTION.ALL in tokens
        assert SELECTION.SUBSET not in tokens

    def test_subset_bezier_selected(self) -> None:
        tokens = _curve(
            spline_types=["BEZIER"],
            bezier_control_points=[1], bezier_left_handles=[0], bezier_right_handles=[0],
            radii=[1.0], weights=[1.0], tilts=[0.0],
            handle_codes=[0],
        )
        assert SELECTION.SUBSET in tokens
        assert SELECTION.ALL not in tokens

    def test_all_nurbs_selected(self) -> None:
        tokens = _curve(
            spline_types=["NURBS"],
            nurbs_points=[1, 1],
            radii=[1.0, 1.0], weights=[1.0, 1.0], tilts=[0.0, 0.0],
        )
        assert SELECTION.ALL in tokens
        assert SELECTION.SUBSET not in tokens

    def test_subset_nurbs_selected(self) -> None:
        tokens = _curve(
            spline_types=["NURBS"],
            nurbs_points=[1, 0],
            radii=[1.0, 1.0], weights=[1.0, 1.0], tilts=[0.0, 0.0],
        )
        assert SELECTION.SUBSET in tokens
        assert SELECTION.ALL not in tokens

    def test_no_selection_no_all_or_subset(self) -> None:
        tokens = _curve(
            spline_types=["BEZIER"],
            bezier_control_points=[0], bezier_left_handles=[0], bezier_right_handles=[0],
            radii=[1.0], weights=[1.0], tilts=[0.0],
            handle_codes=[0],
        )
        assert SELECTION.ALL not in tokens
        assert SELECTION.SUBSET not in tokens


class TestAnalyseEditCurvePointCounts:
    def test_empty_curve_has_no_count_tokens(self) -> None:
        tokens = _curve()
        assert CURVES.HAS_SINGLE_POINT not in tokens
        assert CURVES.HAS_MULTIPLE_POINTS not in tokens

    def test_single_bezier_point(self) -> None:
        tokens = _curve(
            spline_types=["BEZIER"],
            bezier_control_points=[0], bezier_left_handles=[0], bezier_right_handles=[0],
            radii=[1.0], weights=[1.0], tilts=[0.0],
            handle_codes=[0],
        )
        assert CURVES.HAS_SINGLE_POINT in tokens
        assert CURVES.HAS_MULTIPLE_POINTS not in tokens

    def test_multi_bezier_points(self) -> None:
        tokens = _curve(
            spline_types=["BEZIER"],
            bezier_control_points=[0, 0], bezier_left_handles=[0, 0], bezier_right_handles=[0, 0],
            radii=[1.0, 1.0], weights=[1.0, 1.0], tilts=[0.0, 0.0],
            handle_codes=[0, 0],
        )
        assert CURVES.HAS_MULTIPLE_POINTS in tokens
        assert CURVES.HAS_SINGLE_POINT not in tokens

    def test_single_nurbs_point(self) -> None:
        tokens = _curve(
            spline_types=["NURBS"],
            nurbs_points=[0],
            radii=[1.0], weights=[1.0], tilts=[0.0],
        )
        assert CURVES.HAS_SINGLE_POINT in tokens
        assert CURVES.HAS_MULTIPLE_POINTS not in tokens

    def test_multi_nurbs_points(self) -> None:
        tokens = _curve(
            spline_types=["NURBS"],
            nurbs_points=[0, 0, 0],
            radii=[1.0, 1.0, 1.0], weights=[1.0, 1.0, 1.0], tilts=[0.0, 0.0, 0.0],
        )
        assert CURVES.HAS_MULTIPLE_POINTS in tokens
        assert CURVES.HAS_SINGLE_POINT not in tokens

    def test_count_uses_total_across_splines(self) -> None:
        tokens = _curve(
            spline_types=["BEZIER", "NURBS"],
            bezier_control_points=[0], bezier_left_handles=[0], bezier_right_handles=[0],
            nurbs_points=[0],
            radii=[1.0, 1.0], weights=[1.0, 1.0], tilts=[0.0, 0.0],
            handle_codes=[0],
        )
        assert CURVES.HAS_MULTIPLE_POINTS in tokens
        assert CURVES.HAS_SINGLE_POINT not in tokens


Vector3 = tuple[float, float, float]
IDENTITY: list[Vector3] = [(1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)]


# Each spline is its type, whether it is cyclic, and its points. A Bezier point is its position and its left and
# right handles, and any other point is only its position. Points are given by their index across all the splines.
def _varied_directions(
    splines: list[tuple[str, bool, list[Any]]],
    selected: set[int],
    hidden: frozenset[int] = frozenset(),
    left_handle_unselected: frozenset[int] = frozenset(),
    matrix: list[Vector3] = IDENTITY,
) -> bool:
    positions: list[Vector3] = []
    left_handles: list[Vector3] = []
    right_handles: list[Vector3] = []

    for spline_type, _cyclic, points in splines:
        for point in points:
            position, left, right = point if spline_type == "BEZIER" else (point, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0))
            positions.append(position)
            left_handles.append(left)
            right_handles.append(right)

    count = len(positions)

    def flags(indices: Set[int]) -> NDArray[np.uint8]:
        return np.array([index in indices for index in range(count)], dtype=np.uint8)

    analyser = EditCurveAnalyser()
    analyser.set_spline_types([spline_type for spline_type, _cyclic, _points in splines])
    analyser.set_spline_points(
        [len(points) for _type, _cyclic, points in splines], [cyclic for _, cyclic, _ in splines],
    )
    analyser.set_point_geometry(
        np.array(positions, dtype=np.float32).ravel(),
        np.array(left_handles, dtype=np.float32).ravel(),
        np.array(right_handles, dtype=np.float32).ravel(),
    )
    analyser.set_point_states(flags(hidden), flags(selected - left_handle_unselected), flags(selected))
    analyser.set_object_matrix(matrix)

    return CURVES.HAS_VARIED_DIRECTIONS in analyser.analyse()


STRAIGHT = ("POLY", False, [(0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (2.0, 0.0, 0.0), (3.0, 0.0, 0.0)])
# The corner point's direction is halfway between its two neighbours', so it is 45° from the others.
CORNER = ("POLY", False, [(0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (2.0, 0.0, 0.0), (2.0, 1.0, 0.0), (2.0, 2.0, 0.0)])


# The token is given if Blender's Select Similar Direction, run with its default threshold
# on the selection, would leave a visible point unselected. It is measured in Blender too.
class TestVariedDirections:
    def test_points_along_one_line_do_not_vary(self) -> None:
        assert not _varied_directions([STRAIGHT], {1})

    def test_a_corner_varies(self) -> None:
        assert _varied_directions([CORNER], {1})

    def test_selected_and_hidden_points_are_not_compared(self) -> None:
        assert not _varied_directions([CORNER], {0, 1, 2, 3, 4})
        assert not _varied_directions([CORNER], {1}, hidden=frozenset({2, 3, 4}))

    # With Blender's default threshold of 0.1, a direction matches if the absolute cosine
    # of its angle is within 0.1 of `cos(0.1 * pi / 2)`, which allows up to about 27.4°.
    def test_directions_within_about_27_degrees_match(self) -> None:
        def turned(degrees: float) -> tuple[str, bool, list[Vector3]]:
            direction = (math.cos(math.radians(degrees)), math.sin(math.radians(degrees)), 0.0)

            return ("POLY", False, [(0.0, 5.0, 0.0), (direction[0], 5.0 + direction[1], 0.0)])

        assert not _varied_directions([STRAIGHT, turned(27.0)], {1})
        assert _varied_directions([STRAIGHT, turned(28.0)], {1})

    def test_opposite_directions_count_as_the_same(self) -> None:
        backwards = ("POLY", False, [(0.0, 1.0, 0.0), (-1.0, 1.0, 0.0)])

        assert not _varied_directions([STRAIGHT, backwards], {1})

    # The second spline is about 17° from the first, within the threshold of about 27°. Scaling the
    # object three times along Y turns it to about 42°, so directions are compared in world space.
    def test_directions_are_compared_in_world_space(self) -> None:
        slanted = ("POLY", False, [(0.0, 1.0, 0.0), (1.0, 1.3, 0.0)])
        stretched: list[Vector3] = [(1.0, 0.0, 0.0), (0.0, 3.0, 0.0), (0.0, 0.0, 1.0)]

        assert not _varied_directions([STRAIGHT, slanted], {1})
        assert _varied_directions([STRAIGHT, slanted], {1}, matrix=stretched)

    # A Bezier point's direction runs through its handles. Blender takes a Bezier point
    # as a reference only if its left handle is selected, so without it nothing matches.
    def test_bezier_points_follow_their_handles(self) -> None:
        along_x = ((0.0, 0.0, 0.0), (-1.0, 0.0, 0.0), (1.0, 0.0, 0.0))
        also_along_x = ((5.0, 5.0, 0.0), (4.0, 5.0, 0.0), (6.0, 5.0, 0.0))
        along_y = ((5.0, 5.0, 0.0), (5.0, 4.0, 0.0), (5.0, 6.0, 0.0))

        assert not _varied_directions([("BEZIER", False, [along_x, also_along_x])], {0})
        assert _varied_directions([("BEZIER", False, [along_x, along_y])], {0})
        assert _varied_directions(
            [("BEZIER", False, [along_x, also_along_x])], {0}, left_handle_unselected=frozenset({0}),
        )

    # A cyclic spline of two points wraps round, so each point's neighbours are the other point
    # on both sides, and its direction is zero. Blender measures the angle to a zero direction as
    # 60°, and between two zero directions as 0°. The same points as an open spline run along X.
    def test_a_cyclic_spline_wraps_round_to_find_its_neighbours(self) -> None:
        loop = ("POLY", True, [(0.0, 0.0, 0.0), (1.0, 0.0, 0.0)])
        segment = ("POLY", False, loop[2])

        assert not _varied_directions([loop], {0})
        assert _varied_directions([loop, STRAIGHT], {0})
        assert not _varied_directions([segment, STRAIGHT], {0})
