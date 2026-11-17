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

from typing import TYPE_CHECKING, Any, Literal
from collections.abc import Callable, Sequence

if TYPE_CHECKING:
    from bpy.types import Context, Object, Operator

    from .host import Host


# A check pairs a predicate with the message shown if the predicate fails. A predicate is either a callable that
# takes the context, or a tuple of a callable and the arguments that follow the context. A message is either
# text or a callable that takes the context. A callable gives a reason that is only known when the poll runs.
Predicate = Callable[["Context"], bool] | tuple[Callable[..., bool], *tuple[Any, ...]]
Message = str | Callable[["Context"], str]
Check = tuple[Predicate, Message]
MeshSelectMode = Literal["VERTEX", "EDGE", "FACE"]

NATIVE_NOT_LOADED = "{name}'s native module is not loaded. Restart Blender"


# UV editing has no mode of its own in Blender. It is edit mesh mode in an Image Editor set to UV mode.
def get_mode(context: Context) -> str:
    space = context.space_data

    if context.mode == "EDIT_MESH" and space is not None and space.type == "IMAGE_EDITOR":
        if getattr(space, "mode", None) == "UV":
            return "EDIT_UV"

    return context.mode


# More than one mesh select mode can be active at once, so the first active
# one is used, in the order that Blender defines: vertex, edge, face.
def get_mesh_select_mode(context: Context) -> MeshSelectMode:
    tool_settings = context.tool_settings
    assert tool_settings is not None
    vertex, edge, _face = tool_settings.mesh_select_mode

    return "VERTEX" if vertex else "EDGE" if edge else "FACE"


# From Blender 5.0, island selection is a toggle that overrides every other mode, including sync selection.
# Before 5.0, island is one of the UV select modes, and sync selection uses the mesh select mode instead.
def get_uv_select_mode(context: Context) -> str | None:
    tool_settings = context.tool_settings

    if tool_settings is None:
        return None

    if getattr(tool_settings, "use_uv_select_island", False):
        return "ISLAND"

    if tool_settings.use_uv_select_sync:
        return get_mesh_select_mode(context)

    return tool_settings.uv_select_mode


# `mesh.select_similar` and `uv.select_similar` only accept the `type` values of
# the current select mode, and setting any other value raises a `TypeError`. The
# select modes are the ones `get_mesh_select_mode` and `get_uv_select_mode` give.
MESH_SELECT_SIMILAR_TYPES: dict[str, frozenset[str]] = {
    "VERTEX": frozenset({"VERT_NORMAL", "VERT_FACES", "VERT_GROUPS", "VERT_EDGES", "VERT_CREASE"}),
    "EDGE": frozenset({
        "EDGE_LENGTH", "EDGE_DIR", "EDGE_FACES", "EDGE_FACE_ANGLE", "EDGE_CREASE", "EDGE_BEVEL", "EDGE_SEAM",
        "EDGE_SHARP", "EDGE_FREESTYLE",
    }),
    "FACE": frozenset({
        "FACE_MATERIAL", "FACE_AREA", "FACE_SIDES", "FACE_PERIMETER", "FACE_NORMAL", "FACE_COPLANAR", "FACE_SMOOTH",
        "FACE_FREESTYLE",
    }),
}

UV_SELECT_SIMILAR_TYPES: dict[str, frozenset[str]] = {
    "VERTEX": frozenset({"PIN"}),
    "EDGE": frozenset({"PIN", "LENGTH", "LENGTH_3D"}),
    "FACE": frozenset({"AREA", "AREA_3D", "MATERIAL", "OBJECT", "SIDES", "WINDING"}),
    "ISLAND": frozenset({"AREA", "AREA_3D", "FACE"}),
}

SELECT_SIMILAR_TYPES: dict[str, dict[str, frozenset[str]]] = {
    "mesh.select_similar": MESH_SELECT_SIMILAR_TYPES,
    "uv.select_similar": UV_SELECT_SIMILAR_TYPES,
}


# `None` is an operator whose `type` values do not depend on the select mode.
def select_similar_types(context: Context, idname: str) -> frozenset[str] | None:
    types = SELECT_SIMILAR_TYPES.get(idname)

    if types is None:
        return None

    select_mode = get_mesh_select_mode(context) if idname == "mesh.select_similar" else get_uv_select_mode(context)

    return types.get(select_mode or "", frozenset())


def ctx_is_object_mode(context: Context) -> bool:
    return context.mode == "OBJECT"


