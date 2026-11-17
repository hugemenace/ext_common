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

from typing import Any
from types import SimpleNamespace

from .. import polling


class FakeOperator:
    messages: list[str] = []

    @classmethod
    def poll_message_set(cls, message: str) -> None:
        cls.messages.append(message)


# The checks only read attributes, so plain namespaces are used in place of Blender's types.
OPERATOR: Any = FakeOperator


def make_object(object_type: str = "MESH", **fields: Any) -> Any:
    defaults: dict[str, Any] = {"data": object(), "modifiers": [], "parent": None, "children": []}

    return SimpleNamespace(type=object_type, **{**defaults, **fields})


def make_tool_settings(**fields: Any) -> Any:
    defaults: dict[str, Any] = {
        "mesh_select_mode": (True, False, False),
        "use_uv_select_sync": False,
        "uv_select_mode": "VERTEX",
    }

    return SimpleNamespace(**{**defaults, **fields})


def make_context(**fields: Any) -> Any:
    defaults: dict[str, Any] = {
        "mode": "OBJECT",
        "area": None,
        "region": None,
        "space_data": None,
        "tool_settings": make_tool_settings(),
        "selected_objects": [],
        "objects_in_mode": [],
        "active_object": None,
        "object": None,
    }

    return SimpleNamespace(**{**defaults, **fields})


def selecting(*objects: Any, active: Any = None, mode: str = "OBJECT") -> Any:
    return make_context(selected_objects=list(objects), active_object=active, mode=mode)


@pytest.fixture(autouse=True)
def messages() -> list[str]:
    FakeOperator.messages = []

    return FakeOperator.messages


def test_poll_with_message_reports_the_first_failing_check(messages: list[str]) -> None:
    checks: tuple[polling.Check, ...] = (
        (polling.ctx_is_object_mode, "object mode"),
        ((polling.ctx_has_exactly_selected, 2), "two objects"),
        (polling.ctx_has_no_objects_selected, "nothing selected"),
    )

    assert not polling.poll_with_message(OPERATOR, selecting(make_object()), *checks)
    assert messages == ["two objects"]


def test_poll_with_message_builds_a_callable_message_from_the_context(messages: list[str]) -> None:
    checks: tuple[polling.Check, ...] = (
        (polling.ctx_is_object_mode, "object mode"),
        (polling.ctx_has_no_objects_selected, lambda context: f"{len(context.selected_objects)} selected"),
    )

    assert not polling.poll_with_message(OPERATOR, selecting(make_object(), make_object()), *checks)
    assert messages == ["2 selected"]


def test_poll_with_message_passes_when_every_check_does(messages: list[str]) -> None:
    cube = make_object()

    assert polling.poll_with_message(OPERATOR, selecting(cube, active=cube), *polling.SELECTED_MESHES)
    assert messages == []


@pytest.mark.parametrize(("context", "message"), [
    (selecting(make_object(), mode="EDIT_MESH"), "Only available in object mode"),
    (selecting(), "Select at least one object"),
    (selecting(make_object("CURVE")), "All selected objects must be meshes"),
    (selecting(make_object(), active=make_object()), "The active object must be selected"),
])
def test_selected_meshes_explains_what_is_missing(messages: list[str], context: Any, message: str) -> None:
    assert not polling.poll_with_message(OPERATOR, context, *polling.SELECTED_MESHES)
    assert messages == [message]


def test_modifier_stack_needs_a_selected_object_with_modifiers(messages: list[str]) -> None:
    plain, modified = make_object(), make_object(modifiers=["Bevel"])

    assert not polling.poll_with_message(OPERATOR, selecting(plain), *polling.MODIFIER_STACK)
    assert polling.poll_with_message(OPERATOR, selecting(plain, modified), *polling.MODIFIER_STACK)
    assert messages == ["The selected objects have no modifiers"]


