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
import subprocess

from pathlib import Path

from ..tooling.lib.smoke import smoke_test


ROOT = Path(__file__).resolve().parent.parent
ADDON = Path(__file__).resolve().parent / "addon"
EXTENSION_ID = "common_probe"
REPOSITORY = "user_default"
BLENDERS = [variable for variable in ("BLENDER_MIN", "BLENDER_LATEST") if os.environ.get(variable)]

ENABLE = f"""
import bpy
import addon_utils

addon_utils.enable("bl_ext.{REPOSITORY}.{EXTENSION_ID}", default_set=True)
"""

needs_blender = pytest.mark.skipif(not BLENDERS, reason="BLENDER_MIN and BLENDER_LATEST aren't set")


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


# Installs the probe into a throwaway profile, enables it, then runs the script in the background.
def run_probe(blender: str, directory: Path, script: str) -> subprocess.CompletedProcess[str]:
    environment = {**os.environ, "BLENDER_USER_RESOURCES": str(directory / "profile")}
    install = ["--factory-startup", "--command", "extension", "install-file", "--repo", REPOSITORY]
    subprocess.run([blender, *install, str(build_probe(directory))], env=environment, check=True, capture_output=True)
    arguments = ["--background", "--factory-startup", "--python-exit-code", "1", "--python-expr", ENABLE + script]

    return subprocess.run([blender, *arguments], env=environment, capture_output=True, text=True)


@needs_blender
@pytest.mark.parametrize("variable", BLENDERS)
def test_the_probe_registers_and_unregisters_cleanly(tmp_path: Path, variable: str) -> None:
    result = smoke_test(os.environ[variable], build_probe(tmp_path), EXTENSION_ID)

    assert result.problems == ()


@needs_blender
@pytest.mark.parametrize("variable", BLENDERS)
def test_an_error_prints_its_traceback_in_the_background(tmp_path: Path, variable: str) -> None:
    script = 'print("RESULT", sorted(bpy.ops.wm.common_probe_fail()))\n'
    completed = run_probe(os.environ[variable], tmp_path, script)

    assert completed.returncode == 0, completed.stdout + completed.stderr
    assert "RESULT ['CANCELLED']" in completed.stdout
    assert "RuntimeError: the probe failed on purpose" in completed.stderr


@needs_blender
@pytest.mark.parametrize("variable", BLENDERS)
def test_get_preferences_returns_the_registered_class(tmp_path: Path, variable: str) -> None:
    script = f"""
from bl_ext.{REPOSITORY}.{EXTENSION_ID}.common.preferences import get_preferences
from bl_ext.{REPOSITORY}.{EXTENSION_ID}.modules.preferences.probe_preferences import ProbePreferences

class UnregisteredPreferences(bpy.types.AddonPreferences):
    bl_idname = "unregistered"

print("FOUND", type(get_preferences(ProbePreferences)).__name__)

try:
    get_preferences(UnregisteredPreferences)
except RuntimeError as error:
    print("ERROR", error)
"""
    completed = run_probe(os.environ[variable], tmp_path, script)

    assert completed.returncode == 0, completed.stdout + completed.stderr
    assert "FOUND ProbePreferences" in completed.stdout
    assert f"ERROR bl_ext.{REPOSITORY}.{EXTENSION_ID} has no UnregisteredPreferences registered" in completed.stdout
