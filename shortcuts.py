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


import enum

from collections.abc import Iterable, Iterator


class Key(str, enum.Enum):
    CTRL = "Ctrl"
    ALT = "Alt"
    SHIFT = "Shift"


def describe(description: str, key_overrides: Iterable[tuple[Key, str]] = ()) -> str:
    lines = [description]

    for key, override in key_overrides:
        lines.append(f"{key.value} — {override}")

    return "\n".join(lines)


def shortcut_candidates(label: str) -> Iterator[str]:
    words = ["".join(char for char in word if char.isalpha()) for word in label.split()]
    words = [word for word in words if word]
    position = 0

    while any(position < len(word) for word in words):
        for word in words:
            if position < len(word):
                yield word[position].upper()

        position += 1


def assign_shortcuts(labels: Iterable[tuple[str, str]], reserved: Iterable[str] = ()) -> dict[str, str]:
    taken = set(reserved)
    shortcuts = {}

    for key, label in labels:
        for candidate in shortcut_candidates(label):
            if candidate not in taken:
                taken.add(candidate)
                shortcuts[key] = candidate
                break

    return shortcuts
