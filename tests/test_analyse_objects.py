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

from numpy.typing import NDArray

from .predict_shared import ObjectAnalyser, HIERARCHY, OBJECTS, SCENE, SELECTION


# Each active object, the other object in the scene, and whether Select Mirror selects the other object, as
# measured in Blender 4.5.0 and 5.3.0. `test_blender.py` checks this table against `object.select_mirror`.
MIRROR_NAMES: list[tuple[str, str | None, bool]] = [
    ("Arm.L", "Arm.R", True),
    ("Arm.R", "Arm.L", True),
    ("arm.l", "arm.r", True),
    ("Arm_L", "Arm_R", True),
    ("Arm-L", "Arm-R", True),
    ("Arm L", "Arm R", True),
    ("L.Arm", "R.Arm", True),
    ("r_arm", "l_arm", True),
    ("L-Arm", "R-Arm", True),
    ("L Arm", "R Arm", True),
    ("LeftArm", "RightArm", True),
    ("ArmLeft", "ArmRight", True),
    ("arm_left", "arm_right", True),
    ("ARM_LEFT", "ARM_RIGHT", True),
    ("rightArm", "leftArm", True),
    ("RIGHT_ARM", "LEFT_ARM", True),
    ("Bright", "Bleft", True),
    ("UpperLeftArm", "UpperRightArm", False),
    ("Arm.L.001", "Arm.R", True),
    ("Arm.L.001", "Arm.R.001", False),
    ("Arm.L", "Arm.R.001", False),
    ("Arm.L", "Arm.r", False),
    ("Arm.L", "Arm.L.001", False),
    ("LR", "RL", False),
    ("Arm.X", "Arm.Y", False),
    ("Arm_l2", "Arm_r2", False),
    ("ArmL", "ArmR", False),
    ("Arm.L", None, False),
]


def _objects(
    names: list[str] | None = None,
    types: list[str] | None = None,
    flags: NDArray[np.int32] | None = None,
    object_dimensions_x: NDArray[np.float32] | None = None,
    object_dimensions_y: NDArray[np.float32] | None = None,
    object_dimensions_z: NDArray[np.float32] | None = None,
    objects_have_materials: NDArray[np.int32] | None = None,
    objects_have_modifiers: NDArray[np.int32] | None = None,
    has_active_camera: bool = False,
    active_index: int = -1,
    light_type: str = "",
    has_materials: bool = False,
    data_users: int = 1,
    dimension_x: float = 0.0,
    dimension_y: float = 0.0,
    dimension_z: float = 0.0,
    children: int = 0,
    children_have_children: bool = False,
    has_parent: bool = False,
    parent_has_parent: bool = False,
    sibling_count: int = 0,
    location_x: float = 0.0,
    location_y: float = 0.0,
    location_z: float = 0.0,
    rotation_mode: str = "XYZ",
    rotation_w: float = 0.0,
    rotation_x: float = 0.0,
    rotation_y: float = 0.0,
    rotation_z: float = 0.0,
    scale_x: float = 1.0,
    scale_y: float = 1.0,
    scale_z: float = 1.0,
    in_collection: bool = False,
    constraint_keys: list[str] | None = None,
    modifier_keys: list[str] | None = None,
) -> set[str]:
    names = names or []
    types = types or []
    count = len(names)
    flags = flags if flags is not None else np.zeros(count, dtype=np.int32)
    object_dimensions_x = object_dimensions_x if object_dimensions_x is not None else np.zeros(count, dtype=np.float32)
    object_dimensions_y = object_dimensions_y if object_dimensions_y is not None else np.zeros(count, dtype=np.float32)
    object_dimensions_z = object_dimensions_z if object_dimensions_z is not None else np.zeros(count, dtype=np.float32)
    objects_have_materials = (
        objects_have_materials if objects_have_materials is not None else np.zeros(count, dtype=np.int32)
    )
    objects_have_modifiers = (
        objects_have_modifiers if objects_have_modifiers is not None else np.zeros(count, dtype=np.int32)
    )

    analyser = ObjectAnalyser()
    analyser.set_objects(
        names, types, flags, object_dimensions_x, object_dimensions_y, object_dimensions_z, objects_have_materials,
        objects_have_modifiers,
    )
    analyser.set_scene(has_active_camera)
    analyser.set_active_index(active_index)
    analyser.set_active_data(light_type, has_materials, data_users, dimension_x, dimension_y, dimension_z)
    analyser.set_active_hierarchy(children, children_have_children, has_parent, parent_has_parent, sibling_count)
    analyser.set_active_location(location_x, location_y, location_z)
    analyser.set_active_rotation(rotation_mode, rotation_w, rotation_x, rotation_y, rotation_z)
    analyser.set_active_scale(scale_x, scale_y, scale_z)
    analyser.set_active_collection(in_collection)
    analyser.set_active_constraints(constraint_keys or [])
    analyser.set_active_modifiers(modifier_keys or [])

    return set(analyser.analyse())