def ctx_is_edit_mesh_mode(context: Context) -> bool:
    return context.mode == "EDIT_MESH"


def ctx_is_edit_curve_mode(context: Context) -> bool:
    return context.mode == "EDIT_CURVE"


def ctx_is_edit_armature_mode(context: Context) -> bool:
    return context.mode == "EDIT_ARMATURE"


def ctx_is_edit_lattice_mode(context: Context) -> bool:
    return context.mode == "EDIT_LATTICE"


def ctx_is_edit_uv_mode(context: Context) -> bool:
    return get_mode(context) == "EDIT_UV"


def ctx_is_pose_mode(context: Context) -> bool:
    return context.mode == "POSE"


def ctx_is_edit_armature_or_pose_mode(context: Context) -> bool:
    return ctx_is_edit_armature_mode(context) or ctx_is_pose_mode(context)


def ctx_is_outside_sculpt_mode(context: Context) -> bool:
    return context.mode != "SCULPT"


def ctx_is_view_3d(context: Context) -> bool:
    return context.area is not None and context.area.type == "VIEW_3D" and context.region is not None


# The Image Editor and the UV Editor are the same space type. Outside edit mode, the space's
# own mode reports View, so only the area's UI type tells the two editors apart in every mode.
def ctx_is_uv_editor(context: Context) -> bool:
    return context.area is not None and context.area.ui_type == "UV"


def ctx_is_edit_mesh_vertex_mode(context: Context) -> bool:
    vertex, _edge, _face = _mesh_select_mode(context)

    return vertex


def ctx_is_edit_mesh_edge_mode(context: Context) -> bool:
    vertex, edge, _face = _mesh_select_mode(context)

    return not vertex and edge


def ctx_is_edit_mesh_face_mode(context: Context) -> bool:
    vertex, edge, face = _mesh_select_mode(context)

    return not vertex and not edge and face


def ctx_is_edit_uv_vertex_mode(context: Context) -> bool:
    return get_uv_select_mode(context) == "VERTEX"


def ctx_is_edit_uv_edge_mode(context: Context) -> bool:
    return get_uv_select_mode(context) == "EDGE"


def ctx_is_edit_uv_face_mode(context: Context) -> bool:
    return get_uv_select_mode(context) == "FACE"


def ctx_is_edit_uv_island_mode(context: Context) -> bool:
    return get_uv_select_mode(context) == "ISLAND"


def ctx_has_no_objects_selected(context: Context) -> bool:
    return not context.selected_objects


def ctx_has_at_least_selected(context: Context, count: int = 1) -> bool:
    return len(context.selected_objects or ()) >= count


def ctx_has_at_most_selected(context: Context, count: int = 1) -> bool:
    return len(context.selected_objects or ()) <= count


def ctx_has_exactly_selected(context: Context, count: int = 1) -> bool:
    return len(context.selected_objects or ()) == count


def ctx_has_objects_in_mode(context: Context) -> bool:
    return bool(context.objects_in_mode)


def ctx_all_selected_of_type(context: Context, types: Sequence[str] = ("MESH",)) -> bool:
    selected = context.selected_objects

    return bool(selected) and all(obj.type in types for obj in selected)


def ctx_any_selected_of_type(context: Context, types: Sequence[str] = ("MESH",)) -> bool:
    return any(obj.type in types for obj in context.selected_objects or ())


def ctx_any_selected_object_has_data(context: Context) -> bool:
    return any(obj.data is not None for obj in context.selected_objects or ())


def ctx_any_selected_object_has_modifiers(context: Context) -> bool:
    return any(obj.modifiers for obj in context.selected_objects or ())


def ctx_has_active_object(context: Context) -> bool:
    return context.active_object is not None


# An operator that works on the scene's objects in object mode, and on the active
# object's elements in edit modes, needs an active object only outside object mode.
def ctx_has_active_object_outside_object_mode(context: Context) -> bool:
    return ctx_is_object_mode(context) or ctx_has_active_object(context)


def ctx_active_object_of_type(context: Context, types: Sequence[str] = ("MESH",)) -> bool:
    active = context.active_object

    return active is not None and active.type in types


def ctx_active_object_is_selected(context: Context) -> bool:
    active = context.active_object

    return active is not None and active in (context.selected_objects or ())


def ctx_has_strict_single_selected_object(context: Context) -> bool:
    return ctx_has_exactly_selected(context) and ctx_active_object_is_selected(context)


