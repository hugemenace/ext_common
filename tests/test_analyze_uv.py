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

from typing import Any
from numpy.typing import NDArray
from collections.abc import Collection

from .predict_shared import EditUvAnalyzer, SELECTION, UV


UV_MODE_VERTEX = 1
UV_MODE_EDGE = 2
UV_MODE_FACE = 4
UV_MODE_ISLAND = 8
UV_MODE_SYNC = 16

Faces = list[list[int]]
FaceUvs = list[list[tuple[float, float]]]
Positions = list[tuple[float, float, float]]


# A row of quads along X sharing edges. Vertex 2c is the bottom and 2c+1 the top of
# column c. Loop 4q+k is corner k of quad q (bottom-left, bottom-right, top-right,
# top-left). With `split`, each quad's UVs are shifted apart into their own island.
def _strip(quad_count: int, split: bool = False) -> tuple[Faces, FaceUvs, Positions]:
    positions: Positions = []
    for column in range(quad_count + 1):
        positions += [(column, 0, 0), (column, 1, 0)]

    faces: Faces = []
    face_uvs: FaceUvs = []
    for quad in range(quad_count):
        bottom_left, top_left, bottom_right, top_right = 2 * quad, 2 * quad + 1, 2 * quad + 2, 2 * quad + 3
        faces.append([bottom_left, bottom_right, top_right, top_left])
        low = 0.2 * quad + (0.05 * quad if split else 0.0)
        high = low + 0.2
        face_uvs.append([(low, 0), (high, 0), (high, 0.2), (low, 0.2)])

    return faces, face_uvs, positions


def _analyze(
    faces: Faces,
    face_uvs: FaceUvs,
    positions: Positions,
    mode: int,
    vert_select: Collection[int] = (),
    edge_select: Collection[int] = (),
    face_select: Collection[int] = (),
    pins: Collection[int] = (),
    sync: bool = False,
) -> set[str]:
    edge_ids: dict[tuple[int, int], int] = {}
    vert_indices, edge_indices, uvs, loop_positions, loop_offsets = [], [], [], [], [0]
    for face, corners in zip(faces, face_uvs, strict=True):
        for corner, vertex in enumerate(face):
            next_vertex = face[(corner + 1) % len(face)]
            key = (min(vertex, next_vertex), max(vertex, next_vertex))
            vert_indices.append(vertex)
            edge_indices.append(edge_ids.setdefault(key, len(edge_ids)))
            uvs.append(corners[corner])
            loop_positions.append(positions[vertex])
        loop_offsets.append(len(vert_indices))

    loop_count = len(vert_indices)

    def _flags(indices: Collection[int], count: int) -> NDArray[np.uint8]:
        return np.array([1 if index in indices else 0 for index in range(count)], dtype=np.uint8)

    analyzer = EditUvAnalyzer()
    analyzer.set_loops(
        np.array(vert_indices, dtype=np.int32),
        np.array(edge_indices, dtype=np.int32),
        np.array(uvs, dtype=np.float32).reshape((loop_count, 2)),
        np.array(loop_positions, dtype=np.float32).reshape((loop_count, 3)),
        _flags(vert_select, loop_count),
        _flags(edge_select, loop_count),
        _flags(pins, loop_count),
    )
    analyzer.set_faces(_flags(face_select, len(faces)), np.array(loop_offsets, dtype=np.int32))
    analyzer.set_mode(mode | (UV_MODE_SYNC if sync else 0))

    return set(analyzer.analyze())


def _uv(quad_count: int, mode: int, split: bool = False, **kwargs: Any) -> set[str]:
    return _analyze(*_strip(quad_count, split), mode, **kwargs)