def test_selection_counts() -> None:
    context = selecting(make_object(), make_object())

    assert polling.ctx_has_at_least_selected(context, 2)
    assert not polling.ctx_has_at_least_selected(context, 3)
    assert polling.ctx_has_at_most_selected(context, 2)
    assert not polling.ctx_has_at_most_selected(context)
    assert polling.ctx_has_exactly_selected(context, 2)
    assert not polling.ctx_has_no_objects_selected(context)
    assert polling.ctx_has_no_objects_selected(selecting())


def test_strict_single_selection_needs_the_active_object_selected() -> None:
    cube = make_object()

    assert polling.ctx_has_strict_single_selected_object(selecting(cube, active=cube))
    assert not polling.ctx_has_strict_single_selected_object(selecting(cube, active=make_object()))
    assert not polling.ctx_has_strict_single_selected_object(selecting(cube, make_object(), active=cube))


def test_target_object_is_the_edit_object_in_edit_mode() -> None:
    edited = make_object()
    context = make_context(mode="EDIT_MESH", object=edited)

    assert polling.ctx_has_target_object(context, "MESH")
    assert not polling.ctx_has_target_object(context, "CURVE")


def test_target_object_is_the_selected_active_object_elsewhere() -> None:
    cube = make_object()

    assert polling.ctx_has_target_object(selecting(cube, active=cube))
    assert not polling.ctx_has_target_object(selecting(active=cube))


def test_active_object_checks_handle_no_active_object() -> None:
    context = selecting(make_object())

    assert not polling.ctx_active_object_has_hierarchy(context)
    assert not polling.ctx_active_object_has_dimensions(context)
    assert not polling.ctx_active_object_of_type(context)
    assert polling.ctx_active_object_has_hierarchy(selecting(active=make_object(parent=make_object())))


@pytest.mark.parametrize(("select_mode", "vertex", "edge", "face"), [
    ((True, True, True), True, False, False),
    ((False, True, True), False, True, False),
    ((False, False, True), False, False, True),
])
def test_mesh_select_mode_reports_the_lowest_element(
    select_mode: tuple[bool, bool, bool], vertex: bool, edge: bool, face: bool
) -> None:
    context = make_context(mode="EDIT_MESH", tool_settings=make_tool_settings(mesh_select_mode=select_mode))

    assert polling.ctx_is_edit_mesh_vertex_mode(context) == vertex
    assert polling.ctx_is_edit_mesh_edge_mode(context) == edge
    assert polling.ctx_is_edit_mesh_face_mode(context) == face


def test_mode_checks_are_false_without_tool_settings() -> None:
    context = make_context(tool_settings=None)

    assert not polling.ctx_is_edit_mesh_vertex_mode(context)
    assert polling.get_uv_select_mode(context) is None


def test_outside_sculpt_mode_fails_only_in_sculpt_mode(messages: list[str]) -> None:
    for mode in ("OBJECT", "EDIT_MESH", "PAINT_WEIGHT"):
        assert polling.poll_with_message(OPERATOR, make_context(mode=mode), *polling.OUTSIDE_SCULPT_MODE), mode

    assert not polling.poll_with_message(OPERATOR, make_context(mode="SCULPT"), *polling.OUTSIDE_SCULPT_MODE)
    assert messages == ["Not available in sculpt mode"]


def test_get_mode_tells_uv_editing_from_edit_mesh() -> None:
    uv_editor = SimpleNamespace(type="IMAGE_EDITOR", mode="UV")
    image_editor = SimpleNamespace(type="IMAGE_EDITOR", mode="VIEW")

    assert polling.get_mode(make_context(mode="EDIT_MESH", space_data=uv_editor)) == "EDIT_UV"
    assert polling.get_mode(make_context(mode="EDIT_MESH", space_data=image_editor)) == "EDIT_MESH"
    assert polling.get_mode(make_context(mode="OBJECT", space_data=uv_editor)) == "OBJECT"
    assert polling.ctx_is_edit_uv_mode(make_context(mode="EDIT_MESH", space_data=uv_editor))


