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

from .predict_shared import EditArmatureAnalyzer, PoseArmatureAnalyzer, BONES, HIERARCHY, SELECTION


def _bones(
    names: list[str],
    select: list[int],
    lengths: list[float],
    parent_indices: list[int],
    child_counts: list[int],
    colors: list[str] | None = None,
    shapes: list[str] | None = None,
    collections: list[str] | None = None,
    *,
    pose: bool = False,
    active_rotation_mode: str = "XYZ",
    active_rotation_w: float = 0.0,
    active_rotation_x: float = 0.0,
    active_rotation_y: float = 0.0,
    active_rotation_z: float = 0.0,
    active_scale_x: float = 1.0,
    active_scale_y: float = 1.0,
    active_scale_z: float = 1.0,
) -> set[str]:
    colors = colors or [""] * len(names)
    shapes = shapes or [""] * len(names)
    collections  = collections  or [""] * len(names)

    if pose:
        analyzer = PoseArmatureAnalyzer()
        analyzer.set_bones(
            names,
            np.ascontiguousarray(select,      dtype=np.uint8),
            np.ascontiguousarray(lengths,     dtype=np.float32),
            np.ascontiguousarray(parent_indices,  dtype=np.int32),
            np.ascontiguousarray(child_counts, dtype=np.int32),
            colors, shapes, collections,
        )
        analyzer.set_active_pose(
            active_rotation_mode,
            active_rotation_w, active_rotation_x, active_rotation_y, active_rotation_z,
            active_scale_x, active_scale_y, active_scale_z,
        )

        return set(analyzer.analyze())

    analyzer = EditArmatureAnalyzer()
    analyzer.set_bones(
        names,
        np.ascontiguousarray(select,      dtype=np.uint8),
        np.ascontiguousarray(lengths,     dtype=np.float32),
        np.ascontiguousarray(parent_indices,  dtype=np.int32),
        np.ascontiguousarray(child_counts, dtype=np.int32),
        colors, shapes, collections,
    )

    return set(analyzer.analyze())