class TestAnalyzeEditUvSelection:
    def test_empty(self) -> None:
        analyzer = EditUvAnalyzer()
        analyzer.set_mode(UV_MODE_VERTEX)
        assert set(analyzer.analyze()) == {UV.IS_VERTEX_MODE, SELECTION.NONE}

    def test_mode_tokens(self) -> None:
        assert UV.IS_VERTEX_MODE in _uv(1, UV_MODE_VERTEX)
        assert UV.IS_EDGE_MODE in _uv(1, UV_MODE_EDGE)
        assert UV.IS_FACE_MODE in _uv(1, UV_MODE_FACE)
        assert UV.IS_ISLAND_MODE in _uv(1, UV_MODE_ISLAND)
        assert UV.IS_VERTEX_MODE in _uv(1, UV_MODE_VERTEX, sync=True)

    def test_vertex_shared_uv_counts_once(self) -> None:
        # Loops 1 and 4 are the same vertex at the same UV.
        tokens = _uv(2, UV_MODE_VERTEX, vert_select={1, 4})
        assert SELECTION.SINGLE in tokens
        assert SELECTION.SUBSET in tokens

    def test_vertex_split_uv_counts_separately(self) -> None:
        tokens = _uv(2, UV_MODE_VERTEX, split=True, vert_select={1, 4})
        assert SELECTION.MULTIPLE in tokens

    def test_vertex_all_selected(self) -> None:
        tokens = _uv(2, UV_MODE_VERTEX, vert_select=set(range(8)))
        assert SELECTION.ALL in tokens
        assert SELECTION.SUBSET not in tokens

    def test_edge_shared_uv_counts_once(self) -> None:
        # Loop 1 is quad 0's right side and loop 7 is quad 1's left side, so they are the same UV edge.
        tokens = _uv(2, UV_MODE_EDGE, edge_select={1, 7})
        assert SELECTION.SINGLE in tokens

    def test_edge_split_uv_counts_separately(self) -> None:
        tokens = _uv(2, UV_MODE_EDGE, split=True, edge_select={1, 7})
        assert SELECTION.MULTIPLE in tokens

    def test_face_single_selected(self) -> None:
        tokens = _uv(2, UV_MODE_FACE, face_select={0})
        assert SELECTION.SINGLE in tokens
        assert SELECTION.SUBSET in tokens

    def test_island_counts_islands(self) -> None:
        tokens = _uv(2, UV_MODE_ISLAND, face_select={0, 1})
        assert SELECTION.SINGLE in tokens
        assert SELECTION.ALL in tokens

    def test_island_split_counts_each_island(self) -> None:
        tokens = _uv(2, UV_MODE_ISLAND, split=True, face_select={0})
        assert SELECTION.SINGLE in tokens
        assert SELECTION.SUBSET in tokens