class TestAnalyseObjects:
    def test_empty_scene_returns_nothing(self) -> None:
        tokens = _objects()
        assert tokens == set()

    def test_no_selection(self) -> None:
        tokens = _objects(
            names=["Cube"], types=["MESH"],
            flags=np.array([0], dtype=np.int32),
        )
        assert SELECTION.NONE in tokens
        assert SELECTION.ANY not in tokens

    def test_single_selection(self) -> None:
        tokens = _objects(
            names=["Cube"], types=["MESH"],
            flags=np.array([1], dtype=np.int32),
            active_index=0,
        )
        assert SELECTION.ANY in tokens
        assert SELECTION.SINGLE in tokens
        assert SELECTION.MULTIPLE not in tokens
        assert SELECTION.PAIR not in tokens
        assert SELECTION.NONE not in tokens

    def test_multiple_selection(self) -> None:
        tokens = _objects(
            names=["A", "B"], types=["MESH", "MESH"],
            flags=np.array([1, 1], dtype=np.int32),
            active_index=0,
        )
        assert SELECTION.ANY in tokens
        assert SELECTION.MULTIPLE in tokens
        assert SELECTION.PAIR in tokens
        assert SELECTION.SINGLE not in tokens

    def test_three_selected_are_not_a_pair(self) -> None:
        tokens = _objects(
            names=["A", "B", "C"], types=["MESH", "MESH", "MESH"],
            flags=np.array([1, 1, 1], dtype=np.int32),
            active_index=0,
        )
        assert SELECTION.MULTIPLE in tokens
        assert SELECTION.PAIR not in tokens

    def test_active_type_tokens(self) -> None:
        type_map = {
            "MESH": OBJECTS.TARGET_IS_TYPE_MESH, "ARMATURE": OBJECTS.TARGET_IS_TYPE_ARMATURE,
            "CAMERA": OBJECTS.TARGET_IS_TYPE_CAMERA, "CURVE": OBJECTS.TARGET_IS_TYPE_CURVE,
            "CURVES": OBJECTS.TARGET_IS_TYPE_CURVES, "EMPTY": OBJECTS.TARGET_IS_TYPE_EMPTY,
            "FONT": OBJECTS.TARGET_IS_TYPE_FONT, "GREASEPENCIL": OBJECTS.TARGET_IS_TYPE_GREASEPENCIL,
            "LATTICE": OBJECTS.TARGET_IS_TYPE_LATTICE, "LIGHT": OBJECTS.TARGET_IS_TYPE_LIGHT,
            "LIGHT_PROBE": OBJECTS.TARGET_IS_TYPE_LIGHT_PROBE, "META": OBJECTS.TARGET_IS_TYPE_META,
            "POINTCLOUD": OBJECTS.TARGET_IS_TYPE_POINTCLOUD, "SPEAKER": OBJECTS.TARGET_IS_TYPE_SPEAKER,
            "SURFACE": OBJECTS.TARGET_IS_TYPE_SURFACE, "VOLUME": OBJECTS.TARGET_IS_TYPE_VOLUME,
        }
        for obj_type, expected_token in type_map.items():
            tokens = _objects(
                names=["Obj"], types=[obj_type],
                flags=np.array([1], dtype=np.int32),
                active_index=0,
            )
            assert expected_token in tokens, f"Missing {expected_token} for type {obj_type}"

    def test_light_subtypes(self) -> None:
        for light_type, expected in [
            ("AREA", OBJECTS.TARGET_IS_TYPE_LIGHT_AREA), ("POINT", OBJECTS.TARGET_IS_TYPE_LIGHT_POINT),
            ("SPOT", OBJECTS.TARGET_IS_TYPE_LIGHT_SPOT), ("SUN", OBJECTS.TARGET_IS_TYPE_LIGHT_SUN),
        ]:
            tokens = _objects(
                names=["Sun"], types=["LIGHT"],
                flags=np.array([1], dtype=np.int32),
                active_index=0, light_type=light_type,
            )
            assert OBJECTS.TARGET_IS_TYPE_LIGHT in tokens
            assert expected in tokens

    def test_has_materials(self) -> None:
        tokens = _objects(
            names=["Cube"], types=["MESH"],
            flags=np.array([1], dtype=np.int32),
            active_index=0, has_materials=True,
        )
        assert OBJECTS.TARGET_HAS_MATERIALS in tokens

    def test_no_materials(self) -> None:
        tokens = _objects(
            names=["Cube"], types=["MESH"],
            flags=np.array([1], dtype=np.int32),
            active_index=0, has_materials=False,
        )
        assert OBJECTS.TARGET_HAS_MATERIALS not in tokens

    def test_shared_data(self) -> None:
        tokens = _objects(
            names=["Cube"], types=["MESH"],
            flags=np.array([1], dtype=np.int32),
            active_index=0, data_users=2,
        )
        assert OBJECTS.TARGET_HAS_SHARED_DATA in tokens

    def test_single_user_no_shared_data(self) -> None:
        tokens = _objects(
            names=["Cube"], types=["MESH"],
            flags=np.array([1], dtype=np.int32),
            active_index=0, data_users=1,
        )
        assert OBJECTS.TARGET_HAS_SHARED_DATA not in tokens

    def test_has_dimensions_partial(self) -> None:
        # One dimension is zero, so the object has no volume.
        tokens = _objects(
            names=["Plane"], types=["MESH"],
            flags=np.array([1], dtype=np.int32),
            active_index=0, dimension_x=1.0, dimension_y=1.0, dimension_z=0.0,
        )
        assert OBJECTS.TARGET_HAS_DIMENSIONS in tokens
        assert OBJECTS.TARGET_HAS_VOLUME not in tokens

    def test_has_volume_all_dimensions_nonzero(self) -> None:
        tokens = _objects(
            names=["Cube"], types=["MESH"],
            flags=np.array([1], dtype=np.int32),
            active_index=0, dimension_x=1.0, dimension_y=1.0, dimension_z=1.0,
        )
        assert OBJECTS.TARGET_HAS_DIMENSIONS in tokens
        assert OBJECTS.TARGET_HAS_VOLUME in tokens

    @pytest.mark.parametrize(("active", "other", "mirrored"), MIRROR_NAMES)
    def test_mirror_affix_matches_select_mirror(self, active: str, other: str | None, mirrored: bool) -> None:
        names = [active] if other is None else [active, other]
        tokens = _objects(
            names=names, types=["EMPTY"] * len(names), flags=np.ones(len(names), dtype=np.int32), active_index=0,
        )
        assert (OBJECTS.TARGET_HAS_MIRROR_AFFIX in tokens) == mirrored

    # Select Mirror also selects `Cube` from `Cube.001`, because Blender drops the number
    # from every name it flips. Neither name has a side, so the token is not given.
    def test_no_mirror_affix_for_a_copy_without_a_side(self) -> None:
        tokens = _objects(
            names=["Cube.001", "Cube"], types=["MESH", "MESH"],
            flags=np.ones(2, dtype=np.int32),
            active_index=0,
        )
        assert OBJECTS.TARGET_HAS_MIRROR_AFFIX not in tokens

    def test_high_lod_affix(self) -> None:
        tokens = _objects(
            names=["mesh_high"], types=["MESH"],
            flags=np.array([1], dtype=np.int32),
            active_index=0,
        )
        assert OBJECTS.TARGET_HAS_HIGH_LOD_AFFIX in tokens

    def test_low_lod_affix(self) -> None:
        tokens = _objects(
            names=["mesh_low"], types=["MESH"],
            flags=np.array([1], dtype=np.int32),
            active_index=0,
        )
        assert OBJECTS.TARGET_HAS_LOW_LOD_AFFIX in tokens

    def test_scene_cameras(self) -> None:
        tokens = _objects(
            names=["Cam", "Cube"], types=["CAMERA", "MESH"],
            flags=np.array([0, 1], dtype=np.int32),
            active_index=1,
        )
        assert SCENE.HAS_CAMERAS in tokens

    def test_scene_active_camera(self) -> None:
        tokens = _objects(
            names=["Cam"], types=["CAMERA"],
            flags=np.array([0], dtype=np.int32),
            has_active_camera=True,
        )
        assert SCENE.HAS_ACTIVE_CAMERA in tokens

    def test_scene_lights(self) -> None:
        tokens = _objects(
            names=["Sun", "Cube"], types=["LIGHT", "MESH"],
            flags=np.array([0, 1], dtype=np.int32),
            active_index=1,
        )
        assert SCENE.HAS_LIGHTS in tokens

    def test_scene_lods_only_without_active_object(self) -> None:
        # The token is only given if there is no active object.
        tokens_no_active = _objects(
            names=["tank_high", "tank_low"], types=["MESH", "MESH"],
            flags=np.array([0, 0], dtype=np.int32),
            active_index=-1,
        )
        tokens_with_active = _objects(
            names=["tank_high", "tank_low"], types=["MESH", "MESH"],
            flags=np.array([1, 0], dtype=np.int32),
            active_index=0,
        )
        assert SCENE.HAS_HIGH_LOW_LODS in tokens_no_active
        assert SCENE.HAS_HIGH_LOW_LODS not in tokens_with_active

    def test_similar_names(self) -> None:
        # Stripping the numeric suffix from `Cube.001` leaves `Cube`.
        tokens = _objects(
            names=["Cube", "Cube.001"], types=["MESH", "MESH"],
            flags=np.array([1, 0], dtype=np.int32),
            active_index=0,
        )
        assert SCENE.HAS_SIMILAR_NAMES_TO_TARGET in tokens

    def test_similar_names_by_levenshtein(self) -> None:
        # Stripping the affixes leaves `ArmL` and `ArmR` unchanged,
        # and they are one edit apart, within the limit of three.
        tokens = _objects(
            names=["ArmL", "ArmR"], types=["MESH", "MESH"],
            flags=np.array([1, 0], dtype=np.int32),
            active_index=0,
        )
        assert SCENE.HAS_SIMILAR_NAMES_TO_TARGET in tokens

    def test_hierarchy_children(self) -> None:
        tokens = _objects(
            names=["Parent"], types=["MESH"],
            flags=np.array([1], dtype=np.int32),
            active_index=0, children=2,
        )
        assert HIERARCHY.TARGET_HAS_CHILDREN in tokens

    def test_hierarchy_descendants(self) -> None:
        tokens = _objects(
            names=["Root"], types=["MESH"],
            flags=np.array([1], dtype=np.int32),
            active_index=0, children=1, children_have_children=True,
        )
        assert HIERARCHY.TARGET_HAS_DESCENDANTS in tokens

    def test_hierarchy_parent(self) -> None:
        tokens = _objects(
            names=["Child"], types=["MESH"],
            flags=np.array([1], dtype=np.int32),
            active_index=0, has_parent=True,
        )
        assert HIERARCHY.TARGET_HAS_PARENT in tokens

    def test_hierarchy_siblings(self) -> None:
        # The sibling count includes the object itself.
        tokens = _objects(
            names=["Child"], types=["MESH"],
            flags=np.array([1], dtype=np.int32),
            active_index=0, has_parent=True, sibling_count=3,
        )
        assert HIERARCHY.TARGET_HAS_SIBLINGS in tokens

    def test_no_siblings_when_only_child(self) -> None:
        tokens = _objects(
            names=["Child"], types=["MESH"],
            flags=np.array([1], dtype=np.int32),
            active_index=0, has_parent=True, sibling_count=1,
        )
        assert HIERARCHY.TARGET_HAS_SIBLINGS not in tokens

    def test_hierarchy_ancestors_and_root(self) -> None:
        tokens = _objects(
            names=["GrandChild"], types=["MESH"],
            flags=np.array([1], dtype=np.int32),
            active_index=0, has_parent=True, parent_has_parent=True,
        )
        assert HIERARCHY.TARGET_HAS_ANCESTORS in tokens
        assert HIERARCHY.TARGET_HAS_ROOT in tokens

    def test_hierarchy_family(self) -> None:
        # An object has a family if it has siblings, ancestors, grandchildren, or both a parent and children.
        tokens = _objects(
            names=["Mid"], types=["MESH"],
            flags=np.array([1], dtype=np.int32),
            active_index=0,
            has_parent=True, sibling_count=2,
        )
        assert HIERARCHY.TARGET_HAS_FAMILY in tokens

    def test_hierarchy_not_emitted_when_no_selection(self) -> None:
        tokens = _objects(
            names=["Parent"], types=["MESH"],
            flags=np.array([0], dtype=np.int32),
            active_index=0, children=2, has_parent=True,
        )
        assert HIERARCHY.TARGET_HAS_CHILDREN not in tokens
        assert HIERARCHY.TARGET_HAS_PARENT not in tokens

    def test_all_selected_single_object(self) -> None:
        tokens = _objects(
            names=["Cube"], types=["MESH"],
            flags=np.array([1], dtype=np.int32),
            active_index=0,
        )
        assert SELECTION.ALL in tokens
        assert SELECTION.SUBSET not in tokens

    def test_all_selected_multiple_objects(self) -> None:
        tokens = _objects(
            names=["A", "B", "C"], types=["MESH", "MESH", "MESH"],
            flags=np.array([1, 1, 1], dtype=np.int32),
            active_index=0,
        )
        assert SELECTION.ALL in tokens
        assert SELECTION.SUBSET not in tokens

    def test_subset_selected(self) -> None:
        tokens = _objects(
            names=["A", "B"], types=["MESH", "MESH"],
            flags=np.array([1, 0], dtype=np.int32),
            active_index=0,
        )
        assert SELECTION.SUBSET in tokens
        assert SELECTION.ALL not in tokens

    def test_has_translation(self) -> None:
        tokens = _objects(
            names=["Cube"], types=["MESH"],
            flags=np.array([1], dtype=np.int32),
            active_index=0, location_x=1.0,
        )
        assert OBJECTS.TARGET_HAS_TRANSLATION in tokens

    def test_no_translation_at_origin(self) -> None:
        tokens = _objects(
            names=["Cube"], types=["MESH"],
            flags=np.array([1], dtype=np.int32),
            active_index=0,
        )
        assert OBJECTS.TARGET_HAS_TRANSLATION not in tokens

    def test_has_rotation_euler(self) -> None:
        tokens = _objects(
            names=["Cube"], types=["MESH"],
            flags=np.array([1], dtype=np.int32),
            active_index=0, rotation_mode="XYZ", rotation_x=0.5,
        )
        assert OBJECTS.TARGET_HAS_ROTATION in tokens

    def test_no_rotation_euler_identity(self) -> None:
        tokens = _objects(
            names=["Cube"], types=["MESH"],
            flags=np.array([1], dtype=np.int32),
            active_index=0, rotation_mode="XYZ",
        )
        assert OBJECTS.TARGET_HAS_ROTATION not in tokens

    def test_has_rotation_quaternion(self) -> None:
        tokens = _objects(
            names=["Cube"], types=["MESH"],
            flags=np.array([1], dtype=np.int32),
            active_index=0, rotation_mode="QUATERNION", rotation_w=0.707, rotation_x=0.707,
        )
        assert OBJECTS.TARGET_HAS_ROTATION in tokens

    def test_no_rotation_quaternion_identity(self) -> None:
        tokens = _objects(
            names=["Cube"], types=["MESH"],
            flags=np.array([1], dtype=np.int32),
            active_index=0, rotation_mode="QUATERNION", rotation_w=1.0,
        )
        assert OBJECTS.TARGET_HAS_ROTATION not in tokens

    def test_has_rotation_axis_angle(self) -> None:
        tokens = _objects(
            names=["Cube"], types=["MESH"],
            flags=np.array([1], dtype=np.int32),
            active_index=0, rotation_mode="AXIS_ANGLE", rotation_w=1.0, rotation_z=1.0,
        )
        assert OBJECTS.TARGET_HAS_ROTATION in tokens

    def test_no_rotation_axis_angle_zero_angle(self) -> None:
        tokens = _objects(
            names=["Cube"], types=["MESH"],
            flags=np.array([1], dtype=np.int32),
            active_index=0, rotation_mode="AXIS_ANGLE", rotation_w=0.0, rotation_z=1.0,
        )
        assert OBJECTS.TARGET_HAS_ROTATION not in tokens

    def test_has_scale(self) -> None:
        tokens = _objects(
            names=["Cube"], types=["MESH"],
            flags=np.array([1], dtype=np.int32),
            active_index=0, scale_x=2.0,
        )
        assert OBJECTS.TARGET_HAS_SCALE in tokens

    def test_no_scale_at_unit(self) -> None:
        tokens = _objects(
            names=["Cube"], types=["MESH"],
            flags=np.array([1], dtype=np.int32),
            active_index=0,
        )
        assert OBJECTS.TARGET_HAS_SCALE not in tokens

    def test_scale_non_uniform(self) -> None:
        tokens = _objects(
            names=["Cube"], types=["MESH"],
            flags=np.array([1], dtype=np.int32),
            active_index=0, scale_x=1.0, scale_y=0.5, scale_z=1.0,
        )
        assert OBJECTS.TARGET_HAS_SCALE in tokens

    def test_no_selection_no_all_or_subset(self) -> None:
        tokens = _objects(
            names=["A", "B"], types=["MESH", "MESH"],
            flags=np.array([0, 0], dtype=np.int32),
        )
        assert SELECTION.ALL not in tokens
        assert SELECTION.SUBSET not in tokens

    def test_scene_obj_has_dimensions_from_other_object(self) -> None:
        tokens = _objects(
            names=["A", "B"], types=["MESH", "MESH"],
            flags=np.array([1, 0], dtype=np.int32),
            object_dimensions_x=np.array([0.0, 2.0], dtype=np.float32),
            active_index=0,
        )
        assert SCENE.HAS_OBJECT_DIMENSIONS in tokens
        assert SCENE.HAS_OBJECT_VOLUMES not in tokens

    def test_scene_obj_has_vols_from_other_object(self) -> None:
        tokens = _objects(
            names=["A", "B"], types=["MESH", "MESH"],
            flags=np.array([1, 0], dtype=np.int32),
            object_dimensions_x=np.array([0.0, 1.0], dtype=np.float32),
            object_dimensions_y=np.array([0.0, 1.0], dtype=np.float32),
            object_dimensions_z=np.array([0.0, 1.0], dtype=np.float32),
            active_index=0,
        )
        assert SCENE.HAS_OBJECT_DIMENSIONS in tokens
        assert SCENE.HAS_OBJECT_VOLUMES in tokens

    def test_scene_obj_dimensions_not_emitted_for_active_object(self) -> None:
        tokens = _objects(
            names=["OnlyObj"], types=["MESH"],
            flags=np.array([1], dtype=np.int32),
            object_dimensions_x=np.array([5.0], dtype=np.float32),
            object_dimensions_y=np.array([5.0], dtype=np.float32),
            object_dimensions_z=np.array([5.0], dtype=np.float32),
            active_index=0,
        )
        assert SCENE.HAS_OBJECT_DIMENSIONS not in tokens
        assert SCENE.HAS_OBJECT_VOLUMES not in tokens

    def test_scene_obj_has_materials_from_other_object(self) -> None:
        tokens = _objects(
            names=["A", "B"], types=["MESH", "MESH"],
            flags=np.array([1, 0], dtype=np.int32),
            objects_have_materials=np.array([0, 1], dtype=np.int32),
            active_index=0,
        )
        assert SCENE.HAS_OBJECT_MATERIALS in tokens

    def test_scene_obj_has_materials_not_emitted_for_active_object(self) -> None:
        tokens = _objects(
            names=["OnlyObj"], types=["MESH"],
            flags=np.array([1], dtype=np.int32),
            objects_have_materials=np.array([1], dtype=np.int32),
            active_index=0, has_materials=True,
        )
        assert SCENE.HAS_OBJECT_MATERIALS not in tokens

    def test_object_count_empty_scene(self) -> None:
        tokens = _objects()
        assert OBJECTS.HAS_SINGLE_OBJECT not in tokens
        assert OBJECTS.HAS_MULTIPLE_OBJECTS not in tokens

    def test_object_count_single(self) -> None:
        tokens = _objects(
            names=["Cube"], types=["MESH"],
            flags=np.array([1], dtype=np.int32),
            active_index=0,
        )
        assert OBJECTS.HAS_SINGLE_OBJECT in tokens
        assert OBJECTS.HAS_MULTIPLE_OBJECTS not in tokens

    def test_object_count_multi(self) -> None:
        tokens = _objects(
            names=["A", "B", "C"], types=["MESH", "MESH", "MESH"],
            flags=np.array([1, 0, 0], dtype=np.int32),
            active_index=0,
        )
        assert OBJECTS.HAS_MULTIPLE_OBJECTS in tokens
        assert OBJECTS.HAS_SINGLE_OBJECT not in tokens

    def test_object_count_two(self) -> None:
        tokens = _objects(
            names=["A", "B"], types=["MESH", "MESH"],
            flags=np.array([1, 1], dtype=np.int32),
            active_index=0,
        )
        assert OBJECTS.HAS_MULTIPLE_OBJECTS in tokens
        assert OBJECTS.HAS_SINGLE_OBJECT not in tokens

    def test_selection_has_modifiers(self) -> None:
        tokens = _objects(
            names=["Cube"], types=["MESH"],
            flags=np.array([1], dtype=np.int32),
            objects_have_modifiers=np.array([1], dtype=np.int32),
            active_index=0,
        )
        assert OBJECTS.SELECTION_HAS_MODIFIERS in tokens

    def test_selection_has_no_modifiers(self) -> None:
        tokens = _objects(
            names=["Cube"], types=["MESH"],
            flags=np.array([1], dtype=np.int32),
            objects_have_modifiers=np.array([0], dtype=np.int32),
            active_index=0,
        )
        assert OBJECTS.SELECTION_HAS_MODIFIERS not in tokens

    def test_unselected_object_with_modifiers_not_emitted(self) -> None:
        tokens = _objects(
            names=["A", "B"], types=["MESH", "MESH"],
            flags=np.array([1, 0], dtype=np.int32),
            objects_have_modifiers=np.array([0, 1], dtype=np.int32),
            active_index=0,
        )
        assert OBJECTS.SELECTION_HAS_MODIFIERS not in tokens

    def test_active_in_collection(self) -> None:
        tokens = _objects(
            names=["Cube"], types=["MESH"],
            flags=np.array([1], dtype=np.int32),
            active_index=0, in_collection=True,
        )
        assert OBJECTS.TARGET_IN_COLLECTION in tokens

    def test_active_not_in_collection(self) -> None:
        tokens = _objects(
            names=["Cube"], types=["MESH"],
            flags=np.array([1], dtype=np.int32),
            active_index=0, in_collection=False,
        )
        assert OBJECTS.TARGET_IN_COLLECTION not in tokens


