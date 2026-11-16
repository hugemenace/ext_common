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


from .predict_shared import levenshtein_distance, strip_common_affixes


class TestHelperFunctions:
    def test_strip_numerical_dot_suffix(self) -> None:
        assert strip_common_affixes("Cube.001") == "Cube"

    def test_strip_numerical_underscore_suffix(self) -> None:
        assert strip_common_affixes("Cube_002") == "Cube"

    def test_strip_lr_prefix(self) -> None:
        assert strip_common_affixes("L.Arm") == "Arm"
        assert strip_common_affixes("R.leg") == "leg"

    def test_strip_lr_suffix(self) -> None:
        assert strip_common_affixes("Arm.L") == "Arm"
        assert strip_common_affixes("Arm_R") == "Arm"

    def test_strip_word_suffix_high(self) -> None:
        assert strip_common_affixes("mesh_high") == "mesh"

    def test_strip_word_suffix_low(self) -> None:
        assert strip_common_affixes("mesh_low") == "mesh"

    def test_strip_word_suffix_left(self) -> None:
        assert strip_common_affixes("arm_left") == "arm"

    def test_strip_word_suffix_right(self) -> None:
        assert strip_common_affixes("arm.right") == "arm"

    def test_plain_name_unchanged(self) -> None:
        assert strip_common_affixes("Spine") == "Spine"

    def test_strip_combined_suffix_and_numerical(self) -> None:
        # The numeric suffix is stripped first, and then the `L.` prefix.
        assert strip_common_affixes("L.Cube.001") == "Cube"

    def test_identical_strings(self) -> None:
        assert levenshtein_distance("abc", "abc") == 0

    def test_empty_strings(self) -> None:
        assert levenshtein_distance("", "") == 0

    def test_one_empty(self) -> None:
        assert levenshtein_distance("abc", "") == 3
        assert levenshtein_distance("", "abc") == 3

    def test_single_substitution(self) -> None:
        assert levenshtein_distance("cat", "bat") == 1

    def test_single_insertion(self) -> None:
        assert levenshtein_distance("abc", "abcd") == 1

    def test_single_deletion(self) -> None:
        assert levenshtein_distance("abcd", "abc") == 1

    def test_known_distance(self) -> None:
        assert levenshtein_distance("kitten", "sitting") == 3