def ctx_active_object_has_hierarchy(context: Context) -> bool:
    active = context.active_object

    return active is not None and (active.parent is not None or bool(active.children))


def ctx_active_object_has_dimensions(context: Context) -> bool:
    active = context.active_object

    return active is not None and active.dimensions.length > 0


def ctx_view_layer_has_multiple_objects(context: Context) -> bool:
    view_layer = context.view_layer

    return view_layer is not None and len(view_layer.objects) > 1


def ctx_has_target_object(context: Context, object_type: str | None = None) -> bool:
    if ctx_is_edit_mesh_mode(context):
        target = context.object
    elif ctx_active_object_is_selected(context):
        target = context.active_object
    else:
        target = None

    return target is not None and (object_type is None or target.type == object_type)


def ctx_native_is_loaded(context: Context, is_loaded: Callable[[], bool]) -> bool:
    return is_loaded()


# These functions are called after a poll's checks have passed, so each value is known to exist.
def ctx_active_object(context: Context) -> Object:
    assert context.active_object is not None

    return context.active_object


def ctx_object(context: Context) -> Object:
    assert context.object is not None

    return context.object


def ctx_edit_object(context: Context) -> Object:
    assert context.edit_object is not None

    return context.edit_object


def ctx_selected_objects(context: Context) -> list[Object]:
    assert context.selected_objects is not None

    return list(context.selected_objects)


def ctx_objects_in_mode(context: Context) -> list[Object]:
    assert context.objects_in_mode is not None

    return list(context.objects_in_mode)


def ctx_other_selected_object(context: Context) -> Object:
    active = ctx_active_object(context)
    others = [obj for obj in ctx_selected_objects(context) if obj is not active]
    assert others

    return others[0]


def poll_with_message(cls: type[Operator], context: Context, *checks: Check) -> bool:
    for predicate, message in checks:
        function, *arguments = predicate if isinstance(predicate, tuple) else (predicate,)

        if not function(context, *arguments):
            cls.poll_message_set(message if isinstance(message, str) else message(context))

            return False

    return True


# The extension's native group sets whether its module loaded when it
# registers, so `is_loaded` reads that value each time the poll runs.
def native_checks(host: Host, is_loaded: Callable[[], bool]) -> tuple[Check, ...]:
    return (((ctx_native_is_loaded, is_loaded), NATIVE_NOT_LOADED.format(name=host.name)),)


def _mesh_select_mode(context: Context) -> tuple[bool, bool, bool]:
    tool_settings = context.tool_settings

    if tool_settings is None:
        return False, False, False

    vertex, edge, face = tool_settings.mesh_select_mode

    return vertex, edge, face


# These bundles name the requirements that many operators share, so each poll names its requirements instead
# of listing every check. An operator that needs one more condition unpacks a bundle and adds its own check.
IN_VIEW_3D: tuple[Check, ...] = ((ctx_is_view_3d, "Only available in the 3D viewport"),)

IN_OBJECT_MODE: tuple[Check, ...] = ((ctx_is_object_mode, "Only available in object mode"),)

IN_EDIT_MESH_MODE: tuple[Check, ...] = ((ctx_is_edit_mesh_mode, "Only available in mesh edit mode"),)

IN_EDIT_CURVE_MODE: tuple[Check, ...] = ((ctx_is_edit_curve_mode, "Only available in curve edit mode"),)

IN_EDIT_ARMATURE_MODE: tuple[Check, ...] = ((ctx_is_edit_armature_mode, "Only available in armature edit mode"),)

IN_EDIT_LATTICE_MODE: tuple[Check, ...] = ((ctx_is_edit_lattice_mode, "Only available in lattice edit mode"),)

IN_EDIT_UV_MODE: tuple[Check, ...] = ((ctx_is_edit_uv_mode, "Only available while editing UVs"),)

IN_POSE_MODE: tuple[Check, ...] = ((ctx_is_pose_mode, "Only available in pose mode"),)

OUTSIDE_SCULPT_MODE: tuple[Check, ...] = ((ctx_is_outside_sculpt_mode, "Not available in sculpt mode"),)

ACTIVE_EDIT_MESH: tuple[Check, ...] = (
    *IN_EDIT_MESH_MODE,
    ((ctx_has_target_object, "MESH"), "Open a mesh in edit mode"),
)

