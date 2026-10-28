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


import gpu

from functools import cache
from mathutils import Vector
from math import cos, sin, tau
from gpu.types import GPUShader
from collections.abc import Sequence
from bpy.types import Context, Region
from gpu_extras.batch import batch_for_shader
from mathutils.geometry import tessellate_polygon


# Drawing sizes are given for a standard-density display, and `pixel_size` already scales them for HiDPI. This
# scale is applied on top of that, so 1.0 leaves the sizes unchanged and a higher value draws everything larger.
DRAW_SCALE = 1.0

CIRCLE_OUTLINE_SEGMENTS = 64

# Blender's built-in shaders convert an sRGB colour to linear, but a custom shader
# writes `frag_color` unchanged, so the same colour would look brighter. The round
# point shader converts its colour with this function to match the built-in shaders.
_SRGB_TO_LINEAR_SOURCE = """
vec3 srgb_to_linear(vec3 color)
{
    vec3 low = color / 12.92;
    vec3 high = pow((color + 0.055) / 1.055, vec3(2.4));

    return mix(low, high, step(vec3(0.04045), color));
}
"""

_PLANE_DISC_VERTEX_SOURCE = """
void main()
{
    fragment_uv = uv;
    gl_Position = ModelViewProjectionMatrix * vec4(pos, 1.0);
}
"""

_PLANE_DISC_FRAGMENT_SOURCE = """
void main()
{
    float distance = 1.0 - length(fragment_uv - vec2(0.5)) * 2.0;
    float pixel = fwidth(distance);
    float coverage = smoothstep(0.0, pixel, distance);
    float border = 1.0 - smoothstep(border_width * pixel, (border_width + 1.0) * pixel, distance);
    vec4 color = mix(fill_color, border_color, border);
    frag_color = vec4(color.rgb, color.a * coverage);
}
"""

_ROUND_POINT_VERTEX_SOURCE = """
void main()
{
    gl_Position = ModelViewProjectionMatrix * vec4(pos, 1.0);
    gl_PointSize = point_size;
}
"""

_ROUND_POINT_FRAGMENT_SOURCE = """
void main()
{
    vec2 from_center = gl_PointCoord - vec2(0.5);
    float distance = length(from_center) * 2.0;
    float feather = fwidth(distance);
    float coverage = 1.0 - smoothstep(1.0 - feather, 1.0, distance);
    frag_color = vec4(srgb_to_linear(point_color.rgb), point_color.a * coverage);
}
"""

_ROUNDED_RECT_VERTEX_SOURCE = """
void main()
{
    fragment_position = pos;
    gl_Position = ModelViewProjectionMatrix * vec4(pos, 0.0, 1.0);
}
"""

_ROUNDED_RECT_FRAGMENT_SOURCE = """
void main()
{
    vec2 corner = abs(fragment_position - rect_center) - rect_half_size + corner_radius;
    float distance = length(max(corner, 0.0)) + min(max(corner.x, corner.y), 0.0) - corner_radius;
    float coverage = 1.0 - smoothstep(-0.5, 0.5, distance);
    frag_color = vec4(rect_color.rgb, rect_color.a * coverage);
}
"""


# `create_from_info` needs an active GPU context, so each shader is built on its first draw
# instead of at import. The shaders hold no state, so one cached instance is used for every draw.
@cache
def _plane_disc_shader() -> GPUShader:
    # The stubs declare no arguments, but Blender requires the interface's name.
    interface = gpu.types.GPUStageInterfaceInfo("plane_disc_interface")  # pyright: ignore[reportCallIssue]
    interface.smooth("VEC2", "fragment_uv")

    info = gpu.types.GPUShaderCreateInfo()
    info.push_constant("MAT4", "ModelViewProjectionMatrix")
    info.push_constant("VEC4", "fill_color")
    info.push_constant("VEC4", "border_color")
    info.push_constant("FLOAT", "border_width")
    info.vertex_in(0, "VEC3", "pos")
    info.vertex_in(1, "VEC2", "uv")
    info.vertex_out(interface)
    info.fragment_out(0, "VEC4", "frag_color")
    info.vertex_source(_PLANE_DISC_VERTEX_SOURCE)
    info.fragment_source(_PLANE_DISC_FRAGMENT_SOURCE)

    return gpu.shader.create_from_info(info)


@cache
def _round_point_shader() -> GPUShader:
    info = gpu.types.GPUShaderCreateInfo()
    info.push_constant("MAT4", "ModelViewProjectionMatrix")
    info.push_constant("VEC4", "point_color")
    info.push_constant("FLOAT", "point_size")
    info.vertex_in(0, "VEC3", "pos")
    info.fragment_out(0, "VEC4", "frag_color")
    info.vertex_source(_ROUND_POINT_VERTEX_SOURCE)
    info.fragment_source(_SRGB_TO_LINEAR_SOURCE + _ROUND_POINT_FRAGMENT_SOURCE)

    return gpu.shader.create_from_info(info)


@cache
def _rounded_rect_shader() -> GPUShader:
    # The stubs declare no arguments, but Blender requires the interface's name.
    interface = gpu.types.GPUStageInterfaceInfo("rounded_rect_interface")  # pyright: ignore[reportCallIssue]
    interface.smooth("VEC2", "fragment_position")

    info = gpu.types.GPUShaderCreateInfo()
    info.push_constant("MAT4", "ModelViewProjectionMatrix")
    info.push_constant("VEC2", "rect_center")
    info.push_constant("VEC2", "rect_half_size")
    info.push_constant("FLOAT", "corner_radius")
    info.push_constant("VEC4", "rect_color")
    info.vertex_in(0, "VEC2", "pos")
    info.vertex_out(interface)
    info.fragment_out(0, "VEC4", "frag_color")
    info.vertex_source(_ROUNDED_RECT_VERTEX_SOURCE)
    info.fragment_source(_ROUNDED_RECT_FRAGMENT_SOURCE)

    return gpu.shader.create_from_info(info)