@pytest.mark.parametrize(("settings", "expected"), [
    ({"uv_select_mode": "EDGE"}, "EDGE"),
    ({"uv_select_mode": "ISLAND"}, "ISLAND"),
    ({"use_uv_select_sync": True, "mesh_select_mode": (False, True, False)}, "EDGE"),
    ({"use_uv_select_sync": True, "mesh_select_mode": (False, False, True)}, "FACE"),
    ({"use_uv_select_sync": True, "use_uv_select_island": True}, "ISLAND"),
])
def test_get_uv_select_mode(settings: dict[str, Any], expected: str) -> None:
    context = make_context(tool_settings=make_tool_settings(**settings))

    assert polling.get_uv_select_mode(context) == expected


@pytest.mark.parametrize("flags, expected", [
    ((True, False, False), "VERTEX"),
    ((False, True, False), "EDGE"),
    ((False, False, True), "FACE"),
    ((False, True, True), "EDGE"),
    ((True, True, True), "VERTEX"),
])
def test_get_mesh_select_mode_gives_the_first_active_mode(flags: tuple[bool, bool, bool], expected: str) -> None:
    context = make_context(tool_settings=make_tool_settings(mesh_select_mode=flags))

    assert polling.get_mesh_select_mode(context) == expected


@pytest.mark.parametrize(("idname", "settings", "expected"), [
    ("mesh.select_similar", {"mesh_select_mode": (False, True, True)}, polling.MESH_SELECT_SIMILAR_TYPES["EDGE"]),
    ("uv.select_similar", {"uv_select_mode": "FACE"}, polling.UV_SELECT_SIMILAR_TYPES["FACE"]),
    ("uv.select_similar", {"use_uv_select_sync": True}, polling.UV_SELECT_SIMILAR_TYPES["VERTEX"]),
    ("uv.select_similar", {"use_uv_select_island": True}, polling.UV_SELECT_SIMILAR_TYPES["ISLAND"]),
    ("object.select_similar", {}, None),
])
def test_select_similar_types_follow_the_select_mode(
    idname: str, settings: dict[str, Any], expected: frozenset[str] | None,
) -> None:
    context = make_context(tool_settings=make_tool_settings(**settings))

    assert polling.select_similar_types(context, idname) == expected


def test_select_similar_types_are_empty_without_tool_settings() -> None:
    assert polling.select_similar_types(make_context(tool_settings=None), "uv.select_similar") == frozenset()


def test_object_accessors_return_each_context_member() -> None:
    active, edited, current = make_object(), make_object(), make_object()
    context = make_context(active_object=active, edit_object=edited, object=current)

    assert polling.ctx_active_object(context) is active
    assert polling.ctx_edit_object(context) is edited
    assert polling.ctx_object(context) is current


def test_other_selected_object_is_the_one_not_active() -> None:
    active, other = make_object(), make_object()

    assert polling.ctx_other_selected_object(selecting(active, other, active=active)) is other


def test_any_selected_of_type_needs_only_one_match(messages: list[str]) -> None:
    mixed = selecting(make_object("LIGHT"), make_object())

    assert polling.ctx_any_selected_of_type(mixed)
    assert not polling.ctx_any_selected_of_type(selecting(make_object("LIGHT")))
    assert not polling.ctx_any_selected_of_type(make_context(selected_objects=None))
    assert polling.poll_with_message(OPERATOR, mixed, *polling.ANY_SELECTED_MESH)
    assert not polling.poll_with_message(OPERATOR, selecting(make_object("CURVE")), *polling.ANY_SELECTED_MESH)
    assert messages == ["Select at least one mesh"]


