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


import pytest
import numpy as np

from typing import Any
from collections.abc import Callable
from numpy.typing import DTypeLike, NDArray

from .predict_shared import (
    EditUvAnalyser, ObjectAnalyser, EditMeshAnalyser, EditCurveAnalyser, EditLatticeAnalyser, EditArmatureAnalyser,
    MeshIntersectionAnalyser,
)


# Every second element of a longer array is a view onto that array, so it is not contiguous.
def _view(dtype: DTypeLike) -> NDArray[Any]:
    return np.zeros(4, dtype=dtype)[::2]


def _array(dtype: DTypeLike) -> NDArray[Any]:
    return np.zeros(2, dtype=dtype)


SETTERS: dict[str, Callable[[], None]] = {
    "objects": lambda: ObjectAnalyser().set_objects(
        ["A", "B"], ["MESH", "MESH"], _view(np.int32), _array(np.float32), _array(np.float32),
        _array(np.float32), _array(np.int32), _array(np.int32),
    ),
    "mesh": lambda: EditMeshAnalyser().set_verts(np.zeros((2, 6), dtype=np.float32)[:, :3], _array(np.uint8)),
    "curve": lambda: EditCurveAnalyser().set_nurb_poly(_view(np.uint8)),
    "armature": lambda: EditArmatureAnalyser().set_bones(
        ["A", "B"], _array(np.uint8), _view(np.float32), _array(np.int32), _array(np.int32), [], [], [],
    ),
    "lattice": lambda: EditLatticeAnalyser().set_points(_view(np.uint8)),
    "uv": lambda: EditUvAnalyser().set_faces(_array(np.uint8), _view(np.int32)),
    "intersection": lambda: MeshIntersectionAnalyser().set_active(
        _view(np.float32), _array(np.int32), _array(np.int32), np.zeros(16, dtype=np.float64),
    ),
}


@pytest.mark.parametrize("name", SETTERS)
def test_an_array_that_is_not_contiguous_raises(name: str) -> None:
    with pytest.raises(ValueError, match="contiguous"):
        SETTERS[name]()
