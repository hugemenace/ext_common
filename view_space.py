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


from collections.abc import Sequence
from mathutils import Quaternion, Vector


# Readers start at the top left of the view, so the first of a set of labelled points should
# be the one closest to that corner. A lower score means the point is closer to the top left.
def leading_score(point: Vector, from_view: Quaternion) -> float:
    view_coord = from_view @ point

    return view_coord.x - view_coord.y


def leading_point(points: Sequence[Vector], from_view: Quaternion) -> int:
    return min(range(len(points)), key=lambda index: leading_score(points[index], from_view))


# The sign of the area in view space gives the direction the points turn on screen. If two loops turn in
# opposite directions, the caller reverses one of them so that both are labelled in the same direction.
def winds_counter_clockwise(points: Sequence[Vector], from_view: Quaternion) -> bool:
    view_coords = [from_view @ point for point in points]
    pairs = zip(view_coords, view_coords[1:] + view_coords[:1], strict=True)

    return sum(current.x * following.y - following.x * current.y for current, following in pairs) > 0.0
