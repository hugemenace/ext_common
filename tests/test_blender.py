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
import json
import pytest
import zipfile
import subprocess

from pathlib import Path

from ..tooling.lib.smoke import smoke_test
from .test_analyse_objects import MIRROR_NAMES
from .conftest import FAILING_PATH, REJECTED_PATH, Service


ROOT = Path(__file__).resolve().parent.parent
ADDON = Path(__file__).resolve().parent / "addon"
EXTENSION_ID = "common_probe"
REPOSITORY = "user_default"
SECOND_REPOSITORY = "second"
BLENDERS = [variable for variable in ("BLENDER_MIN", "BLENDER_LATEST") if os.environ.get(variable)]

ENABLE = f"""
import bpy
import addon_utils

addon_utils.enable("bl_ext.{REPOSITORY}.{EXTENSION_ID}", default_set=True)
"""

# `restart` disables and enables the probe without removing it from the
# preferences, as an update does, so Blender keeps the values it stored.
RESTART = f"""
import json

from bl_ext.{REPOSITORY}.{EXTENSION_ID}.modules.preferences import probe_preferences

MODULE = "bl_ext.{REPOSITORY}.{EXTENSION_ID}"


def preferences():
    return bpy.context.preferences.addons[MODULE].preferences


def restart(data=None):
    addon_utils.disable(MODULE, default_set=False)
    probe_preferences.STORE.path().unlink()

    if data is not None:
        probe_preferences.STORE.path().write_text(json.dumps(data))

    addon_utils.enable(MODULE, default_set=False)


def show(label):
    current = preferences()
    print(label, current.mode, sorted(current.flags), current.label, current.count)
"""

COMMON = f"bl_ext.{REPOSITORY}.{EXTENSION_ID}.common"

# `rounded` rounds each value and turns negative zero into zero, so the expected lines stay readable.
GEOMETRY = """
import bmesh

from mathutils import Matrix, Quaternion, Vector


def rounded(vector):
    return tuple(round(value, 4) + 0.0 for value in vector)
"""

needs_blender = pytest.mark.skipif(not BLENDERS, reason="BLENDER_MIN and BLENDER_LATEST aren't set")


# The probe carries this repository as its `common` package, as every extension does.
def build_probe(directory: Path) -> Path:
    archive = directory / f"{EXTENSION_ID}.zip"

    with zipfile.ZipFile(archive, "w") as zipped:
        for path in sorted(ADDON.rglob("*")):
            if path.is_file() and "__pycache__" not in path.parts:
                zipped.write(path, path.relative_to(ADDON).as_posix())

        for path in sorted(ROOT.glob("*.py")):
            zipped.write(path, f"common/{path.name}")

    return archive


def run_probe(blender: str, directory: Path, script: str, online: bool = False) -> subprocess.CompletedProcess[str]:
    environment = {**os.environ, "BLENDER_USER_RESOURCES": str(directory / "profile")}
    install = ["--factory-startup", "--command", "extension", "install-file", "--repo", REPOSITORY]
    subprocess.run([blender, *install, str(build_probe(directory))], env=environment, check=True, capture_output=True)
    access = ["--online-mode"] if online else []
    arguments = [
        "--background", "--factory-startup", *access, "--python-exit-code", "1", "--python-expr", ENABLE + script,
    ]

    return subprocess.run([blender, *arguments], env=environment, capture_output=True, text=True)


@needs_blender
@pytest.mark.parametrize("variable", BLENDERS)
def test_the_probe_registers_and_unregisters_cleanly(tmp_path: Path, variable: str) -> None:
    result = smoke_test(os.environ[variable], build_probe(tmp_path), EXTENSION_ID)

    assert result.problems == ()


@needs_blender
@pytest.mark.parametrize("variable", BLENDERS)
def test_reload_scripts_reloads_the_common_modules(tmp_path: Path, variable: str) -> None:
    script = f"""
import sys

from pathlib import Path

host_path = Path(sys.modules["{COMMON}.host"].__file__)
host_path.write_text(host_path.read_text(encoding="utf-8") + "\\nRELOADED = True\\n", encoding="utf-8")

# If `script.reload` is called from Python, Blender runs this call from a timer, and background Blender quits before
# any timer runs. So the test makes the same call directly.
bpy.utils.load_scripts(reload_scripts=True)

host = sys.modules["{COMMON}.host"]
bootstrap = sys.modules["{COMMON}.bootstrap"]
probe = sys.modules["bl_ext.{REPOSITORY}.{EXTENSION_ID}"]
print("RELOADED", getattr(host, "RELOADED", False))
print("CURRENT", bootstrap.Host is host.Host, type(probe.HOST) is host.Host)
print("ENABLED", addon_utils.check("bl_ext.{REPOSITORY}.{EXTENSION_ID}"))
"""
    completed = run_probe(os.environ[variable], tmp_path, script)

    assert completed.returncode == 0, completed.stdout + completed.stderr
    assert "RELOADED True" in completed.stdout
    assert "CURRENT True True" in completed.stdout
    assert "ENABLED (True, True)" in completed.stdout


@needs_blender
@pytest.mark.parametrize("variable", BLENDERS)
def test_reload_scripts_picks_up_edited_and_added_group_modules(tmp_path: Path, variable: str) -> None:
    script = f"""
import sys

from pathlib import Path

probe = "bl_ext.{REPOSITORY}.{EXTENSION_ID}"
hello = sys.modules[f"{{probe}}.modules.operators.say_hello_operator"]
operators = Path(hello.__file__).parent
greeting = operators.parent / "lib" / "greeting.py"
hello_path = Path(hello.__file__)

greeting.write_text('GREETING = "Hello again"\\n', encoding="utf-8")
hello_source = hello_path.read_text(encoding="utf-8")
hello_path.write_text(hello_source.replace('"Say Hello"', '"Say Hello Again"'), encoding="utf-8")
(operators / "added_operator.py").write_text('''
import bpy


class WM_OT_common_probe_added(bpy.types.Operator):
    bl_idname = "wm.common_probe_added"
    bl_label = "Added"


def register():
    bpy.utils.register_class(WM_OT_common_probe_added)


def unregister():
    bpy.utils.unregister_class(WM_OT_common_probe_added)
''', encoding="utf-8")

bpy.utils.load_scripts(reload_scripts=True)

hello = sys.modules[f"{{probe}}.modules.operators.say_hello_operator"]
print("GREETING", hello.GREETING)
print("LABEL", bpy.types.WM_OT_common_probe_say_hello.bl_label)
print("ADDED", hasattr(bpy.types, "WM_OT_common_probe_added"))
print("ENABLED", addon_utils.check(probe))
"""
    completed = run_probe(os.environ[variable], tmp_path, script)

    assert completed.returncode == 0, completed.stdout + completed.stderr
    assert "GREETING Hello again" in completed.stdout
    assert "LABEL Say Hello Again" in completed.stdout
    assert "ADDED True" in completed.stdout
    assert "ENABLED (True, True)" in completed.stdout


@needs_blender
@pytest.mark.parametrize("variable", BLENDERS)
def test_an_error_cancels_the_operator_cleans_up_and_prints_its_traceback(tmp_path: Path, variable: str) -> None:
    script = f"""
from bl_ext.{REPOSITORY}.{EXTENSION_ID}.modules.operators import fail_operator

print("RESULT", sorted(bpy.ops.wm.common_probe_fail()))
print("CLEANED UP", fail_operator.CLEANED_UP)
"""
    completed = run_probe(os.environ[variable], tmp_path, script)

    assert completed.returncode == 0, completed.stdout + completed.stderr
    assert "RESULT ['CANCELLED']" in completed.stdout
    assert "CLEANED UP ['WM_OT_common_probe_fail']" in completed.stdout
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


@needs_blender
@pytest.mark.parametrize("variable", BLENDERS)
def test_every_check_runs_against_blenders_context(tmp_path: Path, variable: str) -> None:
    script = f"""
import json

from bl_ext.{REPOSITORY}.{EXTENSION_ID}.common import polling

PREFIXES = ("ctx_is_", "ctx_has_", "ctx_all_", "ctx_any_", "ctx_active_object_", "ctx_view_layer_")
CHECKS = [name for name in dir(polling) if name.startswith(PREFIXES)]


def report(label):
    results = {{name: getattr(polling, name)(bpy.context) for name in CHECKS}}
    kinds = sorted({{type(result).__name__ for result in results.values()}})
    modes = polling.get_mode(bpy.context), polling.get_uv_select_mode(bpy.context)
    print(label, json.dumps(results), kinds, *modes)


report("OBJECT")
print("POLL", bpy.ops.wm.common_probe_say_hello.poll())
bpy.ops.object.mode_set(mode="EDIT")
report("EDIT")
bpy.ops.object.mode_set(mode="OBJECT")
bpy.ops.object.select_all(action="DESELECT")
print("DESELECTED", bpy.ops.wm.common_probe_say_hello.poll())
"""
    completed = run_probe(os.environ[variable], tmp_path, script)
    assert completed.returncode == 0, completed.stdout + completed.stderr
    lines = {line.split(" ", 1)[0]: line.split(" ", 1)[1] for line in completed.stdout.splitlines() if " " in line}

    # The factory scene has the default cube selected and active, in object mode with vertex selection.
    object_mode = json.loads(lines["OBJECT"].rsplit(" ", 3)[0])
    assert lines["OBJECT"].endswith("['bool'] OBJECT VERTEX")
    assert object_mode["ctx_is_object_mode"]
    assert object_mode["ctx_has_strict_single_selected_object"]
    assert object_mode["ctx_active_object_of_type"]
    assert object_mode["ctx_has_target_object"]
    assert object_mode["ctx_is_edit_mesh_vertex_mode"]
    assert not object_mode["ctx_is_view_3d"]
    assert lines["POLL"] == "True"

    edit_mode = json.loads(lines["EDIT"].rsplit(" ", 3)[0])
    assert lines["EDIT"].endswith("['bool'] EDIT_MESH VERTEX")
    assert edit_mode["ctx_is_edit_mesh_mode"]
    assert edit_mode["ctx_has_objects_in_mode"]
    assert edit_mode["ctx_has_target_object"]
    assert not edit_mode["ctx_is_object_mode"]
    assert lines["DESELECTED"] == "False"


# Blender's menus cannot be created from Python, so the probe's predict menu is copied into a plain class and drawn
# into a layout that records each item. Selecting the cube updates the depsgraph, which marks the tokens stale.
@needs_blender
@pytest.mark.parametrize("variable", BLENDERS)
def test_the_predict_menu_draws_what_the_context_predicts(tmp_path: Path, variable: str) -> None:
    script = f"""
import json

from bl_ext.{REPOSITORY}.{EXTENSION_ID}.common import predict_engine, predict_menus
from bl_ext.{REPOSITORY}.{EXTENSION_ID}.common.predict_engine import PredictionSettings
from bl_ext.{REPOSITORY}.{EXTENSION_ID}.modules.operators import predict_menu


class Properties:
    def __init__(self, values):
        self.__dict__["values"] = values

    def __setattr__(self, name, value):
        self.values[name] = value


class Layout:
    def __init__(self, items):
        self.items = items
        self.operator_context = None

    def operator(self, idname, text="", icon="NONE"):
        values = {{}}
        self.items.append(["operator", idname, text, self.operator_context, values])

        return Properties(values)

    def menu(self, idname, text="", icon="NONE"):
        self.items.append(["menu", idname, text])

    def label(self, text="", icon="NONE"):
        self.items.append(["label", text])

    def separator(self):
        self.items.append(["separator"])

    def nested(self, kind):
        items = []
        self.items.append([kind, items])

        return Layout(items)

    def box(self):
        return self.nested("box")

    def row(self):
        return self.nested("row")

    def column(self):
        return self.nested("column")


def plain(cls):
    members = {{}}

    for klass in reversed(cls.__mro__):
        if klass.__module__.startswith("bl_ext."):
            members.update({{name: value for name, value in vars(klass).items() if not name.startswith("__")}})

    return type(cls.__name__, (), members)()


menu = plain(predict_menu.COMMON_PROBE_MT_predict)


def draw(label):
    items = []
    menu.layout = Layout(items)
    menu.draw(bpy.context)
    print(label, json.dumps(items))


def runs(label):
    print(label, json.dumps(predict_menu.RUNS))


bpy.ops.object.select_all(action="DESELECT")
bpy.context.view_layer.update()
draw("NOTHING")
draw("AGAIN")
runs("RUNS_BEFORE")
bpy.context.view_layer.objects.active.select_set(True)
bpy.context.view_layer.update()
draw("SELECTED")
runs("RUNS_AFTER")
predict_menu.SETTINGS["settings"] = PredictionSettings(automatic_limits=False, limits={{"OBJECT": 0}})
draw("SKIPPED")
predict_menu.SETTINGS["settings"] = PredictionSettings(enabled=False, collapse_submenus=False, show_pinned_items=False)
draw("OFF")
predict_menu.SETTINGS["settings"] = PredictionSettings(automatic_limits=False)
items = []
groups = predict_menus.mode_groups(predict_menu.COMMON_PROBE_MT_predict.groups, "OBJECT")
settings = predict_menu.SETTINGS["settings"]
predict_menus.draw_predictions_into(Layout(items), bpy.context, predict_menu.PREDICTORS, groups, settings)
print("INLINE", json.dumps(items))
items = []
off = PredictionSettings(enabled=False)
predict_menus.draw_predictions_into(Layout(items), bpy.context, predict_menu.PREDICTORS, groups, off)
print("INLINE_OFF", json.dumps(items))
predict_menu.FAILING["failing"] = True
predict_engine.reset()
draw("FAILED")
predict_menu.FAILING["failing"] = False
print("OBJECT_COUNT", predict_engine.element_count(bpy.context, "OBJECT"), len(bpy.context.view_layer.objects))
bpy.ops.object.mode_set(mode="EDIT")
print("EDIT_COUNT", predict_engine.element_count(bpy.context, "EDIT_MESH"))
draw("EDIT")
bpy.ops.object.mode_set(mode="OBJECT")
"""
    completed = run_probe(os.environ[variable], tmp_path, script)
    assert completed.returncode == 0, completed.stdout + completed.stderr
    lines = {line.split(" ", 1)[0]: line.split(" ", 1)[1] for line in completed.stdout.splitlines() if " " in line}
    labels = ("NOTHING", "AGAIN", "SELECTED", "SKIPPED", "OFF", "FAILED", "EDIT")
    drawn = {label: json.loads(lines[label]) for label in labels}
    hello = "wm.common_probe_say_hello"
    pinned = ["operator", hello, "Pinned", "EXEC_DEFAULT", {}]
    footer = [["separator"], ["menu", "COMMON_PROBE_MT_main", "Footer..."]]
    collapsed = [
        ["separator"], ["menu", "COMMON_PROBE_MT_main", "Probe..."], ["menu", "COMMON_PROBE_MT_main", "Drawn..."],
    ]

    assert drawn["NOTHING"] == drawn["AGAIN"] == [
        pinned, ["separator"], ["separator"], ["operator", hello, "Hello Nothing", "EXEC_DEFAULT", {}], *collapsed,
        *footer,
    ]
    assert json.loads(lines["RUNS_BEFORE"]) == ["OBJECT"]
    assert drawn["SELECTED"] == [
        pinned, ["separator"], ["separator"], ["operator", hello, "Selected", "EXEC_DEFAULT", {}], ["separator"],
        ["menu", "COMMON_PROBE_MT_main", "Main Menu"], *collapsed, *footer,
    ]
    assert json.loads(lines["RUNS_AFTER"]) == ["OBJECT", "OBJECT"]
    assert drawn["SKIPPED"] == [
        pinned, ["separator"], ["label", "Predictions Skipped"], ["separator"], ["separator"],
        ["operator", hello, "Hello Skipped", "EXEC_DEFAULT", {}], ["separator"], pinned, ["label", "Drawn"], *footer,
    ]
    assert drawn["OFF"] == [pinned, ["label", "Drawn"], *footer]
    assert json.loads(lines["INLINE"]) == [
        ["box", [["row", [["column", [["operator", hello, "Selected", "EXEC_DEFAULT", {}]]]]]]],
    ]
    assert json.loads(lines["INLINE_OFF"]) == [["box", [["label", "Predictions Off"]]]]

    # Only Windows has a console window, and the tests run on Linux, so there is no button to open it.
    assert drawn["FAILED"] == [pinned, ["separator"], ["label", "Predictions Failed"], *collapsed, *footer]
    assert lines["OBJECT_COUNT"] == "3 3"
    assert lines["EDIT_COUNT"] == "12"
    assert drawn["EDIT"] == [["operator", hello, "Hello Cube", "EXEC_DEFAULT", {}], *footer]


