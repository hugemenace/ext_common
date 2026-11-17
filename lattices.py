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

from typing import Any, cast
from mathutils import Matrix, Vector
from collections.abc import Sequence
from bpy.types import Collection, Lattice, LatticeModifier, Modifier, Object

from .objects import bounds_center, bounds_size


FLAT_AXIS_SIZE = 1.0

# If an object has no depth along an axis, the lattice cannot be scaled to it on that axis. The
# tolerance is far below any size a modeller would build, so only a truly flat object counts as flat.
FLAT_EXTENT_TOLERANCE = 0.0001

AXIS_COUNT = 3

_RESOLUTION_FIELDS = ("points_u", "points_v", "points_w")
_INTERPOLATION_FIELDS = ("interpolation_type_u", "interpolation_type_v", "interpolation_type_w")


def get_object_lattice(obj: Object) -> Lattice:
    assert isinstance(obj.data, Lattice)

    return obj.data


def modifier_lattice(modifier: Modifier) -> Lattice | None:
    obj = cast(LatticeModifier, modifier).object

    return obj.data if obj is not None and isinstance(obj.data, Lattice) else None


def create_lattice_object(name: str, matrix: Matrix, collections: Sequence[Collection]) -> Object:
    obj = bpy.data.objects.new(name, bpy.data.lattices.new(name))
    obj.matrix_world = matrix

    for collection in collections:
        collection.objects.link(obj)

    return obj


def _object_bounds_size(obj: Object) -> Vector:
    size = bounds_size([Vector(corner) for corner in obj.bound_box])
    _, _, scale = obj.matrix_world.decompose()

    return Vector([size[axis] * scale[axis] for axis in range(AXIS_COUNT)])


def _object_flat_axes(obj: Object) -> tuple[bool, ...]:
    size = _object_bounds_size(obj)

    return tuple(abs(size[axis]) <= FLAT_EXTENT_TOLERANCE for axis in range(AXIS_COUNT))


# An axis is only treated as flat if every object is flat along it, because a
# single object with depth along the axis still needs lattice points along it.
def common_flat_axes(objects: Sequence[Object]) -> tuple[bool, ...]:
    per_object = [_object_flat_axes(obj) for obj in objects]

    if not per_object:
        return (False,) * AXIS_COUNT

    return tuple(all(axes[axis] for axes in per_object) for axis in range(AXIS_COUNT))


# A lattice fills a unit cube in its own space, so its matrix places that cube over the
# object's bounding box. A flat axis is given a size of `FLAT_AXIS_SIZE` instead of zero.
def lattice_matrix(obj: Object) -> Matrix:
    corners = [Vector(corner) for corner in obj.bound_box]
    center = obj.matrix_world @ bounds_center(corners)
    size = _object_bounds_size(obj)
    scale = [
        FLAT_AXIS_SIZE if flat else size[axis]
        for axis, flat in enumerate(_object_flat_axes(obj))]

    return Matrix.LocRotScale((center)[:], obj.matrix_world.to_quaternion(), scale)


def lattice_resolution(lattice: Lattice) -> tuple[int, ...]:
    return tuple(getattr(lattice, field) for field in _RESOLUTION_FIELDS)


def set_lattice_resolution(lattice: Lattice, resolution: Sequence[int]) -> None:
    for field, points in zip(_RESOLUTION_FIELDS, resolution, strict=False):
        setattr(lattice, field, points)


def lattice_interpolation(lattice: Lattice) -> tuple[str, ...]:
    return tuple(getattr(lattice, field) for field in _INTERPOLATION_FIELDS)


def set_lattice_interpolation(lattice: Lattice, interpolation: Sequence[str]) -> None:
    for field, kind in zip(_INTERPOLATION_FIELDS, interpolation, strict=False):
        setattr(lattice, field, kind)


# If a lattice's resolution changes, its points get reset. The
# snapshot keeps their positions along with the related settings.
def lattice_snapshot(lattice: Lattice) -> dict[str, Any]:
    positions = [0.0] * (len(lattice.points) * AXIS_COUNT)
    lattice.points.foreach_get("co_deform", positions)

    return {
        "resolution": lattice_resolution(lattice),
        "interpolation": lattice_interpolation(lattice),
        "use_outside": lattice.use_outside,
        "positions": positions,
    }


def restore_lattice(lattice: Lattice, snapshot: dict[str, Any]) -> None:
    set_lattice_resolution(lattice, snapshot["resolution"])
    set_lattice_interpolation(lattice, snapshot["interpolation"])
    lattice.use_outside = snapshot["use_outside"]
    lattice.points.foreach_set("co_deform", snapshot["positions"])
