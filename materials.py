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


import bmesh

from typing import cast
from bpy.types import Material, NodeSocketColor, NodeSocketFloatFactor, Object

from .meshes import get_object_mesh


GAMMA = 2.2


# Colours are given in 8-bit sRGB, as a palette is usually picked. Blender reads a viewport colour as
# linear, so each channel is raised to the power of `GAMMA` to show the colour the palette intended.
def linear_color(color: tuple[int, int, int]) -> tuple[float, float, float, float]:
    red, green, blue = (pow(channel / 255, GAMMA) for channel in color)

    return (red, green, blue, 1.0)


# From Blender 5.0, a new material is created with a Principled BSDF already connected, and the shaded viewport
# reads its colour instead of the material's viewport colour. The colour is therefore written to the shader as well.
def write_shader_color(material: Material, color: tuple[float, float, float, float], roughness: float) -> None:
    if material.node_tree is None:
        return

    for node in material.node_tree.nodes:
        if node.type != "BSDF_PRINCIPLED":
            continue

        cast(NodeSocketColor, node.inputs["Base Color"]).default_value = color
        cast(NodeSocketFloatFactor, node.inputs["Metallic"]).default_value = 0.0
        cast(NodeSocketFloatFactor, node.inputs["Roughness"]).default_value = roughness


def has_material_slots(obj: Object) -> bool:
    return len(obj.material_slots) > 0


def _material_slot_index(obj: Object, material: Material) -> int:
    for index, slot in enumerate(obj.material_slots):
        if slot.material == material:
            return index

    get_object_mesh(obj).materials.append(material)

    return len(obj.material_slots) - 1


def assign_object_material(obj: Object, material: Material) -> None:
    get_object_mesh(obj).materials.clear()
    obj.active_material = material


def clear_object_materials(obj: Object) -> int:
    cleared = len(obj.material_slots)
    get_object_mesh(obj).materials.clear()

    return cleared


def assign_face_material(obj: Object, material: Material) -> int:
    mesh = get_object_mesh(obj)
    index = _material_slot_index(obj, material)

    bm = bmesh.from_edit_mesh(mesh)
    bm.faces.ensure_lookup_table()
    assigned = 0

    for face in bm.faces:
        if face.select:
            face.material_index = index
            assigned += 1

    bmesh.update_edit_mesh(mesh, destructive=False)

    return assigned