# The analyser gives `OBJECTS::TARGET_HAS_MIRROR_AFFIX` for the names in `MIRROR_NAMES` that Select
# Mirror flips, so each pair of names is selected here with `object.select_mirror`. `Cube.001` has
# no side, so the analyser does not give the token, but Select Mirror still selects `Cube`.
@needs_blender
@pytest.mark.parametrize("variable", BLENDERS)
def test_select_mirror_selects_the_mirrored_names(tmp_path: Path, variable: str) -> None:
    pairs = [*MIRROR_NAMES, ("Cube.001", "Cube", True)]
    script = f"""
import json

for active, other in {[(active, other) for active, other, _ in pairs]!r}:
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj)

    for name in (active, other):
        if name is not None:
            bpy.context.scene.collection.objects.link(bpy.data.objects.new(name, None))

    bpy.context.view_layer.update()
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = bpy.data.objects[active]
    bpy.data.objects[active].select_set(True)
    bpy.ops.object.select_mirror(extend=True)
    print("MIRRORED", json.dumps([active, other, other is not None and bpy.data.objects[other].select_get()]))
"""
    completed = run_probe(os.environ[variable], tmp_path, script)
    assert completed.returncode == 0, completed.stdout + completed.stderr
    mirrored = [
        json.loads(line.split(" ", 1)[1]) for line in completed.stdout.splitlines() if line.startswith("MIRRORED ")
    ]

    assert mirrored == [[active, other, selected] for active, other, selected in pairs]


# Blender filters the `type` values when the operator's properties are set, so each value is
# set on the properties the operator last ran with, in every select mode the tables have.
@needs_blender
@pytest.mark.parametrize("variable", BLENDERS)
def test_select_similar_types_are_the_ones_blender_accepts(tmp_path: Path, variable: str) -> None:
    script = f"""
from bl_ext.{REPOSITORY}.{EXTENSION_ID}.common import polling

tool_settings = bpy.context.tool_settings
island_toggle = hasattr(tool_settings, "use_uv_select_island")
bpy.ops.object.mode_set(mode="EDIT")


def accepted(idname):
    properties = bpy.context.window_manager.operator_properties_last(idname)
    accepted = set()

    for item in properties.bl_rna.properties["type"].enum_items:
        try:
            properties.type = item.identifier
            accepted.add(item.identifier)
        except TypeError:
            pass

    return accepted


def check(idname):
    expected = polling.select_similar_types(bpy.context, idname)
    print("CHECKED" if accepted(idname) == expected else "MISMATCH", idname, sorted(expected))


for flags in ((True, False, False), (False, True, False), (False, False, True)):
    tool_settings.mesh_select_mode = flags
    check("mesh.select_similar")

    tool_settings.use_uv_select_sync = True
    check("uv.select_similar")
    tool_settings.use_uv_select_sync = False

for mode in ("VERTEX", "EDGE", "FACE") if island_toggle else ("VERTEX", "EDGE", "FACE", "ISLAND"):
    tool_settings.uv_select_mode = mode
    check("uv.select_similar")

if island_toggle:
    tool_settings.use_uv_select_island = True
    check("uv.select_similar")
"""
    completed = run_probe(os.environ[variable], tmp_path, script)
    assert completed.returncode == 0, completed.stdout + completed.stderr
    checked = [line for line in completed.stdout.splitlines() if line.startswith(("CHECKED", "MISMATCH"))]

    assert len(checked) == 10, completed.stdout
    assert all(line.startswith("CHECKED") for line in checked), "\n".join(checked)


@needs_blender
@pytest.mark.parametrize("variable", BLENDERS)
def test_the_store_captures_values_kept_under_earlier_names(tmp_path: Path, variable: str) -> None:
    script = """
current = preferences()
raw = current.bl_system_properties_get(do_create=True) if hasattr(current, "bl_system_properties_get") else current
raw["earlier_mode"] = 1
raw["earlier_flags"] = 5
restart()
show("RAW")
print("SAVED", json.loads(probe_preferences.STORE.path().read_text())["preferences"]["mode"])

restart({"filepaths": ["kept"], "slots": {"earlier_mode": "OLD_B", "label": "From slots"}})
show("SECTIONS")
saved = json.loads(probe_preferences.STORE.path().read_text())
print("FILE", sorted(saved), saved["filepaths"], saved["preferences"]["label"])
"""
    completed = run_probe(os.environ[variable], tmp_path, RESTART + script)

    assert completed.returncode == 0, completed.stdout + completed.stderr
    assert "RAW C ['X', 'Z'] Hello 3" in completed.stdout
    assert "SAVED C" in completed.stdout
    assert "SECTIONS B ['X', 'Z'] From slots 3" in completed.stdout
    assert "FILE ['filepaths', 'preferences', 'schema', 'slots'] ['kept'] From slots" in completed.stdout


@needs_blender
@pytest.mark.parametrize("variable", BLENDERS)
def test_the_store_loads_what_fits_and_saves_changes(tmp_path: Path, variable: str) -> None:
    script = """
restart({"preferences": {"mode": "MISSING", "count": "text", "label": "Fits", "removed": 1}})
show("LOADED")
print("UPDATES", probe_preferences.UPDATES, bpy.app.timers.is_registered(probe_preferences.STORE._timer))

preferences().label = "Changed"
print("CHANGED", probe_preferences.UPDATES, bpy.app.timers.is_registered(probe_preferences.STORE._timer))

addon_utils.disable(MODULE, default_set=False)
saved = json.loads(probe_preferences.STORE.path().read_text())
print("DISABLED", bpy.app.timers.is_registered(probe_preferences.STORE._timer), saved["preferences"]["label"])
"""
    completed = run_probe(os.environ[variable], tmp_path, RESTART + script)

    assert completed.returncode == 0, completed.stdout + completed.stderr
    assert "LOADED A ['Y'] Fits 3" in completed.stdout
    assert "UPDATES [] False" in completed.stdout
    assert "CHANGED ['label'] True" in completed.stdout
    assert "DISABLED False Changed" in completed.stdout


@needs_blender
@pytest.mark.parametrize("variable", BLENDERS)
def test_an_extension_enabled_for_one_session_has_preferences_and_leaves_none_behind(
    tmp_path: Path, variable: str,
) -> None:
    script = """
addon_utils.disable(MODULE, default_set=True)
print("BEFORE", MODULE in bpy.context.preferences.addons)

addon_utils.enable(MODULE, default_set=False)
print("ENABLED", addon_utils.check(MODULE)[1], MODULE in bpy.context.preferences.addons)
show("PREFERENCES")
print("COUNTED", bpy.ops.wm.common_probe_count())

addon_utils.disable(MODULE, default_set=False)
print("DISABLED", addon_utils.check(MODULE)[1], MODULE in bpy.context.preferences.addons)
"""
    completed = run_probe(os.environ[variable], tmp_path, RESTART + script)

    assert completed.returncode == 0, completed.stdout + completed.stderr
    assert "BEFORE False" in completed.stdout
    assert "ENABLED True True" in completed.stdout
    assert "PREFERENCES A ['Y'] Hello 3" in completed.stdout
    assert "COUNTED {'FINISHED'}" in completed.stdout
    assert "DISABLED False False" in completed.stdout


@needs_blender
@pytest.mark.parametrize("variable", BLENDERS)
def test_a_new_version_waits_for_a_restart_after_another_loaded(tmp_path: Path, variable: str) -> None:
    script = f"""
import os

from pathlib import Path
from bl_ext.{REPOSITORY}.{EXTENSION_ID}.common import bootstrap

PATH = Path(bpy.utils.user_resource("CONFIG")) / "{EXTENSION_ID}_version.json"


def reenable(label, recorded=None):
    addon_utils.disable(MODULE, default_set=False)

    if recorded is not None:
        PATH.write_text(json.dumps(recorded))

    addon_utils.enable(MODULE, default_set=False)
    groups = [group.__name__.rpartition(".")[2] for group in bootstrap._registered]
    operator = hasattr(bpy.types, "WM_OT_{EXTENSION_ID}_say_hello")
    print(label, bootstrap.restart_pending(), groups, operator, PATH.read_text())


prerelease = {{"version": (1, 2, 3), "hash": None, "rev": 4}}
print("VERSIONS", bootstrap.version_string(prerelease))
print("PROCESS", os.getpid())
reenable("FIRST")
reenable("UPDATED", {{"version": "0.9.0", "hash": None, "process": os.getpid()}})
reenable("AGAIN")
reenable("RESTARTED", {{"version": "0.9.0", "hash": None, "process": 0}})
"""
    completed = run_probe(os.environ[variable], tmp_path, RESTART + script)

    assert completed.returncode == 0, completed.stdout + completed.stderr
    process = next(line.split()[1] for line in completed.stdout.splitlines() if line.startswith("PROCESS "))
    full = "['native', 'preferences', 'lib', 'operators', 'postload'] True"
    current = f'{{"version": "1.0.0", "hash": null, "process": {process}}}'
    earlier = f'{{"version": "0.9.0", "hash": null, "process": {process}}}'
    assert "VERSIONS 1.2.3-rev4" in completed.stdout
    assert f"FIRST False {full} {current}" in completed.stdout
    assert f"UPDATED True ['preferences', 'postload'] False {earlier}" in completed.stdout
    assert "Restart Blender to finish loading 1.0.0" in completed.stdout
    assert f"AGAIN True ['preferences', 'postload'] False {earlier}" in completed.stdout
    assert f"RESTARTED False {full} {current}" in completed.stdout


@needs_blender
@pytest.mark.parametrize("variable", BLENDERS)
def test_the_keymap_removes_only_its_own_items_and_keeps_the_users_changes(tmp_path: Path, variable: str) -> None:
    script = f"""
from bl_ext.{REPOSITORY}.{EXTENSION_ID}.common import keymaps
from bl_ext.{REPOSITORY}.{EXTENSION_ID}.modules.lib.keymap import BINDINGS

WINDOW_MANAGER = bpy.context.window_manager


def report(label):
    WINDOW_MANAGER.keyconfigs.update()

    for binding in BINDINGS:
        item = keymaps.user_keymap_item(binding)
        bound = None if item is None else (item.type, bool(item.shift), item.active)
        print(label, binding.label, binding.keymap, bound)

    items = WINDOW_MANAGER.keyconfigs.addon.keymaps["Object Mode"].keymap_items
    print(label, "ADDON", sorted((item.idname, getattr(item.properties, "name", "")) for item in items))


other = WINDOW_MANAGER.keyconfigs.addon.keymaps["Object Mode"].keymap_items.new("wm.call_menu", "F8", "PRESS")
other.properties.name = "VIEW3D_MT_add"
report("ENABLED")
# In Blender 4.5, disabling the extension loses the user's changes to bindings of the extension's own operators, so this
# edits the binding of a built-in operator instead.
edited = keymaps.user_keymap_item(BINDINGS[1])
edited.type = "F9"
edited.active = False
# Blender only records the user's changes when the keyconfigs are updated. A running session does this on every
# event, so the script updates them by hand.
WINDOW_MANAGER.keyconfigs.update()
addon_utils.disable(MODULE, default_set=False)
report("DISABLED")
addon_utils.enable(MODULE, default_set=False)
report("REENABLED")
keymaps.register([keymaps.Binding("Missing", "wm.common_probe_say_hello", "No Such Keymap", "F8")])
"""
    completed = run_probe(os.environ[variable], tmp_path, RESTART + script)

    assert completed.returncode == 0, completed.stdout + completed.stderr
    other = "('wm.call_menu', 'VIEW3D_MT_add')"
    both = f"[('wm.call_menu', 'COMMON_PROBE_MT_main'), {other}, ('wm.common_probe_say_hello', '')]"
    assert "ENABLED Say Hello Object Mode ('F8', True, True)" in completed.stdout
    assert "ENABLED Probe Menu Object Mode ('F8', False, True)" in completed.stdout
    assert "ENABLED Probe Menu Mesh ('F8', False, True)" in completed.stdout
    assert f"ENABLED ADDON {both}" in completed.stdout
    assert "DISABLED Say Hello Object Mode None" in completed.stdout
    assert "DISABLED Probe Menu Object Mode None" in completed.stdout
    assert "DISABLED Probe Menu Mesh None" in completed.stdout
    assert f"DISABLED ADDON [{other}]" in completed.stdout
    assert "REENABLED Probe Menu Object Mode ('F9', False, False)" in completed.stdout
    assert "REENABLED Probe Menu Mesh ('F8', False, True)" in completed.stdout
    assert f"REENABLED ADDON {both}" in completed.stdout
    assert "Blender has no No Such Keymap keymap for Missing" in completed.stdout


