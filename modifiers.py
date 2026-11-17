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

from typing import cast
from collections.abc import Sequence
from collections.abc import Callable
from bpy.types import (
    BevelModifier, BooleanModifier, CorrectiveSmoothModifier, DecimateModifier, LatticeModifier, MirrorModifier,
    Modifier, NodesModifier, Object, RemeshModifier, SimpleDeformModifier, SolidifyModifier, SubsurfModifier,
    TriangulateModifier, WeightedNormalModifier, WeldModifier,
)

from .booleans import fast_boolean_solver


_ModifierPredicate = Callable[[Modifier], bool]
PlacementRule = Callable[[Object, Modifier], int | None]

# The node group that Blender's Shade Auto Smooth adds, in its Smooth by Angle modifier.
BLENDER_SMOOTH_BY_ANGLE = "Smooth by Angle"


def add_boolean_modifier(target: Object, util: Object, operation: str) -> BooleanModifier:
    modifier = cast(BooleanModifier, target.modifiers.new(name="Boolean", type="BOOLEAN"))
    # The stubs type `operation` and `solver` as literal enums, but the operation
    # comes from the caller and the solver's name differs between Blender versions.
    modifier.operation = operation  # pyright: ignore[reportAttributeAccessIssue]
    modifier.object = util
    modifier.solver = fast_boolean_solver()  # pyright: ignore[reportAttributeAccessIssue]
    modifier.material_mode = "TRANSFER"

    return modifier


def add_bevel_modifier(target: Object) -> BevelModifier:
    modifier = cast(BevelModifier, target.modifiers.new(name="Bevel", type="BEVEL"))
    modifier.limit_method = "ANGLE"
    modifier.face_strength_mode = "FSTR_AFFECTED"

    return modifier


def add_vertex_bevel_modifier(target: Object) -> BevelModifier:
    modifier = cast(BevelModifier, target.modifiers.new(name="Bevel", type="BEVEL"))
    modifier.affect = "VERTICES"
    modifier.offset_type = "PERCENT"
    modifier.face_strength_mode = "FSTR_AFFECTED"

    return modifier


def add_solidify_modifier(target: Object) -> SolidifyModifier:
    modifier = cast(SolidifyModifier, target.modifiers.new(name="Solidify", type="SOLIDIFY"))

    return modifier


def add_simple_deform_modifier(target: Object) -> SimpleDeformModifier:
    modifier = cast(SimpleDeformModifier, target.modifiers.new(name="SimpleDeform", type="SIMPLE_DEFORM"))

    return modifier


def add_lattice_modifier(target: Object, lattice: Object) -> LatticeModifier:
    modifier = cast(LatticeModifier, target.modifiers.new(name="Lattice", type="LATTICE"))
    modifier.object = lattice

    return modifier


def add_mirror_modifier(target: Object, mirror_object: Object | None = None) -> MirrorModifier:
    modifier = cast(MirrorModifier, target.modifiers.new(name="Mirror", type="MIRROR"))
    modifier.use_clip = True
    modifier.mirror_object = mirror_object

    return modifier


def add_weld_modifier(target: Object) -> WeldModifier:
    modifier = cast(WeldModifier, target.modifiers.new(name="Weld", type="WELD"))

    return modifier


def add_decimate_modifier(target: Object) -> DecimateModifier:
    modifier = cast(DecimateModifier, target.modifiers.new(name="Decimate", type="DECIMATE"))
    modifier.decimate_type = "DISSOLVE"
    modifier.delimit = {"SEAM", "SHARP", "UV"}

    return modifier


def add_weighted_normal_modifier(target: Object) -> WeightedNormalModifier:
    modifier = cast(WeightedNormalModifier, target.modifiers.new(name="WeightedNormal", type="WEIGHTED_NORMAL"))
    modifier.use_face_influence = True
    modifier.keep_sharp = True

    return modifier


def add_triangulate_modifier(target: Object) -> TriangulateModifier:
    modifier = cast(TriangulateModifier, target.modifiers.new(name="Triangulate", type="TRIANGULATE"))
    modifier.quad_method = "FIXED"
    modifier.ngon_method = "CLIP"
    modifier.min_vertices = 4
    modifier.keep_custom_normals = True

    return modifier