class TestAnalyzeBones:
    def test_empty_armature(self) -> None:
        tokens = _bones([], [], [], [], [])
        assert tokens == set()

    def test_bone_count_single(self) -> None:
        tokens = _bones(
            names=["Bone"],
            select=[1], lengths=[1.0],
            parent_indices=[-1], child_counts=[0],
        )
        assert BONES.HAS_SINGLE_BONE in tokens
        assert BONES.HAS_MULTIPLE_BONES not in tokens

    def test_bone_count_multi(self) -> None:
        tokens = _bones(
            names=["BoneA", "BoneB", "BoneC"],
            select=[1, 0, 0], lengths=[1.0, 1.0, 1.0],
            parent_indices=[-1, -1, -1], child_counts=[0, 0, 0],
        )
        assert BONES.HAS_MULTIPLE_BONES in tokens
        assert BONES.HAS_SINGLE_BONE not in tokens

    def test_bone_count_two(self) -> None:
        tokens = _bones(
            names=["BoneA", "BoneB"],
            select=[1, 0], lengths=[1.0, 1.0],
            parent_indices=[-1, -1], child_counts=[0, 0],
        )
        assert BONES.HAS_MULTIPLE_BONES in tokens
        assert BONES.HAS_SINGLE_BONE not in tokens

    def test_no_selection(self) -> None:
        tokens = _bones(
            names=["Bone"],
            select=[0], lengths=[1.0],
            parent_indices=[-1], child_counts=[0],
        )
        assert SELECTION.NONE in tokens
        assert SELECTION.ANY not in tokens

    def test_single_selection(self) -> None:
        tokens = _bones(
            names=["Bone"],
            select=[1], lengths=[1.0],
            parent_indices=[-1], child_counts=[0],
        )
        assert SELECTION.ANY in tokens
        assert SELECTION.SINGLE in tokens
        assert SELECTION.MULTIPLE not in tokens

    def test_multiple_selection(self) -> None:
        tokens = _bones(
            names=["A", "B"],
            select=[1, 1], lengths=[1.0, 1.0],
            parent_indices=[-1, -1], child_counts=[0, 0],
        )
        assert SELECTION.MULTIPLE in tokens

    def test_hierarchy_selected_has_parent(self) -> None:
        tokens = _bones(
            names=["Root", "Child"],
            select=[0, 1], lengths=[1.0, 0.5],
            parent_indices=[-1, 0], child_counts=[1, 0],
        )
        assert HIERARCHY.SELECTION_HAS_PARENT in tokens

    def test_hierarchy_selected_has_children(self) -> None:
        tokens = _bones(
            names=["Root", "Child"],
            select=[1, 0], lengths=[1.0, 0.5],
            parent_indices=[-1, 0], child_counts=[1, 0],
        )
        assert HIERARCHY.SELECTION_HAS_CHILDREN in tokens

    def test_hierarchy_selected_has_siblings(self) -> None:
        tokens = _bones(
            names=["Root", "ChildA", "ChildB"],
            select=[0, 1, 0], lengths=[1.0, 0.5, 0.5],
            parent_indices=[-1, 0, 0], child_counts=[2, 0, 0],
        )
        assert HIERARCHY.SELECTION_HAS_SIBLINGS in tokens

    def test_no_siblings_when_only_child(self) -> None:
        tokens = _bones(
            names=["Root", "OnlyChild"],
            select=[0, 1], lengths=[1.0, 0.5],
            parent_indices=[-1, 0], child_counts=[1, 0],
        )
        assert HIERARCHY.SELECTION_HAS_SIBLINGS not in tokens

    def test_mirror_suffix_l_r(self) -> None:
        tokens = _bones(
            names=["arm.l", "arm.r", "spine"],
            select=[1, 0, 0], lengths=[1.0, 1.0, 1.0],
            parent_indices=[-1, -1, -1], child_counts=[0, 0, 0],
        )
        assert BONES.HAS_MIRROR in tokens

    def test_mirror_prefix_l_r(self) -> None:
        tokens = _bones(
            names=["l.arm", "r.arm"],
            select=[1, 0], lengths=[1.0, 1.0],
            parent_indices=[-1, -1], child_counts=[0, 0],
        )
        assert BONES.HAS_MIRROR in tokens

    def test_mirror_left_right_word(self) -> None:
        tokens = _bones(
            names=["arm_left", "arm_right"],
            select=[1, 0], lengths=[1.0, 1.0],
            parent_indices=[-1, -1], child_counts=[0, 0],
        )
        assert BONES.HAS_MIRROR in tokens

    def test_no_mirror_when_solo(self) -> None:
        tokens = _bones(
            names=["spine"],
            select=[1], lengths=[1.0],
            parent_indices=[-1], child_counts=[0],
        )
        assert BONES.HAS_MIRROR not in tokens

    def test_shared_lengths(self) -> None:
        # The selected bone A is as long as the unselected bone C. The lengths must vary for the token, so B is longer.
        tokens = _bones(
            names=["A", "B", "C"],
            select=[1, 0, 0], lengths=[1.0, 2.0, 1.0],
            parent_indices=[-1, -1, -1], child_counts=[0, 0, 0],
        )
        assert BONES.SELECTION_HAS_SHARED_LENGTHS in tokens

    def test_shared_lengths_not_emitted_when_all_same(self) -> None:
        # The token is only given if the bones' lengths vary.
        tokens = _bones(
            names=["A", "B"],
            select=[1, 0], lengths=[1.0, 1.0],
            parent_indices=[-1, -1], child_counts=[0, 0],
        )
        assert BONES.SELECTION_HAS_SHARED_LENGTHS not in tokens

    def test_shared_prefix(self) -> None:
        # The selected `arm_l` and the unselected `arm_r` share the prefix `arm_`.
        tokens = _bones(
            names=["arm_l", "arm_r", "leg_l"],
            select=[1, 0, 0], lengths=[1.0, 1.0, 1.0],
            parent_indices=[-1, -1, -1], child_counts=[0, 0, 0],
        )
        assert BONES.SELECTION_HAS_SHARED_PREFIXES in tokens

    def test_shared_suffix(self) -> None:
        # The selected `arm_l` and the unselected `leg_l` share the suffix `_l`.
        tokens = _bones(
            names=["arm_l", "arm_r", "leg_l"],
            select=[1, 0, 0], lengths=[1.0, 1.0, 1.0],
            parent_indices=[-1, -1, -1], child_counts=[0, 0, 0],
        )
        assert BONES.SELECTION_HAS_SHARED_SUFFIXES in tokens

    def test_shared_collections(self) -> None:
        tokens = _bones(
            names=["A", "B", "C"],
            select=[1, 0, 0], lengths=[1.0, 1.0, 1.0],
            parent_indices=[-1, -1, -1], child_counts=[0, 0, 0],
            collections=["group_a", "group_a", "group_b"],
        )
        assert BONES.SELECTION_HAS_SHARED_BONE_COLLECTIONS in tokens

    def test_shared_colors(self) -> None:
        tokens = _bones(
            names=["A", "B", "C"],
            select=[1, 0, 0], lengths=[1.0, 1.0, 1.0],
            parent_indices=[-1, -1, -1], child_counts=[0, 0, 0],
            colors=["DEFAULT", "DEFAULT", "THEME01"],
        )
        assert BONES.SELECTION_HAS_SHARED_COLORS in tokens

    def test_shared_shapes(self) -> None:
        tokens = _bones(
            names=["A", "B", "C"],
            select=[1, 0, 0], lengths=[1.0, 1.0, 1.0],
            parent_indices=[-1, -1, -1], child_counts=[0, 0, 0],
            shapes=["sphere", "sphere", "cube"],
        )
        assert BONES.SELECTION_HAS_SHARED_SHAPES in tokens

    def test_pose_armature_same_as_edit(self) -> None:
        # The pose analyzer runs the same bone analysis, and only adds tokens
        # for the active bone's rotation and scale, which are unchanged here.
        kwargs: dict[str, Any] = dict(
            names=["arm.l", "arm.r"],
            select=[1, 0], lengths=[1.0, 1.0],
            parent_indices=[-1, -1], child_counts=[0, 0],
        )
        edit_tokens = _bones(**kwargs, pose=False)
        pose_tokens = _bones(**kwargs, pose=True)
        assert edit_tokens == pose_tokens

    def test_all_bones_selected(self) -> None:
        tokens = _bones(
            names=["A", "B", "C"],
            select=[1, 1, 1], lengths=[1.0, 1.0, 1.0],
            parent_indices=[-1, -1, -1], child_counts=[0, 0, 0],
        )
        assert SELECTION.ALL in tokens
        assert SELECTION.SUBSET not in tokens

    def test_subset_bones_selected(self) -> None:
        tokens = _bones(
            names=["A", "B", "C"],
            select=[1, 0, 0], lengths=[1.0, 1.0, 1.0],
            parent_indices=[-1, -1, -1], child_counts=[0, 0, 0],
        )
        assert SELECTION.SUBSET in tokens
        assert SELECTION.ALL not in tokens

    def test_no_selection_no_all_or_subset(self) -> None:
        tokens = _bones(
            names=["A", "B"],
            select=[0, 0], lengths=[1.0, 1.0],
            parent_indices=[-1, -1], child_counts=[0, 0],
        )
        assert SELECTION.ALL not in tokens
        assert SELECTION.SUBSET not in tokens

    def test_single_bone_selected_is_all(self) -> None:
        tokens = _bones(
            names=["Spine"],
            select=[1], lengths=[1.0],
            parent_indices=[-1], child_counts=[0],
        )
        assert SELECTION.ALL in tokens
        assert SELECTION.SUBSET not in tokens

    def test_pose_target_has_scale(self) -> None:
        tokens = _bones(
            names=["Bone"], select=[1], lengths=[1.0],
            parent_indices=[-1], child_counts=[0],
            pose=True, active_scale_x=2.0,
        )
        assert BONES.POSE_TARGET_HAS_SCALE in tokens

    def test_pose_target_no_scale(self) -> None:
        tokens = _bones(
            names=["Bone"], select=[1], lengths=[1.0],
            parent_indices=[-1], child_counts=[0],
            pose=True,
        )
        assert BONES.POSE_TARGET_HAS_SCALE not in tokens

    def test_pose_target_has_rotation_euler(self) -> None:
        tokens = _bones(
            names=["Bone"], select=[1], lengths=[1.0],
            parent_indices=[-1], child_counts=[0],
            pose=True, active_rotation_x=0.5,
        )
        assert BONES.POSE_TARGET_HAS_ROTATION in tokens

    def test_pose_target_has_rotation_quaternion(self) -> None:
        tokens = _bones(
            names=["Bone"], select=[1], lengths=[1.0],
            parent_indices=[-1], child_counts=[0],
            pose=True, active_rotation_mode="QUATERNION",
            active_rotation_w=0.707, active_rotation_x=0.707,
        )
        assert BONES.POSE_TARGET_HAS_ROTATION in tokens

    def test_pose_target_no_rotation(self) -> None:
        tokens = _bones(
            names=["Bone"], select=[1], lengths=[1.0],
            parent_indices=[-1], child_counts=[0],
            pose=True, active_rotation_mode="QUATERNION",
            active_rotation_w=1.0,
        )
        assert BONES.POSE_TARGET_HAS_ROTATION not in tokens