@needs_blender
@pytest.mark.parametrize("variable", BLENDERS)
def test_bindings_on_one_operator_keep_apart_and_a_preference_switches_them(tmp_path: Path, variable: str) -> None:
    script = f"""
from bl_ext.{REPOSITORY}.{EXTENSION_ID}.common import keymaps

WINDOW_MANAGER = bpy.context.window_manager
PIE = {{"on": False}}
MENU = {{"name": "COMMON_PROBE_MT_main"}}
BINDINGS = (
    keymaps.Binding("Press", "wm.call_menu", "Object Mode", "F6", properties=MENU, active=lambda: not PIE["on"]),
    keymaps.Binding("Twice", "wm.call_menu", "Object Mode", "F6", "DOUBLE_CLICK", properties=MENU),
    keymaps.Binding("Shift", "wm.call_menu", "Object Mode", "F6", modifiers={{"shift": True}}, properties=MENU),
    keymaps.Binding("Pie", "wm.call_menu_pie", "Object Mode", "F6", properties=MENU, active=lambda: PIE["on"]),
)


def report(label):
    WINDOW_MANAGER.keyconfigs.update()

    for binding in BINDINGS:
        item = keymaps.user_keymap_item(binding)
        print(label, binding.label, None if item is None else (item.type, item.value, bool(item.shift), item.active))


keymaps.register(BINDINGS)
report("REGISTERED")
keymaps.user_keymap_item(BINDINGS[1]).type = "F7"
report("MOVED")
PIE["on"] = True
keymaps.refresh()
report("PIE")
PIE["on"] = False
keymaps.refresh()
report("MENU")
"""
    completed = run_probe(os.environ[variable], tmp_path, RESTART + script)

    assert completed.returncode == 0, completed.stdout + completed.stderr
    assert "REGISTERED Press ('F6', 'PRESS', False, True)" in completed.stdout
    assert "REGISTERED Twice ('F6', 'DOUBLE_CLICK', False, True)" in completed.stdout
    assert "REGISTERED Shift ('F6', 'PRESS', True, True)" in completed.stdout
    assert "REGISTERED Pie ('F6', 'PRESS', False, False)" in completed.stdout
    assert "MOVED Twice ('F7', 'DOUBLE_CLICK', False, True)" in completed.stdout
    assert "MOVED Shift ('F6', 'PRESS', True, True)" in completed.stdout
    assert "PIE Press ('F6', 'PRESS', False, False)" in completed.stdout
    assert "PIE Twice ('F7', 'DOUBLE_CLICK', False, True)" in completed.stdout
    assert "PIE Pie ('F6', 'PRESS', False, True)" in completed.stdout
    assert "MENU Press ('F6', 'PRESS', False, True)" in completed.stdout
    assert "MENU Pie ('F6', 'PRESS', False, False)" in completed.stdout


@needs_blender
@pytest.mark.parametrize("variable", BLENDERS)
def test_the_ui_offers_tabs_a_reload_hint_the_manifests_credits_links_and_titles(tmp_path: Path, variable: str) -> None:
    script = f"""
from bl_ext.{REPOSITORY}.{EXTENSION_ID} import HOST
from bl_ext.{REPOSITORY}.{EXTENSION_ID}.common import ui, bootstrap

tab = preferences().bl_rna.properties["tab"]
print("TABS", list(tab.enum_items.keys()), preferences().tab, tab.is_skip_save)
print("RELOAD", bootstrap.reload_pending())
preferences().enabled = False
print("CHANGED", bootstrap.reload_pending())
addon_utils.disable(MODULE, default_set=False)
addon_utils.enable(MODULE, default_set=False)
print("REENABLED", bootstrap.reload_pending())
manifest = ui._manifest()
print("ABOUT", manifest["tagline"], ui.credits(manifest))
print("OTHER", ui.credits({{"license": ["SPDX:MIT"]}}))
print("TITLES", ui.menu_title(HOST), "/", ui.menu_title(HOST, "Menu"), "/", ui.sidebar_tab(HOST))
print("LINKS", [(link.label, link.icon, link.url) for link in ui.links(HOST)])
print("PATREON", ui.patreon_message(HOST))
"""
    completed = run_probe(os.environ[variable], tmp_path, RESTART + script)

    assert completed.returncode == 0, completed.stdout + completed.stderr
    credits = "['Released under the GNU General Public License v3.0 or later', 'Copyright © 2026 Huge Menace']"
    assert "TABS ['GENERAL', 'KEYMAP', 'ABOUT'] GENERAL True" in completed.stdout
    assert "RELOAD False" in completed.stdout
    assert "CHANGED True" in completed.stdout
    assert "REENABLED False" in completed.stdout
    assert f"ABOUT Exercises the shared runtime code inside Blender {credits}" in completed.stdout
    assert "OTHER ['Released under the MIT']" in completed.stdout
    assert "TITLES Common Probe / Menu · Common Probe / Common Probe" in completed.stdout
    links = [
        ("Documentation", "HELP", "https://example.com/docs"),
        ("Discord", "COMMUNITY", "https://www.hugemenace.co/discord"),
        ("YouTube", "URL", "https://www.hugemenace.co/youtube"),
    ]
    assert f"LINKS {links}" in completed.stdout
    message = [
        "Love Common Probe and the other tools and content we share?",
        "Consider joining us on Patreon — it helps support the work behind it all.",
    ]
    assert f"PATREON {message}" in completed.stdout


@needs_blender
@pytest.mark.parametrize("variable", BLENDERS)
def test_settings_build_their_properties_and_draw_as_labelled_rows(tmp_path: Path, variable: str) -> None:
    script = """
import json


class Layout:
    def __init__(self, drawn):
        self.drawn = drawn
        self.enabled = True

    def label(self, text="", icon="NONE"):
        self.drawn.append(["label", text, icon])

    def box(self):
        return self

    def column(self):
        return self

    def separator(self):
        self.drawn.append(["separator"])

    def split(self, factor):
        row = Layout(self.drawn)
        self.drawn.append(["split", factor])

        return row

    def prop(self, data, name, text=None):
        self.drawn.append(["prop", name, text, self.enabled])


properties = preferences().bl_rna.properties
built = {}
for name in ("enable_predictions", "auto_prediction_max_time", "capped", "speed", "shape"):
    prop = properties[name]
    entry = {"name": prop.name, "description": prop.description, "default": prop.default}
    if prop.type in {"INT", "FLOAT"}:
        entry["range"] = [round(prop.hard_min, 4), round(prop.hard_max, 4), round(prop.soft_max, 4)]
    if prop.type == "ENUM":
        entry["items"] = list(prop.enum_items.keys())
    built[name] = entry
print("BUILT", json.dumps(built))

preferences().enable_predictions = False
print("UPDATES", probe_preferences.UPDATES)

drawn = []
preferences().enable_auto_prediction_threshold = False
probe_preferences.draw_general(Layout(drawn), preferences())
print("DRAWN", json.dumps(drawn[7:]))
"""
    completed = run_probe(os.environ[variable], tmp_path, RESTART + script)

    assert completed.returncode == 0, completed.stdout + completed.stderr
    built = {
        "enable_predictions": {
            "name": "Context-Aware Predictions",
            "description": "List the tools that fit the selection at the top of the menu",
            "default": True,
        },
        "auto_prediction_max_time": {
            "name": "Time Limit (ms)",
            "description": "How long the predictions can take before scenes of that size are skipped, in milliseconds",
            "default": 250,
            "range": [50, 2147483647, 5000],
        },
        "capped": {"name": "Capped", "description": "A limit with a hard maximum", "default": 4, "range": [1, 8, 8]},
        "speed": {
            "name": "Speed", "description": "An amount with a hard range", "default": 0.5, "range": [0.1, 2.0, 2.0],
        },
        "shape": {
            "name": "Shape", "description": "A choice of shapes", "default": "SQUARE", "items": ["ROUND", "SQUARE"],
        },
    }
    rows = [
        ["split", 0.4], ["label", "Context-Aware Predictions", "NONE"], ["prop", "enable_predictions", "", True],
        ["split", 0.4], ["label", "Automatic Skipping", "NONE"], ["prop", "enable_auto_prediction_threshold", "", True],
        ["split", 0.4], ["label", "Time Limit (ms)", "NONE"], ["prop", "auto_prediction_max_time", "", False],
    ]
    built_rows = [
        ["split", 0.4], ["label", "Capped", "NONE"], ["prop", "capped", "", True],
        ["split", 0.4], ["label", "Speed", "NONE"], ["prop", "speed", "", True],
        ["split", 0.4], ["label", "Shape", "NONE"], ["prop", "shape", "", True],
    ]
    drawn = [
        ["label", "Predictions", "SHADERFX"], *rows, ["separator"],
        ["label", "Built", "PROPERTIES"], *built_rows, ["separator"],
    ]
    assert f"BUILT {json.dumps(built)}" in completed.stdout
    assert "UPDATES ['toggle']" in completed.stdout
    assert f"DRAWN {json.dumps(drawn)}" in completed.stdout


@needs_blender
@pytest.mark.parametrize("variable", BLENDERS)
def test_the_plane_circle_and_polygon_helpers_give_the_worked_answers(tmp_path: Path, variable: str) -> None:
    script = f"""
from math import pi
from {COMMON} import planes, circles, polygons, view_space, arrangements

plane = planes.plane_from_matrix(Matrix.Translation((1.0, 2.0, 3.0)))
print("PLANE", rounded(plane.origin), rounded(plane.normal), rounded(plane.tangent))
print("BITANGENT", rounded(planes.plane_bitangent(plane)))
print("PROJECTED", rounded(planes.project_onto_plane(plane, Vector((5.0, 5.0, 9.0)))))
down, up, across = Vector((0.0, 0.0, -1.0)), Vector((0.0, 0.0, 1.0)), Vector((1.0, 0.0, 0.0))
hits = [planes.ray_plane_intersection(plane, Vector((0.0, 0.0, 10.0)), direction) for direction in (down, up, across)]
print("RAYS", [None if hit is None else rounded(hit) for hit in hits])
print("OFFSET", rounded(planes.offset_plane(plane, 2.0).origin))
rotated = planes.rotate_plane(plane, across, pi / 2)
print("ROTATED", rounded(rotated.normal), rounded(rotated.tangent), rounded(planes.plane_rotation(plane)))
facing = planes.plane_facing_view(Vector(), Quaternion(across, pi / 2))
print("FACING", rounded(facing.normal), rounded(facing.tangent))
three = planes.plane_from_three_points(Vector(), across, Vector((0.0, 1.0, 0.0)), down)
collinear = planes.plane_from_three_points(Vector(), across, across * 2, down)
print("THREE", rounded(three.origin), rounded(three.normal), collinear)

print("CIRCUMCENTER", rounded(circles.circumcenter(across, Vector((0.0, 1.0, 0.0)), -across)))
print("CIRCLE", rounded(circles.circle_point(Vector(), across, up, 2.0, pi / 2)))

square = [Vector(point) for point in ((0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0))]
top = Quaternion()
print("LEADING", view_space.leading_point(square, top), round(view_space.leading_score(square[1], top), 4))
print("WINDING", view_space.winds_counter_clockwise(square, top), view_space.winds_counter_clockwise(square[::-1], top))


def inside_l(point):
    return (0 <= point.x <= 1 and 0 <= point.y <= 4) or (0 <= point.x <= 4 and 0 <= point.y <= 1)


# The average of an L shape's corners lies outside the shape, so the centre on the plane must be a different point.
outline = [Vector(point) for point in ((0, 0, 0), (4, 0, 0), (4, 1, 0), (1, 1, 0), (1, 4, 0), (0, 4, 0))]
center = polygons.polygon_center_on_plane(outline, Vector(), up)
median = sum(outline, Vector()) / len(outline)
print("CENTER", inside_l(center), inside_l(median), round(center.z, 4) + 0.0)
print("SHORT", polygons.polygon_center_on_plane(outline[:2], Vector(), up))

corners = [Vector(point) for point in ((0, 0, 0), (2, 0, 0), (2, 2, 0), (0, 2, 0))]
edges = [*arrangements.loop_pairs(range(4)), (0, 2), (1, 3)]
axes = (across, Vector((0.0, 1.0, 0.0)))
filled = arrangements.resolve_arrangement(corners, edges, axes, 1.0, True)
print("FILLED", len(filled.points), rounded(filled.points[-1]), len(filled.edges), [len(face) for face in filled.faces])
lines = arrangements.resolve_arrangement(corners, edges, axes, 1.0, False)
print("LINES", len(lines.points), len(lines.edges), lines.faces, arrangements.loop_pairs([0, 1, 2]))
"""
    completed = run_probe(os.environ[variable], tmp_path, GEOMETRY + script)

    assert completed.returncode == 0, completed.stdout + completed.stderr
    assert "PLANE (1.0, 2.0, 3.0) (0.0, 0.0, 1.0) (1.0, 0.0, 0.0)" in completed.stdout
    assert "BITANGENT (0.0, 1.0, 0.0)" in completed.stdout
    assert "PROJECTED (5.0, 5.0, 3.0)" in completed.stdout
    assert "RAYS [(0.0, 0.0, 3.0), None, None]" in completed.stdout
    assert "OFFSET (1.0, 2.0, 5.0)" in completed.stdout
    assert "ROTATED (0.0, -1.0, 0.0) (1.0, 0.0, 0.0) (1.0, 0.0, 0.0, 0.0)" in completed.stdout
    assert "FACING (0.0, -1.0, 0.0) (1.0, 0.0, 0.0)" in completed.stdout
    assert "THREE (0.3333, 0.3333, 0.0) (0.0, 0.0, -1.0) None" in completed.stdout
    assert "CIRCUMCENTER (0.0, 0.0, 0.0)" in completed.stdout
    assert "CIRCLE (0.0, 2.0, 0.0)" in completed.stdout
    assert "LEADING 3 1.0" in completed.stdout
    assert "WINDING True False" in completed.stdout
    assert "CENTER True False 0.0" in completed.stdout
    assert "SHORT None" in completed.stdout
    assert "FILLED 5 (1.0, 1.0, 0.0) 8 [3, 3, 3, 3]" in completed.stdout
    assert "LINES 5 8 () [(0, 1), (1, 2), (2, 0)]" in completed.stdout


@needs_blender
@pytest.mark.parametrize("variable", BLENDERS)
def test_prepare_directory_creates_the_folder_or_says_why_it_cannot(tmp_path: Path, variable: str) -> None:
    script = f"""
import os
from {COMMON} import files

root = {str(tmp_path / "folders")!r}
print("UNSAVED", files.prepare_directory("//textures/"))
print("RELATIVE", files.is_relative_to_unsaved_file("//textures/"), files.is_relative_to_unsaved_file(root))
nested = os.path.join(root, "new", "nested")
print("CREATED", files.prepare_directory(nested), os.path.isdir(nested))
locked = os.path.join(root, "locked")
os.makedirs(locked)
os.chmod(locked, 0o500)
print("LOCKED", files.prepare_directory(locked) == f"Cannot write to {{locked}}: Permission denied")
print("BELOW LOCKED", files.prepare_directory(os.path.join(locked, "inner")).startswith("Cannot create"))
os.chmod(locked, 0o700)
blend = os.path.join(root, "scene.blend")
bpy.ops.wm.save_as_mainfile(filepath=blend)
print("SAVED", files.prepare_directory("//textures/"), os.path.isdir(os.path.join(root, "textures")))
print("RELATIVE SAVED", files.is_relative_to_unsaved_file("//textures/"))
"""
    completed = run_probe(os.environ[variable], tmp_path, script)

    assert completed.returncode == 0, completed.stdout + completed.stderr
    assert "UNSAVED //textures/ is relative to the .blend file. Save the file, or choose an absolute folder" in (
        completed.stdout
    )
    assert "RELATIVE True False" in completed.stdout
    assert "CREATED None True" in completed.stdout
    assert "LOCKED True" in completed.stdout
    assert "BELOW LOCKED True" in completed.stdout
    assert "SAVED None True" in completed.stdout
    assert "RELATIVE SAVED False" in completed.stdout


