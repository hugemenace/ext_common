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

from bpy.types import Pose, Object, Armature, PoseBone


# From Blender 5.0, a pose bone stores its own selection. Before that, the
# selection is stored on its `Bone`. The 4.5 stubs have no `PoseBone.select`.
POSE_BONES_STORE_SELECTION = bpy.app.version >= (5, 0, 0)


def get_object_armature(obj: Object) -> Armature:
    assert isinstance(obj.data, Armature)

    return obj.data


def get_object_pose(obj: Object) -> Pose:
    assert obj.pose is not None

    return obj.pose


def is_pose_bone_selected(pose_bone: PoseBone) -> bool:
    if POSE_BONES_STORE_SELECTION:
        return pose_bone.select  # pyright: ignore[reportAttributeAccessIssue]

    return pose_bone.bone.select


def set_pose_bone_selected(pose_bone: PoseBone, selected: bool) -> None:
    if POSE_BONES_STORE_SELECTION:
        pose_bone.select = selected  # pyright: ignore[reportAttributeAccessIssue]
    else:
        pose_bone.bone.select = selected
