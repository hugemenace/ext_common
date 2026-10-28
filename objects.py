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

from typing import Optional
from contextlib import contextmanager
from collections.abc import Generator, Sequence
from mathutils import Matrix, Quaternion, Vector
from bpy.types import Collection, Context, ID, Object

from .polling import ctx_selected_objects


# Both tolerances are larger than the float error in a matrix, and smaller than any difference a modeller would notice.
ROTATION_TOLERANCE = 0.001

SCALE_TOLERANCE = 0.0001

# The scales of the axes can differ by this fraction of the largest scale,
# or of 1 if every scale is smaller, before the scale counts as non-uniform.
NON_UNIFORM_SCALE_TOLERANCE = 0.0001


def remove_object(obj: Object) -> None:
    data = obj.data
    bpy.data.objects.remove(obj, do_unlink=True)

    if data and not data.users:
        bpy.data.batch_remove([data])


def create_mesh_object(
    name: str,
    matrix: Matrix,
    verts: Sequence[Vector],
    edges: Sequence[tuple[int, int]],
    faces: Sequence[Sequence[int]],
    collection: Collection,
) -> Object:
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, edges, faces)
    mesh.validate()
    mesh.update()

    obj = bpy.data.objects.new(name, mesh)
    obj.matrix_world = matrix
    collection.objects.link(obj)

    return obj


def create_empty_object(name: str, display_type: str, radius: float, collection: Collection) -> Object:
    obj = bpy.data.objects.new(name, None)
    # The stubs type the display type as a literal enum, and the caller passes one of its values.
    obj.empty_display_type = display_type  # pyright: ignore[reportAttributeAccessIssue]
    obj.empty_display_size = radius
    collection.objects.link(obj)

    return obj


def parent_keeping_transform(child: Object, parent: Object) -> None:
    child.parent = parent
    child.matrix_parent_inverse = parent.matrix_world.inverted()


def unparent_keeping_transform(child: Object) -> None:
    matrix_world = child.matrix_world.copy()
    child.parent = None
    child.matrix_world = matrix_world


# This translates the object's matrix, and the mesh must be moved back by the same offset
# separately, such as with `offset_mesh_vertices`, so the geometry stays in place. Each
# child's parent inverse is given the opposite translation, so the children stay in place too.
def shift_origin(obj: Object, offset: Vector) -> None:
    translation = Matrix.Translation((offset)[:])
    obj.matrix_world = obj.matrix_world @ translation

    for child in obj.children:
        child.matrix_parent_inverse = translation.inverted() @ child.matrix_parent_inverse


def _clear_animation_data(id_block: Optional[ID]) -> None:
    if id_block and hasattr(id_block, "animation_data_clear"):
        id_block.animation_data_clear()


def select_only(context: Context, objects: list[Object]) -> None:
    selected_objects = ctx_selected_objects(context)

    for obj in selected_objects:
        obj.select_set(False)

    for obj in objects:
        obj.select_set(True)

    view_layer = context.view_layer
    assert view_layer is not None
    view_layer.objects.active = objects[0] if objects else None


# The selection and the active object are restored when the block ends, even if the block raises an error.
@contextmanager
def selected_alone(context: Context, obj: Object) -> Generator[None]:
    view_layer = context.view_layer
    assert view_layer is not None
    selection = ctx_selected_objects(context)
    active = view_layer.objects.active

    try:
        select_only(context, [obj])

        yield
    finally:
        obj.select_set(obj in selection)

        for other in selection:
            other.select_set(True)

        view_layer.objects.active = active


def aligned_matrix(matrix: Matrix, location: Vector, rotation: Optional[Quaternion] = None) -> Matrix:
    _, original_rotation, scale = matrix.decompose()

    return Matrix.LocRotScale((location)[:], rotation or original_rotation, (scale)[:])


# This turns the object's Z axis onto the direction by the shortest
# arc, so the object keeps its existing twist around that axis.
def axis_alignment_rotation(rotation: Quaternion, direction: Vector) -> Quaternion:
    axis = rotation @ Vector((0.0, 0.0, 1.0))

    return axis.rotation_difference(direction) @ rotation


# Blender's apply operator applies the basis matrix, including the delta transforms. The basis does
# not include the parent's transform, so a parented object gives the same result as an unparented one.
def has_unapplied_scale(obj: Object) -> bool:
    _, _, scale = obj.matrix_basis.decompose()

    return any(abs(axis - 1.0) > SCALE_TOLERANCE for axis in scale)


# The world matrix is used, so a parent's scale counts too.
def has_non_uniform_scale(obj: Object) -> bool:
    scale = [abs(axis) for axis in obj.matrix_world.to_scale()]

    return max(scale) - min(scale) > NON_UNIFORM_SCALE_TOLERANCE * max(max(scale), 1.0)


def has_unapplied_rotation(obj: Object) -> bool:
    basis = obj.matrix_basis

    # If a basis contains a mirror, Blender decomposes the reflection into a half turn and three negative
    # scales. `has_unapplied_scale` already reports that object, so the rotation is not reported.
    if basis.determinant() < 0.0:
        return False

    return basis.to_quaternion().angle > ROTATION_TOLERANCE


def objects_bounds_radius(objects: Sequence[Object], origin: Vector) -> float:
    return max(
        (obj.matrix_world @ Vector(corner) - origin).length
        for obj in objects for corner in obj.bound_box)


# The box is built from every object's corners in world space, because
# the average of each object's centre is not the middle of the box.
def objects_bounds_center(objects: Sequence[Object]) -> Vector:
    return bounds_center([
        obj.matrix_world @ Vector(corner)
        for obj in objects for corner in obj.bound_box])


def _bounds_extremes(points: Sequence[Vector]) -> tuple[Vector, Vector]:
    low = Vector([min(point[axis] for point in points) for axis in range(3)])
    high = Vector([max(point[axis] for point in points) for axis in range(3)])

    return low, high


def bounds_center(points: Sequence[Vector]) -> Vector:
    low, high = _bounds_extremes(points)

    return (low + high) / 2.0


def bounds_size(points: Sequence[Vector]) -> Vector:
    low, high = _bounds_extremes(points)

    return high - low


def duplicate_object(obj: Object) -> Object:
    duplicate = obj.copy()
    duplicate.data = obj.data.copy() if obj.data else None

    _clear_animation_data(duplicate)
    _clear_animation_data(duplicate.data)

    for collection in obj.users_collection:
        collection.objects.link(duplicate)

    return duplicate


# A fake user is not an object using the data, so it is left out of the count.
def data_is_shared(data: ID) -> bool:
    return data.users - int(data.use_fake_user) > 1


# Blender cannot apply a modifier to data that other objects share, so this
# gives the object its own copy. The other objects keep the original data.
def make_data_single_user(obj: Object) -> bool:
    data = obj.data

    if data is None or not data_is_shared(data):
        return False

    obj.data = data.copy()

    return True