@needs_blender
@pytest.mark.parametrize("variable", BLENDERS)
def test_lengths_and_angles_follow_the_scenes_units(tmp_path: Path, variable: str) -> None:
    script = f"""
from math import pi
from {COMMON} import units

settings = bpy.context.scene.unit_settings
print("METERS", units.format_length(1.5), units.parse_length("2.5"))
settings.length_unit = "MILLIMETERS"
print("MILLIMETERS", units.format_length(0.0126), round(units.parse_length("12.5"), 6))

try:
    units.parse_length("33..")
except ValueError as error:
    print("INVALID", error)

settings.length_unit = "KILOMETERS"
print("KILOMETERS", units.format_length(0.5), units.format_length(1e-12))
settings.length_unit = "METERS"
settings.scale_length = 2.0
print("SCALED", units.format_length(1.0), units.parse_length("2"))
settings.system = "IMPERIAL"
settings.length_unit = "INCHES"
print("INCHES", units.format_length(0.0508), round(units.parse_length("2"), 6))
settings.system = "NONE"
print("NONE", units.format_length(1.5), units.parse_length("3"))
print("DEGREES", units.format_angle(pi / 2), round(units.parse_angle("45"), 4))
settings.system_rotation = "RADIANS"
print("RADIANS", units.format_angle(pi / 2), units.parse_angle("1"))
print("AGO", *(units.format_time_ago(seconds) for seconds in (5, 125, 3600, 7300, 86400, 200000)), sep=" | ")
"""
    completed = run_probe(os.environ[variable], tmp_path, script)

    assert completed.returncode == 0, completed.stdout + completed.stderr
    assert "METERS 1.50m 2.5" in completed.stdout
    assert "MILLIMETERS 13mm 0.0125" in completed.stdout
    assert "INVALID 33.." in completed.stdout
    assert "KILOMETERS 0.000500km 0.00km" in completed.stdout
    assert "SCALED 2.00m 1.0" in completed.stdout
    assert 'INCHES 4.0" 0.0254' in completed.stdout
    assert "NONE 3 1.5" in completed.stdout
    assert "DEGREES 90.0° 0.7854" in completed.stdout
    assert "RADIANS 1.5708 rad 1.0" in completed.stdout
    assert "AGO | 5s ago | 2 min ago | 1 hr ago | 2 hrs ago | 1 day ago | 2 days ago" in completed.stdout


@needs_blender
@pytest.mark.parametrize("variable", BLENDERS)
def test_typed_lengths_and_angles_can_name_their_own_units(tmp_path: Path, variable: str) -> None:
    script = f"""
from {COMMON} import units

def parsed(parse, texts):
    values = []

    for text in texts:
        try:
            values.append(round(parse(text), 6))
        except ValueError:
            values.append("invalid")

    return " ".join(str(value) for value in values)

settings = bpy.context.scene.unit_settings
lengths = ["5mm", "5MM", "2", "-1'6\\"", "1ft6in", "3inches", "1yd", "2cm1mm"]
lengths += ["5mm.", "5i", "5mm3", "inf", "1e3", "--5"]
settings.system = "IMPERIAL"
settings.length_unit = "INCHES"
print("INCHES", parsed(units.parse_length, lengths))
settings.system = "METRIC"
settings.length_unit = "MILLIMETERS"
settings.scale_length = 0.5
print("SCALED", parsed(units.parse_length, ["5mm", "5"]))
settings.scale_length = 1.0
settings.system = "NONE"
print("NONE", parsed(units.parse_length, ["5mm", "5"]))
angles = ["90", "90d", "45deg", "1.5r", "1rad", "90°", "90q", "90'"]
print("DEGREES", parsed(units.parse_angle, angles))
settings.system_rotation = "RADIANS"
print("RADIANS", parsed(units.parse_angle, ["1", "90d"]))
print("NUMBERS", parsed(units.parse_number, ["2.5", "-.5", "5.", "1mm", "nan", "1e3"]))
"""
    completed = run_probe(os.environ[variable], tmp_path, script)

    assert completed.returncode == 0, completed.stdout + completed.stderr
    lengths = "0.005 0.005 0.0508 -0.4572 0.4572 0.0762 0.9144 0.021 invalid invalid invalid invalid invalid invalid"
    assert f"INCHES {lengths}" in completed.stdout
    assert "SCALED 0.01 0.01" in completed.stdout
    assert "NONE 0.005 5.0" in completed.stdout
    assert "DEGREES 1.570796 1.570796 0.785398 1.5 1.0 1.570796 invalid invalid" in completed.stdout
    assert "RADIANS 1.0 1.570796" in completed.stdout
    assert "NUMBERS 2.5 -0.5 5.0 invalid invalid invalid" in completed.stdout


@needs_blender
@pytest.mark.parametrize("variable", BLENDERS)
def test_objects_and_materials_are_created_moved_and_cleaned_up(tmp_path: Path, variable: str) -> None:
    script = f"""
from {COMMON} import meshes, objects, materials

context = bpy.context
collection = context.scene.collection
cube = bpy.data.objects["Cube"]
depsgraph = context.evaluated_depsgraph_get()
light = bpy.data.objects["Light"]
evaluated = meshes.evaluated_mesh(depsgraph, cube) is not None, meshes.evaluated_mesh(depsgraph, light)
print("MESH", meshes.get_object_mesh(cube).name, *evaluated)

verts = [Vector(point) for point in ((0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 0))]
placed = Matrix.Translation((3.0, 0.0, 0.0))
triangle = objects.create_mesh_object("Triangle", placed, verts, [], [(0, 1, 2)], collection)
overlapping = meshes.has_overlapping_vertices(cube.data), meshes.has_overlapping_vertices(triangle.data)
print("CREATED", triangle.name, len(triangle.data.polygons), rounded(triangle.location), *overlapping)

empty = objects.create_empty_object("Empty", "CUBE", 0.5, collection)
empty.location = (1.0, 1.0, 1.0)
context.view_layer.update()
objects.parent_keeping_transform(empty, triangle)
context.view_layer.update()
print("PARENTED", empty.parent.name, rounded(empty.matrix_world.translation))
objects.unparent_keeping_transform(empty)
context.view_layer.update()
print("UNPARENTED", empty.parent, rounded(empty.matrix_world.translation))
print("DISPLAY", empty.empty_display_type, empty.empty_display_size)

objects.parent_keeping_transform(empty, triangle)
offset = Vector((1.0, 0.0, 0.0))
objects.shift_origin(triangle, offset)
meshes.offset_mesh_vertices(triangle.data, offset)
context.view_layer.update()
corner = triangle.matrix_world @ triangle.data.vertices[1].co
print("SHIFTED", rounded(triangle.location), rounded(corner), rounded(empty.matrix_world.translation))

objects.select_only(context, [triangle, empty])
print("SELECTED", sorted(obj.name for obj in context.selected_objects), context.view_layer.objects.active.name)

matrix = Matrix.LocRotScale(Vector(), Quaternion((0.0, 0.0, 1.0), 0.5), (2.0, 2.0, 2.0))
aligned = objects.aligned_matrix(matrix, Vector((1.0, 1.0, 1.0)))
print("ALIGNED", rounded(aligned.translation), rounded(aligned.to_scale()), round(aligned.to_quaternion().angle, 4))
turned = objects.axis_alignment_rotation(Quaternion(), Vector((1.0, 0.0, 0.0)))
print("TURNED", rounded(turned @ Vector((0.0, 0.0, 1.0))))

print("APPLIED", objects.has_unapplied_scale(cube), objects.has_unapplied_rotation(cube))
cube.scale = (2.0, 1.0, 1.0)
cube.rotation_euler = (0.0, 0.0, 0.5)
print("UNAPPLIED", objects.has_unapplied_scale(cube), objects.has_unapplied_rotation(cube))
cube.scale = (-1.0, 1.0, 1.0)
cube.rotation_euler = (0.0, 0.0, 0.0)
print("MIRRORED", objects.has_unapplied_scale(cube), objects.has_unapplied_rotation(cube))
cube.scale = (1.0, 1.0, 1.0)
context.view_layer.update()

radius = round(objects.objects_bounds_radius([cube], Vector()), 4)
print("BOUNDS", rounded(objects.objects_bounds_center([cube])), radius, rounded(objects.bounds_center(verts)))
print("SIZE", rounded(objects.bounds_size(verts)))

duplicate = objects.duplicate_object(cube)
print("DUPLICATE", duplicate.name, duplicate.data != cube.data, [owner.name for owner in duplicate.users_collection])
duplicate.data = cube.data
shared = objects.data_is_shared(cube.data)
print("SHARED", shared, objects.make_data_single_user(duplicate), objects.make_data_single_user(duplicate))
mesh_name = duplicate.data.name
objects.remove_object(duplicate)
print("REMOVED", objects.data_is_shared(cube.data), "Cube.001" in bpy.data.objects, mesh_name in bpy.data.meshes)

print("LINEAR", tuple(round(value, 4) for value in materials.linear_color((255, 128, 0))))
material = bpy.data.materials.new("Probe")

if material.node_tree is None:
    material.use_nodes = True

materials.write_shader_color(material, (0.5, 0.25, 0.0, 1.0), 0.8)
shader = next(node for node in material.node_tree.nodes if node.type == "BSDF_PRINCIPLED").inputs
print("SHADER", rounded(shader["Base Color"].default_value), round(shader["Roughness"].default_value, 4))
print("SLOTS", materials.has_material_slots(cube), [slot.material.name for slot in cube.material_slots])
materials.assign_object_material(cube, material)
print("ASSIGNED", [slot.material.name for slot in cube.material_slots])
print("CLEARED", materials.clear_object_materials(cube), materials.has_material_slots(cube))
"""
    completed = run_probe(os.environ[variable], tmp_path, GEOMETRY + script)

    assert completed.returncode == 0, completed.stdout + completed.stderr
    assert "MESH Cube True None" in completed.stdout
    assert "CREATED Triangle 1 (3.0, 0.0, 0.0) False True" in completed.stdout
    assert "PARENTED Triangle (1.0, 1.0, 1.0)" in completed.stdout
    assert "UNPARENTED None (1.0, 1.0, 1.0)" in completed.stdout
    assert "DISPLAY CUBE 0.5" in completed.stdout
    assert "SHIFTED (4.0, 0.0, 0.0) (4.0, 0.0, 0.0) (1.0, 1.0, 1.0)" in completed.stdout
    assert "SELECTED ['Empty', 'Triangle'] Triangle" in completed.stdout
    assert "ALIGNED (1.0, 1.0, 1.0) (2.0, 2.0, 2.0) 0.5" in completed.stdout
    assert "TURNED (1.0, 0.0, 0.0)" in completed.stdout
    assert "APPLIED False False" in completed.stdout
    assert "UNAPPLIED True True" in completed.stdout
    assert "MIRRORED True False" in completed.stdout
    assert "BOUNDS (0.0, 0.0, 0.0) 1.7321 (0.5, 0.5, 0.0)" in completed.stdout
    assert "SIZE (1.0, 1.0, 0.0)" in completed.stdout
    assert "DUPLICATE Cube.001 True ['Collection']" in completed.stdout
    assert "SHARED True True False" in completed.stdout
    assert "REMOVED False False False" in completed.stdout
    assert "LINEAR (1.0, 0.2195, 0.0, 1.0)" in completed.stdout
    assert "SHADER (0.5, 0.25, 0.0, 1.0) 0.8" in completed.stdout
    assert "SLOTS True ['Material']" in completed.stdout
    assert "ASSIGNED ['Probe']" in completed.stdout
    assert "CLEARED 1 False" in completed.stdout