ACTIVE_EDIT_MESH_VERTICES: tuple[Check, ...] = (
    *ACTIVE_EDIT_MESH,
    (ctx_is_edit_mesh_vertex_mode, "Only available in vertex select mode"),
)

ACTIVE_EDIT_MESH_EDGES: tuple[Check, ...] = (
    *ACTIVE_EDIT_MESH,
    (ctx_is_edit_mesh_edge_mode, "Only available in edge select mode"),
)

ACTIVE_EDIT_MESH_FACES: tuple[Check, ...] = (
    *ACTIVE_EDIT_MESH,
    (ctx_is_edit_mesh_face_mode, "Only available in face select mode"),
)

ACTIVE_EDIT_UV: tuple[Check, ...] = (
    *IN_EDIT_UV_MODE,
    ((ctx_has_target_object, "MESH"), "Open a mesh in edit mode"),
)

ACTIVE_EDIT_LATTICE: tuple[Check, ...] = (
    *IN_EDIT_LATTICE_MODE,
    (ctx_has_active_object, "Open a lattice in edit mode"),
)

ARMATURE_BONES: tuple[Check, ...] = (
    (ctx_is_edit_armature_or_pose_mode, "Only available in armature edit mode or pose mode"),
    (ctx_has_active_object, "Open an armature in edit mode or pose mode"),
)

SELECTED_ACTIVE_OBJECT: tuple[Check, ...] = (
    *IN_OBJECT_MODE,
    (ctx_active_object_is_selected, "The active object must be selected"),
)

ACTIVE_OBJECT_HIERARCHY: tuple[Check, ...] = (
    *SELECTED_ACTIVE_OBJECT,
    (ctx_active_object_has_hierarchy, "The active object has no parent or children"),
)

ACTIVE_AMONG_OBJECTS: tuple[Check, ...] = (
    *SELECTED_ACTIVE_OBJECT,
    (ctx_view_layer_has_multiple_objects, "The view layer has only one object"),
)

ACTIVE_SIZED_AMONG_OBJECTS: tuple[Check, ...] = (
    *SELECTED_ACTIVE_OBJECT,
    (ctx_active_object_has_dimensions, "The active object has no size"),
    (ctx_view_layer_has_multiple_objects, "The view layer has only one object"),
)

SINGLE_EDIT_MESH: tuple[Check, ...] = (
    (ctx_is_edit_mesh_mode, "Only available in edit mode"),
    ((ctx_has_exactly_selected, 1), "Select a single object"),
    ((ctx_all_selected_of_type, ("MESH",)), "The selected object must be a mesh"),
)

EDIT_MESHES: tuple[Check, ...] = (
    (ctx_is_edit_mesh_mode, "Only available in edit mode"),
    (ctx_has_objects_in_mode, "Open a mesh in edit mode"),
)

SELECTED_OBJECTS: tuple[Check, ...] = (
    *IN_OBJECT_MODE,
    ((ctx_has_at_least_selected, 1), "Select at least one object"),
)

SELECTED_OBJECT_DATA: tuple[Check, ...] = (
    *SELECTED_OBJECTS,
    (ctx_any_selected_object_has_data, "The selected objects carry no data"),
)

ANY_SELECTED_MESH: tuple[Check, ...] = (
    *IN_OBJECT_MODE,
    ((ctx_any_selected_of_type, ("MESH",)), "Select at least one mesh"),
)

SELECTED_MESHES: tuple[Check, ...] = (
    *SELECTED_OBJECTS,
    ((ctx_all_selected_of_type, ("MESH",)), "All selected objects must be meshes"),
    (ctx_active_object_is_selected, "The active object must be selected"),
)

SINGLE_ACTIVE_MESH: tuple[Check, ...] = (
    *IN_OBJECT_MODE,
    (ctx_has_strict_single_selected_object, "Select a single object"),
    ((ctx_active_object_of_type, ("MESH",)), "The selected object must be a mesh"),
)

ACTIVE_AND_TARGET_MESH: tuple[Check, ...] = (
    *IN_OBJECT_MODE,
    ((ctx_has_exactly_selected, 2), "Select two objects"),
    (ctx_active_object_is_selected, "The active object must be selected"),
    ((ctx_active_object_of_type, ("MESH",)), "The active object must be a mesh"),
)

MODIFIER_STACK: tuple[Check, ...] = (
    *SELECTED_OBJECTS,
    (ctx_any_selected_object_has_modifiers, "The selected objects have no modifiers"),
)