class TestAnalyzeEditUvIslands:
    def test_single_island(self) -> None:
        assert UV.HAS_MULTIPLE_ISLANDS not in _uv(2, UV_MODE_FACE)

    def test_multi_islands(self) -> None:
        assert UV.HAS_MULTIPLE_ISLANDS in _uv(2, UV_MODE_FACE, split=True)

    def test_partial_island(self) -> None:
        assert UV.SELECTION_HAS_PARTIAL_ISLANDS in _uv(2, UV_MODE_VERTEX, vert_select={0})

    def test_fully_selected_island_is_not_partial(self) -> None:
        assert UV.SELECTION_HAS_PARTIAL_ISLANDS not in _uv(2, UV_MODE_VERTEX, vert_select=set(range(8)))

    def test_split_island_fully_selected_is_not_partial(self) -> None:
        assert UV.SELECTION_HAS_PARTIAL_ISLANDS not in _uv(2, UV_MODE_FACE, split=True, face_select={0})

    def test_island_mode_never_partial(self) -> None:
        assert UV.SELECTION_HAS_PARTIAL_ISLANDS not in _uv(2, UV_MODE_ISLAND, face_select={0})

    def test_isolated_vertex_pair(self) -> None:
        # Loop 0 is quad 0's bottom left corner, and loop 6 is quad 1's top right corner.
        assert UV.SELECTION_IS_ISOLATED_PAIR in _uv(2, UV_MODE_VERTEX, vert_select={0, 6})

    def test_adjacent_vertex_pair(self) -> None:
        assert UV.SELECTION_IS_ISOLATED_PAIR not in _uv(2, UV_MODE_VERTEX, vert_select={0, 1})

    def test_vertex_pair_in_different_islands(self) -> None:
        assert UV.SELECTION_IS_ISOLATED_PAIR not in _uv(2, UV_MODE_VERTEX, split=True, vert_select={0, 6})

    def test_isolated_edge_pair(self) -> None:
        # Loop 3 is quad 0's left side, and loop 5 is quad 1's right side.
        assert UV.SELECTION_IS_ISOLATED_PAIR in _uv(2, UV_MODE_EDGE, edge_select={3, 5})

    def test_adjacent_edge_pair(self) -> None:
        assert UV.SELECTION_IS_ISOLATED_PAIR not in _uv(2, UV_MODE_EDGE, edge_select={0, 1})

    def test_isolated_face_pair(self) -> None:
        assert UV.SELECTION_IS_ISOLATED_PAIR in _uv(3, UV_MODE_FACE, face_select={0, 2})

    def test_adjacent_face_pair(self) -> None:
        assert UV.SELECTION_IS_ISOLATED_PAIR not in _uv(3, UV_MODE_FACE, face_select={0, 1})

    def test_splittable(self) -> None:
        # Quad 0 is selected. Loops 4 and 7 of quad 1 have the same
        # UVs as quad 0's right side, so they are selected too.
        tokens = _uv(2, UV_MODE_FACE, face_select={0}, vert_select={0, 1, 2, 3, 4, 7})
        assert UV.SELECTION_IS_SPLITTABLE in tokens

    def test_splittable_ignored_with_sync(self) -> None:
        tokens = _uv(2, UV_MODE_FACE, face_select={0}, vert_select={0, 1, 2, 3, 4, 7}, sync=True)
        assert UV.SELECTION_IS_SPLITTABLE not in tokens

    def test_not_splittable_without_partial_faces(self) -> None:
        tokens = _uv(2, UV_MODE_FACE, split=True, face_select={0}, vert_select={0, 1, 2, 3})
        assert UV.SELECTION_IS_SPLITTABLE not in tokens


class TestAnalyzeEditUvSimilar:
    # A single quad that is 0.5 x 0.25 in UV space but 1 x 1 in 3D.
    def _rectangle(self, **kwargs: Any) -> set[str]:
        faces: Faces = [[0, 1, 2, 3]]
        face_uvs: FaceUvs = [[(0, 0), (0.5, 0), (0.5, 0.25), (0, 0.25)]]
        positions: Positions = [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)]

        return _analyze(faces, face_uvs, positions, UV_MODE_EDGE, **kwargs)

    def test_similar_length(self) -> None:
        tokens = self._rectangle(edge_select={0})
        assert UV.SELECTION_HAS_SIMILAR_LENGTH in tokens
        assert UV.SELECTION_HAS_SIMILAR_LENGTH_3D in tokens

    def test_no_similar_length_in_uv_space(self) -> None:
        # The two edges 0.5 long in UV space are selected. The other two are
        # 0.25 long in UV space, but 1 long in 3D like the selected ones.
        tokens = self._rectangle(edge_select={0, 2})
        assert UV.SELECTION_HAS_SIMILAR_LENGTH not in tokens
        assert UV.SELECTION_HAS_SIMILAR_LENGTH_3D in tokens

    def test_similar_area(self) -> None:
        tokens = _uv(2, UV_MODE_FACE, face_select={0})
        assert UV.SELECTION_HAS_SIMILAR_AREA in tokens
        assert UV.SELECTION_HAS_SIMILAR_AREA_3D in tokens

    def test_no_similar_area_in_uv_space(self) -> None:
        faces, face_uvs, positions = _strip(2)
        face_uvs[1] = [(0.2, 0), (0.6, 0), (0.6, 0.2), (0.2, 0.2)]
        tokens = _analyze(faces, face_uvs, positions, UV_MODE_FACE, face_select={0})
        assert UV.SELECTION_HAS_SIMILAR_AREA not in tokens
        assert UV.SELECTION_HAS_SIMILAR_AREA_3D in tokens

    def test_similar_island_area_and_face_count(self) -> None:
        tokens = _uv(2, UV_MODE_ISLAND, split=True, face_select={0})
        assert UV.SELECTION_HAS_SIMILAR_AREA in tokens
        assert UV.SELECTION_HAS_SIMILAR_ISLAND_FACE_COUNT in tokens

    def test_no_similar_island_without_unselected(self) -> None:
        tokens = _uv(2, UV_MODE_ISLAND, split=True, face_select={0, 1})
        assert UV.SELECTION_HAS_SIMILAR_AREA not in tokens
        assert UV.SELECTION_HAS_SIMILAR_ISLAND_FACE_COUNT not in tokens

    def test_similar_only_in_matching_mode(self) -> None:
        tokens = _uv(2, UV_MODE_VERTEX, vert_select={0})
        assert UV.SELECTION_HAS_SIMILAR_AREA not in tokens
        assert UV.SELECTION_HAS_SIMILAR_LENGTH not in tokens


