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


import os
import bpy
import tempfile

from typing import Optional


# Blender keeps a path that starts with `//` relative to the .blend file. If the file has not
# been saved, `bpy.path.abspath` makes the path relative to Blender's working folder instead.
def is_relative_to_unsaved_file(path: str) -> bool:
    return path.startswith("//") and not bpy.data.filepath


# A relative path is refused until the file is saved, to avoid writing into whichever folder Blender was started from.
#
# A folder can exist and still refuse new files, so a temporary file is written to it
# to check. `os.access` is not used, because it ignores Windows' access control lists.
def prepare_directory(path: str) -> Optional[str]:
    if is_relative_to_unsaved_file(path):
        return f"{path} is relative to the .blend file. Save the file, or choose an absolute folder"

    directory = bpy.path.abspath(path)

    try:
        os.makedirs(directory, exist_ok=True)
    except OSError as error:
        return f"Cannot create {directory}: {error.strerror or error}"

    try:
        with tempfile.TemporaryFile(dir=directory):
            pass
    except OSError as error:
        return f"Cannot write to {directory}: {error.strerror or error}"

    return None