@needs_blender
@pytest.mark.parametrize("variable", BLENDERS)
def test_edit_mode_reads_and_writes_selections_attributes_and_vertex_groups(tmp_path: Path, variable: str) -> None:
    script = f"""
from {COMMON} import meshes, materials, attributes, vertex_groups

cube = bpy.data.objects["Cube"]
tool_settings = bpy.context.tool_settings
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
selection = meshes.selected_vertex_indices(cube), meshes.selected_edge_vertex_pairs(cube)
print("MODES", meshes.select_mode_flags(), meshes.has_selected_elements(cube, "verts"))
print("SELECTION", *(len(selected) for selected in selection), len(meshes.selected_face_vertex_indices(cube)))
print("INDICES", meshes.element_indices([(0, 1), (1, 2)]), meshes.elements_share_vertices([(0, 1), (1, 2)]))
print("APART", meshes.elements_share_vertices([(0, 1), (2, 3)]))

start = meshes.vertex_coordinates(cube, [0])[0]
meshes.write_vertex_coordinates(cube, {{0: start + Vector((0.0, 0.0, 1.0))}})
print("MOVED", rounded(meshes.vertex_coordinates(cube, [0])[0] - start))
meshes.write_vertex_coordinates(cube, {{0: start}})
meshes.offset_edit_mesh_vertices(cube, Vector((1.0, 0.0, 0.0)))
print("OFFSET", rounded(meshes.vertex_coordinates(cube, [0])[0] - start))
meshes.offset_edit_mesh_vertices(cube, Vector((-1.0, 0.0, 0.0)))
marked = meshes.mark_selected_edges_sharp_and_seam(cube)
print("MARKED", marked, meshes.clear_edge_marks(cube), meshes.clear_edge_marks(cube))

bm = bmesh.from_edit_mesh(cube.data)
bm.faces.ensure_lookup_table()
first = bm.faces[0]
shared = first.edges[0]
second = next(face for face in shared.link_faces if face != first)
lifted = meshes.lifted_geometry([("FACE", first), ("FACE", second), ("EDGE", shared), ("VERT", shared.verts[0])])
print("LIFTED", len(lifted[0]), len(lifted[1]), [len(face) for face in lifted[2]])

edge, corner = attributes.domain_for_rna("EDGE"), attributes.domain_for_rna("CORNER")
print("DOMAINS", edge.label, edge.icon, corner, attributes.active_domain().label)
tool_settings.mesh_select_mode = (False, True, True)
print("EDGES", attributes.active_domain().label, attributes.is_select_mode("faces"), attributes.is_select_mode("verts"))
tool_settings.mesh_select_mode = (False, False, True)
face = attributes.DOMAINS[2]
base = attributes.attribute_base_name(face, "Probe")
names = [attributes.create_attribute(cube, face.sequence, base, "FLOAT") for _ in range(2)]
print("CREATED", names, attributes.prefixed_float_attributes(cube, "FACE", "Probe"))
attributes.write_attribute_selected(cube, "faces", names[0], "FLOAT", 2.5)
print("WRITTEN", attributes.read_attribute_selected(cube, "faces", names[0], "FLOAT"))
snapshot = attributes.snapshot_attribute(cube, "faces", names[0], "FLOAT")
attributes.reset_attribute_selected(cube, "faces", names[0], "FLOAT")
print("RESET", attributes.read_attribute_selected(cube, "faces", names[0], "FLOAT"))
attributes.restore_attribute(cube, "faces", names[0], "FLOAT", snapshot)
print("RESTORED", attributes.read_attribute_selected(cube, "faces", names[0], "FLOAT"))

for face_element in bm.faces:
    face_element.select = face_element.index == 0

attributes.write_attribute(cube, "faces", names[1], "FLOAT", 1.0, 0.5)
# Blender stores creases in an ordinary named attribute, and the listing leaves that attribute out.
bm.edges.layers.float.new("crease_edge")
print("PARTIAL", attributes.snapshot_attribute(cube, "faces", names[1], "FLOAT"))
listed = sorted(attribute.name for attribute in attributes.mesh_attributes(cube))
on_faces = sorted(attribute.name for attribute in attributes.domain_attributes(cube, "FACE"))
print("LISTED", listed, on_faces, "crease_edge" in cube.data.attributes)
attributes.remove_attribute(cube, "faces", names[1], "FLOAT")
print("REMOVED", attributes.prefixed_float_attributes(cube, "FACE", "Probe"))

material = bpy.data.materials.new("Probe")
assigned = materials.assign_face_material(cube, material)
bm = bmesh.from_edit_mesh(cube.data)
slots = [slot.material.name for slot in cube.material_slots]
print("FACES", assigned, slots, [face.material_index for face in bm.faces])

tool_settings.mesh_select_mode = (True, False, False)
bpy.ops.mesh.select_all(action="SELECT")
groups = [vertex_groups.create_vertex_group(cube, "Group") for _ in range(2)]
print("GROUPS", groups, vertex_groups.vertex_group_names(cube), vertex_groups.find_vertex_group(cube, "Missing"))
vertex_groups.write_vertex_group_selected(cube, groups[0], 0.5)
print("WEIGHTS", vertex_groups.read_vertex_group_selected(cube, groups[0]))
weights = vertex_groups.snapshot_vertex_group(cube, groups[0])
removed = vertex_groups.remove_selected_from_vertex_group(cube, groups[0])
print("UNASSIGNED", removed, vertex_groups.snapshot_vertex_group(cube, groups[0]).count(None))
vertex_groups.restore_vertex_group(cube, groups[0], weights)
print("REWEIGHTED", vertex_groups.read_vertex_group_selected(cube, groups[0]))
vertex_groups.remove_vertex_group(cube, groups[1])
left = vertex_groups.vertex_group_names(cube)
print("LEFT", left, vertex_groups.remove_all_vertex_groups(cube), cube.vertex_groups[:])
"""
    completed = run_probe(os.environ[variable], tmp_path, GEOMETRY + script)

    assert completed.returncode == 0, completed.stdout + completed.stderr
    faces = "['Probe_FaceAttribute', 'Probe_FaceAttribute.001']"
    assert "MODES (True, False, False) True" in completed.stdout
    assert "SELECTION 8 12 6" in completed.stdout
    assert "INDICES [0, 1, 2] True" in completed.stdout
    assert "APART False" in completed.stdout
    assert "MOVED (0.0, 0.0, 1.0)" in completed.stdout
    assert "OFFSET (-1.0, 0.0, 0.0)" in completed.stdout
    assert "MARKED True 12 0" in completed.stdout
    assert "LIFTED 6 1 [4, 4]" in completed.stdout
    assert "DOMAINS Edge EDGESEL None Vertex" in completed.stdout
    assert "EDGES Edge True False" in completed.stdout
    assert f"CREATED {faces} {faces}" in completed.stdout
    assert "WRITTEN [2.5, 2.5, 2.5, 2.5, 2.5, 2.5]" in completed.stdout
    assert "RESET [0.0, 0.0, 0.0, 0.0, 0.0, 0.0]" in completed.stdout
    assert "RESTORED [2.5, 2.5, 2.5, 2.5, 2.5, 2.5]" in completed.stdout
    assert "PARTIAL [1.0, 0.5, 0.5, 0.5, 0.5, 0.5]" in completed.stdout
    assert f"LISTED {faces[:-1]}, 'UVMap'] {faces} True" in completed.stdout
    assert "REMOVED ['Probe_FaceAttribute']" in completed.stdout
    assert "FACES 1 ['Material', 'Probe'] [1, 0, 0, 0, 0, 0]" in completed.stdout
    assert "GROUPS ['Group', 'Group.001'] ['Group', 'Group.001'] None" in completed.stdout
    assert "WEIGHTS [0.5, 0.5, 0.5, 0.5, 0.5, 0.5, 0.5, 0.5]" in completed.stdout
    assert "UNASSIGNED 8 8" in completed.stdout
    assert "REWEIGHTED [0.5, 0.5, 0.5, 0.5, 0.5, 0.5, 0.5, 0.5]" in completed.stdout
    assert "LEFT ['Group'] 1 []" in completed.stdout


@needs_blender
@pytest.mark.parametrize("variable", BLENDERS)
def test_edit_mode_finds_active_elements_edge_marks_groups_and_loops(tmp_path: Path, variable: str) -> None:
    script = f"""
from {COMMON} import meshes, edges


def indices(elements):
    return sorted(element.index for element in elements)


cube = bpy.data.objects["Cube"]
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bm = meshes.edit_bmesh(cube)
print("ACTIVE", meshes.active_vertex(bm).index, meshes.active_edge(bm).index, meshes.active_face(bm).index)
bm.select_history.add(bm.verts[2])
bm.select_history.add(bm.faces[1])
print("HISTORY", meshes.active_vertex(bm).index, meshes.active_edge(bm).index, meshes.active_face(bm).index)
bm.select_history.clear()

for element in (*bm.verts, *bm.edges, *bm.faces):
    element.select = False

print("NONE", meshes.active_vertex(bm), meshes.active_edge(bm), meshes.active_face(bm))

# Adding a layer replaces the mesh's elements, so the edges are collected after it.
crease = bm.edges.layers.float.new("crease_edge")
top = [edge for edge in bm.edges if all(vert.co.z > 0 for vert in edge.verts)]
bottom = [edge for edge in bm.edges if all(vert.co.z < 0 for vert in edge.verts)]
chain = [bottom[0], next(edge for edge in bottom[1:] if set(edge.verts) & set(bottom[0].verts))]

for edge in (*top, *chain):
    edge.select = True

groups = edges.selected_edge_groups([chain[0], top[0]])
print("GROUPS", [indices(group) for group in groups], indices(top), indices(chain))
print("ENDS", indices(edges.group_end_edges(groups)), groups[0][0].index, groups[1][0].index)
print("LOOPS", indices(edges.closed_loop_edges([*top, *chain])), indices(edges.closed_loop_edges(chain)))
print("ANGLE", round(edges.edge_face_angle(top[0]), 4), round(edges.edge_face_angle(top[0], absolute=True), 4))

top[0].seam = True
top[1].smooth = False
top[2][crease] = 0.5
print("MARKS", *(sorted(edges.edge_marks(bm, edge)) for edge in top))
print("VALUES", [edges.edge_mark_value(bm, top[2], mark) for mark in edges.EDGE_MARKS])
first, second = top[0].verts
print("OTHER", edges.other_vert(top[0], first) == second, edges.other_vert(top[0], second) == first)
stranger = next(vert for vert in bm.verts if vert not in top[0].verts)
try:
    edges.other_vert(top[0], stranger)
except AssertionError:
    print("NOT ON EDGE")


def neighbours(face):
    return (other for edge in face.edges for other in edge.link_faces)


first_face = bm.faces[0]
opposite = next(face for face in bm.faces if face.normal.dot(first_face.normal) < 0)
print("LINKED", [indices(group) for group in meshes.linked_groups([first_face, opposite], neighbours)])
whole = meshes.linked_groups(list(bm.faces), neighbours)
print("BREADTH FIRST", len(whole), whole[0][0] == first_face, whole[0][-1] == opposite, len(whole[0]))
print("SELECT MODES", *(len(meshes.select_mode_elements(bm, mode)) for mode in ("VERTEX", "EDGE", "FACE")))

bpy.ops.object.mode_set(mode="OBJECT")
bpy.ops.mesh.primitive_plane_add()
bpy.ops.object.mode_set(mode="EDIT")
print("OPEN", edges.edge_face_angle(meshes.edit_bmesh(bpy.context.object).edges[0]))
"""
    completed = run_probe(os.environ[variable], tmp_path, GEOMETRY + script)

    assert completed.returncode == 0, completed.stdout + completed.stderr
    assert "ACTIVE 7 11 5" in completed.stdout
    assert "HISTORY 2 11 1" in completed.stdout
    assert "NONE None None None" in completed.stdout
    assert "GROUPS [[0, 1], [6, 7, 9, 10]] [6, 7, 9, 10] [0, 1]" in completed.stdout
    assert "ENDS [0, 6] 0 6" in completed.stdout
    assert "LOOPS [6, 7, 9, 10] []" in completed.stdout
    assert "ANGLE 1.5708 1.5708" in completed.stdout
    assert "MARKS ['SEAM'] ['SHARP'] ['CREASE'] []" in completed.stdout
    assert "VALUES [0.5, 0.0, 0.0, 0.0]" in completed.stdout
    assert "OTHER True True" in completed.stdout
    assert "NOT ON EDGE" in completed.stdout
    assert "OPEN None" in completed.stdout
    assert "LINKED [[0], [3]]" in completed.stdout
    assert "BREADTH FIRST 1 True True 6" in completed.stdout
    assert "SELECT MODES 8 12 6" in completed.stdout


@needs_blender
@pytest.mark.parametrize("variable", BLENDERS)
def test_object_data_accessors_and_run_operator(tmp_path: Path, variable: str) -> None:
    script = f"""
import bmesh

from {COMMON} import bones, curves, lattices, meshes, operators, uv_selection, vertex_groups

added = []
for operator in ("mesh.primitive_plane_add", "object.armature_add", "object.add", "curve.primitive_bezier_curve_add"):
    properties = {{"type": "LATTICE"}} if operator == "object.add" else {{}}
    print("RESULT", operators.run_operator(operator, **properties))
    added.append(bpy.context.object)

plane, armature, lattice, curve = added
print("DATA", meshes.get_object_mesh(plane) == plane.data, bones.get_object_armature(armature) == armature.data,
      lattices.get_object_lattice(lattice) == lattice.data, curves.get_object_curve(curve) == curve.data,
      bones.get_object_pose(armature) == armature.pose)

try:
    curves.get_object_curve(plane)
except AssertionError:
    print("WRONG TYPE")

poly = curve.data.splines.new("POLY")
poly.points.add(1)
points = [point for *_, point in curves.control_points(curve.data)]
print("CONTROL POINTS", [indices[:2] for indices in curves.control_points(curve.data)])
for point, selected in zip(points, (True, False, False, True)):
    curves.set_control_point_selected(point, selected)
print("CONTROL SELECTED", [curves.is_control_point_selected(point) for point in points])
print("HANDLES", points[0].select_left_handle, points[0].select_right_handle)

bpy.ops.object.select_all(action="DESELECT")
plane.select_set(True)
bpy.context.view_layer.objects.active = plane
bpy.ops.object.mode_set(mode="EDIT")
print("UV MAP", uv_selection.active_uv_layer(meshes.edit_bmesh(plane)) is not None)
print("NO UV MAP", uv_selection.active_uv_layer(bmesh.new()))
bm = meshes.edit_bmesh(plane)
print("NO DEFORM LAYER", vertex_groups.active_deform_layer(bm))
bm.verts.layers.deform.verify()
print("DEFORM LAYER", vertex_groups.active_deform_layer(bm) is not None)
"""
    completed = run_probe(os.environ[variable], tmp_path, GEOMETRY + script)

    assert completed.returncode == 0, completed.stdout + completed.stderr
    assert completed.stdout.count("RESULT {'FINISHED'}") == 4
    assert "DATA True True True True True" in completed.stdout
    assert "WRONG TYPE" in completed.stdout
    assert "CONTROL POINTS [(0, 0), (0, 1), (1, 0), (1, 1)]" in completed.stdout
    assert "CONTROL SELECTED [True, False, False, True]" in completed.stdout
    assert "UV MAP True" in completed.stdout
    assert "NO UV MAP None" in completed.stdout
    assert "NO DEFORM LAYER None" in completed.stdout
    assert "DEFORM LAYER True" in completed.stdout


@needs_blender
@pytest.mark.parametrize("variable", BLENDERS)
def test_uv_and_pose_bone_selections_are_read_and_written_across_versions(tmp_path: Path, variable: str) -> None:
    script = f"""
from {COMMON} import meshes, bones, uv_selection

bpy.ops.object.select_all(action="DESELECT")
bpy.ops.mesh.primitive_plane_add()
plane = bpy.context.object
bpy.ops.object.mode_set(mode="EDIT")
bm = meshes.edit_bmesh(plane)
uv_layer = bm.loops.layers.uv.verify()
face = bm.faces[0]
loop = face.loops[0]


def selected(label, sync):
    vertex = uv_selection.is_uv_vertex_selected(loop, uv_layer, sync)
    edge = uv_selection.is_uv_edge_selected(loop, uv_layer, sync)
    whole = uv_selection.is_uv_face_selected(face, uv_layer, sync)
    print(label, sync, len(uv_selection.visible_uv_faces(bm, sync)), vertex, edge, whole)


# A new mesh's UV selection differs between Blender versions, so only the selection that sync reads from the mesh is
# printed before selecting.
for sync in (False, True):
    bpy.context.scene.tool_settings.use_uv_select_sync = sync
    face.select_set(False)
    in_mesh = uv_selection.is_uv_face_selected(face, uv_layer, True)
    print("BEFORE", sync, len(uv_selection.visible_uv_faces(bm, sync)), in_mesh)
    face.select_set(True)
    uv_selection.select_uv_faces(bm, [face], uv_layer, sync)
    selected("SELECTED", sync)

face.select = False
print("HIDDEN", len(uv_selection.visible_uv_faces(bm, False)), len(uv_selection.visible_uv_faces(bm, True)))

bpy.ops.object.mode_set(mode="OBJECT")
bpy.ops.object.armature_add()
bpy.ops.object.mode_set(mode="POSE")
pose_bone = bpy.context.object.pose.bones[0]
bones.set_pose_bone_selected(pose_bone, False)
print("BONE", bones.is_pose_bone_selected(pose_bone), len(bpy.context.selected_pose_bones))
bones.set_pose_bone_selected(pose_bone, True)
print("BONE", bones.is_pose_bone_selected(pose_bone), len(bpy.context.selected_pose_bones))
"""
    completed = run_probe(os.environ[variable], tmp_path, GEOMETRY + script)

    assert completed.returncode == 0, completed.stdout + completed.stderr
    assert "BEFORE False 0 False" in completed.stdout
    assert "SELECTED False 1 True True True" in completed.stdout
    assert "BEFORE True 1 False" in completed.stdout
    assert "SELECTED True 1 True True True" in completed.stdout
    assert "HIDDEN 0 1" in completed.stdout
    assert "BONE False 0" in completed.stdout
    assert "BONE True 1" in completed.stdout


