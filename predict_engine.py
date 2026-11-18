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


from __future__ import annotations

import time
import traceback

from dataclasses import field, dataclass
from collections.abc import Iterable, Sequence
from typing import TYPE_CHECKING, NamedTuple, TypedDict

from . import predict_cache
from .predict_tokens import GLOBAL
from .polling import (
    ctx_object, get_mode, get_uv_select_mode, ctx_is_edit_mesh_edge_mode, ctx_is_edit_mesh_face_mode,
    ctx_is_edit_mesh_vertex_mode,
)

if TYPE_CHECKING:
    from bmesh.types import BMesh
    from bpy.types import Pose, Curve, Object, Context, Lattice, Armature


# If a run takes longer than the time limit, the mode's limit is set below its
# element count, so the next run of a scene about that size is skipped too.
AUTOMATIC_LIMIT_SHARE = 0.75
AUTOMATIC_LIMITS: dict[str, int] = {}

MODE_TOKENS = {
    "OBJECT": GLOBAL.IS_OBJECT_MODE,
    "EDIT_MESH": GLOBAL.IS_EDIT_MESH_MODE,
    "EDIT_CURVE": GLOBAL.IS_EDIT_CURVE_MODE,
    "EDIT_ARMATURE": GLOBAL.IS_EDIT_ARMATURE_MODE,
    "EDIT_LATTICE": GLOBAL.IS_EDIT_LATTICE_MODE,
    "EDIT_UV": GLOBAL.IS_EDIT_UV_MODE,
    "POSE": GLOBAL.IS_POSE_MODE,
}

UV_SELECT_MODE_TOKENS = {
    "VERTEX": GLOBAL.IS_EDIT_UV_VERTEX_MODE,
    "EDGE": GLOBAL.IS_EDIT_UV_EDGE_MODE,
    "FACE": GLOBAL.IS_EDIT_UV_FACE_MODE,
    "ISLAND": GLOBAL.IS_EDIT_UV_ISLAND_MODE,
}


class PredictionMetadata(TypedDict):
    context_object: Object | None
    active_object: Object | None
    selected_objects: list[Object]
    view_layer_objects: list[Object]
    bmesh_object: BMesh | None
    curve_data: Curve | None
    armature_data: Armature | None
    lattice_data: Lattice | None
    pose_data: Pose | None


# A predictor reads the mode's data and stores its tokens. `families` names the token families it can produce,
# so a menu whose entries match none of them does not run it. `None` means the predictor runs for every menu.
class PredictorBase:
    families: frozenset[str] | None = None

    def __init__(self) -> None:
        self.tokens: list[str] = []

    def available(self) -> bool:
        return True

    def reset(self) -> None:
        self.tokens = []

    def run_predictions(self, context: Context, metadata: PredictionMetadata) -> None:
        pass

    def get_tokens(self) -> list[str]:
        return self.tokens

    def _store_tokens(self, tokens: Iterable[str]) -> None:
        for token_name in tokens:
            self.tokens.append(token_name.upper())


# The extension builds these from its preferences each time a menu is drawn. `limits` is the most elements each mode
# can have before its predictions are skipped, used when `automatic_limits` is off. `max_time` is in milliseconds.
@dataclass(frozen=True)
class PredictionSettings:
    enabled: bool = True
    show_pinned_items: bool = True
    group_menus: bool = True
    collapse_submenus: bool = True
    show_skipped_notice: bool = True
    expand_submenus_when_skipped: bool = True
    automatic_limits: bool = True
    max_time: int = 250
    limits: dict[str, int] = field(default_factory=dict[str, int])


# `tokens` is `None` if a predictor failed.
class PredictionRun(NamedTuple):
    tokens: list[str] | None
    skipped: bool
    failed: bool


# A UV selection without sync does not reach the depsgraph, so the UV
# tokens are also kept only until the last registered operator changes.
def cache_marker(context: Context) -> int | None:
    if get_mode(context) != "EDIT_UV":
        return None

    assert context.window_manager is not None
    operators = context.window_manager.operators

    return operators[-1].as_pointer() if len(operators) else None


def mode_tokens(context: Context, mode: str) -> list[str]:
    tokens = [GLOBAL.ALWAYS]

    mode_token = MODE_TOKENS.get(mode)
    if mode_token:
        tokens.append(mode_token)

    if mode == "EDIT_MESH":
        if ctx_is_edit_mesh_vertex_mode(context):
            tokens.append(GLOBAL.IS_EDIT_MESH_VERTEX_MODE)
        if ctx_is_edit_mesh_edge_mode(context):
            tokens.append(GLOBAL.IS_EDIT_MESH_EDGE_MODE)
        if ctx_is_edit_mesh_face_mode(context):
            tokens.append(GLOBAL.IS_EDIT_MESH_FACE_MODE)

    if mode == "EDIT_UV":
        uv_select_mode = get_uv_select_mode(context)
        assert uv_select_mode is not None
        tokens.append(UV_SELECT_MODE_TOKENS[uv_select_mode])

    return tokens


def needed_predictors(predictors: Sequence[PredictorBase], families: set[str] | None) -> list[PredictorBase]:
    return [
        predictor for predictor in predictors
        if families is None or predictor.families is None or predictor.families & families
    ]


