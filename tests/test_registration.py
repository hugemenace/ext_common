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


import sys
import types
import pytest
import importlib

from pathlib import Path
from types import ModuleType
from collections.abc import Iterator

from .. import host
from .. import registration


ADDON_PACKAGE = "bl_ext.user_default.probe"

GROUP = f"""
from {registration.__name__} import (
    discover_registerables, reload_registerables, register_registerables, unregister_registerables,
)
from journal import EVENTS

ORDER = {{order}}

REGISTERABLES = tuple(discover_registerables(__path__, __name__))


def reload() -> None:
    EVENTS.append(("reload", __name__.rpartition(".")[2]))
    reload_registerables(REGISTERABLES)


def register() -> None:
    EVENTS.append(("register", __name__.rpartition(".")[2]))
    register_registerables(REGISTERABLES)


def unregister() -> None:
    EVENTS.append(("unregister", __name__.rpartition(".")[2]))
    unregister_registerables(REGISTERABLES)
"""

REGISTERABLE = """
from journal import EVENTS


class Probe:
    bl_idname = "wm.probe_{name}"


def register() -> None:
    EVENTS.append(("register", "{name}"))


def unregister() -> None:
    EVENTS.append(("unregister", "{name}"))
"""

STATE = """
from journal import EVENTS

EVENTS.append(("run", "state"))

VALUE = "before"


def register() -> None:
    global VALUE

    VALUE = "after"
    EVENTS.append(("register", "state"))


def unregister() -> None:
    EVENTS.append(("unregister", "state"))
"""

PANEL = """
from journal import EVENTS
from ..lib.state import VALUE

EVENTS.append(("run", "panel"))


def register() -> None:
    EVENTS.append(("register", "panel " + VALUE))


def unregister() -> None:
    EVENTS.append(("unregister", "panel"))
"""

# `ui` has no `ORDER`, so it takes the default and registers after `lib`.
PLAIN_GROUPS = {
    "plain/__init__.py": "",
    "plain/lib/__init__.py": "ORDER = -50\n",
    "plain/lib/state.py": STATE,
    "plain/ui/__init__.py": "",
    "plain/ui/panel.py": PANEL,
}