@needs_blender
@pytest.mark.parametrize("variable", BLENDERS)
def test_blenders_smooth_by_angle_modifier_is_found_by_its_node_groups_name(tmp_path: Path, variable: str) -> None:
    script = f"""
from {COMMON} import modifiers

cube = bpy.data.objects["Cube"]


def add(name):
    modifier = cube.modifiers.new(name, "NODES")
    modifier.node_group = bpy.data.node_groups.new(name, "GeometryNodeTree")

    return modifier


added = [add("Smooth by Angle"), add("Smooth by Angle"), add("Smooth by Angle Custom")]
bevel = cube.modifiers.new("Bevel", "BEVEL")
groups = [modifier.node_group.name for modifier in added]
print("FOUND", groups, [modifiers.is_blender_smooth_by_angle_modifier(modifier) for modifier in (*added, bevel)])
"""
    completed = run_probe(os.environ[variable], tmp_path, script)

    assert completed.returncode == 0, completed.stdout + completed.stderr
    groups = "['Smooth by Angle', 'Smooth by Angle.001', 'Smooth by Angle Custom']"
    assert f"FOUND {groups} [True, True, False, False]" in completed.stdout


@needs_blender
@pytest.mark.parametrize("variable", BLENDERS)
def test_modifiers_lattices_and_node_inputs_are_added_ordered_and_read_back(tmp_path: Path, variable: str) -> None:
    script = f"""
from {COMMON} import booleans, lattices, modifiers, node_groups


def names():
    return [modifier.name for modifier in cube.modifiers]


context = bpy.context
cube = bpy.data.objects["Cube"]
util = bpy.data.objects.new("Util", cube.data.copy())
context.scene.collection.objects.link(util)

solver = booleans.fast_boolean_solver()
expected = "FLOAT" if bpy.app.version >= (5, 0, 0) else "FAST"
print("SOLVER", solver == expected, next(iter(booleans.boolean_solver_options().values())) == solver)
boolean = modifiers.add_boolean_modifier(cube, util, "UNION")
print("BOOLEAN", boolean.operation, boolean.object.name, boolean.solver == solver, boolean.material_mode)
booleans.duplicate_boolean_modifier(cube, boolean, util)
print("TARGETS", [(target.name, modifier.name) for target, modifier in booleans.boolean_targets(context, util)])
booleans.remove_boolean_modifiers_for_util(context, util)
print("UNLINKED", names())

bevel = modifiers.add_bevel_modifier(cube)
weld = modifiers.add_weld_modifier(cube)
vertex_bevel = modifiers.add_vertex_bevel_modifier(cube)
triangulate = modifiers.add_triangulate_modifier(cube)
print("STACK", names(), modifiers.is_vertex_bevel_modifier(vertex_bevel), modifiers.is_vertex_bevel_modifier(bevel))
in_order = modifiers.has_modifier_sequence(cube, ["BEVEL", "TRIANGULATE"])
print("SEQUENCE", in_order, modifiers.has_modifier_sequence(cube, ["TRIANGULATE", "WELD"]))
print("FOUND", modifiers.has_modifier(cube, modifiers.is_weld_modifier), modifiers.is_bevel_modifier(vertex_bevel))
after_weld = modifiers.after_last_modifier(modifiers.is_weld_modifier)(cube, triangulate)
after_itself = modifiers.after_last_modifier(modifiers.is_triangulate_modifier)(cube, triangulate)
print("PLACEMENT", after_weld, after_itself, modifiers.stack_start(cube, triangulate))
modifiers.move_modifier_to_index(triangulate, 0)
print("FIRST", names())
modifiers.move_modifier_to_last_before(triangulate, modifiers.is_vertex_bevel_modifier)
print("BEFORE", names())
modifiers.move_modifier_to_last(bevel)
print("LAST", names(), modifiers.pin_modifier(weld).use_pin_to_last)

for modifier in list(cube.modifiers):
    modifiers.remove_modifier(modifier)

added = [
    modifiers.add_solidify_modifier(cube), modifiers.add_simple_deform_modifier(cube),
    modifiers.add_mirror_modifier(cube, util), modifiers.add_decimate_modifier(cube),
    modifiers.add_weighted_normal_modifier(cube), modifiers.add_subdivision_modifier(cube),
    modifiers.add_remesh_modifier(cube), modifiers.add_corrective_smooth_modifier(cube),
]
print("ADDED", [modifier.type for modifier in added], added[2].mirror_object.name)

flat = bpy.data.objects.new("Flat", bpy.data.meshes.new("Flat"))
flat.data.from_pydata([(-1, -1, 0), (1, -1, 0), (1, 1, 0), (-1, 1, 0)], [], [(0, 1, 2, 3)])
context.scene.collection.objects.link(flat)
context.view_layer.update()
print("FLAT", lattices.common_flat_axes([flat]), lattices.common_flat_axes([flat, cube]), lattices.common_flat_axes([]))
wrapper = lattices.create_lattice_object("Lattice", lattices.lattice_matrix(flat), cube.users_collection)
matrix = wrapper.matrix_world
owners = [owner.name for owner in wrapper.users_collection]
print("WRAPPED", rounded(matrix.translation), rounded(matrix.to_scale()), owners)

lattice = wrapper.data
snapshot = lattices.lattice_snapshot(lattice)
lattices.set_lattice_resolution(lattice, (3, 4, 5))
lattices.set_lattice_interpolation(lattice, ("KEY_LINEAR", "KEY_CARDINAL", "KEY_BSPLINE"))
print("RESIZED", lattices.lattice_resolution(lattice), lattices.lattice_interpolation(lattice), len(lattice.points))
lattices.restore_lattice(lattice, snapshot)
restored = lattices.lattice_snapshot(lattice) == snapshot
print("RESTORED", lattices.lattice_resolution(lattice), lattices.lattice_interpolation(lattice), restored)
deform = modifiers.add_lattice_modifier(cube, wrapper)
print("DEFORM", lattices.modifier_lattice(deform) == lattice)
deform.object = None
print("DETACHED", lattices.modifier_lattice(deform))

group = bpy.data.node_groups.new("Probe", "GeometryNodeTree")
group.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
group.interface.new_socket("Amount", in_out="INPUT", socket_type="NodeSocketFloat")
group.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
nodes = cube.modifiers.new("Nodes", "NODES")
nodes.node_group = group
identifiers = node_groups.socket_identifiers(group)
amount = node_groups.socket_identifier(nodes, "Amount")
on_rna = node_groups.SOCKETS_ARE_RNA == (bpy.app.version >= (5, 2, 0))
print("SOCKETS", sorted(identifiers), amount == identifiers["Amount"], on_rna)
node_groups.set_node_input(nodes, amount, 2.5)
found = node_groups.find_node_input(nodes, amount), node_groups.find_node_input(nodes, "Missing")
print("INPUT", node_groups.get_node_input(nodes, amount), *found)
"""
    completed = run_probe(os.environ[variable], tmp_path, GEOMETRY + script)

    assert completed.returncode == 0, completed.stdout + completed.stderr
    types = [
        "SOLIDIFY", "SIMPLE_DEFORM", "MIRROR", "DECIMATE", "WEIGHTED_NORMAL", "SUBSURF", "REMESH", "CORRECTIVE_SMOOTH",
    ]
    interpolation = "('KEY_BSPLINE', 'KEY_BSPLINE', 'KEY_BSPLINE')"
    assert "SOLVER True True" in completed.stdout
    assert "BOOLEAN UNION Util True TRANSFER" in completed.stdout
    assert "TARGETS [('Cube', 'Boolean'), ('Cube', 'Boolean.001')]" in completed.stdout
    assert "UNLINKED []" in completed.stdout
    assert "STACK ['Bevel', 'Weld', 'Bevel.001', 'Triangulate'] True False" in completed.stdout
    assert "SEQUENCE True False" in completed.stdout
    assert "FOUND True True" in completed.stdout
    assert "PLACEMENT 2 None 0" in completed.stdout
    assert "FIRST ['Triangulate', 'Bevel', 'Weld', 'Bevel.001']" in completed.stdout
    assert "BEFORE ['Bevel', 'Weld', 'Triangulate', 'Bevel.001']" in completed.stdout
    assert "LAST ['Weld', 'Triangulate', 'Bevel.001', 'Bevel'] True" in completed.stdout
    assert f"ADDED {types} Util" in completed.stdout
    assert "FLAT (False, False, True) (False, False, False) (False, False, False)" in completed.stdout
    assert "WRAPPED (0.0, 0.0, 0.0) (2.0, 2.0, 1.0) ['Collection']" in completed.stdout
    assert "RESIZED (3, 4, 5) ('KEY_LINEAR', 'KEY_CARDINAL', 'KEY_BSPLINE') 60" in completed.stdout
    assert f"RESTORED (2, 2, 2) {interpolation} True" in completed.stdout
    assert "DEFORM True" in completed.stdout
    assert "DETACHED None" in completed.stdout
    assert "SOCKETS ['Amount', 'Geometry'] True True" in completed.stdout
    assert "INPUT 2.5 2.5 None" in completed.stdout


@needs_blender
@pytest.mark.parametrize("variable", BLENDERS)
def test_picking_finds_the_face_edge_or_vertex_under_the_cursor(tmp_path: Path, variable: str) -> None:
    script = f"""
from types import SimpleNamespace
from {COMMON} import picking, elements

# Background Blender has no viewport to pick in, so this builds a top view by hand: an orthographic camera ten units
# up, looking straight down, with 50 pixels to a unit and the world origin in the middle of a 200 pixel region.
region = SimpleNamespace(width=200, height=200)
view = Matrix.Translation((0.0, 0.0, -10.0))
projection = Matrix.Diagonal((0.5, 0.5, -0.01, 1.0)) @ view
region_3d = SimpleNamespace(
    is_perspective=False, view_perspective="ORTHO", view_matrix=view, perspective_matrix=projection,
)
cube = bpy.data.objects["Cube"]

origin, direction = picking.mouse_ray(region, region_3d, (150.0, 100.0))
print("RAY", rounded(origin.xy), rounded(direction), picking.unwrap_grab_coord(region, (250.0, -10.0)))
pick_mesh = picking.build_pick_mesh(bpy.context, cube)
print("OWNED", pick_mesh.owns_bmesh)
cursors = {{
    "CENTER": (100, 100), "NEAR_EDGE": (140, 100), "NEAR_VERT": (140, 140), "OFF_EDGE": (160, 100), "AWAY": (199, 199),
}}

for label, coord in cursors.items():
    picked = picking.pick_element(pick_mesh, cube, region, region_3d, coord, 1.0)

    if picked is None:
        print(label, None)
        continue

    kind, element = picked
    center = elements.element_center(cube, kind, element)
    radius = round(elements.element_radius(cube, kind, element), 4)
    print(label, kind, rounded(center), radius, rounded(elements.element_plane(cube, kind, element).normal))

picking.free_pick_mesh(pick_mesh)
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
pick_mesh = picking.build_pick_mesh(bpy.context, cube)
vertices = elements.selected_element_centers(cube)
bpy.context.tool_settings.mesh_select_mode = (False, False, True)
print("EDITED", pick_mesh.owns_bmesh, len(vertices), len(elements.selected_element_centers(cube)))
"""
    completed = run_probe(os.environ[variable], tmp_path, GEOMETRY + script)

    assert completed.returncode == 0, completed.stdout + completed.stderr
    assert "RAY (1.0, 0.0) (0.0, 0.0, -1.0) (51.0, 189.0)" in completed.stdout
    assert "OWNED True" in completed.stdout
    assert "CENTER FACE (0.0, 0.0, 1.0) 1.4142 (0.0, 0.0, 1.0)" in completed.stdout
    assert "NEAR_EDGE EDGE (1.0, 0.0, 1.0) 1.0 (0.7071, 0.0, 0.7071)" in completed.stdout
    assert "NEAR_VERT VERT (1.0, 1.0, 1.0) 0.0 (0.5774, 0.5774, 0.5774)" in completed.stdout
    assert "OFF_EDGE EDGE (1.0, 0.0, 1.0) 1.0 (0.7071, 0.0, 0.7071)" in completed.stdout
    assert "AWAY None" in completed.stdout
    assert "EDITED False 8 6" in completed.stdout


@needs_blender
@pytest.mark.parametrize("variable", BLENDERS)
def test_viewport_overlays_and_shading_are_hidden_stashed_and_restored(tmp_path: Path, variable: str) -> None:
    script = f"""
from types import SimpleNamespace
from {COMMON} import drawing, viewports

screen = bpy.data.screens["Layout"]
area = next(area for area in screen.areas if area.type == "VIEW_3D")
print("SCALE", drawing.viewport_scale(bpy.context) == bpy.context.preferences.system.pixel_size)
region_3d = viewports.viewport_region_3d(SimpleNamespace(region_data=None, area=area))
print("REGION", region_3d == area.spaces.active.region_3d)

guides = viewports.hide_viewport_guides(area)
print("GUIDES", guides, set(viewports.overlay_state(area, tuple(guides)).values()))
viewports.set_overlay_state(area, guides)
print("SHOWN", viewports.overlay_state(area, tuple(guides)) == guides)
overlays = viewports.hide_viewport_overlays(area)
print("OVERLAYS", overlays, viewports.overlay_state(area, ("show_overlays",)))
viewports.set_overlay_state(area, overlays)

fields = ("type", "light", "single_color")
state = viewports.shading_state(area, fields)
viewports.stash_shading(area, "probe_shading", state)
viewports.set_shading_state(area, {{"type": "WIREFRAME", "single_color": (1.0, 0.0, 0.0)}})
stashed = viewports.stashed_shading(area, "probe_shading") == state
print("SHADING", viewports.shading_state(area, fields)["type"], stashed)
viewports.set_shading_state(area, viewports.stashed_shading(area, "probe_shading"))
viewports.clear_stashed_shading(area, "probe_shading")
unstashed = viewports.stashed_shading(area, "probe_shading"), "probe_shading" in screen
print("UNSTASHED", viewports.shading_state(area, fields) == state, *unstashed)
"""
    completed = run_probe(os.environ[variable], tmp_path, script)

    assert completed.returncode == 0, completed.stdout + completed.stderr
    guides = {
        "show_floor": True, "show_axis_x": True, "show_axis_y": True, "show_axis_z": False, "show_ortho_grid": True,
    }
    assert "SCALE True" in completed.stdout
    assert "REGION True" in completed.stdout
    assert f"GUIDES {guides} {{False}}" in completed.stdout
    assert "SHOWN True" in completed.stdout
    assert "OVERLAYS {'show_overlays': True} {'show_overlays': False}" in completed.stdout
    assert "SHADING WIREFRAME True" in completed.stdout
    assert "UNSTASHED True None False" in completed.stdout


