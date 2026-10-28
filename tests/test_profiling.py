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


import pytest

from pathlib import Path

from .. import profiling


def test_phases_add_up_across_calls_with_the_same_label(monkeypatch: pytest.MonkeyPatch) -> None:
    clock = iter([0.0, 1.0, 1.5, 2.0, 2.25, 3.0])
    monkeypatch.setattr(profiling.time, "perf_counter", lambda: next(clock))
    profile = profiling.Profile()

    with profile.phase("marshal"):
        pass

    with profile.phase("marshal"):
        pass

    assert profile.phases == {"marshal": (750.0, 2)}
    assert profile.elapsed_milliseconds() == 3000.0


def test_a_phase_is_recorded_when_its_block_raises() -> None:
    profile = profiling.Profile()

    with pytest.raises(RuntimeError), profile.phase("bake"):
        raise RuntimeError("cancelled")

    assert profile.phases["bake"][1] == 1


def test_peak_memory_is_read_from_the_status_file(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    status = tmp_path / "status"
    status.write_text("Name:\tblender\nVmHWM:\t  2048 kB\nVmRSS:\t  1024 kB\n")
    monkeypatch.setattr(profiling, "_PEAK_MEMORY_FILE", str(status))

    assert profiling.peak_memory_megabytes() == 2.0


def test_peak_memory_is_none_without_the_status_file(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(profiling, "_PEAK_MEMORY_FILE", str(tmp_path / "missing"))

    assert profiling.peak_memory_megabytes() is None
