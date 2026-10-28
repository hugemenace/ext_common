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


from typing import Any, Optional, cast
from bpy.types import Area, Context, RegionView3D, Screen, SpaceView3D, View3DOverlay, View3DShading


_GUIDE_FIELDS = ("show_floor", "show_axis_x", "show_axis_y", "show_axis_z", "show_ortho_grid")
_OVERLAY_FIELDS = ("show_overlays",)


def _viewport_overlay(area: Area) -> View3DOverlay:
    return cast(SpaceView3D, area.spaces.active).overlay


# If an operator runs from a menu, `context.region_data` is the view that the menu was opened over, which is the
# view a new object should align to. If there is no region data, the space's own `region_3d` is used instead.
def viewport_region_3d(context: Context) -> Optional[RegionView3D]:
    if isinstance(context.region_data, RegionView3D):
        return context.region_data

    assert context.area is not None

    return cast(SpaceView3D, context.area.spaces.active).region_3d


def overlay_state(area: Area, fields: tuple[str, ...]) -> dict[str, bool]:
    overlay = _viewport_overlay(area)

    return {field: getattr(overlay, field) for field in fields}


def set_overlay_state(area: Area, state: dict[str, bool]) -> None:
    overlay = _viewport_overlay(area)

    for field, value in state.items():
        setattr(overlay, field, value)


def _viewport_shading(area: Area) -> View3DShading:
    return cast(SpaceView3D, area.spaces.active).shading


def shading_state(area: Area, fields: tuple[str, ...]) -> dict[str, Any]:
    shading = _viewport_shading(area)

    return {field: _copied_value(getattr(shading, field)) for field in fields}


def set_shading_state(area: Area, state: dict[str, Any]) -> None:
    shading = _viewport_shading(area)

    for field, value in state.items():
        setattr(shading, field, value)


# Colour fields are read as a `bpy_prop_array`, which refers to the live values instead
# of holding a copy. Converting the array to a tuple keeps the values as they are now.
def _copied_value(value: Any) -> Any:
    if isinstance(value, (bool, int, float, str)):
        return value

    return tuple(value)


# The stash is saved with the screen in the .blend file. Areas keep their order in the
# screen when the file is reopened, so an area's index still identifies the same viewport.
def _area_key(area: Area) -> str:
    screen = cast(Screen, area.id_data)

    return str(list(screen.areas).index(area))


def stashed_shading(area: Area, key: str) -> Optional[dict[str, Any]]:
    screen = cast(Screen, area.id_data)
    stash = screen.get(key)

    if stash is None:
        return None

    entry = stash.get(_area_key(area))

    return None if entry is None else {
        field: _copied_value(value) for field, value in dict(entry).items()}


def stash_shading(area: Area, key: str, state: dict[str, Any]) -> None:
    screen = cast(Screen, area.id_data)
    stash = dict(screen.get(key) or {})

    stash[_area_key(area)] = state
    screen[key] = stash


def clear_stashed_shading(area: Area, key: str) -> None:
    screen = cast(Screen, area.id_data)
    stash = dict(screen.get(key) or {})

    if stash.pop(_area_key(area), None) is None:
        return

    if stash:
        screen[key] = stash
    else:
        del screen[key]


def hide_viewport_guides(area: Area) -> dict[str, bool]:
    state = overlay_state(area, _GUIDE_FIELDS)

    set_overlay_state(area, dict.fromkeys(_GUIDE_FIELDS, False))

    return state


def hide_viewport_overlays(area: Area) -> dict[str, bool]:
    state = overlay_state(area, _OVERLAY_FIELDS)

    set_overlay_state(area, dict.fromkeys(_OVERLAY_FIELDS, False))

    return state