@needs_blender
@pytest.mark.parametrize("variable", BLENDERS)
def test_mesh_arrays_and_temporary_meshes_read_the_default_cube(tmp_path: Path, variable: str) -> None:
    script = f"""
import numpy as np

from {COMMON} import meshes, mesh_arrays

context = bpy.context
cube = bpy.data.objects["Cube"]

corners, vertices, polygons = mesh_arrays.loop_triangles(cube.data)
print("TRIANGLES", len(corners), len(vertices), len(polygons), int(polygons.max()))

# The vertices and polygons come from flat arrays, and must be what `loop_triangles` itself reads.
def read_one_by_one(mesh):
    count = len(mesh.loop_triangles)
    vertices = np.empty(count * 3, dtype=np.int32)
    polygons = np.empty(count, dtype=np.int32)
    mesh.loop_triangles.foreach_get("vertices", vertices)
    mesh.loop_triangles.foreach_get("polygon_index", polygons)
    return vertices, polygons

bpy.ops.mesh.primitive_monkey_add()
bpy.ops.mesh.primitive_circle_add(fill_type="NGON")
for name in ("Suzanne", "Circle"):
    mesh = bpy.data.objects[name].data
    _, fast_vertices, fast_polygons = mesh_arrays.loop_triangles(mesh)
    slow_vertices, slow_polygons = read_one_by_one(mesh)
    same = np.array_equal(fast_vertices, slow_vertices) and np.array_equal(fast_polygons, slow_polygons)
    print("AGREES", name, len(fast_polygons) > 0, same)
empty = mesh_arrays.loop_triangles(bpy.data.meshes.new("Empty"))

# The topology is read from Blender's attributes, and must be what the slower element reads give. A mesh with loose
# vertices only, or loose edges only, has no edge or corner attributes.
def read_topology_one_by_one(mesh):
    arrays = []
    for collection, field, width, dtype in (
        (mesh.vertices, "co", 3, np.float32),
        (mesh.edges, "vertices", 2, np.int32),
        (mesh.loops, "vertex_index", 1, np.int32),
        (mesh.loops, "edge_index", 1, np.int32),
    ):
        values = np.empty(len(collection) * width, dtype=dtype)
        collection.foreach_get(field, values)
        arrays.append(values)
    return arrays

loose = bpy.data.meshes.new("Loose")
loose.from_pydata([(0, 0, 0), (1, 0, 0), (0, 1, 0)], [], [])
wire = bpy.data.meshes.new("Wire")
wire.from_pydata([(0, 0, 0), (1, 0, 0), (0, 1, 0)], [(0, 1), (1, 2)], [])
for mesh in (bpy.data.objects["Suzanne"].data, cube.data, loose, wire, bpy.data.meshes.new("Nothing")):
    fast = mesh_arrays.topology_arrays(mesh)
    slow = read_topology_one_by_one(mesh)
    same = all(np.array_equal(first, second) and first.dtype == second.dtype for first, second in zip(fast, slow))
    print("TOPOLOGY", mesh.name, [len(array) for array in fast], same)
    starts = mesh_arrays.face_starts(mesh)
    sizes = np.diff(np.append(starts, len(fast.corner_verts)))
    print("FACES", mesh.name, len(starts), sizes.tolist() == [len(face.vertices) for face in mesh.polygons])
print("EMPTY", [len(array) for array in empty], [str(array.dtype) for array in empty])
print("REVERSED", mesh_arrays.reversed_winding(np.array([0, 1, 2, 3, 4, 5], dtype=np.int32)).tolist())
uv_layer = meshes.resolve_uv_layer(cube.data, "")
print("UV", uv_layer.name, meshes.resolve_uv_layer(cube.data, "Missing"), len(mesh_arrays.corner_uvs(uv_layer)))
pins = mesh_arrays.corner_pins(cube.data, uv_layer)
selection = mesh_arrays.corner_selection(cube.data, uv_layer)
print("FLAGS", len(pins), pins.dtype, bool(pins.any()), len(selection), selection.dtype)

cube.location = (1.0, 0.0, 0.0)
cube.scale = (2.0, 1.0, 1.0)
context.view_layer.update()
positions = mesh_arrays.world_positions(cube.data, cube.matrix_world).reshape(-1, 3)
print("POSITIONS", rounded(positions.mean(axis=0).tolist()), rounded(positions.max(axis=0).tolist()))
normals = mesh_arrays.world_normals(cube.data, cube.matrix_world).reshape(-1, 3)
print("NORMALS", len(normals), round(float(np.linalg.norm(normals, axis=1).min()), 4))
tangents, signs = mesh_arrays.world_tangents(cube.data, cube.matrix_world, uv_layer.name)
print("TANGENTS", len(tangents), len(signs), float(signs.sum()))
cube.scale = (-1.0, 1.0, 1.0)
context.view_layer.update()
_, mirrored = mesh_arrays.world_tangents(cube.data, cube.matrix_world, uv_layer.name)
print("MIRRORED", float(mirrored.sum()))

weight = cube.data.attributes.new("weight", "FLOAT", "POINT")
weight.data.foreach_set("value", np.full(8, 0.25, dtype=np.float32))
cube.data.attributes.new("turn", "QUATERNION", "POINT")
rgba, on_corners = mesh_arrays.read_attribute_rgba(cube.data, "weight")
print("WEIGHT", rgba[:4].tolist(), len(rgba), on_corners)
uvs, uvs_on_corners = mesh_arrays.read_attribute_rgba(cube.data, uv_layer.name)
print("UVS", len(uvs), uvs_on_corners, float(uvs.reshape(-1, 4)[:, 2:].min()))
print("READABLE", mesh_arrays.attribute_is_readable(cube.data, "turn"), mesh_arrays.read_attribute_rgba(cube.data, ""))

timed = []


class Timer:
    def __enter__(self):
        timed.append("start")

    def __exit__(self, *exception):
        timed.append("end")


depsgraph = context.evaluated_depsgraph_get()

with meshes.temporary_mesh(cube, depsgraph, Timer()) as mesh:
    timed.append("body")
    print("TEMPORARY", len(mesh.loops), mesh.name in bpy.data.meshes)

print("TIMED", timed)
print("UNTRIANGULATED", meshes.untriangulated_names([cube], depsgraph))
cube.modifiers.new("Triangulate", "TRIANGULATE")
depsgraph = context.evaluated_depsgraph_get()
print("TRIANGULATED", meshes.untriangulated_names([cube], depsgraph))
"""
    completed = run_probe(os.environ[variable], tmp_path, GEOMETRY + script)

    assert completed.returncode == 0, completed.stdout + completed.stderr
    assert "TRIANGLES 36 36 12 5" in completed.stdout
    assert "AGREES Suzanne True True" in completed.stdout
    assert "AGREES Circle True True" in completed.stdout
    assert "EMPTY [0, 0, 0] ['int32', 'int32', 'int32']" in completed.stdout
    assert "REVERSED [0, 2, 1, 3, 5, 4]" in completed.stdout
    assert "TOPOLOGY Suzanne [1521, 2010, 1968, 1968] True" in completed.stdout
    assert "TOPOLOGY Cube [24, 24, 24, 24] True" in completed.stdout
    assert "TOPOLOGY Loose [9, 0, 0, 0] True" in completed.stdout
    assert "TOPOLOGY Wire [9, 4, 0, 0] True" in completed.stdout
    assert "TOPOLOGY Nothing [0, 0, 0, 0] True" in completed.stdout
    assert "FACES Suzanne 500 True" in completed.stdout
    assert "FACES Wire 0 True" in completed.stdout
    assert "UV UVMap None 48" in completed.stdout
    assert "FLAGS 24 bool False 24 bool" in completed.stdout
    assert "POSITIONS (1.0, 0.0, 0.0) (3.0, 1.0, 1.0)" in completed.stdout
    assert "NORMALS 24 1.0" in completed.stdout
    assert "TANGENTS 72 24 24.0" in completed.stdout
    assert "MIRRORED -24.0" in completed.stdout
    assert "WEIGHT [0.25, 0.25, 0.25, 1.0] 32 False" in completed.stdout
    assert "UVS 96 True 1.0" in completed.stdout
    assert "READABLE False (None, False)" in completed.stdout
    assert "TEMPORARY 24 True" in completed.stdout
    assert "TIMED ['start', 'end', 'body']" in completed.stdout
    assert "UNTRIANGULATED ['Cube']" in completed.stdout
    assert "TRIANGULATED []" in completed.stdout


@needs_blender
@pytest.mark.parametrize("variable", BLENDERS)
def test_mesh_arrays_write_triangles_and_copy_attributes_through_index_maps(tmp_path: Path, variable: str) -> None:
    script = f"""
import numpy as np

from {COMMON} import mesh_arrays

cube = bpy.data.objects["Cube"].data
print("NO SHARP", mesh_arrays.sharp_edge_vertices(cube).tolist())
sharp = cube.attributes.new("sharp_edge", "BOOLEAN", "EDGE")
flags = np.zeros(len(cube.edges), dtype=bool)
flags[[2, 5]] = True
sharp.data.foreach_set("value", flags)
edge_vertices = [list(cube.edges[2].vertices), list(cube.edges[5].vertices)]
print("SHARP", mesh_arrays.sharp_edge_vertices(cube).reshape(-1, 2).tolist() == edge_vertices)

# Two triangles from the cube's first two vertices and two more, each naming its source elements.
mesh = bpy.data.meshes.new("Built")
mesh_arrays.write_triangles(
    mesh,
    np.array([0, 0, 0, 1, 0, 0, 1, 1, 0, 0, 1, 0], dtype=np.float32),
    np.array([0, 1, 2, 0, 2, 3], dtype=np.uint32),
)
print("BUILT", len(mesh.vertices), len(mesh.edges), len(mesh.polygons), len(mesh.loops), mesh.validate())

weight = cube.attributes.new("weight", "FLOAT", "POINT")
weight.data.foreach_set("value", np.arange(8, dtype=np.float32))
tag = cube.attributes.new("tag", "INT", "FACE")
tag.data.foreach_set("value", np.arange(6, dtype=np.int32) * 10)
turn = cube.attributes.new("turn", "QUATERNION", "CORNER")
turn.data.foreach_set("value", np.arange(24 * 4, dtype=np.float32))
cube.attributes.new("crease", "FLOAT", "EDGE")
cube.attributes.new("label", "STRING", "POINT")
cube.attributes.new("left_out", "FLOAT", "POINT")

points = np.array([7, 3, 0, 1], dtype=np.uint32)
corners = np.array([5, 4, 3, 2, 1, 0], dtype=np.uint32)
faces = np.array([5, 2], dtype=np.uint32)
mesh_arrays.copy_attributes(cube, mesh, points, corners, faces, skipped={{"left_out"}})

names = sorted(attribute.name for attribute in mesh.attributes if not attribute.name.startswith("."))
print("NAMES", names)
values = np.empty(4, dtype=np.float32)
mesh.attributes["weight"].data.foreach_get("value", values)
print("WEIGHT", values.tolist())
tags = np.empty(2, dtype=np.int32)
mesh.attributes["tag"].data.foreach_get("value", tags)
print("TAG", tags.tolist())
turns = np.empty(6 * 4, dtype=np.float32)
mesh.attributes["turn"].data.foreach_get("value", turns)
print("TURN", turns.reshape(-1, 4)[:, 0].tolist())
uvs = np.empty(12, dtype=np.float32)
source_uvs = np.empty(48, dtype=np.float32)
cube.attributes["UVMap"].data.foreach_get("vector", source_uvs)
mesh.attributes["UVMap"].data.foreach_get("vector", uvs)
same_uvs = np.array_equal(uvs.reshape(-1, 2), source_uvs.reshape(-1, 2)[corners])
print("UV", mesh.uv_layers.get("UVMap") is not None, same_uvs)
"""
    completed = run_probe(os.environ[variable], tmp_path, GEOMETRY + script)

    assert completed.returncode == 0, completed.stdout + completed.stderr
    assert "NO SHARP []" in completed.stdout
    assert "SHARP True" in completed.stdout
    assert "BUILT 4 5 2 6 False" in completed.stdout
    assert "NAMES ['UVMap', 'position', 'sharp_face', 'tag', 'turn', 'weight']" in completed.stdout
    assert "WEIGHT [7.0, 3.0, 0.0, 1.0]" in completed.stdout
    assert "TAG [50, 20]" in completed.stdout
    assert "TURN [20.0, 16.0, 12.0, 8.0, 4.0, 0.0]" in completed.stdout
    assert "UV True True" in completed.stdout


@needs_blender
@pytest.mark.parametrize("variable", BLENDERS)
def test_data_images_are_written_kept_in_the_file_and_cleared(tmp_path: Path, variable: str) -> None:
    script = f"""
import numpy as np

from {COMMON} import images

image = images.create_data_image("Map", 4, 2, 0.5)
values = images.read_data_values(image)
print("DATA", images.image_size(image), len(values), round(float(values.mean()), 2), image.colorspace_settings.name)
print("KEPT", image.use_fake_user, image.packed_file is not None, image.filepath_raw, images.is_in_blend_file(image))
images.write_data_values(image, np.ones(8, dtype=np.float32))
print("WRITTEN", round(float(images.read_data_values(image).min()), 2))

target = bpy.data.images.new("Target", 2, 2, alpha=True, float_buffer=True)
target.pixels.foreach_set(np.ones(16, dtype=np.float32))
images.clear_pixels(target)
print("CLEARED", float(images.read_pixels(target).max()), images.is_in_blend_file(target))
"""
    completed = run_probe(os.environ[variable], tmp_path, script)

    assert completed.returncode == 0, completed.stdout + completed.stderr
    assert "DATA (4, 2) 8 0.5 Non-Color" in completed.stdout
    assert "KEPT True True //Map.png True" in completed.stdout
    assert "WRITTEN 1.0" in completed.stdout
    assert "CLEARED 0.0 True" in completed.stdout


@needs_blender
@pytest.mark.parametrize("variable", BLENDERS)
def test_objects_report_non_uniform_scale_and_select_one_alone(tmp_path: Path, variable: str) -> None:
    script = f"""
from {COMMON} import objects

context = bpy.context
cube = bpy.data.objects["Cube"]
light = bpy.data.objects["Light"]

for scale in ((1.0, 1.0, 1.0), (2.0, 1.0, 1.0), (-1.0, 1.0, 1.0)):
    cube.scale = scale
    context.view_layer.update()
    print("SCALE", scale, objects.has_non_uniform_scale(cube))

objects.select_only(context, [cube, light])
context.view_layer.objects.active = light

with objects.selected_alone(context, cube):
    print("ALONE", [obj.name for obj in context.selected_objects], context.view_layer.objects.active.name)

print("RESTORED", sorted(obj.name for obj in context.selected_objects), context.view_layer.objects.active.name)
"""
    completed = run_probe(os.environ[variable], tmp_path, script)

    assert completed.returncode == 0, completed.stdout + completed.stderr
    assert "SCALE (1.0, 1.0, 1.0) False" in completed.stdout
    assert "SCALE (2.0, 1.0, 1.0) True" in completed.stdout
    assert "SCALE (-1.0, 1.0, 1.0) False" in completed.stdout
    assert "ALONE ['Cube'] Cube" in completed.stdout
    assert "RESTORED ['Cube', 'Light'] Light" in completed.stdout


