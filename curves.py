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


from collections.abc import Iterator
from bpy.types import BezierSplinePoint, Curve, Object, SplinePoint


ControlPoint = BezierSplinePoint | SplinePoint


def get_object_curve(obj: Object) -> Curve:
    assert isinstance(obj.data, Curve)

    return obj.data


# Each control point of the curve, with the index of its spline and its index within that spline.
def control_points(curve: Curve) -> Iterator[tuple[int, int, ControlPoint]]:
    for spline_index, spline in enumerate(curve.splines):
        points = spline.bezier_points if spline.type == "BEZIER" else spline.points

        for point_index, point in enumerate(points):
            yield spline_index, point_index, point


# A Bezier point's handles are selected apart from it, so only its control point counts.
def is_control_point_selected(point: ControlPoint) -> bool:
    return point.select_control_point if isinstance(point, BezierSplinePoint) else point.select


def set_control_point_selected(point: ControlPoint, selected: bool) -> None:
    if isinstance(point, BezierSplinePoint):
        point.select_control_point = selected
    else:
        point.select = selected
