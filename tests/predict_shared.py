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


from pathlib import Path
from typing import TYPE_CHECKING

from .. import predict_tokens
from ..tooling.lib.native import load_binary


TEST_MODULE = Path(__file__).resolve().parents[1] / "test_module"

# The analyzers only exist in a native module, so the tests load the test module's binary. Build it
# first with `tooling/build_native.py`. The stubs in `predict_analyzers` give the analyzers their types.
if TYPE_CHECKING:
    from .. import predict_analyzers as _native
else:
    _native = load_binary(TEST_MODULE)


ObjectAnalyzer = _native.ObjectAnalyzer
EditMeshAnalyzer = _native.EditMeshAnalyzer
EditCurveAnalyzer = _native.EditCurveAnalyzer
EditArmatureAnalyzer = _native.EditArmatureAnalyzer
EditLatticeAnalyzer = _native.EditLatticeAnalyzer
EditUvAnalyzer = _native.EditUvAnalyzer
PoseArmatureAnalyzer = _native.PoseArmatureAnalyzer
MeshShapeAnalyzer = _native.MeshShapeAnalyzer
MeshIntersectionAnalyzer = _native.MeshIntersectionAnalyzer
strip_common_affixes = _native.strip_common_affixes
levenshtein_distance = _native.levenshtein_distance

SELECTION = predict_tokens.SELECTION
SCENE = predict_tokens.SCENE
OBJECTS = predict_tokens.OBJECTS
HIERARCHY = predict_tokens.HIERARCHY
MESH = predict_tokens.MESH
VERTICES = predict_tokens.VERTICES
EDGES = predict_tokens.EDGES
FACES = predict_tokens.FACES
CURVES = predict_tokens.CURVES
LATTICE = predict_tokens.LATTICE
UV = predict_tokens.UV
BONES = predict_tokens.BONES
SHAPE = predict_tokens.SHAPE
INTERSECTION = predict_tokens.INTERSECTION

MODE_VERT = 1
MODE_EDGE = 2
MODE_FACE = 4
