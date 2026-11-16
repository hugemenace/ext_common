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

from numpy.typing import NDArray

from .predict_shared import EditLatticeAnalyser, LATTICE, SELECTION


def _lattice(select: list[int] | None = None, points_u: int = 1, points_v: int = 1, points_w: int = 1) -> set[str]:
    def _array(values: list[int] | None) -> NDArray[np.uint8]:
        if values is None:
            return np.array([], dtype=np.uint8)

        return np.ascontiguousarray(values, dtype=np.uint8)

    analyser = EditLatticeAnalyser()
    analyser.set_points(_array(select))
    analyser.set_dimensions(points_u, points_v, points_w)

    return set(analyser.analyse())


class TestAnalyseEditLattice:
    def test_empty(self) -> None:
        tokens = _lattice()
        assert tokens == {SELECTION.NONE}

    def test_single_point_not_selected(self) -> None:
        tokens = _lattice(select=[0])
        assert SELECTION.NONE in tokens
        assert LATTICE.HAS_MULTIPLE_POINTS not in tokens

    def test_single_point_selected(self) -> None:
        tokens = _lattice(select=[1])
        assert SELECTION.ANY in tokens
        assert SELECTION.SINGLE in tokens
        assert SELECTION.ALL in tokens
        assert SELECTION.NONE not in tokens
        assert SELECTION.MULTIPLE not in tokens
        assert SELECTION.SUBSET not in tokens
        assert LATTICE.HAS_MULTIPLE_POINTS not in tokens

    def test_multi_points_none_selected(self) -> None:
        tokens = _lattice(select=[0, 0, 0, 0])
        assert SELECTION.NONE in tokens
        assert LATTICE.HAS_MULTIPLE_POINTS in tokens
        assert SELECTION.ANY not in tokens

    def test_multi_points_subset_selected(self) -> None:
        tokens = _lattice(select=[1, 0, 0, 0])
        assert SELECTION.ANY in tokens
        assert SELECTION.SINGLE in tokens
        assert SELECTION.SUBSET in tokens
        assert LATTICE.HAS_MULTIPLE_POINTS in tokens
        assert SELECTION.NONE not in tokens
        assert SELECTION.ALL not in tokens
        assert SELECTION.MULTIPLE not in tokens

    def test_multi_points_multiple_selected(self) -> None:
        tokens = _lattice(select=[1, 1, 0, 0])
        assert SELECTION.ANY in tokens
        assert SELECTION.MULTIPLE in tokens
        assert SELECTION.SUBSET in tokens
        assert LATTICE.HAS_MULTIPLE_POINTS in tokens
        assert SELECTION.NONE not in tokens
        assert SELECTION.ALL not in tokens
        assert SELECTION.SINGLE not in tokens

    def test_all_selected(self) -> None:
        tokens = _lattice(select=[1, 1, 1, 1])
        assert SELECTION.ANY in tokens
        assert SELECTION.MULTIPLE in tokens
        assert SELECTION.ALL in tokens
        assert LATTICE.HAS_MULTIPLE_POINTS in tokens
        assert SELECTION.NONE not in tokens
        assert SELECTION.SUBSET not in tokens
        assert SELECTION.SINGLE not in tokens


class TestAnalyseEditLatticeDepth:
    def test_no_depth(self) -> None:
        tokens = _lattice(select=[1], points_u=1, points_v=1, points_w=1)
        assert LATTICE.HAS_DEPTH_U not in tokens
        assert LATTICE.HAS_DEPTH_V not in tokens
        assert LATTICE.HAS_DEPTH_W not in tokens

    def test_depth_u(self) -> None:
        tokens = _lattice(select=[1], points_u=2, points_v=1, points_w=1)
        assert LATTICE.HAS_DEPTH_U in tokens
        assert LATTICE.HAS_DEPTH_V not in tokens
        assert LATTICE.HAS_DEPTH_W not in tokens

    def test_depth_v(self) -> None:
        tokens = _lattice(select=[1], points_u=1, points_v=3, points_w=1)
        assert LATTICE.HAS_DEPTH_U not in tokens
        assert LATTICE.HAS_DEPTH_V in tokens
        assert LATTICE.HAS_DEPTH_W not in tokens

    def test_depth_w(self) -> None:
        tokens = _lattice(select=[1], points_u=1, points_v=1, points_w=4)
        assert LATTICE.HAS_DEPTH_U not in tokens
        assert LATTICE.HAS_DEPTH_V not in tokens
        assert LATTICE.HAS_DEPTH_W in tokens

    def test_depth_all_axes(self) -> None:
        tokens = _lattice(select=[1], points_u=2, points_v=3, points_w=4)
        assert LATTICE.HAS_DEPTH_U in tokens
        assert LATTICE.HAS_DEPTH_V in tokens
        assert LATTICE.HAS_DEPTH_W in tokens