class TestAnalyzeEditUvTraits:
    def test_unselected_pins(self) -> None:
        assert UV.HAS_UNSELECTED_PINS in _uv(1, UV_MODE_VERTEX, pins={0})

    def test_selected_pins_only(self) -> None:
        tokens = _uv(1, UV_MODE_VERTEX, pins={0}, vert_select={0})
        assert UV.HAS_UNSELECTED_PINS not in tokens
        assert UV.SELECTION_HAS_PINNED in tokens

    def test_selected_edge_pinned_needs_both_ends(self) -> None:
        assert UV.SELECTION_HAS_PINNED in _uv(1, UV_MODE_EDGE, pins={0, 1}, edge_select={0})
        assert UV.SELECTION_HAS_PINNED not in _uv(1, UV_MODE_EDGE, pins={0}, edge_select={0})

    def test_flipped_face(self) -> None:
        faces, face_uvs, positions = _strip(1)
        face_uvs[0] = list(reversed(face_uvs[0]))
        faces[0] = list(reversed(faces[0]))
        assert UV.HAS_FLIPPED_FACES in _analyze(faces, face_uvs, positions, UV_MODE_FACE)

    def test_no_flipped_face(self) -> None:
        assert UV.HAS_FLIPPED_FACES not in _uv(2, UV_MODE_FACE)

    def test_single_tile(self) -> None:
        assert UV.HAS_MULTIPLE_TILES not in _uv(3, UV_MODE_FACE, split=True)

    def test_multiple_tiles(self) -> None:
        faces, face_uvs, positions = _strip(2, split=True)
        face_uvs[1] = [(u + 1.0, v) for u, v in face_uvs[1]]
        assert UV.HAS_MULTIPLE_TILES in _analyze(faces, face_uvs, positions, UV_MODE_FACE)

    def test_adjacent_faces_do_not_overlap(self) -> None:
        assert UV.HAS_OVERLAPPING_FACES not in _uv(3, UV_MODE_FACE)

    def test_stacked_islands_overlap(self) -> None:
        faces = [[0, 1, 2, 3], [4, 5, 6, 7]]
        square = [(0, 0), (0.2, 0), (0.2, 0.2), (0, 0.2)]
        positions: Positions = [(x, y, 0) for x, y in [(0, 0), (1, 0), (1, 1), (0, 1), (2, 0), (3, 0), (3, 1), (2, 1)]]
        assert UV.HAS_OVERLAPPING_FACES in _analyze(faces, [square, square], positions, UV_MODE_FACE)

    def test_island_overlapping_itself(self) -> None:
        # Quad 1 shares quad 0's right edge UVs but folds back over quad 0.
        faces, face_uvs, positions = _strip(2)
        face_uvs[1] = [(0.2, 0), (0.05, 0), (0.05, 0.2), (0.2, 0.2)]
        tokens = _analyze(faces, face_uvs, positions, UV_MODE_FACE)
        assert UV.HAS_MULTIPLE_ISLANDS not in tokens
        assert UV.HAS_OVERLAPPING_FACES in tokens