def viewport_scale(context: Context) -> float:
    preferences = context.preferences
    assert preferences is not None

    return preferences.system.pixel_size * DRAW_SCALE


def _backend_point_size(size: float) -> float:
    return size * 2


def draw_plane_disc(
    origin: Vector,
    tangent: Vector,
    bitangent: Vector,
    radius: float,
    fill_color: Sequence[float],
    border_color: Sequence[float],
    border_width: float,
) -> None:
    corners = [
        (origin - tangent * radius - bitangent * radius)[:],
        (origin + tangent * radius - bitangent * radius)[:],
        (origin + tangent * radius + bitangent * radius)[:],
        (origin - tangent * radius + bitangent * radius)[:],
    ]
    uvs = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
    indices = [(0, 1, 2), (0, 2, 3)]

    shader = _plane_disc_shader()
    batch = batch_for_shader(shader, "TRIS", {"pos": corners, "uv": uvs}, indices=indices)

    shader.bind()
    shader.uniform_float("fill_color", fill_color)
    shader.uniform_float("border_color", border_color)
    shader.uniform_float("border_width", border_width)
    batch.draw(shader)


def draw_circle_outline(
    center: Vector,
    tangent: Vector,
    bitangent: Vector,
    radius: float,
    color: Sequence[float],
    width: float,
    region: Region,
) -> None:
    coords = []
    step = tau / CIRCLE_OUTLINE_SEGMENTS

    for index in range(CIRCLE_OUTLINE_SEGMENTS):
        for offset in (index, index + 1):
            angle = step * offset
            coords.append((center + tangent * (cos(angle) * radius) + bitangent * (sin(angle) * radius))[:])

    draw_lines(coords, color, width, region)


def draw_points(coords: Sequence[Sequence[float]], color: Sequence[float], size: float) -> None:
    shader = _round_point_shader()
    batch = batch_for_shader(shader, "POINTS", {"pos": coords})

    gpu.state.program_point_size_set(True)
    shader.bind()
    shader.uniform_float("point_color", color)
    shader.uniform_float("point_size", _backend_point_size(size))
    batch.draw(shader)
    gpu.state.program_point_size_set(False)


def draw_lines(coords: Sequence[Sequence[float]], color: Sequence[float], width: float, region: Region) -> None:
    shader = gpu.shader.from_builtin("POLYLINE_UNIFORM_COLOR")
    batch = batch_for_shader(shader, "LINES", {"pos": coords})

    shader.bind()
    shader.uniform_float("viewportSize", (region.width, region.height))
    shader.uniform_float("lineWidth", width)
    shader.uniform_float("color", color)
    batch.draw(shader)


# The uniform polyline shader uses one colour for the whole batch, so this uses the per-vertex shader to fade a line
# along its length. Each pair of coordinates takes a pair of colours, and the colour is interpolated between them.
def draw_gradient_lines(
    coords: Sequence[Sequence[float]],
    colors: Sequence[Sequence[float]],
    width: float,
    region: Region,
) -> None:
    shader = gpu.shader.from_builtin("POLYLINE_SMOOTH_COLOR")
    batch = batch_for_shader(shader, "LINES", {"pos": coords, "color": colors})

    shader.bind()
    shader.uniform_float("viewportSize", (region.width, region.height))
    shader.uniform_float("lineWidth", width)
    batch.draw(shader)


# An outline can be concave, so `tessellate_polygon` is used
# instead of a triangle fan to keep the fill inside the outline.
def draw_polygon_fill(coords: Sequence[Vector], color: Sequence[float]) -> None:
    outline = [(point)[:] for point in coords]
    triangles = []

    for indices in tessellate_polygon((outline,)):
        triangles.extend(outline[index] for index in indices)

    draw_triangles(triangles, color)


def draw_triangles(coords: Sequence[Sequence[float]], color: Sequence[float]) -> None:
    shader = gpu.shader.from_builtin("UNIFORM_COLOR")
    batch = batch_for_shader(shader, "TRIS", {"pos": coords})

    shader.bind()
    shader.uniform_float("color", color)
    batch.draw(shader)


def draw_rounded_rect(
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    radius: float,
    color: tuple[float, ...],
    alpha: float,
) -> None:
    radius = min(radius, (x1 - x0) / 2, (y1 - y0) / 2)

    # The shader blends the edge over one pixel, so the quad extends
    # one pixel past the box on every side to leave room for it.
    margin = 1.0
    vertices = [
        (x0 - margin, y0 - margin),
        (x1 + margin, y0 - margin),
        (x1 + margin, y1 + margin),
        (x0 - margin, y1 + margin),
    ]
    indices = [(0, 1, 2), (0, 2, 3)]

    shader = _rounded_rect_shader()
    batch = batch_for_shader(shader, "TRIS", {"pos": vertices}, indices=indices)

    gpu.state.blend_set("ALPHA")
    shader.bind()
    shader.uniform_float("rect_center", ((x0 + x1) / 2, (y0 + y1) / 2))
    shader.uniform_float("rect_half_size", ((x1 - x0) / 2, (y1 - y0) / 2))
    shader.uniform_float("corner_radius", radius)
    shader.uniform_float("rect_color", (*color, alpha))
    batch.draw(shader)
    gpu.state.blend_set("NONE")