@needs_blender
@pytest.mark.parametrize("variable", BLENDERS)
def test_a_copy_from_a_second_repository_registers_nothing(tmp_path: Path, variable: str) -> None:
    blender = os.environ[variable]
    profile = tmp_path / "profile"
    archive = build_probe(tmp_path)
    environment = {**os.environ, "BLENDER_USER_RESOURCES": str(profile)}
    # If the profile has no `config` folder, `--command extension` reads a portable install's preferences instead.
    (profile / "config").mkdir(parents=True)
    commands = [
        ["repo-add", "--name", "Second", "--directory", str(tmp_path / SECOND_REPOSITORY), SECOND_REPOSITORY],
        ["install-file", "--repo", REPOSITORY, "--enable", str(archive)],
        ["install-file", "--repo", SECOND_REPOSITORY, "--enable", str(archive)],
    ]

    for command in commands:
        subprocess.run([blender, "--command", "extension", *command], env=environment, check=True, capture_output=True)

    script = f"""
import bpy
import addon_utils
import importlib


def registered(repository):
    return importlib.import_module(f"bl_ext.{{repository}}.{EXTENSION_ID}.common.bootstrap")._registered


def show(label):
    for repository in ("{REPOSITORY}", "{SECOND_REPOSITORY}"):
        print(label, repository, len(registered(repository)))

    operator = getattr(bpy.types, "WM_OT_{EXTENSION_ID}_say_hello", None)
    print(label, "operator", operator.__module__.split(".")[1] if operator is not None else None)


show("STARTUP")
first = "{REPOSITORY}" if registered("{REPOSITORY}") else "{SECOND_REPOSITORY}"
other = "{SECOND_REPOSITORY}" if first == "{REPOSITORY}" else "{REPOSITORY}"
print("FIRST", first)
addon_utils.disable(f"bl_ext.{{first}}.{EXTENSION_ID}", default_set=True)
addon_utils.disable(f"bl_ext.{{other}}.{EXTENSION_ID}", default_set=True)
addon_utils.enable(f"bl_ext.{{other}}.{EXTENSION_ID}", default_set=True)
show("SWITCHED")
"""
    arguments = ["--background", "--python-exit-code", "1", "--python-expr", script]
    completed = subprocess.run([blender, *arguments], env=environment, capture_output=True, text=True)
    output = completed.stdout + completed.stderr

    assert completed.returncode == 0, output
    first = next(line.split()[1] for line in completed.stdout.splitlines() if line.startswith("FIRST "))
    other = SECOND_REPOSITORY if first == REPOSITORY else REPOSITORY
    names = {REPOSITORY: "User Default", SECOND_REPOSITORY: "Second"}
    assert f"STARTUP {other} 0" in completed.stdout
    assert f"STARTUP operator {first}" in completed.stdout
    assert f"Common Probe is already loaded from the {names[first]} repository" in completed.stdout
    assert f"SWITCHED operator {other}" in completed.stdout
    assert "Traceback" not in output
    assert "register_class" not in output


# Background Blender never counts or sends, and the probe is a working copy, which never sends either.
# So these scripts replace both checks, and send while they wait instead of on another thread.
USAGE = f"""
import json
import time
import types

from bl_ext.{REPOSITORY}.{EXTENSION_ID} import HOST
from bl_ext.{REPOSITORY}.{EXTENSION_ID}.common import menus, usage_stats, usage_state
from bl_ext.{REPOSITORY}.{EXTENSION_ID}.modules.operators import usage_operators
from bl_ext.{REPOSITORY}.{EXTENSION_ID}.modules.preferences import probe_preferences

usage_stats._in_background = lambda: False
usage_stats._packaged = lambda host: True
usage_stats._send = lambda url, beacon, done: done(usage_state.send(url, beacon))

# Background Blender crashes if it opens a menu, so the menu operators are recorded instead of called.
OPENED = []
menus.bpy = types.SimpleNamespace(types=bpy.types, ops=types.SimpleNamespace(wm=types.SimpleNamespace(
    call_menu=lambda name: OPENED.append(("menu", name)), call_menu_pie=lambda name: OPENED.append(("pie", name)),
)))


def begin(url="https://example.com/extensions/v1/beacon"):
    usage_stats.STAGING_ENDPOINT = url
    usage_stats.stop()
    usage_stats.start(HOST)


def preferences():
    return bpy.context.preferences.addons["bl_ext.{REPOSITORY}.{EXTENSION_ID}"].preferences


def counts():
    return usage_stats._state.counts()
"""


@needs_blender
@pytest.mark.parametrize("variable", BLENDERS)
def test_finished_operators_and_the_extensions_own_menus_are_counted_once(tmp_path: Path, variable: str) -> None:
    script = USAGE + """
begin()
bpy.ops.wm.common_probe_count()
bpy.ops.wm.common_probe_count()
bpy.ops.wm.common_probe_count_derived()
bpy.ops.wm.common_probe_cancel()
bpy.ops.wm.common_probe_call_menu(name="COMMON_PROBE_MT_main")
bpy.ops.wm.common_probe_call_menu(name="VIEW3D_MT_add")

try:
    bpy.ops.wm.common_probe_call_menu(name="COMMON_PROBE_MT_missing")
except RuntimeError as error:
    print("MISSING", str(error).strip())

bpy.ops.wm.common_probe_call_menu(name="COMMON_PROBE_MT_main", pie=True)
bpy.ops.wm.common_probe_call_menu(name="COMMON_PROBE_MT_main")

# An `invoke` that calls `execute` finishes twice on the same instance.
operator = types.SimpleNamespace()
usage_stats._counted(operator, "wm.common_probe_invoke", {"FINISHED"})
usage_stats._counted(operator, "wm.common_probe_invoke", {"FINISHED"})
usage_stats._counted(types.SimpleNamespace(), "wm.common_probe_invoke", {"RUNNING_MODAL"})

unregistered = usage_operators.WM_OT_common_probe_unregistered.execute
print("COUNTS", json.dumps(counts(), sort_keys=True))
print("UNREGISTERED WRAPPED", getattr(unregistered, usage_stats.WRAPPED, False))
print("OPENED", OPENED[-2:])
"""
    completed = run_probe(os.environ[variable], tmp_path, script)

    assert completed.returncode == 0, completed.stdout + completed.stderr
    expected = {
        "COMMON_PROBE_MT_main": 3, "wm.common_probe_count": 2, "wm.common_probe_count_derived": 1,
        "wm.common_probe_invoke": 1,
    }
    assert "UNREGISTERED WRAPPED False" in completed.stdout
    assert "MISSING Error: There is no menu named 'COMMON_PROBE_MT_missing'" in completed.stdout
    assert "OPENED [('pie', 'COMMON_PROBE_MT_main'), ('menu', 'COMMON_PROBE_MT_main')]" in completed.stdout
    assert f"COUNTS {json.dumps(expected, sort_keys=True)}" in completed.stdout


@needs_blender
@pytest.mark.parametrize("variable", BLENDERS)
def test_turning_the_setting_off_clears_the_counts_and_stops_counting(tmp_path: Path, variable: str) -> None:
    script = USAGE + """
begin()
usage_stats._state.add_reported_version("1.0.0")
bpy.ops.wm.common_probe_count()
preferences().send_usage_stats = False
print("SAVED", bpy.app.timers.is_registered(probe_preferences.STORE._timer))
bpy.ops.wm.common_probe_count()
print("OFF", counts(), usage_stats._state.reported_versions())
preferences().send_usage_stats = True
bpy.ops.wm.common_probe_count()
print("ON", counts())
"""
    completed = run_probe(os.environ[variable], tmp_path, script)

    assert completed.returncode == 0, completed.stdout + completed.stderr
    assert "SAVED True" in completed.stdout
    assert "OFF {} ['1.0.0']" in completed.stdout
    assert "ON {'wm.common_probe_count': 1}" in completed.stdout


@needs_blender
@pytest.mark.parametrize("variable", BLENDERS)
def test_nothing_is_counted_in_the_background_or_from_a_working_copy(tmp_path: Path, variable: str) -> None:
    script = f"""
from bl_ext.{REPOSITORY}.{EXTENSION_ID} import HOST
from bl_ext.{REPOSITORY}.{EXTENSION_ID}.common import usage_stats
from bl_ext.{REPOSITORY}.{EXTENSION_ID}.modules.operators.usage_operators import WM_OT_common_probe_count

print("BACKGROUND", usage_stats._state, getattr(WM_OT_common_probe_count.execute, "_usage_wrapped", False))
usage_stats._in_background = lambda: False
usage_stats.start(HOST)
print("WORKING COPY", usage_stats._state, getattr(WM_OT_common_probe_count.execute, "_usage_wrapped", False))
"""
    completed = run_probe(os.environ[variable], tmp_path, script)

    assert completed.returncode == 0, completed.stdout + completed.stderr
    assert "BACKGROUND None False" in completed.stdout
    assert "WORKING COPY None False" in completed.stdout


@needs_blender
@pytest.mark.parametrize("variable", BLENDERS)
def test_only_a_formal_release_sends_to_production(tmp_path: Path, variable: str) -> None:
    script = f"""
from bl_ext.{REPOSITORY}.{EXTENSION_ID} import HOST
from bl_ext.{REPOSITORY}.{EXTENSION_ID}.common import usage_stats

usage_stats._in_background = lambda: False


def started(**metadata):
    HOST.metadata.update(metadata)
    usage_stats.stop()
    usage_stats.start(HOST)
    print(list(metadata), usage_stats._state.path.name, usage_stats._endpoint(HOST))


started(hash="abc123")
started(rev=2)
started(rev=None, formal_release=True)
"""
    completed = run_probe(os.environ[variable], tmp_path, script)

    assert completed.returncode == 0, completed.stdout + completed.stderr
    staging = "usage_stats_staging.json https://telemetry-staging.hugemenace.co/extensions/v1/beacon"
    production = "usage_stats.json https://telemetry.hugemenace.co/extensions/v1/beacon"
    assert f"['hash'] {staging}" in completed.stdout
    assert f"['rev'] {staging}" in completed.stdout
    assert f"['rev', 'formal_release'] {production}" in completed.stdout


@needs_blender
@pytest.mark.parametrize("variable", BLENDERS)
def test_rejected_counts_are_dropped_and_failed_counts_kept(tmp_path: Path, variable: str, service: Service) -> None:
    script = USAGE + f"""
begin("{service.url}/extensions/v1/beacon")
bpy.ops.wm.common_probe_count()
usage_stats._send_pending()
print("ACCEPTED", counts(), usage_stats._state.reported_versions())

begin("{service.url}{REJECTED_PATH}")
bpy.ops.wm.common_probe_count()
usage_stats._send_pending()
print("REJECTED", counts(), usage_stats._state.reported_versions())

begin("{service.url}{FAILING_PATH}")
bpy.ops.wm.common_probe_count()
usage_stats._send_pending()
print("FAILED", counts(), usage_stats._state.reported_versions())
print("BLENDER", ".".join(str(part) for part in bpy.app.version))
"""
    completed = run_probe(os.environ[variable], tmp_path, script, online=True)

    assert completed.returncode == 0, completed.stdout + completed.stderr
    assert "ACCEPTED {} ['1.0.0']" in completed.stdout
    assert "REJECTED {} ['1.0.0']" in completed.stdout
    assert "FAILED {'wm.common_probe_count': 1} ['1.0.0']" in completed.stdout

    blender = completed.stdout.split("BLENDER ", 1)[1].split()[0]
    common = {"addon": EXTENSION_ID, "version": "1.0.0", "blender": blender}
    install, usage, rejected, failed = service.received
    assert install == {"event": "install", **common, "os": install["os"], "previous_version": None}
    assert install["os"] in ("Linux", "Windows", "Darwin")
    assert usage == {"event": "usage", **common, "os": install["os"], "counts": {"wm.common_probe_count": 1}}
    assert rejected["counts"] == failed["counts"] == {"wm.common_probe_count": 1}


@needs_blender
@pytest.mark.parametrize("variable", BLENDERS)
def test_two_versions_sharing_the_file_each_send_one_install_beacon(
    tmp_path: Path, variable: str, service: Service,
) -> None:
    script = USAGE + f"""
begin("{service.url}/extensions/v1/beacon")


def sent(version):
    HOST.metadata["version"] = version
    usage_stats._send_pending()


for version in ((1, 0, 0), (1, 1, 0), (1, 0, 0), (1, 1, 0)):
    sent(version)

print("REPORTED", usage_stats._state.reported_versions())
"""
    completed = run_probe(os.environ[variable], tmp_path, script, online=True)

    assert completed.returncode == 0, completed.stdout + completed.stderr
    assert "REPORTED ['1.0.0', '1.1.0']" in completed.stdout
    installs = [(beacon["previous_version"], beacon["version"]) for beacon in service.received]
    assert installs == [(None, "1.0.0"), ("1.0.0", "1.1.0")]


@needs_blender
@pytest.mark.parametrize("variable", BLENDERS)
def test_a_file_from_an_earlier_release_keeps_its_reported_version(
    tmp_path: Path, variable: str, service: Service,
) -> None:
    script = USAGE + f"""
begin("{service.url}/extensions/v1/beacon")


def sent(saved):
    usage_stats._state.path.write_text(json.dumps({{"reported_version": saved}}))
    usage_stats._send_pending()


sent("1.0.0")
sent("0.9.0")
"""
    completed = run_probe(os.environ[variable], tmp_path, script, online=True)

    assert completed.returncode == 0, completed.stdout + completed.stderr
    installs = [(beacon["previous_version"], beacon["version"]) for beacon in service.received]
    assert installs == [("0.9.0", "1.0.0")]


@needs_blender
@pytest.mark.parametrize("variable", BLENDERS)
def test_nothing_is_sent_while_online_access_is_off(tmp_path: Path, variable: str, service: Service) -> None:
    script = USAGE + f"""
begin("{service.url}/extensions/v1/beacon")
bpy.ops.wm.common_probe_count()
usage_stats._send_pending()
print("OFFLINE", bpy.app.online_access, counts(), usage_stats._state.reported_versions())
"""
    completed = run_probe(os.environ[variable], tmp_path, script)

    assert completed.returncode == 0, completed.stdout + completed.stderr
    assert "OFFLINE False {'wm.common_probe_count': 1} []" in completed.stdout
    assert service.received == []


@needs_blender
@pytest.mark.parametrize("variable", BLENDERS)
def test_startup_drops_stale_counts_and_counts_from_an_earlier_version(tmp_path: Path, variable: str) -> None:
    script = USAGE + """
begin()
path = usage_stats._state.path


def saved(version, age):
    path.write_text(json.dumps({"reported_version": version, "saved_at": int(time.time()) - age, "counts": {"x": 1}}))
    usage_stats._send_at_startup()

    return counts()


print("RECENT", saved("1.0.0", 60))
print("STALE", saved("1.0.0", usage_state.STALE_AFTER + 60))
print("EARLIER VERSION", saved("0.9.0", 60))

path.write_text(json.dumps({"reported_versions": ["1.0.0", "1.1.0"], "saved_at": int(time.time()), "counts": {"x": 1}}))
usage_stats._send_at_startup()
print("LATER VERSION REPORTED", counts())
"""
    completed = run_probe(os.environ[variable], tmp_path, script)

    assert completed.returncode == 0, completed.stdout + completed.stderr
    assert "RECENT {'x': 1}" in completed.stdout
    assert "STALE {}" in completed.stdout
    assert "EARLIER VERSION {}" in completed.stdout
    assert "LATER VERSION REPORTED {'x': 1}" in completed.stdout
