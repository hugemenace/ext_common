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
import platform

from typing import Any
from pathlib import Path
from types import ModuleType

from .. import host
from .. import native


@pytest.mark.parametrize(("system", "machine", "expected"), [
    ("linux", "x86_64", "linux-x64"),
    ("darwin", "arm64", "macos-arm64"),
    ("darwin", "x86_64", "macos-x64"),
    ("win32", "AMD64", "windows-x64"),
    ("win32", "ARM64", "windows-arm64"),
])
def test_current_platform_uses_blenders_names(
    monkeypatch: pytest.MonkeyPatch, system: str, machine: str, expected: str
) -> None:
    monkeypatch.setattr(sys, "platform", system)
    monkeypatch.setattr(platform, "machine", lambda: machine)

    assert native.current_platform() == expected


def test_an_unsupported_platform_fails_to_import(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setattr(platform, "machine", lambda: "aarch64")

    with pytest.raises(ImportError, match="isn't a platform Blender extensions support"):
        native.current_platform()


@pytest.mark.parametrize(("system", "machine", "name"), [
    ("linux", "x86_64", "_native-linux-x64.so"),
    ("darwin", "arm64", "_native-macos-arm64.so"),
    ("win32", "AMD64", "_native-windows-x64.pyd"),
])
def test_binary_path_names_the_platforms_binary(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, system: str, machine: str, name: str
) -> None:
    monkeypatch.setattr(sys, "platform", system)
    monkeypatch.setattr(platform, "machine", lambda: machine)

    assert native.binary_path(tmp_path) == tmp_path / name


def test_a_missing_binary_fails_to_import(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(native, "current_platform", lambda: "linux-x64")

    with pytest.raises(ImportError, match="Native module not found"):
        native.load(tmp_path, "probe.native")


def test_exports_follow_all_when_the_module_declares_it() -> None:
    module = types.ModuleType("_native")
    module.__dict__.update({"Mesh": 1, "solve": 2, "_private": 3})

    assert native.exports(module) == {"Mesh": 1, "solve": 2}

    setattr(module, "__all__", ["solve"])

    assert native.exports(module) == {"solve": 2}


def test_load_into_adds_the_exports_to_the_namespace(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    module = types.ModuleType("_native")
    setattr(module, "solve", len)
    loaded: list[tuple[Path, str]] = []

    def load(directory: Path, package_name: str) -> ModuleType:
        loaded.append((directory, package_name))

        return module

    monkeypatch.setattr(native, "load", load)
    namespace: dict[str, Any] = {"__file__": str(tmp_path / "__init__.py"), "__name__": "probe.native"}

    assert native.load_into(namespace)
    assert namespace["solve"] is len
    assert loaded == [(tmp_path, "probe.native")]


def test_load_into_reports_a_failure(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(native, "current_platform", lambda: "linux-x64")
    monkeypatch.setattr(host, "package", lambda: "bl_ext.user_default.probe")
    namespace: dict[str, Any] = {"__file__": str(tmp_path / "__init__.py"), "__name__": "probe.native"}

    assert not native.load_into(namespace)
    assert capsys.readouterr().out.startswith("[probe] Native module not found")
