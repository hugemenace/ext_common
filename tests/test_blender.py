#  ██████╗ ██████╗ ███╗   ███╗███╗   ███╗ ██████╗ ███╗   ██╗
# ██╔════╝██╔═══██╗████╗ ████║████╗ ████║██╔═══██╗████╗  ██║
# ██║     ██║   ██║██╔████╔██║██╔████╔██║██║   ██║██╔██╗ ██║
# ██║     ██║   ██║██║╚██╔╝██║██║╚██╔╝██║██║   ██║██║╚██╗██║
# ╚██████╗╚██████╔╝██║ ╚═╝ ██║██║ ╚═╝ ██║╚██████╔╝██║ ╚████║
#  ╚═════╝ ╚═════╝ ╚═╝     ╚═╝╚═╝     ╚═╝ ╚═════╝ ╚═╝  ╚═══╝
# Extension Common: Shared runtime code for Huge Menace's Blender extensions
# Copyright (C) 2026 Tristan S. & Ian J. (Huge Menace)
# ~~~


import os
import pytest
import zipfile

from pathlib import Path

from ..tooling.lib.smoke import smoke_test


ROOT = Path(__file__).resolve().parent.parent
ADDON = Path(__file__).resolve().parent / "addon"
EXTENSION_ID = "common_probe"
BLENDERS = [variable for variable in ("BLENDER_MIN", "BLENDER_LATEST") if os.environ.get(variable)]


# The probe vendors this repository as its common package, the way every add-on mounts it.
def build_probe(directory: Path) -> Path:
    archive = directory / f"{EXTENSION_ID}.zip"

    with zipfile.ZipFile(archive, "w") as zipped:
        for path in sorted(ADDON.rglob("*")):
            if path.is_file() and "__pycache__" not in path.parts:
                zipped.write(path, path.relative_to(ADDON).as_posix())

        for path in sorted(ROOT.glob("*.py")):
            zipped.write(path, f"common/{path.name}")

    return archive


@pytest.mark.skipif(not BLENDERS, reason="BLENDER_MIN and BLENDER_LATEST aren't set")
@pytest.mark.parametrize("variable", BLENDERS)
def test_the_probe_registers_and_unregisters_cleanly(tmp_path: Path, variable: str) -> None:
    result = smoke_test(os.environ[variable], build_probe(tmp_path), EXTENSION_ID)

    assert result.problems == ()