class TestModifierObjectTokens:
    def test_modifier_key_emits_token(self) -> None:
        tokens = _objects(
            names=["Cube"], types=["MESH"],
            flags=np.array([1], dtype=np.int32),
            active_index=0,
            modifier_keys=["BOOLEAN_OBJECT"],
        )
        assert OBJECTS.TARGET_HAS_MOD_BOOLEAN_OBJECT in tokens

    def test_no_modifier_key_no_token(self) -> None:
        tokens = _objects(
            names=["Cube"], types=["MESH"],
            flags=np.array([1], dtype=np.int32),
            active_index=0,
        )
        assert OBJECTS.TARGET_HAS_MOD_BOOLEAN_OBJECT not in tokens

    def test_multiple_modifier_keys(self) -> None:
        tokens = _objects(
            names=["Cube"], types=["MESH"],
            flags=np.array([1], dtype=np.int32),
            active_index=0,
            modifier_keys=["BOOLEAN_OBJECT", "MIRROR_OBJECT", "LATTICE_OBJECT"],
        )
        assert OBJECTS.TARGET_HAS_MOD_BOOLEAN_OBJECT in tokens
        assert OBJECTS.TARGET_HAS_MOD_MIRROR_OBJECT in tokens
        assert OBJECTS.TARGET_HAS_MOD_LATTICE_OBJECT in tokens

    def test_all_modifier_keys_emit_tokens(self) -> None:
        all_keys = [
            ("ARRAY_OFFSET_OBJECT",   OBJECTS.TARGET_HAS_MOD_ARRAY_OFFSET_OBJECT),
            ("BOOLEAN_OBJECT",        OBJECTS.TARGET_HAS_MOD_BOOLEAN_OBJECT),
            ("CAST_OBJECT",           OBJECTS.TARGET_HAS_MOD_CAST_OBJECT),
            ("CURVE_OBJECT",          OBJECTS.TARGET_HAS_MOD_CURVE_OBJECT),
            ("HOOK_OBJECT",           OBJECTS.TARGET_HAS_MOD_HOOK_OBJECT),
            ("LATTICE_OBJECT",        OBJECTS.TARGET_HAS_MOD_LATTICE_OBJECT),
            ("MESH_DEFORM_OBJECT",    OBJECTS.TARGET_HAS_MOD_MESH_DEFORM_OBJECT),
            ("MIRROR_OBJECT",         OBJECTS.TARGET_HAS_MOD_MIRROR_OBJECT),
            ("NORMAL_EDIT_TARGET",    OBJECTS.TARGET_HAS_MOD_NORMAL_EDIT_TARGET),
            ("SCREW_AXIS_OBJECT",     OBJECTS.TARGET_HAS_MOD_SCREW_AXIS_OBJECT),
            ("SHRINKWRAP_TARGET",     OBJECTS.TARGET_HAS_MOD_SHRINKWRAP_TARGET),
            ("SIMPLE_DEFORM_ORIGIN",  OBJECTS.TARGET_HAS_MOD_SIMPLE_DEFORM_ORIGIN),
            ("SURFACE_DEFORM_TARGET", OBJECTS.TARGET_HAS_MOD_SURFACE_DEFORM_TARGET),
            ("VOLUME_TO_MESH_OBJECT", OBJECTS.TARGET_HAS_MOD_VOLUME_TO_MESH_OBJECT),
            ("WARP_FROM_OBJECT",      OBJECTS.TARGET_HAS_MOD_WARP_FROM_OBJECT),
            ("WARP_TO_OBJECT",        OBJECTS.TARGET_HAS_MOD_WARP_TO_OBJECT),
            ("WAVE_START_OBJECT",     OBJECTS.TARGET_HAS_MOD_WAVE_START_OBJECT),
        ]
        for key, expected_token in all_keys:
            tokens = _objects(
                names=["Cube"], types=["MESH"],
                flags=np.array([1], dtype=np.int32),
                active_index=0,
                modifier_keys=[key],
            )
            assert expected_token in tokens, f"Missing {expected_token} for key {key}"

    def test_modifier_tokens_not_emitted_without_active_object(self) -> None:
        tokens = _objects(
            names=["Cube"], types=["MESH"],
            flags=np.array([0], dtype=np.int32),
            active_index=-1,
            modifier_keys=["BOOLEAN_OBJECT"],
        )
        assert OBJECTS.TARGET_HAS_MOD_BOOLEAN_OBJECT not in tokens
