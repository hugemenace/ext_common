#  ██████╗ ██████╗ ███╗   ███╗███╗   ███╗ ██████╗ ███╗   ██╗
# ██╔════╝██╔═══██╗████╗ ████║████╗ ████║██╔═══██╗████╗  ██║
# ██║     ██║   ██║██╔████╔██║██╔████╔██║██║   ██║██╔██╗ ██║
# ██║     ██║   ██║██║╚██╔╝██║██║╚██╔╝██║██║   ██║██║╚██╗██║
# ╚██████╗╚██████╔╝██║ ╚═╝ ██║██║ ╚═╝ ██║╚██████╔╝██║ ╚████║
#  ╚═════╝ ╚═════╝ ╚═╝     ╚═╝╚═╝     ╚═╝ ╚═════╝ ╚═╝  ╚═══╝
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