def add_subdivision_modifier(target: Object) -> SubsurfModifier:
    modifier = cast(SubsurfModifier, target.modifiers.new(name="Subdivision", type="SUBSURF"))
    modifier.subdivision_type = "SIMPLE"
    modifier.levels = 3

    return modifier


def add_remesh_modifier(target: Object) -> RemeshModifier:
    modifier = cast(RemeshModifier, target.modifiers.new(name="Remesh", type="REMESH"))
    modifier.mode = "SMOOTH"
    modifier.octree_depth = 4
    modifier.use_remove_disconnected = False
    modifier.use_smooth_shade = True

    return modifier


def add_corrective_smooth_modifier(target: Object) -> CorrectiveSmoothModifier:
    modifier = cast(CorrectiveSmoothModifier, target.modifiers.new(name="CorrectiveSmooth", type="CORRECTIVE_SMOOTH"))
    modifier.smooth_type = "LENGTH_WEIGHTED"
    modifier.iterations = 150
    modifier.use_only_smooth = True

    return modifier


def pin_modifier(modifier: Modifier) -> Modifier:
    modifier.use_pin_to_last = True

    return modifier


def move_modifier_to_index(modifier: Modifier, index: int) -> Modifier:
    target = modifier.id_data
    assert target is not None
    assert isinstance(target, Object)

    with bpy.context.temp_override(object=target):
        bpy.ops.object.modifier_move_to_index(modifier=modifier.name, index=index)

    return modifier


def move_modifier_to_last(modifier: Modifier) -> Modifier:
    target = modifier.id_data
    assert target is not None
    assert isinstance(target, Object)

    return move_modifier_to_index(modifier, len(target.modifiers) - 1)


def move_modifier_to_last_before(modifier: Modifier, predicate: _ModifierPredicate) -> Modifier:
    target = modifier.id_data
    assert target is not None
    assert isinstance(target, Object)

    others = [candidate for candidate in target.modifiers if candidate != modifier]

    barrier = len(others)
    while barrier > 0 and predicate(others[barrier - 1]):
        barrier -= 1

    if barrier == len(others):
        return move_modifier_to_last(modifier)

    if list(target.modifiers).index(modifier) == barrier:
        return modifier

    return move_modifier_to_index(modifier, barrier)


def has_modifier(target: Object, predicate: _ModifierPredicate) -> bool:
    return any(predicate(modifier) for modifier in target.modifiers)


def has_modifier_sequence(target: Object, types: Sequence[str]) -> bool:
    pending = list(types)

    for modifier in target.modifiers:
        if pending and modifier.type == pending[0]:
            pending.pop(0)

    return not pending


def is_bevel_modifier(modifier: Modifier) -> bool:
    return modifier.type == "BEVEL"


def is_weld_modifier(modifier: Modifier) -> bool:
    return modifier.type == "WELD"


def is_triangulate_modifier(modifier: Modifier) -> bool:
    return modifier.type == "TRIANGULATE"


def is_weighted_normal_modifier(modifier: Modifier) -> bool:
    return modifier.type == "WEIGHTED_NORMAL"


# If a node group with Blender's name already exists in the file, Blender gives the new one a numbered suffix.
def is_blender_smooth_by_angle_modifier(modifier: Modifier) -> bool:
    if not isinstance(modifier, NodesModifier) or modifier.node_group is None:
        return False

    name = modifier.node_group.name

    return name == BLENDER_SMOOTH_BY_ANGLE or name.startswith(f"{BLENDER_SMOOTH_BY_ANGLE}.")


def is_vertex_bevel_modifier(modifier: Modifier) -> bool:
    return isinstance(modifier, BevelModifier) and modifier.affect == "VERTICES"


def after_last_modifier(predicate: _ModifierPredicate) -> PlacementRule:
    def rule(target: Object, created: Modifier) -> int | None:
        index = None

        for candidate_index, modifier in enumerate(target.modifiers):
            if modifier != created and predicate(modifier):
                index = candidate_index

        return None if index is None else index + 1

    return rule


def stack_start(target: Object, created: Modifier) -> int:
    return 0


def remove_modifier(modifier: Modifier) -> None:
    target = cast(Object, modifier.id_data)
    target.modifiers.remove(modifier)
