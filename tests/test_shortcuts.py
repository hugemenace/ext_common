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


from ..shortcuts import Key, describe, assign_shortcuts, shortcut_candidates


def test_describe_adds_a_line_for_each_key_override() -> None:
    description = describe("Bevel the edges", [(Key.CTRL, "Bevel the vertices"), (Key.SHIFT, "Keep the width")])

    assert description == "Bevel the edges\nCtrl — Bevel the vertices\nShift — Keep the width"


def test_describe_without_overrides_is_the_description() -> None:
    assert describe("Bevel the edges") == "Bevel the edges"


def test_shortcut_candidates_take_each_words_letters_in_turn() -> None:
    assert list(shortcut_candidates("Edge Bevel")) == ["E", "B", "D", "E", "G", "V", "E", "E", "L"]


def test_shortcut_candidates_skip_characters_that_are_not_letters() -> None:
    assert list(shortcut_candidates("2D / 3D")) == ["D", "D"]


def test_assign_shortcuts_gives_each_label_the_first_free_letter() -> None:
    labels = [("width", "Width"), ("segments", "Segments"), ("shape", "Shape"), ("clamp", "Clamp Overlap")]

    assert assign_shortcuts(labels, reserved=["C"]) == {"width": "W", "segments": "S", "shape": "H", "clamp": "O"}


def test_assign_shortcuts_leaves_out_a_label_with_no_free_letter() -> None:
    assert assign_shortcuts([("first", "Ab"), ("second", "Ba")], reserved=["B"]) == {"first": "A"}