def test_armature_bones_need_armature_edit_mode_or_pose_mode(messages: list[str]) -> None:
    rig = make_object("ARMATURE")

    assert polling.poll_with_message(OPERATOR, selecting(active=rig, mode="POSE"), *polling.ARMATURE_BONES)
    assert polling.poll_with_message(OPERATOR, selecting(active=rig, mode="EDIT_ARMATURE"), *polling.ARMATURE_BONES)
    assert not polling.poll_with_message(OPERATOR, selecting(active=rig, mode="EDIT_MESH"), *polling.ARMATURE_BONES)
    assert not polling.poll_with_message(OPERATOR, selecting(mode="POSE"), *polling.ARMATURE_BONES)
    assert messages == [
        "Only available in armature edit mode or pose mode",
        "Open an armature in edit mode or pose mode",
    ]


def test_active_object_is_needed_only_outside_object_mode() -> None:
    assert polling.ctx_has_active_object_outside_object_mode(selecting())
    assert not polling.ctx_has_active_object_outside_object_mode(selecting(mode="EDIT_MESH"))
    assert polling.ctx_has_active_object_outside_object_mode(selecting(active=make_object(), mode="EDIT_MESH"))


@pytest.mark.parametrize(("select_mode", "message"), [
    ((True, False, False), "Only available in edge select mode"),
    ((False, True, False), None),
])
def test_active_edit_mesh_edges_needs_edge_select_mode(
    messages: list[str], select_mode: tuple[bool, bool, bool], message: str | None
) -> None:
    context = make_context(
        mode="EDIT_MESH", object=make_object(), tool_settings=make_tool_settings(mesh_select_mode=select_mode)
    )

    assert polling.poll_with_message(OPERATOR, context, *polling.ACTIVE_EDIT_MESH_EDGES) == (message is None)
    assert messages == ([message] if message else [])


def test_active_edit_mesh_needs_a_mesh_in_edit_mode(messages: list[str]) -> None:
    assert not polling.poll_with_message(OPERATOR, selecting(), *polling.ACTIVE_EDIT_MESH)
    assert not polling.poll_with_message(OPERATOR, make_context(mode="EDIT_MESH"), *polling.ACTIVE_EDIT_MESH)
    assert messages == ["Only available in mesh edit mode", "Open a mesh in edit mode"]


FLAT = make_object(dimensions=SimpleNamespace(length=0.0))


@pytest.mark.parametrize(("context", "message"), [
    (selecting(make_object(), active=make_object()), "The active object must be selected"),
    (selecting(FLAT, active=FLAT), "The active object has no size"),
])
def test_active_sized_among_objects_explains_what_is_missing(messages: list[str], context: Any, message: str) -> None:
    assert not polling.poll_with_message(OPERATOR, context, *polling.ACTIVE_SIZED_AMONG_OBJECTS)
    assert messages == [message]


def test_active_among_objects_needs_another_object_in_the_view_layer(messages: list[str]) -> None:
    cube = make_object()
    alone = make_context(selected_objects=[cube], active_object=cube, view_layer=SimpleNamespace(objects=[cube]))
    shared = make_context(
        selected_objects=[cube], active_object=cube, view_layer=SimpleNamespace(objects=[cube, make_object()])
    )

    assert not polling.poll_with_message(OPERATOR, alone, *polling.ACTIVE_AMONG_OBJECTS)
    assert polling.poll_with_message(OPERATOR, shared, *polling.ACTIVE_AMONG_OBJECTS)
    assert messages == ["The view layer has only one object"]


def test_the_native_checks_read_whether_the_module_loaded_each_time_they_poll(messages: list[str]) -> None:
    loaded = [False]
    host: Any = SimpleNamespace(name="Probe")
    checks = polling.native_checks(host, lambda: loaded[0])

    assert not polling.poll_with_message(OPERATOR, make_context(), *checks)
    loaded[0] = True
    assert polling.poll_with_message(OPERATOR, make_context(), *checks)
    assert messages == ["Probe's native module is not loaded. Restart Blender"]