# `bpy` cannot be imported outside Blender, where this module is also tested, so the modules that import
# `bpy` are imported here. A mesh is counted by whichever of its faces, edges or vertices are the most.
def element_count(context: Context, mode: str) -> int:
    from . import meshes
    from .bones import get_object_pose, get_object_armature
    from .curves import control_points, get_object_curve
    from .lattices import get_object_lattice

    if mode == "OBJECT":
        assert context.view_layer is not None

        return len(context.view_layer.objects)

    if context.object is None:
        return 0

    if mode in ("EDIT_MESH", "EDIT_UV"):
        bm = meshes.edit_bmesh(context.object, update_normals=False, ensure_lookup_tables=False)

        return max(len(bm.faces), len(bm.edges), len(bm.verts))

    if mode == "EDIT_CURVE":
        return sum(1 for _ in control_points(get_object_curve(ctx_object(context))))

    if mode == "EDIT_ARMATURE":
        return len(get_object_armature(context.object).edit_bones)

    if mode == "POSE":
        return len(get_object_pose(context.object).bones)

    if mode == "EDIT_LATTICE":
        return len(get_object_lattice(ctx_object(context)).points)

    return 0


def is_heavy(context: Context, settings: PredictionSettings) -> bool:
    mode = get_mode(context)
    limit = AUTOMATIC_LIMITS.get(mode) if settings.automatic_limits else settings.limits.get(mode)

    return limit is not None and element_count(context, mode) > limit


# `bpy` cannot be imported outside Blender, where this module is also tested, so the modules that read
# each mode's data are imported here. The active object is only in the metadata if it is selected.
def _metadata(context: Context, mode: str) -> PredictionMetadata:
    from . import meshes
    from .curves import get_object_curve
    from .lattices import get_object_lattice
    from .bones import get_object_pose, get_object_armature

    assert context.view_layer is not None
    metadata: PredictionMetadata = {
        "context_object": context.object,
        "active_object": context.active_object if context.active_object in context.selected_objects else None,
        "selected_objects": context.selected_objects,
        "view_layer_objects": list(context.view_layer.objects),
        "bmesh_object": None,
        "curve_data": None,
        "armature_data": None,
        "lattice_data": None,
        "pose_data": None,
    }

    if mode in ("EDIT_MESH", "EDIT_UV"):
        metadata["bmesh_object"] = meshes.edit_bmesh(ctx_object(context))
    elif mode == "EDIT_CURVE":
        metadata["curve_data"] = get_object_curve(ctx_object(context))
    elif mode == "EDIT_ARMATURE":
        metadata["armature_data"] = get_object_armature(ctx_object(context))
    elif mode == "EDIT_LATTICE":
        metadata["lattice_data"] = get_object_lattice(ctx_object(context))
    elif mode == "POSE":
        metadata["pose_data"] = get_object_pose(ctx_object(context))

    return metadata


def _run_predictors(context: Context, mode: str, predictors: Sequence[PredictorBase], marker: int | None) -> None:
    metadata = _metadata(context, mode)

    try:
        for predictor in predictors:
            predictor.reset()
            predictor.run_predictions(context, metadata)
            predict_cache.update(mode, predictor, list(predictor.get_tokens()), context.object, marker)
    finally:
        # `free` invalidates only this Python wrapper. The edit mesh and its edits are kept.
        bm = metadata["bmesh_object"]
        if bm is not None:
            bm.free()


def _skipped_tokens(base_tokens: list[str]) -> list[str]:
    return [*base_tokens, GLOBAL.PREDICTIONS_AVAILABLE, GLOBAL.PREDICTIONS_SKIPPED]


# Only the predictors whose cached tokens are stale run. `families` is every token family the
# menu's entries match, or `None` to run every predictor. A predictor that is not available,
# such as one whose native module did not load, never runs, and adds `PREDICTIONS_UNAVAILABLE`.
def run(
    context: Context,
    predictors: Sequence[PredictorBase],
    settings: PredictionSettings,
    families: set[str] | None = None,
) -> PredictionRun:
    mode = get_mode(context)
    needed = needed_predictors(predictors, families)
    available = [predictor for predictor in needed if predictor.available()]
    base_tokens = mode_tokens(context, mode)

    if available and is_heavy(context, settings):
        return PredictionRun(_skipped_tokens(base_tokens), True, False)

    marker = cache_marker(context)
    stale = [predictor for predictor in available if predict_cache.is_stale(mode, predictor, context.object, marker)]

    # The predictors run while a menu draws, so if one fails, its
    # error is printed and the menu is drawn without predictions.
    if stale:
        try:
            start = time.perf_counter()
            _run_predictors(context, mode, stale, marker)
            elapsed = (time.perf_counter() - start) * 1000
        except Exception:  # noqa: BLE001
            traceback.print_exc()

            return PredictionRun(None, False, True)

        if settings.automatic_limits and elapsed > settings.max_time:
            AUTOMATIC_LIMITS[mode] = int(element_count(context, mode) * AUTOMATIC_LIMIT_SHARE)

            return PredictionRun(_skipped_tokens(base_tokens), True, False)

    tokens = [token_name for predictor in available for token_name in predict_cache.get_tokens(mode, predictor) or []]
    tokens.extend(base_tokens)

    if available:
        tokens.extend((GLOBAL.PREDICTIONS_AVAILABLE, GLOBAL.PREDICTIONS_EXECUTED))
    if len(available) < len(needed):
        tokens.append(GLOBAL.PREDICTIONS_UNAVAILABLE)

    return PredictionRun(tokens, False, False)


def reset() -> None:
    AUTOMATIC_LIMITS.clear()
    predict_cache.clear()