@pytest.fixture
def addon(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    root = tmp_path / "addon"
    root.mkdir()
    module = types.ModuleType(ADDON_PACKAGE)
    module.__file__ = str(root / "__init__.py")
    monkeypatch.setitem(sys.modules, ADDON_PACKAGE, module)
    monkeypatch.setattr(host, "package", lambda: ADDON_PACKAGE)

    return root


@pytest.fixture
def events(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[list[tuple[str, str]]]:
    journal = types.ModuleType("journal")
    recorded: list[tuple[str, str]] = []
    setattr(journal, "EVENTS", recorded)
    monkeypatch.setitem(sys.modules, "journal", journal)
    monkeypatch.syspath_prepend(str(tmp_path))
    names = set(sys.modules)

    yield recorded

    for name in set(sys.modules) - names:
        del sys.modules[name]

    importlib.invalidate_caches()


def write_package(directory: Path, files: dict[str, str]) -> None:
    for relative, content in files.items():
        path = directory / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")


def make_modules(tmp_path: Path, name: str, groups: dict[str, int]) -> ModuleType:
    files = {f"{name}/__init__.py": "", f"{name}/loose.py": ""}

    for group, order in groups.items():
        files[f"{name}/{group}/__init__.py"] = GROUP.format(order=order)
        files[f"{name}/{group}/{group}_item.py"] = REGISTERABLE.format(name=f"{group}_item")

    write_package(tmp_path, files)

    return importlib.import_module(name)


def test_package_of_takes_the_first_three_parts() -> None:
    assert host.package_of("bl_ext.user_default.relay.common.host") == "bl_ext.user_default.relay"
    assert host.package_of("bl_ext.studio.select_pro.predict_pro.common.host") == "bl_ext.studio.select_pro"


@pytest.mark.parametrize("name", ["relay.common.host", "bl_ext.user_default", "common"])
def test_package_of_rejects_a_module_outside_an_extension(name: str) -> None:
    with pytest.raises(RuntimeError, match="isn't inside an extension"):
        host.package_of(name)


def test_extension_id_and_root_come_from_the_package(addon: Path) -> None:
    assert host.extension_id() == "probe"
    assert host.root() == addon


def test_groups_are_ordered_by_order_then_name(tmp_path: Path, addon: Path, events: list[tuple[str, str]]) -> None:
    modules = make_modules(tmp_path, "groups_ordered", {"ui": 0, "lib": -50, "core": -25, "edit": 0, "postload": 100})

    groups = registration.discover_groups(modules.__path__, modules.__name__)

    assert [group.__name__.rpartition(".")[2] for group in groups] == ["lib", "core", "edit", "ui", "postload"]


def test_registerables_follow_the_siblings_they_import(tmp_path: Path, events: list[tuple[str, str]]) -> None:
    write_package(tmp_path, {
        "siblings/__init__.py": "",
        "siblings/alpha.py": "from .charlie import VALUE\n",
        "siblings/bravo.py": "from . import alpha\n",
        "siblings/charlie.py": "VALUE = 1\n",
        "siblings/delta.py": "import os\n",
        "siblings/nested/__init__.py": "",
    })

    registerables = registration.discover_registerables([str(tmp_path / "siblings")], "siblings")

    assert [module.__name__ for module in registerables] == [
        "siblings.charlie", "siblings.alpha", "siblings.bravo", "siblings.delta",
    ]


def test_sibling_imports_reads_bracketed_names_and_ignores_other_packages(
    tmp_path: Path, events: list[tuple[str, str]]
) -> None:
    write_package(tmp_path, {
        "forms/__init__.py": "",
        "forms/alpha.py": "from . import (\n    bravo as renamed,  # a comment\n    charlie,\n)\n",
        "forms/bravo.py": "def value() -> None:\n    from . import delta\n",
        "forms/charlie.py": (
            "def value() -> None:\n"
            "    from .. import delta\n    from .delta.inner import VALUE\n    from .missing import VALUE\n"
        ),
        "forms/delta.py": "",
    })
    siblings = ["alpha", "bravo", "charlie", "delta"]

    imports = {
        name: registration.sibling_imports(importlib.import_module(f"forms.{name}"), siblings) for name in siblings
    }

    assert imports == {"alpha": {"bravo", "charlie"}, "bravo": {"delta"}, "charlie": set(), "delta": set()}


def test_an_import_cycle_falls_back_to_alphabetical_order(tmp_path: Path, events: list[tuple[str, str]]) -> None:
    write_package(tmp_path, {
        "cycle/__init__.py": "",
        "cycle/first.py": "def value() -> int:\n    from .second import VALUE\n\n    return VALUE\n\n\nVALUE = 1\n",
        "cycle/second.py": "from .first import VALUE\n",
    })

    registerables = registration.discover_registerables([str(tmp_path / "cycle")], "cycle")

    assert [module.__name__ for module in registerables] == ["cycle.first", "cycle.second"]


def test_reload_package_reloads_each_loaded_module_after_the_siblings_it_imports(
    tmp_path: Path, events: list[tuple[str, str]], monkeypatch: pytest.MonkeyPatch
) -> None:
    write_package(tmp_path, {
        "reloaded/__init__.py": "",
        "reloaded/alpha.py": "from .charlie import VALUE\n",
        "reloaded/bravo.py": "from . import alpha\n",
        "reloaded/charlie.py": "VALUE = 1\n",
        "reloaded/unused.py": "",
    })
    alpha = importlib.import_module("reloaded.alpha")
    importlib.import_module("reloaded.bravo")
    registration.reload_package("reloaded")
    write_package(tmp_path, {"reloaded/charlie.py": "VALUE = 20\n"})
    reloaded: list[str] = []
    reload = importlib.reload

    def recording_reload(module: ModuleType) -> ModuleType:
        reloaded.append(module.__name__)

        return reload(module)

    monkeypatch.setattr(registration.importlib, "reload", recording_reload)

    registration.reload_package("reloaded")

    assert reloaded == ["reloaded.charlie", "reloaded.alpha", "reloaded.bravo"]
    assert getattr(alpha, "VALUE") == 20
    assert "reloaded.unused" not in sys.modules


def test_reload_package_reloads_nothing_on_the_first_import(
    tmp_path: Path, events: list[tuple[str, str]], monkeypatch: pytest.MonkeyPatch
) -> None:
    write_package(tmp_path, {"first/__init__.py": "", "first/alpha.py": "VALUE = 1\n"})
    importlib.import_module("first.alpha")
    reloaded: list[str] = []

    def recording_reload(module: ModuleType) -> ModuleType:
        reloaded.append(module.__name__)

        return module

    monkeypatch.setattr(registration.importlib, "reload", recording_reload)

    registration.reload_package("first")

    assert reloaded == []


def test_each_group_reloads_after_the_groups_before_it_register(
    tmp_path: Path, addon: Path, events: list[tuple[str, str]]
) -> None:
    modules = make_modules(tmp_path, "groups_registered", {"lib": -50, "ui": 0})
    groups = registration.discover_groups(modules.__path__, modules.__name__)

    registration.register_groups(groups)
    registration.unregister_groups(groups)

    assert events == [
        ("reload", "lib"), ("register", "lib"), ("register", "lib_item"),
        ("reload", "ui"), ("register", "ui"), ("register", "ui_item"),
        ("unregister", "ui"), ("unregister", "ui_item"),
        ("unregister", "lib"), ("unregister", "lib_item"),
    ]


def test_a_failing_group_unwinds_the_groups_before_it(
    tmp_path: Path, addon: Path, events: list[tuple[str, str]]
) -> None:
    modules = make_modules(tmp_path, "groups_failing", {"lib": -50, "core": -25, "ui": 0})
    groups = registration.discover_groups(modules.__path__, modules.__name__)
    broken = tmp_path / "groups_failing" / "core" / "core_item.py"
    broken.write_text(broken.read_text(encoding="utf-8") + "\nraise RuntimeError('broken')\n", encoding="utf-8")

    with pytest.raises(RuntimeError, match="broken"):
        registration.register_groups(groups)

    assert events == [
        ("reload", "lib"), ("register", "lib"), ("register", "lib_item"),
        ("reload", "core"),
        ("unregister", "lib"), ("unregister", "lib_item"),
    ]


def test_a_failing_module_unwinds_the_modules_before_it(
    tmp_path: Path, addon: Path, events: list[tuple[str, str]]
) -> None:
    write_package(tmp_path, {
        "modules_failing/__init__.py": "",
        "modules_failing/alpha.py": REGISTERABLE.format(name="alpha"),
        "modules_failing/bravo.py": REGISTERABLE.format(name="bravo"),
        "modules_failing/charlie.py": "def register() -> None:\n    raise RuntimeError('broken')\n",
    })
    registerables = registration.discover_registerables([str(tmp_path / "modules_failing")], "modules_failing")

    with pytest.raises(RuntimeError, match="broken"):
        registration.register_registerables(registerables)

    assert events == [("register", "alpha"), ("register", "bravo"), ("unregister", "bravo"), ("unregister", "alpha")]


def test_a_plain_group_runs_each_module_once_after_the_groups_before_it_register(
    tmp_path: Path, addon: Path, events: list[tuple[str, str]]
) -> None:
    write_package(tmp_path, PLAIN_GROUPS)
    modules = importlib.import_module("plain")
    groups = registration.discover_groups(modules.__path__, modules.__name__)

    assert "plain.ui.panel" not in sys.modules

    registration.register_groups(groups)
    registration.unregister_groups(groups)

    assert events == [
        ("run", "state"), ("register", "state"), ("run", "panel"), ("register", "panel after"),
        ("unregister", "panel"), ("unregister", "state"),
    ]


def test_a_plain_group_picks_up_edited_and_added_modules_when_registered_again(
    tmp_path: Path, addon: Path, events: list[tuple[str, str]]
) -> None:
    write_package(tmp_path, PLAIN_GROUPS)
    modules = importlib.import_module("plain")
    groups = registration.discover_groups(modules.__path__, modules.__name__)
    registration.register_groups(groups)
    registration.unregister_groups(groups)
    events.clear()

    panel = tmp_path / "plain" / "ui" / "panel.py"
    panel.write_text(panel.read_text(encoding="utf-8").replace('"panel "', '"edited panel "'), encoding="utf-8")
    write_package(tmp_path, {"plain/ui/added.py": REGISTERABLE.format(name="added")})
    registration.register_groups(groups)

    assert events == [
        ("run", "state"), ("register", "state"), ("run", "panel"), ("register", "added"),
        ("register", "edited panel after"),
    ]


def test_a_failing_plain_group_unwinds_its_own_modules_and_the_groups_before_it(
    tmp_path: Path, addon: Path, events: list[tuple[str, str]]
) -> None:
    write_package(tmp_path, {
        **PLAIN_GROUPS,
        "plain/ui/zulu.py": "def register() -> None:\n    raise RuntimeError('broken')\n",
    })
    modules = importlib.import_module("plain")
    groups = registration.discover_groups(modules.__path__, modules.__name__)

    with pytest.raises(RuntimeError, match="broken"):
        registration.register_groups(groups)

    assert events == [
        ("run", "state"), ("register", "state"), ("run", "panel"), ("register", "panel after"),
        ("unregister", "panel"), ("unregister", "state"),
    ]


def test_unregistering_carries_on_past_a_failing_group(
    tmp_path: Path, addon: Path, events: list[tuple[str, str]], capsys: pytest.CaptureFixture[str]
) -> None:
    modules = make_modules(tmp_path, "groups_teardown", {"lib": -50, "ui": 0})
    groups = registration.discover_groups(modules.__path__, modules.__name__)
    registration.register_groups(groups)
    events.clear()

    def broken() -> None:
        raise RuntimeError("broken")

    setattr(groups[1], "unregister", broken)
    registration.unregister_groups(groups)

    assert events == [("unregister", "lib"), ("unregister", "lib_item")]
    assert "[probe] Failed to unregister groups_teardown.ui" in capsys.readouterr().out


def test_the_debug_file_turns_on_logging(
    tmp_path: Path, addon: Path, events: list[tuple[str, str]], capsys: pytest.CaptureFixture[str]
) -> None:
    modules = make_modules(tmp_path, "groups_debug", {"lib": -50})
    groups = registration.discover_groups(modules.__path__, modules.__name__)

    registration.register_groups(groups)
    assert capsys.readouterr().out == ""

    (addon / registration.DEBUG_FILE).touch()
    registration.register_groups(groups)
    output = capsys.readouterr().out.splitlines()

    assert output[:2] == ["[probe] Group load order:", "[probe] - (-50) groups_debug.lib"]
    assert "[probe] - Registered groups_debug.lib.lib_item [wm.probe_lib_item]" in output
